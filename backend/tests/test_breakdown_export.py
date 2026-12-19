# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The exports of the monthly breakdown tables of a project, served (US-4270/L1, WF-IHM-0130).

``requestExport`` of the kinds ``spending_detail`` and ``workload_detail``, run by the worker, then
``getBackgroundTaskResult``: the workbook read back by openpyxl against what ``getProjectSpending``
and ``getProjectWorkload`` give the screen with the same parameters, on the project of
``workload_support`` (a role of eight hours a weekday, a task from 2 November to 31 December 2026).
Every answer is checked against the contract.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from day_indicators_support import subproject
from fastapi.testclient import TestClient
from imports_trial import AT_ONCE
from nodes_support import mark
from openpyxl import load_workbook
from projects_support import contribute, person
from sqlalchemy import select, update
from support import ContractClient
from workload_support import NOV_DEC, NOVEMBER, Site, make_below, make_site

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.cost_settings.interface import read_reference_settings
from waterfall.core.exchanges.interface import ExportReading
from waterfall.core.projects.tables import Project
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.tasks import BackgroundTask
from waterfall.worker.exchanges import ExportTask
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from collections.abc import Callable

    from openapi_core import OpenAPI
    from openpyxl.worksheet.worksheet import Worksheet
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

type Clock = Callable[[date], None]
TASKS = "/api/v1/tasks"
SPREADSHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
D = Decimal
CENT = D("0.01")
# The instant the screen reads and the worker exports at; Excel keeps no zone: it is in UTC.
NINE_UTC = datetime(2026, 10, 15, 9, 0, tzinfo=UTC)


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
def site(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Site:
    """Give a platform, a project its manager made, its revision opened, and a role to load."""
    return make_site(api, owner, database, realm)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker that runs the exports, into the bucket of the test."""
    queue.prepare()
    return Worker(database, queue, {"export": ExportTask(backups_bucket)}, "worker", AT_ONCE)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Give the means to set the day the screen reads, the worker exports and marks on."""

    def set_day(day: date) -> None:
        now = datetime(day.year, day.month, day.day, 9, 0, tzinfo=UTC)
        for module in (
            "waterfall.api.spending",
            "waterfall.api.workload",
            "waterfall.core.estimate.interface.breakdowns",
            "nodes_support",
        ):
            monkeypatch.setattr(f"{module}.utc_now", lambda: now)

    return set_day


def screen(site: Site, table: str, query: dict[str, str]) -> dict[str, Any]:
    """Read a table as the screen does, with its parameters."""
    text = "&".join(f"{name}={value}" for name, value in query.items())
    answer = site.api.get(f"{site.path}/{table}?{text}", headers=site.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def ask(site: Site, revision_id: str, kind: str, reading: dict[str, Any], who: Any = None) -> Any:
    """Request the export of a table, for a revision and the reading of the screen."""
    headers = (who or site.stage.manager).headers
    body = {"kind": kind, "revision_id": revision_id, "reading": reading}
    return site.api.post(f"{site.path}/exports", headers=headers, json=body)


def ran(site: Site, worker: Worker, revision_id: str, kind: str, reading: dict[str, Any]) -> Any:
    """Request an export, have the worker run it; give the task as its requester follows it."""
    answer = ask(site, revision_id, kind, reading)
    assert answer.status_code == 202, answer.text
    task_id = answer.json()["task_id"]
    assert worker.step()
    followed = site.api.get(f"{TASKS}/{task_id}", headers=site.stage.manager.headers)
    assert followed.status_code == 200, followed.text
    return followed.json()


def downloaded(site: Site, task_id: str) -> Any:
    """Download the result of a task as its requester does, its binary body read as it comes.

    Beside the check of the contract, as the other exports of a workbook: the validator reads a
    binary body as a string, which a workbook is not.
    """
    return site.api.client.get(f"{TASKS}/{task_id}/result", headers=site.stage.manager.headers)


def sheet_of(content: bytes) -> Worksheet:
    """Open the one sheet of an exported workbook."""
    book = load_workbook(BytesIO(content))
    assert len(book.worksheets) == 1
    return book.worksheets[0]


def head_of(sheet: Worksheet) -> dict[str, Any]:
    """Give the provenance at the head of a sheet, header and value, down to the blank row."""
    found: dict[str, Any] = {}
    for header, value in sheet.iter_rows(min_col=1, max_col=2, values_only=True):
        if header is None:
            return found
        found[str(header)] = value
    return found


def level_of(sheet: Worksheet, number: int) -> int:
    """Give the level of plan of a row of a sheet (openpyxl does not type its dimensions)."""
    dimension: Any = sheet.row_dimensions[number]
    return int(dimension.outline_level)


def table_of(sheet: Worksheet) -> list[tuple[Any, ...]]:
    """Give the table of a sheet, from its row of headers, each row with its level of plan."""
    first = len(head_of(sheet)) + 2
    return [
        (level_of(sheet, number), *values)
        for number, values in enumerate(sheet.iter_rows(min_row=first, values_only=True), first)
    ]


def figures(row: tuple[Any, ...], months: list[str]) -> dict[str, D]:
    """Give the figures of a row of the table by month, a blank month left out, all numbers."""
    held = dict(zip(months, row[2:-1], strict=True))
    assert all(isinstance(each, int | float) for each in held.values() if each is not None)
    return {month: D(str(each)).quantize(CENT) for month, each in held.items() if each is not None}


def months_of(entries: list[dict[str, str]], key: str) -> dict[str, D]:
    """Give the months the API gives a row, by month."""
    return {each["month"]: D(each[key]) for each in entries}


def total_of(row: tuple[Any, ...]) -> D:
    """Give the total of a row of the table, a number."""
    assert isinstance(row[-1], int | float)
    return D(str(row[-1])).quantize(CENT)


@pytest.mark.requirement("WF-IHM-0130-A")
def test_the_detail_of_a_spending_projection_exported_is_a_workbook_of_the_screen_in_numbers(
    site: Site, worker: Worker, clock: Clock
) -> None:
    # « Le détail d'une projection de dépenses exporté est un fichier Excel dont les montants sont
    # des nombres, dont le total de chaque mois égale celui de l'écran, et qui porte le nom du
    # projet, la révision, la base et la date de calcul. » The reference, marked « v1.0 », exported
    # from the revision opened after it, with the payment delays and the scope of the screen.
    clock(date(2026, 10, 15))
    site.material(site.task("Câblage", NOV_DEC), "1000.01")
    site.labour(site.task("Pose", NOVEMBER), "100")
    current = site.referenced().revision["revision_id"]
    query = {"basis": "reference_budget", "payment_delays": "true", "subproject_id": "unassigned"}
    shown = screen(site, "spending", query)
    reading = {"basis": "reference_budget", "payment_delays": True, "subproject_id": "unassigned"}
    task = ran(site, worker, current, "spending_detail", reading)
    assert task["status"] == "succeeded", task
    answer = downloaded(site, task["task_id"])
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"] == SPREADSHEET
    assert "-v1.0-depenses.xlsx" in answer.headers["content-disposition"]
    sheet = sheet_of(answer.content)
    with site.stage.database.transaction() as session:
        currency = read_reference_settings(session).currency_code
    assert head_of(sheet) == {
        "Projet": site.stage.project["label"],
        "Révision": "v1.0",
        "Base": "Budget de la révision de référence",
        "Sous-projet": "Hors sous-projet",
        "Délais de paiement": "Oui",
        "Devise": currency,
        "Calculé le (UTC)": NINE_UTC.replace(tzinfo=None),
    }
    table = table_of(sheet)
    months = [each["month"] for each in shown["monthly_totals"]]
    assert months == ["2026-11", "2026-12"]
    assert table[0][1:] == ("Nature / catégorie de coût", *months, "Total")
    # The same rows in the same order: each nature, then its categories one level of plan below.
    rows = table[1:-1]
    expected: list[tuple[int, dict[str, Any]]] = []
    for nature in shown["cost_types"]:
        expected.append((0, nature))
        expected.extend((1, each) for each in nature["categories"])
    assert [(row[0], row[1]) for row in rows] == [(lvl, each["label"]) for lvl, each in expected]
    for row, (_, each) in zip(rows, expected, strict=True):
        assert figures(row, months) == months_of(each["months"], "amount")
        assert total_of(row) == D(each["total"])
    totals = table[-1]
    assert totals[1] == "Total"
    assert figures(totals, months) == months_of(shown["monthly_totals"], "amount")
    assert total_of(totals) == D(shown["total"])


@pytest.mark.requirement("WF-IHM-0130-A")
def test_the_detail_of_a_workload_exported_is_in_hours_by_role_then_task_as_the_screen_gives_it(
    site: Site, worker: Worker, clock: Clock
) -> None:
    # The detail of the plan de charge of a project is exported likewise, in hours, and bears the
    # name of the project, the revision, the basis and the date of calculation: here the revision
    # under way, on its remaining to commit, every role.
    clock(date(2026, 10, 15))
    site.labour(site.task("Câblage", NOV_DEC), "352")
    site.labour(site.task("Pose", NOVEMBER), "100")
    current = site.tree.revision["revision_id"]
    shown = screen(site, "workload", {"basis": "current_remaining"})
    task = ran(site, worker, current, "workload_detail", {"basis": "current_remaining"})
    assert task["status"] == "succeeded", task
    answer = downloaded(site, task["task_id"])
    assert answer.status_code == 200, answer.text
    assert "-en-cours-plan-de-charge.xlsx" in answer.headers["content-disposition"]
    sheet = sheet_of(answer.content)
    assert head_of(sheet) == {
        "Projet": site.stage.project["label"],
        "Révision": "En cours",
        "Base": "Reste à engager de la révision en cours",
        "Nœud d’organisation": "Tous les rôles",
        "Unité": "Heures",
        "Calculé le (UTC)": NINE_UTC.replace(tzinfo=None),
    }
    table = table_of(sheet)
    months = [each["month"] for each in shown["monthly_totals"]]
    assert months == ["2026-11", "2026-12"]
    assert table[0][1:] == ("Rôle / tâche", *months, "Total")
    rows = table[1:-1]
    expected: list[tuple[int, dict[str, Any], D]] = []
    for role in shown["roles"]:
        expected.append((0, role, sum((D(each["hours"]) for each in role["months"]), D(0))))
        expected.extend((1, each, D(each["hours"])) for each in role["tasks"])
    assert [(row[0], row[1]) for row in rows] == [(lvl, each["label"]) for lvl, each, _ in expected]
    assert [row[1] for row in rows if row[0] == 1] == ["Câblage", "Pose"]
    for row, (_, each, total) in zip(rows, expected, strict=True):
        assert figures(row, months) == months_of(each["months"], "hours")
        assert total_of(row) == total
    totals = table[-1]
    assert figures(totals, months) == months_of(shown["monthly_totals"], "hours")
    assert total_of(totals) == D("452.00")


@pytest.mark.story("US-4270")
@pytest.mark.requirement("WF-DAT-0120-A")
def test_an_exported_table_is_kept_until_downloaded_once_then_gone(
    site: Site, worker: Worker, clock: Clock, database: Database
) -> None:
    # Produced by the worker, kept and deleted as the other exports: its file is in the storage
    # until its first complete download, its task's result then consumed.
    clock(date(2026, 10, 15))
    site.labour(site.task("Pose", NOVEMBER), "100")
    current = site.tree.revision["revision_id"]
    task = ran(site, worker, current, "spending_detail", {"basis": "current_remaining"})
    assert task["status"] == "succeeded", task
    with database.transaction() as session:
        row = session.get_one(BackgroundTask, UUID(task["task_id"]))
        assert row.result is not None
        assert row.result["object_key"] == f"exports/{task['task_id']}.xlsx"
    assert downloaded(site, task["task_id"]).status_code == 200
    assert downloaded(site, task["task_id"]).status_code == 404


@pytest.mark.story("US-4270")
@pytest.mark.parametrize("kind", ["spending_detail", "workload_detail"])
def test_the_export_of_a_table_is_refused_as_its_reading_to_who_cannot_read_it(
    site: Site, realm: TestRealm, database: Database, kind: str
) -> None:
    # Offered to whoever may read the table, refused as its reading: the command `export_estimate`
    # is absent without `estimate.read`, refused 403 naming it, nothing queued (#6025, #2483).
    planner = person(database, realm, "planning.read", name="Zoé")
    contribute(database, site.stage.project["project_id"], planner, "contributor")
    current = site.tree.revision["revision_id"]
    answer = ask(site, current, kind, {"basis": "current_remaining"}, planner)
    assert answer.status_code == 403, answer.text
    assert answer.json()["code"] == "PERMISSION_MISSING"
    assert answer.json()["params"] == {"missing_permission": "estimate.read"}
    with database.transaction() as session:
        # The task that opened the revision apart (US-4910).
        assert (
            session.scalars(
                select(BackgroundTask.id).where(BackgroundTask.kind != "revision_open")
            ).all()
            == []
        )


@pytest.mark.story("US-4270")
@pytest.mark.parametrize(
    "case",
    [
        ("spending_detail", {"basis": "reference_budget"}, (409, "STATE_FORBIDS_OPERATION", None)),
        (
            "workload_detail",
            {"basis": "marked_remaining"},
            (422, "VALIDATION_FAILED", ("/query/revision_id", "VALIDATION_FAILED")),
        ),
        (
            "spending_detail",
            {"basis": "current_remaining", "subproject_id": str(UUID(int=7))},
            (422, "VALIDATION_FAILED", ("/query/subproject_id", "UNKNOWN_SUBPROJECT")),
        ),
    ],
    ids=["no_reference", "revision_not_marked", "unknown_subproject"],
)
def test_what_the_reading_refuses_fails_the_task_with_its_refusal_and_produces_nothing(
    site: Site,
    worker: Worker,
    clock: Clock,
    case: tuple[str, dict[str, Any], tuple[int, str, tuple[str, str] | None]],
) -> None:
    # A basis the project lacks, a revision that is not marked for the remaining of a marked one,
    # a subproject it does not have: the task fails with the refusal of the reading (#5977).
    kind, reading, refused = case
    clock(date(2026, 10, 15))
    current = site.tree.revision["revision_id"]
    task = ran(site, worker, current, kind, reading)
    assert task["status"] == "failed", task
    status, code, field = refused
    problem = task["problem"]
    assert (problem["status"], problem["code"]) == (status, code)
    # The field the reading names, with its code; a refusal of state names none.
    named = [(each["pointer"], each["code"]) for each in problem.get("fields", [])]
    assert named == ([field] if field else [])
    # No file: the result of a task that did not succeed lacks its condition.
    assert downloaded(site, task["task_id"]).status_code == 409


@pytest.mark.story("US-4270")
def test_the_reading_asked_is_kept_by_the_task_as_it_was_asked() -> None:
    # The order the worker gives the exporter holds the reading of the request, every parameter.
    asked = ExportReading(
        "marked_remaining", payment_delays=True, subproject_id="unassigned", org_node_id=UUID(int=5)
    )
    assert ExportReading.kept(asked.written()) == asked
    default = ExportReading.kept(ExportReading("reference_budget").written())
    assert default == ExportReading("reference_budget", payment_delays=False)
    assert ExportReading.kept(None) is None


def marked_under(site: Site, version: str = "v1.0") -> str:
    """Mark the revision of the site under a version name; give its identifier."""
    marked = site.tree.revision["revision_id"]
    mark(site.stage, site.tree.revision, version)
    return marked


def exported(site: Site, worker: Worker, revision: str, kind: str, reading: dict[str, Any]) -> Any:
    """Run an export that must succeed; give its download."""
    task = ran(site, worker, revision, kind, reading)
    assert task["status"] == "succeeded", task
    answer = downloaded(site, task["task_id"])
    assert answer.status_code == 200, answer.text
    return answer


type Rows = list[tuple[int, str, dict[str, D], D]]


def spending_rows(shown: dict[str, Any]) -> Rows:
    """Give the rows the screen shows for the spending: level, label, months, total."""
    rows: Rows = []
    for nature in shown["cost_types"]:
        for level, each in [(0, nature), *((1, one) for one in nature["categories"])]:
            months = months_of(each["months"], "amount")
            rows.append((level, each["label"], months, D(each["total"])))
    return rows


def workload_rows(shown: dict[str, Any]) -> Rows:
    """Give the rows the screen shows for the workload: level, label, months, total."""
    rows: Rows = []
    for role in shown["roles"]:
        total = sum((D(each["hours"]) for each in role["months"]), D(0))
        rows.append((0, role["label"], months_of(role["months"], "hours"), total))
        rows.extend(
            (1, each["label"], months_of(each["months"], "hours"), D(each["hours"]))
            for each in role["tasks"]
        )
    return rows


def assert_table(sheet: Worksheet, shown: dict[str, Any], rows: Rows, key: str) -> None:
    """Assert a sheet holds the rows of the reading in order, and the totals of its months."""
    table = table_of(sheet)
    months = [each["month"] for each in shown["monthly_totals"]]
    assert rows
    assert [(row[0], row[1], figures(row, months), total_of(row)) for row in table[1:-1]] == rows
    assert figures(table[-1], months) == months_of(shown["monthly_totals"], key)


KINDS = [
    ("spending_detail", "spending", "depenses", spending_rows, "amount"),
    ("workload_detail", "workload", "plan-de-charge", workload_rows, "hours"),
]


@pytest.mark.requirement("WF-IHM-0130-A")
@pytest.mark.parametrize("case", KINDS, ids=["spending", "workload"])
def test_a_table_on_the_remaining_of_a_marked_revision_is_the_reading_of_that_revision(
    site: Site, worker: Worker, clock: Clock, case: tuple[str, str, str, Any, str]
) -> None:
    # « pour la base … retenus à l'écran » : the base `marked_remaining` with the revision the
    # screen names is exported as the reading of that revision, which the file names by its version.
    kind, table, suffix, rows_of, key = case
    clock(date(2026, 10, 15))
    site.material(site.task("Câblage", NOV_DEC), "1000.01")
    site.labour(site.task("Pose", NOVEMBER), "100")
    marked = marked_under(site, "v2.0")
    shown = screen(site, table, {"basis": "marked_remaining", "revision_id": marked})
    answer = exported(site, worker, marked, kind, {"basis": "marked_remaining"})
    assert f"-v2.0-{suffix}.xlsx" in answer.headers["content-disposition"]
    sheet = sheet_of(answer.content)
    head = head_of(sheet)
    assert head["Révision"] == "v2.0"
    assert head["Base"] == "Reste à engager d’une révision marquée"
    assert_table(sheet, shown, rows_of(shown), key)


@pytest.mark.story("US-4270")
@pytest.mark.parametrize(
    ("kind", "suffix"), [("spending_detail", "depenses"), ("workload_detail", "plan-de-charge")]
)
def test_a_marked_version_whose_name_leaves_nothing_in_a_file_name_is_named_by_its_revision(
    site: Site, worker: Worker, clock: Clock, kind: str, suffix: str
) -> None:
    # The base holds no marked revision without a name (a check forbids it, so « Sans nom » of the
    # head is a branch the base shuts): the reachable case is a name of symbols, which the head
    # reads as it is and the file name replaces by the identifier of the revision.
    clock(date(2026, 10, 15))
    site.material(site.task("Câblage", NOV_DEC), "1000.01")
    site.labour(site.task("Pose", NOVEMBER), "100")
    marked = marked_under(site, "***")
    answer = exported(site, worker, marked, kind, {"basis": "marked_remaining"})
    assert f"-{marked}-{suffix}.xlsx" in answer.headers["content-disposition"]
    assert head_of(sheet_of(answer.content))["Révision"] == "***"


@pytest.mark.requirement("WF-IHM-0130-A")
def test_a_workload_exported_under_an_organisation_node_keeps_the_roles_the_screen_keeps(
    site: Site, worker: Worker, clock: Clock
) -> None:
    # « le filtre retenu à l'écran » : the node of the screen is named in the head, and the roles
    # it leaves out are absent from the file as from the reading.
    clock(date(2026, 10, 15))
    below = make_below(site)
    task = site.task("Câblage")
    site.labour(task, "168")
    site.labour(task, "92", role=below.fitter)
    current = site.tree.revision["revision_id"]
    whole = screen(site, "workload", {"basis": "current_remaining"})
    reading = {"basis": "current_remaining", "org_node_id": str(below.child)}
    shown = screen(site, "workload", reading)
    assert len(shown["roles"]) == 1 < len([each for each in whole["roles"] if each["months"]])
    sheet = sheet_of(exported(site, worker, current, "workload_detail", reading).content)
    assert head_of(sheet)["Nœud d’organisation"] == "Atelier"
    assert_table(sheet, shown, workload_rows(shown), "hours")


@pytest.mark.requirement("WF-IHM-0130-A")
def test_a_projection_exported_for_a_subproject_names_it_and_keeps_its_lines_and_the_code_shows(
    site: Site, worker: Worker, clock: Clock
) -> None:
    # « le sous-projet … retenus à l'écran » : the subproject of the screen, by its identifier, is
    # named by its label in the head, the rows are those of the filtered reading; the code of the
    # project is in the head and begins the name of the file.
    clock(date(2026, 10, 15))
    named = subproject(site.api, site.stage, "SP-1", "Poste de commande")
    task = site.task("Câblage", NOV_DEC)
    site.material(task, "1200", subproject_id=named)
    site.material(task, "300")
    with site.stage.owner.begin() as connection:
        connection.execute(
            update(Project)
            .where(Project.id == UUID(site.stage.project["project_id"]))
            .values(code="PRJ-42")
        )
    current = site.tree.revision["revision_id"]
    reading = {"basis": "current_remaining", "subproject_id": named}
    shown = screen(site, "spending", reading)
    assert shown["total"] == "1200.00"
    answer = exported(site, worker, current, "spending_detail", reading)
    assert "PRJ-42-en-cours-depenses.xlsx" in answer.headers["content-disposition"]
    sheet = sheet_of(answer.content)
    head = head_of(sheet)
    assert (head["Sous-projet"], head["Code du projet"]) == ("Poste de commande", "PRJ-42")
    assert_table(sheet, shown, spending_rows(shown), "amount")
