# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""« Mot de passe oublié » is a variable of the deployment, read by the realm file (US-5060).

The realm file, ``deploy/keycloak/realm/waterfall.yaml``, says
``resetPasswordAllowed: $(env:WATERFALL_KEYCLOAK_RESET_PASSWORD)``. The realm is applied again here
with the variable false in the environment of the application, as a production without the
variable would, and the login page of the front carries no link to the page of a forgotten
password; then it is applied again as the platform says, true. Played on the Keycloak of the
service platform by ``make test-keycloak``, which names the container of ``keycloak-realm``. The
environment of that container is not changed — it would be recreated —: the application is run in
it by ``docker exec``, under a temporary administrator made as ``realm-service.sh`` makes it, with
the variable given to that one command alone; the next application removes the temporary
administrator, whatever happens. No other test runs meanwhile.
"""

import secrets
import subprocess
from uuid import uuid4

import pytest
from test_keycloak_master_admin import REALM_CONTAINER_VARIABLE, applied_again
from test_keycloak_platform import (
    FORGOTTEN_LINK,
    Browser,
    administering,
    front_login_page,
    required,
)

pytestmark = pytest.mark.keycloak

VARIABLE = "WATERFALL_KEYCLOAK_RESET_PASSWORD"
# What the identifier of a temporary administrator begins with in realm-service.sh: the next
# application removes every one it finds.
TEMPORARY = "waterfall-realm-"


def applied_with(reset_password: str) -> None:
    """Apply the realm in the container of keycloak-realm, ``VARIABLE`` being ``reset_password``."""
    client = f"{TEMPORARY}{uuid4().hex[:12]}"
    secret = secrets.token_hex(32)
    made = in_realm_service_env(
        {"TEMPORARY_ID": client, "TEMPORARY_SECRET": secret},
        "/opt/keycloak/bin/kc.sh",
        "bootstrap-admin",
        "service",
        "--optimized",
        "--no-prompt",
        "--client-id:env=TEMPORARY_ID",
        "--client-secret:env=TEMPORARY_SECRET",
    )
    assert made.returncode == 0, (made.stdout[-2000:], made.stderr[-2000:])
    applied = in_realm_service_env(
        {
            "KEYCLOAK_GRANTTYPE": "client_credentials",
            "KEYCLOAK_CLIENTID": client,
            "KEYCLOAK_CLIENTSECRET": secret,
            VARIABLE: reset_password,
        },
        "/bin/sh",
        "-c",
        "unset KEYCLOAK_USER KEYCLOAK_PASSWORD; exec /opt/keycloak/bin/apply-realm",
    )
    assert applied.returncode == 0, (applied.stdout[-2000:], applied.stderr[-2000:])


def in_realm_service_env(
    environment: dict[str, str], *command: str
) -> subprocess.CompletedProcess[str]:
    """Run a command in the container of keycloak-realm, with more variables than its own."""
    container = required(REALM_CONTAINER_VARIABLE)
    flags = [flag for name, value in environment.items() for flag in ("-e", f"{name}={value}")]
    return subprocess.run(
        ["docker", "exec", *flags, container, *command],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.story("US-5060")
def test_the_login_page_has_no_forgotten_password_link_when_the_variable_is_false() -> None:
    # « Sans la variable, la page de connexion ne porte pas le lien de réinitialisation » : the
    # realm file reads WATERFALL_KEYCLOAK_RESET_PASSWORD. The platform says true, and the page has
    # the link; applied with the variable false, the realm refuses it and the page has none; applied
    # again as the platform says, it is back.
    with administering() as realm:
        assert realm.get("").json()["resetPasswordAllowed"] is True
    assert FORGOTTEN_LINK.search(front_login_page(Browser()).text)
    try:
        applied_with("false")
        with administering() as realm:
            setting = realm.get("").json()["resetPasswordAllowed"]
        withheld = front_login_page(Browser())
    finally:
        # Asked again whatever happens: the tests after this one need the link, and no temporary
        # administrator must stay.
        outcome = applied_again()
    assert setting is False
    assert 'id="kc-form-login"' in withheld.text, withheld.text
    assert "reset-credentials" not in withheld.text
    assert outcome == "done"
    with administering() as realm:
        assert realm.get("").json()["resetPasswordAllowed"] is True
    assert FORGOTTEN_LINK.search(front_login_page(Browser()).text)
