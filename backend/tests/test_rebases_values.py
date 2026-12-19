# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The two values of what an update keeps (``ImportDifference.values``; US-4980/L1, #6462).

A ``kept`` difference that names fields says each by the value the differential keeps and by that
of the main structure, in the shape of a node (``ComparedNodeBase``): a task by the names of its
facet, a line by those of its own, the parent by the node of its task in the structure read, a link
by its predecessor there. A ``kept`` without a field, and any other difference, says nothing of the
kind. The values are those the grids read of the two structures. Every answer is checked against
the contract (``ContractClient``).
"""

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

import pytest
from amendments_support import (
    MAIN_REESTIMATED,
    OWN_RENAMED,
    OutOfDate,
    deleted,
    node_labelled,
    on,
    opened_amendment,
    out_of_date,
)
from estimate_support import Costing, Lines, add_role, costing
from projects_support import Scene
from projects_support import scene as make_scene
from rebases_support import lagged, moved_under, read_report, rebased
from risks_support import MAKING, STUDY, Costed, costed

from waterfall.api.contract.models import ImportDifference

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

WEEK = (8, 8, 8, 8, 8, 0, 0)
COUPLED = ["resource_role", "hours", "unit_disbursement"]


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed(api, stage, costs)


def kept(api: ContractClient, late: OutOfDate) -> list[dict[str, Any]]:
    """Read the kept differences of an update's report, each a contract difference."""
    found = read_report(api, late)["differences"]
    for each in found:
        assert (ImportDifference.model_validate(each).values is None) == ("values" not in each)
    return [each for each in found if each["change"] == "kept"]


def kept_named(found: list[dict[str, Any]], label: str) -> dict[str, Any]:
    """Give the kept difference that bears a label, which must be one."""
    named = [each for each in found if each["label"] == label]
    assert len(named) == 1, label
    return named[0]


def manual(api: ContractClient, project: Costed) -> tuple[OutOfDate, dict[str, Any]]:
    """Give a differential out of date whose task Réalisation is in manual mode in both structures.

    ``date`` the finish the two had before.
    """
    main = project.tree
    task = node_labelled(main, MAKING)["task"]
    main.changed(
        node_labelled(main, MAKING),
        scheduling_mode="manual",
        start=task["start"],
        finish=task["finish"],
    )
    structure_id = opened_amendment(api, project)
    return OutOfDate(project, structure_id, on(main, structure_id)), task["finish"]


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_a_label_both_change_is_said_by_the_label_of_the_branch_and_that_of_the_project(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] « chaque valeur gardée est dite par ses deux valeurs, celle de la branche et celle
    # du projet »: the label of a task both rename keeps the differential's, and the report says
    # the two, each as the grid of its structure reads it.
    late = out_of_date(api, project)
    main = project.tree
    main.changed(node_labelled(main, OWN_RENAMED[0]), label="Formation interne")
    held = kept_named(kept(api, late), OWN_RENAMED[1])
    assert held["fields"] == ["label"]
    assert held["values"] == {
        "branch": {"task": {"label": OWN_RENAMED[1]}},
        "project": {"task": {"label": "Formation interne"}},
    }
    # The update is done as the report says: the branch's label is kept.
    assert rebased(api, late).status_code == 200
    assert node_labelled(late.amendment, OWN_RENAMED[1])["task"]["label"] == OWN_RENAMED[1]


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_the_dates_both_move_of_a_manual_task_are_said_by_the_two_instants(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] The finish of a task in manual mode that both move, a week apart: the values are
    # instants, a date and its hours, and the duration the move changes goes with it.
    late, finish = manual(api, project)
    own, main = late.amendment, project.tree
    one = date.fromisoformat(finish["date"]) + timedelta(days=7)
    two = date.fromisoformat(finish["date"]) + timedelta(days=14)
    own.changed(node_labelled(own, MAKING), finish={**finish, "date": one.isoformat()})
    main.changed(node_labelled(main, MAKING), finish={**finish, "date": two.isoformat()})
    held = kept_named(kept(api, late), MAKING)
    assert "finish" in held["fields"]
    values = held["values"]
    own_task, main_task = node_labelled(own, MAKING)["task"], node_labelled(main, MAKING)["task"]
    assert values["branch"]["task"]["finish"] == own_task["finish"]
    assert values["project"]["task"]["finish"] == main_task["finish"]
    assert values["branch"]["task"]["finish"]["date"] == one.isoformat()
    assert values["project"]["task"]["finish"]["date"] == two.isoformat()
    for name in held["fields"]:
        assert values["branch"]["task"][name] == own_task[name]
        assert values["project"]["task"][name] == main_task[name]


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_a_duration_both_change_is_said_by_its_value_and_its_unit(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] The duration of a task both change: the values say each as a quantity and its unit.
    main = project.tree
    structure_id = opened_amendment(api, project)
    own = on(main, structure_id)
    own.changed(node_labelled(own, MAKING), duration={"value": "4", "unit": "d"})
    main.changed(node_labelled(main, MAKING), duration={"value": "6", "unit": "d"})
    held = kept_named(kept(api, OutOfDate(project, structure_id, own)), MAKING)
    assert held["fields"] == ["duration"]
    assert held["values"] == {
        "branch": {"task": {"duration": {"value": "4", "unit": "d"}}},
        "project": {"task": {"duration": {"value": "6", "unit": "d"}}},
    }


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_the_coupled_columns_of_a_line_are_said_together_by_their_two_values(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] The unit disbursement of a line of material both change: the three coupled columns
    # are kept and named, and each is said by the branch's and by the project's, the amounts to the
    # cent, the role and the hours null for a line of material.
    late = out_of_date(api, project)
    Lines(late.amendment).changed(
        node_labelled(late.amendment, MAIN_REESTIMATED[0]), unit_disbursement="300"
    )
    held = kept_named(kept(api, late), MAIN_REESTIMATED[0])
    assert held["fields"] == COUPLED
    assert held["values"] == {
        "branch": {
            "estimate_line": {
                "resource_role_id": None,
                "hours": None,
                "unit_disbursement": "300.00",
            }
        },
        "project": {
            "estimate_line": {
                "resource_role_id": None,
                "hours": None,
                "unit_disbursement": MAIN_REESTIMATED[1],
            }
        },
    }


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_the_role_and_the_hours_of_a_labour_line_are_said_by_their_two_values(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] The hours of a labour line both change: the role by its identifier, the hours as
    # decimals without a trailing zero, no disbursement on either side.
    role = add_role(project.stage.database, "SOUD", WEEK)
    line = {"label": "Ligne liée", "quantity": "1", "resource_role_id": str(role), "hours": "4"}
    Lines(project.tree).made(node_labelled(project.tree, STUDY), **line)
    late = out_of_date(api, project)
    Lines(late.amendment).changed(node_labelled(late.amendment, "Ligne liée"), hours="6.50")
    Lines(project.tree).changed(node_labelled(project.tree, "Ligne liée"), hours="8")
    held = kept_named(kept(api, late), "Ligne liée")
    assert held["fields"] == COUPLED
    shared = {"resource_role_id": str(role), "unit_disbursement": None}
    assert held["values"] == {
        "branch": {"estimate_line": {**shared, "hours": "6.5"}},
        "project": {"estimate_line": {**shared, "hours": "8"}},
    }


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_a_parent_the_move_of_the_main_would_loop_is_said_by_the_nodes_of_each_structure(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] The differential moves Formation under Réalisation, the main structure Réalisation
    # under Formation: Réalisation keeps its parent, the first level, against the project's, which
    # is Formation — each parent named by its node in its own structure.
    late = out_of_date(api, project)
    own, main = late.amendment, project.tree
    moved_under(own, OWN_RENAMED[1], MAKING)
    moved_under(main, MAKING, OWN_RENAMED[0])
    held = kept_named(kept(api, late), MAKING)
    assert held["fields"] == ["parent"]
    assert held["values"] == {
        "branch": {"parent_id": None},
        "project": {"parent_id": node_labelled(main, OWN_RENAMED[0])["node_id"]},
    }


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_a_task_moved_under_a_task_that_leaves_is_said_by_its_parent_in_each_structure(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] The differential moves Réalisation under Montage, which the main structure then
    # deletes: the update keeps the move, under the nearest ancestor that remains, and says the
    # branch's parent — Montage, in the differential — and the project's, the first level.
    main = project.tree
    main.made("Montage", parent_id=node_labelled(main, STUDY)["node_id"])
    structure_id = opened_amendment(api, project)
    own = on(main, structure_id)
    moved_under(own, MAKING, "Montage")
    deleted(main, "Montage", project.stage.manager)
    held = kept_named(kept(api, OutOfDate(project, structure_id, own)), MAKING)
    assert held["fields"] == ["parent"]
    assert held["values"] == {
        "branch": {"parent_id": node_labelled(own, "Montage")["node_id"]},
        "project": {"parent_id": None},
    }


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_a_line_moved_under_a_task_that_leaves_is_said_by_its_task_in_each_structure(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] The differential attaches the line Fabrication to Montage, which the main structure
    # deletes: the parent of the line is its task, Montage in the differential, Réalisation in the
    # main structure.
    main = project.tree
    main.made("Montage", parent_id=node_labelled(main, STUDY)["node_id"])
    structure_id = opened_amendment(api, project)
    own = on(main, structure_id)
    moved_under(own, "Fabrication", "Montage")
    deleted(main, "Montage", project.stage.manager)
    held = kept_named(kept(api, OutOfDate(project, structure_id, own)), "Fabrication")
    assert held["fields"] == ["parent"]
    assert held["values"] == {
        "branch": {"parent_id": node_labelled(own, "Montage")["node_id"]},
        "project": {"parent_id": node_labelled(main, MAKING)["node_id"]},
    }


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_a_link_both_change_is_said_by_its_predecessor_its_type_and_its_lag_in_each_structure(
    api: ContractClient, project: Costed
) -> None:
    # [US-4980] The lag of the link from Étude to Réalisation both change: the values say the link
    # by its predecessor — its node, its row in the structure read, its type and its lag.
    main = project.tree
    lagged(main, MAKING, {STUDY: "0"})
    structure_id = opened_amendment(api, project)
    own = on(main, structure_id)
    lagged(own, MAKING, {STUDY: "2"}, "start_to_start")
    lagged(main, MAKING, {STUDY: "3"})
    held = kept_named(kept(api, OutOfDate(project, structure_id, own)), MAKING)
    assert held["fields"] == ["predecessors"]
    assert held["predecessor_label"] == STUDY

    def link(tree: Any, kind: str, lag: str) -> dict[str, Any]:
        """Say the link as one structure holds it."""
        study = node_labelled(tree, STUDY)
        return {
            "predecessors": [
                {
                    "predecessor_node_id": study["node_id"],
                    "predecessor_row_number": study["row_number"],
                    "link_type": kind,
                    "lag": {"value": lag, "unit": "d"},
                }
            ]
        }

    assert held["values"] == {
        "branch": link(own, "start_to_start", "2"),
        "project": link(main, "finish_to_start", "3"),
    }


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_a_kept_without_a_field_says_no_values(api: ContractClient, project: Costed) -> None:
    # [US-4980] « Nul ou absent pour toute autre différence, un kept sans champ compris »: a task
    # the differential renames and the main structure removes stays, kept without a field, and so
    # does a link the differential retypes and the main structure removes.
    main = project.tree
    main.made("Essais")
    main.made("Recette")
    lagged(main, "Essais", {MAKING: "0"})
    structure_id = opened_amendment(api, project)
    own = on(main, structure_id)
    own.changed(node_labelled(own, "Recette"), label="Recette reprise")
    lagged(own, "Essais", {MAKING: "0"}, "start_to_start")
    deleted(main, "Recette", project.stage.manager)
    lagged(main, "Essais", {})
    found = kept(api, OutOfDate(project, structure_id, own))
    assert sorted(each["label"] for each in found) == ["Essais", "Recette reprise"]
    assert all(each["fields"] == [] and "values" not in each for each in found)


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4980")
def test_a_difference_that_is_not_kept_says_no_values(api: ContractClient, project: Costed) -> None:
    # [US-4980] An added, updated or removed difference says no values; the kept ones of the same
    # report do.
    late = out_of_date(api, project)
    main = project.tree
    main.changed(node_labelled(main, OWN_RENAMED[0]), label="Formation interne")
    found = read_report(api, late)["differences"]
    assert {each["change"] for each in found} == {"added", "updated", "removed", "kept"}
    for each in found:
        assert ("values" in each) == (each["change"] == "kept" and each["fields"] != [])
