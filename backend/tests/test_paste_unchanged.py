# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A cell copied from a grid and pasted back in replacing on the same rows (US-3980, #5750, #5764).

The copy writes what the grid shows; pasted in replacing on the same rows, every cell says what its
node holds already, to the precision the grid shows: the dates of an automatic task, the mode, the
duration and the dates of a summary (#5750), the dates of a manual task that ends within its day
(#5764), the duration « 0 j » of a milestone (#5756). They are left aside, neither refused nor
written, and their row is not refused for them. Changed, they are judged as before; the entry of a
task refuses a computed value sent unchanged too. A column computed for every row is set aside and
named, with headers or without (#5755).
"""

from datetime import date
from typing import TYPE_CHECKING, Any

import paste_support
import pytest
from estimate_support import Lines, costing
from history_support import counter, link
from nodes_support import FRIDAY, faults, instant, refusal, signed_in
from paste_support import applied, planned
from planning_support import DAY

if TYPE_CHECKING:
    from nodes_support import Tree
    from projects_support import Person, Scene
    from realm import TestRealm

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


def half_day(tree: Tree, who: Person) -> tuple[dict[str, Any], dict[str, Any]]:
    """Give a manual task of half a day, from 0 h to 4 h, and the automatic task it precedes."""
    first = tree.made(
        "Préparation",
        who=who,
        task={"scheduling_mode": "manual", "start": instant(DAY, "0"), "finish": instant(DAY, "4")},
    )
    second = tree.made("Montage", who=who)
    answer = link(tree, second, who, first)
    assert answer.status_code == 200, answer.text
    return tree.node(first["node_id"]), tree.node(second["node_id"])


def after_a_half_day(tree: Tree, who: Person) -> dict[str, Any]:
    """Give an automatic task that begins in the middle of its day, after a task of half a day."""
    _, read = half_day(tree, who)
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
def test_a_task_a_row_makes_manual_keeps_the_hours_of_its_dates_pasted_unchanged(
    tree: Tree, who: Person
) -> None:
    # The mode changes and is written; the dates, unchanged to their day, are skipped (#5764): the
    # task becomes manual at the instants it held, not at the start of their days.
    read = after_a_half_day(tree, who)
    plan = planned(tree, read, "label", [copied(read, scheduling_mode="Manuel")], who)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    applied(tree, plan, who)
    after = tree.node(read["node_id"])["task"]
    assert after["scheduling_mode"] == "manual"
    assert (after["start"], after["finish"]) == (read["task"]["start"], read["task"]["finish"])


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_manual_task_that_ends_within_its_day_pasted_back_keeps_its_hours_and_moves_nothing(
    tree: Tree, who: Person
) -> None:
    # « recollées telles quelles en remplaçant sur les mêmes lignes, les lignes copiées ne changent
    # aucune valeur et ne refusent aucune ligne, [...] une tâche manuelle qui finit en cours de
    # journée compris » (#5764): « 0,5 j | 02/11/2026 | 02/11/2026 » says what the task holds.
    first, second = half_day(tree, who)
    rows = [copied(first), copied(second)]
    plan = planned(tree, first, "label", rows, who)
    assert (plan["accepted"], plan["rejected"]) == (0, [])
    renamed = planned(tree, first, "label", [copied(first, label="Préparation du site")], who)
    assert (renamed["accepted"], renamed["rejected"]) == (1, [])
    applied(tree, renamed, who)
    after = tree.node(first["node_id"])["task"]
    assert after["label"] == "Préparation du site"
    held = ("scheduling_mode", "duration", "start", "finish")
    assert {key: after[key] for key in held} == {key: first["task"][key] for key in held}
    assert after["finish"]["hours"] == "4"
    assert tree.node(second["node_id"])["task"]["start"] == second["task"]["start"]


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_duration_of_a_milestone_pasted_back_unchanged_is_skipped_another_refused(
    tree: Tree, who: Person
) -> None:
    # « un jalon [...] compris » (#5756): « 0 j » says what the milestone holds; another duration
    # is refused as the entry of a milestone refuses it.
    milestone = tree.made("Livraison", who=who, task={"duration": {"value": "0", "unit": "d"}})
    read = tree.node(milestone["node_id"])
    assert copied(read)[3] == "0 j"
    plan = planned(tree, read, "label", [copied(read, label="Livraison finale")], who)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    applied(tree, plan, who)
    after = tree.node(read["node_id"])["task"]
    assert (after["label"], after["is_milestone"]) == ("Livraison finale", True)
    plan = planned(tree, read, "label", [copied(read, duration="2 j")], who)
    assert [(each["column"], each["code"]) for each in plan["rejected"]] == [
        ("duration", "FIELD_NOT_ACCEPTED")
    ]


# The columns the planning shows when the user shows the three computed for every row, in French.
SHOWN = [
    ("label", "Nom"),
    ("scheduling_mode", "Mode"),
    ("duration", "Durée"),
    ("start", "Début"),
    ("finish", "Fin"),
    ("physical_progress", "Avancement physique"),
    ("total_float", "Marge totale"),
    ("is_critical", "Critique"),
]
COMPUTED_SHOWN = {"physical_progress": "0%", "total_float": "0 j", "is_critical": "Oui"}


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_rows_copied_with_the_columns_computed_for_every_row_and_headers_change_nothing(
    tree: Tree, who: Person
) -> None:
    # « les colonnes calculées sont ignorées et nommées » (#5755): with its headers, the block sets
    # aside the physical progress, the total float and the critical path, refusing no row.
    pair = half_day(tree, who)
    first, second = pair
    shown = [{"column": column, "header": header} for column, header in SHOWN]
    rows = [
        [header for _, header in SHOWN],
        *([*copied(each)[:1], *copied(each)[2:], *COMPUTED_SHOWN.values()] for each in pair),
    ]
    plan = planned(tree, first, "label", rows, who, shown_columns=shown)
    assert (plan["headers"], plan["accepted"], plan["rejected"]) == (True, 0, [])
    assert [(each["column"], each.get("ignored")) for each in plan["columns"][5:]] == [
        (column, "computed") for column in COMPUTED_SHOWN
    ]
    assert tree.node(first["node_id"]) == first
    assert tree.node(second["node_id"]) == second


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_computed_cell_copied_alone_without_headers_is_set_aside_and_named(
    tree: Tree, who: Person
) -> None:
    # A cell copied alone by Ctrl+C, without its header, or a block of a spreadsheet: the column
    # computed for every row is set aside and named as with headers, refusing no row (#5755).
    _, read = half_day(tree, who)
    shown = [{"column": column, "header": header} for column, header in SHOWN]
    alone = planned(tree, read, "total_float", [["0 j"]], who, shown_columns=shown)
    assert (alone["headers"], alone["accepted"], alone["rejected"]) == (False, 0, [])
    assert alone["columns"] == [{"column": "total_float", "ignored": "computed"}]
    rows = [[*copied(read)[2:], *COMPUTED_SHOWN.values()]]
    block = planned(tree, read, "scheduling_mode", rows, who, shown_columns=shown)
    assert (block["accepted"], block["rejected"]) == (0, [])
    assert [each.get("ignored") for each in block["columns"]] == [None] * 4 + ["computed"] * 3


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


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_whoever_writes_the_estimate_alone_pastes_back_rows_of_which_only_estimate_cells_change(
    tree: Tree, stage: Scene, realm: TestRealm
) -> None:
    # #5819: the permission of a block is read on the cells that remain after the unchanged ones: a
    # task row pasted back as it is writes no column of a task's own, so it asks no planning.write;
    # a line of the estimate changes by the estimate's own permission. A task cell that changes
    # still asks it.
    reads = ("planning.read", "estimate.read", "remaining.read")
    estimating = signed_in(stage, realm, permissions=(*reads, "estimate.write"))
    task = tree.made("Étude")
    costs = costing(stage.database)
    held = {"quantity": "1", "cost_category_id": str(costs.material), "unit_disbursement": "10.00"}
    line = Lines(tree).made(task, label="Câble", **held)["nodes"][0]
    shown = {"shown_columns": [{"column": "label", "header": "Libellé"}], "grid": "estimate"}
    plan = planned(tree, task, "label", [["Étude"], ["Câble tiré"]], estimating, **shown)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    applied(tree, plan, estimating)
    assert tree.node(line["node_id"])["estimate_line"]["label"] == "Câble tiré"
    renamed = paste_support.preview(tree, task, "label", [["Étude 2"]], estimating, **shown)
    assert refusal(renamed) == (403, "PERMISSION_MISSING", {"missing_permission": "planning.write"})
