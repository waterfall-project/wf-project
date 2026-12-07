# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The occurrence of a risk as the merge of its own estimate, through the service (US-3100/L2).

``getRiskOccurrenceReport`` in the form of the report of a merge — the provision line removed, the
tasks it completes and those it reopens, the earned value it brings and withdraws, the reasons that
refuse it — and ``declareRiskOccurrence`` applying the same: the cost at occurrence, the share it
freezes, the earned value it brings, the own estimate consumed and pruned. The own estimate of the
fabric (``risk_differential``) adds ``Renfort`` (500) under ``Étude``, brings ``Plans`` from 600 to
700 and abandons ``Réalisation``, which bears the provision line of 60. Every answer is checked
against the contract (``ContractClient``).
"""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from merges_support import AT_ONCE, TASKS, client, costed_project
from nodes_support import set_progress
from own_estimates_support import ADDED, MODIFIED, RiskDifferential, risk_differential
from projects_support import PROJECTS
from risks_support import MAKING, PROVISION, SEVERITY, STUDY
from sqlalchemy import select, update

from waterfall.core.estimate.interface import reestimated_sum
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.tables import CostStructure
from waterfall.core.risks.tables import RiskEvaluation, RiskReview
from waterfall.platform.errors import UnprocessableError
from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from risks_support import Costed
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-3100")

DAY = date(2026, 3, 2)
CODE = "HOURLY_RATE_MISSING"
# The budgeted amount of the line of what the own estimate abandons, and of the line of ``Étude``.
FABRICATION = Decimal("400.00")
PLANS = MODIFIED[1]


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
def project(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed_project(api, owner, database, realm)


@pytest.fixture
def risk(project: Costed) -> RiskDifferential:
    """Give the risk whose own estimate designates, up to date, in the current revision.

    The project has a reference, which the occurrence asks for (``reference_revision_designated``):
    the revision it is costed in, set as such around the service.
    """
    with project.stage.owner.begin() as connection:
        connection.execute(update(Project).values(reference_revision_id=project.revision_id))
    return risk_differential(project)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the occurrences."""
    queue.prepare()
    return Worker(database, queue, {"risk_occurrence": occur}, "worker", AT_ONCE)


def path_of(risk: RiskDifferential) -> str:
    """Give the path of the occurrence of a risk."""
    return f"{PROJECTS}/{risk.project.project_id}/risks/{risk.risk_id}/occurrence"


def reported(api: ContractClient, risk: RiskDifferential) -> dict[str, Any]:
    """Read the report of the occurrence, which must be read."""
    answer = api.get(path_of(risk), headers=risk.project.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def occurred(api: ContractClient, risk: RiskDifferential, worker: Worker) -> dict[str, Any]:
    """Confirm the occurrence as its report was read and have the worker run it; give its task."""
    headers = risk.project.stage.manager.headers
    report = reported(api, risk)
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report["main_structure_lock_version"],
        "risk_lock_version": report["risk_lock_version"],
        "creates_current_revision": report["creates_current_revision"],
    }
    answer = api.post(path_of(risk), headers=headers, json=sent)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    task = api.get(f"{TASKS}/{answer.json()['task_id']}", headers=headers)
    assert task.status_code == 200, task.text
    return task.json()


def lineage(project: Costed, node_id: UUID) -> str:
    """Read the lineage of a node, as the report names it."""
    with project.stage.database.transaction() as session:
        return str(session.scalar(select(Node.lineage_id).where(Node.id == node_id)))


def evaluation(risk: RiskDifferential) -> RiskEvaluation:
    """Read the evaluation of the risk in the current revision, detached."""
    with risk.project.stage.database.transaction() as session:
        row = session.scalars(
            select(RiskEvaluation).where(RiskEvaluation.risk_id == risk.risk_id)
        ).one()
        session.expunge(row)
        return row


def provision_label(risk: RiskDifferential) -> str:
    """Read the label of the provision line of the risk."""
    with risk.project.stage.database.transaction() as session:
        return session.scalars(
            select(EstimateLine.label).where(EstimateLine.node_id == risk.provision_node_id)
        ).one()


def provision_under_study(risk: RiskDifferential) -> None:
    """Move the provision line of the risk under ``Étude``, around the service."""
    with risk.project.stage.owner.begin() as connection:
        connection.execute(
            update(Node)
            .where(Node.id == risk.provision_node_id)
            .values(parent_id=risk.project.tasks[STUDY], rank=99)
        )


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_report_is_in_the_form_of_a_merge_its_tasks_completed_and_its_earned_value(
    api: ContractClient, risk: RiskDifferential
) -> None:
    # « Le compte rendu d'une survenance qui abandonne une tâche budgétée à 100 nomme cette tâche
    # comme terminée et annonce une valeur acquise de 100 » : « Réalisation », not started,
    # budgeted at 400, is named completed on no day yet, and the earned value it brings is 400; the
    # line added, the line modified, the task kept and, last, the provision line removed are its
    # differences; nothing is reopened.
    project = risk.project
    report = reported(api, risk)
    shown = [(each["change"], each["target"], each["label"]) for each in report["differences"]]
    assert shown == [
        ("added", "estimate_line", ADDED[0]),
        ("updated", "estimate_line", MODIFIED[0]),
        ("kept", "task", MAKING),
        ("removed", "estimate_line", provision_label(risk)),
    ]
    assert report["differences"][-1]["lineage_id"] == lineage(project, risk.provision_node_id)
    assert report["completed_tasks"] == [
        {
            "lineage_id": lineage(project, project.tasks[MAKING]),
            "label": MAKING,
            "completed_on": None,
        }
    ]
    assert report["reopened_tasks"] == []
    assert (report["earned_value_added"], report["earned_value_removed"]) == ("400.00", "0.00")
    assert (report["provision_amount"], report["refusals"]) == (str(PROVISION), [])
    assert report["completed_provision_task"] is None


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_report_names_the_completed_task_it_reopens_and_the_earned_value_it_withdraws(
    api: ContractClient, risk: RiskDifferential
) -> None:
    # « La survenance d'un risque qui modifie une ligne d'une tâche terminée rouvre cette tâche, et
    # le compte rendu le signale sans refuser. » : « Étude », completed, bears the line « Plans »
    # that the own estimate modifies and receives « Renfort »; it is named, by its lineage, and the
    # earned value it had acquired, 600, is withdrawn, the 400 of « Réalisation » still brought. The
    # provision line is under « Réalisation »: no completed provision task.
    project = risk.project
    set_progress(project.stage, str(project.tasks[STUDY]), "completed", DAY)
    report = reported(api, risk)
    assert report["reopened_tasks"] == [
        {"lineage_id": lineage(project, project.tasks[STUDY]), "label": STUDY}
    ]
    assert (report["earned_value_added"], report["earned_value_removed"]) == ("400.00", "600.00")
    assert report["refusals"] == []
    assert report["completed_provision_task"] is None


@pytest.mark.requirement("WF-RIS-0060-A")
@pytest.mark.parametrize("completed", [True, False])
def test_the_completed_task_that_carries_the_provision_is_named_when_the_occurrence_reopens_it(
    api: ContractClient, risk: RiskDifferential, *, completed: bool
) -> None:
    # #4822, #4839: the task that bears the provision line (« Étude » here) is named, by its node
    # and its label, when it is completed and the occurrence reopens it — it is also in
    # ``reopened_tasks``; none when it is not completed, nothing then being reopened.
    project = risk.project
    provision_under_study(risk)
    if completed:
        set_progress(project.stage, str(project.tasks[STUDY]), "completed", DAY)
    report = reported(api, risk)
    if completed:
        assert report["completed_provision_task"] == {
            "node_id": str(project.tasks[STUDY]),
            "label": STUDY,
        }
        assert [each["label"] for each in report["reopened_tasks"]] == [STUDY]
    else:
        assert report["completed_provision_task"] is None
        assert report["reopened_tasks"] == []


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_occurrence_freezes_its_cost_its_share_and_the_earned_value_it_brings(
    api: ContractClient, risk: RiskDifferential, worker: Worker
) -> None:
    # The cost at occurrence is the severity recorded, 200; the line « Renfort » it adds holds 500
    # of it once merged, so that the share frozen is 200 - 500; the earned value it brings is that
    # of « Réalisation », completed: 400. The review of the occurrence is written, the own
    # estimate consumed and pruned to what it designated, its base gone.
    project = risk.project
    task = occurred(api, risk, worker)
    assert task["status"] == "succeeded", task
    held = evaluation(risk)
    assert held.state == "occurred"
    assert (held.occurrence_cost, held.occurrence_frozen_cost) == (SEVERITY, SEVERITY - ADDED[1])
    assert held.occurrence_earned_value == FABRICATION
    with project.stage.database.transaction() as session:
        own = session.scalars(
            select(CostStructure).where(CostStructure.id == risk.structure_id)
        ).one()
        base = session.scalars(
            select(CostStructure.id).where(CostStructure.id == risk.base_id)
        ).first()
        reviews = list(
            session.scalars(select(RiskReview.state).where(RiskReview.state == "occurred"))
        )
        assert (own.is_merged, own.pruned_revision_id) == (True, project.revision_id)
    assert base is None
    assert reviews == ["occurred"]


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_sum_of_the_lines_added_leaves_out_a_provision_and_the_lines_of_another_project(
    risk: RiskDifferential,
) -> None:
    # #5703: the share an occurrence freezes is its cost less the re-estimate of the lines it adds
    # (``reestimated_sum``). A provision line among the lines named is left out — the 60 of the
    # risk, beside « Plans » and « Fabrication », 600 and 400 —, and the lines are read in the
    # project named only: under another, the same nodes count nothing.
    project = risk.project
    with project.stage.database.transaction() as session:
        rows = session.execute(
            select(EstimateLine.node_id, EstimateLine.reestimated_amount)
            .join(Node, Node.id == EstimateLine.node_id)
            .where(Node.structure_id == project.structure_id)
        ).all()
        lines = {row.node_id: row.reestimated_amount for row in rows}
        assert lines[risk.provision_node_id] == PROVISION
        assert sum(lines.values()) == Decimal("1060.00")
        assert reestimated_sum(session, project.project_id, list(lines)) == Decimal("1000.00")
        assert reestimated_sum(session, uuid4(), list(lines)) == Decimal(0)


@pytest.mark.requirement("WF-RIS-0060-A")
def test_an_occurrence_that_reopens_more_than_it_completes_brings_a_negative_earned_value(
    api: ContractClient, risk: RiskDifferential, worker: Worker
) -> None:
    # « Étude », completed, is reopened: the 600 it had acquired fall back, the 400 of
    # « Réalisation » are brought; the earned value of the occurrence is -200, signed.
    project = risk.project
    set_progress(project.stage, str(project.tasks[STUDY]), "completed", DAY)
    assert occurred(api, risk, worker)["status"] == "succeeded"
    assert evaluation(risk).occurrence_earned_value == FABRICATION - PLANS


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_refusal_of_the_engine_on_a_line_designated_is_reported_and_nothing_is_merged(
    api: ContractClient,
    risk: RiskDifferential,
    worker: Worker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #4750: the engine refuses the figures of « Plans » (a category without a rate): the report
    # reads it before anything is written and gives it in its ``refusals``, the confirmation fails
    # the task with that code, and the structures, the risk and the review are as they were; the
    # error does not leave the writing of the lines in the middle of the merge.
    refused = {
        "missing_rates": [{"cost_category_id": str(uuid4()), "label": "Matériel", "year": 2026}]
    }

    def refusing(*_: object) -> None:
        raise UnprocessableError(CODE, refused)

    monkeypatch.setattr("waterfall.core.estimate.merged.reestimate", refusing)
    project = risk.project
    with project.stage.database.transaction() as session:
        before = session.scalar(
            select(EstimateLine.reestimated_amount).where(EstimateLine.label == MODIFIED[0])
        )
    report = reported(api, risk)
    assert report["refusals"] == [{"code": CODE, "params": refused}]
    task = occurred(api, risk, worker)
    assert task["status"] == "failed"
    assert task["problem"]["code"] == CODE
    assert evaluation(risk).state == "identified"
    with project.stage.database.transaction() as session:
        after = session.scalar(
            select(EstimateLine.reestimated_amount).where(EstimateLine.label == MODIFIED[0])
        )
        written = list(
            session.scalars(select(RiskReview.state).where(RiskReview.state == "occurred"))
        )
        merged = session.scalars(
            select(EstimateLine.label)
            .join(Node, Node.id == EstimateLine.node_id)
            .where(Node.structure_id == project.structure_id, EstimateLine.label == ADDED[0])
        ).all()
    assert (after, written, merged) == (before, [], [])
    held = evaluation(risk)
    assert (held.occurrence_cost, held.occurrence_frozen_cost) == (None, None)
