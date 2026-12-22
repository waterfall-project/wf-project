# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The two values of what an update keeps of a task or of a link, private to the module (US-4980).

A ``kept`` difference that names fields says each by the value the differential keeps and by that
of the main structure, which the update does not write (``ImportKeptValues``, #6462): each in the
shape of a node (``ComparedNodeBase``), under the names of the facet of the column the field names.
It is given when both structures hold the task — or the link —; a ``kept`` without a field, or one
whose main structure no longer holds the object, says nothing of it. It changes nothing of the
update: the plan says what is kept, this only says what each side holds of it.

The parent is the node of the parent task in the structure read, none at the first level; a link is
told by its predecessor — its node, its row in that structure, its type and its lag.
"""

from typing import TYPE_CHECKING, Any

from waterfall.core.planning.entries import decimal_text

if TYPE_CHECKING:
    from collections.abc import Collection
    from datetime import date
    from decimal import Decimal
    from uuid import UUID

    from waterfall.core.planning.rebasing import Pair, Side
    from waterfall.core.planning.tree import TaskRow

type Json = dict[str, Any]
PARENT = "parent"


def _instant(day: date, hours: Decimal) -> Json:
    """Give an instant as the contract writes it: a date and its hours."""
    return {"date": day.isoformat(), "hours": decimal_text(hours)}


def _facet(task: TaskRow, name: str) -> Json:
    """Give a column of a task under the name of the facet, as the contract writes its value."""
    match name:
        case "duration":
            return {
                "duration": {"value": decimal_text(task.duration_value), "unit": task.duration_unit}
            }
        case "start":
            return {"start": _instant(task.start_date, task.start_hours)}
        case "finish":
            return {"finish": _instant(task.finish_date, task.finish_hours)}
        case _:
            return {name: getattr(task, name)}


def _named(branch: Side, side: Side, lineage: UUID) -> tuple[UUID, int]:
    """Give the node of a task and its row, in the branch, or in the side read if it lacks it."""
    held = branch if branch.has(lineage) else side
    node = held.tasks[lineage]
    return node, held.tree.row_number[node]


def _parent(branch: Side, side: Side, lineage: UUID) -> str | None:
    """Give the node, in the branch, of the parent of a task in a side; none at the first level."""
    parent = side.parent(lineage)
    return None if parent is None else str(_named(branch, side, parent)[0])


def _node(branch: Side, side: Side, lineage: UUID, names: Collection[str]) -> Json:
    """Give what a side holds of a task for the fields named, in the shape of a node."""
    found: Json = {}
    facet: Json = {}
    for name in names:
        if name == PARENT:
            found["parent_id"] = _parent(branch, side, lineage)
        else:
            facet.update(_facet(side.task(lineage), name))
    if facet:
        found["task"] = facet
    return found


def task_values(branch: Side, project: Side, lineage: UUID, names: Collection[str]) -> Json | None:
    """Give the two values of the fields a task keeps; none when a side lacks the task."""
    if not names or not (branch.has(lineage) and project.has(lineage)):
        return None
    return {
        "branch": _node(branch, branch, lineage, names),
        "project": _node(branch, project, lineage, names),
    }


def _predecessor(branch: Side, side: Side, pair: Pair) -> Json:
    """Give the link of a pair as a side holds it, its predecessor by its node and row there."""
    link = side.links[pair]
    node, row = _named(branch, side, pair[0])
    return {
        "predecessors": [
            {
                "predecessor_node_id": str(node),
                "predecessor_row_number": row,
                "link_type": link.link_type,
                "lag": {"value": decimal_text(link.lag_value), "unit": link.lag_unit},
            }
        ]
    }


def link_values(branch: Side, project: Side, pair: Pair) -> Json | None:
    """Give the two values of a link the update keeps; none when a side lacks the link."""
    if pair not in branch.links or pair not in project.links:
        return None
    return {
        "branch": _predecessor(branch, branch, pair),
        "project": _predecessor(branch, project, pair),
    }
