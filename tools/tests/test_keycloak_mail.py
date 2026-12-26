# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The mail server of the realm is the deployment's, by WATERFALL_KEYCLOAK_SMTP_* (US-5620).

``deploy/keycloak/mail-server.sh`` makes it from the variables, or refuses them, naming the one that
is wrong; ``realm-service.sh`` holds them before anything is applied, then gives the server to the
realm by the input of kcadm. Played here over the fake Keycloak of ``test_production_keycloak.py``;
on a true one by ``backend/tests/test_keycloak_mail_server.py``, and the chart's side in
``test_chartkeycloakmail.py``.
"""

import json
import os
import subprocess
from typing import TYPE_CHECKING, Any

import pytest
from test_production_keycloak import (
    COMPOSE,
    ISOLATED,
    KEYCLOAK,
    Service,
    realm_environment,
    section,
)

from wftools import REPOSITORY

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.story("US-5620")

PREFIX = "WATERFALL_KEYCLOAK_SMTP_"
HOST, FROM, TLS, USER, PASSWORD = (
    f"{PREFIX}{name}" for name in ("HOST", "FROM", "REQUIRE_TLS", "USER", "PASSWORD")
)
SERVER = {HOST: "smtp.example.test:587", FROM: "waterfall@example.test"}
# What a file of settings, a shell, YAML or keycloak-config-cli would read as something else.
HARD = "{ s\"e'c\\ret $(env:HOME) ${x} $$ #a: b é€😀 "


def made(**given: str) -> subprocess.CompletedProcess[str]:
    """Run the script with the variables given, and nothing else of the environment."""
    return subprocess.run(
        [str(KEYCLOAK / "mail-server.sh")],
        env={"PATH": os.environ["PATH"], **given},
        capture_output=True,
        text=True,
        check=False,
    )


def server(**given: str) -> dict[str, Any]:
    """Return the mail server the script makes from ``SERVER`` and the variables given over it."""
    done = made(**{**SERVER, **given})
    assert done.returncode == 0, done.stderr
    representation = json.loads(done.stdout)
    assert list(representation) == ["smtpServer"]
    return dict(representation["smtpServer"])


def test_a_server_that_asks_nothing_is_reached_in_tls_unless_the_deployment_says_no() -> None:
    plain = {
        "host": "smtp.example.test",
        "port": "587",
        "from": "waterfall@example.test",
        "starttls": "true",
        "ssl": "false",
        "auth": "false",
    }
    assert server() == plain
    # The Compose gives every variable, empty when .env lacks it.
    assert server(**{TLS: "true", USER: "", PASSWORD: ""}) == plain
    assert server(**{TLS: "false"}) == {**plain, "starttls": "false"}
    # TLS from the first byte on 465, as Alertmanager reaches the server of the alerts.
    assert server(**{HOST: "smtp.example.test:465"}) == {
        **plain,
        "port": "465",
        "starttls": "false",
        "ssl": "true",
    }


def test_the_user_and_the_password_arrive_whole_whatever_they_hold() -> None:
    found = server(**{USER: "re lay@example.test", PASSWORD: HARD})
    assert (found["auth"], found["user"]) == ("true", "re lay@example.test")
    assert found["password"] == HARD


def test_without_a_host_the_realm_is_given_no_server_even_with_the_rest_set() -> None:
    # « sans hôte, le royaume n'a pas de messagerie » : the host removed alone is enough.
    for rest in ({}, {FROM: SERVER[FROM], USER: "relay", PASSWORD: "x"}):
        done = made(**rest)
        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout) == {"smtpServer": {}}


REFUSED = [
    (HOST, "smtp.example.test"),
    (HOST, "smtp.example.test:0"),
    (HOST, "smtp.example.test:70000"),
    (HOST, "smtp.example.test:587\nx"),
    (HOST, 'smtp".example.test:587'),
    (FROM, ""),
    (FROM, "waterfall"),
    (FROM, "water..fall@example.test"),
    (FROM, "a@example.test,b@example.test"),
    (TLS, "yes"),
    (USER, ""),
    (USER, "re\nlay"),
    (PASSWORD, ""),
    (PASSWORD, "hidden\nhidden"),
]


@pytest.mark.parametrize(("name", "value"), REFUSED)
def test_a_value_missing_or_wrong_is_refused_naming_its_variable_and_no_password(
    name: str, value: str
) -> None:
    done = made(**{**SERVER, USER: "relay", PASSWORD: "hidden", name: value})
    assert done.returncode == 2
    assert done.stderr.startswith(f"mail-server: {name} must be ")
    assert "hidden" not in done.stderr
    assert done.stdout == ""


def test_an_incomplete_setting_is_said_before_anything_is_written_and_the_service_stays(
    tmp_path: Path,
) -> None:
    # « un réglage incomplet est refusé en nommant la variable, avant toute écriture » : a durable
    # cause, as a wrong WATERFALL_KEYCLOAK_RESET_PASSWORD.
    service = Service(tmp_path, ["0 applied"], mail={**SERVER, USER: "relay"})
    with service.started() as process:
        log = service.said("correct the cause", process)
    assert f"{PASSWORD} must be set when {USER} is" in log
    assert not (tmp_path / "asked").exists()
    assert service.runs() == 0
    done = service.once()
    assert done.returncode == 2
    assert not (tmp_path / "applied").exists()


def test_the_server_is_given_to_the_realm_by_the_input_of_kcadm_and_the_password_never_said(
    tmp_path: Path,
) -> None:
    mail = {**SERVER, USER: "relay", PASSWORD: "hidden-from-all"}
    done = Service(tmp_path, ["0 applied"], mail=mail).once()
    assert done.returncode == 0, done.stderr
    given = json.loads((tmp_path / "given").read_text(encoding="utf-8"))["smtpServer"]
    assert (given["host"], given["password"]) == ("smtp.example.test", "hidden-from-all")
    asked = (tmp_path / "asked").read_text(encoding="utf-8")
    assert "update realms/waterfall" in asked
    assert "hidden" not in asked + done.stdout + done.stderr


def test_a_server_the_realm_was_not_given_fails_the_application(tmp_path: Path) -> None:
    service = Service(tmp_path, ["0 applied"], mail=SERVER)
    kcadm = tmp_path / "kcadm"
    refusing = kcadm.read_text(encoding="utf-8").replace('cat > "$HERE/given"', "exit 1")
    kcadm.write_text(refusing, encoding="utf-8")
    done = service.once()
    assert done.returncode == 1
    assert "by a cause that may pass" in done.stderr


def test_a_forgotten_password_offered_without_a_server_is_applied_and_said(tmp_path: Path) -> None:
    warned = f"WATERFALL_KEYCLOAK_RESET_PASSWORD is true without {HOST}"
    alone = Service(tmp_path, ["0 applied"], reset="true").once()
    assert alone.returncode == 0, alone.stderr
    assert warned in alone.stderr
    served = tmp_path / "served"
    served.mkdir()
    assert warned not in Service(served, ["0 applied"], reset="true", mail=SERVER).once().stderr


def test_the_compose_gives_the_variables_and_the_model_asks_the_server_and_the_sender() -> None:
    production = realm_environment("compose.prod.yaml")
    assert {name: value for name, value in production.items() if name.startswith(PREFIX)} == {
        HOST: f"${{{HOST}:-}}",
        FROM: f"${{{FROM}:-}}",
        TLS: f"${{{TLS}:-true}}",
        USER: f"${{{USER}:-}}",
        PASSWORD: f"${{{PASSWORD}:-}}",
    }
    model = (COMPOSE / "production.env.example").read_text(encoding="utf-8")
    for name in (HOST, FROM):
        assert f"\n#@ ask\n{name}=\n" in model
    # « le mot de passe est avec les secrets »
    settings, secrets = model.split("\n# --- Secrets ---", 1)
    assert f"\n# {USER}=\n" in settings
    assert f"\n# {PASSWORD}=\n" in secrets
    # The service platform sets its own by the same variables, not by a file of its own.
    assert realm_environment("compose.service.yaml")[HOST] == "mailpit:1025"


def test_the_notices_say_the_setting_and_no_longer_promise_the_console() -> None:
    mail = section(ISOLATED.read_text(encoding="utf-8"), "Le serveur de messagerie interne")
    for name in (HOST, FROM, f"{TLS}=false", USER, PASSWORD):
        assert f"`{name}`" in mail, name
    assert "console" not in mail
    administering = section(
        (COMPOSE / "README.md").read_text(encoding="utf-8"), "Administrer Keycloak"
    )
    assert "La messagerie du royaume se règle dans `.env`" in administering
    assert "La console d'administration ne s'ouvre pas" in administering
    assert "exec keycloak-realm bash" in administering
    # Keycloak serves in HTTPS alone, under the root of the platform.
    assert "/opt/keycloak/bin/trust-root.sh" in administering
    for gone in ("compose.admin.yaml", "KC_HOSTNAME_ADMIN", "ssh -L"):
        assert gone not in administering
    # A platform whose mail server was set in Keycloak loses it, unless .env carries it before.
    upgrade = (REPOSITORY / "docs" / "exploitation" / "mise-a-jour.md").read_text(encoding="utf-8")
    said = section(upgrade, "La 0.4.1 règle la messagerie du royaume dans `.env`")
    assert "Sans hôte, la montée la retire du royaume" in said
