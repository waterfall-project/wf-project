# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The password of Redis is not in the command line of its process (US-5110, #4479).

The command each platform gives Redis — under both Compose files and in the chart — runs here under
``sh``, a stand-in ``redis-server`` in place of the server: it writes down its arguments, its input
and its process. The password must be in its input alone, and the stand-in must be the process the
shell was, the shell having given way to it. The trials read ``/proc/1/cmdline`` of the running
Redis (``wftools.rediscommand``), which Redis rewrites once started: what was given is held here.
"""

import subprocess
from typing import TYPE_CHECKING, Any

import pytest
import yaml
from test_chart import of_kind, rendered

from wftools import REPOSITORY, rediscommand
from wftools.chart import ChartError
from wftools.chartdata import REDIS_REFUSAL
from wftools.productionmetrics import ProductionError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

pytestmark = pytest.mark.story("US-5110")

COMPOSE = REPOSITORY / "deploy" / "compose"
GIVEN = "Trial5110redis"
"""The password the commands are run with, which a test looks for."""
STAND_IN = """#!/bin/sh
echo $$ > "$OUT/process"
for word in "$@"; do printf '%s\\n' "$word"; done > "$OUT/arguments"
cat > "$OUT/input"
"""


def compose_command(name: str) -> list[str]:
    """Return the command of the service redis of a Compose file, as Compose gives it."""
    document: Any = yaml.safe_load((COMPOSE / name).read_text(encoding="utf-8"))
    return [word.replace("$$", "$") for word in document["services"]["redis"]["command"]]


def run_with_stand_in(command: list[str], folder: Path, password: str = GIVEN) -> Mapping[str, str]:
    """Run the command of Redis under a stand-in server; return what it wrote down."""
    stand_in = folder / "bin" / "redis-server"
    stand_in.parent.mkdir()
    stand_in.write_text(STAND_IN, encoding="utf-8")
    stand_in.chmod(0o755)
    environment = {
        "PATH": f"{stand_in.parent}:/usr/bin:/bin",
        "OUT": str(folder),
        "REDISCLI_AUTH": password,
    }
    started = subprocess.Popen(command, env=environment, cwd=folder)
    assert started.wait(timeout=30) == 0
    written = {
        name: (folder / name).read_text(encoding="utf-8")
        for name in ("process", "arguments", "input")
    }
    return {**written, "shell": str(started.pid)}


def check_given_on_input(command: list[str], folder: Path) -> list[str]:
    """Hold that the password reaches the server on its input alone; give its arguments."""
    assert all(GIVEN not in word for word in command)
    said = run_with_stand_in(command, folder)
    arguments = said["arguments"].splitlines()
    assert GIVEN not in said["arguments"]
    assert said["input"].splitlines() == [f"requirepass {GIVEN}"]
    assert arguments[0] == "-"
    assert "--requirepass" not in arguments
    # The shell gave way to the server: the process the shell was is the server's.
    assert said["process"].strip() == said["shell"]
    return arguments


@pytest.mark.parametrize("name", ["compose.prod.yaml", "compose.service.yaml"])
def test_under_compose_the_password_reaches_redis_on_its_input_never_in_its_arguments(
    tmp_path: Path, name: str
) -> None:
    arguments = check_given_on_input(compose_command(name), tmp_path)
    assert arguments[1:3] == ["--save", ""]


def test_under_compose_of_production_redis_still_serves_in_tls_alone(tmp_path: Path) -> None:
    arguments = check_given_on_input(compose_command("compose.prod.yaml"), tmp_path)
    assert arguments[arguments.index("--port") + 1] == "0"
    assert arguments[arguments.index("--tls-port") + 1] == "6379"


@pytest.mark.chart
def test_in_the_chart_the_password_reaches_redis_on_its_input_never_in_its_arguments(
    tmp_path: Path,
) -> None:
    deployment = of_kind(rendered(), "Deployment")["redis"]
    (container,) = deployment["spec"]["template"]["spec"]["containers"]
    arguments = check_given_on_input(container["command"], tmp_path)
    assert arguments[arguments.index("--port") + 1] == "0"
    assert arguments[arguments.index("--tls-port") + 1] == "6379"
    assert {"name": "REDISCLI_AUTH"}.items() <= container["env"][0].items()


@pytest.mark.chart
def test_the_probes_of_the_chart_ask_redis_in_tls_without_checking_its_name() -> None:
    """#6010: redis-cli 8 checks the name of the certificate, which localhost is not."""
    deployment = of_kind(rendered(), "Deployment")["redis"]
    (container,) = deployment["spec"]["template"]["spec"]["containers"]
    for probe in ("readinessProbe", "livenessProbe"):
        command = container[probe]["exec"]["command"][-1]
        assert "--tls --cacert /tls/ca.crt --no-verify-hostname -h localhost" in command


def test_the_health_check_of_the_production_asks_redis_without_checking_its_name() -> None:
    document: Any = yaml.safe_load((COMPOSE / "compose.prod.yaml").read_text(encoding="utf-8"))
    (_, command) = document["services"]["redis"]["healthcheck"]["test"]
    assert "--tls --cacert /tls/ca.crt --no-verify-hostname -h localhost" in command


def test_a_password_given_in_the_arguments_is_told_by_the_stand_in(tmp_path: Path) -> None:
    """What the tests above would see of the command of the 0.3.0: the password in its arguments."""
    former = ["sh", "-c", "exec redis-server --requirepass \"$REDISCLI_AUTH\" --save ''"]
    said = run_with_stand_in(former, tmp_path)
    assert GIVEN in said["arguments"]


def test_a_command_line_of_redis_without_the_password_holds() -> None:
    rediscommand.check_hidden("redis-server *:6379\0\0\0", GIVEN)
    rediscommand.check_hidden("/usr/local/bin/redis-server 0.0.0.0:6379", GIVEN)


@pytest.mark.parametrize(
    ("command_line", "said"),
    [
        (f"redis-server\0--requirepass\0{GIVEN}\0", "is in the command line of its process"),
        (f"redis-server *:6379 {GIVEN}", "is in the command line of its process"),
        ("sh\0-c\0exec redis-server -\0", "process 1 of Redis is not redis-server: sh"),
        ("", "process 1 of Redis is not redis-server: nothing"),
    ],
)
def test_a_command_line_that_holds_the_password_or_is_not_the_server_fails(
    command_line: str, said: str
) -> None:
    with pytest.raises(ProductionError, match=said):
        rediscommand.check_hidden(command_line, GIVEN)


def test_without_a_password_to_look_for_the_check_fails_rather_than_passing() -> None:
    with pytest.raises(ProductionError, match="no password of Redis to look for"):
        rediscommand.check_hidden("redis-server *:6379", "")


def test_the_trials_read_process_1_of_redis_under_compose_and_in_the_chart(
    capsys: pytest.CaptureFixture[str],
) -> None:
    asked: list[list[str]] = []

    def read(command: list[str]) -> tuple[int, str]:
        asked.append(command)
        return 0, "redis-server *:6379\0"

    secrets = {rediscommand.VARIABLE: GIVEN}
    rediscommand.hold_compose(read, ["docker", "compose"], secrets)
    rediscommand.hold_cluster(read, ["kubectl"], secrets)
    assert asked == [
        ["docker", "compose", "exec", "-T", "redis", "cat", "/proc/1/cmdline"],
        ["kubectl", "exec", "deployment/waterfall-redis", "--", "cat", "/proc/1/cmdline"],
    ]
    assert capsys.readouterr().out.count("does not hold its password") == 2


def test_a_command_line_that_cannot_be_read_fails() -> None:
    def read(_command: list[str]) -> tuple[int, str]:
        return 1, ""

    with pytest.raises(ProductionError, match="failed"):
        rediscommand.hold_compose(read, ["docker", "compose"], {rediscommand.VARIABLE: GIVEN})


def test_the_command_reads_the_container_named_with_the_password_of_the_environment(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    asked: list[list[str]] = []
    line = {"said": "redis-server *:6379\0"}

    def read(command: list[str]) -> tuple[int, str]:
        asked.append(command)
        return 0, line["said"]

    monkeypatch.setattr(rediscommand, "_read", read)
    environment = {rediscommand.VARIABLE: GIVEN}
    assert rediscommand.main(["abc123"], environment) == 0
    assert asked == [["docker", "exec", "abc123", "cat", "/proc/1/cmdline"]]
    line["said"] = f"redis-server\0--requirepass\0{GIVEN}\0"
    assert rediscommand.main(["abc123"], environment) == 1
    assert rediscommand.main([], environment) == 2
    assert rediscommand.main([""], environment) == 2
    said = capsys.readouterr().err
    assert "is in the command line of its process" in said
    assert GIVEN not in said


REFUSED = [
    "with space",
    "hash#tag",
    'quo"te',
    "back\\slash",
    "dash-dash",
    "under_score",
    "ab\ncd",
    "é",
    "",
]
"""Passwords an operator might give that the unquoted configuration line would mangle."""


def refusal(command: list[str], folder: Path, password: str) -> subprocess.CompletedProcess[str]:
    """Run the command of Redis with a password; the stand-in server must not be reached."""
    stand_in = folder / "bin" / "redis-server"
    stand_in.parent.mkdir()
    stand_in.write_text(STAND_IN, encoding="utf-8")
    stand_in.chmod(0o755)
    environment = {
        "PATH": f"{stand_in.parent}:/usr/bin:/bin",
        "OUT": str(folder),
        "REDISCLI_AUTH": password,
    }
    return subprocess.run(
        command, env=environment, cwd=folder, capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize("password", REFUSED)
def test_under_compose_a_password_that_is_not_letters_and_digits_stops_before_redis(
    tmp_path: Path, password: str
) -> None:
    """#7047: the variable is named, the secret is not told, the server is not started."""
    done = refusal(compose_command("compose.prod.yaml"), tmp_path, password)
    assert done.returncode == 1
    assert "WATERFALL_REDIS_PASSWORD" in done.stderr
    assert not password or password not in done.stderr
    assert not (tmp_path / "process").exists()


@pytest.mark.chart
@pytest.mark.parametrize("password", REFUSED)
def test_in_the_chart_a_password_that_is_not_letters_and_digits_stops_before_redis(
    tmp_path: Path, password: str
) -> None:
    """#7047: the Secret of the operator is not read at the rendering; the container refuses."""
    deployment = of_kind(rendered(), "Deployment")["redis"]
    (container,) = deployment["spec"]["template"]["spec"]["containers"]
    done = refusal(container["command"], tmp_path, password)
    assert done.returncode == 1
    assert "WATERFALL_REDIS_PASSWORD" in done.stderr
    assert not password or password not in done.stderr
    assert not (tmp_path / "process").exists()


@pytest.mark.chart
@pytest.mark.parametrize("password", [p for p in REFUSED if p])
def test_the_chart_refuses_at_the_rendering_a_password_it_is_given_that_is_not_alphanumeric(
    password: str,
) -> None:
    with pytest.raises(ChartError, match=r"secrets\.values\.WATERFALL_REDIS_PASSWORD: letters"):
        rendered({"secrets": {"values": {"WATERFALL_REDIS_PASSWORD": password}}})


def test_the_refusal_of_redis_is_the_same_words_in_both_compose_and_the_chart() -> None:
    """The text of `chartdata.REDIS_REFUSAL` is written as is in the Compose and the template."""
    chart = REPOSITORY / "deploy" / "helm" / "waterfall" / "templates" / "redis.yaml"
    for path in (COMPOSE / "compose.prod.yaml", chart):
        assert f"echo '{REDIS_REFUSAL}' >&2" in path.read_text(encoding="utf-8"), path.name


@pytest.mark.parametrize("password", ["a", "7", "Trial5110redis"])
def test_under_compose_a_password_of_one_letter_or_digit_is_accepted(
    tmp_path: Path, password: str
) -> None:
    """#7047: a password of one letter or digit is accepted, not only the long ones.

    The password the repository draws is hex: `#@ secret hex24` is held by test_setenv.py
    (test_every_secret_of_the_model_has_a_form_and_the_value_drawn_holds_it).
    """
    said = run_with_stand_in(compose_command("compose.prod.yaml"), tmp_path, password)
    assert said["input"].splitlines() == [f"requirepass {password}"]
