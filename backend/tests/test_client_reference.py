# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5320] What a client of the contract says of its call, and what it no longer chooses (#6815).

The service always draws the correlation identifier of a request; the reference a client gives its
call is written beside it, in the logs and in the journal of audit, and links nothing. And the
version of the contract served is read under authentication alone.
"""

import re
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from access_rows import account, role
from realm import KEY, TestRealm
from support import CONTRACT, ContractClient, bearer
from task_handlers import deposit, inscribe, inscriptions, task
from test_database_constraints import refusal, write_task
from yaml import safe_load

from waterfall.platform.correlation import FORM, HEADER, REFERENCE_HEADER
from waterfall.platform.logs import given_reference, logging_context
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from support import Logs

    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

pytestmark = pytest.mark.story("US-5320")

EVENTS = "/api/v1/audit-events"
HEALTH = "/api/v1/health"
ME = "/api/v1/me"
ROLES = "/api/v1/access-roles"
CHOSEN = "chosen-by-the-caller"
REFERENCE = "erp-2026.12_31"


@pytest.fixture
def headers(database: Database, realm: TestRealm) -> dict[str, str]:
    """Give the header of a token of an account that manages the roles and reads the journal."""
    subject = f"subject-{uuid4()}"
    permissions = ("access_roles.read", "access_roles.write", "audit_log.read")
    held = role(database, "Gestion", permissions=permissions)
    account(database, "Martin", "Claire", roles=(held,), idp_subject=subject)
    return bearer(realm.token(subject, KEY))


def create(api: ContractClient, headers: dict[str, str], label: str, **sent: str) -> str:
    """Create a role, which the journal inscribes; give the correlation the answer carries."""
    body: dict[str, object] = {"label": label, "permissions": []}
    created = api.post(ROLES, headers={**headers, **sent}, json=body)
    assert created.status_code == 201, created.text
    return created.headers[HEADER]


def inscribed(api: ContractClient, headers: dict[str, str], **query: str) -> list[dict[str, Any]]:
    """Read the inscriptions of the journal, the latest first."""
    page = api.get(f"{EVENTS}?{urlencode(query)}", headers=headers)
    assert page.status_code == 200, page.text
    return page.json()["items"]


@pytest.mark.requirement("WF-OBS-0020-A")
def test_the_correlation_is_drawn_by_the_service_in_the_answer_the_logs_and_the_journal(
    api: ContractClient, headers: dict[str, str], logs: Logs
) -> None:
    # « le service tire toujours l'identifiant de corrélation d'une requête et le rend ; il ne
    # reprend pas celui qu'un appelant envoie »
    drawn = [create(api, headers, label, **{HEADER: CHOSEN}) for label in ("Un", "Deux")]
    assert len({*drawn, CHOSEN}) == 3
    assert all(FORM.fullmatch(each) for each in drawn)
    assert [each["correlation_id"] for each in logs.named("request.completed")] == drawn
    assert [each["correlation_id"] for each in inscribed(api, headers)] == drawn[::-1]
    assert CHOSEN not in logs.text


@pytest.mark.requirement("WF-OBS-0020-A")
def test_the_reference_of_a_client_is_inscribed_beside_and_links_no_inscription(
    api: ContractClient, headers: dict[str, str], logs: Logs
) -> None:
    # « Un client peut donner à son appel sa propre référence, que le service inscrit à côté, dans
    # ses journaux et au journal d'audit, sans jamais la tenir pour le lien entre les inscriptions
    # d'une action. » Two calls give the same one, which is the correlation of a third.
    first = create(api, headers, "Un")
    drawn = [create(api, headers, name, **{REFERENCE_HEADER: first}) for name in ("Deux", "Trois")]
    assert len({first, *drawn}) == 3
    records = logs.named("request.completed")
    assert [(each["correlation_id"], each.get("client_reference")) for each in records] == [
        (first, None),
        (drawn[0], first),
        (drawn[1], first),
    ]
    events = inscribed(api, headers)
    assert [(each["correlation_id"], each["client_reference"]) for each in events] == [
        (drawn[1], first),
        (drawn[0], first),
        (first, None),
    ]
    # The filter on the correlation finds the act alone, not those that took it for reference.
    linked = inscribed(api, headers, correlation_id=first)
    assert [each["object"]["label"] for each in linked] == ["Un"]


@pytest.mark.parametrize(
    "values",
    [
        [b"two words"],
        [b"x" * 65],
        [b""],
        ["référence".encode()],
        [b'a","actor":"admin'],
        [REFERENCE.encode(), REFERENCE.encode()],
    ],
    ids=["a space", "too long", "empty", "not ASCII", "an injection", "sent twice"],
)
def test_a_reference_without_the_form_is_ignored_without_a_refusal(
    api: ContractClient, headers: dict[str, str], logs: Logs, values: list[bytes]
) -> None:
    name, authorization = REFERENCE_HEADER.encode(), headers["Authorization"].encode()
    sent = [(b"Authorization", authorization), *((name, value) for value in values)]
    created = api.post(ROLES, headers=sent, json={"label": "Un", "permissions": []})
    assert created.status_code == 201, created.text
    [event] = inscribed(api, headers)
    assert event["client_reference"] is None
    assert all("client_reference" not in record for record in logs.records)


@pytest.mark.requirement("WF-OBS-0020-A")
def test_a_request_refused_before_it_is_authenticated_bears_a_correlation_of_the_service(
    api: ContractClient, logs: Logs
) -> None:
    sent = {HEADER: CHOSEN, REFERENCE_HEADER: REFERENCE}
    refused = api.get(ME, headers=sent)
    assert (refused.status_code, refused.json()["code"]) == (401, "SESSION_REQUIRED")
    drawn = refused.headers[HEADER]
    assert drawn not in sent.values()
    assert refused.json()["correlation_id"] == drawn
    [record] = logs.named("request.completed")
    assert (record["correlation_id"], record["client_reference"]) == (drawn, REFERENCE)
    # The reference lasts as long as its request.
    api.get(HEALTH)
    assert "client_reference" not in logs.named("request.completed")[-1]


@pytest.mark.requirement("WF-OBS-0020-A")
def test_a_task_keeps_the_reference_of_its_request_whoever_asks_and_the_next_one_has_none(
    database: Database, queue: TaskQueue
) -> None:
    # As the correlation does, the reference follows what the platform asks for itself within the
    # request, and inscribes in its own name; it lasts as long as its task.
    with logging_context(client_reference=REFERENCE):
        given = deposit(database, queue)
    without = deposit(database, queue)
    assert [task(database, each).requested_reference for each in (given, without)] == [
        REFERENCE,
        None,
    ]
    queue.prepare()
    worker = Worker(database, queue, {"identity_sync": inscribe}, "worker", Timing(0, 0.01, 0))
    assert worker.step()
    assert given_reference() is None
    assert worker.step()
    found = {each.params["task_id"]: each.client_reference for each in inscriptions(database)}
    assert found == {str(given): REFERENCE, str(without): None}


@pytest.mark.requirement("WF-DAT-0090-A")
@pytest.mark.parametrize("reference", ["two words", "", "x" * 65])
def test_the_database_refuses_a_task_whose_reference_has_not_the_form(
    database: Database, reference: str
) -> None:
    refused = refusal(database, write_task(requested_reference=reference))
    assert refused == "ck_background_task_requested_reference_form"


def test_an_authenticated_client_reads_the_version_of_the_contract_served(
    api: ContractClient, headers: dict[str, str]
) -> None:
    # « un client lit, une fois authentifié, la version du contrat que l'installation sert »
    version = safe_load(CONTRACT.read_text(encoding="utf-8"))["info"]["version"]
    assert api.get(ME, headers=headers).json()["contract_version"] == version


def test_no_operation_without_authentication_gives_the_version_of_the_contract(
    api: ContractClient, contract: OpenAPI
) -> None:
    # « aucune opération sans authentification ne la donne » : those the contract opens to all,
    # read in it, and ``getMe`` without a token.
    document = safe_load(CONTRACT.read_text(encoding="utf-8"))
    version = re.compile(rf"(?<![\d.]){re.escape(document['info']['version'])}(?![\d.])")
    opened = [
        path
        for path, item in (contract.spec / "paths").items()
        for method, operation in item.items()
        if method == "get" and "security" in operation
    ]
    assert len(opened) == 4
    for path in [*opened, "/me"]:
        answer = api.get(f"/api/v1{path}")
        said = f"{answer.text} {dict(answer.headers)}"
        assert version.search(said) is None, path
        assert "contract_version" not in said, path
