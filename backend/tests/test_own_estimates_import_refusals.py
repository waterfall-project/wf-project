# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The application of an import on an own estimate that waits for its update (US-3090/L2).

The import of an estimate applies on the own estimate of a risk as on a differential
(WF-INTF-0090), once it is whole and up to date: out of date, the application is refused by 409
``own_estimate_up_to_date``; pruned, by ``own_estimate_whole``, the first of the two. Like
``no_background_task_running``, they refuse the application without refusing the import, which
stays ``analysed``; nothing is written. Every answer is checked against the contract
(``ContractClient``).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from estimate_import_support import entry_of, row, workbook
from estimate_support import Costing, costing
from fastapi.testclient import TestClient
from imports_trial import apply, deposited, import_worker, path, read, refusal, run
from projects_support import Scene
from projects_support import scene as make_scene
from risk_own_estimate_support import Declared, designating, pruned, rebased, reestimated
from risks_support import MAKING, STUDY, Costed, costed
from support import ContractClient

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

STATE = "STATE_FORBIDS_OPERATION"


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
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed(api, stage, costs)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the imports."""
    return import_worker(database, queue, backups_bucket)


def exported(project: Costed, risk: Declared) -> bytes:
    """Write the workbook the export writes of an own estimate, the line « Plans » at 750."""
    items = risk.own.items()
    lineages = {each["task"]["label"]: each["lineage_id"] for each in items if each["task"]}
    lines = {each["estimate_line"]["label"]: each for each in items if each["estimate_line"]}
    category = entry_of(project.stage.database, CostCategory, project.costs.material)
    rows: list[list[Any]] = []
    for task, label, amount in ((STUDY, "Plans", 750), (MAKING, "Fabrication", 400)):
        rows.append(
            row(
                f"{1 + (task == MAKING)} {task}",
                category,
                {
                    "Désignation": label,
                    "Quantité": 1,
                    "Débours unitaire": amount,
                    "Délai de paiement (j)": 0,
                    "ID ligne": lines[label]["lineage_id"],
                },
            )
        )
    tasks = {f"{1 + (task == MAKING)} {task}": lineages[task] for task in (STUDY, MAKING)}
    return workbook(rows, tasks)


def analysed_on(api: ContractClient, project: Costed, risk: Declared, worker: Worker) -> str:
    """Open and analyse the import of an estimate on the own estimate of a risk; give it."""
    stage = project.stage
    upload_id = deposited(api, stage.manager, exported(project, risk))
    opened = api.post(
        path(stage),
        headers=stage.manager.headers,
        json={"kind": "estimate", "upload_id": upload_id, "structure_id": risk.structure_id},
    )
    assert opened.status_code == 202, opened.text
    import_id = opened.json()["import_id"]
    run(worker)
    assert read(api, stage, import_id)["status"] == "analysed"
    return import_id


def amounts(risk: Declared) -> dict[str, Decimal]:
    """Read the re-estimated amount of each line of the own estimate, by its label."""
    return {
        each["estimate_line"]["label"]: Decimal(each["estimate_line"]["reestimated_amount"])
        for each in risk.own.items()
        if each["estimate_line"]
    }


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_application_of_an_import_on_an_own_estimate_out_of_date_or_pruned_is_refused(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # [US-3090] « Sur un devis propre en retard, une saisie … n'aboutit qu'une fois le devis propre
    # mis à jour » : ``applyImport`` is refused by 409 ``own_estimate_up_to_date``, then, the own
    # estimate pruned, by ``own_estimate_whole``; the import stays analysed, nothing is written.
    stage = project.stage
    risk = designating(api, project)
    import_id = analysed_on(api, project, risk, worker)
    reestimated(project)
    answer = apply(api, stage, import_id)
    assert refusal(answer) == (409, STATE, {"missing_condition": "own_estimate_up_to_date"})
    assert read(api, stage, import_id)["status"] == "analysed"
    pruned(project, risk)
    before = risk.own.read().json()
    answer = apply(api, stage, import_id)
    assert refusal(answer) == (409, STATE, {"missing_condition": "own_estimate_whole"})
    assert read(api, stage, import_id)["status"] == "analysed"
    assert risk.own.read().json() == before


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_an_import_analysed_once_the_own_estimate_is_updated_is_applied_on_it(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    stage = project.stage
    risk = designating(api, project)
    reestimated(project)
    assert rebased(api, project, risk.structure_id).status_code == 200
    import_id = analysed_on(api, project, risk, worker)
    answer = apply(api, stage, import_id)
    assert answer.status_code == 202, answer.text
    run(worker)
    assert read(api, stage, import_id)["status"] == "applied"
    assert amounts(risk)["Plans"] == Decimal("750.00")
