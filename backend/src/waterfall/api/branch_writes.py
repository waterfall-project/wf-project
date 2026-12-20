# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a write of a branch gives back: its nodes numbered and marked (US-4920, #6458).

On a branch — a differential, the own estimate of a risk —, each node of ``nodes`` and of
``ancestors`` of a write (``NodesWritten``) carries its difference and the values of its base
(``difference``, ``changes``, ``base``), judged as the read of the branch judges them, but on the
presence of the node in the base and on its own values alone, entered or computed: a summary
carries the mark of its amounts and of its dates. The mark of a node modified by its content alone
is not given here — the contract has the next read judge it —: such a node is ``unchanged``,
without base. The nodes of the base a write removes — a deletion, an undoing, a redoing — are
given back in ``nodes``, at the place they had, ``removed`` and read-only, as the read returns
them, with what the union holds under them; a node the branch had added, which its base does not
carry, is not, gone.

The marks are taken from the reading the numbering of the write already makes (``branch_read``):
the union of the branch and of its base, read whole once, numbers the nodes given back and marks
them; nothing else is read. Off a branch, nothing changes: the body is the one written.
"""

from typing import TYPE_CHECKING, Any

from waterfall.api.contract.models import NodeDifference
from waterfall.api.numbering import branch_read, renumbered
from waterfall.api.wire import base_body
from waterfall.core.estimate.interface import rows_read

if TYPE_CHECKING:
    from collections.abc import Collection
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.interface import ComparedNode, Comparison, Written
    from waterfall.core.planning.interface import Place

MODIFIED = NodeDifference.modified.value
REMOVED = NodeDifference.removed.value
UNCHANGED = NodeDifference.unchanged.value


def branch_written(
    session: Session,
    place: Place,
    body: dict[str, Any],
    deleted: Collection[UUID],
    written: Written,
) -> dict[str, Any]:
    """Give what a write of a branch gives back (``NodesWritten``) numbered and marked.

    ``body`` what the write gives back, as ``NodesWritten`` writes it; ``deleted`` the lineages of
    the nodes it deleted; ``written`` how a node is written whole, which the union compares, and
    which writes a node removed. A structure that is no branch gives the body as it is.
    """
    found = branch_read(session, place, written)
    if found is None:
        return body
    renumbered(body, rows_read(found))
    at = {str(each.view.node_id): each for each in found.items}
    for node in [*body["nodes"], *body["ancestors"]]:
        held = at.get(node["node_id"])
        if held is not None:
            node.update(_mark(held))
    removed = _removed(found, deleted)
    if removed:
        rank = {each: place for place, each in enumerate(at)}
        given = [*body["nodes"], *({**written(each.view), **_mark(each)} for each in removed)]
        body["nodes"] = sorted(given, key=lambda node: rank.get(node["node_id"], len(rank)))
    return body


def _mark(node: ComparedNode) -> dict[str, Any]:
    """Give the mark of a node, judged on its presence in the base and on its own values alone.

    A node modified by its content alone — none of its values differs — is ``unchanged`` in the
    answer of a write, without base: the next read judges it (#6458).
    """
    if node.difference == MODIFIED and not node.changes:
        return {"difference": UNCHANGED, "changes": [], "base": None}
    return {
        "difference": node.difference,
        "changes": list(node.changes),
        "base": base_body(node.base, None),
    }


def _removed(found: Comparison, deleted: Collection[UUID]) -> list[ComparedNode]:
    """Give the nodes of the base a write removes, at their place, in the order of the union.

    Those of the lineages it deleted, and every node the union holds under them, removed before
    and now under a node removed.
    """
    lineages = set(deleted)
    held: set[UUID] = set()
    found_nodes: list[ComparedNode] = []
    for each in found.items:
        view = each.view
        if each.difference != REMOVED:
            continue
        if view.lineage_id in lineages or view.parent_id in held:
            held.add(view.node_id)
            found_nodes.append(each)
    return found_nodes
