# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The door of the production trial finds its ports free, and says who holds them (US-5160, #6768).

``docker compose up`` failed twice on ``failed to bind host port 0.0.0.0:443/tcp: address already
in use``: the trial writes down who holds 80 and 443 before the door starts, and publishes the door
on a free port when the host holds its default.
"""

import ast
import errno
import os
import socket
import subprocess
import types
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

import pytest
from conftest import TRIAL_MODULES
from test_production import (
    GIVEN,
    Docker,
    FakePlatform,
    platform_sender,
    realm_routes,
)

from wftools import production, productioncommands, productionport, trialregistry
from wftools.productionmetrics import ProductionError

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from wftools.restoretest_trial import Run

pytestmark = [pytest.mark.story("US-5160")]

HTTPS = 443
PLATFORM_DOMAIN = GIVEN["WATERFALL_DOMAIN"]
EPHEMERAL = (32768, 60999)
SOCKETS = (
    "State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process\n"
    'LISTEN 0      4096         0.0.0.0:443       0.0.0.0:*     users:(("nginx",pid=812,fd=6))\n'
    "LISTEN 0      4096         0.0.0.0:8443      0.0.0.0:*\n"
)
HEADER = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid\n"
ROW = "  {n}: {address}:{port:04X} {remote}:0000 {state} 00000000:00000000 00:00000000 0 0 0 1\n"
ANY4 = "00000000"
ANY6 = "00000000000000000000000000000000"


def table(folder: Path, name: str, *rows: tuple[str, int, str]) -> Path:
    """Write a table of /proc/net/tcp: a row is (local address, port, state)."""
    lines = [
        ROW.format(n=n, address=address, port=port, remote=address, state=state)
        for n, (address, port, state) in enumerate(rows)
    ]
    path = folder / name
    path.write_text(HEADER + "".join(lines), encoding="ascii")
    return path


class Unprivileged:
    """A socket on which a user who may not bind below 1024 gets EACCES, whoever holds the port."""

    def __init__(self, *_: object) -> None:
        pass

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def bind(self, _address: object) -> None:
        raise PermissionError(errno.EACCES, "Permission denied")


UNPRIVILEGED = types.SimpleNamespace(
    AF_INET=socket.AF_INET, SOCK_STREAM=socket.SOCK_STREAM, socket=Unprivileged
)


def test_a_port_the_kernel_lists_as_listening_is_held_for_a_user_who_cannot_bind_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The door of a runner that is not root: bind(443) says EACCES before EADDRINUSE (#6768)."""
    monkeypatch.setattr(productionport, "socket", UNPRIVILEGED)
    v4 = table(tmp_path, "tcp", (ANY4, 443, "0A"), ("0100007F", 5432, "0A"), (ANY4, 80, "01"))
    v6 = table(tmp_path, "tcp6", (ANY6, 8080, "0A"))
    tables = [v4, v6]
    assert productionport.is_held(443, tables)
    assert productionport.is_held(5432, tables)
    assert productionport.is_held(8080, tables)
    assert not productionport.is_held(80, tables)  # a connection of the port, no listener
    assert not productionport.is_held(8443, tables)


def test_without_a_table_only_an_address_in_use_tells_a_port_is_held(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = [tmp_path / "none"]
    with socket.socket() as listener:
        listener.bind(("", 0))
        listener.listen()
        assert productionport.is_held(listener.getsockname()[1], missing)
    monkeypatch.setattr(productionport, "socket", UNPRIVILEGED)
    assert not productionport.is_held(443, missing)


def test_a_default_port_the_host_holds_is_replaced_by_a_free_one() -> None:
    chosen = productionport.choose({}, lambda port: port == HTTPS, lambda _: 40443)
    assert chosen == (40443, 80)
    assert productionport.choose({}, lambda _: False, lambda _: 1) == (443, 80)


def test_a_port_the_operator_gives_is_kept_held_or_not() -> None:
    given = {"WATERFALL_HTTPS_PORT": "8443", "WATERFALL_HTTP_PORT": "8080"}
    assert productionport.choose(given, lambda _: True, lambda _: 1) == (8443, 8080)


def test_the_two_ports_the_door_gets_differ(tmp_path: Path) -> None:
    held = table(tmp_path, "tcp", (ANY4, 443, "0A"), (ANY4, 80, "0A"))
    for _ in range(20):
        https, http = productionport.choose(
            {}, lambda port: productionport.is_held(port, [held]), productionport.free_port
        )
        assert https != http
        assert 443 not in {https, http}
    seen: list[set[int]] = []

    def spare(avoid: Collection[int]) -> int:
        seen.append(set(avoid))
        return 40000

    productionport.choose({"WATERFALL_HTTPS_PORT": "8443"}, lambda _: True, spare)
    assert seen == [{8443}]


def test_a_port_picked_is_free_and_out_of_the_ephemeral_range(tmp_path: Path) -> None:
    held = table(tmp_path, "tcp", (ANY4, 10000, "0A"))
    ephemeral = tmp_path / "range"
    ephemeral.write_text(f"{EPHEMERAL[0]}\t{EPHEMERAL[1]}\n", encoding="ascii")
    for _ in range(50):
        port = productionport.free_port({10001}, [held], ephemeral)
        assert port not in {10000, 10001}
        assert not EPHEMERAL[0] <= port <= EPHEMERAL[1]


def test_no_free_port_stops_the_trial(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(productionport, "TRIES", 3)
    everything = table(tmp_path, "tcp", *[(ANY4, port, "0A") for port in range(10000, 65536)])
    with pytest.raises(ProductionError, match="no free port"):
        productionport.free_port((), [everything])


def test_the_holders_of_the_door_ports_are_named() -> None:
    def read(command: list[str]) -> tuple[int, str]:
        if command[0] == "ss":
            return 0, SOCKETS
        return 0, "waterfall-registry-1\tregistry:3\t127.0.0.1:32768->5000/tcp\n"

    said = productionport.holders(read)
    assert "nginx" in said
    assert "8443" not in said
    assert "waterfall-registry-1" in said


def test_a_tool_that_cannot_run_does_not_stop_the_report() -> None:
    def read(command: list[str]) -> tuple[int, str]:
        raise FileNotFoundError(command[0])

    said = productionport.holders(read)
    assert "ss cannot run" in said
    assert "docker cannot run" in said


def test_an_answer_that_is_no_text_does_not_stop_the_report() -> None:
    def read(_command: list[str]) -> tuple[int, str]:
        encoding = "utf-8"
        raise UnicodeDecodeError(encoding, b"\xff", 0, 1, "invalid start byte")

    assert "cannot run" in productionport.holders(read)


def test_a_tool_that_hangs_is_said_and_does_not_hold_the_trial() -> None:
    def read(command: list[str]) -> tuple[int, str]:
        raise subprocess.TimeoutExpired(command, productionport.LIMIT)

    said = productionport.holders(read)
    assert "ss gives no answer in 10 s" in said
    assert "docker gives no answer in 10 s" in said


def test_the_reader_of_the_trial_kills_a_report_that_hangs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The ``timeout=`` of the reader kills the child: no ``ss`` is left running (#6876)."""
    pid = tmp_path / "pid"
    tool = tmp_path / "ss"
    tool.write_text(f"#!/bin/sh\necho $$ > {pid}\nexec sleep 60\n", encoding="utf-8")
    tool.chmod(0o755)
    monkeypatch.setattr(productionport, "LIMIT", 0.5)
    read = productioncommands.reader({"PATH": f"{tmp_path}:/usr/bin:/bin"})
    said = productionport.holders(read)
    assert "ss gives no answer in 0.5 s" in said
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid.read_text(encoding="utf-8")), 0)


def test_only_the_reports_of_the_ports_are_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    limits: list[float | None] = []

    def run(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
        limits.append(options["timeout"])
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(subprocess, "run", run)
    read = productioncommands.reader({})
    for command in (productionport.SOCKETS, productionport.CONTAINERS, ["docker", "ps", "-a"]):
        read(list(command))
    assert limits == [productionport.LIMIT, productionport.LIMIT, None]


def test_the_process_of_another_user_is_named_through_sudo_when_the_door_fails() -> None:
    nameless = SOCKETS.replace('users:(("nginx",pid=812,fd=6))', "")
    asked: list[list[str]] = []

    def read(command: list[str]) -> tuple[int, str]:
        asked.append(command)
        if command[0] == "sudo":
            return 0, SOCKETS
        return (0, nameless) if command[0] == "ss" else (0, "")

    assert "nginx" not in productionport.holders(read)
    assert productionport.SUDO_SOCKETS not in asked
    assert "nginx" in productionport.holders(read, root=True)
    assert productionport.SUDO_SOCKETS in asked


def test_ss_under_sudo_is_bounded_from_inside_for_sudo_cannot_be_killed() -> None:
    """``timeout`` under ``sudo`` ends ``ss``, for ``subprocess.run`` cannot kill sudo (#6876)."""
    command = productionport.SUDO_SOCKETS
    assert command[:3] == ["sudo", "-n", "timeout"]
    assert float(command[3]) < productionport.LIMIT
    assert command[4:] == productionport.SOCKETS
    assert productionport.is_report(command)


@pytest.mark.parametrize("sudo", ["absent", "refuses"])
def test_a_sudo_that_is_absent_or_refuses_is_said(sudo: str) -> None:
    def read(command: list[str]) -> tuple[int, str]:
        if command[0] == "sudo":
            if sudo == "absent":
                name = "sudo"
                raise FileNotFoundError(name)
            return 1, ""
        return 0, ""

    said = productionport.holders(read, root=True)
    assert ("sudo cannot run" if sudo == "absent" else "sudo exits 1") in said


@pytest.mark.story("US-5160")
def test_a_sudo_that_refuses_says_what_its_sudoers_must_allow() -> None:
    # #7046: a sudoers that lets `ss` alone refuses `sudo -n timeout 8 ss`, and said only "exits 1".
    said = productionport.holders(
        lambda command: (1, "") if command[0] == "sudo" else (0, ""), root=True
    )
    assert "sudo exits 1: refused by its sudoers? it must let it run `timeout 8 ss`" in said


@pytest.mark.story("US-5160")
def test_a_code_of_sudo_does_not_name_the_sudoers_as_the_sure_cause() -> None:
    # `timeout` that finds no `ss` exits 127, as `ss` failing does: the cause is not established.
    said = productionport.holders(
        lambda command: (127, "") if command[0] == "sudo" else (0, ""), root=True
    )
    assert "sudo exits 127: refused by its sudoers? it must let it run" in said
    assert "or ss failed" in said


@pytest.mark.story("US-5160")
def test_the_code_of_timeout_under_sudo_is_a_limit_reached_not_an_exit() -> None:
    # #7046: `timeout` exits 124 when it ended `ss`; said as the limit the other commands reach.
    said = productionport.holders(
        lambda command: (productionport.TIMED_OUT, "") if command[0] == "sudo" else (0, ""),
        root=True,
    )
    assert "(ss gives no answer in 8 s)" in said
    assert "exits 124" not in said


@pytest.mark.story("US-5160")
def test_another_command_that_exits_124_is_an_exit() -> None:
    said = productionport.holders(lambda command: (124, "") if command[0] == "ss" else (0, ""))
    assert "(ss exits 124)" in said


@pytest.mark.parametrize(("up", "asks_sudo"), [(0, False), (1, True)])
def test_sudo_is_asked_only_when_the_door_fails_to_start(up: int, asks_sudo: bool) -> None:
    docker = Docker(up=up)
    seen: list[list[str]] = []

    def read(command: list[str]) -> tuple[int, str]:
        seen.append(command)
        return docker.read(command)

    production.main(GIVEN, docker.run, read, platform_sender(FakePlatform(realm_routes())))
    assert (productionport.SUDO_SOCKETS in seen) is asks_sudo


def test_no_candidate_port_stops_the_trial_with_no_free_port(tmp_path: Path) -> None:
    """An ephemeral range that takes the whole range of the trial leaves no candidate (#6874)."""
    ephemeral = tmp_path / "range"
    ephemeral.write_text("1024 65535\n", encoding="ascii")
    with pytest.raises(ProductionError, match="no free port"):
        productionport.free_port((), [], ephemeral)


def test_a_line_of_the_table_that_cannot_be_read_is_skipped(tmp_path: Path) -> None:
    broken = tmp_path / "tcp"
    broken.write_text(
        HEADER
        + "  0: nonsense rem 0A 0 0\n"
        + "  1: 00000000:ZZZZ 00000000:0000 0A 0 0\n"
        + ROW.format(n=2, address=ANY4, port=8080, remote=ANY4, state="0A"),
        encoding="ascii",
    )
    assert productionport.listening([broken]) == {8080}


def test_the_detection_of_held_ports_says_it_reads_the_namespace_of_this_process() -> None:
    for function in (productionport.listening, productionport.is_held):
        assert "namespace" in (function.__doc__ or "")
        assert "Docker" in (function.__doc__ or "")


def _imports(source: str, package: str = "wftools") -> set[str]:
    """Return the modules of ``package`` that ``source`` imports, by short name."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[1] for a in node.names if a.name.startswith(f"{package}.")}
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module == package:
                found |= {a.name for a in node.names}
            elif node.module.startswith(f"{package}."):
                found.add(node.module.split(".")[1])
    return found


def reaching_the_trial(sources: Path) -> set[str]:
    """Return the modules of the tools that reach ``production``, through any chain of imports."""
    graph = {path.stem: _imports(path.read_text(encoding="utf-8")) for path in sources.glob("*.py")}
    reaching = {"production"}
    while grown := {name for name, seen in graph.items() if seen & reaching} - reaching:
        reaching |= grown
    return reaching


def _imports_the_trial(path: Path, reaching: set[str]) -> bool:
    return bool(_imports(path.read_text(encoding="utf-8")) & reaching)


def test_a_module_that_reaches_the_trial_through_a_module_of_the_tools_is_found(
    tmp_path: Path,
) -> None:
    sources = tmp_path / "src"
    sources.mkdir()
    (sources / "production.py").write_text("", encoding="utf-8")
    (sources / "charttrial.py").write_text("from wftools import production\n", encoding="utf-8")
    (sources / "other.py").write_text("import json\n", encoding="utf-8")
    reaching = reaching_the_trial(sources)
    assert reaching == {"production", "charttrial"}
    fake = tmp_path / "test_fake.py"
    fake.write_text("from wftools.charttrial import run\n", encoding="utf-8")
    assert _imports_the_trial(fake, reaching)
    fake.write_text("from wftools import other\n", encoding="utf-8")
    assert not _imports_the_trial(fake, reaching)


def test_every_module_of_tests_that_imports_the_trial_has_its_ports_free() -> None:
    """The fixture ``door_ports_free`` covers each module that reaches ``wftools.production``."""
    reaching = reaching_the_trial(Path(production.__file__).parent)
    found = {
        path.stem
        for path in Path(__file__).parent.glob("test_*.py")
        if _imports_the_trial(path, reaching)
    }
    assert "test_production" in found
    assert "test_chartupgrade_serving" in found
    assert found <= set(TRIAL_MODULES), sorted(found - set(TRIAL_MODULES))


def test_the_trial_says_the_holders_before_it_starts_the_door(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    asked: list[tuple[list[str], int]] = []

    def read(command: list[str]) -> tuple[int, str]:
        asked.append((command, len(docker.ran)))
        return docker.read(command)

    fake = FakePlatform(realm_routes())
    production.main(GIVEN, docker.run, read, platform_sender(fake))
    assert "listening on 80, 443" in capsys.readouterr().out
    report = next(before for command, before in asked if productionport.is_report(command))
    assert report == next(i for i, command in enumerate(docker.ran) if "up" in command)


def run_door(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *held: int
) -> tuple[Mapping[str, str], list[str]]:
    """Start the door of a host that listens on ``held``, the Compose failing at ``up``.

    Return the environment the commands of Compose run on, and the command ``up``.
    """
    listeners = table(tmp_path, "held", *[(ANY4, port, "0A") for port in held])
    monkeypatch.setattr(productionport, "TABLES", (listeners,))
    docker = Docker(up=1)
    seen: list[Mapping[str, str]] = []

    def commands(setting: Mapping[str, str]) -> tuple[Run, production.Read]:
        seen.append(setting)
        return docker.run, docker.read

    platform = production.platform_of(GIVEN)
    extras = (platform_sender(FakePlatform(realm_routes())), None)
    assert production.hold(dict(GIVEN), "tag", platform, commands, extras) == 1
    return seen[-1], next(command for command in docker.ran if "up" in command)


def test_a_https_port_the_host_holds_is_told_to_compose_and_to_the_address(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    setting, up = run_door(tmp_path, monkeypatch, 443)
    chosen = int(setting["WATERFALL_HTTPS_PORT"])
    assert not EPHEMERAL[0] <= chosen <= EPHEMERAL[1]
    assert "WATERFALL_HTTP_PORT" not in setting
    assert "up" in up
    out = capsys.readouterr().out
    assert f"at https://{PLATFORM_DOMAIN}:{chosen}\n" in out
    assert f"publishes HTTPS on {chosen}" in out


def test_a_http_port_the_host_holds_is_told_to_compose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    setting, _ = run_door(tmp_path, monkeypatch, 80)
    chosen = int(setting["WATERFALL_HTTP_PORT"])
    assert not EPHEMERAL[0] <= chosen <= EPHEMERAL[1]
    assert "WATERFALL_HTTPS_PORT" not in setting
    out = capsys.readouterr().out
    assert f"publishes HTTP on {chosen}" in out
    assert f"at https://{PLATFORM_DOMAIN}\n" in out


def test_both_ports_held_are_replaced_by_two_ports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setting, _ = run_door(tmp_path, monkeypatch, 80, 443)
    assert setting["WATERFALL_HTTPS_PORT"] != setting["WATERFALL_HTTP_PORT"]


def test_the_ports_are_chosen_after_the_images_are_made(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    log: list[str] = []
    listing = productionport.listening

    def images(*_: object) -> tuple[dict[str, str], dict[str, str]]:
        log.append("images")
        return {}, {}

    def listed(tables: Sequence[Path] | None = None) -> set[int] | None:
        log.append("choice")
        return listing(tables)

    monkeypatch.setattr(trialregistry, "local_images", images)
    monkeypatch.setattr(productionport, "listening", listed)
    docker = Docker(up=1)
    production.main(GIVEN, docker.run, docker.read, platform_sender(FakePlatform(realm_routes())))
    assert log[0] == "images"
    assert "choice" in log
