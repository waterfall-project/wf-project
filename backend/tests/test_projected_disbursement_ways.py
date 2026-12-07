# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The unit disbursement projected whichever way opens the revision of another year (US-4060/L2).

A project costed at 1 000 in ``YEAR`` — lines of material of 600 and 400 —, inflating at 3 %, whose
revisions are all marked: the declaration of a risk, the occurrence of a risk and the merge of a
differential each open the current revision, the clock of the service that opens it set to the next
year, and the revision opened has the unit disbursement of each line but labour projected, as
``createRevision`` does (``test_projected_disbursement``; WF-REV-0060). The import that opens one is
``test_estimate_import_application``'s. Every answer is checked against the contract.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import on, opened_amendment
from estimate_support import YEAR, Costing, costing
from merges_support import AT_ONCE, client, merged, project_of
from nodes_support import mark
from occurrence_support import SEARCH, Occurring, occurring
from projects_support import Scene
from projects_support import scene as make_scene
from risks_support import Costed, Risks, costed
from sqlalchemy import select, update

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.worker.merge import merge
from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

REQUIREMENT = "WF-REV-0060-A"
# An instant of the year after the one the first revision is priced at.
LATER = datetime(YEAR + 1, 1, 12, 10, tzinfo=UTC)
TASKS = "/api/v1/tasks"
# The lines of material of the project costed, their disbursements projected a year at 3 %.
PROJECTED = {"Plans": Decimal("618.00"), "Fabrication": Decimal("412.00")}


@pytest.fixture
def api(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
) -> ContractClient:
    """Give a client of the application that deposits its tasks in the queue of the test."""
    return client(contract, database, keycloak, realm_settings, queue)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the merges and the occurrences."""
    queue.prepare()
    kinds = {"structure_merge": merge, "risk_occurrence": occur}
    return Worker(database, queue, kinds, "worker", AT_ONCE)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made, inflating at 3 %."""
    made = make_scene(api, owner, database, realm)
    with made.owner.begin() as connection:
        connection.execute(
            update(Project)
            .where(Project.id == UUID(made.project["project_id"]))
            .values(inflation_rate=Decimal("0.03"))
        )
    return made


@pytest.fixture
def project(api: ContractClient, stage: Scene) -> Costed:
    """Give the project costed at 1 000 in its current revision, priced in ``YEAR``."""
    costs: Costing = costing(stage.database)
    return costed(api, stage, costs)


def disbursements(stage: Scene, revision_id: object) -> dict[str, Decimal | None]:
    """Read the unit disbursement of each line of the main structure of a revision, by label."""
    with stage.database.transaction() as session:
        rows = session.execute(
            select(EstimateLine.label, EstimateLine.unit_disbursement)
            .join(
                Node,
                (Node.project_id == EstimateLine.project_id) & (Node.id == EstimateLine.node_id),
            )
            .join(CostStructure, CostStructure.id == Node.structure_id)
            .where(Node.revision_id == UUID(str(revision_id)), CostStructure.kind == "main")
        ).all()
    return {row[0]: row[1] for row in rows}


def opened_by(stage: Scene, source: object) -> tuple[UUID, int]:
    """Read the revision opened from a marked one: its identifier and its year of reference."""
    with stage.database.transaction() as session:
        row = session.execute(
            select(Revision.id, Revision.reference_year).where(
                Revision.source_revision_id == UUID(str(source))
            )
        ).one()
    return row[0], row[1]


@pytest.mark.requirement(REQUIREMENT)
def test_a_risk_declared_without_a_current_revision_opens_it_with_its_disbursements_projected(
    api: ContractClient, project: Costed, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The entry of a risk on a project whose revisions are all marked opens the current revision,
    # a copy of the last marked, the year after: its lines of material carry 618 and 412.
    stage = project.stage
    mark(stage, {"revision_id": str(project.revision_id)})
    # The writer of a risk is dated by the clock of the writes of the tree (``writer_of``).
    monkeypatch.setattr("waterfall.api.nodes.utc_now", lambda: LATER)
    Risks(api, project).declared()
    revision_id, year = opened_by(stage, project.revision_id)
    assert year == YEAR + 1
    found = disbursements(stage, revision_id)
    assert {label: found[label] for label in PROJECTED} == PROJECTED


@pytest.mark.requirement(REQUIREMENT)
def test_an_occurrence_without_a_current_revision_opens_it_with_its_disbursements_projected(
    api: ContractClient, project: Costed, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The occurrence confirmed on a project whose revisions are all marked opens the current
    # revision, the year after, and merges the own estimate into it: the lines of the main
    # structure and that of the own estimate, 120.00, are projected, then merged.
    ready: Occurring = occurring(api, project)
    stage = project.stage
    mark(stage, ready.revision, "v2.0")
    report = ready.reported()
    assert report["creates_current_revision"] is True
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report["main_structure_lock_version"],
        "risk_lock_version": report["risk_lock_version"],
        "creates_current_revision": True,
    }
    monkeypatch.setattr("waterfall.worker.occurrence.utc_now", lambda: LATER)
    answer = api.post(f"{ready.path}/occurrence", headers=ready.risks.headers, json=sent)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    task = api.get(f"{TASKS}/{answer.json()['task_id']}", headers=ready.risks.headers).json()
    assert task["status"] == "succeeded", task
    revision_id, year = opened_by(stage, ready.revision["revision_id"])
    assert year == YEAR + 1
    found = disbursements(stage, revision_id)
    assert {label: found[label] for label in PROJECTED} == PROJECTED
    assert found[SEARCH] == Decimal("123.60")


@pytest.mark.requirement(REQUIREMENT)
def test_a_merge_without_a_current_revision_opens_it_with_its_disbursements_projected(
    api: ContractClient, project: Costed, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The merge of a differential of the last marked revision on a project without a current one
    # creates it, the year after, merges into it and marks it: the lines it takes from the marked
    # revision are projected, and so is the one of the differential, 50.00.
    amendment = opened_amendment(api, project)
    tree = on(project.tree, amendment)
    essais = tree.made("Essais")
    sent: dict[str, Any] = {
        "kind": "estimate_line",
        "parent_id": essais["node_id"],
        "estimate_line": {
            "label": "Banc d'essai",
            "quantity": "1",
            "cost_category_id": str(project.costs.material),
            "unit_disbursement": "50.00",
        },
    }
    made = api.post(f"{tree.path}/nodes", headers=project.stage.manager.headers, json=sent)
    assert made.status_code == 201, made.text
    stage = project.stage
    mark(stage, {"revision_id": str(project.revision_id)})
    monkeypatch.setattr("waterfall.core.revisions.interface.merge_applying.utc_now", lambda: LATER)
    task = merged(api, project, worker, amendment, name="Avenant 1")
    assert task["status"] == "succeeded", task
    created = project_of(api, project)["reference_revision_id"]
    revision_id, year = opened_by(stage, project.revision_id)
    assert (str(revision_id), year) == (created, YEAR + 1)
    found = disbursements(stage, revision_id)
    assert {label: found[label] for label in PROJECTED} == PROJECTED
    assert found["Banc d'essai"] == Decimal("51.50")
