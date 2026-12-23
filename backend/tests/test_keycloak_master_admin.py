# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The administrator ``admin`` of the realm master, held by the application of the realm (US-5060).

Keycloak makes it at its first start alone, on an empty database; ``keycloak-realm``
(``deploy/keycloak/realm-service.sh``) makes it again, with its role, whenever it applies the realm
and finds it missing, then gives it the password of the installation. Played on the Keycloak of the
service platform by ``make test-keycloak``, which names the container of ``keycloak-realm``
(``WATERFALL_TEST_KEYCLOAK_REALM_CONTAINER``): the account is removed, the realm is asked again as
the service of the restoration asks it, by a request in the folder they share, and the account
signs in again. No other test runs meanwhile; the tokens of the other modules are their own.
"""

import subprocess
import time
from uuid import uuid4

import httpx2
import pytest
from test_keycloak_platform import ADDRESS_VARIABLE, ADMIN_CREDENTIAL_VARIABLE, required

pytestmark = pytest.mark.keycloak

REALM_CONTAINER_VARIABLE = "WATERFALL_TEST_KEYCLOAK_REALM_CONTAINER"
ADMINISTRATOR = "admin"
# The folder of the requests, in the container of keycloak-realm (WATERFALL_REALM_REQUESTS).
REQUESTS = "/realm-requests"
# How long the realm takes to be applied again, the files of the development platform included:
# some forty seconds measured; three minutes at most.
PATIENCE = 180


def signed_in() -> httpx2.Response:
    """Ask the realm master for a token of its administrator, with the password of the platform."""
    address = required(ADDRESS_VARIABLE).rstrip("/")
    return httpx2.post(
        f"{address}/realms/master/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": ADMINISTRATOR,
            "password": required(ADMIN_CREDENTIAL_VARIABLE),
        },
        timeout=30,
    )


def administration(token: str) -> httpx2.Client:
    """Reach the administration API of every realm with a token."""
    address = required(ADDRESS_VARIABLE).rstrip("/")
    headers = {"Authorization": f"Bearer {token}"}
    return httpx2.Client(base_url=f"{address}/admin/realms", headers=headers, timeout=30)


def administrator_id(realms: httpx2.Client) -> str:
    """Give the identifier of the administrator of master."""
    found = realms.get("/master/users", params={"username": ADMINISTRATOR, "exact": "true"}).json()
    assert [user["username"] for user in found] == [ADMINISTRATOR], found
    return str(found[0]["id"])


def in_realm_service(*command: str) -> subprocess.CompletedProcess[str]:
    """Run a command in the container of keycloak-realm."""
    container = required(REALM_CONTAINER_VARIABLE)
    return subprocess.run(
        ["docker", "exec", container, *command], capture_output=True, text=True, check=False
    )


def applied_again() -> str:
    """Ask keycloak-realm to apply the realm again, as the restoration does; give its answer."""
    name = f"test-{uuid4().hex}"
    asked = in_realm_service("touch", f"{REQUESTS}/{name}.request")
    assert asked.returncode == 0, asked.stderr
    deadline = time.monotonic() + PATIENCE
    while time.monotonic() < deadline:
        for outcome in ("done", "failed"):
            answer = f"{REQUESTS}/{name}.{outcome}"
            if in_realm_service("test", "-f", answer).returncode == 0:
                in_realm_service("rm", "-f", answer)
                return outcome
        time.sleep(2)
    pytest.fail(f"keycloak-realm did not answer the request {name} within {PATIENCE} s")


@pytest.mark.story("US-5060")
def test_the_administrator_of_master_removed_is_made_again_with_its_role_and_its_password() -> None:
    # « Le compte admin du royaume master et son mot de passe sont tenus par la plateforme : recréé
    # s'il manque, sans boucle de redémarrage » : the service answers the request instead of
    # stopping, and the account signs in again, an administrator of every realm.
    token = signed_in()
    assert token.status_code == 200, token.text
    with administration(token.json()["access_token"]) as realms:
        removed = realms.delete(f"/master/users/{administrator_id(realms)}")
    assert removed.status_code == 204, removed.text
    # Asked again whatever happens: the tests after this one sign in as the administrator.
    try:
        refused = signed_in()
    finally:
        outcome = applied_again()
    assert (refused.status_code, refused.json()["error"]) == (400, "invalid_grant"), refused.text
    assert outcome == "done"
    again = signed_in()
    assert again.status_code == 200, again.text
    with administration(again.json()["access_token"]) as realms:
        held = administrator_id(realms)
        roles = realms.get(f"/master/users/{held}/role-mappings/realm").json()
        assert "admin" in {role["name"] for role in roles}, roles
        # Its role holds every realm: it administers the realm of Waterfall.
        waterfall = realms.get("/waterfall")
        assert waterfall.status_code == 200, waterfall.text
