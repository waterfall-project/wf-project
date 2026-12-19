# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The severity and the provision of a revision opened another year, then priced again (US-4060).

The project costed at 1 000 in ``YEAR`` (``risks_support.costed``), inflating at 3 %, bears a risk
at 30 % declared through the service, whose own estimate adds a task bearing a line of 200 — of
material, or of labour, ten hours at the rate of ``YEAR`` —, consumed in ``YEAR``: a severity of
200, a provision of 60. Its own estimate is out of date at the marking — the main structure moved on
since, put so around the service —, and the marking prunes it against its base, which it keeps
(US-4890). The next revision opens the year after, by each way that opens one — the demand, the
import of an estimate, the entry of a risk, an occurrence, the merge without a current revision —:
the disbursements of the own estimate and of its base are projected (WF-REV-0060), the rates of
labour too (US-3070/L6), but the copy changes neither its severity nor its provision, those of its
last update or entry (WF-RIS-0070, US-4890), which its recomposition and its update alone
recalculate — as the merge without a current revision does before it marks, the provision line
following its severity without being projected itself (decision of the author of 2026-12-07 on
#5731). Priced again then, the revision is left as the opening wrote it: no line, no severity moves.
An own estimate up to date at the marking is pruned, without a base: opened the year after, it keeps
the provision of its source too, and a pricing writes nothing on it either. Every answer is checked
against the contract.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import on, opened_amendment
from estimate_import_support import analysed_import, entry_of, row, workbook
from estimate_support import YEAR, Costing, Lines, costing
from fastapi.testclient import TestClient
from imports_trial import apply, run
from merges_support import AT_ONCE, merged, project_of
from nodes_support import mark
from occurrence_support import Occurring, occurring
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risks_support import Costed, Risks, costed, material
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from support import ContractClient

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.cost_settings.tables import CostCategory
from waterfall.core.estimate.keeping import reprice_revision
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.core.risks.tables import RiskEvaluation
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.worker.exchanges import ImportTasks
from waterfall.worker.marking import mark as marking
from waterfall.worker.merge import merge
from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

REQUIREMENT = "WF-REV-0060-A"
# An instant of the year after the one the first revision is priced at.
LATER = datetime(YEAR + 1, 1, 12, 10, tzinfo=UTC)
RISK = "Grutage"
# The severity and the provision of the risk once its own estimate is projected a year at 3 %: its
# line of 200, consumed in ``YEAR``, carries 206.00; weighted at 30 %, 61.80.
PROJECTED = (Decimal("206.00"), Decimal("61.80"))
# Those of its entry, which the copy keeps: its line of 200, weighted at 30 %; of labour, ten hours
# at 65.00.
KEPT = (Decimal("200.00"), Decimal("60.00"))
# The line of 200 of that own estimate, projected a year at 3 %.
LINE = Decimal("206.00")
LABOUR = (Decimal("650.00"), Decimal("195.00"))
# What a test reads of a line and of an evaluation, to say that a pricing moved nothing.
FIGURES = ("quantity", "hours", "unit_disbursement", "base_amount", "reestimated_amount")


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
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test: imports, markings, merges and occurrences."""
    queue.prepare()
    tasks = ImportTasks(backups_bucket)
    kinds = {
        "import_analysis": tasks.analyse,
        "import_apply": tasks.apply,
        "revision_mark": marking,
        "structure_merge": merge,
        "risk_occurrence": occur,
    }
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


@pytest.fixture
def risks(api: ContractClient, project: Costed) -> Risks:
    """Give the means to declare and read the risks of the project."""
    return Risks(api, project)


def own_estimated(risks: Risks, revision_id: object, line: dict[str, Any]) -> dict[str, Any]:
    """Declare the risk in the current revision, its own estimate adding a task bearing a line.

    Then put its own estimate out of date, around the service, as a write of the main structure
    does: the marking prunes it against its base (US-4890). Give the risk, read.
    """
    risk = risks.declared(label=RISK)
    path = risks.own(risk, revision_id)
    task = risks.made(path, {"kind": "task", "parent_id": None, "task": {"label": "Grue"}})
    risks.made(path, {"kind": "estimate_line", "parent_id": task["node_id"], "estimate_line": line})
    with risks.stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(risk["structure_id"]))
            .values(main_lock_version=0)
        )
    return risks.risk(risk)


def of_material(risks: Risks, revision_id: object) -> dict[str, Any]:
    """Declare the risk whose own estimate adds a line of material of 200; give it."""
    risk = own_estimated(risks, revision_id, material(risks.project.costs, "Location", "200.00"))
    assert (risk["severity"], risk["provision_amount"]) == ("200.00", "60.00")
    return risk


def opened_from(stage: Scene, source: object) -> UUID:
    """Read the revision opened from another, the year after it; give it."""
    with stage.database.transaction() as session:
        revision_id, year = session.execute(
            select(Revision.id, Revision.reference_year).where(
                Revision.source_revision_id == UUID(str(source))
            )
        ).one()
    assert year == YEAR + 1
    return revision_id


def state(session: Session, revision_id: UUID) -> dict[object, tuple[Any, ...]]:
    """Read the figures of every line of a revision, and the severity of each of its risks."""
    lines = session.execute(
        select(EstimateLine.node_id, *(getattr(EstimateLine, name) for name in FIGURES))
        .join(
            Node, (Node.project_id == EstimateLine.project_id) & (Node.id == EstimateLine.node_id)
        )
        .where(Node.revision_id == revision_id)
    ).all()
    evaluations = session.execute(
        select(RiskEvaluation.risk_id, RiskEvaluation.severity).where(
            RiskEvaluation.revision_id == revision_id
        )
    ).all()
    return {
        **{line[0]: tuple(line[1:]) for line in lines},
        **{("risk", each[0]): (each[1],) for each in evaluations},
    }


def recorded(session: Session, risk: dict[str, Any], revision_id: UUID) -> tuple[Any, Any]:
    """Read the severity the revision records of the risk, and the amount of its provision line."""
    row = session.execute(
        select(RiskEvaluation.severity, EstimateLine.reestimated_amount)
        .join(
            EstimateLine,
            (EstimateLine.project_id == RiskEvaluation.project_id)
            & (EstimateLine.node_id == RiskEvaluation.provision_node_id),
        )
        .where(
            RiskEvaluation.risk_id == UUID(risk["risk_id"]),
            RiskEvaluation.revision_id == revision_id,
        )
    ).one()
    return row.severity, row.reestimated_amount


def own_estimate_lines(stage: Scene, revision_id: UUID) -> list[Decimal]:
    """Read the disbursement of the lines of material of the own estimates of a revision."""
    with stage.database.transaction() as session:
        return [
            amount
            for amount in session.scalars(
                select(EstimateLine.unit_disbursement)
                .join(
                    Node,
                    (Node.project_id == EstimateLine.project_id)
                    & (Node.id == EstimateLine.node_id),
                )
                .where(
                    Node.revision_id == revision_id,
                    Node.structure_id.in_(
                        select(CostStructure.id).where(
                            CostStructure.revision_id == revision_id, CostStructure.kind == "risk"
                        )
                    ),
                    EstimateLine.label == "Location",
                )
            )
            if amount is not None
        ]


def opened_as_priced(
    stage: Scene,
    risk: dict[str, Any],
    revision_id: UUID,
    expected: tuple[Decimal, Decimal],
    line: Decimal | None = None,
) -> None:
    """Say the revision opened carries the severity and the provision expected, priced again.

    The risk read in the revision opened carries them; priced again, every structure, the own
    estimates and their bases included (``reprice_revision``, as the update of an own estimate
    prices it), the revision moves nothing: no line, no severity. Rolled back. With ``line``, the
    line of material of the own estimate pruned against its base, in the revision opened, bears that
    disbursement: projected by the copy (WF-REV-0060), though its severity is kept.
    """
    project_id = UUID(stage.project["project_id"])
    with Session(stage.owner) as session:
        session.begin()
        evaluation = recorded(session, risk, revision_id)
        before = state(session, revision_id)
        reprice_revision(session, (project_id, revision_id), LATER)
        session.flush()
        session.expire_all()
        after = state(session, revision_id)
        session.rollback()
    assert {key: (before[key], value) for key, value in after.items() if before[key] != value} == {}
    assert tuple(evaluation) == expected
    if line is not None:
        assert own_estimate_lines(stage, revision_id) == [line]


# --- Each way that opens the revision -------------------------------------------------------------


@pytest.mark.requirement(REQUIREMENT)
def test_a_revision_asked_the_next_year_records_the_provision_its_pricing_keeps(
    api: ContractClient, project: Costed, risks: Risks, monkeypatch: pytest.MonkeyPatch
) -> None:
    stage = project.stage
    risk = of_material(risks, project.revision_id)
    mark(stage, {"revision_id": str(project.revision_id)})
    monkeypatch.setattr("waterfall.api.revisions.utc_now", lambda: LATER)
    answer = api.post(
        f"{PROJECTS}/{project.project_id}/revisions", headers=stage.manager.headers, json={}
    )
    assert answer.status_code == 201, answer.text
    opened_as_priced(stage, risk, opened_from(stage, project.revision_id), KEPT, LINE)


@pytest.mark.requirement(REQUIREMENT)
def test_an_own_estimate_of_labour_opened_the_next_year_is_priced_as_it_was_opened(
    api: ContractClient, project: Costed, risks: Risks, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Its gap in labour: ten hours at 65.00 in ``YEAR``, kept by the copy at the rate it was entered
    # at, its lines priced at the rate projected the year after.
    stage = project.stage
    line = {
        "label": "Grutier",
        "quantity": "1",
        "resource_role_id": str(project.costs.role),
        "hours": "10",
    }
    risk = own_estimated(risks, project.revision_id, line)
    assert (risk["severity"], risk["provision_amount"]) == ("650.00", "195.00")
    mark(stage, {"revision_id": str(project.revision_id)})
    monkeypatch.setattr("waterfall.api.revisions.utc_now", lambda: LATER)
    answer = api.post(
        f"{PROJECTS}/{project.project_id}/revisions", headers=stage.manager.headers, json={}
    )
    assert answer.status_code == 201, answer.text
    opened_as_priced(stage, risk, opened_from(stage, project.revision_id), LABOUR)


@pytest.mark.requirement(REQUIREMENT)
def test_an_estimate_imported_the_next_year_opens_the_revision_with_the_provision_kept(
    api: ContractClient,
    project: Costed,
    risks: Risks,
    worker: Worker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The file names the two lines of the main structure at their disbursements projected; the
    # provision line, the risk's, no import writes.
    stage = project.stage
    risk = of_material(risks, project.revision_id)
    mark(stage, {"revision_id": str(project.revision_id)})
    items = project.tree.items()
    tasks = {each["node_id"]: each for each in items if each["kind"] == "task"}
    entries = {
        node["node_id"]: f"{number} {node['task']['label']}"
        for number, node in enumerate(tasks.values(), start=1)
    }
    stuff = entry_of(stage.database, CostCategory, project.costs.material)
    projected = {"Plans": 618, "Fabrication": 412}
    rows = [
        row(
            entries[each["parent_id"]],
            stuff,
            {
                "Désignation": each["estimate_line"]["label"],
                "Quantité": 1,
                "Débours unitaire": projected[each["estimate_line"]["label"]],
                "Délai de paiement (j)": 0,
                "ID ligne": each["lineage_id"],
            },
        )
        for each in items
        if each["kind"] == "estimate_line" and each["estimate_line"]["label"] in projected
    ]
    listed = {entries[node]: tasks[node]["lineage_id"] for node in entries}
    import_id = analysed_import(api, stage, worker, workbook(rows, listed))
    monkeypatch.setattr("waterfall.core.exchanges.running.utc_now", lambda: LATER)
    answer = apply(api, stage, import_id)
    assert answer.status_code == 202, answer.text
    run(worker)
    opened_as_priced(stage, risk, opened_from(stage, project.revision_id), KEPT, LINE)


@pytest.mark.requirement(REQUIREMENT)
def test_a_risk_declared_the_next_year_opens_the_revision_with_the_provision_kept(
    project: Costed, risks: Risks, monkeypatch: pytest.MonkeyPatch
) -> None:
    stage = project.stage
    risk = of_material(risks, project.revision_id)
    mark(stage, {"revision_id": str(project.revision_id)})
    # The writer of a risk is dated by the clock of the writes of the tree (``writer_of``).
    monkeypatch.setattr("waterfall.api.nodes.utc_now", lambda: LATER)
    risks.declared(label="Grève")
    opened_as_priced(stage, risk, opened_from(stage, project.revision_id), KEPT, LINE)


@pytest.mark.requirement(REQUIREMENT)
def test_an_occurrence_the_next_year_opens_the_revision_with_the_provision_kept(
    api: ContractClient,
    project: Costed,
    risks: Risks,
    worker: Worker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The risk declared in the second revision, beside the one that occurs; that revision marked,
    # the occurrence confirmed the year after opens the third.
    ready: Occurring = occurring(api, project)
    stage = project.stage
    risk = of_material(risks, ready.revision["revision_id"])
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
    opened_as_priced(stage, risk, opened_from(stage, ready.revision["revision_id"]), KEPT, LINE)


@pytest.mark.requirement(REQUIREMENT)
def test_a_merge_without_a_current_revision_opens_it_with_the_provision_kept(
    api: ContractClient,
    project: Costed,
    risks: Risks,
    worker: Worker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The merge of a differential of the last marked revision creates the revision the year after,
    # recomposes and updates there the own estimate pruned against its base, which projects its
    # severity, merges into it and marks it: what it marks is what a pricing keeps.
    stage = project.stage
    risk = of_material(risks, project.revision_id)
    amendment = opened_amendment(api, project)
    tree = on(project.tree, amendment)
    Lines(tree).made(tree.made("Essais"), **material(project.costs, "Banc d'essai", "50.00"))
    mark(stage, {"revision_id": str(project.revision_id)})
    monkeypatch.setattr("waterfall.core.revisions.interface.merge_applying.utc_now", lambda: LATER)
    task = merged(api, project, worker, amendment, name="Avenant 1")
    assert task["status"] == "succeeded", task
    created = UUID(project_of(api, project)["reference_revision_id"])
    assert created == opened_from(stage, project.revision_id)
    # What the merge recorded in the revision it created, marked at once, hence not priced again
    # (a marked revision is never written): its severity and its provision line, read as they are.
    with stage.database.transaction() as session:
        assert recorded(session, risk, created) == PROJECTED
    # Marked, it is priced no more: the revision that copies it, the same year, is.
    monkeypatch.setattr("waterfall.api.revisions.utc_now", lambda: LATER)
    answer = api.post(
        f"{PROJECTS}/{project.project_id}/revisions", headers=stage.manager.headers, json={}
    )
    assert answer.status_code == 201, answer.text
    opened_as_priced(stage, risk, UUID(answer.json()["revision_id"]), PROJECTED)


# --- An own estimate pruned -----------------------------------------------------------------------


@pytest.mark.requirement(REQUIREMENT)
def test_a_pruned_own_estimate_opened_the_next_year_keeps_its_provision_priced_again(
    api: ContractClient, project: Costed, risks: Risks, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Up to date at the marking, the own estimate is pruned to what it designates, without its base
    # (EP-30): the revision opened the year after takes it pruned, its line of 200 projected, but no
    # gap gives it a severity; it keeps the provision of its source, which its recomposition alone
    # recalculates. Priced again, the revision writes nothing on it.
    stage = project.stage
    risk = risks.declared(label=RISK)
    path = risks.own(risk, project.revision_id)
    task = risks.made(path, {"kind": "task", "parent_id": None, "task": {"label": "Grue"}})
    line = material(project.costs, "Location", "200.00")
    risks.made(path, {"kind": "estimate_line", "parent_id": task["node_id"], "estimate_line": line})
    risk = risks.risk(risk)
    assert (risk["severity"], risk["provision_amount"]) == ("200.00", "60.00")
    mark(stage, {"revision_id": str(project.revision_id)})
    monkeypatch.setattr("waterfall.api.revisions.utc_now", lambda: LATER)
    answer = api.post(
        f"{PROJECTS}/{project.project_id}/revisions", headers=stage.manager.headers, json={}
    )
    assert answer.status_code == 201, answer.text
    opened = opened_from(stage, project.revision_id)
    with stage.database.transaction() as session:
        pruned = session.scalars(
            select(CostStructure.pruned_revision_id).where(
                CostStructure.revision_id == opened, CostStructure.kind == "risk"
            )
        ).all()
    assert pruned == [project.revision_id]
    opened_as_priced(stage, risk, opened, (Decimal("200.00"), Decimal("60.00")))
    # Its line of 200 is projected, 206.00, though its severity and its provision stay as they were.
    with stage.database.transaction() as session:
        projected = session.scalars(
            select(EstimateLine.unit_disbursement)
            .join(
                Node,
                (Node.project_id == EstimateLine.project_id) & (Node.id == EstimateLine.node_id),
            )
            .where(
                Node.revision_id == opened,
                Node.structure_id.in_(
                    select(CostStructure.id).where(
                        CostStructure.revision_id == opened, CostStructure.kind == "risk"
                    )
                ),
            )
            .where(EstimateLine.label == "Location")
        ).all()
    assert projected == [Decimal("206.00")]
