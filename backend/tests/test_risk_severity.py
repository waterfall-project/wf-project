# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The severity of a risk, a net gap, and the provision drawn from it (US-3080/L2, EP-30).

On the project costed at 1 000 (``risks_support.costed``): the severity of a risk is what its own
estimate changes to the total of the project — the lines it adds, the gap of those it modifies, the
lines of the tasks it abandons taken away, what the slip of the tasks downstream changes to their
amount —, signed; the provision is that severity weighted by the probability, to the cent, never
below nought, and the line of an opportunity stays, at nought; the matrix classes a negative share
of the base at the first level of severity and counts it in its cell; the register filters and sorts
a negative severity; the severity of a risk that occurred is its cost at occurrence, wherever it is
read (WF-RIS-0010, WF-RIS-0040, WF-RIS-0080; #4400). Every answer is validated against the contract.
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from amendments_support import on
from estimate_support import YEAR, Costing, Lines, costing
from history_support import delete, link
from nodes_support import mark
from projects_support import Scene
from projects_support import scene as make_scene
from risks_support import (
    Costed,
    Risks,
    costed,
    material,
    occur,
)
from test_amendments_base_counted import set_inflation

if TYPE_CHECKING:
    from nodes_support import Tree
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

# The first level of the severity axis, and the third and fourth of the probability axis, with the
# bounds of the installation (25 %, 50 %, 75 % ; 1 %, 5 %, 10 % of the base).
LOWEST, THIRD, FOURTH = 1, 3, 4
OPTION = "Option"
LATER = "Livraison"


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


@pytest.fixture
def risks(api: ContractClient, project: Costed) -> Risks:
    """Give the means to declare and read the risks of the project."""
    return Risks(api, project)


def labelled(tree: Tree) -> dict[str, dict[str, Any]]:
    """Give the nodes of a tree, by the label of their task or of their line."""
    return {(each["task"] or each["estimate_line"])["label"]: each for each in tree.items()}


def added(project: Costed, own: Tree, label: str, *amounts: str) -> dict[str, Any]:
    """Add a task to an own estimate, a line of material under it for each amount; give the task."""
    task = own.made(label)
    for number, amount in enumerate(amounts):
        Lines(own).made(task, **material(project.costs, f"{label} {number}", amount))
    return task


def with_an_option(project: Costed, amount: str) -> None:
    """Add to the main structure a task of one line, which an own estimate may modify or abandon."""
    task = project.tree.made(OPTION)
    project.lines.made(task, **material(project.costs, "Câble", amount))


def preparing(risks: Risks, probability: str = "0.3") -> tuple[dict[str, Any], Tree]:
    """Declare a risk; give it and the tree of its own estimate."""
    risk = risks.declared(probability)
    return risk, on(risks.project.tree, risk["structure_id"])


def provision_line(project: Costed, risk: dict[str, Any]) -> dict[str, Any]:
    """Read the line of provision a risk bears in the main structure."""
    held = risk["provision_node_id"]
    return next(each for each in project.tree.items() if each["node_id"] == held)["estimate_line"]


# --- The severity, a net gap (WF-RIS-0080) -------------------------------------------------------


@pytest.mark.requirement("WF-RIS-0080-A")
def test_an_own_estimate_that_adds_two_lines_of_120_and_80_gives_a_severity_of_200(
    risks: Risks, project: Costed
) -> None:
    risk, own = preparing(risks)
    added(project, own, "Ajout", "120.00", "80.00")
    read = risks.risk(risk)
    assert read["severity"] == "200.00"
    # « Un risque de gravité 200 et de probabilité 30 % porte une provision de 60. »
    assert read["provision_amount"] == "60.00"


@pytest.mark.requirement("WF-RIS-0080-A")
def test_a_line_of_300_added_and_a_task_of_100_abandoned_give_a_severity_of_200(
    risks: Risks, project: Costed
) -> None:
    with_an_option(project, "100.00")
    risk, own = preparing(risks)
    added(project, own, "Ajout", "300.00")
    answer = delete(own, labelled(own)[OPTION], project.stage.manager)
    assert answer.status_code == 200, answer.text
    assert risks.risk(risk)["severity"] == "200.00"


@pytest.mark.requirement("WF-RIS-0080-A")
def test_a_line_carried_from_100_to_130_gives_a_severity_of_30(
    risks: Risks, project: Costed
) -> None:
    with_an_option(project, "100.00")
    risk, own = preparing(risks)
    Lines(own).changed(labelled(own)["Câble"], unit_disbursement="130.00")
    assert risks.risk(risk)["severity"] == "30.00"


@pytest.mark.requirement("WF-RIS-0080-A")
def test_a_task_added_that_pushes_a_line_of_1000_into_the_next_year_counts_30_at_3_percent(
    api: ContractClient, risks: Risks, project: Costed
) -> None:
    # The severity is computed on the dates the engine gives the main structure carrying what the
    # own estimate designates, the tasks downstream included (WF-DEV-0030): the added task, which
    # ends in the next year, precedes the task of the line of 1 000, that its slip puts there.
    set_inflation(api, project.stage, "0.03")
    later = project.tree.made(LATER)
    project.lines.made(later, **material(project.costs, "Matériel", "1000.00"))
    risk, own = preparing(risks)
    # From the last Monday of the year to the second Monday of the next: working days every year.
    end, opening = date(YEAR, 12, 31), date(YEAR + 1, 1, 1)
    start = end - timedelta(days=end.weekday())
    finish = opening + timedelta(days=-opening.weekday() % 7 + 7)
    wait = own.made(
        "Attente",
        task={
            "scheduling_mode": "manual",
            "start": {"date": start.isoformat()},
            "finish": {"date": finish.isoformat()},
        },
    )
    answer = link(own, labelled(own)[LATER], project.stage.manager, wait)
    assert answer.status_code == 200, answer.text
    assert risks.risk(risk)["severity"] == "30.00"


@pytest.mark.requirement("WF-RIS-0080-A")
def test_an_own_estimate_that_only_abandons_a_task_of_100_is_an_opportunity_of_minus_100(
    risks: Risks, project: Costed
) -> None:
    with_an_option(project, "100.00")
    total = Decimal("1100.00")
    risk, own = preparing(risks, "0.3")
    answer = delete(own, labelled(own)[OPTION], project.stage.manager)
    assert answer.status_code == 200, answer.text
    read = risks.risk(risk)
    assert (read["severity"], read["provision_amount"]) == ("-100.00", "0.00")
    # « Un risque de gravité -100 et de même probabilité porte une provision nulle, et non de -30. »
    # The line stays, at nought: the total of the estimate is that of the project without the risk.
    assert read["provision_node_id"] is not None
    assert provision_line(project, read)["reestimated_amount"] == "0.00"
    assert read["state"] == "identified"
    assert (
        sum(
            Decimal(each["estimate_line"]["reestimated_amount"])
            for each in project.tree.items()
            if each["estimate_line"]
        )
        == total
    )
    assert {each["field"]: each["dependencies"] for each in read["computed_fields"]} == {
        "severity": ["own_estimate"],
        "provision_amount": ["severity_and_probability"],
    }


@pytest.mark.requirement("WF-RIS-0080-A")
def test_a_reestimate_in_the_main_structure_changes_neither_severity_nor_provision(
    risks: Risks, project: Costed
) -> None:
    risk, own = preparing(risks)
    added(project, own, "Ajout", "120.00", "80.00")
    before = risks.risk(risk)
    plans = labelled(project.tree)["Plans"]
    project.lines.changed(plans, unit_disbursement="700.00")
    after = risks.risk(risk)
    assert (after["severity"], after["provision_amount"]) == ("200.00", "60.00")
    assert after["provision_amount"] == before["provision_amount"]


# --- The provision, a weighted severity never below nought (WF-RIS-0010) -------------------------


@pytest.mark.requirement("WF-RIS-0010-A")
def test_a_review_weights_the_severity_again_and_the_history_keeps_it_signed(
    risks: Risks, project: Costed
) -> None:
    # The probability is reviewed: the provision follows, to the cent, the severity is the one
    # recorded; the reviews keep the severity each retained, an opportunity's negative.
    risk, own = preparing(risks)
    added(project, own, "Ajout", "120.00", "80.01")
    reviewed = risks.reviewed(risks.risk(risk), probability="0.5")
    assert (reviewed["severity"], reviewed["provision_amount"]) == ("200.01", "100.01")
    with_an_option(project, "100.00")
    other, other_own = preparing(risks)
    answer = delete(other_own, labelled(other_own)["Option"], project.stage.manager)
    assert answer.status_code == 200, answer.text
    opportunity = risks.reviewed(risks.risk(other), probability="0.9")
    assert (opportunity["severity"], opportunity["provision_amount"]) == ("-100.00", "0.00")
    latest = next(iter(risks.reviews(other)))
    assert (latest["severity"], latest["probability"]) == ("-100.00", "0.9")


# --- The matrix, the register: a negative severity (WF-RIS-0040) ---------------------------------


@pytest.fixture
def opportunity(risks: Risks, project: Costed) -> dict[str, Any]:
    """Give an opportunity of 100 at 50 %, beside a risk of 200 at 30 %, in the current revision."""
    with_an_option(project, "100.00")
    _, heavy_own = preparing(risks, "0.3")
    added(project, heavy_own, "Ajout", "200.00")
    light, light_own = preparing(risks, "0.5")
    answer = delete(light_own, labelled(light_own)[OPTION], project.stage.manager)
    assert answer.status_code == 200, answer.text
    return light


def register(risks: Risks, query: str = "") -> list[dict[str, Any]]:
    """Read the items of the register, in its order."""
    answer = risks.api.get(f"{risks.base}/risks{query}", headers=risks.headers)
    assert answer.status_code == 200, answer.text
    items: list[dict[str, Any]] = answer.json()["items"]
    return items


@pytest.mark.requirement("WF-RIS-0040-A")
def test_an_opportunity_is_at_the_lowest_level_of_severity_and_counted_in_its_cell(
    risks: Risks, opportunity: dict[str, Any]
) -> None:
    # « Un risque de gravité négative est présenté comme une opportunité, avec une provision nulle,
    # et figure dans la matrice au plus bas niveau de gravité. »: its share of the base, -100 of
    # 1 100, is under the first bound; its cell is that of its probability, where it is counted.
    body = risks.api.get(f"{risks.base}/risks/matrix", headers=risks.headers).json()
    point = next(each for each in body["points"] if each["severity_amount"] == "-100.00")
    assert point["provision_amount"] == "0.00"
    assert point["severity_ratio"]["is_computable"] is True
    assert Decimal(point["severity_ratio"]["value"]) < 0
    cells = {
        (each["probability_level"], each["severity_level"]): each["count"]
        for each in body["cells"]
        if each["count"]
    }
    assert cells[(THIRD, LOWEST)] == 1
    shown = next(each for each in register(risks) if each["risk_id"] == opportunity["risk_id"])
    assert shown["matrix_cell"]["severity_level"] == LOWEST
    assert shown["matrix_cell"]["zone"] == point["zone"]


@pytest.mark.requirement("WF-RIS-0040-A")
def test_an_opportunity_stays_at_the_lowest_level_whatever_its_probability(
    risks: Risks, opportunity: dict[str, Any]
) -> None:
    reviewed = risks.reviewed(risks.risk(opportunity), probability="0.9")
    cell = reviewed["matrix_cell"]
    assert (cell["probability_level"], cell["severity_level"]) == (FOURTH, LOWEST)


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_register_is_filtered_and_sorted_on_a_negative_severity(
    risks: Risks, opportunity: dict[str, Any]
) -> None:
    ours = opportunity["risk_id"]
    assert [each["risk_id"] for each in register(risks, "?severity_max=-1")] == [ours]
    exactly = register(risks, "?severity_min=-100&severity_max=-100")
    assert [each["risk_id"] for each in exactly] == [ours]
    assert [each["severity"] for each in register(risks, "?severity_min=-100.01")] == [
        "200.00",
        "-100.00",
    ]
    assert [each["severity"] for each in register(risks, "?sort_by=severity")] == [
        "-100.00",
        "200.00",
    ]
    assert [each["severity"] for each in register(risks, "?sort_by=severity&sort_order=desc")] == [
        "200.00",
        "-100.00",
    ]


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_sort_by_provision_ranks_an_opportunity_with_the_null_provisions(
    risks: Risks, opportunity: dict[str, Any]
) -> None:
    items = register(risks, "?sort_by=provision_amount&sort_order=desc")
    assert [each["provision_amount"] for each in items] == ["60.00", "0.00"]
    assert items[-1]["risk_id"] == opportunity["risk_id"]


# --- The severity of a risk that occurred is its cost at occurrence (WF-RIS-0010, #4400) ---------


@pytest.mark.requirement("WF-RIS-0010-A")
def test_an_occurred_risk_is_read_at_its_cost_at_occurrence_in_the_register_and_the_matrix(
    risks: Risks, project: Costed
) -> None:
    # The evaluation records a severity of nought — no own estimate —, the cost at occurrence is
    # 250: every reading of the severity gives the cost, not what the revision records, which the
    # own estimate consumed no longer explains.
    risk = risks.declared("0.3")
    _, other_own = preparing(risks)
    added(project, other_own, "Ajout", "40.00")
    occur(project.stage, risk["risk_id"], project.revision_id, "250.00")
    read = risks.risk(risk)
    assert (read["state"], read["severity"], read["occurrence_cost"]) == (
        "occurred",
        "250.00",
        "250.00",
    )
    assert {each["field"]: each["dependencies"] for each in read["computed_fields"]} == {
        "severity": ["occurrence_estimate"],
        "provision_amount": ["reference_provision"],
        "occurrence_cost": ["occurrence_estimate"],
    }
    assert [each["severity"] for each in register(risks, "?severity_min=250")] == ["250.00"]
    assert [each["severity"] for each in register(risks, "?sort_by=severity&sort_order=desc")] == [
        "250.00",
        "40.00",
    ]
    body = risks.api.get(f"{risks.base}/risks/matrix", headers=risks.headers).json()
    point = next(each for each in body["points"] if each["risk_id"] == risk["risk_id"])
    assert (point["severity_amount"], point["severity_ratio"]["value"]) == ("250.00", "0.25")
    assert read["matrix_cell"]["severity_level"] == FOURTH
    # Another revision, which does not take the own estimate up, reads the same.
    mark(project.stage, project.tree.revision)
    following = risks.revision()
    assert risks.risk(risk, following["revision_id"])["severity"] == "250.00"
    revision = f"?revision_id={following['revision_id']}"
    assert [each["severity"] for each in register(risks, f"{revision}&severity_min=250")] == [
        "250.00"
    ]
    ranked = register(risks, f"{revision}&sort_by=severity&sort_order=desc")
    assert next(each["severity"] for each in ranked) == "250.00"
