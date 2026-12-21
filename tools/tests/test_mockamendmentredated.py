# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the duration entered on the amendment 2, and of the tasks it re-dates, marked (#6985).

As those of the other writes of the grids, they try the simplifications of the fake back against
the readings of the witness, not the Vérif of a requirement: none cites one (WF-QUA-0010, « un
test qui ne couvre aucune exigence »).
"""

import json
from decimal import Decimal
from typing import Any, cast

from wftools import mockamendment, mockamendmentredated, mockamendmentwrites
from wftools.mockwitness import N
from wftools.mockwrites import amended, on_task

type Node = dict[str, Any]

own = mockamendment.own_id


def _json(value: Any) -> Any:
    return json.loads(json.dumps(value))


def _answer() -> dict[str, Any]:
    return cast("dict[str, Any]", _json(mockamendmentredated.task_duration_entered_amendment()))


def _after() -> dict[str, Node]:
    """Read the differential the duration entered leaves, marked, by the identifier of its nodes."""
    roots = amended(
        mockamendment.amendment(),
        task=on_task(N.TESTS_RESUMED, days=mockamendmentredated.RESUMED_DAYS),
    )
    items = _json(mockamendmentwrites.reading(roots))["items"]
    return {node["node_id"]: node for node in items}


def test_the_tasks_redated_carry_the_mark_the_read_gives_them_and_the_dates_of_their_base() -> None:
    # #6985: each task of ``rescheduled`` is marked as the read of the branch the write leaves marks
    # it, and its base keeps the dates alone that differ.
    answer, after = _answer(), _after()
    redated = {each["node_id"]: each for each in answer["rescheduled"]}
    assert set(redated) == {own(N.MOUNTING), own(N.COMMISSIONING)}
    for node_id, schedule in redated.items():
        read = after[node_id]
        assert schedule["difference"] == read["difference"] == "modified"
        task = read["base"].get("task", {})
        dates = {key: task[key] for key in ("start", "finish") if key in task}
        assert schedule["base"] == ({"task": dates} if dates else {})
    pushed = redated[own(N.COMMISSIONING)]
    assert set(pushed["base"]["task"]) == {"start", "finish"}
    assert pushed["finish"] != pushed["base"]["task"]["finish"]
    # The mounting moves by its float alone; its amounts, which the amendment lowers, mark it.
    assert redated[own(N.MOUNTING)]["base"] == {}
    assert "base_amount" in after[own(N.MOUNTING)]["base"]["task"]


def test_the_task_written_is_added_and_its_summaries_returned_whole() -> None:
    answer = _answer()
    [written] = answer["nodes"]
    assert (written["node_id"], written["difference"], written["base"]) == (
        own(N.TESTS_RESUMED),
        "added",
        None,
    )
    assert written["task"]["duration"]["value"] == str(mockamendmentredated.RESUMED_DAYS)
    assert {each["node_id"] for each in answer["ancestors"]}.isdisjoint(
        each["node_id"] for each in answer["rescheduled"]
    )


def test_the_example_says_the_dates_of_the_base_it_carries() -> None:
    example = mockamendmentredated.examples()["task_duration_entered_amendment.json"]
    summary = str(example["summary"])
    assert "20 janvier 2027 au lieu du 1er janvier 2027" in summary
    assert "(modified, base vide)" in summary


def test_the_hours_entered_on_a_modified_line_keep_it_modified_with_its_base() -> None:
    # US-4920: an entry on a line already modified leaves it `modified`, the base of the main
    # structure unchanged: the grid keeps the mark and the values of the base.
    entered = _json(mockamendmentredated.estimate_line_hours_amendment())
    read = {node["node_id"]: node for node in _json(mockamendment.marked())}
    [line] = entered["nodes"]
    was = read[own(mockamendmentredated.HOURS_LINE)]
    assert was["difference"] == "modified"
    # The block pasted on the line (`paste_applied_amendment`) wrote it first: one version more.
    applied = _json(mockamendmentwrites.paste_applied_amendment())
    pasted = {node["node_id"]: node for node in applied["nodes"]}
    assert (line["node_id"], line["lock_version"]) == (
        was["node_id"],
        pasted[was["node_id"]]["lock_version"] + 1,
    )
    assert Decimal(line["estimate_line"]["hours"]) == mockamendmentredated.HOURS_ENTERED
    # Its base is still the main structure's: the hours and the amounts of before, and its label,
    # which the paste renamed.
    base = line["base"]["estimate_line"]
    assert line["difference"] == "modified"
    assert base == {**was["base"]["estimate_line"], "label": was["estimate_line"]["label"]}
    assert entered["structure_lock_version"] == applied["structure_lock_version"] + 1
