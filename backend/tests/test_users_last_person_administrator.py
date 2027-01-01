# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The last administrator is always a person (US-5300, WF-ADM-0120, WF-ADM-0210).

A technical account, a program that acts by itself, receives any role, the administration
included, and never counts for the rule: neither does it stand for a person, nor are its own
deactivation and roles refused for its sake. Held for each path that applies the rule: the
deactivation, the roles of an account, a role changed or deleted, the reading of the accounts of
the provider and the first roles of the installation; the restoration is held with the
anonymisation of a copy (``test_anonymization.py``). The technical accounts are written here with
a first sign-in as well as without: they never have one today, and the rule does not rest on it.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import pytest
from access_rows import ADMINISTRATION, SIGNED_IN, account, role, technical_account
from fastapi.testclient import TestClient
from realm import KEY, TestRealm
from support import ContractClient, Watching, bearer, nowhere

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.interface import Act, administrators, give_first_roles
from waterfall.core.users.interface import HeldAccount, SkippedAccount
from waterfall.core.users.tables import UserAccount
from waterfall.platform.logs import logging_context
from waterfall.worker.identity_sync import write_accounts

if TYPE_CHECKING:
    from uuid import UUID

    from openapi_core import OpenAPI

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

USERS = "/api/v1/users"
ROLES = "/api/v1/access-roles"
CAMILLE = "6c2d4e1f-3a5b-4c7d-8e9f-0a1b2c3d4e5f"
LOUIS = "kc-louis"
NOON = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
# Neither caller is an administrator, each lacking a permission of it (US-3550): Camille consults
# and changes the accounts and gives the roles, Louis consults and changes the roles.
MANAGING = ("users.read", "users.write", "access_roles.write")
ROLE_KEEPING = ("access_roles.read", "access_roles.write")
KEPT = [code for code in ADMINISTRATION if code != "users.write"]


@dataclass(frozen=True, slots=True)
class Callers:
    """The headers of the two callers: Camille for the accounts, Louis for the roles."""

    accounts: dict[str, str]
    roles: dict[str, str]


@pytest.fixture
def callers(database: Database, realm: TestRealm) -> Callers:
    """Write the accounts of the two callers and their roles; give their tokens' headers."""
    written: list[dict[str, str]] = []
    for label, permissions, name, subject in (
        ("Gestion", MANAGING, ("Martin", "Camille"), CAMILLE),
        ("Rôles", ROLE_KEEPING, ("Bernard", "Louis"), LOUIS),
    ):
        held = role(database, label, permissions=permissions)
        account(database, *name, roles=(held,), idp_subject=subject)
        written.append(bearer(realm.token(subject, KEY)))
    return Callers(*written)


@pytest.fixture
def client(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
) -> ContractClient:
    """Give a client of the API."""
    watching = Watching(keycloak, realm_settings, database)
    app = create_app(Services(database, keycloak, watching, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def direction(database: Database) -> UUID:
    """Write the role of the administration, which nobody holds yet."""
    return role(database, "Direction", permissions=ADMINISTRATION)


def technical(database: Database, signed_in: datetime | None = SIGNED_IN) -> UUID:
    """Write a technical account that holds no role yet."""
    return technical_account(database, "Reprise", first_signed_in_at=signed_in)


def give(
    client: ContractClient,
    headers: dict[str, str],
    user_id: UUID,
    *role_ids: UUID,
    lock_version: int = 1,
) -> Any:
    """Set the roles of an account."""
    sent: dict[str, object] = {
        "access_role_ids": [str(each) for each in role_ids],
        "lock_version": lock_version,
    }
    return client.put(f"{USERS}/{user_id}/access-roles", headers=headers, json=sent)


def deactivate(
    client: ContractClient, headers: dict[str, str], user_id: UUID, lock_version: int = 1
) -> Any:
    """Deactivate an account."""
    sent: dict[str, object] = {"is_active": False, "lock_version": lock_version}
    return client.put(f"{USERS}/{user_id}/activation", headers=headers, json=sent)


def change(client: ContractClient, headers: dict[str, str], role_id: UUID) -> Any:
    """Withdraw a permission of the administration from a role."""
    sent: dict[str, object] = {"label": "Direction", "permissions": KEPT, "lock_version": 1}
    return client.patch(f"{ROLES}/{role_id}", headers=headers, json=sent)


def deactivation_of(client: ContractClient, headers: dict[str, str], user_id: UUID) -> Any:
    """Give the command of the deactivation an account read announces."""
    return client.get(f"{USERS}/{user_id}", headers=headers).json()["available_commands"][0]


def refusal(response: Any) -> tuple[int, str]:
    """Give the status and the code of a refusal."""
    return response.status_code, response.json()["code"]


@pytest.mark.requirement("WF-ADM-0120-A")
@pytest.mark.parametrize("signed_in", [None, SIGNED_IN])
def test_a_technical_administrator_does_not_stand_for_the_last_person(
    client: ContractClient,
    database: Database,
    callers: Callers,
    direction: UUID,
    signed_in: datetime | None,
) -> None:
    # « La désactivation du dernier compte administrateur est refusée, de même que le retrait de
    # son rôle. » — that of a person, whether or not a technical account holds the permissions ;
    # « La modification d'un rôle qui retirerait l'une de ces permissions au dernier compte qui
    # les porte est refusée. »
    jeanne = account(database, "Montgolfier", "Jeanne", roles=(direction,))
    program = technical(database, signed_in)
    assert give(client, callers.accounts, program, direction).status_code == 200
    assert deactivation_of(client, callers.accounts, jeanne) == {
        "command": "deactivate",
        "is_available": False,
        "missing_conditions": ["last_administrator"],
    }
    assert deactivation_of(client, callers.accounts, program)["is_available"] is True
    assert refusal(deactivate(client, callers.accounts, jeanne)) == (409, "STATE_FORBIDS_OPERATION")
    assert refusal(give(client, callers.accounts, jeanne)) == (409, "LAST_ADMINISTRATOR")
    assert refusal(change(client, callers.roles, direction)) == (409, "LAST_ADMINISTRATOR")
    # « Elle est acceptée dès qu'un second compte actif, qui s'est déjà connecté, porte ces
    # permissions. » — a second person.
    account(database, "Durand", "Paul", roles=(direction,))
    assert deactivate(client, callers.accounts, jeanne).status_code == 200


@pytest.mark.story("US-5300")
@pytest.mark.parametrize("write", ["deactivation", "roles", "role_change"])
def test_a_technical_administrator_is_never_kept_for_the_rule(
    client: ContractClient,
    database: Database,
    callers: Callers,
    direction: UUID,
    write: str,
) -> None:
    # Proper to US-5300: « sa désactivation, le retrait de son rôle ou la modification de ce rôle
    # ne sont jamais refusés au titre du dernier administrateur », even while no person holds the
    # administration.
    program = technical(database)
    assert give(client, callers.accounts, program, direction).status_code == 200
    done = {
        "deactivation": lambda: deactivate(client, callers.accounts, program, lock_version=2),
        "roles": lambda: give(client, callers.accounts, program, lock_version=2),
        "role_change": lambda: change(client, callers.roles, direction),
    }[write]()
    assert done.status_code == 200


@pytest.mark.story("US-5300")
def test_a_role_of_the_administration_left_by_a_technical_account_is_deleted(
    client: ContractClient,
    database: Database,
    callers: Callers,
    direction: UUID,
) -> None:
    # Held, the role is refused as in use, not for the last administrator; withdrawn, it is
    # deleted.
    program = technical(database)
    assert give(client, callers.accounts, program, direction).status_code == 200
    path, version = f"{ROLES}/{direction}", {"lock_version": 1}
    held = client.delete(path, headers=callers.roles, params=version)
    assert refusal(held) == (409, "ACCESS_ROLE_IN_USE")
    assert give(client, callers.accounts, program, lock_version=2).status_code == 200
    assert client.delete(path, headers=callers.roles, params=version).status_code == 204


@pytest.mark.requirement("WF-ADM-0120-A")
@pytest.mark.story("US-5300")
def test_the_reading_of_the_accounts_keeps_the_last_person_despite_a_technical_administrator(
    database: Database, direction: UUID
) -> None:
    held = {"idp_subject": "kc-jeanne", "origin": "directory"}
    person = account(database, "Montgolfier", "Jeanne", roles=(direction,), **held)
    program = technical(database)
    with logging_context(correlation_id="installation"), database.transaction() as session:
        give_first_roles(session, (program, "Reprise"), [direction], Act(None, NOON))
    with logging_context(correlation_id="identity-sync"), database.transaction() as session:
        written = write_accounts(session, [], [HeldAccount(person, "kc-jeanne")], NOON)
        assert written.skipped == [SkippedAccount(person, "LAST_ADMINISTRATOR")]
        assert written.counts["deactivated"] == 0
        assert session.get_one(UserAccount, person, populate_existing=True).state == "active"


@pytest.mark.requirement("WF-ADM-0120-A")
@pytest.mark.story("US-5300")
def test_the_first_roles_of_the_installation_count_persons_alone(
    database: Database, direction: UUID
) -> None:
    # The installation gives its first roles under the guard of the rule: a technical account
    # given the administration is none of its administrators, signed in or not.
    person = account(database, "Montgolfier", "Jeanne", first_signed_in_at=None)
    program = technical(database, None)
    with logging_context(correlation_id="installation"), database.transaction() as session:
        act = Act(None, NOON)
        give_first_roles(session, (program, "Reprise"), [direction], act)
        give_first_roles(session, (person, "Jeanne Montgolfier"), [direction], act)
        assert administrators(session, signed_in_only=False) == {person}
        assert administrators(session) == frozenset()
