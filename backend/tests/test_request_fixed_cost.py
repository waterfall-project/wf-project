# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a light request asks of the database, its guards included (US-5750).

``listSubprojects`` through the application as the API serves it: the maintenance, the caller, its
permissions, its quality on the project, then the list. The transactions are counted, each a
connection borrowed and controlled (``pool_pre_ping``), and so are the statements they send.

What the guards judge is read with the account, in one transaction (``Standings``). The refusals
are here for what that could have changed: their order, what is read of a caller refused, and
that nothing read for a request serves another.
"""

from contextlib import contextmanager
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from projects_support import PROJECTS, Scene, stripped_of
from projects_support import scene as make_scene
from realm import KEY
from sqlalchemy import delete, event, update
from statements_support import tables_of
from support import ContractClient, bearer, nowhere

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.projects.tables import Contributor
from waterfall.core.users.interface import note_client_closed
from waterfall.core.users.tables import UserAccount
from waterfall.platform.database import Database, utc_now
from waterfall.platform.keycloak_admin import KeycloakAdmin, ProviderAccount
from waterfall.platform.maintenance import Maintenance, Restoring

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-5750")


@pytest.fixture
def served(
    contract: OpenAPI, database: Database, keycloak: Keycloak, realm_settings: ServiceSettings
) -> ContractClient:
    """Serve the application as the service does, the maintenance read at each request."""
    queue, bucket = nowhere()
    administration = KeycloakAdmin(keycloak, realm_settings)
    maintenance = Maintenance.of(database, queue)
    app = create_app(Services(database, keycloak, administration, queue, bucket, maintenance))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def stage(served: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(served, owner, database, realm)


@contextmanager
def transactions(engine: Engine) -> Generator[list[list[str]]]:
    """Collect the statements the engine sends while the block runs, transaction by transaction."""
    opened: list[list[str]] = []

    def begun(*_: object) -> None:
        opened.append([])

    def sent(*arguments: object) -> None:
        opened[-1].append(str(arguments[2]))

    event.listen(engine, "begin", begun)
    event.listen(engine, "before_cursor_execute", sent)
    try:
        yield opened
    finally:
        event.remove(engine, "begin", begun)
        event.remove(engine, "before_cursor_execute", sent)


def _listed(served: ContractClient, stage: Scene, expected: int) -> list[list[str]]:
    path = f"{PROJECTS}/{stage.project['project_id']}/subprojects"
    with transactions(stage.database.engine) as opened:
        answer = served.get(path, headers=stage.manager.headers)
    assert answer.status_code == 200, answer.text
    assert len(answer.json()) == expected
    return opened


def _add(served: ContractClient, stage: Scene, codes: tuple[str, ...]) -> None:
    path = f"{PROJECTS}/{stage.project['project_id']}/subprojects"
    for code in codes:
        body = {"code": code, "label": code}
        answer = served.post(path, headers=stage.manager.headers, json=body)
        assert answer.status_code == 201, answer.text


def test_a_light_request_opens_the_transactions_and_sends_the_statements_counted_here(
    served: ContractClient, stage: Scene
) -> None:
    # « le coût fixe d'une requête à l'API — ses transactions, ses lectures d'habilitation, le
    # contrôle de sa connexion — est mesuré » : its count, held; its duration is in the notes.
    _add(served, stage, ("SP-1", "SP-2"))
    few = _listed(served, stage, 2)
    _add(served, stage, ("SP-3", "SP-4"))
    many = _listed(served, stage, 4)
    guards, route = many[:-1], many[-1]
    # The maintenance, read before the request is routed; then the caller, whether it withdrew its
    # agreement from the client of its token — one statement more since US-5280, and no transaction
    # —, its permissions and its quality on the project, in one transaction; then the route, in its
    # own.
    read = [[sorted(tables_of(each)) for each in sent] for sent in guards]
    assert read == [
        [["maintenance", "restoration"]],
        [
            ["user_account"],
            ["user_client_closure"],
            ["access_role", "access_role_permission", "permission", "user_access_role"],
            ["contributor"],
        ],
    ]
    # The project has no current revision: which subprojects it bears is not asked (US-5750/L3).
    assert stage.project["current_revision_id"] is None
    assert len(route) == 7, route
    # As many for four subprojects as for two.
    assert [len(sent) for sent in few] == [len(sent) for sent in many]


MAINTENANCE = {"maintenance", "restoration"}
ACCOUNT = {"user_account", "user_client_closure"}
PERMISSIONS = {"access_role", "access_role_permission", "permission", "user_access_role"}
QUALITY = {"contributor", "project"}
HIDDEN: tuple[int, str, dict[str, Any]] = (404, "NOT_FOUND", {})


def _refused(
    served: ContractClient, stage: Scene, headers: dict[str, str], *, path: str = "", post: bool
) -> tuple[tuple[int, str, dict[str, Any]], list[set[str]]]:
    """Ask for the subprojects, or send one without a body; give the refusal, and what was read."""
    asked = path or f"{PROJECTS}/{stage.project['project_id']}/subprojects"
    with transactions(stage.database.engine) as opened:
        send = served.post if post else served.get
        answer = send(asked, headers=headers, **({"json": {}} if post else {}))
    # A refusal of the guards writes nothing: no journal, no trace.
    assert all(each.startswith("SELECT") for sent in opened for each in sent)
    body = answer.json()
    read = [set[str]().union(*(tables_of(each) for each in sent)) for sent in opened]
    return (answer.status_code, body["code"], body.get("params", {})), read


def _account(stage: Scene, user_id: UUID, **columns: object) -> None:
    with stage.owner.begin() as connection:
        connection.execute(update(UserAccount).where(UserAccount.id == user_id).values(**columns))


@pytest.mark.parametrize(
    ("columns", "code"),
    [
        ({"state": "deactivated"}, "ACCOUNT_DEACTIVATED"),
        ({"sessions_closed_at": True}, "SESSION_REVOKED"),
        ({"state": "deactivated", "sessions_closed_at": True}, "ACCOUNT_DEACTIVATED"),
    ],
)
def test_an_account_refused_is_refused_first_and_nothing_else_is_read_of_it(
    served: ContractClient, stage: Scene, columns: dict[str, object], code: str
) -> None:
    # The outsider may not read the project either: the refusal of the account comes before.
    if "sessions_closed_at" in columns:
        columns = {**columns, "sessions_closed_at": utc_now()}
    _account(stage, stage.outsider.user_id, **columns)
    refusal, read = _refused(served, stage, stage.outsider.headers, post=True)
    assert refusal == (401, code, {})
    assert read == [MAINTENANCE, ACCOUNT]


@pytest.mark.story("US-5280")
def test_a_client_whose_agreement_is_withdrawn_is_refused_before_anything_else_is_read(
    served: ContractClient, stage: Scene
) -> None:
    with stage.database.transaction() as session:
        note_client_closed(session, stage.outsider.user_id, "waterfall-front", utc_now())
    refusal, read = _refused(served, stage, stage.outsider.headers, post=True)
    assert refusal == (401, "SESSION_REVOKED", {})
    assert read == [MAINTENANCE, ACCOUNT]


def test_a_request_without_a_token_reads_the_maintenance_alone(
    served: ContractClient, stage: Scene
) -> None:
    refusal, read = _refused(served, stage, {}, post=False)
    assert refusal == (401, "SESSION_REQUIRED", {})
    assert read == [MAINTENANCE]


def test_the_maintenance_refuses_before_anything_is_read_of_the_caller(
    served: ContractClient, stage: Scene
) -> None:
    # A token that is valid, of an account that may read: the maintenance comes before both.
    queue, _ = nowhere()
    maintenance = Maintenance.of(Database(stage.owner), queue)
    maintenance.hold(Restoring(uuid4(), {}, None, "maintenance", 1))
    try:
        refusal, read = _refused(served, stage, stage.manager.headers, post=False)
    finally:
        maintenance.lift()
    assert refusal == (503, "COMPONENT_UNAVAILABLE", {"component": "database"})
    assert read == [MAINTENANCE]


def test_the_guards_refuse_a_write_in_their_order_before_its_body(
    served: ContractClient, stage: Scene
) -> None:
    # An empty body, which the validation would refuse (422), sent by who may not write: the
    # project unknown to him, then the permission, then the quality of project manager. Nothing
    # is read beyond the caller, and the route never runs.
    _signed_in(served, stage)
    guards = [MAINTENANCE, ACCOUNT | PERMISSIONS | {"contributor"}]
    beyond = [MAINTENANCE, ACCOUNT | PERMISSIONS | QUALITY]
    assert _refused(served, stage, stage.outsider.headers, post=True) == (HIDDEN, beyond)
    missing = {"missing_permission": "project_settings.write"}
    assert _refused(served, stage, stage.reader.headers, post=True) == (
        (403, "PERMISSION_MISSING", missing),
        beyond,
    )
    assert _refused(served, stage, stage.participant.headers, post=True) == (
        (403, "NOT_PROJECT_MANAGER", {"missing_condition": "is_project_manager"}),
        guards,
    )
    absent = f"{PROJECTS}/{uuid4()}/subprojects"
    assert _refused(served, stage, stage.reader.headers, path=absent, post=False) == (
        HIDDEN,
        beyond,
    )
    # An identifier that names no project: its quality is not read, the refusal is the same.
    malformed = f"{PROJECTS}/no-project/subprojects"
    assert _refused(served, stage, stage.manager.headers, path=malformed, post=False) == (
        HIDDEN,
        [MAINTENANCE, ACCOUNT | PERMISSIONS],
    )


def _signed_in(served: ContractClient, stage: Scene) -> None:
    """Make the first request of each session, which notes the moment of its sign-in (US-3550)."""
    for who in (stage.outsider, stage.reader, stage.participant):
        assert served.get("/api/v1/me", headers=who.headers).status_code == 200


def _no_quality(stage: Scene) -> None:
    with stage.owner.begin() as connection:
        connection.execute(
            delete(Contributor).where(Contributor.user_account_id == stage.participant.user_id)
        )


def _no_permission(stage: Scene) -> None:
    stripped_of(stage.database, stage.participant, "project_settings.read")


@pytest.mark.parametrize("withdraw", [_no_quality, _no_permission])
def test_what_was_read_for_a_request_serves_no_other(
    served: ContractClient, stage: Scene, withdraw: Callable[[Scene], None]
) -> None:
    # The same session, the same token, the same process: what is withdrawn between two requests
    # refuses the second.
    path = f"{PROJECTS}/{stage.project['project_id']}/subprojects"
    assert served.get(path, headers=stage.participant.headers).status_code == 200
    withdraw(stage)
    refusal, _ = _refused(served, stage, stage.participant.headers, post=False)
    assert refusal == HIDDEN


def test_a_route_that_evaluates_no_permission_reads_none_with_the_account(
    served: ContractClient, stage: Scene
) -> None:
    _signed_in(served, stage)
    with transactions(stage.database.engine) as opened:
        assert served.get("/api/v1/me", headers=stage.reader.headers).status_code == 200
    assert [set[str]().union(*(tables_of(each) for each in sent)) for sent in opened[:2]] == [
        MAINTENANCE,
        ACCOUNT,
    ]


@pytest.mark.requirement("WF-ADM-0210-A")
def test_a_technical_account_costs_no_more_than_a_person_its_first_request_included(
    served: ContractClient, stage: Scene
) -> None:
    # Nothing is noted of its first sign-in, which it never makes: no transaction is opened for it.
    _signed_in(served, stage)
    known = _listed_by(served, stage)
    names = dict.fromkeys(("last_name", "first_name", "email", "first_signed_in_at"))
    _account(stage, stage.participant.user_id, **names, origin="technical", label="Import")
    assert _listed_by(served, stage) == known
    assert _listed_by(served, stage) == known


def _listed_by(served: ContractClient, stage: Scene) -> list[list[str]]:
    """Read the subprojects as the participant; give the statements of each transaction."""
    path = f"{PROJECTS}/{stage.project['project_id']}/subprojects"
    with transactions(stage.database.engine) as opened:
        assert served.get(path, headers=stage.participant.headers).status_code == 200
    return opened


def test_a_person_admitted_by_the_request_is_judged_as_any_other(
    served: ContractClient, stage: Scene, realm: TestRealm, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Her account did not exist when the caller was read: the guards read what they judge, she
    # holds no role yet, and the project does not exist for her.
    subject = f"subject-{uuid4()}"
    provided = ProviderAccount(
        subject=subject,
        last_name="Annuaire",
        first_name="Dominique",
        email="dominique.annuaire@waterfall.test",
        is_federated=True,
        is_relayed=False,
    )

    def read_account(_: KeycloakAdmin, asked: str) -> ProviderAccount:
        assert asked == subject
        return provided

    monkeypatch.setattr(KeycloakAdmin, "read_account", read_account)
    path = f"{PROJECTS}/{stage.project['project_id']}/subprojects"
    headers = bearer(realm.token(subject, KEY))
    with transactions(stage.database.engine) as opened:
        answer = served.get(path, headers=headers)
    assert (answer.status_code, answer.json()["code"]) == (404, "NOT_FOUND")
    # The guards read themselves, each in its transaction: her permissions, then her quality.
    read = [set[str]().union(*(tables_of(each) for each in sent)) for sent in opened]
    assert read[-2:] == [PERMISSIONS, QUALITY]
    answer = served.get(path, headers=headers)
    assert (answer.status_code, answer.json()["code"]) == (404, "NOT_FOUND")
