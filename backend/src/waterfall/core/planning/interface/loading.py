# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tasks of the witness: a revision's tree reconciled with the one the witness describes.

``load_tasks`` is what the loader of the witness asks of the planning for a revision it has just
opened (EP-06, "Le chargeur du témoin"): the structure of the revision holds what the copy gave it,
and the witness says what it must hold. The two are reconciled by lineage, the structure locked:

- a task the copy gave and the witness does not describe is deleted, with its subtree;
- a task both hold, under the identifier the witness imposes, is changed in place;
- a task both hold under another identifier — the copy draws its own — is deleted and written
  again at the identifier imposed, its lineage kept;
- a task only the witness describes is created, at its identifier and under its lineage.

The links are then replaced by those described, the planning start of the structure written, the
engine replayed on the whole structure — the dates are those it computes — and the states laid, a
leaf at a time (``load_progress``). The reconciliation gives back the tasks whose computed dates
are not the ones described. Every row bears the act that is given, whose instant the witness
imposes (``Act.at``).

Both add, instead, what the witness describes to what a structure holds when asked (``additive``):
the own estimate of a risk, a copy of the main structure to which the witness adds what it
designates (EP-30, US-3070/L3).

``load_line_nodes`` does the same for the lines of the revision (EP-07, "Le chargeur du témoin"),
once the tasks are written: the lines the copy gave are deleted, kept or created by lineage, at the
identifiers the witness imposes, their facets written by the hooks of the kind ``estimate_line``;
the engine is replayed once and the lines of the tasks priced again on the dates it computes. The
lines of provision are none of the witness's: a risk creates them (WF-RIS-0010), and they stay as
they are, after the lines described of their task (EP-08, US-2650/L1).

A file of its own: ``nodes`` holds the reading and the writes of the tree, and a source file stops
at a thousand lines.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import delete, insert
from sqlalchemy.orm.attributes import flag_modified

from waterfall.core.planning.carrying import borne
from waterfall.core.planning.interface.facets import (
    FacetCreation,
    FacetWrite,
    calendars_of,
    facets,
)
from waterfall.core.planning.interface.progress import ProgressLoad, load_progress
from waterfall.core.planning.rescheduling import Holding, replayed
from waterfall.core.planning.scheduling import WorkInstant
from waterfall.core.planning.shaping import deleted
from waterfall.core.planning.tables import Node, Task, TaskLink
from waterfall.core.planning.tallying import provision_lines
from waterfall.core.planning.tree import LINE, TASK, read_tree
from waterfall.core.planning.views import NOT_STARTED
from waterfall.core.planning.writing import facts_of, hold_before_lock, judge_revision
from waterfall.core.revisions.interface import write_structure

if TYPE_CHECKING:
    from collections.abc import Collection
    from datetime import date
    from decimal import Decimal

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface.facets import BearingTask
    from waterfall.core.planning.scheduling import Duration
    from waterfall.core.planning.tree import Tree
    from waterfall.core.planning.writing import Place
    from waterfall.platform.audit import Act

# The rank a task kept is moved to while the ranks are laid again: no sibling holds it.
_ASIDE = 1_000_000
_LINK_NAMESPACE = uuid5(NAMESPACE_URL, "https://waterfall.example/witness/task_link")


@dataclass(frozen=True, slots=True)
class LinkLoad:
    """A link the witness describes, by the lineage of its predecessor."""

    predecessor_lineage_id: UUID
    link_type: str
    lag_value: Decimal
    lag_unit: str


@dataclass(frozen=True, slots=True)
class TaskLoad:
    """A task as the witness describes it: its identifiers, its place, its facet, its state.

    ``position`` orders the siblings; the dates ``start`` and ``finish`` are those the witness
    expects, which an automatic task is placed at by the engine and a manual one keeps.
    """

    node_id: UUID
    lineage_id: UUID
    parent_lineage_id: UUID | None
    position: int
    label: str
    description: str | None
    scheduling_mode: str
    duration: Duration
    start: WorkInstant
    finish: WorkInstant
    work_package_id: UUID | None
    order_item_id: UUID | None
    links: tuple[LinkLoad, ...]
    progress: str
    started_on: date | None
    completed_on: date | None


class ParentageLoopError(ValueError):
    """The tasks described have a parentage that loops on itself."""

    def __init__(self, lineage_id: UUID) -> None:
        super().__init__(f"the parentage of task {lineage_id} loops on itself")


class ParentAbsentError(ValueError):
    """A task described has a parent that the tasks described do not hold."""

    def __init__(self, lineage_id: UUID, parent_lineage_id: UUID) -> None:
        super().__init__(
            f"task {lineage_id} has the parent {parent_lineage_id}, which is not described"
        )


@dataclass(frozen=True, slots=True)
class TasksLoad:
    """What the witness describes of a structure: its planning start, its tasks, in any order.

    ``additive`` the tasks described are added to what the structure holds, reconciled by their
    lineage alone, after their siblings that are not described, the others left as they are and
    the planning start too: the own estimate of a risk, the copy of the main structure, to which
    the witness adds what it designates (EP-30, US-3070/L3).
    """

    planning_start_on: date
    tasks: tuple[TaskLoad, ...]
    additive: bool = False


@dataclass(frozen=True, slots=True)
class DatesDisagreeing:
    """A task whose dates the engine computed other than the witness describes them."""

    lineage_id: UUID
    label: str
    described: tuple[WorkInstant, WorkInstant]
    computed: tuple[WorkInstant, WorkInstant]


def _stale(tree: Tree, described: dict[UUID, TaskLoad], *, additive: bool = False) -> list[UUID]:
    """Name the tasks the copy gave that the witness does not hold as described, subtrees too.

    ``additive`` a task not described stays, only one described under another identifier goes.
    """
    stale: set[UUID] = set()
    for node_id in tree.order:
        node = tree.nodes[node_id]
        if node.kind != TASK:
            continue
        found = described.get(node.lineage_id)
        if found is None and additive and node.parent_id not in stale:
            continue
        if found is None or found.node_id != node_id or node.parent_id in stale:
            stale.add(node_id)
    return [each for each in tree.order if each in stale]


def _after(tree: Tree, others: Collection[UUID]) -> dict[UUID | None, int]:
    """Give the last rank of the nodes an additive load leaves, under each parent, by its node.

    What the nodes it adds under the same parent are ranked after.
    """
    last: dict[UUID | None, int] = {}
    for each in others:
        node = tree.nodes[each]
        last[node.parent_id] = max(last.get(node.parent_id, 0), node.rank)
    return last


def _ranks(tasks: tuple[TaskLoad, ...]) -> dict[UUID, int]:
    """Give the rank of each task among its siblings, by lineage: the order of their positions."""
    siblings: dict[UUID | None, list[TaskLoad]] = {}
    for task in tasks:
        siblings.setdefault(task.parent_lineage_id, []).append(task)
    return {
        task.lineage_id: rank
        for found in siblings.values()
        for rank, task in enumerate(sorted(found, key=lambda each: each.position), start=1)
    }


def _stamp(act: Act) -> dict[str, object]:
    """Give the audit columns of a row written by the act."""
    return {
        "created_at": act.at,
        "created_by": act.author,
        "updated_at": act.at,
        "updated_by": act.author,
    }


def _parents_first(
    tasks: tuple[TaskLoad, ...], held: Collection[UUID] = frozenset()
) -> list[TaskLoad]:
    """Give the tasks with each parent before its children, in the order described otherwise.

    ``held`` the lineages of the tasks an additive load leaves in the structure, which a task
    described may go under (EP-30, US-3150/L1).
    """
    by_lineage = {each.lineage_id: each for each in tasks}
    depths: dict[UUID, int] = {}

    def depth(each: TaskLoad) -> int:
        chain: list[TaskLoad] = []
        current: TaskLoad | None = each
        while current is not None and current.lineage_id not in depths:
            if len(chain) >= len(tasks):
                # The walk went further than the tasks are many: current is in the cycle.
                raise ParentageLoopError(current.lineage_id)
            chain.append(current)
            parent_id = current.parent_lineage_id
            if parent_id in held and parent_id not in by_lineage:
                parent_id = None
            if parent_id is not None and parent_id not in by_lineage:
                raise ParentAbsentError(current.lineage_id, parent_id)
            current = None if parent_id is None else by_lineage[parent_id]
        base = -1 if current is None else depths[current.lineage_id]
        for step, found in enumerate(reversed(chain), start=1):
            depths[found.lineage_id] = base + step
        return depths[each.lineage_id]

    return sorted(tasks, key=depth)


def _reconciled(session: Session, place: Place, load: TasksLoad, act: Act) -> None:
    """Delete, change and create the tasks of the structure so that it holds those described."""
    project_id = place.project_id
    described = {each.lineage_id: each for each in load.tasks}
    tree = read_tree(session, project_id, place.structure_id)
    stale = _stale(tree, described, additive=load.additive)
    if stale:
        deleted(session, project_id, tree, stale)
        session.flush()
    gone = set(stale)
    held = {node_id for node_id, node in tree.nodes.items() if node.kind == TASK} - gone
    nodes = {each.lineage_id: each.node_id for each in load.tasks}
    others = {each for each in held if tree.nodes[each].lineage_id not in described}
    if not load.additive:
        others = set[UUID]()
    for node_id in held - others:
        tree.nodes[node_id].rank += _ASIDE
    session.flush()
    ranks = _ranks(load.tasks)
    # An additive load may add a task under one it leaves as it is: its parent, by its lineage.
    nodes = {tree.nodes[each].lineage_id: each for each in others} | nodes
    if others:
        # Added after the siblings the load leaves as they are.
        last = _after(tree, others)
        for each in load.tasks:
            parent = None if each.parent_lineage_id is None else nodes[each.parent_lineage_id]
            ranks[each.lineage_id] += last.get(parent, 0)
    created: list[dict[str, object]] = []
    task_rows: list[dict[str, object]] = []
    held_lineages = {tree.nodes[each].lineage_id for each in others}
    for each in _parents_first(load.tasks, held_lineages):
        parent = None if each.parent_lineage_id is None else nodes[each.parent_lineage_id]
        facet = {
            "label": each.label,
            "description": each.description,
            "scheduling_mode": each.scheduling_mode,
            "duration_value": each.duration.value,
            "duration_unit": each.duration.unit,
            "start_date": each.start.day,
            "start_hours": each.start.hours,
            "finish_date": each.finish.day,
            "finish_hours": each.finish.hours,
            "progress": NOT_STARTED,
            "started_on": None,
            "completed_on": None,
            "order_item_id": each.order_item_id,
            "work_package_id": each.work_package_id,
        }
        if each.node_id in held:
            node = tree.nodes[each.node_id]
            node.parent_id, node.rank = parent, ranks[each.lineage_id]
            node.lock_version += 1
            node.updated_at, node.updated_by = act.at, act.author
            for column, value in facet.items():
                setattr(tree.tasks[each.node_id], column, value)
            continue
        created.append(
            {
                "project_id": project_id,
                "id": each.node_id,
                "revision_id": place.revision_id,
                "structure_id": place.structure_id,
                "lineage_id": each.lineage_id,
                "kind": TASK,
                "parent_id": parent,
                "rank": ranks[each.lineage_id],
                "origin_risk_id": None,
                "lock_version": 1,
                **_stamp(act),
            }
        )
        task_rows.append(
            {
                "project_id": project_id,
                "node_id": each.node_id,
                "revision_id": place.revision_id,
                "structure_id": place.structure_id,
                "kind": TASK,
                **facet,
                "total_float_days": None,
                "is_critical": False,
            }
        )
    # The created are inserted before the changes of the kept are flushed: a kept task moved under
    # a created one would otherwise be written before its parent exists.
    if created:
        with session.no_autoflush:
            session.execute(insert(Node), created)
            session.execute(insert(Task), task_rows)
    session.flush()


def _linked(session: Session, place: Place, load: TasksLoad) -> None:
    """Replace the links of the structure by those described, at identifiers derived from them.

    An additive load replaces those of the tasks described alone, which may follow a task it leaves
    as it is (US-3150/L1).
    """
    nodes = {each.lineage_id: each.node_id for each in load.tasks}
    criteria = [
        TaskLink.project_id == place.project_id,
        TaskLink.structure_id == place.structure_id,
    ]
    if load.additive:
        criteria.append(TaskLink.successor_id.in_(list(nodes.values())))
        tree = read_tree(session, place.project_id, place.structure_id)
        nodes = {tree.nodes[each].lineage_id: each for each in tree.tasks} | nodes
    session.execute(delete(TaskLink).where(*criteria).execution_options(synchronize_session=False))
    rows = [
        {
            "project_id": place.project_id,
            "id": uuid5(_LINK_NAMESPACE, f"{each.node_id}/{nodes[link.predecessor_lineage_id]}"),
            "revision_id": place.revision_id,
            "structure_id": place.structure_id,
            "predecessor_id": nodes[link.predecessor_lineage_id],
            "successor_id": each.node_id,
            "link_type": link.link_type,
            "lag_value": link.lag_value,
            "lag_unit": link.lag_unit,
            "in_conflict": False,
        }
        for each in load.tasks
        for link in each.links
    ]
    if rows:
        session.execute(insert(TaskLink), rows)


def _disagreeing(session: Session, place: Place, load: TasksLoad) -> tuple[DatesDisagreeing, ...]:
    """Name the tasks whose dates, as computed and kept, are not the ones described."""
    tree = read_tree(session, place.project_id, place.structure_id)
    found: list[DatesDisagreeing] = []
    for each in load.tasks:
        task = tree.tasks[each.node_id]
        computed = (
            WorkInstant(task.start_date, task.start_hours),
            WorkInstant(task.finish_date, task.finish_hours),
        )
        if computed != (each.start, each.finish):
            found.append(
                DatesDisagreeing(each.lineage_id, each.label, (each.start, each.finish), computed)
            )
    return tuple(found)


def load_tasks(
    session: Session, place: Place, load: TasksLoad, act: Act
) -> tuple[DatesDisagreeing, ...]:
    """Reconcile the structure of a revision just opened with the tasks the witness describes.

    The structure is judged as any write of its tree is (a revision still a draft), then locked.
    The tasks, the links and the planning start are written, the engine replayed once, and the
    states laid on the leaves that are not at the start (``load_progress``, so that a summary,
    whose state is derived, is never written). Gives the tasks whose computed dates are not the
    ones described, none when the engine and the witness agree.
    """
    judge_revision(session, place.project_id, place.revision_id)
    facts_of(session, place, lock=True)
    _reconciled(session, place, load, act)
    _linked(session, place, load)
    if not load.additive:
        write_structure(
            session, place.project_id, place.structure_id, (load.planning_start_on, None), act
        )
    replayed(session, place.project_id, place.structure_id, act.at)
    summaries = {each.parent_lineage_id for each in load.tasks}
    for each in load.tasks:
        if each.lineage_id in summaries:
            continue
        if (each.progress, each.started_on, each.completed_on) != (NOT_STARTED, None, None):
            state = ProgressLoad(each.node_id, each.progress, each.started_on, each.completed_on)
            load_progress(session, place.project_id, state, act)
    return _disagreeing(session, place, load)


@dataclass(frozen=True, slots=True)
class LineNodeLoad:
    """A line as the witness describes it: its identifiers, its task, its rank, its facet.

    ``position`` orders the lines of a task; ``created`` is what the hooks of its kind create the
    facet from (``FacetCreation.entry``), ``changed`` what they write it from when the line is kept
    (``FacetHooks.write_cell``), both opaque to the planning.
    """

    node_id: UUID
    lineage_id: UUID
    task_lineage_id: UUID
    position: int
    created: object
    changed: object


def _laid(lines: tuple[LineNodeLoad, ...]) -> list[tuple[LineNodeLoad, int]]:
    """Give each line with its rank among those of its task: the order of their positions."""
    by_task: dict[UUID, list[LineNodeLoad]] = {}
    for line in lines:
        by_task.setdefault(line.task_lineage_id, []).append(line)
    return [
        (line, rank)
        for found in by_task.values()
        for rank, line in enumerate(sorted(found, key=lambda each: each.position), start=1)
    ]


def _provisions_last(
    tree: Tree, provisions: frozenset[UUID], laid: list[tuple[LineNodeLoad, int]]
) -> None:
    """Rank the lines of provision after the lines described of their task, in their order."""
    counted: dict[UUID | None, int] = {}
    for each, _ in laid:
        counted[each.task_lineage_id] = counted.get(each.task_lineage_id, 0) + 1
    for node_id in tree.order:
        if node_id not in provisions:
            continue
        node = tree.nodes[node_id]
        bearer = None if node.parent_id is None else tree.nodes[node.parent_id].lineage_id
        counted[bearer] = counted.get(bearer, 0) + 1
        node.rank = counted[bearer]


def _lines_set_aside(
    session: Session,
    place: Place,
    held: tuple[Tree, frozenset[UUID]],
    described: dict[UUID, LineNodeLoad],
    *,
    additive: bool,
) -> tuple[Tree, set[UUID], set[UUID]]:
    """Delete the lines that are not held as described, set aside the ranks of those kept.

    ``held`` the tree read and its provision lines, which stay. Give the tree, the lines it holds,
    and those an additive load leaves as they are.
    """
    project_id = place.project_id
    tree, provisions = held
    stale = [
        node_id
        for node_id in tree.order
        if tree.nodes[node_id].kind == LINE
        and node_id not in provisions
        and (
            (tree.nodes[node_id].lineage_id not in described and not additive)
            or (
                tree.nodes[node_id].lineage_id in described
                and described[tree.nodes[node_id].lineage_id].node_id != node_id
            )
        )
    ]
    if stale:
        deleted(session, project_id, tree, stale)
        session.flush()
        tree = read_tree(session, project_id, place.structure_id)
    lines = {node_id for node_id, node in tree.nodes.items() if node.kind == LINE}
    others = {each for each in lines if tree.nodes[each].lineage_id not in described}
    if not additive:
        others = set[UUID]()
    for node_id in lines - others:
        tree.nodes[node_id].rank += _ASIDE
    session.flush()
    return tree, lines, others


def load_line_nodes(
    session: Session,
    place: Place,
    lines: tuple[LineNodeLoad, ...],
    act: Act,
    *,
    additive: bool = False,
) -> frozenset[UUID]:
    """Reconcile the structure of a revision with the lines the witness describes, by lineage.

    The structure is judged as any write of its tree is (a revision still a draft), then locked.
    The lines are deleted, kept and created, the engine replayed once — a role changes the
    calendar of its task — and the lines priced again. Gives the tasks that bear a line. A line
    that names a task the structure does not hold is a defect of the description: it raises.
    ``additive`` the lines described are added to what the structure holds, after the lines of
    their task that are not described, which stay as they are (``TasksLoad.additive``).
    """
    project_id = place.project_id
    judge_revision(session, project_id, place.revision_id)
    # It writes lines: the locks in the order of every such write, the natures first (#2615).
    hold_before_lock(session)
    facts = facts_of(session, place, lock=True)
    tree = read_tree(session, project_id, place.structure_id)
    tasks = {tree.nodes[each].lineage_id: each for each in tree.tasks}
    unknown = {each.task_lineage_id for each in lines} - set(tasks)
    if unknown:
        message = f"lines name {len(unknown)} tasks the structure does not hold"
        raise ValueError(message)
    described = {each.lineage_id: each for each in lines}
    provisions = provision_lines(session, project_id, place.structure_id)
    tree, held, others = _lines_set_aside(
        session, place, (tree, provisions), described, additive=additive
    )
    laid = _laid(lines)
    if others:
        # Added after the lines of their task the load leaves as they are.
        last = _after(tree, others)
        laid = [(each, rank + last.get(tasks[each.task_lineage_id], 0)) for each, rank in laid]
    made = [
        {
            "project_id": project_id,
            "id": each.node_id,
            "revision_id": place.revision_id,
            "structure_id": place.structure_id,
            "lineage_id": each.lineage_id,
            "kind": LINE,
            "parent_id": tasks[each.task_lineage_id],
            "rank": rank,
            "origin_risk_id": None,
            "lock_version": 1,
            "created_at": act.at,
            "created_by": act.author,
            "updated_at": act.at,
            "updated_by": act.author,
        }
        for each, rank in laid
        if each.node_id not in held
    ]
    if made:
        with session.no_autoflush:
            session.execute(insert(Node), made)
    if not additive:
        _provisions_last(tree, provisions, laid)
    session.flush()
    hooks = facets()[LINE]
    # The tasks that bear a line, told of once, before any facet is written: their calendars read
    # together, which, read task by task, were a third of the loading of the lines (#2716).
    borne_by = {tasks[each.task_lineage_id] for each, _ in laid}
    calendars = calendars_of(session, project_id, borne_by)
    bearers: dict[UUID, BearingTask] = {
        task_id: borne(tree, task_id, calendars[task_id], is_main=facts.is_main)
        for task_id in borne_by
    }
    for each, rank in laid:
        task_id = tasks[each.task_lineage_id]
        if each.node_id in held:
            node = tree.nodes[each.node_id]
            node.parent_id, node.rank = task_id, rank
            node.lock_version += 1
            node.updated_at, node.updated_by = act.at, act.author
            # Every column written, those that stay included: the nodes kept then go out in one
            # statement, which a flush splits wherever two neighbours move different columns.
            for name in ("parent_id", "updated_at", "updated_by"):
                flag_modified(node, name)
            write = FacetWrite(
                session, project_id, place.revision_id, each.node_id, bearers[task_id], act
            )
            hooks.write_cell(write, each.changed)
        else:
            creation = FacetCreation(
                session,
                project_id,
                place.revision_id,
                each.node_id,
                bearers[task_id],
                each.created,
                act,
            )
            hooks.create(creation)
    session.flush()
    bearing_tasks = frozenset(bearers)
    replayed(
        session,
        project_id,
        place.structure_id,
        act.at,
        Holding(facts=facts, repriced=bearing_tasks),
    )
    return bearing_tasks
