# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Test of the order of the predecessors in the examples of the contract (#5786).

It tries the examples, not the service: ``Node.predecessors`` are in the order of the plan, by the
row of the task each names, and the service ranges them so wherever it renders them
(``PlanView._predecessors``). It cites no requirement of its own.
"""

import json
from typing import TYPE_CHECKING

import pytest

from wftools import REPOSITORY, mockcore

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject, JsonValue

EXAMPLES = REPOSITORY / "fixtures" / "api"


def _by_lineage(links: list[JsonValue]) -> bool:
    """Whether links name their task by lineage: those of the files of the loader of the witness.

    ``witness_tasks.json`` and its like are not examples of the contract, and bear no row.
    """
    return any(isinstance(link, dict) and "predecessor_lineage_id" in link for link in links)


def _lists(value: JsonValue) -> list[list[JsonValue]]:
    """Give every list of predecessors of the contract found under a value, at any depth."""
    found: list[list[JsonValue]] = []
    if isinstance(value, dict):
        for key, each in value.items():
            if key == "predecessors" and isinstance(each, list) and not _by_lineage(each):
                found.append(each)
            found.extend(_lists(each))
    elif isinstance(value, list):
        for each in value:
            found.extend(_lists(each))
    return found


def _fault(links: list[JsonValue]) -> str | None:
    """Say what is wrong with a list of predecessors: a row missing, or out of the order."""
    rows = [
        link.get("predecessor_row_number") if isinstance(link, dict) else None for link in links
    ]
    known = [row for row in rows if isinstance(row, int)]
    return None if len(known) == len(rows) and known == sorted(known) else str(rows)


def test_predecessors_of_every_example_are_in_the_order_of_the_plan() -> None:
    """The predecessors of a node, in every example, ascend by the row of the task each names.

    A link without the row of its task is at fault too, whatever its place (#5863).
    """
    faulty: list[str] = []
    for path in sorted(EXAMPLES.glob("*.json")):
        for links in _lists(json.loads(path.read_text(encoding="utf-8"))):
            fault = _fault(links)
            if fault is not None:
                faulty.append(f"{path.name}: {fault}")
    assert faulty == []


@pytest.mark.story("US-4850")
@pytest.mark.parametrize(
    ("rows", "faulty"),
    [([1, 2], False), ([], False), ([2, 1], True), ([1, None], True), ([None], True)],
)
def test_a_link_without_a_row_is_at_fault_as_one_out_of_order_us_4850(
    rows: list[int | None], *, faulty: bool
) -> None:
    # [US-4850] #5863, point 2: a link whose row disappeared was passed over.
    links: list[JsonValue] = [
        {"predecessor_node_id": "a"}
        if row is None
        else {"predecessor_node_id": "a", "predecessor_row_number": row}
        for row in rows
    ]
    assert (_fault(links) is not None) == faulty


@pytest.mark.story("US-4850")
def test_a_link_to_a_task_without_a_row_is_an_error_not_a_link_lost_us_4850() -> None:
    # [US-4850] #5863: the order of the plan never drops a predecessor in silence.
    rows = {"a": 2, "b": 1}
    known: list[JsonObject] = [{"predecessor_node_id": "a"}, {"predecessor_node_id": "b"}]
    assert mockcore.in_plan_order(known, rows.__getitem__) == [
        {"predecessor_node_id": "b", "predecessor_row_number": 1},
        {"predecessor_node_id": "a", "predecessor_row_number": 2},
    ]
    with pytest.raises(KeyError, match="unknown"):
        mockcore.in_plan_order([*known, {"predecessor_node_id": "unknown"}], rows.__getitem__)
