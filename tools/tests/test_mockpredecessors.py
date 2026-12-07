# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Test of the order of the predecessors in the examples of the contract (#5786).

It tries the examples, not the service: ``Node.predecessors`` are in the order of the plan, by the
row of the task each names, and the service ranges them so wherever it renders them
(``PlanView._predecessors``). It cites no requirement of its own.
"""

import json
from typing import TYPE_CHECKING

from wftools import REPOSITORY

if TYPE_CHECKING:
    from wftools.mockstructure import JsonValue

EXAMPLES = REPOSITORY / "fixtures" / "api"


def _lists(value: JsonValue) -> list[list[JsonValue]]:
    """Give every list of predecessors found under a value of an example, at any depth."""
    found: list[list[JsonValue]] = []
    if isinstance(value, dict):
        for key, each in value.items():
            if key == "predecessors" and isinstance(each, list):
                found.append(each)
            found.extend(_lists(each))
    elif isinstance(value, list):
        for each in value:
            found.extend(_lists(each))
    return found


def test_predecessors_of_every_example_are_in_the_order_of_the_plan() -> None:
    """The predecessors of a node, in every example, ascend by the row of the task each names."""
    unsorted: list[str] = []
    for path in sorted(EXAMPLES.glob("*.json")):
        for links in _lists(json.loads(path.read_text(encoding="utf-8"))):
            rows: list[int] = []
            for link in links:
                row = link.get("predecessor_row_number") if isinstance(link, dict) else None
                if isinstance(row, int):
                    rows.append(row)
            if rows != sorted(rows):
                unsorted.append(f"{path.name}: {rows}")
    assert unsorted == []
