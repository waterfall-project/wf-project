# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5310] The client of the contract an action came through, in the journal (WF-SEC-0030).

The client is that of the token of the request, whichever writes the inscription: the request
itself, or the worker that serves later the act it asked for. The journal is read by it, filtered
and sorted on it, and names it as it was, whatever the identity provider knows of it since.
"""

from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode
from uuid import UUID, uuid4

import pytest
from access_rows import account, role
from realm import KEY, TestRealm
from sqlalchemy import select
from support import ContractClient, bearer
from task_handlers import REQUEST, deposit, inscriptions, task
from test_database_constraints import refusal, write_inscription

from waterfall.core.users.interface import anonymize_account
from waterfall.platform.audit import Act, AuditActor, AuditEntry, AuditObject, Inscription, record
from waterfall.platform.database import utc_now
from waterfall.platform.logs import acting_client, logging_context
from waterfall.platform.tasks import submit
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.tasks import Task, TaskHandler

pytestmark = pytest.mark.story("US-5310")

EVENTS = "/api/v1/audit-events"
FACETS = "/api/v1/audit-events/facets"
ROLES = "/api/v1/access-roles"
FRONT = "waterfall-front"
PROGRAM = "contract-program"
# Upper case comes before lower case in the order of the code points.
CLIENTS = (FRONT, "Import", None, PROGRAM, FRONT, None)
CLAIRE = AuditActor(uuid4(), "Claire Martin")


@pytest.fixture
def subject(database: Database) -> str:
    """Write an account that manages the access roles and consults the journal; give its subject."""
    named = f"subject-{uuid4()}"
    permissions = ("access_roles.read", "access_roles.write", "audit_log.read")
    held = role(database, "Gestion", permissions=permissions)
    account(database, "Martin", "Claire", roles=(held,), idp_subject=named)
    return named


@pytest.fixture
def headers(realm: TestRealm, subject: str) -> dict[str, str]:
    """Give the header of a token of that account obtained by the front."""
    return bearer(realm.token(subject, KEY))


def read(api: ContractClient, headers: dict[str, str], **query: str) -> dict[str, Any]:
    """Read a page of the journal; fail unless it is given."""
    response = api.get(f"{EVENTS}?{urlencode(query)}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def clients(page: dict[str, Any]) -> list[str | None]:
    """Give the client of each inscription of a page, in its order."""
    return [event["client"] for event in page["items"]]


def inscribe(database: Database, client: str | None, actor: AuditActor | None = CLAIRE) -> UUID:
    """Inscribe an action in the context of a request that came through ``client``."""
    audited = AuditObject("access_role", uuid4(), "Auditeur")
    inscription = Inscription("access_role_create", actor, audited, utc_now())
    with (
        logging_context(correlation_id=REQUEST, client=client),
        database.transaction() as session,
    ):
        return record(session, inscription)


def write(database: Database) -> list[str]:
    """Inscribe one action by client of ``CLIENTS``, in order; give their identifiers."""
    return [
        str(inscribe(database, client, None if client is None else CLAIRE)) for client in CLIENTS
    ]


@pytest.mark.requirement("WF-SEC-0030-A")
def test_the_same_action_of_one_account_by_two_clients_leaves_two_inscriptions_told_apart(
    api: ContractClient, realm: TestRealm, subject: str, headers: dict[str, str]
) -> None:
    # « La même action faite sous le même compte par le front et par un autre client laisse deux
    # inscriptions que leur client distingue. »
    for client, label in ((FRONT, "Auditeur"), (PROGRAM, "Lecteur")):
        token = realm.token(subject, KEY, claims={"azp": client})
        created = api.post(ROLES, headers=bearer(token), json={"label": label, "permissions": []})
        assert created.status_code == 201, created.text
    events = read(api, headers)["items"]
    assert [(event["object"]["label"], event["client"]) for event in events] == [
        ("Lecteur", PROGRAM),
        ("Auditeur", FRONT),
    ]
    assert events[0]["actor"] == events[1]["actor"]
    assert events[0]["action"] == events[1]["action"]


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"client_id": FRONT}, "ck_audit_entry_client_of_an_author"),
        ({"actor_user_id": uuid4(), "client_id": ""}, "ck_audit_entry_client_id_length"),
        ({"actor_user_id": uuid4(), "client_id": "c" * 256}, "ck_audit_entry_client_id_length"),
        ({"client_reference": "two words"}, "ck_audit_entry_client_reference_form"),
    ],
    ids=["the client of the platform", "an empty client", "too long a client", "a reference"],
)
def test_the_database_refuses_a_client_out_of_its_form_or_without_an_author(
    database: Database, overrides: dict[str, object], constraint: str
) -> None:
    assert refusal(database, write_inscription(**overrides)) == constraint


def test_the_client_is_kept_as_it_was_whether_or_not_the_provider_still_declares_it(
    api: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    # No foreign key holds the client: one the realm of the test never declared is written, read
    # and offered as a filter as any other, its text unchanged.
    gone = "Ancien client/é 1.0"
    inscribe(database, gone)
    assert clients(read(api, headers)) == [gone]
    assert api.get(FACETS, headers=headers).json()["clients"] == [gone]


def test_the_platform_acts_through_no_client_even_within_a_request_that_has_one(
    api: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    inscribe(database, FRONT, None)
    inscribe(database, None)
    assert clients(read(api, headers)) == [None, None]
    assert api.get(FACETS, headers=headers).json()["clients"] == []


@pytest.mark.requirement("WF-SEC-0030-A")
def test_the_client_of_the_inscriptions_of_an_account_is_unchanged_by_its_anonymisation(
    api: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    user_id = account(database, "Durand", "Paul", state="deactivated")
    inscribe(database, PROGRAM, AuditActor(user_id, "Paul Durand"))
    with (
        logging_context(correlation_id=REQUEST),
        database.transaction() as session,
    ):
        anonymize_account(session, user_id, 1, Act(None, utc_now()))
    with database.transaction() as session:
        entry = session.scalars(select(AuditEntry).where(AuditEntry.actor_user_id == user_id)).one()
        assert (entry.actor_display_name, entry.client_id) == (None, PROGRAM)
    assert PROGRAM in clients(read(api, headers))


@pytest.mark.parametrize(
    ("asked", "kept"),
    [
        (FRONT, [4, 0]),
        (f"{PROGRAM},Import", [3, 1]),
        ("import", []),
    ],
)
def test_the_journal_is_filtered_on_its_clients_and_offers_those_it_holds(
    api: ContractClient,
    database: Database,
    headers: dict[str, str],
    asked: str,
    kept: list[int],
) -> None:
    identifiers = write(database)
    page = read(api, headers, client=asked)
    assert [event["audit_event_id"] for event in page["items"]] == [identifiers[i] for i in kept]
    assert page["meta"]["total"] == len(kept)
    assert api.get(FACETS, headers=headers).json()["clients"] == ["Import", PROGRAM, FRONT]


@pytest.mark.parametrize("asked", ["", "c" * 256, f"{FRONT},"])
def test_a_filter_on_a_client_out_of_its_form_is_refused_at_its_parameter(
    api: ContractClient, headers: dict[str, str], asked: str
) -> None:
    response = api.get(f"{EVENTS}?{urlencode({'client': asked})}", headers=headers)
    assert response.status_code == 422, response.text
    assert {each["pointer"] for each in response.json()["fields"]} == {"/query/client"}


@pytest.mark.requirement("WF-IHM-0060-A")
@pytest.mark.parametrize(
    ("order", "ranks"),
    [
        # By code point, the latest first within a client; those without one last, then first.
        (None, [1, 3, 4, 0, 5, 2]),
        ("asc", [1, 3, 4, 0, 5, 2]),
        ("desc", [5, 2, 4, 0, 3, 1]),
    ],
)
def test_the_journal_is_sorted_by_client_both_ways_page_after_page(
    api: ContractClient,
    database: Database,
    headers: dict[str, str],
    order: str | None,
    ranks: list[int],
) -> None:
    identifiers = write(database)
    query = {"sort_by": "client", **({} if order is None else {"sort_order": order})}
    whole = read(api, headers, **query)
    assert [event["audit_event_id"] for event in whole["items"]] == [identifiers[i] for i in ranks]
    paged: list[Any] = []
    for offset in range(0, len(CLIENTS), 2):
        page = read(api, headers, **query, limit="2", offset=str(offset))
        assert page["meta"] == {"limit": 2, "offset": offset, "total": len(CLIENTS)}
        paged += page["items"]
    assert paged == whole["items"]


def by_its_requester(session: Session, asked: Task) -> None:
    """Inscribe the act a request asked for, in the name of who asked."""
    assert asked.requested_by is not None
    actor = AuditActor(asked.requested_by, "Claire Martin")
    audited = AuditObject("access_role", uuid4(), "Auditeur")
    record(session, Inscription("access_role_create", actor, audited, utc_now()))


def served(database: Database, queue: TaskQueue, handlers: Mapping[str, TaskHandler]) -> None:
    """Serve one task as a worker does, in a context that holds no client of its own."""
    queue.prepare()
    assert acting_client() is None
    assert Worker(database, queue, handlers, "worker", Timing(0, 0.01, 0)).step()
    assert acting_client() is None


@pytest.mark.requirement("WF-SEC-0030-A")
def test_an_act_served_afterwards_bears_the_client_of_the_request_that_asked_for_it(
    database: Database, queue: TaskQueue
) -> None:
    requested_by = account(database, "Martin", "Claire")
    with logging_context(client=PROGRAM):
        task_id = deposit(database, queue, requested_by=requested_by)
    assert task(database, task_id).requested_client == PROGRAM
    served(database, queue, {"identity_sync": by_its_requester})
    [inscribed] = inscriptions(database)
    assert (inscribed.actor_user_id, inscribed.client_id) == (requested_by, PROGRAM)


def test_a_task_the_platform_asks_for_has_no_client(database: Database, queue: TaskQueue) -> None:
    # A scheduled task has no requester; asked within a request, it still takes none of its client.
    with (
        logging_context(correlation_id=REQUEST, client=FRONT),
        database.transaction() as session,
    ):
        task_id = submit(session, queue, "identity_sync", None)
    assert task(database, task_id).requested_client is None
