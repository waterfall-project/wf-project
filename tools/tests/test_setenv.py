# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The script that writes ``.env`` from the model of the production (US-5140b).

The model, ``production.env.example``, lists the variables alone: ``setenv.sh`` carries none, and
reads on each secret the annotation that says how it is drawn, and on each other empty variable the
one that says it is asked. Every trial works on a copy in a
temporary folder, never on the ``.env`` of the repository.
"""

import contextlib
import os
import pty
import re
import select
import shutil
import signal
import stat
import subprocess
import time
from typing import TYPE_CHECKING

import pytest
from dockerdaemon import answers

from wftools import REPOSITORY

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.story("US-5140")

COMPOSE = REPOSITORY / "deploy" / "compose"
HELPERS = REPOSITORY / "deploy" / "helm" / "waterfall" / "templates" / "_helpers.tpl"
ANNOTATION = re.compile(r"^#@ secret (\w+)\n([A-Z][A-Z0-9_]*)=", re.MULTILINE)
ACTIVE = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$", re.MULTILINE)
DIGESTS = (
    "WATERFALL_DIGEST_FRONT=sha256:" + "a" * 64 + "\n"
    "WATERFALL_DIGEST_WATERFALL=sha256:" + "b" * 64 + "\n"
    "WATERFALL_DIGEST_KEYCLOAK=sha256:" + "c" * 64 + "\n"
)
ANSWERS = {
    "WATERFALL_DOMAIN": "waterfall.example.org",
    "WATERFALL_ACME_EMAIL": "ops@example.org",
    "WATERFALL_ADMIN_EMAIL": "admin@example.org",
    "WATERFALL_CURRENCY": "EUR",
    "WATERFALL_COMPANY_NAME": "Example",
    "WATERFALL_TIME_ZONE": "Europe/Paris",
    "WATERFALL_DATABASE_CAPACITY_BYTES": "10737418240",
    "WATERFALL_STORAGE_CAPACITY_BYTES": "10737418240",
    "WATERFALL_ALERT_SMTP_HOST": "",
    "WATERFALL_ALERT_SMTP_FROM": "",
    "WATERFALL_ALERT_RECIPIENT": "",
    "WATERFALL_KEYCLOAK_SMTP_HOST": "",
    "WATERFALL_KEYCLOAK_SMTP_FROM": "",
}
DRAWN = {
    "hex24": re.compile(r"[0-9a-f]{48}"),
    "hex32": re.compile(r"[0-9a-f]{64}"),
    "base64": re.compile(r"[A-Za-z0-9+/]{43}="),
}


def model_text() -> str:
    return (COMPOSE / "production.env.example").read_text(encoding="utf-8")


def secrets() -> dict[str, str]:
    """Give the secrets of the model, each with the form its annotation gives."""
    return {name: form for form, name in ANNOTATION.findall(model_text())}


def values_of(text: str) -> dict[str, str]:
    return dict(ACTIVE.findall(text))


def values(path: Path) -> dict[str, str]:
    return values_of(path.read_text(encoding="utf-8"))


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """Copy the script and the model, beside which the ``.env`` is written."""
    for name in ("setenv.sh", "production.env.example"):
        shutil.copy(COMPOSE / name, tmp_path / name)
    (tmp_path / "digests.env").write_text(DIGESTS, encoding="utf-8")
    return tmp_path


def run(
    folder: Path,
    *arguments: str,
    given: dict[str, str] | None = None,
    stdin: str | None = None,
) -> subprocess.CompletedProcess[str]:
    environment = {
        key: item for key, item in os.environ.items() if not key.startswith("WATERFALL_")
    }
    environment.update(ANSWERS if given is None else given)
    return subprocess.run(
        ["sh", str(folder / "setenv.sh"), *arguments],
        env=environment,
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
        stdin=None if stdin is not None else subprocess.DEVNULL,
    )


def written(folder: Path) -> Path:
    done = run(folder, "-d", str(folder / "digests.env"))
    assert done.returncode == 0, done.stderr
    return folder / ".env"


def test_every_active_variable_of_the_model_is_in_the_env_written(folder: Path) -> None:
    found = values(written(folder))
    assert set(found) == set(values(folder / "production.env.example"))
    assert len(found) >= 44
    # What is commented in the model stays so: no .env line for it.
    commented = re.findall(r"^# ([A-Z][A-Z0-9_]*)=", model_text(), re.MULTILINE)
    assert commented
    assert not set(commented) & set(found)
    # The settings the model gives a value to keep it; the digests come from digests.env as is.
    assert found["WATERFALL_DEFAULT_LANGUAGE"] == "fr"
    assert found["WATERFALL_STORAGE_ACCESS_KEY"] == "GK000000000000000000000001"
    assert found["WATERFALL_DIGEST_KEYCLOAK"] == "sha256:" + "c" * 64
    assert found["WATERFALL_DOMAIN"] == "waterfall.example.org"


def test_every_secret_of_the_model_has_a_form_and_the_value_drawn_holds_it(folder: Path) -> None:
    drawn = secrets()
    assert len(drawn) == 16
    assert set(drawn.values()) == {"hex24", "hex32", "base64"}
    found = values(written(folder))
    for name, form in drawn.items():
        assert DRAWN[form].fullmatch(found[name]), name
    assert len({found[name] for name in drawn}) == len(drawn)


def test_the_secrets_written_in_a_url_are_letters_and_digits_alone() -> None:
    compose = (COMPOSE / "compose.prod.yaml").read_text(encoding="utf-8")
    inside = set(re.findall(r"://[^\s:/@]*:\$\{(WATERFALL_\w+)", compose))
    assert {"WATERFALL_POSTGRES_PASSWORD", "WATERFALL_REDIS_PASSWORD"} <= inside
    for name in inside:
        assert secrets()[name] in {"hex24", "hex32"}, name


def test_a_secret_is_never_written_on_the_output(folder: Path) -> None:
    done = run(folder, "-d", str(folder / "digests.env"))
    for value in (name for name in values(folder / ".env").values() if len(name) >= 40):
        assert value not in done.stdout + done.stderr


def test_the_env_is_written_readable_by_its_owner_alone_and_no_temporary_file_stays(
    folder: Path,
) -> None:
    env = written(folder)
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    assert sorted(path.name for path in folder.iterdir()) == [
        ".env",
        "digests.env",
        "production.env.example",
        "setenv.sh",
    ]


def test_a_second_pass_changes_no_byte_and_draws_no_secret_again(folder: Path) -> None:
    env = written(folder)
    first = env.read_bytes()
    env.chmod(0o644)
    done = run(folder, given={})
    assert done.returncode == 0, done.stderr
    assert env.read_bytes() == first
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    assert "none" in done.stdout


def test_a_variable_the_model_gained_is_added_and_the_others_are_left_alone(folder: Path) -> None:
    env = written(folder)
    before = env.read_text(encoding="utf-8")
    env.write_text(before + "WATERFALL_OF_THE_OPERATOR=kept\n", encoding="utf-8")
    kept = env.read_text(encoding="utf-8")
    model = folder / "production.env.example"
    model.write_text(
        model_text()
        + "\n# A secret a later batch adds.\n#@ secret hex32\nWATERFALL_NEW_SECRET=\n"
        + "# A setting with a value.\nWATERFALL_NEW_SETTING=7\n",
        encoding="utf-8",
    )
    done = run(folder, given={})
    assert done.returncode == 0, done.stderr
    after = env.read_text(encoding="utf-8")
    assert "WATERFALL_NEW_SECRET WATERFALL_NEW_SETTING" in done.stdout
    assert after.startswith(before)
    found = values(env)
    assert DRAWN["hex32"].fullmatch(found["WATERFALL_NEW_SECRET"])
    assert found["WATERFALL_NEW_SETTING"] == "7"
    assert found["WATERFALL_OF_THE_OPERATOR"] == "kept"
    assert [line for line in after.splitlines() if line in kept.splitlines()] == kept.splitlines()
    for name, value in values(folder / ".env").items():
        if name in secrets():
            assert value == values_of(kept)[name]


def test_a_value_that_is_missing_stops_the_script_naming_it_without_a_terminal(
    folder: Path,
) -> None:
    given = {name: value for name, value in ANSWERS.items() if name != "WATERFALL_DOMAIN"}
    done = run(folder, "-d", str(folder / "digests.env"), given=given)
    assert done.returncode != 0
    assert "WATERFALL_DOMAIN" in done.stderr
    assert not (folder / ".env").exists()
    assert not list(folder.glob(".env.*"))


def test_a_secret_without_annotation_stops_the_script_naming_it(folder: Path) -> None:
    model = folder / "production.env.example"
    model.write_text(
        model_text().replace(
            "#@ secret hex24\nWATERFALL_REDIS_PASSWORD", "WATERFALL_REDIS_PASSWORD"
        )
    )
    done = run(folder, "-d", str(folder / "digests.env"))
    assert done.returncode != 0
    assert "WATERFALL_REDIS_PASSWORD" in done.stderr
    assert not (folder / ".env").exists()


def test_every_empty_variable_of_the_model_carries_an_annotation() -> None:
    """The script guesses no secret from a name: the model annotates each variable it leaves empty.

    ``#@ secret <form>`` says a secret to draw, ``#@ ask`` a value to ask that is no secret (#6953,
    decision of the author of 2026-12-20). A variable the model gives a value, or comments out,
    needs none.
    """
    lines = model_text().splitlines()
    empty = [index for index, line in enumerate(lines) if re.fullmatch(r"[A-Z][A-Z0-9_]*=", line)]
    assert len(empty) >= 30
    bare = [
        lines[index]
        for index in empty
        if index == 0 or not re.fullmatch(r"#@ (secret (hex24|hex32|base64)|ask)", lines[index - 1])
    ]
    assert bare == []


def test_a_variable_without_annotation_is_not_taken_for_a_secret_nor_asked_by_its_name(
    folder: Path,
) -> None:
    # No suffix of a name decides: a passphrase, a credential or a URL that carries a password
    # stops the script like any empty variable left bare, and is never asked in clear.
    model = folder / "production.env.example"
    model.write_text(
        model_text() + "\n# A later batch.\nWATERFALL_BACKUP_CREDENTIALS=\n", encoding="utf-8"
    )
    given = {**ANSWERS, "WATERFALL_BACKUP_CREDENTIALS": "given-anyway"}
    done = run(folder, "-d", str(folder / "digests.env"), given=given)
    assert done.returncode != 0
    assert "WATERFALL_BACKUP_CREDENTIALS" in done.stderr
    assert "#@ ask" in done.stderr
    assert not (folder / ".env").exists()
    # The secrets alone stop on it too, rather than leave the Secret of the chart short of one.
    other = run(folder, "-s", str(folder / "secrets.env"), given={})
    assert other.returncode != 0
    assert "WATERFALL_BACKUP_CREDENTIALS" in other.stderr


def test_a_variable_annotated_ask_is_asked_whatever_its_name(folder: Path) -> None:
    model = folder / "production.env.example"
    model.write_text(
        model_text() + "\n# A later batch.\n#@ ask\nWATERFALL_BACKUP_CREDENTIALS=\n",
        encoding="utf-8",
    )
    given = {**ANSWERS, "WATERFALL_BACKUP_CREDENTIALS": "given"}
    done = run(folder, "-d", str(folder / "digests.env"), given=given)
    assert done.returncode == 0, done.stderr
    assert values(folder / ".env")["WATERFALL_BACKUP_CREDENTIALS"] == "given"
    # Not a secret: the file of the secrets alone does not carry it.
    target = folder / "secrets.env"
    assert run(folder, "-s", str(target), given={}).returncode == 0
    assert "WATERFALL_BACKUP_CREDENTIALS" not in values(target)


def test_an_annotation_the_script_does_not_know_is_refused(folder: Path) -> None:
    model = folder / "production.env.example"
    model.write_text(model_text().replace("#@ ask\n", "#@ askk\n", 1), encoding="utf-8")
    done = run(folder, "-d", str(folder / "digests.env"))
    assert done.returncode != 0
    assert "#@ askk" in done.stderr
    assert not (folder / ".env").exists()


def test_without_digests_and_a_terminal_the_script_names_the_empty_values_it_lacks(
    folder: Path,
) -> None:
    done = run(folder, given={})
    assert done.returncode != 0
    assert "WATERFALL_DOMAIN" in done.stderr
    assert "WATERFALL_DIGEST_FRONT" in done.stderr


def test_the_secrets_alone_hold_the_keys_the_chart_attends(folder: Path) -> None:
    target = folder / "secrets.env"
    done = run(folder, "-s", str(target), given={})
    assert done.returncode == 0, done.stderr
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    helpers = HELPERS.read_text(encoding="utf-8")
    block = re.search(r'define "waterfall.secretKeys" -\}\}\n(.*?)\n\{\{-', helpers, re.DOTALL)
    assert block
    keys = set(block.group(1).split())
    assert len(keys) >= 15
    assert keys <= set(values(target))
    # Nothing but secrets, so that the settings of the chart stay in its values.
    assert set(values(target)) == set(secrets())
    # Run again on the file, it keeps them.
    first = target.read_bytes()
    assert run(folder, "-s", str(target), given={}).returncode == 0
    assert target.read_bytes() == first


def test_a_last_line_without_a_line_break_is_kept_and_a_secret_is_not_drawn_again(
    folder: Path,
) -> None:
    env = folder / ".env"
    kept = "keptvalue"
    env.write_bytes(f"WATERFALL_POSTGRES_PASSWORD={kept}".encode())
    done = run(folder, "-d", str(folder / "digests.env"))
    assert done.returncode == 0, done.stderr
    assert values(env)["WATERFALL_POSTGRES_PASSWORD"] == kept


def test_a_digests_file_without_a_final_line_break_is_read_whole(folder: Path) -> None:
    digests = folder / "digests.env"
    digests.write_text(DIGESTS.rstrip("\n"), encoding="utf-8")
    found = values(written(folder))
    assert found["WATERFALL_DIGEST_KEYCLOAK"] == "sha256:" + "c" * 64


def test_nothing_is_traced_so_that_no_secret_goes_out_under_sh_x(folder: Path) -> None:
    environment = {k: v for k, v in os.environ.items() if not k.startswith("WATERFALL_")}
    environment.update(ANSWERS)
    done = subprocess.run(
        ["sh", "-x", str(folder / "setenv.sh"), "-d", str(folder / "digests.env")],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )
    assert done.returncode == 0, done.stderr
    for name in secrets():
        value = values(folder / ".env")[name]
        assert value not in done.stdout + done.stderr, name


def test_what_the_model_does_not_name_stays_at_the_end_and_a_pass_changes_no_byte(
    folder: Path,
) -> None:
    env = written(folder)
    kept = "# a note of the operator\nexport FOO=2\nlowercase=1\n\nWATERFALL_OF_THE_OPERATOR=kept\n"
    env.write_text(env.read_text(encoding="utf-8") + kept, encoding="utf-8")
    first_pass = run(folder, given={})
    assert first_pass.returncode == 0, first_pass.stderr
    once = env.read_text(encoding="utf-8")
    assert once.endswith(kept)
    assert run(folder, given={}).returncode == 0
    assert env.read_text(encoding="utf-8") == once


def test_a_value_with_a_line_break_is_refused_naming_the_variable_alone(folder: Path) -> None:
    given = {**ANSWERS, "WATERFALL_DOMAIN": "a.example.org\nWATERFALL_INJECTED=1"}
    done = run(folder, "-d", str(folder / "digests.env"), given=given)
    assert done.returncode != 0
    assert "WATERFALL_DOMAIN" in done.stderr
    assert "INJECTED" not in done.stderr
    assert not (folder / ".env").exists()
    assert not list(folder.glob(".env.*"))


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_a_signal_leaves_no_temporary_file_and_a_status_that_is_not_zero(
    folder: Path, signum: signal.Signals
) -> None:
    environment = {k: v for k, v in os.environ.items() if not k.startswith("WATERFALL_")}
    environment.update(ANSWERS)
    # A stand-in for openssl: it tells it has been reached, then waits, so that the signal comes
    # while the temporary file exists.
    fake = folder / "bin"
    fake.mkdir()
    witness = folder / "reached"
    (fake / "openssl").write_text(f'#!/bin/sh\n: > "{witness}"\nexec sleep 30\n', encoding="utf-8")
    (fake / "openssl").chmod(0o755)
    environment["PATH"] = f"{fake}:{environment['PATH']}"
    process = subprocess.Popen(
        ["sh", str(folder / "setenv.sh"), "-d", str(folder / "digests.env")],
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 20
        while not witness.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert witness.exists()
        assert list(folder.glob(".env.*"))
        os.killpg(process.pid, signum)
        assert process.wait(timeout=5) == 128 + signum
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
    assert not list(folder.glob(".env.*"))
    assert not (folder / ".env").exists()


def test_an_extra_positional_argument_is_refused(folder: Path) -> None:
    done = run(folder, "-d", str(folder / "digests.env"), "stray")
    assert done.returncode != 0
    assert "usage" in done.stderr
    assert not (folder / ".env").exists()


def test_a_variable_set_but_empty_in_the_environment_is_given_and_not_asked(folder: Path) -> None:
    given = {**ANSWERS, "WATERFALL_ALERT_SMTP_HOST": ""}
    done = run(folder, "-d", str(folder / "digests.env"), given=given)
    assert done.returncode == 0, done.stderr
    assert values(folder / ".env")["WATERFALL_ALERT_SMTP_HOST"] == ""


class Terminal:
    """What a script run on a pseudo-terminal showed, and how it ended."""

    def __init__(self, shown: str, returncode: int) -> None:
        self.shown = shown
        self.returncode = returncode


def run_on_terminal(
    folder: Path,
    *arguments: str,
    given: dict[str, str],
    replies: dict[str, str],
) -> Terminal:
    """Run the script with a terminal as input, answering each question by its variable name.

    A question is ``NAME= `` at the end of what the script showed; a name without a reply gets an
    empty answer.
    """
    environment = {k: v for k, v in os.environ.items() if not k.startswith("WATERFALL_")}
    environment.update(given)
    leader, follower = pty.openpty()
    process = subprocess.Popen(
        ["sh", str(folder / "setenv.sh"), *arguments],
        env=environment,
        stdin=follower,
        stdout=follower,
        stderr=follower,
        start_new_session=True,
    )
    os.close(follower)
    shown = ""
    deadline = time.monotonic() + 30
    try:
        while time.monotonic() < deadline:
            ready, _, _ = select.select([leader], [], [], 0.2)
            if ready:
                try:
                    chunk = os.read(leader, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                shown += chunk.decode("utf-8", "replace").replace("\r", "")
            asked = re.search(r"([A-Z][A-Z0-9_]*)= $", shown)
            if asked:
                os.write(leader, (replies.get(asked.group(1), "") + "\n").encode())
                shown += "\n"
            elif process.poll() is not None and not ready:
                break
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        os.close(leader)
    return Terminal(shown, process.returncode)


def test_a_question_asked_on_a_terminal_shows_the_comment_and_writes_the_reply(
    folder: Path,
) -> None:
    done = run_on_terminal(
        folder,
        "-d",
        str(folder / "digests.env"),
        given={},
        replies=ANSWERS,
    )
    assert done.returncode == 0, done.shown
    assert "WATERFALL_DOMAIN= " in done.shown
    assert values(folder / ".env")["WATERFALL_DOMAIN"] == "waterfall.example.org"
    assert values(folder / ".env")["WATERFALL_CURRENCY"] == "EUR"
    # A variable the model comments out is not a comment of a question.
    assert not re.search(r"^# [A-Z][A-Z0-9_]*=", done.shown, re.MULTILINE)
    # The comment of the model stands above the question, as the model says it.
    above = done.shown.split("WATERFALL_DOMAIN= ")[0]
    model = model_text()
    before = model.split("WATERFALL_DOMAIN=")[0].rstrip("\n").splitlines()
    first = [line for line in before if not line.startswith("#@ ")][-1]
    assert first in above
    assert "#@" not in done.shown
    for secret in secrets():
        assert values(folder / ".env")[secret] not in done.shown


@pytest.mark.skipif(not answers(), reason="no docker daemon answers")
def test_compose_accepts_the_env_written(folder: Path) -> None:
    written(folder)
    for name in ("compose.prod.yaml", "Caddyfile.prod"):
        shutil.copy(COMPOSE / name, folder / name)
    done = subprocess.run(
        ["docker", "compose", "-f", "compose.prod.yaml", "config", "--quiet"],
        cwd=folder,
        env={key: item for key, item in os.environ.items() if not key.startswith("WATERFALL_")},
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
