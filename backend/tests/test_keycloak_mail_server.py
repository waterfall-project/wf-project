# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The mail server of the realm is the deployment's, given with the realm (US-5620).

``realm-service.sh`` gives it to the realm at each application, from WATERFALL_KEYCLOAK_SMTP_*. The
realm is applied here as the Job of the chart applies it, ``realm-service --once``, in the container
of ``keycloak-realm`` of the service platform, with other values of these variables for that one
command; asked again in the end, the service gives back the server of the platform, Mailpit. The
password is read in the database of Keycloak, as its API never says it, and searched in what the
applications say and in the log of the container ``keycloak``. Then the commands of
``deploy/compose/README.md`` are played as they are written there: those of « Administrer
Keycloak », and the one that reads the mail server in place before an upgrade (« Mettre à jour »).
Run by ``make test-keycloak``; no other test runs meanwhile.
"""

import json
import re
import secrets
import subprocess
import textwrap
import time
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import text
from test_keycloak_door import (
    GIVE_BACK,
    KEYCLOAK_CONTAINER_VARIABLE,
    REFUSED_REALM,
    WRITE,
    in_realm_container,
)
from test_keycloak_master_admin import applied_again
from test_keycloak_platform import administering, required
from witness_template import TEST_DATABASE_VARIABLE

from waterfall.platform.database import create_database_engine, engine_url

if TYPE_CHECKING:
    from collections.abc import Iterator

pytestmark = [pytest.mark.keycloak, pytest.mark.story("US-5620")]

README = Path(__file__).resolve().parents[2] / "deploy" / "compose" / "README.md"
PREFIX = "WATERFALL_KEYCLOAK_SMTP_"
MAILPIT = {"host": "mailpit", "port": "1025", "starttls": "false", "ssl": "false", "auth": "false"}
# What a shell, YAML, JSON or keycloak-config-cli would read as something else.
HARD = "{ s\"e'c\\ret $(env:HOME) ${x} $$ #a: b é€😀 "
KEPT = text(
    "SELECT realm_smtp_config.name, realm_smtp_config.value FROM realm_smtp_config"
    " JOIN realm ON realm.id = realm_smtp_config.realm_id WHERE realm.name = 'waterfall'"
)
# What the shell of the notice leaves in the temporary folders it made: nothing.
LEFT = "find /tmp/tmp.* -type f 2>/dev/null; true"


@pytest.fixture
def platform_server() -> Iterator[None]:
    """Give the realm back the server of the platform after the test, whatever happens."""
    yield
    outcome = applied_again()
    # The mark of the service that its realm is applied, which a run beside it removes.
    in_realm_container("sh", "-c", "touch /tmp/realm-applied")
    assert outcome == "done"
    assert {name: value for name, value in kept().items() if name != "from"} == MAILPIT


def kept() -> dict[str, str]:
    """Read the mail server of the realm in the database of Keycloak, its password included."""
    url = engine_url(required(TEST_DATABASE_VARIABLE)).set(database="keycloak")
    engine = create_database_engine(url.render_as_string(hide_password=False))
    try:
        with engine.connect() as connection:
            return {str(name): str(value) for name, value in connection.execute(KEPT)}
    finally:
        engine.dispose()


def logged(since: int) -> str:
    """Return what the container of Keycloak has written in its log since a second."""
    container = required(KEYCLOAK_CONTAINER_VARIABLE)
    said = subprocess.run(
        ["docker", "logs", "--since", str(since), container],
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    assert said.returncode == 0, said.stderr
    return said.stdout + said.stderr


def applied_once(files: str | None = None, **server: str) -> subprocess.CompletedProcess[str]:
    """Apply the realm, or ``files``, once, with the variables of the mail server given."""
    environment = {f"{PREFIX}{name}": value for name, value in server.items()}
    if files is not None:
        environment["WATERFALL_REALM_FILES"] = files
    return in_realm_container(
        *("/opt/keycloak/bin/realm-service", "--once", "/opt/keycloak/bin/apply-realm"),
        environment=environment,
    )


@pytest.mark.heavy
@pytest.mark.usefixtures("platform_server")
def test_the_realm_has_the_server_of_the_deployment_then_another_then_none() -> None:
    # « le royaume appliqué porte le serveur, une seconde application le remplace, et un royaume
    # sans hôte n'en porte pas »
    since = int(time.time())
    first = applied_once(HOST="smtp.example.test:587", REQUIRE_TLS="true", USER="u", PASSWORD=HARD)
    assert first.returncode == 0, first.stderr[-3000:]
    server = kept()
    assert server.pop("from") == "waterfall@waterfall.test"
    assert server == {
        "host": "smtp.example.test",
        "port": "587",
        "starttls": "true",
        "ssl": "false",
        "auth": "true",
        "user": "u",
        "password": HARD,
    }
    # « le mot de passe n'est écrit dans aucun journal »
    assert "ret $(env" not in first.stdout + first.stderr
    assert "ret $(env" not in logged(since)
    second = applied_once(HOST="other.example.test:465", REQUIRE_TLS="true")
    assert second.returncode == 0, second.stderr[-3000:]
    # Whole: nothing of the first is left, neither its user nor its password.
    server = kept()
    assert server.pop("from") == "waterfall@waterfall.test"
    assert server == {
        "host": "other.example.test",
        "port": "465",
        "starttls": "false",
        "ssl": "true",
        "auth": "false",
    }
    none = applied_once(HOST="")
    assert none.returncode == 0, none.stderr[-3000:]
    assert kept() == {}


@pytest.mark.usefixtures("platform_server")
def test_a_setting_or_a_realm_refused_leaves_the_server_and_says_no_password() -> None:
    before = kept()
    unsaid = secrets.token_hex(16)
    since = int(time.time())
    incomplete = applied_once(HOST="smtp.example.test:587", FROM="", USER="u", PASSWORD=unsaid)
    assert incomplete.returncode == 2
    assert f"{PREFIX}FROM must be an e-mail address" in incomplete.stderr
    # A realm Keycloak refuses (400), and a file keycloak-config-cli cannot read: what they say is
    # copied to the log.
    said = incomplete.stderr
    for content in (REFUSED_REALM, "realm: [waterfall\n"):
        written = in_realm_container("sh", "-c", WRITE, given=content)
        assert written.returncode == 0, written.stderr
        file = written.stdout.strip()
        try:
            refused = applied_once(f"file:{file}", HOST="h.test:25", USER="u", PASSWORD=unsaid)
        finally:
            in_realm_container("sh", "-c", GIVE_BACK, "sh", file)
        assert refused.returncode == 2, refused.stderr[-3000:]
        said += refused.stdout + refused.stderr
    assert unsaid not in said
    assert unsaid not in logged(since)
    assert kept() == before


def section(title: str) -> str:
    """Return a section of the notice of the Compose."""
    written = README.read_text(encoding="utf-8")
    found = re.search(rf"^## {title}\n(.*?)^## ", written, re.MULTILINE | re.DOTALL)
    assert found is not None, title
    return found.group(1)


def notice() -> str:
    """Return what « Administrer Keycloak » has the operator type in the container."""
    blocks = re.findall(
        r"^```sh\n(.*?)^```", section("Administrer Keycloak"), re.MULTILINE | re.DOTALL
    )
    opening, *typed = blocks
    assert opening == "docker compose -f compose.prod.yaml exec keycloak-realm bash\n"
    return "".join(typed)


def test_the_commands_of_the_notice_change_a_setting_of_the_realm_and_leave_no_session() -> None:
    # « la voie sans navigateur, kcadm.sh dans le conteneur, que le lot éprouve sur un réglage du
    # royaume »
    typed = notice()
    assert "update realms/waterfall -s adminEventsEnabled=true" in typed
    with administering() as realm:
        before = realm.get("").json()["adminEventsEnabled"]
        assert before is False
        try:
            done = in_realm_container("bash", given=typed)
            assert done.returncode == 0, done.stderr
            assert '"adminEventsEnabled" : false' in done.stdout
            assert realm.get("").json()["adminEventsEnabled"] is True
        finally:
            realm.put("", json={"adminEventsEnabled": before})
    left = in_realm_container("sh", "-c", LEFT)
    assert left.stdout == ""


def test_the_commands_the_notice_names_beside_its_blocks_work_in_the_session_prepared() -> None:
    prose = section("Administrer Keycloak")
    named = [
        "/opt/keycloak/bin/kcadm.sh help",
        "/opt/keycloak/bin/kcadm.sh help update",
        "kcadm update <ressource> -m -f -",
    ]
    for command in named:
        assert f"`{command}`" in prose, command
    preparation, work = notice().split("kcadm get ", 1)
    assert work.endswith("exit\n")
    # The session is opened again by the last line of the preparation, as the notice says.
    reopening = preparation.rstrip("\n").splitlines()[-1]
    assert "config credentials" in reopening
    extract = '{"adminEventsEnabled": true}'
    update = named[2].replace("<ressource>", "realms/waterfall")
    typed = "\n".join(
        ["set -e", preparation, *named[:2], f"{update} <<< '{extract}'", reopening, "exit", ""]
    )
    with administering() as realm:
        before = realm.get("").json()
        try:
            done = in_realm_container("bash", given=typed)
            assert done.returncode == 0, done.stderr
            assert "kcadm.sh update" in done.stdout
            after = realm.get("").json()
            assert after["adminEventsEnabled"] is True
            # Merged in the realm, which keeps the rest.
            assert after["passwordPolicy"] == before["passwordPolicy"]
        finally:
            realm.put("", json={"adminEventsEnabled": before["adminEventsEnabled"]})


@pytest.mark.usefixtures("platform_server")
def test_the_command_of_the_upgrade_reads_what_the_next_application_takes_away() -> None:
    opening = r"docker compose -f compose\.prod\.yaml exec keycloak-realm bash -c '"
    step = re.search(
        rf"^ *```sh\n( *{opening}.*?)^ *```",
        section("Mettre à jour"),
        re.MULTILINE | re.DOTALL,
    )
    assert step is not None
    script = textwrap.dedent(step.group(1)).split("bash -c '", 1)[1].rstrip()
    assert script.endswith("'")
    lost = {
        "fromDisplayName": "Waterfall",
        "replyTo": "reply@waterfall.test",
        "replyToDisplayName": "Reply",
        "envelopeFrom": "bounce@waterfall.test",
    }
    with administering() as realm:
        server = realm.get("").json()["smtpServer"]
        assert realm.put("", json={"smtpServer": {**server, **lost}}).status_code == 204
    read = in_realm_container("bash", "-c", script[:-1])
    assert read.returncode == 0, read.stderr
    assert json.loads(read.stdout)["smtpServer"] == {**server, **lost}
    assert in_realm_container("sh", "-c", LEFT).stdout == ""
    assert applied_once(HOST="mailpit:1025", REQUIRE_TLS="false").returncode == 0
    assert set(kept()).isdisjoint(lost)
