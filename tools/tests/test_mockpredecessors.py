# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Test of the order of the predecessors in the examples of the contract (#5786).

It tries the examples and the generator that writes them, not the service: ``Node.predecessors``
are in the order of the plan, by the row of the task each names, and the service ranges them so
wherever it renders them (``PlanView._predecessors``). A link to a task without a row is an error,
never a link lost, the pruned own estimate alone leaving out what it prunes (US-4850, #5863). It
cites no requirement of its own.
"""

import json
from typing import TYPE_CHECKING, cast

import pytest

from wftools import REPOSITORY, mockcore, mockdiff, mockownestimate, mockwitness, mockwrites
from wftools.mockdating import schedule
from wftools.mockids import universe
from wftools.mockwitness import Link, N

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import date

    from wftools.mockdating import Dated
    from wftools.mockstructure import JsonObject, JsonValue

EXAMPLES = REPOSITORY / "fixtures" / "api"

UNKNOWN = 999
"""The number of a task that no structure of these tests bears."""


def _by_lineage(links: list[JsonValue]) -> bool:
    """Whether links name their task by lineage: those of the files of the loader of the witness.

    ``witness_tasks.json`` and its like are not examples of the contract, and bear no row.
    """
    return bool(links) and all(
        isinstance(link, dict) and "predecessor_lineage_id" in link for link in links
    )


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
def test_only_a_list_wholly_by_lineage_is_that_of_the_loader_us_4850() -> None:
    # [US-4850] #5863: one link by lineage does not take its whole list out of the examination.
    by_lineage: JsonObject = {"predecessor_lineage_id": "a"}
    unranked: JsonObject = {"predecessor_node_id": "b"}
    mixed: list[JsonValue] = [by_lineage, unranked]
    assert _lists({"predecessors": [by_lineage]}) == []
    assert _lists({"predecessors": mixed}) == [mixed]
    assert _fault(mixed) is not None


def _row(*predecessors: int) -> mockcore.Row:
    """Return a task of a structure, its predecessors named by their numbers."""
    node: JsonObject = {
        "node_id": universe(520),
        "kind": mockcore.TASK,
        "editable_fields": [],
        "predecessors": [{"predecessor_node_id": universe(each)} for each in predecessors],
        mockcore.TASK: {},
    }
    return mockcore.Row(520, None, 1, mockcore.TASK, "Tâche", node)


@pytest.mark.story("US-4850")
def test_a_marked_tree_refuses_a_link_to_a_task_without_a_row_us_4850() -> None:
    # [US-4850] #5863: a node of a differential never loses a predecessor in silence.
    with pytest.raises(KeyError, match=universe(UNKNOWN)):
        mockdiff.marked([], [_row(UNKNOWN)])


@pytest.mark.story("US-4850")
def test_the_base_of_a_node_refuses_a_link_to_a_task_without_a_row_us_4850() -> None:
    # [US-4850] #5863: nor do the predecessors its base carried (`ComparedNodeRead.base`).
    row, was = _row(), _row(UNKNOWN)
    ids = {520: universe(520)}
    with pytest.raises(KeyError, match=universe(UNKNOWN)):
        mockdiff.base_and_deltas(row, was, ids, {}, {universe(520): 1})


@pytest.mark.story("US-4850")
def test_the_structure_emitted_refuses_a_link_to_a_task_without_a_row_us_4850(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-4850] #5863: the dating, which comes first, would refuse the unknown predecessor by
    # itself: it is given the witness as described, so that the emitter alone meets the link.
    def dated_as_described(_roots: object, start: date) -> Mapping[int, Dated]:
        return schedule(mockwitness.CORE, start)

    monkeypatch.setattr(mockcore, "schedule", dated_as_described)
    linked = mockwrites.amended(
        mockwitness.CORE, mockwrites.on_task(N.DESIGN_REVIEW, links=(Link(UNKNOWN),))
    )
    with pytest.raises(KeyError, match=universe(UNKNOWN)):
        mockcore.core(linked)


@pytest.mark.story("US-4850")
def test_the_pruned_own_estimate_leaves_out_a_link_to_a_task_it_prunes_us_4850(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-4850] #5863: the one caller that prunes the plan, and leaves out itself those links.
    whole = mockownestimate.marked()
    pruned = mockownestimate.pruned_nodes()
    kept = {cast("str", node["node_id"]) for node in pruned}
    gone = next(node["node_id"] for node in whole if node["node_id"] not in kept)
    at = next(node["node_id"] for node in pruned if "predecessors" in node)
    added: JsonObject = {"predecessor_node_id": gone}
    linked = [dict(node) for node in whole]
    [target] = [node for node in linked if node["node_id"] == at]
    target["predecessors"] = [*cast("list[JsonValue]", target["predecessors"]), added]
    monkeypatch.setattr(mockownestimate, "marked", lambda: linked)
    assert mockownestimate.pruned_nodes() == pruned
