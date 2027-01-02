# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The public account of an installation changes nothing of itself (WATERFALL_PUBLIC_ACCOUNT).

The account whose credentials are given to everyone reads as any other, and every write of the
family ``me`` refuses it; another account, and an installation that names none, are as before.
"""

from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

import pytest
from access_rows import role
from avatar_images import PNG
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from support import ContractClient, nowhere, service_settings
from test_users_personal import AVATAR, ME, PREFERENCES, avatar_of, installed, person

from waterfall.api import avatars, me
from waterfall.api.app import create_app
from waterfall.api.authentication import (
    Services,
    changing_own_account,
    is_public_account,
)
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.settings import ApiSettings

if TYPE_CHECKING:
    from collections.abc import Callable

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.core.users.interface import Account
    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

SESSIONS = "/api/v1/me/sessions"
PUBLIC = "visiteur@acme.example"
PREFERENCES_CHANGE = {"theme": "dark"}

# The writes of the family ``me``: none answers the public account but by a refusal.
WRITES: tuple[tuple[str, str, dict[str, Any]], ...] = (
    ("PATCH", PREFERENCES, {"json": PREFERENCES_CHANGE}),
    ("PUT", AVATAR, {"content": PNG, "headers": {"Content-Type": "image/png"}}),
    ("DELETE", AVATAR, {}),
    ("DELETE", SESSIONS, {}),
    ("DELETE", "/api/v1/me/client-grants/contract-program", {}),
)


@pytest.fixture
def installation(owner: Engine) -> None:
    """Write the row of the installation, as its bootstrap does."""
    installed(owner)


type Served = Callable[[str | None], ContractClient]


@pytest.fixture
def served(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
) -> Served:
    """Give a client of the application that names the public account it is asked for."""

    def client(public_account: str | None) -> ContractClient:
        services = Services(
            database,
            keycloak,
            KeycloakAdmin(keycloak, realm_settings),
            *nowhere(),
            public_account=public_account,
        )
        app = create_app(services)
        return ContractClient(TestClient(app, raise_server_exceptions=False), contract)

    return client


def send(
    api: ContractClient, headers: dict[str, str], write: tuple[str, str, dict[str, Any]]
) -> Any:
    method, path, sent = write
    return api.request(method, path, **{**sent, "headers": {**headers, **sent.get("headers", {})}})


@pytest.mark.requirement("WF-ADM-0040-A")
@pytest.mark.parametrize("write", WRITES, ids=lambda write: f"{write[0]} {write[1]}")
@pytest.mark.usefixtures("installation")
def test_the_public_account_is_refused_each_write_on_itself_and_nothing_is_written(
    write: tuple[str, str, dict[str, Any]],
    served: Served,
    database: Database,
    realm: TestRealm,
) -> None:
    # The address of the setting in another case than the account's.
    api = served(PUBLIC.upper())
    user_id, headers = person(
        database, realm, email=PUBLIC, avatar=PNG, avatar_media_type="image/png"
    )
    before = api.get(ME, headers=headers).json()
    response = send(api, headers, write)
    assert response.status_code == 403, response.text
    assert (response.json()["code"], response.json().get("params", {})) == (
        "PERMISSION_MISSING",
        {},
    )
    # Nothing written: the account reads as before, its session still admitted.
    after = api.get(ME, headers=headers)
    assert after.status_code == 200
    assert after.json() == before
    assert avatar_of(database, user_id) == (PNG, "image/png")


@pytest.mark.parametrize("public_account", [None, PUBLIC], ids=["none named", "another one"])
@pytest.mark.usefixtures("installation")
def test_an_account_that_is_not_the_public_one_changes_itself_as_before(
    public_account: str | None,
    served: Served,
    database: Database,
    realm: TestRealm,
) -> None:
    api = served(public_account)
    address = PUBLIC if public_account is None else f"{uuid4().hex}@acme.example"
    user_id, headers = person(database, realm, email=address)
    assert api.patch(PREFERENCES, headers=headers, json=PREFERENCES_CHANGE).status_code == 200
    assert send(api, headers, WRITES[1]).status_code == 204
    assert avatar_of(database, user_id)[1] == "image/png"
    assert api.request("DELETE", AVATAR, headers=headers).status_code == 204
    # The realm of test serves no administration API: the closing gets past the refusal, to it.
    assert api.request("DELETE", SESSIONS, headers=headers).status_code == 503


def test_an_administrator_still_acts_on_the_public_account(
    served: Served, database: Database, realm: TestRealm
) -> None:
    api = served(PUBLIC)
    administration = role(
        database, "Gestion des comptes", permissions=("users.read", "users.write")
    )
    _, hers = person(database, realm, administration)
    visitor, _ = person(database, realm, email=PUBLIC)
    read = api.get(f"/api/v1/users/{visitor}", headers=hers).json()
    changed = api.patch(
        f"/api/v1/users/{visitor}",
        headers=hers,
        json={"org_node_id": None, "lock_version": read["lock_version"]},
    )
    assert changed.status_code == 200, changed.text


def test_every_write_of_the_family_me_refuses_the_public_account() -> None:
    writes = [
        route
        for router in (me.router, avatars.router)
        for route in router.routes
        if isinstance(route, APIRoute) and route.path.startswith("/me") and route.methods != {"GET"}
    ]
    assert len(writes) == len(WRITES)
    for route in writes:
        calls = [dependency.call for dependency in route.dependant.dependencies]
        assert changing_own_account in calls, f"{route.methods} {route.path}"


@pytest.mark.parametrize(
    ("given", "read"),
    [(None, None), ("", None), (PUBLIC, PUBLIC)],
    ids=["absent", "empty", "given"],
)
def test_the_setting_names_the_account_only_when_an_address_is_given(
    given: str | None, read: str | None
) -> None:
    values = dict(service_settings())
    if given is not None:
        values["public_account"] = given
    assert ApiSettings.model_validate(values).public_account == read


def test_an_address_of_the_setting_is_compared_without_the_spaces_around_it() -> None:
    class Visitor:
        email = PUBLIC

    assert is_public_account(cast("Account", Visitor()), f" {PUBLIC} ")


def test_an_account_without_an_address_is_never_the_public_one() -> None:
    class Nameless:
        email = None

    assert not is_public_account(cast("Account", Nameless()), PUBLIC)
