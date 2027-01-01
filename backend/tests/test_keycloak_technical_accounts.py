# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The technical account on the platform: declared in Keycloak, then attached (US-5290).

What the realm declares is read with the right the service account of Waterfall has, and no more; a
client that acts in its own name is refused by the API until its account is attached, then admitted,
one the page of the version 0.4.0 had declared as well (WF-ADM-0210). Run by ``make test-keycloak``.
"""

import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import keycloak_support
import pytest
from sqlalchemy import select
from test_keycloak_authentication import (
    ME,
    USERS,
    bearer,
    changing_accounts,
    service_admin,
    with_password,
)
from test_keycloak_contract_clients import CONFIDENTIAL, declared, service_client, token
from test_keycloak_notices import (
    CONNECTING,
    DECLARED_BY_THE_PAGE_OF_0_4_0,
    gestures,
    made,
    token_of,
    typed,
)
from test_keycloak_platform import administering, served_settings
from test_keycloak_sign_in import refused_sign_in

from waterfall.core.users.interface import attach_technical_account
from waterfall.core.users.tables import UserAccount
from waterfall.platform import keycloak_admin
from waterfall.platform.audit import Act
from waterfall.platform.keycloak_admin import (
    DELIVERED_CLIENTS,
    KeycloakAdmin,
    ServiceAccount,
)
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from collections.abc import Iterator

    import httpx2
    from support import ContractClient, Watching

    from waterfall.platform.database import Database

pytestmark = [pytest.mark.keycloak, pytest.mark.requirement("WF-ADM-0210-A")]

keycloak = keycloak_support.keycloak
watching = keycloak_support.watching
api = keycloak_support.api


@pytest.fixture
def persons_named_alike() -> Iterator[list[str]]:
    """Make persons who hold the prefix of the service accounts; give their identifiers.

    Two whose addresses hold it, as the realm delivered makes them, the address being the user
    name; two whose user name alone holds it, one with another address and one with none, which a
    realm makes once it lets the user name differ from the address.
    """
    paths: list[str] = []

    def person(realm: httpx2.Client, **fields: object) -> None:
        answer = realm.post("/users", json={"enabled": True, **fields})
        assert answer.status_code == 201, answer.text
        paths.append(f"/users/{answer.headers['Location'].rsplit('/', 1)[-1]}")

    try:
        with administering() as realm:
            for name in (f"service-account-{uuid4().hex}", f"x-service-account-{uuid4().hex}"):
                person(realm, username=name, email=f"{name}@example.org")
            try:
                assert realm.put("", json={"registrationEmailAsUsername": False}).is_success
                address = f"{uuid4().hex}@example.org"
                person(realm, username=f"service-account-{uuid4().hex}", email=address)
                person(realm, username=f"service-account-{uuid4().hex}")
            finally:
                assert realm.put("", json={"registrationEmailAsUsername": True}).is_success
        yield [path.rsplit("/", 1)[-1] for path in paths]
    finally:
        with administering() as realm:
            for path in paths:
                realm.delete(path)


@pytest.fixture
def administrator(database: Database) -> Iterator[dict[str, str]]:
    """Make Claude a local account Waterfall knows, which may change the accounts; her token."""
    with service_admin(served_settings()) as realm:
        claude = with_password(realm, "Claude", "Locale")
        try:
            yield changing_accounts(database, claude)
        finally:
            realm.delete(f"/users/{claude.id}")


def attached(database: Database, admin: KeycloakAdmin, client_id: str) -> None:
    """Attach the technical account of a client among those the realm declares."""
    found = admin.list_service_accounts()
    act = Act(None, datetime.now(UTC))
    with logging_context(correlation_id="attachment"), database.transaction() as session:
        attach_technical_account(session, client_id, f"Compte {client_id}", found, act)


def answered(api: ContractClient, headers: dict[str, str]) -> tuple[int, Any]:
    """Give the status of ``getMe``, and the code of its refusal or the origin of the caller."""
    response = api.get(ME, headers=headers)
    body = response.json()
    return response.status_code, body.get("code", body.get("origin"))


def test_the_realm_declares_the_accounts_of_its_clients_but_the_delivered_ones(
    watching: Watching, monkeypatch: pytest.MonkeyPatch, persons_named_alike: list[str]
) -> None:
    # « hors les clients livrés avec la plateforme »; read by pages, in the order of the clients.
    monkeypatch.setattr(keycloak_admin, "PAGE_SIZE", 2)
    with declared(service_client()) as (key, one), declared(service_client()) as (_, other):
        with administering() as realm:
            subject = realm.get(f"/clients/{key}/service-account-user").json()["id"]
        found = watching.list_service_accounts()
    assert ServiceAccount(subject, one, f"service-account-{one}") in found
    clients = [each.client_id for each in found]
    assert {one, other} <= set(clients)
    assert clients == sorted(clients)
    assert not DELIVERED_CLIENTS & set(clients)
    assert not [each for each in clients if "@" in each]
    # A person is no technical account, whatever her user name and her address.
    assert not {each.subject for each in found} & set(persons_named_alike)


def test_a_client_is_refused_until_its_account_is_attached_then_admitted(
    api: ContractClient, watching: Watching, database: Database
) -> None:
    # « tant qu'il n'est pas rattaché, ses requêtes sont refusées ».
    with declared(service_client()) as (_, client_id):
        given = token(client_id, grant_type="client_credentials", client_secret=CONFIDENTIAL)
        assert given.status_code == 200, given.text
        headers = bearer(given.json())
        assert answered(api, headers) == (401, "ACCOUNT_NOT_ADMITTED")
        attached(database, watching, client_id)
        assert answered(api, headers) == (200, "technical")


def test_it_opens_no_session_by_the_login_page(
    api: ContractClient,
    watching: Watching,
    database: Database,
    administrator: dict[str, str],
) -> None:
    # « Il ne peut pas ouvrir de session par l'écran de connexion. » : attached, its service account
    # has no password, and nothing Waterfall offers gives it one.
    with declared(service_client()) as (_, client_id):
        attached(database, watching, client_id)
        (subject,) = [
            each.subject for each in watching.list_service_accounts() if each.client_id == client_id
        ]
        assert not watching.has_password(subject)
        with database.transaction() as session:
            user_id = session.scalars(
                select(UserAccount.id).where(UserAccount.idp_subject == subject)
            ).one()
        for what in ("password-link", "invitation"):
            answer = api.post(f"{USERS}/{user_id}/{what}", headers=administrator)
            assert (answer.status_code, answer.json()["code"]) == (409, "STATE_FORBIDS_OPERATION")
        assert not watching.has_password(subject)
        refused_sign_in(f"service-account-{client_id}", CONFIDENTIAL)


@pytest.mark.story("US-5270")
def test_a_client_declared_by_the_page_of_0_4_0_is_admitted_once_attached(
    api: ContractClient, watching: Watching, database: Database
) -> None:
    # It has a mapper of the audience of its own, and not the scope of the API: its token is read
    # as one of the API, and its account attached as any other.
    lines = gestures(CONNECTING)
    declare, read, remove = lines[17], lines[18], lines[-1]
    account = f"import-{uuid4().hex[:8]}"
    said = DECLARED_BY_THE_PAGE_OF_0_4_0
    client = made(typed(declare, document=said, compte=account, nom="Import ancien"))
    try:
        (secret,) = re.findall(r'"value" : "([^"]+)"', typed(read, client=client))
        given = token_of("waterfall", account, secret)
        assert given is not None
        headers = bearer({"access_token": given})
        assert answered(api, headers) == (401, "ACCOUNT_NOT_ADMITTED")
        attached(database, watching, account)
        assert answered(api, headers) == (200, "technical")
    finally:
        typed(remove, client=client)
