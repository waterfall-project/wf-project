# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The lines an import writes, entered in a write of the tree open already, private to the module.

What ``write_lines`` (``interface.lines``) and the re-estimates an import makes in the same write
(``write_remainings``, ``interface.progress``; US-5420) share, kept here so that neither file
offers it to the other modules: the lines named before the write opens (``lines_named``), then
removed, moved, changed and created under its lock (``enter_lines``), the caller replaying the
engine once. The task that bears a line is judged here too (``judge_bearer``, 422
``UNKNOWN_TASK``).

Written by US-1550/L3 and US-3220 in ``interface.lines``, moved by US-5420/L2.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.planning.carrying import bearing, refuse_completed, refuse_provision
from waterfall.core.planning.interface.facets import FacetCreation, FacetWrite, facets
from waterfall.core.planning.shaping import deleted, place, stamp
from waterfall.core.planning.tables import Node
from waterfall.core.planning.tree import LINE
from waterfall.platform.errors import (
    NOT_FOUND,
    VALIDATION_FAILED,
    FieldError,
    NotFoundError,
    UnprocessableError,
)
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping
    from uuid import UUID

    from waterfall.core.planning.interface.facets import FacetHooks
    from waterfall.core.planning.tree import NodeColumns, TaskColumns, Tree
    from waterfall.core.planning.writing import Write

UNKNOWN_TASK = "UNKNOWN_TASK"


@dataclass(frozen=True, slots=True)
class LinesWrite:
    """The lines an import writes in one write of the tree (``write_lines``, US-1550).

    ``moved`` the lines given another task, by the task that receives them, in their order;
    ``changed`` the lines whose facet is written, each with what writes it; ``created`` the lines
    created, each by its task and what its facet sends (``FacetCreation.entry``), in their order;
    ``removed`` the lines deleted, none of them moved nor changed (US-3220), none by default.
    """

    moved: Mapping[UUID, tuple[UUID, ...]]
    changed: Mapping[UUID, Callable[[FacetWrite], None]]
    created: tuple[tuple[UUID, object], ...]
    removed: tuple[UUID, ...] = ()


@dataclass(frozen=True, slots=True)
class LinesNamed:
    """The nodes a write of lines names before it opens: those it creates have their identifier.

    ``created`` each line created: its node, its task, what its facet sends; ``kept`` the nodes the
    write leaves in the structure, ``every`` those it removes before them.
    """

    created: tuple[tuple[UUID, UUID, object], ...]
    removed: tuple[UUID, ...]
    kept: tuple[UUID, ...]

    @property
    def every(self) -> tuple[UUID, ...]:
        """Give every node the write touches, those removed first."""
        return (*self.removed, *self.kept)


def lines_named(lines: LinesWrite) -> LinesNamed:
    """Name the nodes a write of lines touches; a line removed is neither moved nor changed."""
    created = tuple((new_id(), task_id, entry) for task_id, entry in lines.created)
    moving = [node for nodes in lines.moved.values() for node in nodes]
    removed = tuple(dict.fromkeys(lines.removed))
    if not {*moving, *lines.changed}.isdisjoint(removed):
        msg = "a line removed is neither moved nor changed"
        raise ValueError(msg)
    kept = tuple(dict.fromkeys((*moving, *lines.changed, *(node for node, _, _ in created))))
    return LinesNamed(created, removed, kept)


def judge_bearer[N: NodeColumns, T: TaskColumns](tree: Tree[N, T], parent: UUID | None) -> UUID:
    """Refuse a bearer that is no task of the structure (422); give it."""
    if parent is None or parent not in tree.tasks:
        fault = FieldError("/parent_id", UNKNOWN_TASK)
        raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))
    return parent


def bearer_judged(write: Write, parent: UUID | None) -> UUID:
    """Refuse a bearer that is no task of the structure (422), or completed on the main (409)."""
    bearer = judge_bearer(write.tree, parent)
    refuse_completed(write, (bearer,))
    return bearer


def enter_lines(write: Write, lines: LinesWrite, named: LinesNamed) -> tuple[set[UUID], set[UUID]]:
    """Write lines in a write of the tree open already; give the tasks left, and those receiving.

    Under the lock of the structure: a line it does not hold is not found (404), a task that is
    none refused (``UNKNOWN_TASK``), a line removed or moved from a completed task of the main
    structure, or written under one, refused (409 ``task_not_completed``), and a provision line of
    the main structure removed refused, as its deletion is (409 ``line_not_provision``, #4007).
    The lines removed go first, as their deletion takes a line (``delete_node``): their facets by
    the hooks of their kind, their nodes; a line bears no node, as the guard that refuses a task
    among them (``NOT_FOUND``) sees to, so no provision passes to another task, and no summary is
    left without subordinate. The lines moved go after those that stay
    under the task that receives them, in the order given, the lines created after them; the facet
    of each line changed, then created, writes what it sends under its task as the removals and
    the moves leave it. Nothing is judged across lines before the end — the hooks of the kind do
    not judge the lines moved (``FacetHooks.moved``) —: the caller has judged, under the lock of
    the structure, the structure the whole write leaves. The counters are not read: the caller
    holds that lock since it read the structure.
    """
    session, where, tree, act = write.session, write.place, write.tree, write.writer.act
    lined = [*named.removed, *(each for nodes in lines.moved.values() for each in nodes)]
    lined += lines.changed
    if not all(each in tree.nodes and each not in tree.tasks for each in lined):
        raise NotFoundError(NOT_FOUND)
    former = {parent for each in lined if (parent := tree.nodes[each].parent_id) is not None}
    receiving = {*lines.moved, *(task_id for _, task_id, _ in named.created)}
    for task_id in receiving:
        bearer_judged(write, task_id)
    refuse_completed(write, former)
    for each in named.removed:
        refuse_provision(write, each)
    gone = frozenset(named.removed)
    places = _places(tree, lines.moved, gone)
    ranks = {task_id: _last_rank(tree, task_id, places, gone) for task_id in receiving}
    if gone:
        deleted(session, where.project_id, tree, list(named.removed))
    place(write, places, places)
    for node_id, apply in lines.changed.items():
        parent = tree.nodes[node_id].parent_id
        if parent is None:
            raise NotFoundError(NOT_FOUND)
        bearer = bearing(session, where.project_id, tree, parent, is_main=write.facts.is_main)
        apply(FacetWrite(session, where.project_id, where.revision_id, node_id, bearer, act))
        if node_id not in places:
            stamp(tree.nodes[node_id], act)
    hooks = facets()[LINE]
    for node_id, task_id, entry in named.created:
        ranks[task_id] += 1
        _created(write, (node_id, task_id, ranks[task_id]), hooks, entry)
    return former, receiving


def _places(
    tree: Tree, moved: Mapping[UUID, tuple[UUID, ...]], removed: Collection[UUID]
) -> dict[UUID, tuple[UUID | None, int]]:
    """Give the parent and the rank of each line moved, after the lines that stay under its task.

    ``removed`` the lines the write deletes, which stay under no task.
    """
    leaving = {*removed, *(node for nodes in moved.values() for node in nodes)}
    places: dict[UUID, tuple[UUID | None, int]] = {}
    for task_id, nodes in moved.items():
        staying = [tree.nodes[each].rank for each in tree.lines(task_id) if each not in leaving]
        rank = max(staying, default=0)
        for node in nodes:
            rank += 1
            places[node] = (task_id, rank)
    return places


def _last_rank(
    tree: Tree,
    task_id: UUID,
    places: Mapping[UUID, tuple[UUID | None, int]],
    removed: Collection[UUID],
) -> int:
    """Give the last rank of the lines a task bears once the lines removed and moved have gone."""
    staying = (
        tree.nodes[each].rank
        for each in tree.lines(task_id)
        if each not in places and each not in removed
    )
    arrived = (rank for parent, rank in places.values() if parent == task_id)
    return max((*staying, *arrived), default=0)


def _created(write: Write, made: tuple[UUID, UUID, int], hooks: FacetHooks, entry: object) -> None:
    """Create a line under its task at its rank, and have the hooks of its kind write its facet."""
    session, where, tree, act = write.session, write.place, write.tree, write.writer.act
    node_id, task_id, rank = made
    session.add(
        Node(
            project_id=where.project_id,
            id=node_id,
            revision_id=where.revision_id,
            structure_id=where.structure_id,
            lineage_id=node_id,
            kind=LINE,
            parent_id=task_id,
            rank=rank,
            origin_risk_id=None,
            lock_version=1,
            created_at=act.at,
            created_by=act.author,
            updated_at=act.at,
            updated_by=act.author,
        )
    )
    session.flush()
    bearer = bearing(session, where.project_id, tree, task_id, is_main=write.facts.is_main)
    hooks.create(
        FacetCreation(session, where.project_id, where.revision_id, node_id, bearer, entry, act)
    )
