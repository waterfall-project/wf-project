# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A cell copied from a grid and pasted back, on a column computed for its row (US-3980, #5750).

The copy writes what the grid shows; pasted in replacing on the same rows, the cells of the dates of
an automatic task, of the mode, the duration and the dates of a summary say what the nodes hold
already: they are left aside, neither refused nor written, and their row is not refused for them.
Changed, they are refused with their motive as before; the entry of a task refuses a computed value
sent unchanged too, and an insertion is as it was.
"""

from datetime import date
from typing import TYPE_CHECKING, Any

import paste_support
import pytest
from history_support import counter, link
from nodes_support import FRIDAY, faults, instant
from paste_support import applied, planned
from planning_support import DAY

if TYPE_CHECKING:
    from nodes_support import Tree
    from projects_support import Person

stage, tree, who = paste_support.stage, paste_support.tree, paste_support.who

# The columns of the facet of a task up to its dates, as a grid in French shows them.
COPIED = ["label", "description", "scheduling_mode", "duration", "start", "finish"]
MODES = {"automatic": "Automatique", "manual": "Manuel"}


def short(day: date | str) -> str:
    """Give a day in the short form of the grid: ``02/11/2026``."""
    return date.fromisoformat(str(day)).strftime("%d/%m/%Y")


def copied(read: dict[str, Any], **changes: str) -> list[str]:
    """Give the row a copy writes of a task, its cells as the grid shows them, some changed."""
    task = read["task"]
    shown = {
        "label": task["label"],
        "description": "",
        "scheduling_mode": MODES[task["scheduling_mode"]],
        "duration": f"{task['duration']['value'].replace('.', ',')} j",
        "start": short(task["start"]["date"]),
        "finish": short(task["finish"]["date"]),
        **changes,
    }
    return [shown[column] for column in COPIED]


def after_a_half_day(tree: Tree, who: Person) -> dict[str, Any]:
    """Give an automatic task that begins in the middle of its day, after a task of half a day."""
    first = tree.made(
        "Préparation",
        who=who,
        task={"scheduling_mode": "manual", "start": instant(DAY, "0"), "finish": instant(DAY, "4")},
    )
    second = tree.made("Montage", who=who)
    answer = link(tree, second, who, first)
    assert answer.status_code == 200, answer.text
    read = tree.node(second["node_id"])
    assert read["task"]["start"]["hours"] != "0"
    return read


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_dates_of_an_automatic_task_pasted_unchanged_are_skipped_not_refused(
    tree: Tree, who: Person
) -> None:
    # « recollées telles quelles en remplaçant sur les mêmes lignes, les lignes copiées ne changent
    # aucune valeur et ne refusent aucune ligne » : the text holds the day, the node an instant.
    read = after_a_half_day(tree, who)
    plan = planned(tree, read, "label", [copied(read, label="Montage final")], who)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    applied(tree, plan, who)
    after = tree.node(read["node_id"])["task"]
    assert after["label"] == "Montage final"
    assert {key: after[key] for key in ("start", "finish", "duration")} == {
        key: read["task"][key] for key in ("start", "finish", "duration")
    }


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_of_cells_all_unchanged_writes_nothing(tree: Tree, who: Person) -> None:
    read = after_a_half_day(tree, who)
    plan = planned(tree, read, "start", [copied(read)[4:]], who)
    # The row writes nothing: neither counted as accepted nor refused (the plan still carries it).
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (0, 0, [])
    before = counter(tree)
    body = applied(tree, plan, who)
    assert (body["nodes"], counter(tree)) == ([], before)
    assert tree.node(read["node_id"]) == read


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_date_of_an_automatic_task_pasted_changed_is_refused_the_other_skipped(
    tree: Tree, who: Person
) -> None:
    read = after_a_half_day(tree, who)
    plan = planned(tree, read, "label", [copied(read, finish=short(FRIDAY))], who)
    assert plan["accepted"] == 0
    assert [(each["row"], each["column"], each["code"]) for each in plan["rejected"]] == [
        (0, "finish", "COMPUTED_VALUE")
    ]


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_dates_of_a_task_that_a_row_makes_manual_are_written_not_skipped(
    tree: Tree, who: Person
) -> None:
    read = after_a_half_day(tree, who)
    plan = planned(tree, read, "label", [copied(read, scheduling_mode="Manuel")], who)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    applied(tree, plan, who)
    assert tree.node(read["node_id"])["task"]["scheduling_mode"] == "manual"


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_mode_the_duration_and_the_dates_of_a_summary_pasted_unchanged_are_skipped(
    tree: Tree, who: Person
) -> None:
    summary = tree.made("Poste de commande", who=who)
    tree.made("Câblage", who=who, parent_id=summary["node_id"])
    tree.made(
        "Essais",
        who=who,
        parent_id=summary["node_id"],
        task={"duration": {"value": "2", "unit": "d"}},
    )
    read = tree.node(summary["node_id"])
    plan = planned(tree, read, "label", [copied(read, label="Poste")], who)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    applied(tree, plan, who)
    after = tree.node(summary["node_id"])["task"]
    assert after["label"] == "Poste"
    held = ("scheduling_mode", "duration", "start", "finish")
    assert {key: after[key] for key in held} == {key: read["task"][key] for key in held}


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_cells_of_a_summary_pasted_changed_are_refused_with_their_motive(
    tree: Tree, who: Person
) -> None:
    summary = tree.made("Poste de commande", who=who)
    child = tree.made("Câblage", who=who, parent_id=summary["node_id"])
    read = tree.node(summary["node_id"])
    row = copied(read, scheduling_mode="Manuel", duration="3,5 j", start=short(FRIDAY))
    plan = planned(tree, read, "label", [row], who)
    assert plan["accepted"] == 0
    assert [(each["column"], each["code"]) for each in plan["rejected"]] == [
        ("scheduling_mode", "COMPUTED_VALUE"),
        ("duration", "COMPUTED_VALUE"),
        ("start", "SUMMARY_TASK_DERIVED"),
    ]
    assert plan["rejected"][2]["params"] == {"subordinate_node_ids": [child["node_id"]]}


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_finish_of_a_summary_pasted_changed_alone_is_refused_with_its_motive(
    tree: Tree, who: Person
) -> None:
    summary = tree.made("Poste de commande", who=who)
    child = tree.made("Câblage", who=who, parent_id=summary["node_id"])
    read = tree.node(summary["node_id"])
    plan = planned(tree, read, "label", [copied(read, finish=short(FRIDAY))], who)
    assert plan["accepted"] == 0
    assert [(each["column"], each["code"]) for each in plan["rejected"]] == [
        ("finish", "SUMMARY_TASK_DERIVED")
    ]
    assert plan["rejected"][0]["params"] == {"subordinate_node_ids": [child["node_id"]]}


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_summary_copied_from_a_grid_in_english_is_skipped_unchanged_refused_changed(
    tree: Tree, who: Person
) -> None:
    summary = tree.made("Control room", who=who)
    tree.made("Wiring", who=who, parent_id=summary["node_id"])
    tree.made(
        "Tests",
        who=who,
        parent_id=summary["node_id"],
        task={"duration": {"value": "2", "unit": "d"}},
    )
    read = tree.node(summary["node_id"])
    task = read["task"]
    start = short(task["start"]["date"])
    english = ["Automatic", f"{task['duration']['value']} d", start]
    plan = planned(tree, read, "scheduling_mode", [english], who, language="en")
    assert (plan["accepted"], plan["rejected"]) == (0, [])
    plan = planned(tree, read, "scheduling_mode", [["Automatic", "9 d", start]], who, language="en")
    assert [(each["column"], each["code"]) for each in plan["rejected"]] == [
        ("duration", "COMPUTED_VALUE")
    ]
    friday = short(FRIDAY)
    moved = [[*english[:2], friday]]
    plan = planned(tree, read, "scheduling_mode", moved, who, language="en")
    assert [(each["column"], each["code"]) for each in plan["rejected"]] == [
        ("start", "SUMMARY_TASK_DERIVED")
    ]


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-PLA-0040-A")
def test_the_entry_of_a_task_still_refuses_a_computed_value_sent_unchanged(
    tree: Tree, who: Person
) -> None:
    # Only the paste leaves a value unchanged aside: the writes of an entry refuse it (#5750).
    summary = tree.made("Poste de commande", who=who)
    child = tree.made("Câblage", who=who, parent_id=summary["node_id"])
    read = tree.node(summary["node_id"])
    held = read["task"]
    answer = tree.change(
        read,
        scheduling_mode=held["scheduling_mode"],
        duration=held["duration"],
        start={"date": held["start"]["date"]},
    )
    assert faults(answer) == [
        ("/scheduling_mode", "COMPUTED_VALUE", {}),
        ("/duration", "COMPUTED_VALUE", {}),
        ("/start", "SUMMARY_TASK_DERIVED", {"subordinate_node_ids": [child["node_id"]]}),
    ]
    leaf = after_a_half_day(tree, who)
    answer = tree.change(leaf, start={"date": leaf["task"]["start"]["date"]})
    assert faults(answer) == [("/start", "COMPUTED_VALUE", {})]
