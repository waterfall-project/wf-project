# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5280] The agreement withdrawn from a client: its tokens refused, and no other (WF-SEC-0020).

``listMyClientGrants`` and ``revokeMyClientGrant`` on a realm of test that holds the agreements,
what they write, and which tokens a withdrawal refuses. What Keycloak itself does of a withdrawal —
the sessions it closes, the renewal it refuses — is in ``test_keycloak_contract_sessions.py``; that
nothing else is read of a client refused, in ``test_request_fixed_cost.py``.
"""

import time
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from urllib.parse import quote
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from realm import KEY
from sqlalchemy import insert, select
from support import ContractClient, Logs, Watching, bearer, nowhere, raw_account
from test_database_constraints import refusal as constraint

from waterfall.api import me
from waterfall.api.app import create_app
from waterfall.api.authentication import Services, issued_before_client_closed
from waterfall.core.users.interface import note_client_closed, read_client_closure
from waterfall.core.users.tables import UserAccount, UserClientClosure
from waterfall.platform.keycloak import Bearer
from waterfall.platform.keycloak_admin import KeycloakAdmin, ProviderAccount

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-5280")

ME = "/api/v1/me"
GRANTS = "/api/v1/me/client-grants"
FRONT, PROGRAM, OTHER = "waterfall-front", "contract-program", "another-program"
SUBJECT, NEIGHBOUR = "subject-of-claire", "subject-of-paul"
REVOKED = (401, "SESSION_REVOKED")
NOON = datetime(2026, 10, 11, 12, tzinfo=UTC)


def person(database: Database, subject: str = SUBJECT, **overrides: object) -> UUID:
    """Write an account whose subject is ``subject``, and give its identifier."""
    row = raw_account(idp_subject=subject, email=f"{uuid4().hex}@example.org", **overrides)
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**row))
    return UUID(str(row["id"]))


def closures(database: Database) -> dict[tuple[UUID, str], datetime]:
    """Read every closure written."""
    with database.transaction() as session:
        held = session.scalars(select(UserClientClosure)).all()
        return {(each.user_account_id, each.client_id): each.closed_at for each in held}


def lent(
    realm: TestRealm, client: str, *, issued: int = -5, subject: str = SUBJECT
) -> dict[str, str]:
    """Give the header of a token of a client, issued ``issued`` seconds from now.

    Every one comes of the same sign-in, an hour ago.
    """
    now = int(time.time())
    claims = {"azp": client, "iat": now + issued, "auth_time": now - 3600}
    return bearer(realm.token(subject, KEY, claims=claims))


def answer(response: Any) -> tuple[int, str]:
    """Give the status and the code of a refusal."""
    return response.status_code, response.json()["code"]


def withdrawn(api: ContractClient, realm: TestRealm, client: str) -> Any:
    """Withdraw the agreement of the person from a client, by the front."""
    return api.request("DELETE", f"{GRANTS}/{quote(client, safe='')}", headers=lent(realm, FRONT))


# --- The agreements read --------------------------------------------------------------------------


def test_the_clients_accepted_are_listed_in_order_without_the_front(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « "Mon compte" liste les clients auxquels la personne a donné son accord […]. Le front n'y
    # figure pas. » The provider gives no name of a client: none is made up.
    person(database)
    realm.consents = {SUBJECT: ["tableur", FRONT, "assistant"], NEIGHBOUR: ["another"]}
    listed = api.get(GRANTS, headers=lent(realm, FRONT))
    assert (listed.status_code, listed.json()) == (
        200,
        [{"client_id": "assistant", "name": None}, {"client_id": "tableur", "name": None}],
    )


@pytest.mark.parametrize("consents", [{SUBJECT: []}, {}], ids=["none", "unknown to the realm"])
def test_who_accepted_no_client_reads_an_empty_list(
    consents: dict[str, list[str]], api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « la liste est vide, et le dit, pour qui n'en a donné aucun »
    person(database)
    realm.consents = consents
    listed = api.get(GRANTS, headers=lent(realm, FRONT))
    assert (listed.status_code, listed.json()) == (200, [])


def test_the_list_without_the_provider_is_a_component_unavailable_never_empty(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    person(database)
    headers = lent(realm, FRONT)
    assert api.get(ME, headers=headers).status_code == 200
    realm.stop()
    listed = api.get(GRANTS, headers=headers)
    assert answer(listed) == (503, "COMPONENT_UNAVAILABLE")
    assert listed.json()["params"] == {"component": "identity_provider"}


# --- The agreement withdrawn ----------------------------------------------------------------------


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_client_whose_agreement_is_withdrawn_is_refused_at_its_next_request_and_it_alone(
    api: ContractClient, database: Database, realm: TestRealm, logs: Logs
) -> None:
    # « Une personne connectée par le front et par un autre client retire son accord à ce client :
    # il est refusé à sa requête suivante, et sa session du front continue. » So do that of another
    # client, and the same client in the name of another person.
    user_id = person(database)
    person(database, NEIGHBOUR)
    realm.consents = {SUBJECT: [PROGRAM, OTHER]}
    program, front, other = (lent(realm, each) for each in (PROGRAM, FRONT, OTHER))
    neighbour = lent(realm, PROGRAM, subject=NEIGHBOUR)
    assert api.get(ME, headers=program).status_code == 200
    before = datetime.now(UTC)
    done = withdrawn(api, realm, PROGRAM)
    assert (done.status_code, done.content) == (204, b"")
    assert realm.consents == {SUBJECT: [OTHER]}
    assert answer(api.get(ME, headers=program)) == REVOKED
    for headers in (front, other, neighbour):
        assert api.get(ME, headers=headers).status_code == 200
    ((written, at),) = closures(database).items()
    assert written == (user_id, PROGRAM)
    assert before <= at <= datetime.now(UTC)
    (record,) = logs.named("client_grant.withdrawn")
    assert (record["withdrawn_client"], record["client"]) == (PROGRAM, FRONT)


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_client_accepted_again_in_the_same_session_is_admitted_with_what_it_is_lent_then(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The moment of the issue, not that of the sign-in, which did not change: the person who gives
    # her agreement again does not sign in again. What it was lent before stays refused.
    person(database)
    realm.consents = {SUBJECT: [PROGRAM]}
    before = lent(realm, PROGRAM)
    assert withdrawn(api, realm, PROGRAM).status_code == 204
    after = lent(realm, PROGRAM, issued=1)
    assert api.get(ME, headers=after).status_code == 200
    assert answer(api.get(ME, headers=before)) == REVOKED


@pytest.mark.parametrize(
    ("issued", "refused"),
    [(-1, True), (0, True), (1, False)],
    ids=["the second before", "the very second", "the second after"],
)
def test_a_token_of_the_second_of_the_withdrawal_may_precede_it_and_is_refused(
    issued: int, refused: bool
) -> None:
    # ``iat`` is written to the second: 12:00:00 covers a token lent at 12:00:00.400, before the
    # withdrawal of 12:00:00.500, as one lent at 12:00:00.600 by an agreement given again at once.
    # Nothing tells them apart: both are refused, and the second renewed a second later is admitted.
    closed = NOON + timedelta(milliseconds=500)
    moment = NOON + timedelta(seconds=issued)
    token = Bearer(SUBJECT, PROGRAM, NOON - timedelta(hours=1), moment)
    assert issued_before_client_closed(token, closed) is refused
    assert issued_before_client_closed(token, None) is False


def test_a_withdrawal_at_the_first_instant_of_a_second_refuses_the_tokens_of_that_second() -> None:
    assert issued_before_client_closed(Bearer(SUBJECT, PROGRAM, NOON, NOON), NOON)


@pytest.mark.parametrize("status", [HTTPStatus.BAD_GATEWAY, HTTPStatus.SERVICE_UNAVAILABLE])
def test_a_withdrawal_the_provider_does_not_record_is_not_said_done_and_writes_nothing(
    status: HTTPStatus, api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Un retrait que le fournisseur ne peut pas enregistrer ne se dit pas fait. »
    person(database)
    realm.consents = {SUBJECT: [PROGRAM]}
    realm.withdrawal_status = status
    refused = withdrawn(api, realm, PROGRAM)
    assert answer(refused) == (503, "COMPONENT_UNAVAILABLE")
    assert refused.json()["params"] == {"component": "identity_provider"}
    assert realm.withdrawals == [PROGRAM]
    assert closures(database) == {}
    assert api.get(ME, headers=lent(realm, PROGRAM)).status_code == 200


def test_a_withdrawal_while_the_provider_does_not_answer_is_not_said_done_and_writes_nothing(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    person(database)
    program = lent(realm, PROGRAM)
    assert api.get(ME, headers=program).status_code == 200
    headers = lent(realm, FRONT)
    realm.stop()
    refused = api.request("DELETE", f"{GRANTS}/{PROGRAM}", headers=headers)
    assert answer(refused) == (503, "COMPONENT_UNAVAILABLE")
    assert closures(database) == {}
    assert api.get(ME, headers=program).status_code == 200


@pytest.mark.parametrize(
    ("client", "noted"),
    [
        (FRONT, False),
        ("nobody", True),
        ("a/b", True),
        ("x" * 255, True),
        ("x" * 256, False),
        ("\x00", False),
        (".", False),
        ("..", False),
    ],
    ids=["front", "unknown", "slash", "longest", "too long", "nul", "dot", "dots"],
)
def test_a_client_without_an_agreement_is_not_found_and_the_provider_is_asked_to_withdraw_none(
    client: str, noted: bool, api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The front is never withdrawn, were the realm to list it; a text that names no client accepted
    # never reaches the path of a withdrawal. A closure is noted for a name a client may bear, and
    # for no other.
    user_id = person(database)
    realm.consents = {SUBJECT: [PROGRAM, FRONT]}
    # The dots encoded too: a client of HTTP would take them for steps of the path.
    path = quote(client, safe="").replace(".", "%2E")
    refused = api.request("DELETE", f"{GRANTS}/{path}", headers=lent(realm, FRONT))
    assert answer(refused) == (404, "NOT_FOUND")
    assert realm.withdrawals == []
    assert set(closures(database)) == ({(user_id, client)} if noted else set())


def test_an_agreement_already_withdrawn_is_not_found_and_noted_at_the_later_moment(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # No longer the moment of the first withdrawal: a request that finds no agreement notes one,
    # as the next after a withdrawal half done must.
    user_id = person(database)
    realm.consents = {SUBJECT: [PROGRAM]}
    assert withdrawn(api, realm, PROGRAM).status_code == 204
    first = closures(database)[user_id, PROGRAM]
    assert answer(withdrawn(api, realm, PROGRAM)) == (404, "NOT_FOUND")
    second = closures(database)[user_id, PROGRAM]
    assert second > first
    # Withdrawn by another request between the list and the withdrawal: the realm says so.
    realm.consents = {SUBJECT: [PROGRAM]}
    realm.withdrawal_status = HTTPStatus.NOT_FOUND
    assert answer(withdrawn(api, realm, PROGRAM)) == (404, "NOT_FOUND")
    assert closures(database)[user_id, PROGRAM] > second


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_withdrawal_waterfall_failed_to_note_is_caught_up_by_the_next_request(
    api: ContractClient, database: Database, realm: TestRealm, monkeypatch: pytest.MonkeyPatch
) -> None:
    person(database)
    realm.consents = {SUBJECT: [PROGRAM]}
    program, front = lent(realm, PROGRAM), lent(realm, FRONT)

    def failing(*_: object) -> None:
        message = "the base did not write"
        raise RuntimeError(message)

    with monkeypatch.context() as patched:
        patched.setattr(me, "note_client_closed", failing)
        assert answer(withdrawn(api, realm, PROGRAM)) == (500, "INTERNAL_ERROR")
    assert api.get(ME, headers=program).status_code == 200
    assert answer(withdrawn(api, realm, PROGRAM)) == (404, "NOT_FOUND")
    assert answer(api.get(ME, headers=program)) == REVOKED
    assert api.get(ME, headers=front).status_code == 200


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_withdrawal_whose_answer_is_lost_is_caught_up_by_the_next_request(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    person(database)
    realm.consents = {SUBJECT: [PROGRAM]}
    program, front = lent(realm, PROGRAM), lent(realm, FRONT)
    realm.withdrawal_answer_lost = HTTPStatus.BAD_GATEWAY
    assert answer(withdrawn(api, realm, PROGRAM)) == (503, "COMPONENT_UNAVAILABLE")
    assert realm.consents == {SUBJECT: []}
    assert closures(database) == {}
    assert answer(withdrawn(api, realm, PROGRAM)) == (404, "NOT_FOUND")
    assert answer(api.get(ME, headers=program)) == REVOKED
    assert api.get(ME, headers=front).status_code == 200


def test_a_withdrawal_asked_of_the_front_leaves_its_session_going_on(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    person(database)
    realm.consents = {SUBJECT: [PROGRAM]}
    front = lent(realm, FRONT)
    assert answer(withdrawn(api, realm, FRONT)) == (404, "NOT_FOUND")
    assert api.get(ME, headers=front).status_code == 200


@pytest.mark.parametrize("client", [".", ".."])
def test_a_client_named_as_a_step_of_a_path_never_leads_to_another_resource_of_the_realm(
    client: str, keycloak: Keycloak, realm_settings: ServiceSettings, realm: TestRealm
) -> None:
    # Keycloak admits such a client: ``consents/..`` names the account itself, which would be
    # removed from the realm.
    realm.consents = {SUBJECT: [client]}
    assert not KeycloakAdmin(keycloak, realm_settings).withdraw_client_grant(SUBJECT, client)
    assert realm.withdrawals == []


@pytest.mark.parametrize("client", ["https://app.example.org/plan", "été & co?", "a;b/c#d"])
def test_a_client_is_withdrawn_whatever_the_text_that_names_it(
    client: str, api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id = person(database)
    realm.consents = {SUBJECT: [client]}
    assert withdrawn(api, realm, client).status_code == 204
    assert realm.withdrawals == [client]
    assert set(closures(database)) == {(user_id, client)}


def test_no_connection_is_held_while_the_provider_is_asked_for_the_agreements(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    realm: TestRealm,
) -> None:
    # #669
    watching = Watching(keycloak, realm_settings, database)
    app = create_app(Services(database, keycloak, watching, *nowhere()))
    api = ContractClient(TestClient(app, raise_server_exceptions=False), contract)
    person(database)
    realm.consents = {SUBJECT: [PROGRAM]}
    assert api.get(GRANTS, headers=lent(realm, FRONT)).status_code == 200
    assert withdrawn(api, realm, PROGRAM).status_code == 204
    assert watching.held == [
        ("list_client_grants", 0),
        ("withdraw_client_grant", 0),
        ("list_client_grants", 0),
    ]


def test_an_account_attached_by_the_request_is_judged_by_its_withdrawals_too(
    api: ContractClient, database: Database, realm: TestRealm, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A person of the directory whose address an account holds (#707): the account is hers, with
    # the agreements it withdrew.
    address = "dominique.annuaire@waterfall.test"
    user_id = uuid4()
    row = raw_account(id=user_id, idp_subject="subject-before", email=address)
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**row))
        note_client_closed(session, user_id, PROGRAM, datetime.now(UTC))
    provided = ProviderAccount(
        SUBJECT, "Annuaire", "Dominique", address, is_federated=True, is_relayed=False
    )

    def read_account(_: KeycloakAdmin, asked: str) -> ProviderAccount:
        assert asked == SUBJECT
        return provided

    monkeypatch.setattr(KeycloakAdmin, "read_account", read_account)
    assert answer(api.get(ME, headers=lent(realm, PROGRAM))) == REVOKED
    # Attached all the same: the next one finds it.
    found = api.get(ME, headers=lent(realm, FRONT))
    assert (found.status_code, found.json()["user_id"]) == (200, str(user_id))


# --- What is kept ---------------------------------------------------------------------------------


def test_a_withdrawal_noted_again_keeps_the_later_moment_and_changes_nothing_of_the_account(
    session: Session,
) -> None:
    user_id = uuid4()
    session.execute(insert(UserAccount).values(**raw_account(id=user_id)))
    assert read_client_closure(session, user_id, PROGRAM) is None
    later = NOON + timedelta(hours=1)
    for at, kept in ((NOON, NOON), (later, later), (NOON, later)):
        note_client_closed(session, user_id, PROGRAM, at)
        assert read_client_closure(session, user_id, PROGRAM) == kept
    assert read_client_closure(session, user_id, PROGRAM.upper()) is None
    held = session.get_one(UserAccount, user_id)
    assert (held.lock_version, held.sessions_closed_at) == (1, None)


@pytest.mark.requirement("WF-DAT-0090-A")
@pytest.mark.parametrize(
    ("overrides", "refused"),
    [
        ({"client_id": ""}, "ck_user_client_closure_client_id_length"),
        ({"client_id": "x" * 256}, "ck_user_client_closure_client_id_length"),
        ({"user_account_id": uuid4()}, "fk_user_client_closure_user_account_id_user_account"),
        ({}, "pk_user_client_closure"),
    ],
    ids=["no client", "a client too long", "no account", "a second row"],
)
def test_the_database_refuses_a_closure_that_breaks_a_rule(
    database: Database, overrides: dict[str, object], refused: str
) -> None:
    user_id = person(database)
    held = {"user_account_id": user_id, "client_id": PROGRAM, "closed_at": NOON}
    with database.transaction() as session:
        session.execute(insert(UserClientClosure).values(**held))
    statement = insert(UserClientClosure).values(**{**held, **overrides})
    assert constraint(database, statement) == refused
