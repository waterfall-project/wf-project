# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An administrator's account is not taken by who changes the accounts alone, on the platform.

US-3560 (#3342): a manager of the accounts who holds ``users.read`` and ``users.write`` alone asks
for the password link of an administrator, the resending of its invitation and a new address for
it; each is refused, and the administrator still signs in with the password it had, under the
address it had. The two accounts are local accounts of the Keycloak of the platform, which each
signs in to. Run by ``make test-keycloak``, with the variables of
``test_keycloak_authentication.py``; the refusals themselves, the stand-in of the provider noting
it is not called, are tried by ``test_users_outranking.py``.
"""

from typing import TYPE_CHECKING

import pytest
from access_rows import role
from sqlalchemy import select
from test_keycloak_authentication import (
    ME,
    USERS,
    bearer,
    known,
    served_api,
    served_settings,
    service_admin,
    tokens_of,
    with_password,
)
from test_keycloak_platform import PASSWORD, Account

from waterfall.platform.audit import AuditEntry
from waterfall.platform.keycloak import Keycloak

if TYPE_CHECKING:
    from collections.abc import Iterator

    import httpx2
    from openapi_core import OpenAPI
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.keycloak

ADMINISTRATION = ("users.read", "users.write", "access_roles.read", "access_roles.write")
MANAGING = ("users.read", "users.write")


@pytest.fixture
def keycloak() -> Iterator[Keycloak]:
    """Give the client of the realm the API reaches."""
    client = Keycloak(served_settings())
    yield client
    client.close()


@pytest.fixture
def api(contract: OpenAPI, database: Database, keycloak: Keycloak) -> ContractClient:
    """Give a client of the API on the database of the test and the Keycloak of the platform."""
    return served_api(contract, database, keycloak)


@pytest.fixture
def admin() -> Iterator[httpx2.Client]:
    """Reach the administration API of the realm as the service account, as the API does."""
    with service_admin(served_settings()) as client:
        yield client


@pytest.fixture
def administrator(admin: httpx2.Client) -> Iterator[Account]:
    """Make the administrator's local account in the realm, with a password; remove it after."""
    made = with_password(admin, "Noé", "Vidal")
    yield made
    admin.delete(f"/users/{made.id}")


@pytest.fixture
def manager(admin: httpx2.Client) -> Iterator[Account]:
    """Make the local account of the manager of the accounts, with a password; remove it after."""
    made = with_password(admin, "Camille", "Martin")
    yield made
    admin.delete(f"/users/{made.id}")


@pytest.mark.story("US-3560")
def test_after_the_refusal_the_password_of_the_administrator_still_holds(
    api: ContractClient,
    admin: httpx2.Client,
    database: Database,
    administrator: Account,
    manager: Account,
) -> None:
    # « contre la plateforme, après le refus, le mot de passe de l'administrateur vaut encore. »
    noe = known(database, administrator)["id"]
    role(database, "Administration", permissions=ADMINISTRATION, holders=(noe,))
    camille = known(database, manager)["id"]
    role(database, "Gestion des comptes", permissions=MANAGING, holders=(camille,))
    headers = bearer(tokens_of(manager.email, PASSWORD))
    lock_version = api.get(f"{USERS}/{noe}", headers=headers).json()["lock_version"]
    asked = [
        api.post(f"{USERS}/{noe}/password-link", headers=headers),
        api.post(f"{USERS}/{noe}/invitation", headers=headers),
        api.patch(
            f"{USERS}/{noe}",
            headers=headers,
            json={"email": f"prise-{manager.email}", "lock_version": lock_version},
        ),
    ]
    assert [(each.status_code, each.json()["params"]) for each in asked] == [
        (403, {"missing_permission": "access_roles.read"})
    ] * 3
    # The administrator signs in with the password and the address it had, and acts as such.
    signed_in = bearer(tokens_of(administrator.email, PASSWORD))
    assert api.get(ME, headers=signed_in).json()["user_id"] == str(noe)
    assert admin.get(f"/users/{administrator.id}").json()["email"] == administrator.email
    with database.transaction() as session:
        inscribed = session.scalars(select(AuditEntry.action)).all()
    assert inscribed == []
