# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The rows of a differential as the API numbers them (WF-REV-0080, WF-REV-0100).

A differential is read as the tree it holds, each node its base has and it lacks returned in its
place, read-only (US-3050): ``row_number``, ``level`` and ``position`` count that
tree, the removed nodes included (``Node``), and the number of a predecessor is as well the row of
the whole structure (``Predecessor``). The tree the planning reads of a differential does not hold
the removed nodes, so that it numbers the nodes without them: this module is the one place that
gives the rows of the tree returned (``rows_read``, of the estimate, from the reading ``listNodes``
makes, ``branch_read``), and every operation that names a row of a differential takes them here:
``resolveRowNumber``, the numbers of the nodes a write gives back, those of the dependencies of
a computed value, the anchor of a paste. A structure that is no differential has none of its own:
``None``.
"""

from typing import TYPE_CHECKING, Any

from waterfall.core.estimate.interface import read_differential, rows_read
from waterfall.core.planning.interface import (
    NodeFilters,
    Place,
    describe_row,
    resolve_row_number,
)
from waterfall.core.revisions.interface import (
    branch_base,
    pruned_against,
    read_against_base,
    structure_facts,
)
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from collections.abc import Collection
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.comparing import Written
    from waterfall.core.estimate.interface import Comparison, DifferentialRow
    from waterfall.core.planning.interface import RowResolution


def branch_read(session: Session, place: Place, written: Written) -> Comparison | None:
    """Read whole a structure read against its base, no filter retaining a part of it; else none.

    A differential of the revision, or the own estimate of a risk whole or pruned (EP-30, US-4890):
    what its rows are taken from, and the marks of the nodes a write of it gives back (US-4920).
    ``written`` how the reader writes a node whole, whose values the union compares. An unknown
    structure is not found (404).
    """
    facts = structure_facts(session, place.project_id, place.structure_id, lock=False)
    if facts.revision_id != place.revision_id:
        return None
    if not read_against_base(session, place.project_id, facts):
        return None
    return read_differential(session, place, NodeFilters(), None, written)


def rows_of(session: Session, place: Place, written: Written) -> tuple[DifferentialRow, ...] | None:
    """Give the rows a structure is read as when it is read against its base; else none.

    A differential of the revision, or the own estimate of a risk (``branch_read``).
    """
    found = branch_read(session, place, written)
    return None if found is None else rows_read(found)


def removed_in(rows: tuple[DifferentialRow, ...] | None) -> Collection[UUID]:
    """Give the nodes a differential removes, which its tree does not hold."""
    return () if rows is None else tuple(each.node_id for each in rows if each.removed)


def resolved(session: Session, place: Place, row_number: int, written: Written) -> RowResolution:
    """Give the node of a row of a structure (``resolveRowNumber``), in the numbering it is read in.

    A differential is numbered with the nodes it removes in their place: the row of one is that of
    the node of its base, described there (US-3050), or, for an own estimate pruned, of the main
    structure it is exact against (US-3070/L4). Beyond its last row, not found (404).
    """
    rows = rows_of(session, place, written)
    if rows is None:
        return resolve_row_number(session, place, row_number)
    row = next((each for each in rows if each.row_number == row_number), None)
    if row is None:
        raise NotFoundError(NOT_FOUND)
    holder = place
    if row.removed:
        holder = _removed_holder(session, place)
    return describe_row(session, holder, row.node_id, row_number)


def _removed_holder(session: Session, place: Place) -> Place:
    """Give the structure the removed nodes of a structure read as a diff are read from.

    The base of a differential, or of an own estimate whole or pruned against it (US-4890); the main
    structure of the marked revision an own estimate pruned names (EP-30, US-3070/L4).
    """
    base_id = branch_base(session, place.project_id, place.structure_id)
    if base_id is not None:
        return Place(place.project_id, place.revision_id, base_id)
    against = pruned_against(session, place.project_id, place.structure_id)
    if against is None:
        raise NotFoundError(NOT_FOUND)
    return Place(place.project_id, *against)


def renumbered(body: dict[str, Any], rows: tuple[DifferentialRow, ...]) -> dict[str, Any]:
    """Give the nodes a write returns (``nodes``, ``ancestors``) the rows the differential reads.

    Their ``row_number``, ``level`` and ``position``, and the ``predecessor_row_number`` of each of
    their links; a node the read no longer holds, deleted, keeps what the write gave it.
    """
    at = {str(each.node_id): each for each in rows}
    for node in [*body["nodes"], *body["ancestors"]]:
        row = at.get(node["node_id"])
        if row is not None:
            node["row_number"], node["level"], node["position"] = (
                row.row_number,
                row.level,
                row.position,
            )
        for link in node["predecessors"]:
            before = at.get(link["predecessor_node_id"])
            if before is not None:
                link["predecessor_row_number"] = before.row_number
    return body
