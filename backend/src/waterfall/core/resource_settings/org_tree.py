# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tree of the organisation as a pure calculation (WF-REF-0070): levels, order, ancestors.

The depth of a node is never stored: it is resolved here from the parents, at each reading. The
order of the siblings is their rank, stored, which a node takes after the sibling it is placed
after (US-4590). The functions take values and give values, with no database: the module reads the
rows, these arrange them.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from uuid import UUID


@dataclass(frozen=True, slots=True)
class Branch:
    """What the tree knows of a node: where it hangs, and the rank its siblings are ordered by."""

    node_id: UUID
    parent_id: UUID | None
    rank: int


def levels_of(branches: Iterable[Branch]) -> dict[UUID, int]:
    """Resolve the depth of every node: 1 for a root, its parent's plus one for the others.

    A node whose parent is not among those given is a root, so is one on a loop, which a tree
    never holds (the service refuses it, under its lock).
    """
    parents = {branch.node_id: branch.parent_id for branch in branches}
    resolved: dict[UUID, int] = {}
    for start in parents:
        path: list[UUID] = []
        node: UUID | None = start
        while node is not None and node in parents and node not in resolved and node not in path:
            path.append(node)
            node = parents[node]
        base = resolved.get(node, 0) if node is not None else 0
        for position, each in enumerate(reversed(path), start=1):
            resolved[each] = base + position
    return resolved


def in_tree_order(branches: Iterable[Branch]) -> list[Branch]:
    """Order the nodes depth first: each followed by its descendants (WF-REF-0070).

    The children of a parent, and the roots among themselves, by rank (US-4590), then by
    identifier so that two nodes of one rank — none under one parent — keep a fixed order.
    """
    every = list(branches)
    known = {branch.node_id for branch in every}
    children: dict[UUID | None, list[Branch]] = {}
    for branch in every:
        key = branch.parent_id if branch.parent_id in known else None
        children.setdefault(key, []).append(branch)
    for siblings in children.values():
        siblings.sort(key=lambda each: (each.rank, each.node_id))
    ordered: list[Branch] = []
    pending = list(reversed(children.get(None, [])))
    while pending:
        branch = pending.pop()
        ordered.append(branch)
        pending.extend(reversed(children.get(branch.node_id, [])))
    return ordered


def ranks_placed(siblings: Sequence[Branch], placed: UUID, at: int) -> dict[UUID, int]:
    """Give the rank of a node placed among its siblings, and those of the siblings it shifts.

    ``siblings`` are the others under the parent, in their order, and ``at`` the index the node
    takes among them: 0 at their head, their count after the last. A sibling keeps its rank unless
    the node, or a sibling it shifted, takes it, then it follows: the ranks stay positive, unique
    and in order, and as few rows as can be are written. The node placed is always given.
    """
    before = siblings[:at]
    rank = before[-1].rank + 1 if before else 1
    changes = {placed: rank}
    for sibling in siblings[at:]:
        rank = max(sibling.rank, rank + 1)
        if rank != sibling.rank:
            changes[sibling.node_id] = rank
    return changes


def with_ancestors(branches: Iterable[Branch], kept: Collection[UUID]) -> set[UUID]:
    """Give the nodes ``kept`` and all their ancestors, for a tree read without a hole."""
    parents = {branch.node_id: branch.parent_id for branch in branches}
    retained: set[UUID] = set()
    for start in kept:
        node: UUID | None = start
        while node is not None and node in parents and node not in retained:
            retained.add(node)
            node = parents[node]
    return retained


def is_within(parents: Mapping[UUID, UUID | None], node_id: UUID, ancestor: UUID) -> bool:
    """Tell whether a node is the ``ancestor`` itself or one of its descendants."""
    seen: set[UUID] = set()
    node: UUID | None = node_id
    while node is not None and node not in seen:
        if node == ancestor:
            return True
        seen.add(node)
        node = parents.get(node)
    return False
