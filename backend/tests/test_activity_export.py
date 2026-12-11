# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activity of a revision, said by the estimate and the remaining it exports (US-4190).

A line « Activité » — the code and the label of the activity — at the presentation of the estimate
and at the summary of the remaining to commit, right after the project: the activity of the project
for a current revision, the one a marked revision keeps (WF-REV-0030), none without one. The import
does not read it: a workbook exported with an activity is imported again without a difference, and
the format stays in version 1. Against the service, with a worker of the exports and the imports.
"""

from typing import TYPE_CHECKING, Any

import pytest
from estimate_import_support import analysed_import
from estimate_support import Lines, costing
from fastapi.testclient import TestClient
from imports_trial import AT_ONCE, apply, read, run
from nodes_support import Tree, mark, opened
from project_activity_support import SetApart, activity, in_progress_of, own_rate, project_of
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from support import ContractClient
from test_estimate_export import book_of as estimate_book
from test_estimate_export import download as download_estimate
from test_remaining_export import book_of as remaining_book
from test_remaining_export import clean as remaining_round_trip
from test_remaining_export import download as download_remaining

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.worker.exchanges import ExportTask, ImportTasks
from waterfall.worker.marking import mark as marking
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from openapi_core import OpenAPI
    from openpyxl.worksheet.worksheet import Worksheet
    from realm import TestRealm
    from remaining_support import Review
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

pytestmark = pytest.mark.story("US-4190")

A_SAID = "NUC Nucléaire"
B_SAID = "FER Ferroviaire"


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
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker that runs the imports, the markings and the exports, into the test's bucket."""
    queue.prepare()
    imports = ImportTasks(backups_bucket)
    handlers = {
        "import_analysis": imports.analyse,
        "import_apply": imports.apply,
        "revision_mark": marking,
        "export": ExportTask(backups_bucket),
    }
    return Worker(database, queue, handlers, "worker", AT_ONCE)


@pytest.fixture
def apart(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> SetApart:
    """Give the set apart: a default rate of 100, the activities A and B, A's own rate of 120."""
    stage: Scene = make_scene(api, owner, database, realm)
    costs = costing(database, "100.00")
    a = activity(database, "NUC", "Nucléaire")
    b = activity(database, "FER", "Ferroviaire")
    own_rate(database, costs.labour, a, "120.00")
    return SetApart(stage, costs, a, b)


def change(api: ContractClient, stage: Scene, activity_id: UUID | None) -> None:
    """Change the activity of the project of the scene, or withdraw it, as its manager."""
    path = f"{PROJECTS}/{stage.project['project_id']}"
    held = api.get(path, headers=stage.manager.headers).json()
    sent = {
        "activity_id": None if activity_id is None else str(activity_id),
        "lock_version": held["lock_version"],
    }
    answer = api.patch(path, headers=stage.manager.headers, json=sent)
    assert answer.status_code == 200, answer.text


def said_by(sheet: Worksheet) -> dict[str, Any]:
    """Read what a sheet says of the project, by label, in its first two columns."""
    return {str(row[0].value): row[1].value for row in sheet.iter_rows(min_row=1, max_col=2)}


def estimate_says(
    api: ContractClient, review: Review, worker: Worker, revision: str
) -> tuple[Any, tuple[Any, Any]]:
    """Export the estimate of a revision; give its activity and the cells A4 and A5."""
    content = download_estimate(api, review.tree.stage, worker, revision).content
    sheet = estimate_book(bytes(content))["Présentation"]
    return said_by(sheet).get("Activité"), (sheet["A4"].value, sheet["A5"].value)


def remaining_says(
    api: ContractClient, review: Review, worker: Worker, revision: str
) -> tuple[Any, tuple[Any, Any]]:
    """Export the remaining of a revision; give its activity and the cells A4 and A5."""
    content = download_remaining(api, review.tree.stage, worker, revision).content
    sheet = remaining_book(bytes(content))["Synthèse"]
    return said_by(sheet).get("Activité"), (sheet["A4"].value, sheet["A5"].value)


@pytest.mark.requirement("WF-INTF-0110-A")
@pytest.mark.requirement("WF-INTF-0130-A")
@pytest.mark.parametrize("says", [estimate_says, remaining_says], ids=["estimate", "remaining"])
def test_a_project_of_an_activity_exports_it_after_the_project_a_marked_revision_the_one_it_keeps(
    api: ContractClient,
    apart: SetApart,
    worker: Worker,
    says: Callable[[ContractClient, Review, Worker, str], Any],
) -> None:
    # « Le devis exporté d'un projet de l'activité A porte, à sa présentation, le code et le
    # libellé de l'activité A ; celui d'une révision marquée porte l'activité qu'elle conserve » —
    # de même à la synthèse du reste à engager.
    review = in_progress_of(api, apart, apart.a)
    current = review.tree.revision["revision_id"]
    marked = review.reference["revision_id"]
    activity_cell, (project, next_row) = says(api, review, worker, current)
    assert (activity_cell, next_row) == (A_SAID, "Activité")
    assert project == review.tree.stage.project["label"]
    assert says(api, review, worker, marked)[0] == A_SAID
    # The project passes to B: the current revision follows it, the marked one keeps A.
    change(api, review.tree.stage, apart.b)
    assert says(api, review, worker, current)[0] == B_SAID
    assert says(api, review, worker, marked)[0] == A_SAID


@pytest.mark.requirement("WF-INTF-0110-A")
@pytest.mark.requirement("WF-INTF-0130-A")
@pytest.mark.parametrize("says", [estimate_says, remaining_says], ids=["estimate", "remaining"])
def test_a_project_without_an_activity_exports_no_line_of_activity_whatever_the_revision(
    api: ContractClient,
    apart: SetApart,
    worker: Worker,
    says: Callable[[ContractClient, Review, Worker, str], Any],
) -> None:
    # « celui d'un projet sans activité ne porte aucune ligne d'activité » ; la révision marquée
    # sans activité n'en dit pas davantage quand le projet en prend une ensuite.
    review = in_progress_of(api, apart, None)
    current = review.tree.revision["revision_id"]
    marked = review.reference["revision_id"]
    label = review.tree.stage.project["label"]
    assert says(api, review, worker, current) == (None, (label, None))
    assert says(api, review, worker, marked) == (None, (label, None))
    change(api, review.tree.stage, apart.a)
    assert says(api, review, worker, current)[0] == A_SAID
    assert says(api, review, worker, marked)[0] is None
    change(api, review.tree.stage, None)
    assert says(api, review, worker, current)[0] is None


@pytest.mark.requirement("WF-INTF-0110-A")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_revision_marked_under_an_activity_withdrawn_since_keeps_it_in_its_exports(
    api: ContractClient, apart: SetApart, worker: Worker
) -> None:
    # A revision marked while the project is of A, then the activity withdrawn: both exports of
    # the marked revision still say A, those of the revision opened after it none.
    review = in_progress_of(api, apart, apart.a)
    stage = review.tree.stage
    revision = review.tree.revision
    mark(stage, revision, "v2.0")
    change(api, stage, None)
    marked = revision["revision_id"]
    assert estimate_says(api, review, worker, marked)[0] == A_SAID
    assert remaining_says(api, review, worker, marked)[0] == A_SAID
    current = opened(api, stage)["revision_id"]
    assert estimate_says(api, review, worker, current)[0] is None
    assert remaining_says(api, review, worker, current)[0] is None


@pytest.mark.requirement("WF-INTF-0110-A")
def test_an_estimate_exported_with_an_activity_is_imported_again_without_a_difference(
    api: ContractClient, apart: SetApart, worker: Worker
) -> None:
    # L'import ne lit pas la ligne : l'aller-retour du devis d'un projet de A ne signale aucun
    # écart, et le format reste en version 1.
    # An estimate is imported before the project is In progress (WF-INTF-0090): a project of A
    # with its current revision.
    stage = project_of(api, apart, apart.a)
    tree = Tree(api, stage, opened(api, stage))
    Lines(tree).made(
        tree.made("Câblage"),
        label="ING",
        quantity="1",
        hours="10",
        resource_role_id=str(apart.costs.role),
    )
    before = tree.items()
    content = bytes(download_estimate(api, stage, worker, tree.revision["revision_id"]).content)
    sheet = estimate_book(content)["Présentation"]
    assert (sheet["B2"].value, said_by(sheet)["Activité"]) == (1, A_SAID)
    import_id = analysed_import(api, stage, worker, content)
    report = read(api, stage, import_id)["report"]
    assert (report["differences"], report["rejected"], report["refusals"]) == ([], [], [])
    assert (report["signals"], report["ignored"]) == ([], [])
    assert report["unchanged_count"] == report["read_count"] == 1
    assert apply(api, stage, import_id).status_code == 202
    run(worker)
    assert read(api, stage, import_id)["status"] == "applied"
    assert tree.items() == before


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_remaining_exported_with_an_activity_is_imported_again_without_a_difference(
    api: ContractClient, apart: SetApart, worker: Worker
) -> None:
    # Même aller-retour pour le reste à engager : la ligne n'est pas lue, la date de la revue
    # reste en B9, le format en version 1.
    review = in_progress_of(api, apart, apart.a)
    stage = review.tree.stage
    before = review.tree.items()
    revision = review.tree.revision["revision_id"]
    content = bytes(download_remaining(api, stage, worker, revision).content)
    sheet = remaining_book(content)["Synthèse"]
    assert (sheet["B2"].value, said_by(sheet)["Activité"], sheet["A9"].value) == (
        1,
        A_SAID,
        "Revue du",
    )
    found = remaining_round_trip(content, stage, worker, api)
    assert found["read_count"] == 1
    assert review.tree.items() == before
