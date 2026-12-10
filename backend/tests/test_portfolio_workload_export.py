# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The export of the detail of the aggregated workload of the portfolio (US-4270/L2, WF-IHM-0130).

``requestPortfolioExport``, run by the worker, then ``getBackgroundTaskResult``: the workbook read
back by openpyxl against what ``getPortfolioWorkload`` gives the screen with the same parameters, on
the four projects of the fabrics (``portfolio_support``). The account that asked is judged again,
and the scope resolved, when the task runs (WF-ADM-0110): what changed between the request and the
execution is what the file holds. Every answer is checked against the contract.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from imports_trial import AT_ONCE
from portfolio_listing_support import READ, revision_of, served
from portfolio_support import Portfolio, another_in_progress, at, portfolio
from projects_support import MANAGING, Scene, person
from projects_support import scene as make_scene
from sqlalchemy import delete, select, update
from support import ContractClient
from test_breakdown_export import figures, head_of, months_of, sheet_of, table_of, total_of
from test_portfolio_workload import keep, second_project

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.tables import AccessRolePermission, Permission, UserAccessRole
from waterfall.core.exchanges.interface import (
    EXPORT_PERMISSIONS,
    ExportedFile,
    PortfolioExportReading,
    exporters,
    register_exporter,
)
from waterfall.core.portfolio.interface import WORKLOAD_DETAIL_KIND, WORKLOAD_READ
from waterfall.core.projects.interface import (
    ExitRequest,
    Viewer,
    exit_project,
    stored_lock_version,
)
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import Act
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import BackgroundTask
from waterfall.worker.exchanges import ExportTask
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from projects_support import Person
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

EXPORTS = "/api/v1/portfolio/exports"
TASKS = "/api/v1/tasks"
SPREADSHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
KIND = "portfolio_workload_detail"
JUNE = "2026-06"
D = Decimal
# The instant the worker exports at on the current day, after the whole chronology of the fabrics.
NOW = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)
# The day after, at the same hour, whatever the time zone of the installation.
NEXT_DAY = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
# The exporter, whose clock the reading of the current day reads.
WORKLOAD_DETAIL = "waterfall.core.portfolio.interface.workload_detail"


@pytest.fixture
def export_services(
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> Services:
    """Give the services of the API on the database, the queue and the bucket of the test."""
    administration = KeycloakAdmin(keycloak, realm_settings)
    return Services(database, keycloak, administration, queue, backups_bucket)


@pytest.fixture
def api(contract: OpenAPI, export_services: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    app = create_app(export_services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def fabrics(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Portfolio:
    """Give the four projects of the fabrics, on the platform of a scene."""
    stage: Scene = make_scene(api, owner, database, realm)
    return portfolio(api, stage)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker that runs the exports, into the bucket of the test."""
    queue.prepare()
    return Worker(database, queue, {"export": ExportTask(backups_bucket)}, "worker", AT_ONCE)


def ask(api: ContractClient, who: Person, **body: Any) -> Any:
    """Request the export of the detail of the aggregated workload, with the parameters given."""
    return api.post(EXPORTS, headers=who.headers, json={"kind": KIND, **body})


def ran(api: ContractClient, worker: Worker, who: Person, task_id: str) -> Any:
    """Have the worker run a task; give it as its requester follows it."""
    assert worker.step()
    followed = api.get(f"{TASKS}/{task_id}", headers=who.headers)
    assert followed.status_code == 200, followed.text
    return followed.json()


def asked_and_ran(api: ContractClient, worker: Worker, who: Person, **body: Any) -> Any:
    """Request an export, have the worker run it; give the task as its requester follows it."""
    answer = ask(api, who, **body)
    assert answer.status_code == 202, answer.text
    return ran(api, worker, who, answer.json()["task_id"])


def downloaded(api: ContractClient, who: Person, task: Any) -> Any:
    """Download the file of a task that succeeded, its binary body read as it comes."""
    assert task["status"] == "succeeded", task
    answer = api.client.get(f"{TASKS}/{task['task_id']}/result", headers=who.headers)
    assert answer.status_code == 200, answer.text
    return answer


def assert_table(sheet: Any, shown: dict[str, Any]) -> None:
    """Assert a sheet holds the roles of the reading in order, in hours, and its monthly totals."""
    table = table_of(sheet)
    months = shown["months"]
    assert table[0][1:] == ("Rôle", *months, "Total")
    rows = table[1:-1]
    assert [(row[0], row[1]) for row in rows] == [(0, role["label"]) for role in shown["roles"]]
    for row, role in zip(rows, shown["roles"], strict=True):
        hours = months_of(role["months"], "hours")
        assert figures(row, months) == hours
        assert total_of(row) == sum(hours.values(), D(0))
    totals = months_of(shown["monthly_totals"], "hours")
    assert table[-1][1] == "Total"
    assert figures(table[-1], months) == totals
    assert total_of(table[-1]) == sum(totals.values(), D(0))


def nothing_queued(database: Database) -> None:
    """Assert no task was written."""
    with database.transaction() as session:
        assert session.scalars(select(BackgroundTask.id)).all() == []


@pytest.mark.requirement("WF-IHM-0130-A")
def test_the_detail_of_the_aggregated_workload_exported_bears_its_scope_and_date_of_calculation(
    api: ContractClient, owner: Engine, fabrics: Portfolio, worker: Worker
) -> None:
    # « le détail du plan de charge agrégé exporté porte le périmètre et la date de calcul » : the
    # projects in progress and in pricing at the date of the witness, the second project in
    # progress and the offer at 40 % with their June hours; the file holds the rows of the screen
    # in its order, in hours, and names the states, the projects retained, the node, the date.
    role = fabrics.costs.role
    keep(owner, revision_of(fabrics, "running"), {role: {JUNE: "100.00", "2026-07": "20.00"}})
    keep(owner, second_project(api, fabrics), {role: {JUNE: "150.00"}})
    keep(owner, revision_of(fabrics, "offer"), {role: {JUNE: "100.00"}})
    reader = fabrics.stage.reader
    query = f"{READ}&states=in_progress,pricing&horizon_months=4&under_load_threshold=0.4"
    shown = served(api, reader, "workload", query)
    assert shown["scope"]["project_count"] == 3
    body = {
        "states": ["in_progress", "pricing"],
        "as_of": "2026-06-03",
        "horizon_months": 4,
        "under_load_threshold": "0.4",
    }
    answer = downloaded(api, reader, asked_and_ran(api, worker, reader, **body))
    assert answer.headers["content-type"] == SPREADSHEET
    disposition = answer.headers["content-disposition"]
    assert 'filename="portefeuille-plan-de-charge-2026-06-03.xlsx"' in disposition
    sheet = sheet_of(answer.content)
    head = head_of(sheet)
    computed = head.pop("Calculé le (UTC)")
    assert isinstance(computed, datetime)
    assert head == {
        "Vue": "Plan de charge agrégé du portefeuille",
        "États retenus": "En cours, Chiffrage",
        "Projets retenus": "3",
        "Nœud d’organisation": "Tous les rôles",
        "Date de calcul": "2026-06-03",
        "Horizon": "4 mois, de 2026-06 à 2026-09",
        "Unité": "Heures",
    }
    assert_table(sheet, shown)
    # 100 + 150 + 40 % of 100, as the screen sums them.
    assert figures(table_of(sheet)[-1], shown["months"])[JUNE] == D("290.00")


@pytest.mark.requirement("WF-IHM-0130-A")
def test_a_project_that_leaves_the_scope_between_the_request_and_the_task_is_not_exported(
    api: ContractClient, fabrics: Portfolio, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The scope is the one the requester may read when the worker runs the task, recomputed then
    # (WF-ADM-0110, EP-42 « Modules ») : on the current day, two projects in progress of eight hours
    # each; the second is completed after the request and before the task, and is not exported.
    for module in ("waterfall.api.portfolio_workload", WORKLOAD_DETAIL):
        monkeypatch.setattr(f"{module}.utc_now", lambda: NOW)
    second = another_in_progress(api, fabrics, "Second chantier", "PRJ-4270")
    reader = fabrics.stage.reader
    before = served(api, reader, "workload", "horizon_months=24")
    assert before["scope"]["project_count"] == 2
    assert sum(D(each["hours"]) for each in before["monthly_totals"]) == D("16.00")
    answer = ask(api, reader, horizon_months=24)
    assert answer.status_code == 202, answer.text
    completed(fabrics, second)
    task = ran(api, worker, reader, answer.json()["task_id"])
    sheet = sheet_of(downloaded(api, reader, task).content)
    after = served(api, reader, "workload", "horizon_months=24")
    assert after["scope"]["project_count"] == 1
    head = head_of(sheet)
    assert (head["Projets retenus"], head["Date de calcul"]) == ("1", "2026-11-19")
    assert head["Calculé le (UTC)"] == NOW.replace(tzinfo=None)
    assert_table(sheet, after)
    assert total_of(table_of(sheet)[-1]) == D("8.00")


def completed(fabrics: Portfolio, project_id: UUID) -> None:
    """Complete a project in progress, as its manager does, on 19 November."""
    stage = fabrics.stage
    viewer = Viewer(stage.manager.user_id, MANAGING)
    with (
        logging_context(correlation_id="portfolio-export"),
        stage.database.transaction() as session,
    ):
        request = ExitRequest("completed", None, stored_lock_version(session, project_id))
        exit_project(session, project_id, request, Act(stage.manager.user_id, at(11, 19)), viewer)


def withdrawn(database: Database, who: Person) -> None:
    """Withdraw every role of an account."""
    with database.transaction() as session:
        session.execute(delete(UserAccessRole).where(UserAccessRole.user_account_id == who.user_id))


def permission_withdrawn(database: Database, who: Person) -> None:
    """Withdraw every permission of the roles of an account, which keeps them."""
    with database.transaction() as session:
        held = select(UserAccessRole.access_role_id).where(
            UserAccessRole.user_account_id == who.user_id
        )
        session.execute(
            delete(AccessRolePermission).where(AccessRolePermission.access_role_id.in_(held))
        )


def deactivated(database: Database, who: Person) -> None:
    """Deactivate an account, its roles kept."""
    with database.transaction() as session:
        session.execute(
            update(UserAccount).where(UserAccount.id == who.user_id).values(state="deactivated")
        )


@pytest.mark.story("US-4270")
@pytest.mark.requirement("WF-ADM-0110-A")
@pytest.mark.parametrize(
    "change",
    [withdrawn, deactivated, permission_withdrawn],
    ids=["withdrawn", "deactivated", "permission_withdrawn"],
)
def test_an_account_that_lost_the_reading_before_the_task_runs_gets_no_file(
    api: ContractClient, fabrics: Portfolio, worker: Worker, realm: TestRealm, change: Any
) -> None:
    # « Ce qui est servi après avoir été demandé — le fichier d'un export — est évalué de nouveau
    # quand il est servi : un retrait de droits ou une désactivation survenu entre-temps le refuse »
    # (WF-ADM-0110): the task fails with the refusal of the reading, nothing produced — where the
    # same account, unchanged, has its file.
    database = fabrics.stage.database
    lou = person(database, realm, "portfolio_workload.read", name="Lou")
    kept = asked_and_ran(api, worker, lou, as_of="2026-06-03")
    assert kept["status"] == "succeeded", kept
    answer = ask(api, lou, as_of="2026-06-03")
    assert answer.status_code == 202, answer.text
    task_id = answer.json()["task_id"]
    change(database, lou)
    assert worker.step()
    with database.transaction() as session:
        row = session.get_one(BackgroundTask, UUID(task_id))
        assert row.status == "failed"
        assert row.problem is not None
        assert (row.problem["status"], row.problem["code"]) == (404, "NOT_FOUND")
        assert row.result is None


@pytest.mark.story("US-4270")
def test_the_export_is_refused_as_its_reading_to_who_cannot_read_it(
    api: ContractClient, fabrics: Portfolio, database: Database
) -> None:
    # « l'export est offert à qui peut lire la table, et refusé comme sa lecture » : the project
    # manager, who does not read the portfolio, is answered 404 as by the reading, nothing queued;
    # an anonymous caller, 401.
    manager = fabrics.stage.manager
    assert served(api, fabrics.stage.reader, "workload", READ)
    assert api.get(f"/api/v1/portfolio/workload?{READ}", headers=manager.headers).status_code == 404
    refused = ask(api, manager)
    assert refused.status_code == 404, refused.text
    assert refused.json()["code"] == "NOT_FOUND"
    assert api.post(EXPORTS, json={"kind": KIND}).status_code == 401
    nothing_queued(database)


@pytest.mark.story("US-4270")
@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"kind": "workload_detail"}, ("/kind", "VALIDATION_FAILED", None)),
        ({"horizon_months": 241}, ("/horizon_months", "VALUE_OUT_OF_RANGE", {"maximum": 240})),
        ({"horizon_months": 0}, ("/horizon_months", "VALUE_OUT_OF_RANGE", {"minimum": 1})),
        (
            {"under_load_threshold": "1.5"},
            ("/under_load_threshold", "VALUE_OUT_OF_RANGE", {"minimum": 0, "maximum": 1}),
        ),
        (
            {"under_load_threshold": "-0.1"},
            ("/under_load_threshold", "VALUE_OUT_OF_RANGE", {"minimum": 0, "maximum": 1}),
        ),
    ],
    ids=["project_kind", "horizon_above", "horizon_below", "threshold_above", "threshold_below"],
)
def test_a_kind_of_a_project_or_a_parameter_out_of_its_bounds_is_refused_at_its_field(
    api: ContractClient,
    fabrics: Portfolio,
    database: Database,
    body: dict[str, Any],
    field: tuple[str, str, dict[str, int] | None],
) -> None:
    # As `getPortfolioWorkload` refuses them, the bound crossed named; a kind of a project has its
    # revision, and `requestExport` (#5977). Nothing is queued.
    answer = api.post(EXPORTS, headers=fabrics.stage.reader.headers, json={"kind": KIND, **body})
    assert answer.status_code == 422, answer.text
    pointer, code, params = field
    found = answer.json()["fields"]
    assert [(each["pointer"], each["code"]) for each in found] == [(pointer, code)]
    if params is not None:
        assert found[0]["params"] == params
    nothing_queued(database)


@pytest.mark.story("US-4270")
def test_an_unknown_node_fails_the_task_with_the_refusal_of_the_reading(
    api: ContractClient, fabrics: Portfolio, worker: Worker
) -> None:
    # What the reading refuses is refused by the task, which fails, nothing produced (#5977).
    reader = fabrics.stage.reader
    task = asked_and_ran(api, worker, reader, as_of="2026-06-03", org_node_id=str(uuid4()))
    assert task["status"] == "failed", task
    problem = task["problem"]
    assert (problem["status"], problem["code"]) == (422, "VALIDATION_FAILED")
    named = [(each["pointer"], each["code"]) for each in problem["fields"]]
    assert named == [("/query/org_node_id", "UNKNOWN_ORG_NODE")]


@pytest.mark.story("US-4270")
def test_the_reading_asked_is_kept_by_the_task_as_it_was_asked() -> None:
    # The order the worker gives the exporter holds the reading of the request, every parameter.
    asked = PortfolioExportReading(
        states=("in_progress", "pricing"),
        as_of=date(2026, 6, 3),
        org_node_id=UUID(int=5),
        horizon_months=12,
        under_load_threshold=D("0.35"),
    )
    assert PortfolioExportReading.kept(asked.written()) == asked
    default = PortfolioExportReading((), None, None, 6, D("0.5"))
    assert PortfolioExportReading.kept(default.written()) == default


class _Nothing:
    """An exporter of either nature, that gives nothing: it is never run."""

    def export(self, session: Any, order: Any) -> ExportedFile:
        raise NotImplementedError

    def export_portfolio(self, session: Any, order: Any) -> ExportedFile:
        raise NotImplementedError


@pytest.mark.story("US-4270")
def test_an_exporter_is_registered_for_a_kind_of_its_own_nature_alone() -> None:
    # A portfolio exporter under a kind of a project would fail the task at its run, one of a
    # project under the kind of the portfolio as well: both are refused when they are registered.
    class OfAProject:
        def export(self, session: Any, order: Any) -> ExportedFile:
            raise NotImplementedError

    before = dict(exporters())
    with pytest.raises(ValueError, match="nature"):
        register_exporter("spending_detail", _Nothing())
    with pytest.raises(ValueError, match="nature"):
        register_exporter("portfolio_workload_detail", OfAProject())
    assert dict(exporters()) == before


@pytest.mark.requirement("WF-ADM-0110-A")
def test_the_kind_of_the_portfolio_is_judged_by_the_permission_of_its_reading() -> None:
    # The permission that judges the file, named once for the kind (#6164), is the one of the
    # reading it repeats, ``getPortfolioWorkload``: the request, the task and the download ask it.
    assert WORKLOAD_DETAIL_KIND == KIND
    assert EXPORT_PERMISSIONS[WORKLOAD_DETAIL_KIND] == WORKLOAD_READ


def reading_withdrawn(database: Database, who: Person) -> None:
    """Withdraw the permission of the reading from the roles of an account; they keep the rest."""
    with database.transaction() as session:
        held = select(UserAccessRole.access_role_id).where(
            UserAccessRole.user_account_id == who.user_id
        )
        reading = select(Permission.id).where(Permission.code == WORKLOAD_READ)
        session.execute(
            delete(AccessRolePermission).where(
                AccessRolePermission.access_role_id.in_(held),
                AccessRolePermission.permission_id.in_(reading),
            )
        )


@pytest.mark.requirement("WF-ADM-0110-A")
def test_an_account_that_lost_the_reading_after_the_task_succeeded_does_not_download_its_file(
    api: ContractClient,
    fabrics: Portfolio,
    worker: Worker,
    realm: TestRealm,
    backups_bucket: Bucket,
) -> None:
    # « Ce qui est servi après avoir été demandé — le fichier d'un export — est évalué de nouveau
    # quand il est servi : un retrait de droits […] survenu entre-temps le refuse » (WF-ADM-0110,
    # #6164): the reading withdrawn from her role once the file is written, Lou keeps the role, its
    # other permission and her session, and still follows her task; the file is refused as the
    # reading is (404), and kept, the result not consumed.
    database = fabrics.stage.database
    lou = person(database, realm, WORKLOAD_READ, "planning.read", name="Lou")
    task = asked_and_ran(api, worker, lou, as_of="2026-06-03")
    assert task["status"] == "succeeded", task
    reading_withdrawn(database, lou)
    refused = api.get(f"{TASKS}/{task['task_id']}/result", headers=lou.headers)
    assert refused.status_code == 404, refused.text
    assert refused.json()["code"] == "NOT_FOUND"
    followed = api.get(f"{TASKS}/{task['task_id']}", headers=lou.headers)
    assert followed.status_code == 200, followed.text
    assert followed.json()["result_url"] == task["result_url"]
    assert backups_bucket.size(f"exports/{task['task_id']}.xlsx") is not None


@pytest.mark.requirement("WF-IHM-0130-A")
def test_an_export_without_as_of_asked_the_day_before_bears_the_day_it_runs(
    api: ContractClient, fabrics: Portfolio, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « Null or absent, the day the task runs » (#6165): asked on 19 November without `as_of`, run
    # on the 20th, the file reads the live contributions as the screen reads them on the 20th, and
    # bears that day; the task keeps no day of its request.
    clock = [NOW]
    for module in ("waterfall.api.portfolio_workload", WORKLOAD_DETAIL):
        monkeypatch.setattr(f"{module}.utc_now", lambda: clock[0])
    reader = fabrics.stage.reader
    eve = served(api, reader, "workload", "horizon_months=24")
    assert eve["scope"]["as_of"] == "2026-11-19"
    answer = ask(api, reader, horizon_months=24)
    assert answer.status_code == 202, answer.text
    task_id = answer.json()["task_id"]
    with fabrics.stage.database.transaction() as session:
        payload = session.get_one(BackgroundTask, UUID(task_id)).payload
        assert payload["reading"]["as_of"] is None
    clock[0] = NEXT_DAY
    task = ran(api, worker, reader, task_id)
    file = downloaded(api, reader, task)
    disposition = file.headers["content-disposition"]
    assert 'filename="portefeuille-plan-de-charge-2026-11-20.xlsx"' in disposition
    sheet = sheet_of(file.content)
    head = head_of(sheet)
    assert head["Date de calcul"] == "2026-11-20"
    assert head["Calculé le (UTC)"] == NEXT_DAY.replace(tzinfo=None)
    shown = served(api, reader, "workload", "horizon_months=24")
    assert shown["scope"]["as_of"] == "2026-11-20"
    assert head["Projets retenus"] == str(shown["scope"]["project_count"])
    assert_table(sheet, shown)
