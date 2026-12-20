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
from test_keycloak_master_admin import (
    REALM_CONTAINER_VARIABLE,
    administration,
    applied_again,
    signed_in,
)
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
# application removes every one it finds whose identifier does not say it was made in the last
# fifteen minutes, as this one's does not.
TEMPORARY = "waterfall-realm-"


def applied_with(reset_password: str) -> str:
    """Apply the realm in the container of keycloak-realm, ``VARIABLE`` being ``reset_password``.

    Give the temporary administrator it was applied as, which it leaves in master.
    """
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
    return client


def temporaries() -> list[str]:
    """Give the temporary administrators of master, as its administrator reads its clients."""
    token = signed_in()
    assert token.status_code == 200, token.text
    with administration(token.json()["access_token"]) as realms:
        found = realms.get("/master/clients", params={"clientId": TEMPORARY, "search": "true"})
    assert found.status_code == 200, found.text
    identifiers = (str(client["clientId"]) for client in found.json())
    return [identifier for identifier in identifiers if identifier.startswith(TEMPORARY)]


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
        temporary = applied_with("false")
        left = temporaries()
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
    # #6811: the one this test made, which it saw, is removed by the application asked again.
    assert temporary in left
    assert temporaries() == []
    with administering() as realm:
        assert realm.get("").json()["resetPasswordAllowed"] is True
    assert FORGOTTEN_LINK.search(front_login_page(Browser()).text)
