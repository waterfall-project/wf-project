# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The import of a file that would date a task bearing lines outside 2000-2100 (US-4050).

The application judges it as any write of the tree: the task of the line is named by its lineage
and its label, no field is named, and nothing is written (``docs/api/DECISIONS.md``, #4439).
"""

from typing import TYPE_CHECKING

import pytest
from estimate_import_support import analysed_import, entry_of, row, workbook
from estimate_support import Lines, costing
from fastapi.testclient import TestClient
from imports_trial import import_worker, path, read, run
from nodes_support import Tree, opened
from projects_support import Scene
from projects_support import scene as make_scene
from support import ContractClient
from test_consumption_year import FIRST_MONDAY, FIRST_TUESDAY, far, made_manual
from test_msproject_import import MONDAY, analysed, imported, planning, task

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.cost_settings.tables import CostCategory
from waterfall.platform.keycloak_admin import KeycloakAdmin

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
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform whose reference is complete, its sessions, and a project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the imports."""
    return import_worker(database, queue, backups_bucket)


@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_planning_that_dates_a_task_with_a_line_before_2000_fails_naming_the_task(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # Un import qui daterait hors bornes une tâche à lignes : un planning de 1999 sur la tâche
    # « Essais » qui porte une ligne. La tâche de fond échoue, 422 VALIDATION_FAILED, sans champ,
    # la tâche nommée par sa lignée et son libellé ; rien n'est écrit.
    revision = opened(api, stage)
    imported(api, stage, worker, planning(task(1, "Essais")))
    tree = Tree(api, stage, revision)
    material = costing(stage.database).material
    [essais] = tree.items()
    Lines(tree).made(
        essais, cost_category_id=str(material), quantity="1", unit_disbursement="1000.00"
    )
    before = tree.items()
    early = planning(task(1, "Essais")).replace(MONDAY.encode(), b"1999-11-01")
    found = analysed(api, stage, worker, early)
    response = api.post(
        f"{path(stage, found['import_id'])}/apply",
        headers=stage.manager.headers,
        json={"confirmed": True},
    )
    assert response.status_code == 202, response.text
    run(worker)
    failed = read(api, stage, found["import_id"])
    assert failed["status"] == "failed"
    problem = failed["task"]["problem"]
    named = [{"lineage_id": essais["lineage_id"], "label": "Essais"}]
    assert (problem["status"], problem["code"], problem["params"]) == (
        422,
        "VALIDATION_FAILED",
        {"tasks": named},
    )
    assert problem.get("fields", []) == []
    assert tree.items() == before


@pytest.mark.requirement("WF-DAT-0100-A")
def test_an_estimate_that_creates_a_line_under_a_task_dated_in_2101_rejects_the_line(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # Un devis qui crée une ligne sous une tâche datée en 2101 (sans ligne, donc admise) : la ligne
    # est rejetée au compte rendu, comme un montant qui déborde (#5762), VALIDATION_FAILED, la
    # tâche nommée par sa lignée et son libellé ; l'analyse n'échoue pas, rien n'est écrit.
    revision = opened(api, stage)
    tree = far(Tree(api, stage, revision))
    costs = costing(stage.database)
    later = made_manual(tree, "Mise en service", FIRST_MONDAY, FIRST_TUESDAY)
    stuff = entry_of(stage.database, CostCategory, costs.material)
    rows = [row("1 Mise en service", stuff, {"Quantité": 1, "Débours unitaire": 350})]
    content = workbook(rows, {"1 Mise en service": later["lineage_id"]})
    import_id = analysed_import(api, stage, worker, content)
    analysed_read = read(api, stage, import_id)
    assert analysed_read["status"] == "analysed"
    named = [{"lineage_id": later["lineage_id"], "label": "Mise en service"}]
    rejected = analysed_read["report"]["rejected"]
    assert [(each["code"], each["params"]) for each in rejected] == [
        ("VALIDATION_FAILED", {"tasks": named})
    ]
    assert tree.items("?kinds=estimate_line") == []
