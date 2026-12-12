# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The import of a remaining to commit: its analysis and its application.

Laid by US-1580/L1, the socle of EP-09, so that no two stories create the same file;
US-1630/L3 writes its tests here ("Les tests du back"): the workbook « Reste à engager » opened,
analysed and applied through the service and its worker, on a project In progress whose reference
is marked and whose current revision is open (``remaining_support``); each answer checked against
the contract. The export, and the round trip with it, are US-1630/L4's.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from costs_support import cost, load_import
from estimate_import_support import entry_of, project_of
from estimate_support import LAST_INSTANT, YEAR, Costing, Lines, add_role, costing
from fastapi.testclient import TestClient
from imports_trial import apply, import_worker, refusal, run, stored
from nodes_support import Tree, entries, put_facts, set_progress
from projects_support import PROJECTS, Scene, put_in_state
from projects_support import scene as make_scene
from remaining_import_support import (
    REVIEW,
    Rows,
    analysed,
    applied,
    codes,
    labour,
    material,
    opening,
    report,
    row_of,
    task_row,
    workbook,
)
from remaining_support import Review, in_progress, line_named, review_marked, task_named
from sqlalchemy import delete, select, update
from support import ContractClient

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.cost_settings.interface import RateKey, set_hourly_rate
from waterfall.core.cost_settings.tables import HourlyRate
from waterfall.core.estimate.remaining.analysing import same_cell
from waterfall.core.estimate.remaining.excel.layout import tab_names, tab_subprojects
from waterfall.core.estimate.tables import EstimateLine, RevisionRate
from waterfall.core.exchanges import running
from waterfall.core.exchanges.tables import ImportReport
from waterfall.core.planning.tables import Node
from waterfall.core.projects.tables import Project
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import BackgroundTask, submit

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket
    from waterfall.worker.runner import Worker

OUTSIDE = "Hors sous-projet"
STATE = "STATE_FORBIDS_OPERATION"
STARTED_ON = date(YEAR, 1, 1)
NEXT = YEAR + 1
LATER = datetime(NEXT, 1, 12, 10, tzinfo=UTC)


@pytest.fixture
def import_services(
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
def api(contract: OpenAPI, import_services: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    app = create_app(import_services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def stage(
    api: ContractClient,
    owner: Engine,
    database: Database,
    realm: TestRealm,
) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, rated 65.00 for the year."""
    return costing(stage.database)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the imports and the markings."""
    return import_worker(database, queue, backups_bucket)


@pytest.fixture
def review(api: ContractClient, stage: Scene, costs: Costing) -> Review:
    """Give the project In progress, its tasks and their lines.

    The wiring: its connection, two engineers for ten hours each, and its supplies at 100; the
    tests: their bench at 50 and cables of no quantity at 20; the acceptance, its report at 10;
    the closing, without a line.
    """

    def build(tree: Tree, lines: Lines) -> None:
        wiring = tree.made("Câblage")
        lines.made(wiring, **labour(costs, "Raccordement", "2", "10"))
        lines.made(wiring, **material(costs, "Fournitures", "1", "100"))
        tests = tree.made("Essais")
        lines.made(tests, **material(costs, "Banc", "1", "50"))
        lines.made(tests, **material(costs, "Câbles", "0", "20"))
        acceptance = tree.made("Réception")
        lines.made(acceptance, **material(costs, "Procès-verbal", "1", "10"))
        tree.made("Clôture")

    return in_progress(api, stage, build)


@pytest.fixture
def scene(stage: Scene, review: Review, costs: Costing) -> Rows:
    """Give the project In progress as the rows of a workbook name it."""
    return Rows(stage, review, costs)


# --- The cells compared, the tabs named -----------------------------------------------------------


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_cell_is_the_one_exported_at_the_digits_a_spreadsheet_keeps() -> None:
    # The import computes again what the export wrote (2.5 days, or a third of a day written by a
    # float) and only a cell that differs from it is a change.
    third = Decimal(1) / Decimal(3)
    assert same_cell(Decimal(repr(float(third))), third)
    assert same_cell(Decimal(3), Decimal("3.000"))
    assert not same_cell(Decimal("2.5"), Decimal("2.6"))


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_tab_is_the_subproject_of_the_code_at_its_head_not_the_one_its_name_says() -> None:
    first, second = UUID(int=1), UUID(int=2)
    heads = {"Mon lot": "SP/1", "SP/1": "sp-2", "Hors": "", "Titre": None, "Autre": "SP-9"}
    tabs = tab_subprojects(heads, {"SP/1": first, "sp-2": second})
    assert tabs == {"Mon lot": first, "SP/1": second, "Hors": None}


@pytest.mark.requirement("WF-PRJ-0050-A")
def test_two_codes_that_come_to_one_tab_name_get_distinct_tabs_in_the_order_of_the_codes() -> None:
    # ``SP/1`` is written ``SP_1``, which is the code of another subproject, and ``Synthèse`` is a
    # fixed tab: the rule is the writer's (``layout``), numbered, the first code keeping the name.
    names = tab_names(["SP_1", "SP/1", "Synthèse", "sp_1"])
    assert names == {
        "SP/1": "SP_1",
        "SP_1": "SP_1 (2)",
        "Synthèse": "Synthèse (2)",
        "sp_1": "sp_1 (3)",
        "": "Hors sous-projet",
    }


# --- The lines known, absent, created -------------------------------------------------------------


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_remaining_reimported_updates_the_lines_of_its_lineage_and_creates_none(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « Un reste à engager exporté d'une révision marquée puis réimporté dans la révision en cours
    # met à jour les lignes de même lignée sans en créer aucune. » ; « Avec huit heures par jour,
    # une ligne de main-d'œuvre dont le fichier porte trois jours a un reste de vingt-quatre
    # heures. » ; « les montants budgétés et les lignées de toutes les lignes sont inchangés
    # après l'import, et une ligne absente du fichier conserve son reste à engager. » The workbook
    # is written by hand, as the export writes it, until the export is (US-1630/L4): the rows of
    # the lines of the marked reference, the connection at three days, the bench absent.
    tree = scene.tree
    rows = [each for each in scene.exported() if each[2] != "Banc"]
    rows[0][3] = 3
    connection, bench = line_named(tree, "Raccordement"), line_named(tree, "Banc")
    labels = ("Raccordement", "Fournitures", "Banc", "Câbles", "Procès-verbal")
    before = {label: line_named(tree, label) for label in labels}
    held = row_of(stage, bench["node_id"])
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert found["differences"] == [
        {
            "change": "updated",
            "target": "estimate_line",
            "lineage_id": connection["lineage_id"],
            "label": "Raccordement",
            "fields": ["hours"],
        }
    ]
    assert (found["read_count"], found["unchanged_count"], found["rejected"]) == (4, 3, [])
    assert found["completed_tasks"] == []
    applied(api, stage, worker, import_id)
    written = row_of(stage, connection["node_id"])
    assert (written.quantity, written.hours) == (Decimal(2), Decimal(12))
    assert written.quantity * (written.hours or 0) == Decimal(24)
    assert written.reestimated_at is not None
    for label, line in before.items():
        after = line_named(tree, label)
        assert after["lineage_id"] == line["lineage_id"], label
        budgeted = row_of(stage, line["node_id"]).budgeted_amount
        assert budgeted == Decimal(line["estimate_line"]["budgeted_amount"]), label
        assert after["estimate_line"]["budgeted_amount"] == line["estimate_line"]["budgeted_amount"]
    left = row_of(stage, bench["node_id"])
    assert (left.reestimated_amount, left.reestimated_at) == (held.reestimated_amount, None)
    assert row_of(stage, line_named(tree, "Fournitures")["node_id"]).reestimated_at is None


@pytest.mark.requirement("WF-DEV-0010-A")
@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_labour_line_without_a_rate_is_rejected_when_changed_and_left_alone_when_not(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # #3827: the category of the labour has no rate. The line left as exported is not priced, so
    # not rejected, while the supplies changed beside it are applied; the same line changed is
    # rejected at its row, HOURLY_RATE_MISSING, the category named, the application not failing.
    with stage.owner.begin() as connection:
        draft = select(Revision.id).where(Revision.status == "draft")
        connection.execute(delete(RevisionRate).where(RevisionRate.revision_id.in_(draft)))
        connection.execute(delete(HourlyRate))
    rows = scene.exported()
    rows[1][4] = 150
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert (found["rejected"], [each["label"] for each in found["differences"]]) == (
        [],
        ["Fournitures"],
    )
    applied(api, stage, worker, import_id)
    rows = scene.exported()
    rows[0][3] = 3
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert [
        (each["code"], each["params"]["missing_rates"][0]["cost_category_id"])
        for each in found["rejected"]
    ] == [("HOURLY_RATE_MISSING", str(scene.costs.labour))]
    applied(api, stage, worker, import_id)


@pytest.mark.requirement("WF-INTF-0120-A")
def test_an_amount_left_is_written_as_a_unit_disbursement_the_quantity_kept_or_brought_to_one(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « Même critère que WF-INTF-0100, appliqué aux grandeurs réestimées » : the supplies at 150,
    # one unit; the cables, of no quantity, at 40: one unit of 40.
    rows = scene.exported()
    rows[1][4], rows[3][4] = 150, 40
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    fields = [each["fields"] for each in report(api, stage, import_id)["differences"]]
    assert fields == [["unit_disbursement"], ["quantity", "unit_disbursement"]]
    applied(api, stage, worker, import_id)
    supplies = row_of(stage, line_named(scene.tree, "Fournitures")["node_id"])
    cables = row_of(stage, line_named(scene.tree, "Câbles")["node_id"])
    assert (supplies.quantity, supplies.unit_disbursement) == (1, Decimal("150.00"))
    assert supplies.reestimated_amount == Decimal("150.00")
    assert (cables.quantity, cables.unit_disbursement) == (1, Decimal("40.00"))


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_line_without_a_lineage_is_created_at_a_budget_of_nought_under_the_task_it_names(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « une ligne sans identifiant créée à budgété nul sous la tâche qu'elle désigne, dans le
    # sous-projet de son onglet ; une ligne nouvelle sous une tâche terminée rejetée
    # (task_not_completed, params.tasks, #1794) ; une tâche […] inconnue […] rejetée comme au
    # devis ».
    closing = task_named(scene.tree, "Clôture")
    set_progress(stage, closing["node_id"], "completed", STARTED_ON)
    rows = [
        *scene.exported(),
        [scene.task("Essais"), scene.stuff, "Rallonge", None, 80, None],
        [scene.task("Clôture"), scene.stuff, "Archive", None, 5, None],
        ["Inconnue", scene.stuff, "Plan", None, 5, None],
    ]
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert [each["change"] for each in found["differences"]] == ["added"]
    assert codes(found) == [(9, STATE), (10, "UNKNOWN_TASK")]
    assert found["rejected"][0]["sheet"] == OUTSIDE
    assert found["rejected"][0]["params"] == {
        "missing_condition": "task_not_completed",
        "tasks": [{"lineage_id": closing["lineage_id"], "label": "Clôture"}],
    }
    assert found["rejected"][1]["params"] == {"value": "Inconnue"}
    applied(api, stage, worker, import_id)
    created = line_named(scene.tree, "Rallonge")
    row = row_of(stage, created["node_id"])
    assert (row.budgeted_amount, row.reestimated_amount) == (0, Decimal("80.00"))
    assert (row.subproject_id, row.reestimated_at is not None) == (None, True)
    assert created["parent_id"] == task_named(scene.tree, "Essais")["node_id"]


# --- The tasks completed at the date of the review ------------------------------------------------


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_task_whose_lines_the_file_sets_to_nought_is_completed_at_the_date_of_the_review(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « Une tâche démarrée dont toutes les lignes, celles absentes du fichier comprises, sont à zéro
    # après l'import, et dont le fichier en met au moins une à zéro, est terminée à la date de la
    # revue ; une tâche non démarrée dont les lignes sont laissées telles quelles reste non
    # réestimée. » The wiring started, its two lines at nought; the tests, not started, their
    # bench at nought — their cables already are —; the acceptance left as it is.
    tree = scene.tree
    wiring, tests = task_named(tree, "Câblage"), task_named(tree, "Essais")
    set_progress(stage, wiring["node_id"], "started", STARTED_ON)
    rows = scene.exported()
    rows[0][3], rows[1][4], rows[2][4] = 0, 0, 0
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert found["completed_tasks"] == [
        {"lineage_id": wiring["lineage_id"], "label": "Câblage", "completed_on": str(REVIEW)},
        {"lineage_id": tests["lineage_id"], "label": "Essais", "completed_on": str(REVIEW)},
    ]
    applied(api, stage, worker, import_id)
    done = task_row(stage, wiring["node_id"])
    assert (done.progress, done.started_on, done.completed_on) == ("completed", STARTED_ON, REVIEW)
    done = task_row(stage, tests["node_id"])
    assert (done.progress, done.started_on, done.completed_on) == ("completed", REVIEW, REVIEW)
    left = task_row(stage, task_named(tree, "Réception")["node_id"])
    assert left.progress == "not_started"
    assert row_of(stage, line_named(tree, "Procès-verbal")["node_id"]).reestimated_at is None
    assert row_of(stage, line_named(tree, "Banc")["node_id"]).reestimated_at is not None


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_task_the_file_completes_without_a_date_of_review_rejects_its_lines_set_to_nought(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # The date of completion is the one « Synthèse » carries, never null: without it, the lines
    # that would complete their task are refused as their entry is (COMPLETION_DATE_REQUIRED).
    rows = scene.exported()
    rows[2][4] = 0
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks(), None))
    found = report(api, stage, import_id)
    assert codes(found) == [(5, "COMPLETION_DATE_REQUIRED")]
    assert (found["completed_tasks"], found["differences"]) == ([], [])


# --- The subproject of the tab --------------------------------------------------------------------


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_line_placed_in_another_tab_changes_subproject_unless_it_received_actual_costs(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « une ligne d'une tâche démarrée dont le sous-projet a reçu des coûts réels, placée dans un
    # autre onglet, rejetée en nommant ce sous-projet (SUBPROJECT_HAS_ACTUAL_COSTS) ; une ligne
    # d'une tâche non démarrée placée dans un autre onglet en change, un écart subproject ».
    path = f"{PROJECTS}/{stage.project['project_id']}/subprojects"
    sent = {"code": "SP-1", "label": "Lot 1"}
    made = api.post(path, headers=stage.manager.headers, json=sent)
    assert made.status_code == 201, made.text
    subproject = made.json()["subproject_id"]
    supplies = line_named(scene.tree, "Fournitures")
    with stage.owner.begin() as connection:
        connection.execute(
            update(EstimateLine)
            .where(EstimateLine.node_id == UUID(supplies["node_id"]))
            .values(subproject_id=UUID(subproject))
        )
    set_progress(stage, task_named(scene.tree, "Câblage")["node_id"], "started", STARTED_ON)
    load_import(stage, UUID(stage.project["project_id"]), [cost("FA-1", "SP-1")])
    rows = scene.exported()
    moved = rows.pop(2)
    import_id = analysed(api, stage, worker, workbook({"SP-1": [moved], OUTSIDE: rows}))
    found = report(api, stage, import_id)
    assert [(each["sheet"], each["row"], each["code"]) for each in found["rejected"]] == [
        (OUTSIDE, 4, "SUBPROJECT_HAS_ACTUAL_COSTS")
    ]
    named = found["rejected"][0]["params"]["subproject"]
    assert named == {"subproject_id": subproject, "label": "Lot 1"}
    [difference] = found["differences"]
    assert (difference["label"], difference["fields"]) == ("Banc", ["subproject"])
    applied(api, stage, worker, import_id)
    bench = row_of(stage, line_named(scene.tree, "Banc")["node_id"])
    assert (bench.subproject_id, bench.reestimated_at) == (UUID(subproject), None)


# --- The file refused, the phase ------------------------------------------------------------------


@pytest.mark.requirement("WF-INTF-0070-A")
@pytest.mark.parametrize("version", [None, 2], ids=["without", "unknown"])
def test_a_remaining_without_a_version_or_of_an_unknown_one_is_refused_and_the_project_unchanged(
    api: ContractClient, stage: Scene, scene: Rows, version: Any
) -> None:
    # « Un fichier de devis ou de reste à engager sans version, ou d'une version non reconnue, est
    # refusé avec un message qui nomme le format et la version attendus » ; « Le projet est
    # inchangé. »
    before = scene.tree.items()
    answer = opening(api, stage, workbook({OUTSIDE: scene.exported()}, version=version))
    assert refusal(answer) == (
        422,
        "FILE_FORMAT_UNREADABLE",
        {"expected_format": "remaining", "expected_version": "1"},
    )
    assert scene.tree.items() == before


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_remaining_is_imported_on_a_project_in_progress_only(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # ``ProjectCommand.import_remaining`` lacks ``project_in_progress`` outside In progress: the
    # opening is refused, and the application of an import analysed before.
    content = workbook({OUTSIDE: scene.exported()}, scene.tasks())
    import_id = analysed(api, stage, worker, content)
    put_in_state(stage.owner, stage.project["project_id"], "pricing")
    answer = opening(api, stage, content)
    assert refusal(answer) == (409, STATE, {"missing_condition": "project_in_progress"})
    assert refusal(apply(api, stage, import_id)) == refusal(answer)
    assert stored(stage.database, import_id).status == "refused"


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_project_not_in_progress_with_a_task_running_is_refused_by_project_in_progress_first(
    api: ContractClient,
    stage: Scene,
    database: Database,
    queue: TaskQueue,
    scene: Rows,
) -> None:
    # The order of ``ProjectCommand.import_remaining`` (US-1630; #2796): ``project_in_progress``,
    # then ``no_background_task_running`` and ``may_create_revision``. Not In progress and a task
    # writing in the revision: the opening names the phase, and the task alone once In progress.
    content = workbook({OUTSIDE: scene.exported()}, scene.tasks())
    payload = {
        "project_id": stage.project["project_id"],
        "revision_id": str(UUID(int=1)),
        "version_name": "v1.0",
        "description": None,
    }
    with logging_context(correlation_id="queued-around"), database.transaction() as session:
        submit(session, queue, "revision_mark", stage.manager.user_id, payload)
    answer = opening(api, stage, content)
    assert refusal(answer) == (409, STATE, {"missing_condition": "no_background_task_running"})
    put_in_state(stage.owner, stage.project["project_id"], "pricing")
    answer = opening(api, stage, content)
    assert refusal(answer) == (409, STATE, {"missing_condition": "project_in_progress"})


def task_problem(database: Database, import_id: str) -> tuple[str, dict[str, Any]]:
    """Give the code and the parameters of the problem the task of an import failed on."""
    with database.transaction() as session:
        row = session.get_one(ImportReport, UUID(import_id))
        task = session.get_one(BackgroundTask, row.task_id)
        assert task.problem is not None
        return task.problem["code"], task.problem["params"]


def revision_count(database: Database) -> int:
    """Count the revisions of the platform."""
    with database.transaction() as session:
        return len(session.scalars(select(Revision.id)).all())


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_project_left_in_progress_before_the_task_runs_refuses_the_import_opening_no_revision(
    api: ContractClient, stage: Scene, worker: Worker, database: Database, scene: Rows
) -> None:
    # The phase is judged again when the task runs (#2796): with every revision marked the
    # application would create one, and the refusal leaves none. It is the rollback of the
    # transaction of the task that leaves no revision, not the order of the condition before the
    # opening of the revision, which no test can observe from outside.
    review_marked(stage, scene.tree.revision, "Revue 1")
    content = workbook({OUTSIDE: scene.exported()}, scene.tasks())
    import_id = analysed(api, stage, worker, content)
    assert apply(api, stage, import_id).status_code == 202
    put_in_state(stage.owner, stage.project["project_id"], "pricing")
    before = revision_count(database)
    run(worker)
    problem = task_problem(database, import_id)
    assert problem == (STATE, {"missing_condition": "project_in_progress"})
    assert stored(database, import_id).status == "refused"
    assert revision_count(database) == before
    assert project_of(api, stage)["current_revision_id"] is None


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_project_left_in_progress_with_a_task_writing_is_refused_by_the_phase_first(
    api: ContractClient, stage: Scene, worker: Worker, queue: TaskQueue, scene: Rows
) -> None:
    # The order of ``ProjectCommand.import_remaining`` holds at execution: ``project_in_progress``
    # before ``no_background_task_running`` (#2796), a marking of the revision queued behind.
    database = stage.database
    content = workbook({OUTSIDE: scene.exported()}, scene.tasks())
    import_id = analysed(api, stage, worker, content)
    assert apply(api, stage, import_id).status_code == 202
    put_in_state(stage.owner, stage.project["project_id"], "pricing")
    payload = {
        "project_id": stage.project["project_id"],
        "revision_id": scene.tree.revision["revision_id"],
        "version_name": "v1.0",
        "description": None,
    }
    with logging_context(correlation_id="queued-behind"), database.transaction() as session:
        submit(session, queue, "revision_mark", stage.manager.user_id, payload)
    assert worker.step()
    problem = task_problem(database, import_id)
    assert problem == (STATE, {"missing_condition": "project_in_progress"})
    assert stored(database, import_id).status == "refused"


# --- The revision an import creates -------------------------------------------------------------


@pytest.mark.requirement("WF-REV-0060-A")
def test_a_remaining_imported_after_the_new_year_run_keeps_the_year_the_test_was_pinned_to(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    scene: Rows,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The revision an import opens takes its year from the clock of ``running``, which ``pin_year``
    # holds near the end of ``YEAR``: a clock that reads a year later, as a run that crosses New
    # Year would, still gives the revision ``YEAR``.
    review_marked(stage, scene.tree.revision, "Revue 1")
    rows = scene.exported()
    rows[0][3] = 3
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    monkeypatch.setattr("estimate_support.utc_now", lambda: LATER)
    assert LAST_INSTANT - timedelta(seconds=2) < running.utc_now() <= LAST_INSTANT
    applied(api, stage, worker, import_id)
    created = project_of(api, stage)["current_revision_id"]
    assert created != scene.tree.revision["revision_id"]
    base = f"{PROJECTS}/{stage.project['project_id']}/revisions/{created}"
    assert api.get(base, headers=stage.manager.headers).json()["reference_year"] == YEAR


@pytest.mark.requirement("WF-REV-0060-A")
def test_a_remaining_imported_in_the_next_year_creates_a_revision_at_the_rates_projected(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    scene: Rows,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # « Une révision créée en 2027 par un import de reste à engager porte les taux de 2026
    # projetés d'une année ; la mise à jour catégorie par catégorie reste proposée jusqu'à son
    # marquage, et l'accepter pour une catégorie la rechiffre au taux de 2027. » Every revision
    # marked, the project inflating at 3 %, the engineering rated 70.00 for the next year.
    review_marked(stage, scene.tree.revision, "Revue 1")
    with stage.owner.begin() as connection:
        connection.execute(
            update(Project)
            .where(Project.id == UUID(stage.project["project_id"]))
            .values(inflation_rate=Decimal("0.03"))
        )
    with stage.database.transaction() as session:
        set_hourly_rate(
            session, RateKey(scene.costs.labour, NEXT), Decimal("70.00"), None, Act(None, LATER)
        )
    rows = scene.exported()
    rows[0][3] = 3
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    monkeypatch.setattr("waterfall.core.exchanges.running.utc_now", lambda: LATER)
    monkeypatch.setattr("waterfall.api.rate_update.utc_now", lambda: LATER)
    applied(api, stage, worker, import_id)
    created = project_of(api, stage)["current_revision_id"]
    assert created != scene.tree.revision["revision_id"]
    base = f"{PROJECTS}/{stage.project['project_id']}/revisions/{created}"
    revision = api.get(base, headers=stage.manager.headers).json()
    assert revision["reference_year"] == NEXT
    assert kept(stage, created) == {scene.costs.labour: (Decimal("66.95"), "projected")}
    proposed = api.get(f"{base}/rate-update", headers=stage.manager.headers).json()
    assert [each["cost_category_id"] for each in proposed["categories"]] == [
        str(scene.costs.labour)
    ]
    sent = {
        "cost_category_ids": [str(scene.costs.labour)],
        "lock_version": revision["lock_version"],
    }
    answer = api.post(f"{base}/rate-update", headers=stage.manager.headers, json=sent)
    assert answer.status_code == 200, answer.text
    assert kept(stage, created) == {scene.costs.labour: (Decimal("70.00"), "reference")}
    with stage.database.transaction() as session:
        priced = session.execute(
            select(EstimateLine.quantity, EstimateLine.hours, EstimateLine.base_amount)
            .join(
                Node,
                (Node.project_id == EstimateLine.project_id) & (Node.id == EstimateLine.node_id),
            )
            .where(Node.revision_id == UUID(created), EstimateLine.resource_role_id.is_not(None))
        ).one()
    assert tuple(priced) == (Decimal(2), Decimal(12), Decimal("1680.00"))


def kept(stage: Scene, revision_id: str) -> dict[UUID, tuple[Decimal, str]]:
    """Read the rates a revision keeps, by category: their amount and their origin."""
    with stage.database.transaction() as session:
        rows = session.execute(
            select(RevisionRate.cost_category_id, RevisionRate.amount, RevisionRate.origin).where(
                RevisionRate.revision_id == UUID(revision_id)
            )
        ).all()
    return {row[0]: (row[1], row[2]) for row in rows}


# --- The rejections of the lines and of the date --------------------------------------------------


@pytest.mark.requirement("WF-INTF-0120-A")
def test_lines_without_a_lineage_citing_an_ambiguous_unknown_or_hourless_designation_are_rejected(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « une tâche ou un rôle inconnu, ou un libellé de tâche ambigu, rejetés comme au devis » ;
    # « une ligne qui laisserait une tâche sans aucune heure travaillée […] rejetée ». The label
    # « Essais » carried by two tasks, a role and a task no one knows, a role of the week-end
    # beside the engineering of the wiring.
    twin = scene.tree.made("Essais")
    weekend = add_role(stage.database, "WE", (0, 0, 0, 0, 0, 8, 8))
    entry = entry_of(stage.database, ResourceRole, weekend)
    rows = [
        *scene.exported(),
        ["Essais", scene.stuff, "Rallonge", None, 80, None],
        [scene.task("Essais"), "Inconnu", "Plan", None, 5, None],
        [scene.task("Câblage"), entry, "Astreinte", 2, None, None],
        ["Absente", scene.stuff, "Autre", None, 5, None],
    ]
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert codes(found) == [
        (8, "AMBIGUOUS_TASK_LABEL"),
        (9, "UNKNOWN_RESOURCE_ROLE"),
        (10, "TASK_WITHOUT_WORKING_HOURS"),
        (11, "UNKNOWN_TASK"),
    ]
    by_row = {each["row"]: each["params"] for each in found["rejected"]}
    tests = task_named(scene.tree, "Essais")
    assert by_row[8] == {
        "label": "Essais",
        "tasks": [
            {"lineage_id": tests["lineage_id"], "label": "Essais"},
            {"lineage_id": twin["lineage_id"], "label": "Essais"},
        ],
    }
    assert by_row[9] == {"value": "Inconnu"}
    wiring = task_named(scene.tree, "Câblage")
    assert by_row[10]["tasks"] == [{"lineage_id": wiring["lineage_id"], "label": "Câblage"}]
    assert {each["code"] for each in by_row[10]["resource_roles"]} == {"ING", "WE"}
    assert by_row[11] == {"value": "Absente"}
    assert found["differences"] == []


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_line_in_a_tab_that_is_no_subproject_is_rejected_naming_the_tab(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « un onglet […] de sous-projet inconnu rejette ses lignes » (UNKNOWN_SUBPROJECT, params.value
    # the tab, params.subproject_code the code its head bears, the tab's name here; #4898)
    rows = scene.exported()
    import_id = analysed(
        api, stage, worker, workbook({OUTSIDE: rows[:3], "Lot fantôme": rows[3:]}, scene.tasks())
    )
    found = report(api, stage, import_id)
    assert [(each["sheet"], each["row"], each["code"]) for each in found["rejected"]] == [
        ("Lot fantôme", 3, "UNKNOWN_SUBPROJECT"),
        ("Lot fantôme", 4, "UNKNOWN_SUBPROJECT"),
    ]
    assert found["rejected"][0]["params"] == {
        "value": "Lot fantôme",
        "subproject_code": "Lot fantôme",
    }
    assert (found["read_count"], found["unchanged_count"]) == (5, 3)


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_figure_in_the_column_of_the_other_kind_is_refused_as_its_entry_refuses_it(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « Même critère que WF-INTF-0100 » : days on a line of disbursement, an amount on a line of
    # labour (FIELD_NOT_ACCEPTED, the header of the column).
    rows = scene.exported()
    rows[0][4], rows[1][3] = 5, 3
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert codes(found) == [(3, "FIELD_NOT_ACCEPTED"), (4, "FIELD_NOT_ACCEPTED")]
    assert [each["params"] for each in found["rejected"]] == [
        {"header": "Débours restant"},
        {"header": "Jours restants"},
    ]
    assert found["differences"] == []


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_line_known_of_a_completed_task_is_rejected_though_unchanged_and_left_as_it_is(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « une ligne […] d'une tâche terminée […] rejetée (task_not_completed, params.tasks, #1794) » :
    # the line of the acceptance as the export wrote it, the task completed since.
    acceptance = task_named(scene.tree, "Réception")
    set_progress(stage, acceptance["node_id"], "completed", STARTED_ON)
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: scene.exported()}, scene.tasks()))
    found = report(api, stage, import_id)
    assert codes(found) == [(7, STATE)]
    assert found["rejected"][0]["params"] == {
        "missing_condition": "task_not_completed",
        "tasks": [{"lineage_id": acceptance["lineage_id"], "label": "Réception"}],
    }
    assert (found["differences"], found["unchanged_count"]) == ([], 4)
    applied(api, stage, worker, import_id)
    left = row_of(stage, line_named(scene.tree, "Procès-verbal")["node_id"])
    assert left.reestimated_at is None


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_cell_left_empty_on_a_line_known_reads_nought(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # Pinned until the author settles it (#2410): « Débours restant » left blank on a line the
    # structure holds is a remaining of nought, as a 0 typed is.
    rows = scene.exported()
    rows[1][4] = None
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    [difference] = report(api, stage, import_id)["differences"]
    assert (difference["label"], difference["fields"]) == ("Fournitures", ["unit_disbursement"])
    applied(api, stage, worker, import_id)
    supplies = row_of(stage, line_named(scene.tree, "Fournitures")["node_id"])
    assert (supplies.reestimated_amount, supplies.unit_disbursement) == (0, 0)


@pytest.mark.requirement("WF-INTF-0120-A")
def test_the_application_writes_nothing_in_the_undo_history(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « sans entrée d'historique » : lines changed, created, and a task completed by the file.
    wiring = task_named(scene.tree, "Câblage")
    set_progress(stage, wiring["node_id"], "started", STARTED_ON)
    rows = scene.exported()
    rows[0][3], rows[1][4] = 0, 0
    rows.append([scene.task("Essais"), scene.stuff, "Rallonge", None, 80, None])
    history = len(entries(stage))
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert [each["change"] for each in found["differences"]] == ["updated", "updated", "added"]
    assert [each["label"] for each in found["completed_tasks"]] == ["Câblage"]
    applied(api, stage, worker, import_id)
    assert task_row(stage, wiring["node_id"]).progress == "completed"
    assert len(entries(stage)) == history


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_review_date_before_the_start_of_a_task_started_rejects_the_lines_that_would_complete_it(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « la date de complétion ne précède jamais le début » (WF-PLA-0130): VALUE_OUT_OF_RANGE, the
    # start in params.minimum, as the entry says it.
    wiring = task_named(scene.tree, "Câblage")
    set_progress(stage, wiring["node_id"], "started", STARTED_ON)
    rows = scene.exported()
    rows[0][3], rows[1][4] = 0, 0
    early = date(YEAR - 1, 12, 31)
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks(), early))
    found = report(api, stage, import_id)
    assert codes(found) == [(3, "VALUE_OUT_OF_RANGE"), (4, "VALUE_OUT_OF_RANGE")]
    for each in found["rejected"]:
        assert each["params"] == {
            "minimum": str(STARTED_ON),
            "tasks": [{"lineage_id": wiring["lineage_id"], "label": "Câblage"}],
        }
    assert (found["completed_tasks"], found["differences"]) == ([], [])


@pytest.mark.requirement("WF-INTF-0120-A")
@pytest.mark.parametrize("written", ["demain", "2027-02-30", 45000], ids=["text", "day", "number"])
def test_a_review_date_that_is_no_date_is_rejected_as_such_and_not_read_as_absent(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows, written: Any
) -> None:
    # A cell typed in « Synthèse » that is no date is not an absent date: DATE_INVALID, the value
    # as the file carries it, on the lines that would complete their task (the code the extraction
    # of actual costs says a date badly formed with).
    rows = scene.exported()
    rows[2][4] = 0
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks(), written))
    found = report(api, stage, import_id)
    assert codes(found) == [(5, "DATE_INVALID")]
    assert found["rejected"][0]["params"]["value"] == str(written)
    assert (found["completed_tasks"], found["differences"]) == ([], [])


# --- The tasks completed: only those the report announced ----------------------------------------


@pytest.mark.requirement("WF-RAE-0040-A")
def test_a_task_the_report_did_not_announce_completed_is_not_completed_by_the_application(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # The supplies are left at 100 by the file, so the wiring is not completed by the analysis; one
    # set to nought around the service since would complete it by the application, which the
    # report did not say: the connection is written at nought, the task is left as it was.
    wiring = task_named(scene.tree, "Câblage")
    supplies = line_named(scene.tree, "Fournitures")
    rows = scene.exported()
    rows[0][3] = 0
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert [each["label"] for each in found["differences"]] == ["Raccordement"]
    assert found["completed_tasks"] == []
    with stage.owner.begin() as connection:
        connection.execute(
            update(EstimateLine)
            .where(EstimateLine.node_id == UUID(supplies["node_id"]))
            .values(unit_disbursement=0, reestimated_amount=0)
        )
    applied(api, stage, worker, import_id)
    connection_row = row_of(stage, line_named(scene.tree, "Raccordement")["node_id"])
    assert (connection_row.hours, connection_row.reestimated_amount) == (0, 0)
    assert connection_row.reestimated_at is not None
    assert task_row(stage, wiring["node_id"]).progress == "not_started"


# --- The disbursements converted at the inflation of the project ---------------------------------


def inflating(stage: Scene, tree: Tree, start: date, finish: date, days: int = 1) -> None:
    """Make the project inflate at 3 % and its tasks start on a day, the tests lasting some days.

    The planning starts on the day, so that the engine, which places the tasks again whenever a
    line is written, keeps them in the year; the lines that exist consume in the year of the tests.
    """
    with stage.owner.begin() as connection:
        connection.execute(
            update(Project)
            .where(Project.id == UUID(stage.project["project_id"]))
            .values(inflation_rate=Decimal("0.03"))
        )
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(tree.structure_id))
            .values(planning_start_on=start)
        )
    tests = task_named(tree, "Essais")
    put_facts(
        stage,
        tests["node_id"],
        start_date=start,
        finish_date=finish,
        duration_value=Decimal(days),
    )


def new_year_days() -> tuple[date, date]:
    """Give the ten working days of the tests over two years: the last four of YEAR, then six."""
    december = [date(YEAR, 12, day) for day in range(1, 32) if date(YEAR, 12, day).weekday() < 5]
    january = [date(NEXT, 1, day) for day in range(1, 32) if date(NEXT, 1, day).weekday() < 5]
    return december[-4], january[5]


@pytest.mark.requirement("WF-INTF-0120-A")
def test_an_amount_left_is_converted_at_the_inflation_of_the_year_the_task_is_consumed_in(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # « Même critère que WF-INTF-0100, appliqué aux grandeurs réestimées » : the project inflating
    # at 3 % from the year of the reference, the tests consumed the year after: 103.00 left on the
    # bench, known — its line consumed that year —, and on a line created, is a unit disbursement
    # of 100.00 that the projection gives 103.00 again.
    inflating(stage, scene.tree, date(NEXT, 3, 1), date(NEXT, 3, 1))
    bench = line_named(scene.tree, "Banc")
    with stage.owner.begin() as connection:
        connection.execute(
            update(EstimateLine)
            .where(EstimateLine.node_id == UUID(bench["node_id"]))
            .values(consumption_year=NEXT)
        )
    rows = scene.exported()
    rows[2][4] = 103
    rows.append([scene.task("Essais"), scene.stuff, "Rallonge", None, 103, None])
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    applied(api, stage, worker, import_id)
    known = row_of(stage, bench["node_id"])
    created = row_of(stage, line_named(scene.tree, "Rallonge")["node_id"])
    assert (known.unit_disbursement, known.reestimated_amount) == (100, Decimal("103.00"))
    assert (created.unit_disbursement, created.reestimated_amount) == (100, Decimal("103.00"))


@pytest.mark.requirement("WF-INTF-0120-A")
def test_an_amount_left_on_a_task_over_two_years_is_given_back_as_typed(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # #2797, case 4: the unit disbursement is the amount over the mean of the coefficients of the
    # years of the task, weighted by their shares (the next year six days of ten: 1.018), as the
    # projection shares the unit over the two years — the amount re-estimated is the one typed,
    # on a line created as on a line known (103 typed, never 101.80).
    inflating(stage, scene.tree, *new_year_days(), days=10)
    rows = scene.exported()
    rows[2][4] = 103
    rows.append([scene.task("Essais"), scene.stuff, "Rallonge", None, 103, None])
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    applied(api, stage, worker, import_id)
    known = row_of(stage, line_named(scene.tree, "Banc")["node_id"])
    created = row_of(stage, line_named(scene.tree, "Rallonge")["node_id"])
    assert known.reestimated_amount == Decimal("103.00")
    assert created.unit_disbursement == Decimal("101.18")
    assert created.reestimated_amount == Decimal("103.00")


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_remaining_over_two_years_reimported_as_exported_is_unchanged(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # Round trip without a gap (#2797): the amount left a line of disbursement shows in the file is
    # the one the base holds; read again at the mean of the coefficients weighted by the shares of
    # the two years, it comes to the same line: no row is modified.
    inflating(stage, scene.tree, *new_year_days(), days=10)
    rows = scene.exported()
    for each in rows:
        if each[1] == scene.stuff:
            node = line_named(scene.tree, each[2])["node_id"]
            each[4] = row_of(stage, node).reestimated_amount
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert (found["differences"], found["rejected"]) == ([], [])
    assert found["unchanged_count"] == found["read_count"] == 5


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_copy_the_reader_rejects_is_refused_as_it_is_and_the_line_it_names_is_left_alone(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # The double is judged on the lines read: a copy with a cell unreadable is rejected by the
    # reader (alone, no DUPLICATE_LINEAGE), and the lineage it carries is taken, so that the line
    # of the structure is neither updated by the original nor removed.
    rows = scene.exported()
    rows[1][4] = 77
    copied = list(rows[1])
    copied[4] = "beaucoup"
    rows.append(copied)
    node = line_named(scene.tree, "Fournitures")["node_id"]
    before = row_of(stage, node).reestimated_amount
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert [each["code"] for each in found["rejected"]] == ["NUMBER_INVALID"]
    assert found["rejected"][0]["row"] == len(rows) + 2
    applied(api, stage, worker, import_id)
    assert row_of(stage, node).reestimated_amount == before


@pytest.mark.requirement("WF-INTF-0120-A")
def test_a_lineage_that_two_rows_carry_rejects_both_and_leaves_its_line_as_it_is(
    api: ContractClient, stage: Scene, worker: Worker, scene: Rows
) -> None:
    # #2798: a row copied in Excel keeps the hidden lineage; neither row is the line, none is
    # preferred, and the line of the structure is neither updated nor removed.
    rows = scene.exported()
    copied = list(rows[1])
    copied[4] = 77
    rows.append(copied)
    last = len(rows) + 2
    node = line_named(scene.tree, "Fournitures")["node_id"]
    before = row_of(stage, node)
    import_id = analysed(api, stage, worker, workbook({OUTSIDE: rows}, scene.tasks()))
    found = report(api, stage, import_id)
    assert codes(found) == [(4, "DUPLICATE_LINEAGE"), (last, "DUPLICATE_LINEAGE")]
    assert found["rejected"][0]["params"] == {"lines": [{"sheet": OUTSIDE, "row": last}]}
    assert found["rejected"][1]["params"] == {"lines": [{"sheet": OUTSIDE, "row": 4}]}
    assert found["differences"] == []
    applied(api, stage, worker, import_id)
    after = row_of(stage, node)
    assert (after.unit_disbursement, after.reestimated_amount) == (
        before.unit_disbursement,
        before.reestimated_amount,
    )
