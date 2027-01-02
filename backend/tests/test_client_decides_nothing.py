# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5320] No operation of the contract reads the client that calls it to decide its answer.

The client opens no right (WF-ARC-0030, #6015): it is read to be inscribed. Two controls hold it.
Every operation the application serves is called by the front and by another program, under one
account that holds every permission, on the witness: the same answer, or the operation fails. What
such a call does not reach — a branch behind a body it does not send — is held by the code: each
function that reads the client is named below, with what it does of it, and any other fails.
No call sends a body: an operation that requires one is refused on it, but FastAPI judges its guards
first, so the two answers compared still say that they let both clients in.
"""

import ast
import re
import time
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from access_rows import account, role
from fastapi.testclient import TestClient
from realm import KEY, TestRealm
from sqlalchemy import insert
from support import bearer, nowhere, operations
from test_access_evaluation import served_routes
from witness_support import DELAY, PRJ_001

import waterfall
from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.api.contract.models import PermissionCode
from waterfall.core.projects.tables import Contributor
from waterfall.platform.keycloak_admin import KeycloakAdmin

if TYPE_CHECKING:
    from collections.abc import Iterator

    from openapi_core import OpenAPI

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-5320")

FRONT = "waterfall-front"
PROGRAM = "contract-program"
UNKNOWN = uuid4()
# What the paths of the operations name on the witness; any other identifier is unknown to it.
NAMED = {"project_id": PRJ_001, "risk_id": DELAY, "part_number": 1, "location_name": "unknown"}
# What two answers of one operation differ by, whoever calls: the moments, and what is drawn —
# the correlation, the identifier of what is created.
VARYING = re.compile(
    r"\d{4}-\d\d-\d\dT[0-9:.]+(?:Z|\+00:00)"
    r"|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
)
# The metrics count the requests: two readings never say the same.
COUNTING = {"getMetrics"}

SOURCES = Path(waterfall.__file__).parent
# What names the client of the caller wherever it is read: the claim of the token, the context of
# the request, the column of a task and what it becomes in a restoration.
NAMES = {"acting_client", "get_contextvars", "requested_client", "CLIENT", "REQUESTED_CLIENT"}
CLAIM = "azp"
# The field that holds it on what identifies a caller (``Bearer``, ``CallingAccount``). The routes
# and the guards of ``api/`` receive it: any ``.client`` counts there; elsewhere, where the name
# serves many things, that of what bears the name of a caller.
FIELD = "client"
CALLERS = {"bearer", "caller", "account"}
# Every function that reads one of them, by its module, with each reading it makes, in order: to
# inscribe the client, to carry it to what inscribes it, or something else that bears the same name.
# None decides on it, and a reading more, in one of them as elsewhere, is to be judged here.
READERS = {
    # Takes it from the token, refused without one; gives it with the account; binds it.
    "platform/keycloak.py:Keycloak.validate": ["claims.get('azp')"],
    "api/authentication.py:calling": ["bearer.client"],
    "api/authentication.py:caller": ["CLIENT", "account.client"],
    # Reads when the person withdrew her agreement from it (US-5280): the one refusal it brings is
    # hers, the same for any client she withdrew it from, and no operation answers otherwise for it.
    "api/authentication.py:closure_of": ["bearer.client"],
    # Inscribes it, or keeps it with the task that will, in a restoration too.
    "platform/logs.py:acting_client": ["get_contextvars", "CLIENT"],
    "platform/audit.py:_entry": ["get_contextvars", "acting_client"],
    "platform/tasks.py:_written": ["get_contextvars", "acting_client"],
    "worker/runner.py:Worker.start": ["row.requested_client"],
    "worker/runner.py:context_of": [
        "task.requested_client",
        "CLIENT",
        "task.requested_client",
    ],
    "restore/task.py:RestoreTask.hold": ["REQUESTED_CLIENT", "task.requested_client"],
    "restore/runner.py:task_of": ["REQUESTED_CLIENT"],
    # Reads something else of the context: the correlation, the reference of the call, all of it.
    "platform/tasks.py:record_ran": ["get_contextvars"],
    "platform/logs.py:given_reference": ["get_contextvars"],
    "platform/logs.py:logging_context": ["get_contextvars"],
    "platform/database.py:once_committed": ["get_contextvars"],
    # The filter of the journal, the clients of the storage and of Redis, the customer of a project.
    "api/audit.py:audit_filters": ["query.client"],
    "api/main.py:open_services": ["backups.client"],
    "api/system.py:observed": ["services.queue.client"],
    "api/projects.py:_settings": ["view.client"],
    "api/projects.py:post_project": ["body.client", "body.client"],
    "api/projects.py:change_of": ["body.client", "body.client"],
}


@pytest.fixture
def services(witness: Database, keycloak: Keycloak, realm_settings: ServiceSettings) -> Services:
    """Give the services of the application on the witness and the realm of test."""
    return Services(witness, keycloak, KeycloakAdmin(keycloak, realm_settings), *nowhere())


def is_text(node: ast.AST | None, text: str) -> bool:
    """Tell whether a node of the code is this very text."""
    return isinstance(node, ast.Constant) and node.value == text


def reads_client(node: ast.AST, *, in_api: bool) -> bool:
    """Tell whether a node of the code reads the client of a caller, or what bears its name."""
    match node:
        case ast.Name(id=name, ctx=ast.Load()):
            return name in NAMES
        case ast.Attribute(value=held, attr=name, ctx=ast.Load()):
            own = isinstance(held, ast.Name) and held.id == "self"
            called_so = ast.unparse(held).rsplit(".", 1)[-1] in CALLERS
            return name in NAMES or (name == FIELD and not own and (in_api or called_so))
        case ast.MatchClass(kwd_attrs=named):
            return in_api and FIELD in named
        case ast.Subscript(slice=key, ctx=ast.Load()):
            return is_text(key, CLAIM) or is_text(key, FIELD)
        case ast.Call(args=[*given]):
            return any(is_text(each, CLAIM) for each in given) or (
                ast.unparse(node.func).rsplit(".", 1)[-1] in {"get", "getattr", "attrgetter"}
                and any(is_text(each, FIELD) for each in given)
            )
        case _:
            return False


def readings(source: str, module: str) -> Iterator[tuple[str, str]]:
    """Give each reading of the client a module makes: the function, and the code that reads."""

    def walk(node: ast.AST, within: tuple[str, ...]) -> Iterator[tuple[str, str]]:
        if reads_client(node, in_api=module.startswith("api/")):
            yield f"{module}:{'.'.join(within)}", ast.unparse(node)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            within = (*within, node.name)
        for child in ast.iter_child_nodes(node):
            yield from walk(child, within)

    yield from walk(ast.parse(source), ())


@pytest.mark.requirement("WF-ARC-0030-A")
def test_each_function_that_reads_the_client_is_known_to_decide_nothing_on_it() -> None:
    # « aucune opération du contrat ne lit le client qui l'appelle pour décider de sa réponse »
    found: dict[str, list[str]] = {}
    for path in SOURCES.rglob("*.py"):
        module = path.relative_to(SOURCES).as_posix()
        if not module.startswith("migrations/"):
            for function, reading in readings(path.read_text(encoding="utf-8"), module):
                found.setdefault(function, []).append(reading)
    assert found == READERS


@pytest.mark.parametrize(
    ("module", "read"),
    [
        ("api/trial.py", "account.client == 'waterfall-front'"),
        ("api/trial.py", "getattr(account, 'client')"),
        ("api/trial.py", "acting_client()"),
        ("api/trial.py", "logs.acting_client()"),
        ("api/trial.py", "get_contextvars()['client']"),
        ("api/trial.py", "claims['azp']"),
        ("api/trial.py", "claims.get('azp')"),
        ("api/trial.py", "task.requested_client"),
        ("platform/trial.py", "bearer.client"),
    ],
)
def test_a_function_that_reads_the_client_is_found(module: str, read: str) -> None:
    source = f"class Guard:\n    def __call__(self, account):\n        return {read}\n"
    found = {function for function, _ in readings(source, module)}
    assert found == {f"{module}:Guard.__call__"}


def called(
    client: TestClient, route: tuple[str, str], headers: dict[str, str]
) -> tuple[int, str, str]:
    """Call an operation; give its status, its type and its body, but for what varies anyway."""
    method, path = route
    answer = client.request(method, path, headers=headers)
    return (
        answer.status_code,
        answer.headers.get("content-type", ""),
        VARYING.sub("-", answer.text),
    )


@pytest.mark.requirement("WF-ARC-0030-A")
def test_every_operation_answers_another_client_as_it_answers_the_front(
    witness: Database, realm: TestRealm, contract: OpenAPI, services: Services
) -> None:
    subject = f"subject-{uuid4()}"
    held = role(witness, "Tout", permissions=tuple(each.value for each in PermissionCode))
    user_id = account(witness, "Martin", "Claire", roles=(held,), idp_subject=subject)
    with witness.transaction() as session:
        kind = "contributor"
        session.execute(
            insert(Contributor).values(project_id=PRJ_001, user_account_id=user_id, kind=kind)
        )
    # Signed in after any closing of its sessions, which one of the operations is.
    claims = {"auth_time": int(time.time()) + 3600}
    front, program = (
        bearer(realm.token(subject, KEY, lifetime=3600, claims={**claims, "azp": client}))
        for client in (FRONT, PROGRAM)
    )
    served = served_routes(services)
    declared = operations(contract)
    client = TestClient(create_app(services), raise_server_exceptions=False)
    given: set[str] = set()
    refused: list[str] = []
    differing: list[str] = []
    for name in served:
        method, path = declared[name]
        named = re.sub(r"\{(\w+)\}", lambda found: str(NAMED.get(found[1], UNKNOWN)), path)
        answers = [called(client, (method, named), headers) for headers in (front, program)]
        if answers[0][0] == 200:
            given.add(name)
        if any(status == 401 for status, _, _ in answers):
            refused.append(name)
        if name in COUNTING or answers[0] == answers[1]:
            continue
        # A first call may change the state the next one meets, a backup asked for: the front, asked
        # again, is answered as the program was, or the client made the difference.
        if called(client, (method, named), front) != answers[1]:
            differing.append(f"{name}: {answers}")
    # Each was reached by its caller, let in: a refusal of the token would compare nothing.
    assert refused == []
    assert differing == []
    # And the readings were served, not refused: the project of the witness gives what it holds.
    assert {"getMe", "listUsers", "getProject", "listRisks"} <= given
