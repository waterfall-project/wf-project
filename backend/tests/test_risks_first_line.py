# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The cost line a risk is declared with (``RiskWrite.first_line``; US-4990/L1, #6461).

On the project costed at 1 000 (``risks_support.costed``): a risk declared with a line of cost has
its severity and its provision recorded with it, its own estimate presenting the line added under
the task designated; one declared without keeps a zero severity; a line refused is refused by the
rules of the creation of a line in the grid, under ``/first_line/…``, and nothing is created; the
line is the declaration's alone, ``updateRisk`` refuses it (WF-RIS-0010, WF-RIS-0080). Every answer
is checked against the contract (``ContractClient``).
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import on
from estimate_support import YEAR, Costing, add_role, costing
from nodes_support import signed_in
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risks_support import MAKING, STUDY, Costed, Risks, costed, material
from sqlalchemy import func, select
from test_amendments_base_counted import set_inflation

from waterfall.core.cost_settings.interface import set_cost_category_activation
from waterfall.core.cost_settings.tables import CostCategory
from waterfall.core.risks.tables import Risk, RiskEvaluation, RiskReview
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

LABEL = "Retard du fournisseur"
EXAMPLE = "WF-RIS-0010-A"


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed(api, stage, costs)


def declare(project: Costed, line: dict[str, Any] | None, **body: Any) -> Any:
    """Declare a risk at 30 %, with a line of cost if one is sent; give the answer."""
    stage = project.stage
    sent: dict[str, Any] = {"label": LABEL, "probability": "0.3", **body}
    if line is not None:
        sent["first_line"] = line
    path = f"{PROJECTS}/{stage.project['project_id']}/risks"
    return project.tree.api.post(path, headers=stage.manager.headers, json=sent)


def declared(project: Costed, line: dict[str, Any] | None, **body: Any) -> dict[str, Any]:
    """Declare a risk that must be declared; give the risk answered."""
    answer = declare(project, line, **body)
    assert answer.status_code == 201, answer.text
    return answer.json()


def line_of(project: Costed, amount: str, **designated: Any) -> dict[str, Any]:
    """Give a first line of material, one unit at the amount said, under the task designated."""
    return {"estimate_line": material(project.costs, "Location de grue", amount), **designated}


def own_nodes(project: Costed, risk: dict[str, Any]) -> dict[str, str]:
    """Read the own estimate of a risk: the node of each task or line, by its label."""
    nodes: dict[str, str] = {}
    for each in on(project.tree, risk["structure_id"]).items():
        label = (each["task"] or each["estimate_line"])["label"]
        assert label not in nodes, f"two nodes of the own estimate bear the label {label!r}"
        nodes[label] = each["node_id"]
    return nodes


def own_marks(project: Costed, risk: dict[str, Any]) -> dict[str, tuple[str, str | None]]:
    """Read the own estimate of a risk: for each node, its mark and the label of its task."""
    items = on(project.tree, risk["structure_id"]).items()
    labels: dict[str, str | None] = {
        each["node_id"]: each["task"]["label"] if each["task"] else None for each in items
    }
    return {each["node_id"]: (each["difference"], labels.get(each["parent_id"])) for each in items}


def mark_of(project: Costed, risk: dict[str, Any], label: str) -> tuple[str, str | None]:
    """Give the mark and the task label of the node of the own estimate that bears the label."""
    return own_marks(project, risk)[own_nodes(project, risk)[label]]


def counted(project: Costed) -> tuple[int, int, int, int]:
    """Count the risks, the evaluations, the reviews and the lines of the project."""
    project_id = project.project_id
    with project.stage.database.transaction() as session:
        counts = [
            session.scalar(select(func.count()).where(table.project_id == project_id))
            for table in (Risk, RiskEvaluation, RiskReview)
        ]
    lines = sum(1 for each in project.tree.items() if each["estimate_line"])
    return counts[0] or 0, counts[1] or 0, counts[2] or 0, lines


def fields_of(answer: Any) -> list[tuple[str, str]]:
    """Give the fields a 422 names, each with its code."""
    assert answer.status_code == 422, answer.text
    return [(each["pointer"], each["code"]) for each in answer.json()["fields"]]


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_line_of_200_at_30_percent_gives_a_severity_of_200_and_a_provision_of_60(
    project: Costed,
) -> None:
    # « Un risque déclaré avec une ligne de coût de 200 et une probabilité de 30 % présente, dès sa
    # déclaration, une gravité de 200 et une provision de 60, et son devis propre présente cette
    # ligne ajoutée sous la tâche désignée. »
    risk = declared(project, line_of(project, "200.00", task_node_id=str(project.tasks[MAKING])))
    assert (risk["severity"], risk["provision_amount"]) == ("200.00", "60.00")
    # What is recorded is what is read: the risk read again, and its first review.
    risks = Risks(project.tree.api, project)
    read = risks.risk(risk)
    assert (read["severity"], read["provision_amount"]) == ("200.00", "60.00")
    # The counter answered is the counter read, and it serves a change of the identity.
    assert risk["lock_version"] == read["lock_version"]
    assert risks.update(read, label="Renommé").status_code == 200
    with project.stage.database.transaction() as session:
        severities = session.scalars(
            select(RiskReview.severity).where(RiskReview.risk_id == UUID(risk["risk_id"]))
        ).all()
    assert severities == [Decimal("200.00")]
    # The line is added in its own estimate, under the task of the lineage designated.
    assert mark_of(project, risk, "Location de grue") == ("added", MAKING)
    # The provision line of the main structure bears the provision, 30 % of 200.
    provision = project.tree.node(risk["provision_node_id"])
    assert provision["estimate_line"]["reestimated_amount"] == "60.00"
    assert provision["parent_id"] == str(project.tasks[STUDY])


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_line_declared_without_a_task_goes_under_the_task_of_the_provision_then_the_first_task(
    project: Costed,
) -> None:
    # Under the task that bears the provision when one is designated, else the first task of the
    # first level.
    designated = declared(
        project, line_of(project, "200.00"), provision_task_id=str(project.tasks[MAKING])
    )
    assert mark_of(project, designated, "Location de grue") == ("added", MAKING)
    first = declared(project, line_of(project, "100.00"), label="Un autre")
    assert mark_of(project, first, "Location de grue") == ("added", STUDY)
    assert first["severity"] == "100.00"


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_line_goes_under_the_task_named_not_the_one_that_bears_the_provision(
    project: Costed,
) -> None:
    risk = declared(
        project,
        line_of(project, "200.00", task_node_id=str(project.tasks[MAKING])),
        provision_task_id=str(project.tasks[STUDY]),
    )
    assert mark_of(project, risk, "Location de grue") == ("added", MAKING)
    assert risk["provision_task"]["label"] == STUDY


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_declaration_on_a_structure_without_task_is_refused_with_or_without_a_line(
    project: Costed,
) -> None:
    # On a revision without a task a declaration is refused, with or without a line: the line is
    # not the cause of the refusal, the witness without a line is refused as well.
    risks = Risks(project.tree.api, project)
    for _ in range(len([each for each in project.tree.items() if each["task"]])):
        tasks = [each for each in project.tree.items() if each["task"]]
        if not tasks:
            break
        gone = risks.delete(project.tree.node(tasks[0]["node_id"]))
        assert gone.status_code == 200, gone.text
        assert len([each for each in project.tree.items() if each["task"]]) < len(tasks)
    assert not [each for each in project.tree.items() if each["task"]]
    before = counted(project)
    for line in (None, line_of(project, "200.00")):
        answer = declare(project, line)
        assert answer.status_code == 409, answer.text
        assert answer.json()["code"] == "STATE_FORBIDS_OPERATION"
        assert answer.json()["params"]["missing_condition"] == "at_least_one_task"
        assert counted(project) == before


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_risk_declared_without_a_line_has_a_zero_severity(project: Costed) -> None:
    # « Un risque déclaré sans ligne de coût présente une gravité nulle. »
    risk = declared(project, None)
    assert (risk["severity"], risk["provision_amount"]) == ("0.00", "0.00")
    assert risk["lock_version"] == 1
    assert [mark for mark, _ in own_marks(project, risk).values()] == ["unchanged"] * 4
    assert declared(project, None, first_line=None, label="Autre")["severity"] == "0.00"


@pytest.mark.requirement("WF-RIS-0080-A")
@pytest.mark.story("US-4990")
def test_the_severity_of_a_line_declared_counts_its_amount_re_estimated_at_the_year_of_its_task(
    api: ContractClient, project: Costed
) -> None:
    # « Sur un projet au taux d'inflation de 3 %, [...] une ligne de 1 000 compte 30 dans la
    # gravité » : the line of 1 000 under a task of the year after the reference is worth 1 030.
    set_inflation(api, project.stage, "0.03")
    monday = date(YEAR + 1, 2, 1)
    monday += timedelta(days=-monday.weekday() % 7)
    later = project.tree.made(
        "Livraison",
        task={
            "scheduling_mode": "manual",
            "start": {"date": monday.isoformat()},
            "finish": {"date": (monday + timedelta(days=4)).isoformat()},
        },
    )
    risk = declared(project, line_of(project, "1000.00", task_node_id=later["node_id"]))
    assert (risk["severity"], risk["provision_amount"]) == ("1030.00", "309.00")
    assert risk["severity"] != "1000.00"


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_line_declared_is_an_ordinary_line_of_the_own_estimate(project: Costed) -> None:
    # It is changed there, and the severity follows it (WF-RIS-0010-A).
    risk = declared(project, line_of(project, "200.00"))
    own = on(project.tree, risk["structure_id"])
    line = next(
        each for each in own.items() if each["estimate_line"] and each["difference"] == "added"
    )
    risks = Risks(project.tree.api, project)
    risks.repriced(risk, project.revision_id, line, "300.00")
    assert risks.risk(risk)["severity"] == "300.00"


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_line_refused_names_its_field_under_first_line_and_nothing_is_created(
    project: Costed, costs: Costing
) -> None:
    before = counted(project)
    line = line_of(project, "200.00")
    # A task that is no task of the main structure.
    unknown = declare(project, line_of(project, "200.00", task_node_id=str(UUID(int=7))))
    assert fields_of(unknown) == [("/first_line/task_node_id", "UNKNOWN_TASK")]
    # A line is no task.
    line_node = next(each for each in project.tree.items() if each["estimate_line"])
    refused = declare(project, line_of(project, "200.00", task_node_id=line_node["node_id"]))
    assert fields_of(refused) == [("/first_line/task_node_id", "UNKNOWN_TASK")]
    # A figure out of its bounds.
    delayed = {**line["estimate_line"], "payment_delay_days": -30}
    out = declare(project, {"estimate_line": delayed})
    assert fields_of(out) == [
        ("/first_line/estimate_line/payment_delay_days", "VALUE_OUT_OF_RANGE")
    ]
    assert out.json()["fields"][0]["params"] == {"minimum": 0}
    # The category of the provisions is the declaration's own.
    reserved = {**line["estimate_line"], "cost_category_id": str(costs.provision)}
    answer = declare(project, {"estimate_line": reserved})
    assert fields_of(answer) == [
        ("/first_line/estimate_line/cost_category_id", "PROVISION_CATEGORY_RESERVED")
    ]
    # A field the line does not know.
    sent = {"estimate_line": {**line["estimate_line"], "reestimated_amount": "5.00"}}
    assert fields_of(declare(project, sent)) == [
        ("/first_line/estimate_line/reestimated_amount", "FIELD_NOT_ACCEPTED")
    ]
    assert counted(project) == before


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_line_of_an_inactive_category_is_refused_and_nothing_is_created(
    project: Costed, costs: Costing
) -> None:
    with project.stage.database.transaction() as session:
        held = session.scalar(
            select(CostCategory.lock_version).where(CostCategory.id == costs.material)
        )
        assert held is not None
        set_cost_category_activation(
            session, costs.material, is_active=False, lock_version=held, act=Act(None, utc_now())
        )
    before = counted(project)
    answer = declare(project, line_of(project, "200.00"))
    assert fields_of(answer) == [
        ("/first_line/estimate_line/cost_category_id", "INACTIVE_REFERENCE_OBJECT")
    ]
    assert counted(project) == before


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_line_of_hours_of_a_role_without_a_rate_is_refused_and_nothing_is_created(
    project: Costed, costs: Costing
) -> None:
    role = add_role(project.stage.database, "SANS", (8, 8, 8, 8, 8, 0, 0), costs.material)
    before = counted(project)
    labour = {
        "label": "Heures",
        "cost_category_id": str(costs.material),
        "resource_role_id": str(role),
        "quantity": "1",
        "hours": "10",
    }
    answer = declare(project, {"estimate_line": labour})
    assert answer.status_code == 422, answer.text
    assert answer.json()["code"] == "HOURLY_RATE_MISSING"
    # As the creation of a line in the grid answers: the categories named, no field.
    assert [
        (named["cost_category_id"], named["label"])
        for named in answer.json()["params"]["missing_rates"]
    ] == [(str(costs.material), "Matériel électrique")]
    assert "fields" not in answer.json()
    assert counted(project) == before


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_line_of_hours_of_a_role_is_priced_at_its_rate(project: Costed, costs: Costing) -> None:
    labour = {
        "label": "Heures",
        "cost_category_id": str(costs.labour),
        "resource_role_id": str(costs.role),
        "quantity": "1",
        "hours": "10",
    }
    risk = declared(project, {"estimate_line": labour, "task_node_id": str(project.tasks[STUDY])})
    assert Decimal(risk["severity"]) == Decimal("650.00")
    assert Decimal(risk["provision_amount"]) == Decimal("195.00")


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_a_risk_is_not_changed_with_a_first_line(project: Costed) -> None:
    risk = declared(project, None)
    risks = Risks(project.tree.api, project)
    before = counted(project)
    answer = risks.update(risk, first_line=line_of(project, "200.00"))
    assert fields_of(answer) == [("/first_line", "FIELD_NOT_ACCEPTED")]
    assert counted(project) == before
    assert risks.risk(risk)["severity"] == "0.00"
    # Even sent null: the field is not the update's, whatever its value.
    nothing = risks.update(risk, first_line=None)
    assert fields_of(nothing) == [("/first_line", "FIELD_NOT_ACCEPTED")]
    assert risks.update(risk, label="Renommé").status_code == 200


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.story("US-4990")
def test_the_declaration_with_a_line_is_undone_whole_and_redone_with_its_severity(
    project: Costed, realm: TestRealm
) -> None:
    who = signed_in(project.stage, realm)
    sent = {"label": LABEL, "probability": "0.3", "first_line": line_of(project, "200.00")}
    base = f"{PROJECTS}/{project.project_id}"
    answer = project.tree.api.post(f"{base}/risks", headers=who.headers, json=sent)
    assert answer.status_code == 201, answer.text
    risk = answer.json()
    risks = Risks(project.tree.api, project)
    path = f"{base}/revisions/{project.revision_id}"
    assert project.tree.api.post(f"{path}/undo", headers=who.headers).status_code == 200
    assert risks.read(risk).status_code == 404
    assert counted(project)[:3] == (0, 0, 0)
    assert project.tree.api.post(f"{path}/redo", headers=who.headers).status_code == 200
    read = risks.risk(risk)
    assert (read["severity"], read["provision_amount"]) == ("200.00", "60.00")
    assert mark_of(project, read, "Location de grue")[0] == "added"
