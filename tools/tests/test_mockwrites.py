# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the answers of the writes of the grids, generated from what each write changes.

They try the simplifications of the fake back against the figures of the witness, not the Vérif
of a requirement: none cites one (WF-QUA-0010, « un test qui ne couvre aucune exigence »).
"""

import json
from decimal import Decimal
from typing import Any, cast

import pytest

from wftools import (
    REPOSITORY,
    mockcore,
    mockdata,
    mockdating,
    mockids,
    mockstructure,
    mocktext,
    mockwitness,
    mockwrites,
)
from wftools.mockids import universe
from wftools.mockwitness import CABLE_FITTER, CORE, FIRST_WRITE

type Node = dict[str, Any]

STUDIES, REVIEW, ACCEPTANCE, DESIGN_FILE = 521, 524, 525, 526
VOLUME_WRITES = {
    "estimate_line_entered.json",
    "paste_applied.json",
    "paste_applied_partial.json",
    "paste_applied_rejudged.json",
    "paste_applied_creating.json",
}
NOT_STARTED = {"progress": "not_started"}
"""The facts of a task created: not started, neither started on nor completed on a day."""
CONTROL_STATION, WIRING, LABOUR, BLOCKS, MILESTONE = 551, 552, 553, 554, 556
INSTALLATION, MOUNTING, ON_SITE, TESTS, COMMISSIONING, COMMISSIONING_LINE = (
    561,
    562,
    563,
    564,
    565,
    566,
)


def _json(value: Any) -> Any:
    """Read a value back from the text the generator writes."""
    return json.loads(json.dumps(value))


@pytest.fixture(scope="module")
def whole() -> dict[str, Any]:
    """Read the whole structure today, the core first, as an unfiltered reading gives it."""
    return cast("dict[str, Any]", _json(mockcore.whole(mockcore.current())))


@pytest.fixture(scope="module")
def answer() -> dict[str, Any]:
    """Make the structure of a thousand tasks once, as the JSON the fake back serves."""
    return cast("dict[str, Any]", _json(mockcore.whole(mockcore.current())))


@pytest.fixture(scope="module")
def items(answer: dict[str, Any]) -> list[Node]:
    return cast("list[Node]", answer["items"])


def by_id(items: list[Node]) -> dict[str, Node]:
    return {node["node_id"]: node for node in items}


def numbered(nodes: list[Node]) -> dict[int, Node]:
    """Return the nodes of the core an answer gives, by the number of their identifier."""
    return {
        int(node["node_id"][-3:]): node
        for node in nodes
        if node["node_id"].startswith(mockids.PREFIX + "0000")
    }


def facet(node: Node) -> Node:
    return cast("Node", node[node["kind"]])


def write(name: str) -> dict[str, Any]:
    """Return the answer of a write of the core, read back from the text the generator writes."""
    return cast("dict[str, Any]", _json(getattr(mockwrites, name)()))


def money(value: str) -> Decimal:
    return Decimal(value)


def test_a_duration_lengthened_pushes_a_successor_into_the_next_year(
    answer: dict[str, Any], items: list[Node]
) -> None:
    # What updateTaskFacet answers (task_lengthened.json): the task written, its successor moved
    # into 2027 and its lines corrected anew, the summaries above and the totals summed again
    # from the same lines, the amounts at the year of reference unchanged (WF-DEV-0040).
    written = cast("dict[str, Any]", json.loads(json.dumps(mockwrites.task_lengthened())))
    before = by_id(items)
    [task] = written["nodes"]
    old = before[task["node_id"]]["task"]
    assert task["task"]["label"] == mockwrites.LENGTHENED
    assert int(task["task"]["duration"]["value"]) == (
        int(old["duration"]["value"]) + mockwrites.LENGTHENED_BY
    )
    assert task["task"]["finish"]["date"] == "2026-12-31"
    assert task["lock_version"] == 2
    moved = {entry["node_id"]: entry for entry in written["rescheduled"]}
    later = [
        entry
        for node_id, entry in moved.items()
        if entry["start"] != before[node_id]["task"]["start"]
    ]
    # Its successor in the chain moves into 2027, and what follows it in the chain after it.
    successor = later[0]
    assert before[successor["node_id"]]["task"]["start"]["date"] == "2026-12-28"
    assert successor["start"]["date"] == "2027-01-01"
    assert all(entry["start"]["date"] >= "2027" for entry in later)
    # Within the float: the tasks before it in the chain keep their dates, their float alone
    # shrinks, and no milestone moves.
    for node_id, entry in moved.items():
        assert not before[node_id]["task"]["is_milestone"]
        if entry not in later:
            assert entry["finish"] == before[node_id]["task"]["finish"]
            assert int(entry["total_float"]["value"]) < int(
                before[node_id]["task"]["total_float"]["value"]
            )
    # The lines of the successor, consumed in 2027, and the successor itself, which sums them.
    lines_of = [node for node in items if node["parent_id"] == successor["node_id"]]
    amounts = {entry["node_id"]: entry for entry in written["reinflated"]}
    assert list(amounts) == [successor["node_id"], *(node["node_id"] for node in lines_of)]
    delta = Decimal(0)
    for node in lines_of:
        line = node["estimate_line"]
        entry = amounts[node["node_id"]]
        assert entry["consumption_year"] == 2027
        assert Decimal(entry["reestimated_amount"]) == mockstructure.inflated(
            Decimal(line["base_amount"]), 2027
        )
        # The budget stays projected on the year the reference consumed the line (WF-DEV-0020).
        assert entry["budgeted_amount"] == line["budgeted_amount"]
        delta += Decimal(entry["reestimated_amount"]) - Decimal(line["reestimated_amount"])
    total = sum(Decimal(amounts[node["node_id"]]["reestimated_amount"]) for node in lines_of)
    assert amounts[successor["node_id"]]["consumption_year"] is None
    assert Decimal(amounts[successor["node_id"]]["reestimated_amount"]) == total
    # The summaries above, whole, and the totals: the re-estimated amounts move by the same delta.
    assert [node["task"]["is_summary"] for node in written["ancestors"]] == [True, True]
    for node in written["ancestors"]:
        was = before[node["node_id"]]["task"]
        assert Decimal(node["task"]["reestimated_amount"]) == (
            Decimal(was["reestimated_amount"]) + delta
        )
        assert node["task"]["base_amount"] == was["base_amount"]
    totals = answer["totals"]
    assert Decimal(written["totals"]["reestimated_amount"]) == (
        Decimal(totals["reestimated_amount"]) + delta
    )
    assert written["totals"]["base_amount"] == totals["base_amount"]


def test_a_write_of_the_core_answers_the_node_written_its_summaries_and_the_whole_totals(
    whole: dict[str, Any],
) -> None:
    # The label of the wiring renamed: the task, one version further; its summary, as the
    # readings give it — its order item named by the generator, not by hand (WF-PLA-0130) —;
    # nothing redated nor moved in time; the totals of the whole structure, unchanged.
    renamed = write("task_renamed")
    read = by_id(whole["items"])
    [task] = renamed["nodes"]
    assert (task["node_id"], task["lock_version"]) == (universe(WIRING), 2)
    assert task["task"]["label"] == mockwrites.RENAMED
    assert {
        **task,
        "lock_version": 1,
        "task": {**task["task"], "label": "Câblage des armoires"},
    } == (read[universe(WIRING)])
    [summary] = renamed["ancestors"]
    assert summary == read[universe(CONTROL_STATION)]
    assert summary["task"]["work_package_id"] == mockwitness.FIRST_LOT.identifier
    assert summary["task"]["work_breakdown_label"] == mockwitness.FIRST_LOT.label
    assert (renamed["rescheduled"], renamed["reinflated"]) == ([], [])
    assert renamed["totals"] == whole["totals"]
    assert renamed["totals"]["task_count"] == 1_000
    assert renamed["structure_lock_version"] == FIRST_WRITE
    # The same summary, rendered by every write of the wiring, is the reading's node, recalculated.
    estimate = numbered(mockwitness.fixture("nodes_estimate")["items"])
    assert estimate[CONTROL_STATION] == summary


def test_hours_entered_reestimate_a_line_and_leave_its_budget(whole: dict[str, Any]) -> None:
    # 12.5 hours become 14: the re-estimate follows the quantities, 14 x 80; the budget is the
    # reference's (WF-DEV-0020); the task and the summary above follow, and the totals.
    updated = write("estimate_line_updated")
    [line] = updated["nodes"]
    assert line["estimate_line"]["hours"] == "14"
    assert line["estimate_line"]["base_amount"] == "1120.00"
    assert line["estimate_line"]["reestimated_amount"] == "1120.00"
    assert line["estimate_line"]["budgeted_amount"] == "1000.00"
    read = numbered(whole["items"])
    above = numbered(updated["ancestors"])
    assert sorted(above) == [CONTROL_STATION, WIRING]
    for number, node in above.items():
        was = read[number]["task"]
        assert money(node["task"]["base_amount"]) == money(was["base_amount"]) + 120
        assert node["task"]["budgeted_amount"] == was["budgeted_amount"]
    totals = updated["totals"]
    assert money(totals["reestimated_amount"]) == money(whole["totals"]["reestimated_amount"]) + 120
    assert totals["budgeted_amount"] == whole["totals"]["budgeted_amount"]
    assert money(totals["hours"]) == money(whole["totals"]["hours"]) + Decimal("1.5")


def test_a_line_deleted_leaves_its_ancestors_and_the_totals_to_render(
    whole: dict[str, Any],
) -> None:
    deleted = write("node_deleted")
    assert deleted["nodes"] == []
    above = numbered(deleted["ancestors"])
    assert sorted(above) == [CONTROL_STATION, WIRING]
    assert above[WIRING]["task"]["base_amount"] == "501000.00"
    assert above[CONTROL_STATION]["task"]["base_amount"] == "501200.00"
    totals = deleted["totals"]
    assert totals["estimate_line_count"] == whole["totals"]["estimate_line_count"] - 1
    assert money(totals["base_amount"]) == money(whole["totals"]["base_amount"]) - money("1234.56")
    assert (deleted["rescheduled"], deleted["reinflated"]) == ([], [])


def test_a_link_set_on_a_task_not_started_redates_what_follows_and_nothing_past(
    whole: dict[str, Any],
) -> None:
    # The mounting on site, not started, two days after the factory acceptance: it and the
    # commissioning move, the commissioning still starts in 2026, within the float the
    # commissioning of the control station leaves them: nothing else moves,
    # the end of the structure is where it was (#376); the acceptance stays on 30 June (C13).
    linked = write("predecessor_set")
    [mounting] = linked["nodes"]
    assert mounting["predecessors"] == [
        {
            "predecessor_node_id": universe(MILESTONE),
            "predecessor_row_number": 13,
            "link_type": "finish_to_start",
            "lag": {"value": "2", "unit": "d"},
        }
    ]
    assert (mounting["task"]["start"]["date"], mounting["task"]["finish"]["date"]) == (
        "2026-07-03",
        "2026-12-22",
    )
    assert [entry["node_id"] for entry in linked["rescheduled"]] == [universe(COMMISSIONING)]
    [moved] = linked["rescheduled"]
    assert moved["start"]["date"] == "2026-12-23"
    # It crosses the turn of the year otherwise, so that its amounts, spread over the two years by
    # the hours worked in each (WF-DEV-0040), change, and the total re-estimate with them, by the
    # very difference of the two nodes of the commissioning alone.
    read = numbered(whole["items"])
    assert [entry["node_id"] for entry in linked["reinflated"]] == [
        universe(COMMISSIONING),
        universe(COMMISSIONING_LINE),
    ]
    spread = Decimal(linked["reinflated"][1]["reestimated_amount"]) - Decimal(
        read[COMMISSIONING_LINE]["estimate_line"]["reestimated_amount"]
    )
    assert spread > 0
    assert sorted(numbered(linked["ancestors"])) == [INSTALLATION]
    assert {**linked["totals"], "reestimated_amount": None} == {
        **whole["totals"],
        "reestimated_amount": None,
    }
    assert (
        Decimal(linked["totals"]["reestimated_amount"])
        - Decimal(whole["totals"]["reestimated_amount"])
        == spread
    )


def test_no_write_moves_a_fact_already_recorded(
    whole: dict[str, Any], answer: dict[str, Any]
) -> None:
    # The progress of a task and the days it started and completed are facts (WF-PLA-0130): no
    # node a write renders, whole or by its schedule, says them otherwise than the reading.
    facts = ("progress", "started_on", "completed_on")
    for name, example in mockwrites.writes().items():
        value = _json(example["value"])
        if "nodes" not in value:
            continue
        read = by_id(answer["items"] if name in VOLUME_WRITES else whole["items"])
        for node in [*value["nodes"], *value["ancestors"]]:
            if node["kind"] == "task":
                # A task a paste creates has no fact yet: it is not started (#2559).
                was = read[node["node_id"]]["task"] if node["node_id"] in read else NOT_STARTED
                assert [node["task"].get(key) for key in facts] == [
                    was.get(key) for key in facts
                ], (name, node["node_id"])
        for entry in value["rescheduled"]:
            was = read[entry["node_id"]]["task"]
            if was["progress"] != "not_started":
                assert (entry["start"], entry["finish"]) == (was["start"], was["finish"]), (
                    name,
                    entry["node_id"],
                )


def test_a_role_on_another_calendar_redates_its_task_and_moves_its_successor_in_time(
    whole: dict[str, Any],
) -> None:
    # The wiring on site given to the cable fitter, on the week of four days: the mounting works
    # the days both its roles work, four of eight hours (WF-PLA-0010), and finishes in 2027.
    roots = mockwrites.amended(CORE, line=mockwrites.on_line(ON_SITE, role=CABLE_FITTER))
    calendar = mockdating.schedule(roots)[MOUNTING].calendar
    assert calendar.week == tuple(Decimal(hours) for hours in (8, 8, 8, 8, 0, 0, 0))
    redated = write("estimate_line_redated")
    read = numbered(whole["items"])
    [line] = redated["nodes"]
    assert line["estimate_line"]["resource_role_id"] == CABLE_FITTER
    assert line["estimate_line"]["resource_role_label"] == "Monteur câbleur"
    # The line keeps its quantities and its budget; the mounting now crosses the turn of the
    # year, so that its re-estimate, spread over the two years by the hours worked in each
    # (WF-DEV-0040), is between its projections on the first and on the last of them.
    moved_off = {"resource_role_id": None, "resource_role_label": None}
    unspread = {"reestimated_amount": None, "consumption_year": None}
    assert {**line["estimate_line"], **moved_off, **unspread} == {
        **read[ON_SITE]["estimate_line"],
        **moved_off,
        **unspread,
    }
    base = money(line["estimate_line"]["base_amount"])
    assert mockstructure.inflated(base, 2026) < money(line["estimate_line"]["reestimated_amount"])
    assert money(line["estimate_line"]["reestimated_amount"]) < mockstructure.inflated(base, 2027)
    # The task and its successor redated; the tasks without a successor, their float alone.
    above = numbered(redated["ancestors"])
    moved = numbered(redated["rescheduled"])
    assert read[MOUNTING]["task"]["finish"]["date"] == "2026-12-18"
    assert above[MOUNTING]["task"]["finish"]["date"] >= "2027"
    assert moved[MOUNTING]["finish"] == above[MOUNTING]["task"]["finish"]
    assert read[COMMISSIONING]["task"]["start"]["date"] < "2027"
    assert moved[COMMISSIONING]["start"]["date"] >= "2027"
    assert sorted(moved) == [MOUNTING, COMMISSIONING]
    assert len(redated["rescheduled"]) == len(moved)
    # Its line consumed a year later, re-estimated anew at the inflation of the witness, and the
    # commissioning, which sums it; the other line of the mounting, which now crosses the turn of
    # the year, is spread over the two years as the line written is.
    amounts = {int(entry["node_id"][-3:]): entry for entry in redated["reinflated"]}
    assert list(amounts) == [TESTS, COMMISSIONING, COMMISSIONING_LINE]
    was = read[COMMISSIONING_LINE]["estimate_line"]
    assert amounts[COMMISSIONING_LINE]["consumption_year"] == 2027
    assert money(amounts[COMMISSIONING_LINE]["reestimated_amount"]) == mockstructure.inflated(
        money(was["base_amount"]), 2027
    )
    assert amounts[COMMISSIONING]["consumption_year"] is None
    line_amount = amounts[COMMISSIONING_LINE]["reestimated_amount"]
    assert amounts[COMMISSIONING]["reestimated_amount"] == line_amount
    tests_base = money(read[TESTS]["estimate_line"]["base_amount"])
    assert mockstructure.inflated(tests_base, 2026) < money(amounts[TESTS]["reestimated_amount"])
    assert money(amounts[TESTS]["reestimated_amount"]) < mockstructure.inflated(tests_base, 2027)
    delta = (
        money(line_amount)
        - money(was["reestimated_amount"])
        + money(amounts[TESTS]["reestimated_amount"])
        - money(read[TESTS]["estimate_line"]["reestimated_amount"])
        + money(line["estimate_line"]["reestimated_amount"])
        - money(read[ON_SITE]["estimate_line"]["reestimated_amount"])
    )
    assert money(above[INSTALLATION]["task"]["reestimated_amount"]) == (
        money(read[INSTALLATION]["task"]["reestimated_amount"]) + delta
    )
    assert money(redated["totals"]["reestimated_amount"]) == (
        money(whole["totals"]["reestimated_amount"]) + delta
    )
    assert redated["totals"]["base_amount"] == whole["totals"]["base_amount"]


def test_a_label_entered_on_the_volume_changes_nothing_else(answer: dict[str, Any]) -> None:
    entered = write("estimate_line_entered")
    read = by_id(answer["items"])
    [line] = entered["nodes"]
    assert line["estimate_line"]["label"] == mockwrites.ENTERED
    assert {
        **line,
        "lock_version": 1,
        "estimate_line": {**line["estimate_line"], "label": "x"},
    } == {
        **read[mockwitness.node_id(mockwrites.LINE)],
        "estimate_line": {
            **read[mockwitness.node_id(mockwrites.LINE)]["estimate_line"],
            "label": "x",
        },
    }
    assert [node["row_number"] for node in entered["ancestors"]] == [25, 26, 27]
    assert all(node == read[node["node_id"]] for node in entered["ancestors"])
    assert entered["totals"] == answer["totals"]
    assert entered["structure_lock_version"] == FIRST_WRITE + 1


MATCHED = {
    "headers": False,
    "columns": [{"column": column} for column in mocktext.LINE_BLOCK],
    "dropped": {"links": 0, "provision_lines": 0},
    "ignored_dates": 0,
}
"""What a plan tells of a block of four columns on the label of a line: no headers, its columns
in the order of the facet, nothing a copy leaves (#5586)."""


def test_a_block_is_planned_by_the_categories_and_roles_the_reference_names() -> None:
    assert mockwrites.paste_plan(mockwrites.BLOCK, universe(991)) == {
        "paste_id": universe(991),
        "accepted": 3,
        "created": 0,
        "rejected": [],
        **MATCHED,
    }
    assert mockwrites.paste_plan(mockwrites.UNKNOWN_CATEGORY, universe(992))["rejected"] == [
        {"row": 1, "column": "cost_category", "code": "UNKNOWN_COST_CATEGORY"}
    ]
    unknown_role = [("Heures", "Ingénierie électrique", "Soudeur", "1")]
    assert mockwrites.paste_plan(unknown_role, universe(992)) == {
        "paste_id": universe(992),
        "accepted": 0,
        "created": 0,
        "rejected": [{"row": 0, "column": "resource_role", "code": "UNKNOWN_RESOURCE_ROLE"}],
        **MATCHED,
    }


def test_a_block_applied_writes_its_rows_and_their_amounts_climb_to_the_totals(
    answer: dict[str, Any],
) -> None:
    applied = write("paste_applied")
    read = by_id(answer["items"])
    rows = applied["nodes"]
    assert [node["row_number"] for node in rows] == [28, 29, 30]
    assert [node["estimate_line"]["label"] for node in rows] == [row[0] for row in mockwrites.BLOCK]
    third = rows[2]["estimate_line"]
    was = read[rows[2]["node_id"]]["estimate_line"]
    assert (was["quantity"], third["quantity"]) == ("2", "24")
    assert money(third["base_amount"]) == 24 * money(third["unit_disbursement"])
    assert third["reestimated_amount"] == third["base_amount"]
    assert third["budgeted_amount"] == was["budgeted_amount"]
    delta = money(third["base_amount"]) - money(was["base_amount"])
    for node in applied["ancestors"]:
        old = read[node["node_id"]]["task"]
        assert money(node["task"]["reestimated_amount"]) == money(old["reestimated_amount"]) + delta
        assert node["task"]["budgeted_amount"] == old["budgeted_amount"]
    assert money(applied["totals"]["base_amount"]) == money(answer["totals"]["base_amount"]) + delta
    assert applied["totals"]["budgeted_amount"] == answer["totals"]["budgeted_amount"]


def test_a_block_partly_refused_writes_its_valid_rows_and_says_the_refused_one_again() -> None:
    # WF-IHM-0050, as US-0130 now reads it: a block whose cell bears an unknown category signals
    # that row; confirmed, it writes the other rows and not that one. The answer is a partial
    # success: the rows written, as any write of the grid, and the refusal of the plan, by row.
    applied = write("paste_applied")
    partial = cast("dict[str, Any]", _json(mockwrites.paste_applied(mockwrites.UNKNOWN_CATEGORY)))
    plan = cast(
        "dict[str, Any]", _json(mockwrites.paste_plan(mockwrites.UNKNOWN_CATEGORY, universe(992)))
    )
    assert applied["rejected"] == []
    assert partial["rejected"] == plan["rejected"]
    assert len(partial["nodes"]) == plan["accepted"] == 2
    assert [node["row_number"] for node in partial["nodes"]] == [28, 30]
    assert [node["estimate_line"]["label"] for node in partial["nodes"]] == [
        mockwrites.UNKNOWN_CATEGORY[0][0],
        mockwrites.UNKNOWN_CATEGORY[2][0],
    ]
    # The refused row is not written: the structure read again after the paste bears its line as
    # the label entered left it, the whole block changing it.
    [skipped] = [node for node in applied["nodes"] if node["row_number"] == 29]
    assert skipped["node_id"] not in {node["node_id"] for node in partial["nodes"]}
    entered = mockwrites.amended(
        mockstructure.described(),
        line=mockwrites.on_line(mockwrites.LINE, label=mockwrites.ENTERED),
    )
    roots, targets, rejected = mockwrites.pasted(mockwrites.UNKNOWN_CATEGORY)
    assert rejected == partial["rejected"]
    after = by_id(_json(mockcore.whole(mockcore.current(roots)))["items"])
    was = by_id(_json(mockcore.whole(mockcore.current(entered)))["items"])
    assert after[skipped["node_id"]]["estimate_line"] == was[skipped["node_id"]]["estimate_line"]
    assert after[skipped["node_id"]]["estimate_line"] != skipped["estimate_line"]
    assert [mockwitness.node_id(number) for number in targets] == [
        node["node_id"] for node in partial["nodes"]
    ]
    # The rows written are those the whole block writes on them, the totals those of their sum.
    written = {node["node_id"]: node for node in applied["nodes"]}
    for node in partial["nodes"]:
        assert node["estimate_line"] == written[node["node_id"]]["estimate_line"]
    assert partial["structure_lock_version"] == applied["structure_lock_version"]
    assert partial["totals"] == applied["totals"]


def test_the_confirmation_refuses_a_row_moved_to_a_category_deactivated_since_the_preview() -> None:
    # The reference has no counter: the confirmation judges the accepted rows again (#764). The
    # row that moves its line to the deactivated category is refused; the one that names the
    # category its line bears already changes nothing, and is written (#747, point 8).
    categories, _ = mockwrites.known()
    deactivated = categories[mockwrites.REJUDGED[0][1]]
    plan = mockwrites.paste_plan(mockwrites.REJUDGED, mockwrites.PASTES[0])
    assert plan == mockwrites.paste_plan(mockwrites.BLOCK, mockwrites.PASTES[0])
    assert (plan["accepted"], plan["rejected"]) == (3, [])
    lines = mockwrites.pasted_lines(mockwrites.REJUDGED)
    assert lines[0].category == deactivated != lines[1].category
    rejudged = cast("dict[str, Any]", _json(mockwrites.paste_applied_rejudged()))
    assert rejudged["rejected"] == [
        {"row": 1, "column": "cost_category", "code": "INACTIVE_REFERENCE_OBJECT"}
    ]
    written = [node["row_number"] for node in rejudged["nodes"]]
    assert written == [mockwrites.ROW, mockwrites.ROW + 2]
    assert [line.number for line in lines] == [mockwrites.LINE + each for each in range(3)]
    assert [node["estimate_line"]["uses_inactive_object"] for node in rejudged["nodes"]] == [
        True,
        False,
    ]
    # The rows written are those a block without the refused row writes, its figures alike.
    partial = cast("dict[str, Any]", _json(mockwrites.paste_applied(mockwrites.UNKNOWN_CATEGORY)))
    for node, kept in zip(rejudged["nodes"], partial["nodes"], strict=True):
        assert {**node["estimate_line"], "uses_inactive_object": False} == kept["estimate_line"]
    assert rejudged["totals"] == partial["totals"]
    assert rejudged["structure_lock_version"] == mockwrites.ENTERED_VERSION + 1
    # A cell that names the category of its line is never refused, deactivated or not.
    assert mockwrites.rejudged(mockwrites.BLOCK, deactivated) == []


def test_a_paste_confirmed_after_its_structure_moved_on_is_refused_with_the_current_version() -> (
    None
):
    # The 412 of the confirmation has its example (#752, point 4): the version it names is the
    # one past the version the plan was judged on, the label entered (#421), whatever was sent.
    stale = write("paste_stale")
    applied = write("paste_applied")
    assert stale == {
        "code": "STALE_LOCK_VERSION",
        "status": 412,
        "params": {"expected_lock_version": mockwrites.ENTERED_VERSION + 1},
        "correlation_id": mockids.universe(1555),
    }
    assert stale["params"]["expected_lock_version"] == applied["structure_lock_version"]
    assert write("estimate_line_entered")["structure_lock_version"] == mockwrites.ENTERED_VERSION
    paths = (REPOSITORY / "docs" / "api" / "paths" / "revisions.yaml").read_text(encoding="utf-8")
    operation = paths.split("operationId: applyPaste\n", 1)[1].split("operationId:", 1)[0]
    refused = operation.split("      '412':\n", 1)[1].split("      '422':", 1)[0]
    assert "fixtures/api/paste_stale.json" in refused
    assert "fixtures/api/paste_applied_rejudged.json" in operation.split("'400'", 1)[0]
    said = " ".join(operation.split("    parameters:", 1)[0].split())
    assert "the plan also retains the counter of the structure read at the preview" in said


def test_the_partial_paste_is_the_last_example_of_its_answer_and_its_plan_says_so() -> None:
    examples = mockwrites.writes()
    said = cast("str", examples["paste_applied_partial.json"]["summary"])
    assert "succès partiel" in said
    assert "lignes 28 et 30" in said
    plan = cast("str", examples["paste_plan_unknown_category.json"]["summary"])
    assert "ne s'applique pas" not in plan
    assert "écrira les deux autres et non celle-ci" in plan
    paths = (REPOSITORY / "docs" / "api" / "paths" / "revisions.yaml").read_text(encoding="utf-8")
    operation = paths.split("operationId: applyPaste\n", 1)[1].split("operationId:", 1)[0]
    assert "revisions.yaml#/PasteApplied" in operation
    assert operation.index("paste_applied.json") < operation.index("paste_applied_partial.json")
    # The counter of the structure does not cover the reference data: the confirmation judges the
    # accepted rows again, and a row become invalid joins the refusals (revue 1 of EP-14/L42q).
    schemas = REPOSITORY / "docs" / "api" / "components" / "schemas" / "revisions.yaml"
    applied = schemas.read_text(encoding="utf-8").split("\nPasteApplied:\n", 1)[1]
    said = " ".join(applied.split("\n\n", 1)[0].split())
    assert "the plan's accepted rows are therefore judged again" in said
    assert "The plan retains the structure's counter read at the preview" in said
    assert "refused with 412 if the structure has changed since, whatever counter is sent" in said
    apply = schemas.read_text(encoding="utf-8").split("\nPasteApply:\n", 1)[1]
    assert "whatever counter is sent" in " ".join(apply.split("\n\n", 1)[0].split())
    undo = schemas.read_text(encoding="utf-8").split("\nUndoResult:\n", 1)[1]
    flat_undo = " ".join(undo.split("\n\n", 1)[0].split())
    assert "`restored_subproject_exists`" in flat_undo
    assert "the deletion of a line or of a task and its lines included" in flat_undo
    # The undo and the redo of a write of the grid that would restore a deleted subproject are
    # refused by the condition, in the same words as EP-14/L42p (revue 3).
    paths = (REPOSITORY / "docs" / "api" / "paths" / "revisions.yaml").read_text(encoding="utf-8")
    for operation in ("undoLastChange", "redoLastUndo"):
        block = paths.split(f"operationId: {operation}\n", 1)[1].split("operationId:", 1)[0]
        refused = " ".join(
            block.split("      '409':\n", 1)[1].split("        content:", 1)[0].split()
        )
        assert "`restored_subproject_exists`" in refused, operation
        assert "a write of the grid, including the deletion of a line" in refused, operation
    assert "moves into `rejected` with its reason" in said
    assert "no undo entry is created" in said


def test_a_block_too_wide_is_refused_by_the_width_of_a_line_in_the_contract() -> None:
    columns = mockwrites.node_columns()
    assert (columns[0], columns[-1]) == ("label", "previous_reestimated_amount")
    # Its label and fifteen columns, the quantities of the previous review among them (#424).
    assert mockwrites.line_width(columns) == 16
    assert mockwrites.paste_too_wide()["params"] == {"max_columns": 16}
    text = "Other:\n  enum: [a]\nNodeColumn:\n  type: string\n  enum:\n    - label\n    - work\n"
    text += "    - cost_category\n    - hours\nNext:\n"
    assert mockwrites.node_columns(text) == ["label", "work", "cost_category", "hours"]
    assert mockwrites.line_width(mockwrites.node_columns(text)) == 3


def test_a_re_estimate_that_completes_its_task_undated_is_refused_naming_the_task() -> None:
    # #458: the date of completion the validation asks for, missing; the task named, by field.
    refused = mockwrites.completion_date_required()
    assert (refused["code"], refused["status"]) == ("VALIDATION_FAILED", 422)
    assert refused["fields"] == [
        {
            "pointer": "/completed_on",
            "code": "COMPLETION_DATE_REQUIRED",
            "params": {"task_node_id": universe(552)},
        }
    ]
    # The task named is the one that bears the labour line set to nothing, the wiring.
    labour = next(row for row in mockcore.core() if row.number == mockwitness.LABOUR)
    assert labour.parent == 552
    assert labour.node["parent_id"] == universe(552)
    # The contract cites the example under the 422 of setLineRemaining.
    paths = (REPOSITORY / "docs" / "api" / "paths" / "revisions.yaml").read_text(encoding="utf-8")
    operation = paths[paths.index("operationId: setLineRemaining") :]
    operation = operation[: operation.index("operationId:", len("operationId:"))]
    refused = operation[operation.index("'422':") :]
    assert "fixtures/api/remaining_completion_date_required.json" in refused


def test_a_line_of_a_task_not_started_changes_its_subproject_and_nothing_else(
    whole: dict[str, Any],
) -> None:
    # The commissioning on site, its task not started, leaves the control station for the tests
    # and the commissioning (WF-PRJ-0050): its subproject alone changes, its budget the offer's
    # (#467); its two summaries render unchanged, and the totals with them.
    changed = write("estimate_line_subproject_changed")
    read = by_id(whole["items"])
    [line] = changed["nodes"]
    was = read[universe(COMMISSIONING_LINE)]
    assert (line["node_id"], line["lock_version"]) == (universe(COMMISSIONING_LINE), 2)
    assert line["estimate_line"]["subproject_id"] == mockwitness.SUBPROJECT_TESTS
    assert line["estimate_line"]["subproject_label"] == "Essais et mise en service"
    assert {
        **line,
        "lock_version": 1,
        "estimate_line": {
            **line["estimate_line"],
            "subproject_id": was["estimate_line"]["subproject_id"],
            "subproject_label": was["estimate_line"]["subproject_label"],
        },
    } == was
    assert read[universe(COMMISSIONING)]["task"]["progress"] == "not_started"
    assert "estimate_line.subproject_id" in line["editable_fields"]
    assert sorted(numbered(changed["ancestors"])) == [INSTALLATION, COMMISSIONING]
    for node in changed["ancestors"]:
        assert node == read[node["node_id"]]
    assert (changed["rescheduled"], changed["reinflated"]) == ([], [])
    assert changed["totals"] == whole["totals"]


def test_a_line_of_a_started_task_is_refused_leaving_its_charged_subproject(
    whole: dict[str, Any],
) -> None:
    # The labour of the wiring, started, may not leave the control station, which received the
    # invoice of the screens (WF-PRJ-0050, #1066): refused on the field sent, the subproject named
    # by its identifier and its label; the line read does not offer the field.
    refused = mockwrites.estimate_line_subproject_has_actual_costs()
    assert (refused["code"], refused["status"]) == ("VALIDATION_FAILED", 422)
    [problem] = cast("list[Node]", refused["fields"])
    assert (problem["pointer"], problem["code"]) == (
        "/subproject_id",
        "SUBPROJECT_HAS_ACTUAL_COSTS",
    )
    read = by_id(whole["items"])
    line = read[universe(LABOUR)]
    assert problem["params"] == {
        "subproject": {
            "subproject_id": line["estimate_line"]["subproject_id"],
            "label": line["estimate_line"]["subproject_label"],
        }
    }
    assert read[universe(WIRING)]["task"]["progress"] == "started"
    assert "estimate_line.subproject_id" not in line["editable_fields"]
    [charged] = [
        entry
        for entry in mockwitness.fixture("subprojects")
        if entry["subproject_id"] == line["estimate_line"]["subproject_id"]
    ]
    assert charged["has_actual_costs"] is True
    # The contract cites the example under the 422 of updateEstimateLine.
    paths = (REPOSITORY / "docs" / "api" / "paths" / "revisions.yaml").read_text(encoding="utf-8")
    operation = paths[paths.index("operationId: updateEstimateLine") :]
    operation = operation[: operation.index("operationId:", len("operationId:"))]
    refusals = operation[operation.index("'422':") :]
    assert "fixtures/api/estimate_line_subproject_has_actual_costs.json" in refusals


def test_every_write_is_an_example_the_contract_cites() -> None:
    contract = (REPOSITORY / "docs" / "api" / "paths" / "revisions.yaml").read_text(
        encoding="utf-8"
    )
    for name in mockwrites.writes():
        assert f"fixtures/api/{name} }}" in contract, name
    assert set(mockwrites.writes()) <= set(mockdata.named())


def test_a_loop_of_links_cannot_be_dated_and_the_tasks_left_are_named() -> None:
    # A loop down the plan, between the mounting and the commissioning: the studies and the
    # control station are dated, the two tasks of the loop are named, not the first task.
    looped = mockwrites.amended(
        CORE,
        mockwrites.on_task(
            MOUNTING, links=(mockwitness.Link(MILESTONE), mockwitness.Link(COMMISSIONING))
        ),
    )
    with pytest.raises(
        ValueError,
        match=r"among the tasks left undated: Montage des armoires sur site, Mise en service$",
    ):
        mockdating.schedule(looped)


def test_a_reestimation_follows_the_figures_entered_and_leaves_the_budget(
    whole: dict[str, Any],
) -> None:
    # 12.5 hours re-estimated at 10: 10 x 80, the budget the reference's (WF-RAE-0040).
    reestimated = write("remaining_reestimated")
    [line] = reestimated["nodes"]
    assert line["estimate_line"]["hours"] == "10"
    assert line["estimate_line"]["reestimated_amount"] == "800.00"
    assert line["estimate_line"]["budgeted_amount"] == "1000.00"
    assert sorted(numbered(reestimated["ancestors"])) == [CONTROL_STATION, WIRING]
    totals = reestimated["totals"]
    assert money(totals["reestimated_amount"]) == money(whole["totals"]["reestimated_amount"]) - 200
    assert totals["budgeted_amount"] == whole["totals"]["budgeted_amount"]


@pytest.mark.parametrize(
    ("name", "previous"),
    [
        (
            "estimate_line_updated",
            {"previous_hours": "12.5", "previous_reestimated_amount": "1000.00"},
        ),
        (
            "remaining_reestimated",
            {"previous_hours": "12.5", "previous_reestimated_amount": "1000.00"},
        ),
        ("paste_applied", {"previous_quantity": "2"}),
    ],
)
def test_a_write_leaves_the_previous_review_as_it_was_read(
    name: str, previous: dict[str, str], whole: dict[str, Any], answer: dict[str, Any]
) -> None:
    # The previous review is the reference as marked (WF-RAE-0040): what a write enters changes
    # the figures of today, never those of the review before them.
    read = by_id(answer["items"] if name in VOLUME_WRITES else whole["items"])
    answered = write(name)
    for node in answered["nodes"]:
        line, was = node["estimate_line"], read[node["node_id"]]["estimate_line"]
        assert {key: line[key] for key in mockcore.PREVIOUS} == {
            key: was[key] for key in mockcore.PREVIOUS
        }
    first = answered["nodes"][-1 if name == "paste_applied" else 0]["estimate_line"]
    assert {key: first[key] for key in previous} == previous


@pytest.mark.parametrize("name", ["predecessor_set", "estimate_line_redated"])
def test_the_summary_of_a_write_names_the_tasks_it_redates_none_without_a_successor(
    name: str, whole: dict[str, Any]
) -> None:
    # Said from what the write answers, never written by hand: each task redated by its label; and
    # none is a task without a successor, the end of the structure staying where it is (#376).
    example = mockwrites.writes()[f"{name}.json"]
    answered = _json(example["value"])
    read = by_id(whole["items"])
    followed = {
        link["predecessor_node_id"]
        for node in whole["items"]
        for link in node.get("predecessors", [])
    }
    assert answered["rescheduled"]
    for entry in answered["rescheduled"]:
        assert entry["node_id"] in followed
        assert f"« {read[entry['node_id']]['task']['label']} »" in str(example["summary"])
    assert "sans successeur" not in str(example["summary"])


@pytest.mark.parametrize(
    ("name", "roots"),
    [
        (
            "predecessor_set",
            mockwrites.amended(
                CORE,
                mockwrites.on_task(
                    MOUNTING, links=(mockwitness.Link(MILESTONE, lag=mockwrites.SITE_DELAY),)
                ),
            ),
        ),
        (
            "estimate_line_redated",
            mockwrites.amended(CORE, line=mockwrites.on_line(ON_SITE, role=CABLE_FITTER)),
        ),
    ],
)
def test_a_write_says_the_end_of_the_structure_as_the_readings_give_it(
    name: str, roots: tuple[mockwitness.Task, ...], whole: dict[str, Any]
) -> None:
    # The end of the structure, read before and after the write, is the same: the summary says so
    # from the readings, agreed to the number of the tasks redated (#376).
    after = _json(mockcore.whole(mockcore.current(mockstructure.described(roots))))
    assert mockwrites.latest_finish(after["items"]) == mockwrites.latest_finish(whole["items"])
    example = mockwrites.writes()[f"{name}.json"]
    answered = _json(example["value"])
    assert mockwrites.end_after(answered, whole) == mockwrites.latest_finish(after["items"])
    summary = str(example["summary"])
    assert "la fin de la structure ne bouge pas" in summary
    one = len(answered["rescheduled"]) == 1
    assert ("que lui laisse" if one else "que leur laisse") in summary


def test_a_list_of_nothing_says_nothing() -> None:
    assert mocktext.listed([]) == ""
    assert mocktext.listed(["A"]) == "A"
    assert mocktext.listed(["A", "B", "C"]) == "A, B et C"
