# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An account that holds a permission its caller lacks is not given away to him (US-3560, #3342).

Its password link, its invitation and a new address for a local one would give him the account,
and its permissions with it. The caller, Camille Martin, holds a role of her own that lets her
consult and change the accounts, unless a test says otherwise (``caller_permissions``). The
provider is a stand-in that grants what it is asked and notes each call (``Granting``): what the
API refuses is refused before it is asked. That the password of an administrator still holds
after the refusal is tried against the platform (``test_keycloak_outranking.py``).
"""

from contextlib import contextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, NamedTuple
from uuid import UUID, uuid4

import pytest
from access_rows import ADMINISTRATION, account, anonymized_account, role
from fastapi.testclient import TestClient
from realm import KEY, TestRealm
from sqlalchemy import delete, event, select
from support import ContractClient, Watching, bearer, nowhere

from waterfall.api import users as users_api
from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.interface import Actor, outranked, outranking
from waterfall.core.access_roles.tables import UserAccessRole
from waterfall.core.users.identity import planned_change
from waterfall.core.users.interface import IdentityChange, changes_local_address
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import AuditEntry
from waterfall.platform.keycloak_admin import InvitationFailure, LocalIdentity, PasswordLink

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from openapi_core import OpenAPI
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

USERS = "/api/v1/users"
SUBJECT = "6c2d4e1f-3a5b-4c7d-8e9f-0a1b2c3d4e5f"
CALLER = UUID("0192a1b2-0000-7000-8000-00000000ca11")
# Who changes the accounts and nothing else: the caller of #3342.
MANAGING = ("users.read", "users.write")
LINK = "https://auth.example.org/realms/waterfall/login-actions/action-token?key=secret"
NEW_ADDRESS = "Prise.De.Compte@Example.org"
LINK_COMMANDS = ("create_password_link", "resend_invitation")


class Granting(Watching):
    """The administration client, as a provider that grants what it is asked; each call noted.

    ``meanwhile`` runs while the provider makes a link or takes an identity: what another request
    commits then, between the check of the API and its write.
    """

    def __init__(self, keycloak: Keycloak, settings: ServiceSettings, database: Database) -> None:
        """Grant everything; nothing runs meanwhile."""
        super().__init__(keycloak, settings, database)
        self.meanwhile: Callable[[], object] = lambda: None

    def make_password_link(self, subject: str) -> PasswordLink:
        """Note, then give a link valid one hour."""
        del subject
        self._note("make_password_link")
        self.meanwhile()
        return PasswordLink(LINK, datetime(2026, 12, 1, 13, 0, tzinfo=UTC))

    def send_invitation(self, subject: str) -> InvitationFailure | None:
        """Note, then say the mail sent."""
        del subject
        self._note("send_invitation")
        self.meanwhile()
        return None

    def change_identity(self, subject: str, identity: LocalIdentity) -> bool:
        """Note, then say the identity taken."""
        del subject, identity
        self._note("change_identity")
        self.meanwhile()
        return True


@pytest.fixture
def caller_permissions() -> tuple[str, ...]:
    """Give the permissions the role of the caller grants: to consult and change the accounts."""
    return MANAGING


@pytest.fixture
def headers(
    database: Database, realm: TestRealm, caller_permissions: tuple[str, ...]
) -> dict[str, str]:
    """Write the account of the caller, Camille Martin, and her role; give her token's header."""
    held = role(database, "Gestion des comptes", permissions=caller_permissions)
    account(
        database,
        "Martin",
        "Camille",
        roles=(held,),
        id=CALLER,
        idp_subject=SUBJECT,
        email="camille.martin@example.org",
    )
    return bearer(realm.token(SUBJECT, KEY))


@pytest.fixture
def provider(keycloak: Keycloak, realm_settings: ServiceSettings, database: Database) -> Granting:
    """Give the provider that grants what it is asked."""
    return Granting(keycloak, realm_settings, database)


@pytest.fixture
def client(
    contract: OpenAPI, database: Database, keycloak: Keycloak, provider: Granting
) -> ContractClient:
    """Give a client of the API whose provider grants what it is asked."""
    app = create_app(Services(database, keycloak, provider, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


def administrator(database: Database, **columns: object) -> UUID:
    """Write Noé Vidal's local account, which holds the four permissions of the administration."""
    held = role(database, "Administration", permissions=ADMINISTRATION)
    return account(database, "Vidal", "Noé", roles=(held,), **columns)


def ask_link(client: ContractClient, headers: dict[str, str], user_id: UUID) -> Any:
    """Ask the API for the password link of an account."""
    return client.post(f"{USERS}/{user_id}/password-link", headers=headers)


def ask_invitation(client: ContractClient, headers: dict[str, str], user_id: UUID) -> Any:
    """Ask the API to send again the invitation of an account."""
    return client.post(f"{USERS}/{user_id}/invitation", headers=headers)


def ask_address(client: ContractClient, headers: dict[str, str], user_id: UUID) -> Any:
    """Ask the API to give an account an address its caller holds, at the version it has."""
    held = client.get(f"{USERS}/{user_id}", headers=headers).json()
    sent = {"email": NEW_ADDRESS, "lock_version": held["lock_version"]}
    return client.patch(f"{USERS}/{user_id}", headers=headers, json=sent)


class Ask(NamedTuple):
    """A request that would give an account away, and its status once served."""

    send: Callable[[ContractClient, dict[str, str], UUID], Any]
    success: int


LINK_ASKS = [Ask(ask_link, 201), Ask(ask_invitation, 204)]
ASKS = [*LINK_ASKS, Ask(ask_address, 200)]
ASK_IDS = ["link", "invitation", "address"]


def refusal(response: Any) -> tuple[int, str, dict[str, Any]]:
    """Give the status, the code and the parameters of a refusal."""
    body = response.json()
    return response.status_code, body["code"], body.get("params", {})


def journal(database: Database) -> list[str]:
    """Give the actions the journal inscribed, in their order."""
    with database.transaction() as session:
        return list(session.scalars(select(AuditEntry.action).order_by(AuditEntry.id)))


def held_identity(database: Database, user_id: UUID) -> tuple[str | None, int]:
    """Give the address an account holds, and its version."""
    with database.transaction() as session:
        held = session.get_one(UserAccount, user_id)
        return held.email, held.lock_version


@pytest.mark.parametrize("ask", ASKS, ids=ASK_IDS)
@pytest.mark.story("US-3560")
def test_who_changes_the_accounts_alone_takes_nothing_of_an_administrator(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    provider: Granting,
    ask: Ask,
) -> None:
    # « un appelant qui porte users.read et users.write seules demande le lien, le renvoi et le
    # changement d'adresse d'un compte administrateur : trois refus » — 403, the first permission
    # it lacks in the order of the catalogue named; nothing inscribed, the provider not called.
    noe = administrator(database)
    before = held_identity(database, noe)
    response = ask.send(client, headers, noe)
    assert refusal(response) == (
        403,
        "PERMISSION_MISSING",
        {"missing_permission": "access_roles.read"},
    )
    assert provider.held == []
    assert journal(database) == []
    assert held_identity(database, noe) == before


@pytest.mark.parametrize("ask", ASKS, ids=ASK_IDS)
@pytest.mark.parametrize("permissions", [(), ("users.read",)], ids=["no role", "users.read"])
@pytest.mark.story("US-3560")
def test_an_account_that_holds_nothing_the_caller_lacks_is_served(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    ask: Ask,
    permissions: tuple[str, ...],
) -> None:
    # « d'un compte sans rôle, ou d'un compte qui ne porte que des permissions qu'il a aussi :
    # trois succès » — the provider granting each.
    held = role(database, "Consultation des comptes", permissions=permissions)
    jeanne = account(database, "Montgolfier", "Jeanne", roles=(held,))
    response = ask.send(client, headers, jeanne)
    assert response.status_code == ask.success, response.text


@pytest.mark.parametrize("ask", ASKS, ids=ASK_IDS)
@pytest.mark.parametrize("caller_permissions", [ADMINISTRATION])
@pytest.mark.story("US-3560")
def test_the_caller_acting_on_his_own_account_is_not_refused_by_the_rule(
    client: ContractClient, headers: dict[str, str], provider: Granting, ask: Ask
) -> None:
    # « l'appelant qui agit sur son propre compte n'est pas refusé par cette règle. »
    response = ask.send(client, headers, CALLER)
    assert response.status_code == ask.success, response.text
    assert len(provider.held) == 1


@pytest.mark.parametrize("ask", ASKS, ids=ASK_IDS)
@pytest.mark.parametrize("caller_permissions", [ADMINISTRATION])
@pytest.mark.story("US-3560")
def test_an_administrator_is_served_for_another_administrator(
    client: ContractClient, database: Database, headers: dict[str, str], ask: Ask
) -> None:
    # The rule compares the permissions: a caller who holds all those of the account is not
    # refused by it.
    response = ask.send(client, headers, administrator(database))
    assert response.status_code == ask.success, response.text


@pytest.mark.parametrize("ask", LINK_ASKS, ids=ASK_IDS[:2])
@pytest.mark.story("US-3560")
def test_the_permission_is_judged_before_the_state_of_the_account(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    provider: Granting,
    ask: Ask,
) -> None:
    # A deactivated administrator lacks a state too: the refusal names the permission first, as
    # the contract orders them (« après leurs permissions et avant l'état du compte »).
    noe = administrator(database, state="deactivated")
    assert refusal(ask.send(client, headers, noe))[:2] == (403, "PERMISSION_MISSING")
    assert provider.held == []


@pytest.mark.story("US-3560")
def test_the_names_of_an_account_that_outranks_the_caller_are_changed_its_address_sent_unchanged(
    client: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    # « l'adresse seule » : the names do not give the account, and an address sent as it is
    # changes nothing.
    noe = administrator(database)
    email, _ = held_identity(database, noe)
    sent = {"last_name": "Vidal-Roux", "email": email, "lock_version": 1}
    response = client.patch(f"{USERS}/{noe}", headers=headers, json=sent)
    assert response.status_code == 200, response.text
    assert response.json()["last_name"] == "Vidal-Roux"


@pytest.mark.story("US-3560")
def test_the_address_of_an_account_of_the_directory_is_refused_as_read_only_not_as_outranking(
    client: ContractClient, database: Database, headers: dict[str, str], provider: Granting
) -> None:
    # The rule guards the address of a local account: that of the directory is the provider's.
    noe = administrator(database, origin="directory")
    response = ask_address(client, headers, noe)
    faults = [(each["pointer"], each["code"]) for each in response.json()["fields"]]
    assert (response.status_code, faults) == (422, [("/email", "FIELD_READ_ONLY")])
    assert provider.held == []


@pytest.mark.parametrize("ask", LINK_ASKS, ids=ASK_IDS[:2])
@pytest.mark.story("US-3560")
def test_an_account_given_a_role_while_the_provider_answers_is_refused_at_the_inscription(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    provider: Granting,
    ask: Ask,
) -> None:
    # The rule is read again under the lock of the account, as the link is inscribed: a role
    # given meanwhile refuses it, and the link is neither inscribed nor given.
    jeanne = account(database, "Montgolfier", "Jeanne")
    provider.meanwhile = lambda: role(
        database, "Administration", permissions=ADMINISTRATION, holders=(jeanne,)
    )
    response = ask.send(client, headers, jeanne)
    assert refusal(response) == (
        403,
        "PERMISSION_MISSING",
        {"missing_permission": "access_roles.read"},
    )
    assert LINK not in response.text
    assert journal(database) == []


@pytest.mark.story("US-3560")
def test_an_address_carried_while_the_account_was_given_a_role_is_given_back(
    client: ContractClient, database: Database, headers: dict[str, str], provider: Granting
) -> None:
    # Judged again at the write: the account given a role while the provider took the address is
    # refused, and the provider given back the identity Waterfall holds.
    jeanne = account(database, "Montgolfier", "Jeanne")
    before = held_identity(database, jeanne)
    provider.meanwhile = lambda: role(
        database, "Administration", permissions=ADMINISTRATION, holders=(jeanne,)
    )
    response = ask_address(client, headers, jeanne)
    assert refusal(response)[:2] == (403, "PERMISSION_MISSING")
    assert [call for call, _ in provider.held] == ["change_identity", "change_identity"]
    assert held_identity(database, jeanne) == before
    assert journal(database) == []


def commands(listed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Give the commands of the link and of the invitation an account lists, in its order."""
    return [each for each in listed if each["command"] in LINK_COMMANDS]


def unavailable(*missing: str) -> list[dict[str, Any]]:
    """Describe the link and the invitation as the contract does, lacking these conditions."""
    return [
        {"command": command, "is_available": not missing, "missing_conditions": list(missing)}
        for command in LINK_COMMANDS
    ]


@pytest.mark.story("US-3560")
def test_the_link_and_the_invitation_of_an_account_that_outranks_the_caller_are_not_available(
    client: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    # « les commandes du compte visé qui servent ces gestes ne sont pas offertes comme disponibles
    # à cet appelant (listUsers, getUser) » — the caller's own account, and one that holds
    # nothing more than him, offer them available.
    noe = administrator(database)
    jeanne = account(database, "Montgolfier", "Jeanne")
    one = client.get(f"{USERS}/{noe}", headers=headers).json()
    assert not any(each["is_available"] for each in commands(one["available_commands"]))
    table = client.get(USERS, headers=headers).json()["items"]
    listed = {each["user_id"]: commands(each["available_commands"]) for each in table}
    assert listed[str(jeanne)] == listed[str(CALLER)] == unavailable()


@pytest.mark.story("US-4390")
def test_the_link_and_the_invitation_of_an_account_that_outranks_the_caller_say_why(
    client: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    # « « Lien » et le renvoi du courriel sont présentés indisponibles, avec leur condition [...]
    # et non absents » — in the account read and in the table, after its deactivation; read, a
    # deactivated one lacks ``holds_account_permissions`` first, then ``is_active_account``.
    noe = administrator(database)
    paul = account(
        database,
        "Durand",
        "Paul",
        roles=(role(database, "Pilotage", permissions=("planning.write",)),),
        state="deactivated",
    )
    one = client.get(f"{USERS}/{noe}", headers=headers).json()
    listed_one = one["available_commands"]
    assert [each["command"] for each in listed_one] == ["deactivate", *LINK_COMMANDS]
    assert listed_one[1:] == unavailable("holds_account_permissions")
    table = client.get(USERS, headers=headers).json()["items"]
    listed = {each["user_id"]: commands(each["available_commands"]) for each in table}
    assert listed[str(noe)] == unavailable("holds_account_permissions")
    gone = client.get(f"{USERS}/{paul}", headers=headers).json()["available_commands"]
    assert commands(gone) == unavailable("holds_account_permissions", "is_active_account")
    # The table keeps the active accounts alone unless asked for more: the deactivated one is left
    # out of it, then listed with the same conditions once asked for.
    assert str(paul) not in listed
    table = client.get(f"{USERS}?include_inactive=true", headers=headers).json()["items"]
    listed = {each["user_id"]: commands(each["available_commands"]) for each in table}
    assert listed[str(paul)] == unavailable("holds_account_permissions", "is_active_account")


@pytest.mark.parametrize("ask", LINK_ASKS, ids=ASK_IDS[:2])
@pytest.mark.story("US-4390")
def test_the_link_and_the_invitation_listed_unavailable_are_refused_as_before(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    provider: Granting,
    ask: Ask,
) -> None:
    # « la règle ne change pas : le service refuse toujours ce lien et ce renvoi, par le même
    # refus qu'aujourd'hui (#3342) » — listed unavailable, sent regardless, the same 403.
    noe = administrator(database)
    listed = client.get(f"{USERS}/{noe}", headers=headers).json()["available_commands"]
    assert commands(listed) == unavailable("holds_account_permissions")
    assert refusal(ask.send(client, headers, noe)) == (
        403,
        "PERMISSION_MISSING",
        {"missing_permission": "access_roles.read"},
    )
    assert provider.held == []
    assert journal(database) == []


def outranking_account(database: Database, kind: str) -> UUID:
    """Write an account that holds more than the caller and is not a local, living one."""
    if kind == "anonymised":
        gone = anonymized_account(database)
        role(database, "Administration", permissions=ADMINISTRATION, holders=(gone,))
        return gone
    return administrator(database, origin=kind)


@pytest.mark.parametrize("kind", ["directory", "identity_provider", "anonymised"])
@pytest.mark.story("US-4390")
def test_the_link_and_the_invitation_of_an_account_not_local_or_anonymised_are_not_listed(
    client: ContractClient, database: Database, headers: dict[str, str], kind: str
) -> None:
    # WF-ADM-0140, #1737 — the commands of the link and of the invitation are offered only for a
    # local, living account: an account of the directory, of the provider or anonymised, that
    # holds more than the caller, lists neither one, unavailable or not.
    gone = outranking_account(database, kind)
    one = client.get(f"{USERS}/{gone}", headers=headers).json()
    assert commands(one["available_commands"]) == []
    table = client.get(USERS, headers=headers).json()["items"]
    listed = {each["user_id"]: commands(each["available_commands"]) for each in table}
    if kind == "anonymised":
        # The table keeps the active accounts alone unless asked for more: an anonymised one,
        # deactivated for good, is left out of it, and listed once the deactivated are asked for.
        assert str(gone) not in listed
        table = client.get(f"{USERS}?include_inactive=true", headers=headers).json()["items"]
        listed = {each["user_id"]: commands(each["available_commands"]) for each in table}
    assert listed[str(gone)] == []


@pytest.mark.parametrize("caller_permissions", [("users.read",)])
@pytest.mark.story("US-4390")
def test_a_reader_who_may_not_change_the_accounts_sees_no_link_of_an_account_that_outranks_him(
    client: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    # « qui n'a pas la permission de gérer les comptes ne voit toujours pas ces commandes ».
    noe = administrator(database)
    assert client.get(f"{USERS}/{noe}", headers=headers).json()["available_commands"] == []
    table = client.get(USERS, headers=headers).json()["items"]
    assert all(each["available_commands"] == [] for each in table)


@contextmanager
def statements(database: Database) -> Generator[list[str]]:
    """Collect the statements the engine sends."""
    sent: list[str] = []

    def collect(*heard: Any) -> None:
        # The event gives the connection, the cursor, the statement, and three more.
        sent.append(heard[2])

    event.listen(database.engine, "before_cursor_execute", collect)
    try:
        yield sent
    finally:
        event.remove(database.engine, "before_cursor_execute", collect)


@pytest.mark.story("US-3560")
def test_the_table_reads_the_permissions_of_its_page_at_once(
    client: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    # The permissions of the accounts of a page are read in one query, not one per account: a page
    # of six accounts sends as many statements as a page of two.
    for each in range(5):
        administrator(database, email=f"admin{each}@example.org")
    with statements(database) as small:
        assert client.get(f"{USERS}?limit=2", headers=headers).status_code == 200
    with statements(database) as large:
        assert client.get(f"{USERS}?limit=6", headers=headers).status_code == 200
    assert len(large) == len(small)


@pytest.mark.story("US-3560")
def test_the_first_permission_the_caller_lacks_is_named_in_the_order_of_the_catalogue(
    database: Database, session: Session
) -> None:
    # Held in another order, the permissions are named in that of the catalogue: the journal of
    # audit comes before the planning. A deleted role grants nothing, and the caller's own account
    # never outranks him.
    held = role(database, "Pilotage", permissions=("planning.write", "audit_log.read"))
    gone = role(database, "Ancien", permissions=("installation.write",), deleted=True)
    jeanne = account(database, "Montgolfier", "Jeanne", roles=(held,))
    paul = account(database, "Durand", "Paul", roles=(gone,))
    me = account(database, "Martin", "Camille", roles=(held,))
    actor = Actor(me, ("users.read", "users.write"))
    assert outranking(session, actor, jeanne) == "audit_log.read"
    assert outranking(session, actor, paul) is None
    assert outranking(session, actor, me) is None
    assert outranked(session, actor, [jeanne, paul, me]) == {jeanne: "audit_log.read"}
    assert outranked(session, actor, [me]) == {}


@pytest.mark.parametrize("ask", LINK_ASKS, ids=ASK_IDS[:2])
@pytest.mark.story("US-3560")
def test_the_routes_of_the_link_and_of_the_invitation_pass_a_judge_at_both_reads(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    ask: Ask,
) -> None:
    # The judge is no default that a route could forget (fail-open): each route hands one to the
    # read of the account and to the inscription.
    judges: list[object] = []
    holder_of, inscribe = users_api.password_link_holder, users_api.inscribe_password_link

    def holder_with(session: Session, user_id: UUID, judge: Callable[[], object]) -> Any:
        judges.append(judge)
        return holder_of(session, user_id, judge)

    def inscribe_with(
        session: Session, user_id: UUID, act: Any, judge: Callable[[], object]
    ) -> None:
        judges.append(judge)
        inscribe(session, user_id, act, judge)

    monkeypatch.setattr(users_api, "password_link_holder", holder_with)
    monkeypatch.setattr(users_api, "inscribe_password_link", inscribe_with)
    jeanne = account(database, "Montgolfier", "Jeanne")
    assert ask.send(client, headers, jeanne).status_code == ask.success
    assert len(judges) == 2
    assert all(callable(judge) for judge in judges)


@pytest.mark.parametrize("ask", LINK_ASKS, ids=ASK_IDS[:2])
@pytest.mark.story("US-3560")
def test_a_role_withdrawn_from_the_caller_while_the_provider_answers_refuses_the_inscription(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    provider: Granting,
    ask: Ask,
) -> None:
    # The permissions of the caller are read again at the inscription (``reread_judge``): the
    # account holds ``users.write``, the caller loses it meanwhile, and the link is refused.
    writing = role(database, "Écriture des comptes", permissions=("users.write",))
    jeanne = account(database, "Montgolfier", "Jeanne", roles=(writing,))

    def withdraw() -> None:
        with database.transaction() as session:
            session.execute(delete(UserAccessRole).where(UserAccessRole.user_account_id == CALLER))

    provider.meanwhile = withdraw
    response = ask.send(client, headers, jeanne)
    assert refusal(response) == (403, "PERMISSION_MISSING", {"missing_permission": "users.write"})
    assert LINK not in response.text
    assert journal(database) == []


@pytest.mark.parametrize("ask", ASKS, ids=ASK_IDS)
@pytest.mark.story("US-3560")
def test_an_unknown_account_is_answered_not_found_before_the_rule(
    client: ContractClient, headers: dict[str, str], provider: Granting, ask: Ask
) -> None:
    # The account is read before it is judged: unknown, it is 404, not a permission missing.
    unknown = uuid4()
    if ask.send is ask_address:
        response = client.patch(
            f"{USERS}/{unknown}", headers=headers, json={"email": NEW_ADDRESS, "lock_version": 1}
        )
    else:
        response = ask.send(client, headers, unknown)
    assert refusal(response)[:2] == (404, "NOT_FOUND")
    assert provider.held == []


@pytest.mark.parametrize("ask", LINK_ASKS, ids=ASK_IDS[:2])
@pytest.mark.story("US-3560")
def test_an_anonymised_account_that_outranks_the_caller_is_refused_by_permission_before_state(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    provider: Granting,
    ask: Ask,
) -> None:
    # The permission comes before the state of the account: anonymised, it would be 409, but it
    # holds a permission more than the caller, and says so first.
    gone = anonymized_account(database)
    role(database, "Administration", permissions=ADMINISTRATION, holders=(gone,))
    assert refusal(ask.send(client, headers, gone)) == (
        403,
        "PERMISSION_MISSING",
        {"missing_permission": "access_roles.read"},
    )
    assert provider.held == []


@pytest.mark.story("US-3560")
def test_the_guard_and_the_write_judge_an_address_that_differs_by_its_case_alike(
    database: Database, session: Session
) -> None:
    # One function compares the address for both (``changed_identity``): the guard of
    # ``updateUser`` and the write cannot part on what counts as another address.
    jeanne = account(database, "Montgolfier", "Jeanne", email="jeanne@example.org")
    for sent_email in ("Jeanne@Example.org", "jeanne@example.org", "autre@example.org"):
        sent = IdentityChange(email=sent_email)
        _, changed = planned_change(session, jeanne, sent, 1)
        assert changes_local_address(session, jeanne, sent) == ("email" in changed)
    assert changes_local_address(session, jeanne, IdentityChange(email="Jeanne@Example.org"))
