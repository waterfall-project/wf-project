# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the answers to the date of a milestone in manual mode (US-5340, #7095).

They try the simplifications of the fake back against the readings of the witness; the criterion
they bear is the story's own (WF-QUA-0010).
"""

import json
from typing import Any, cast

import pytest

from wftools import REPOSITORY, mockdata, mockdating, mockgestures, mockmilestonedated, mockwitness
from wftools.mockstructure import described
from wftools.mockwrites import amended, on_task

type Node = dict[str, Any]

pytestmark = pytest.mark.story("US-5340")

DAY = mockmilestonedated.ENTERED.isoformat()


def _json(value: Any) -> Any:
    return json.loads(json.dumps(value))


def test_both_examples_are_written_with_the_named_ones() -> None:
    # The generator is not run again, it takes half a minute: make mock-data-up-to-date fails on a
    # name declared generated that it does not write, so declared and versioned here is enough.
    examples = mockmilestonedated.examples()
    assert set(examples) == {"task_milestone_dated.json", "task_milestone_dates_refused.json"}
    assert set(examples) <= set(mockdata.declared_names())
    for name, example in examples.items():
        versioned = REPOSITORY / "fixtures" / "api" / name
        assert versioned.read_text(encoding="utf-8") == mockdata.render(example)


def test_the_date_entered_places_the_whole_milestone_at_the_start_of_its_day() -> None:
    [node] = _json(mockmilestonedated.task_milestone_dated())["nodes"]
    task = node["task"]
    assert mockmilestonedated.computed() != mockmilestonedated.ENTERED
    assert task["start"] == task["finish"] == {"date": DAY, "hours": "0"}
    assert (task["scheduling_mode"], task["is_milestone"]) == ("manual", True)
    assert task["duration"] == {"value": "0", "unit": "d"}
    assert "task.duration" not in node["editable_fields"]
    assert {"task.start", "task.finish"} <= set(node["editable_fields"])
    assert (task["total_float"], task["link_conflicts"]) == (None, [])


def test_the_successors_of_the_milestone_dated_start_the_same_day() -> None:
    number = mockmilestonedated.milestone().number
    entered = (mockmilestonedated.ENTERED, mockmilestonedated.ENTERED)
    dated = mockdating.schedule(
        amended(described(), on_task(number, manual=entered, at_day_start=True))
    )
    followers = [
        each for each in dated.values() if number in {link.predecessor for link in each.task.links}
    ]
    assert followers
    assert {(each.start.day, each.start.hours) for each in followers} == {(entered[0], 0)}


def test_a_milestone_put_in_manual_mode_at_the_date_computed_keeps_its_instant() -> None:
    task = mockmilestonedated.milestone()
    was = mockdating.schedule(described())[task.number]
    day = was.start.day
    kept = mockdating.schedule(amended(described(), on_task(task.number, manual=(day, day))))
    placed = kept[task.number]
    assert (placed.start, placed.finish) == (was.start, was.finish)


def test_two_dates_that_differ_are_refused_naming_the_milestone() -> None:
    refused = _json(mockmilestonedated.task_milestone_dates_refused())
    task = mockgestures.network_task(mockmilestonedated.DATED)
    assert task.is_milestone
    assert mockmilestonedated.OTHER != mockmilestonedated.ENTERED
    assert (refused["status"], refused["code"]) == (422, "VALIDATION_FAILED")
    [field] = cast("list[Node]", refused["fields"])
    assert (field["pointer"], field["code"]) == ("/finish/date", "MILESTONE_SINGLE_DATE")
    assert field["params"] == {
        "node_id": mockwitness.node_id(task.number),
        "label": mockmilestonedated.DATED,
    }
