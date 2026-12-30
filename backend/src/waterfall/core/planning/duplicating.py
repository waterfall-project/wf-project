# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The copy of rows copied from a grid of the project, judged then written into a structure.

Private to the planning (US-3990/L1): the paste of rows copied from a grid in inserting
(``PastePreview.source``) copies the nodes the copy names, not their text (WF-IHM-0180; EP-31,
decision 8); ``paste_copying`` keeps its plan and confirms it. The rules are those of the graft of
EP-08, which EP-30 withdrew, in a module of their own:

- **The source.** A structure of the project — main, differential, own estimate of a risk — of any
  of its revisions, marked included, named with its revision; one that is not, or no longer, of the
  project refuses the whole paste (422 ``PASTE_SOURCE_UNKNOWN``). Its nodes are read at the paste,
  not at the copy: a node it no longer holds refuses its row (``PASTE_SOURCE_UNKNOWN``).
- **The rows.** Each node the copy names is a row of the block, in its order. A task carries its
  subordinates and their lines, whether the grid shows them or not; a node named under another node
  named, or named twice, is copied once and is no row of its own. A line named alone goes under the
  active task; the planning, which shows no line, refuses it (``PASTE_KIND_NOT_SHOWN``).
- **The copies.** Nodes created, of a lineage of their own (WF-DAT-0030): a task keeps its label,
  its description, its mode, its duration and its dates — a manual task holds them, the engine
  computes the others —, not started, without attachment to the work breakdown nor identifier of MS
  Project; a line is the estimate's to judge and to write (``FacetHooks.duplicate``), its refusals
  falling on the line, never on its task. A provision line of a risk is not copied (WF-RIS-0010):
  the plan counts it (``PasteMatching.dropped_provisions``).
- **The links.** A link between two tasks copied is copied between their copies; one that leaves
  the copy is not, and the plan counts it (``dropped_links``).
- **The place.** The tasks copied go, in the order of the copy, after the active task and its
  subordinates, under its parent — after the task that bears the active line —; the lines copied
  alone after the active line, or at the end of the lines of the active task, refused as
  ``createNode`` refuses a line under no task (``UNKNOWN_TASK``) or under a completed task of the
  main structure (``STATE_FORBIDS_OPERATION``, ``task_not_completed``). The siblings after them
  move down; the summaries above the tasks copied that keep a completion are started again
  (``closed_above``).
- **Who.** A copy that creates a task writes the columns of a task's own, and asks for
  ``planning.write`` (403, #2775) before any row is judged; one of lines alone, the permission of
  the grid only (#2601).

The preview judges a copy on the tree of the structure as read, the confirmation on it under its
lock, both by ``judged_copy``: the one never promises what the other refuses. The write inserts the
nodes, their tasks and their links in a statement each, and has the kinds write their facets.
"""

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from sqlalchemy import insert, update

from waterfall.core.planning.carrying import (
    STATE_FORBIDS_OPERATION,
    TASK_NOT_COMPLETED,
    bearing,
    borne,
)
from waterfall.core.planning.entries import FIELD_NOT_ACCEPTED
from waterfall.core.planning.interface.facets import BearingTask, calendars_of, facets
from waterfall.core.planning.interface.lines import UNKNOWN_TASK
from waterfall.core.planning.interface.paste_shown import PasteRefusal
from waterfall.core.planning.paste_columns import refuse_written
from waterfall.core.planning.rescheduling import Named
from waterfall.core.planning.shaping import closed_above, reopened
from waterfall.core.planning.tables import Node, Task, TaskLink
from waterfall.core.planning.tree import read_links, read_tree
from waterfall.core.planning.views import COMPLETED, NOT_STARTED, state_of
from waterfall.core.revisions.interface import structure_facts
from waterfall.platform.errors import NotFoundError, UnprocessableError
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from sqlalchemy.orm import Session

    from waterfall.core.history.interface import NodeColumn
    from waterfall.core.planning.interface.nodes import Ground
    from waterfall.core.planning.interface.paste_shown import CopiedRows
    from waterfall.core.planning.tree import Tree
    from waterfall.core.planning.writing import Write

PASTE_SOURCE_UNKNOWN = "PASTE_SOURCE_UNKNOWN"
PASTE_KIND_NOT_SHOWN = "PASTE_KIND_NOT_SHOWN"
PASTE_TARGET_REMOVED = "PASTE_TARGET_REMOVED"
# The columns of a task's own a task copied writes, which ``planning.write`` guards (#2775).
TASK_COPIED = frozenset({"label", "description", "scheduling_mode", "duration", "start", "finish"})
# The parameters of a refusal that has none.
NONE: Mapping[str, Any] = MappingProxyType({})


@dataclass(frozen=True, slots=True)
class Source:
    """The structure rows are copied from, as read at the paste: its tree and its links."""

    tree: Tree
    links: Sequence[TaskLink]


@dataclass(frozen=True, slots=True)
class Aim:
    """Where a copy goes: the active node and its column, the grid that pastes, who pastes.

    ``permissions`` those of whoever pastes, which a copy that creates a task asks
    ``planning.write`` of.
    """

    node_id: UUID
    column: NodeColumn
    grid: str
    permissions: Collection[str]


@dataclass(slots=True)
class Copy:
    """A copy judged on the structure it goes into, nothing written.

    ``rows`` the row of the block each node copied comes by; ``roots`` the nodes the rows copy, in
    their order; ``tasks`` the node created for each task copied, ``lines`` for each line accepted,
    in the order of the copy; ``bearers`` the task each line accepted is created under, as its kind
    is told of it; ``parents`` and ``ranks`` the place of each node created; ``refusals`` those of
    the rows, in their order; ``links`` the links copied; ``dropped_links`` and
    ``dropped_provisions`` what the copy leaves; ``shifted`` the nodes of the structure the copies
    move down, by how many ranks; ``closed`` the summaries started again; ``alone`` the task the
    lines copied alone go under.
    """

    rows: dict[UUID, int] = field(default_factory=dict[UUID, int])
    roots: list[UUID] = field(default_factory=list[UUID])
    tasks: dict[UUID, UUID] = field(default_factory=dict[UUID, UUID])
    lines: dict[UUID, UUID] = field(default_factory=dict[UUID, UUID])
    bearers: dict[UUID, BearingTask] = field(default_factory=dict[UUID, BearingTask])
    parents: dict[UUID, UUID | None] = field(default_factory=dict[UUID, UUID | None])
    ranks: dict[UUID, int] = field(default_factory=dict[UUID, int])
    refusals: list[PasteRefusal] = field(default_factory=list[PasteRefusal])
    links: list[TaskLink] = field(default_factory=list[TaskLink])
    dropped_links: int = 0
    dropped_provisions: int = 0
    shifted: dict[UUID, int] = field(default_factory=dict[UUID, int])
    closed: tuple[UUID, ...] = ()
    alone: UUID | None = None

    @property
    def created(self) -> tuple[UUID, ...]:
        """Give the nodes the copy creates, the tasks first, a parent before its children."""
        return (*self.tasks.values(), *self.lines.values())

    @property
    def accepted(self) -> int:
        """Count the rows that create: a task copied, a line copied alone and accepted."""
        return sum(each in self.tasks or each in self.lines for each in self.roots)

    def refuse(
        self, row: int, code: str, column: str | None = None, params: Mapping[str, Any] = NONE
    ) -> None:
        """Refuse a row, or a node it carries, by a code, its column and its parameters."""
        named = cast("NodeColumn | None", column)
        self.refusals.append(PasteRefusal(row, named, code, dict(params)))


def read_source(session: Session, project_id: UUID, copied: CopiedRows, held: Ground) -> Source:
    """Read the structure rows are copied from: of the project, of the revision the copy names.

    One that is not, or no longer — of another project, the base of a differential, of another
    revision — refuses the whole paste (422 ``PASTE_SOURCE_UNKNOWN``). ``held`` is the structure
    written, as read: copied from itself, it is not read again.
    """
    try:
        facts = structure_facts(session, project_id, copied.structure_id, lock=False)
    except NotFoundError:
        raise UnprocessableError(PASTE_SOURCE_UNKNOWN) from None
    if facts.revision_id != copied.revision_id:
        raise UnprocessableError(PASTE_SOURCE_UNKNOWN)
    written = next(iter(held.tree.nodes.values()), None)
    if written is not None and written.structure_id == facts.structure_id:
        tree = held.tree
    else:
        tree = read_tree(session, project_id, facts.structure_id)
    return Source(tree, read_links(session, project_id, facts.structure_id))


def _selected(copy: Copy, source: Source, copied: CopiedRows, grid: str) -> None:
    """Take the nodes the rows copy, each a row, in the order of the copy.

    A node the source no longer holds refuses its row; a node named under another node named, or
    named twice, is no row of its own; a line is refused by the planning, which shows none; a
    provision line is left, counted.
    """
    tree = source.tree
    named = set(copied.node_ids) & tree.nodes.keys()
    seen: set[UUID] = set()
    for row, node_id in enumerate(copied.node_ids):
        if node_id in seen:
            continue
        seen.add(node_id)
        if node_id not in tree.nodes:
            copy.refuse(row, PASTE_SOURCE_UNKNOWN)
        elif node_id in copy.rows or named.intersection(tree.ancestors(node_id)):
            continue
        elif node_id not in tree.tasks and grid == "planning":
            copy.refuse(row, PASTE_KIND_NOT_SHOWN)
        elif node_id in tree.provisions:
            copy.dropped_provisions += 1
        else:
            copy.rows[node_id] = row
            copy.roots.append(node_id)


def _carried(copy: Copy, source: Source) -> list[UUID]:
    """Give the lines to copy, in the order of the copy: those of the tasks copied, those alone.

    Each task copied, its subordinates included, gets the node of its copy; each node under it the
    row of the task named; a provision line is left, counted.
    """
    tree = source.tree
    lines: list[UUID] = []
    for root in copy.roots:
        if root not in tree.tasks:
            lines.append(root)
            continue
        for node_id in tree.subtree(root):
            copy.rows[node_id] = copy.rows[root]
            if node_id in tree.tasks:
                copy.tasks[node_id] = new_id()
            elif node_id in tree.provisions:
                copy.dropped_provisions += 1
            else:
                lines.append(node_id)
    return lines


def _copied_bearers(
    session: Session, held: tuple[Ground, UUID], copy: Copy, source: Source, tasks: set[UUID]
) -> dict[UUID, BearingTask]:
    """Give each task copied that bears lines as its kind is told of the task that bears a copy.

    The task as it stands in the source, on its calendar there, its node the copy's, not started,
    of the revision written, whose rates price the lines.
    """
    ground, revision_id = held
    calendars = calendars_of(session, ground.project_id, tasks)
    return {
        task: replace(
            borne(source.tree, task, calendars[task], is_main=ground.is_main),
            task_id=copy.tasks[task],
            revision_id=revision_id,
            progress=NOT_STARTED,
        )
        for task in tasks
    }


def _alone_bearer(
    session: Session, ground: Ground, target: UUID, copy: Copy
) -> BearingTask | tuple[str, dict[str, object]]:
    """Give the task the lines copied alone go under — the active one, the active line's —.

    Or why they are refused, as ``createNode`` refuses a line: no task bears the active line
    (``UNKNOWN_TASK``), or the task is completed on the main structure (``task_not_completed``,
    #1767).
    """
    tree = ground.tree
    task = target if target in tree.tasks else tree.nodes[target].parent_id
    if task is None:
        return UNKNOWN_TASK, {}
    if ground.is_main and state_of(tree, task).progress == COMPLETED:
        return STATE_FORBIDS_OPERATION, {"missing_condition": TASK_NOT_COMPLETED}
    copy.alone = task
    return bearing(session, ground.project_id, tree, task, is_main=ground.is_main)


def _bearers(
    session: Session, held: tuple[Ground, UUID, UUID], copy: Copy, source: Source
) -> dict[UUID, BearingTask]:
    """Give, for each line to copy, in the order of the copy, the task that will bear its copy.

    A line of a task copied goes under its copy, a line alone under the active task; one that
    cannot is refused with its place, and has none.
    """
    ground, revision_id, target = held
    tree = source.tree
    lines = _carried(copy, source)
    alone = [each for each in lines if each in copy.roots]
    parents = {each: cast("UUID", tree.nodes[each].parent_id) for each in lines}
    told = _copied_bearers(
        session,
        (ground, revision_id),
        copy,
        source,
        {parents[each] for each in lines if each not in alone},
    )
    bearers = {each: told[parents[each]] for each in lines if each not in alone}
    if alone:
        found = _alone_bearer(session, ground, target, copy)
        for each in alone:
            if isinstance(found, tuple):
                copy.refuse(copy.rows[each], found[0], None, found[1])
            else:
                bearers[each] = found
    return {each: bearers[each] for each in lines if each in bearers}


def _judged(session: Session, held: tuple[Ground, UUID, UUID], copy: Copy, source: Source) -> None:
    """Judge the lines to copy by the hooks of their kind, and keep those accepted.

    Each is judged under the task that will bear its copy (``FacetHooks.duplicate``), every refusal
    of a line falling on the row that carries it; a kind without hooks by ``FIELD_NOT_ACCEPTED``.
    """
    ground = held[0]
    asked: dict[str, dict[UUID, tuple[UUID, BearingTask]]] = {}
    for each, bearer in _bearers(session, held, copy, source).items():
        asked.setdefault(source.tree.nodes[each].kind, {})[each] = (new_id(), bearer)
    for kind, lines in asked.items():
        hooks = facets().get(kind)
        if hooks is None:
            for each in lines:
                copy.refuse(copy.rows[each], FIELD_NOT_ACCEPTED)
            continue
        for each, refusals in hooks.duplicate(session, ground.project_id, lines, None).items():
            for refusal in refusals:
                copy.refuse(copy.rows[each], refusal.code, refusal.column, refusal.params)
            if not refusals:
                copy.lines[each], copy.bearers[each] = lines[each]
    if not any(each in copy.lines for each in copy.roots):
        copy.alone = None


def _linked(copy: Copy, source: Source) -> None:
    """Take the links between two tasks copied; count those that leave the copy."""
    for link in source.links:
        ends = (link.predecessor_id in copy.tasks, link.successor_id in copy.tasks)
        if all(ends):
            copy.links.append(link)
        elif any(ends):
            copy.dropped_links += 1


def _placed_roots(copy: Copy, tree: Tree, target: UUID) -> None:
    """Place the tasks and the lines the rows copy, and take the nodes of the structure they move.

    The tasks after the active task and its subordinates — after the task that bears the active
    line, at the end of the first level when none does —, under its parent; the lines alone after
    the active line, or at the end of the lines of the active task.
    """
    tasks = [copy.tasks[each] for each in copy.roots if each in copy.tasks]
    if tasks:
        anchor = target if target in tree.tasks else tree.nodes[target].parent_id
        parent = None if anchor is None else tree.nodes[anchor].parent_id
        siblings = tree.subtasks(parent)
        last = max((tree.nodes[each].rank for each in siblings), default=0)
        first = last + 1 if anchor is None else tree.nodes[anchor].rank + 1
        copy.shifted |= {each: len(tasks) for each in siblings if tree.nodes[each].rank >= first}
        copy.closed = closed_above(tree, parent)
        for rank, each in enumerate(tasks, start=first):
            copy.parents[each], copy.ranks[each] = parent, rank
    lines = [copy.lines[each] for each in copy.roots if each in copy.lines]
    if lines and copy.alone is not None:
        task = copy.alone
        held = tree.lines(task)
        if target in held:
            first = tree.nodes[target].rank + 1
        else:
            first = max((tree.nodes[each].rank for each in held), default=0) + 1
        copy.shifted |= {each: len(lines) for each in held if tree.nodes[each].rank >= first}
        for rank, each in enumerate(lines, start=first):
            copy.parents[each], copy.ranks[each] = task, rank


def _placed_below(copy: Copy, source: Source) -> None:
    """Place the nodes under a task copied under its copy, ranked anew in their order there.

    Of each kind, the subtasks and the lines, a line left out not counted.
    """
    tree = source.tree
    for task, made in copy.tasks.items():
        tasks = [copy.tasks[each] for each in tree.subtasks(task) if each in copy.tasks]
        lines = [copy.lines[each] for each in tree.lines(task) if each in copy.lines]
        for below in (tasks, lines):
            for rank, each in enumerate(below, start=1):
                copy.parents[each], copy.ranks[each] = made, rank


def judged_copy(
    session: Session, held: tuple[Ground, UUID], aim: Aim, copied: CopiedRows, source: Source
) -> Copy:
    """Judge a copy on the structure it goes into, ``held`` with its revision; nothing written.

    Aimed at a node a differential removes, which its tree does not hold, the copy is refused whole
    (``PASTE_TARGET_REMOVED``, one refusal, row 0, the active column), no row judged (#1361). A
    copy that creates a task is refused to whoever does not hold ``planning.write`` (403, #2775),
    before any line is judged.
    """
    ground, revision_id = held
    copy = Copy()
    if aim.node_id not in ground.tree.nodes:
        copy.refuse(0, PASTE_TARGET_REMOVED, aim.column)
        return copy
    _selected(copy, source, copied, aim.grid)
    if any(each in source.tree.tasks for each in copy.roots):
        refuse_written(set(TASK_COPIED), aim.permissions)
    _judged(session, (ground, revision_id, aim.node_id), copy, source)
    _linked(copy, source)
    _placed_roots(copy, ground.tree, aim.node_id)
    _placed_below(copy, source)
    copy.refusals.sort(key=lambda each: each.row)
    return copy


def named(copy: Copy, source: Source, tree: Tree) -> dict[UUID, Named]:
    """Name, by task, what a copy beyond the horizon is refused for (#3624).

    A task created by its label, its node null, and the row that copies it; the active task the
    lines alone go under by its node and the row of the first of them.
    """
    every = {
        made: Named(None, source.tree.tasks[task].label, copy.rows[task])
        for task, made in copy.tasks.items()
    }
    lines = [each for each in copy.roots if each in copy.lines]
    if lines and copy.alone is not None:
        every[copy.alone] = Named(copy.alone, tree.tasks[copy.alone].label, copy.rows[lines[0]])
    return every


def _shift(write: Write, shifted: dict[UUID, int]) -> None:
    """Move the nodes of the structure the copies follow down, a statement by step, each counted."""
    session, place, act = write.session, write.place, write.writer.act
    for by in sorted(set(shifted.values())):
        session.execute(
            update(Node)
            .where(
                Node.project_id == place.project_id,
                Node.id.in_([each for each, moved in shifted.items() if moved == by]),
            )
            .values(
                rank=Node.rank + by,
                lock_version=Node.lock_version + 1,
                updated_at=act.at,
                updated_by=act.author,
            )
            .execution_options(synchronize_session=False)
        )


def _node(write: Write, copy: Copy, made: UUID, kind: str) -> dict[str, object]:
    """Give the node a copy creates, at its first version, of a lineage of its own (WF-DAT-0030)."""
    place, act = write.place, write.writer.act
    return {
        "project_id": place.project_id,
        "id": made,
        "revision_id": place.revision_id,
        "structure_id": place.structure_id,
        "lineage_id": made,
        "kind": kind,
        "parent_id": copy.parents[made],
        "rank": copy.ranks[made],
        "origin_risk_id": None,
        "lock_version": 1,
        "created_at": act.at,
        "created_by": act.author,
        "updated_at": act.at,
        "updated_by": act.author,
    }


def _task(write: Write, task: Task, made: UUID) -> dict[str, object]:
    """Give the facet of a task copied: what was entered of it, not started, unattached."""
    place = write.place
    return {
        "project_id": place.project_id,
        "node_id": made,
        "revision_id": place.revision_id,
        "structure_id": place.structure_id,
        "kind": task.kind,
        "label": task.label,
        "description": task.description,
        "scheduling_mode": task.scheduling_mode,
        "duration_value": task.duration_value,
        "duration_unit": task.duration_unit,
        "start_date": task.start_date,
        "start_hours": task.start_hours,
        "finish_date": task.finish_date,
        "finish_hours": task.finish_hours,
        "progress": NOT_STARTED,
        "started_on": None,
        "completed_on": None,
        "external_id": None,
        "order_item_id": None,
        "work_package_id": None,
        "total_float_days": None,
        "is_critical": False,
    }


def _link(write: Write, copy: Copy, link: TaskLink) -> dict[str, object]:
    """Give a link copied, between the copies of its two tasks, under an identifier of its own."""
    place = write.place
    return {
        "project_id": place.project_id,
        "id": new_id(),
        "revision_id": place.revision_id,
        "structure_id": place.structure_id,
        "predecessor_id": copy.tasks[link.predecessor_id],
        "successor_id": copy.tasks[link.successor_id],
        "link_type": link.link_type,
        "lag_value": link.lag_value,
        "lag_unit": link.lag_unit,
        "in_conflict": False,
    }


def write_copy(write: Write, copy: Copy, source: Source) -> None:
    """Write a copy judged under the lock of the structure: its nodes, tasks, links and facets.

    The summaries above the tasks copied that keep a completion are started again, the nodes after
    the copies moved down, then the nodes inserted, a parent before its children, their tasks and
    their links, a statement each; the kinds write the facets of the lines accepted, their nodes
    flushed (``FacetHooks.duplicate``).
    """
    session, act, tree = write.session, write.writer.act, source.tree
    reopened(write.tree, copy.closed, act)
    _shift(write, copy.shifted)
    nodes = [_node(write, copy, made, tree.nodes[task].kind) for task, made in copy.tasks.items()]
    nodes += [_node(write, copy, made, tree.nodes[line].kind) for line, made in copy.lines.items()]
    session.execute(insert(Node), nodes)
    if copy.tasks:
        tasks = [_task(write, tree.tasks[task], made) for task, made in copy.tasks.items()]
        session.execute(insert(Task), tasks)
    if copy.links:
        session.execute(insert(TaskLink), [_link(write, copy, each) for each in copy.links])
    session.flush()
    asked: dict[str, dict[UUID, tuple[UUID, BearingTask]]] = {}
    for line, made in copy.lines.items():
        asked.setdefault(tree.nodes[line].kind, {})[line] = (made, copy.bearers[line])
    for kind, lines in asked.items():
        facets()[kind].duplicate(session, write.place.project_id, lines, act)
