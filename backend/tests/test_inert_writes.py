# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A write that can move no date nor change an amount takes the short path (EP-26, US-2250).

The criteria of US-2250, its own — the story has no requirement of its own, its gain being read in
the report of WF-QUA-0060 (US-2300) —, on the witness, the main structure of its current revision
of PRJ-001 (#3169):

- the inert columns are those of the declarations, the task's in the planning
  (``INERT_TASK_FIELDS``), the line's by its hooks (``FacetHooks.inert``); each column a grid
  accepts (``editable_fields``) has its write in ``inert_support.py``, and the write of an inert
  one gives back no task redated and no amount moved;
- the inert ones, and they alone, take the short path: the engine not replayed, the instant of the
  structure's dates left as it is, its counter advanced; their answer is the one the whole path
  gives, and their entry of the history is undone as any;
- every write of the whole path reads the tree once — one that creates, deletes or moves nodes, a
  write of the structure itself, an undoing and a redoing included: the replay is handed the tree
  read under the lock, brought to what the write made of it (``reshaped``), and gives back what it
  gave reading the tree a second time, the structure as stored the same, the nodes it read again
  only those a statement wrote past their objects; the short path reads none as objects of the
  session, its structure read as rows but the nodes it writes (``read_inert``, US-2250/L2, #3540);
- what ``reshaped`` rests on holds on every write: a statement that writes a node advances its
  counter, and no statement writes a facet task, which only the objects of the session write, but
  the one of the replay (US-5760), which gives them what it wrote (``test_redated_tasks.py``)
  (``unkept``; the withdrawal of an element of the work breakdown, ``test_inert_reading.py``).
"""

import ast
import re
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import timedelta
from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from inert_support import (
    COLUMNS,
    INERT,
    LINE,
    Read,
    both,
    duration,
    label,
    read_of,
    remaining,
    view_of,
)
from sqlalchemy import Engine, event, select
from sqlalchemy.dialects.postgresql.psycopg import dialect as psycopg_dialect
from sqlalchemy.orm import Session

import waterfall
from waterfall.core.estimate.interface import (
    LineEntry,
)
from waterfall.core.estimate.interface.facet import LINE_INERT
from waterfall.core.planning import rescheduling, restoring, writing
from waterfall.core.planning import tree as trees
from waterfall.core.planning.dating import writing_of
from waterfall.core.planning.interface import (
    ENTRIES,
    LinesWrite,
    NodeCreation,
    NodeFilters,
    NodeMoving,
    Place,
    StructureChange,
    TaskEntry,
    Writer,
    create_node,
    delete_node,
    list_nodes,
    move_nodes,
    redo_last_undo,
    undo_last_change,
    update_cost_structure,
    update_task_facet,
    write_lines,
)
from waterfall.core.planning.interface import lines as line_writes
from waterfall.core.planning.interface import nodes as node_writes
from waterfall.core.planning.interface.facets import facets
from waterfall.core.planning.tables import Node, Task
from waterfall.core.planning.writing import Write
from waterfall.core.revisions.interface import structure_facts
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import Act

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterable
    from datetime import datetime
    from types import ModuleType

    from inert_support import Writing

    from waterfall.core.planning.interface import NodesWritten, NodeView
    from waterfall.core.planning.tree import Tree
    from waterfall.core.revisions.interface import StructureFacts
    from waterfall.platform.database import Database


@dataclass(frozen=True, slots=True)
class Statement:
    """A statement a write sent to the base, and whether the flush of the session sent it."""

    text: str
    flushed: bool


@contextmanager
def listened() -> Generator[list[Statement]]:
    """Keep every statement sent to the base meanwhile, by any engine and any session.

    Those of a route and of the worker too, which open their own: the guard of ``reshaped`` holds
    on the paste, the import of an estimate and the skeleton as on the writes here (#3563).
    The flush flag is one for all the sessions: a statement sent by a session while another
    flushes, in the same thread of the test or not, would be told flushed. The writes here open
    one session at a time, and a route or a worker that runs alone.
    """
    sent: list[Statement] = []
    flushing = [False]

    def flush_starts(*_: object) -> None:
        flushing[0] = True

    def flush_ends(*_: object) -> None:
        flushing[0] = False

    def executing(_conn: object, _cursor: object, statement: str, *_: object) -> None:
        sent.append(Statement(statement, flushing[0]))

    listeners = (
        (Engine, "before_cursor_execute", executing),
        (Session, "before_flush", flush_starts),
        (Session, "after_flush", flush_ends),
    )
    for target, name, listener in listeners:
        event.listen(target, name, listener)
    try:
        yield sent
    finally:
        for target, name, listener in listeners:
            event.remove(target, name, listener)


@dataclass(frozen=True, slots=True)
class Done:
    """What a write gave back, the structure after it, what it read and ran, and what it stored.

    ``reread`` the nodes the replay read again past their objects (``reshaped``), ``stored`` the
    rows of the nodes and of the tasks of the structure once the write is flushed, by key.
    """

    written: NodesWritten
    scheduled_at: datetime
    lock_version: int
    trees_read: int
    engines_run: int
    reread: int = 0
    statements: tuple[Statement, ...] = ()
    stored: tuple[dict[UUID, tuple[Any, ...]], dict[UUID, tuple[Any, ...]]] = ({}, {})


@dataclass(slots=True)
class Counted:
    """How many times a function was called since it was counted."""

    count: int = 0


def counting(
    monkeypatch: pytest.MonkeyPatch, modules: tuple[ModuleType, ...], name: str
) -> Counted:
    """Count the calls of a function by the modules that name it, from now on."""
    counted = Counted()

    def wrapping[**P, R](real: Callable[P, R]) -> Callable[P, R]:
        def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
            counted.count += 1
            return real(*args, **kwargs)

        return wrapped

    for module in modules:
        monkeypatch.setattr(module, name, wrapping(getattr(module, name)))
    return counted


def trees_read(monkeypatch: pytest.MonkeyPatch) -> Counted:
    """Count the trees the writes read whole, as objects of the session, from now on.

    The readings of a write of the tree, under the lock (``writing``), of a replay
    (``rescheduling``), and of an undoing or a redoing (``restoring``): one per write, its replay
    reading none (US-2250). Named by the tests of the writes that create, delete or move nodes.
    """
    return counting(monkeypatch, (writing, rescheduling, restoring), "read_tree")


def stored(session: Session, place: Place) -> tuple[dict[UUID, tuple[Any, ...]], ...]:
    """Give the rows of the nodes and of the tasks of a structure, by key, as stored."""
    session.flush()
    in_structure = select(Node.id).where(
        Node.project_id == place.project_id, Node.structure_id == place.structure_id
    )
    nodes = session.execute(select(Node.__table__).where(Node.id.in_(in_structure))).all()
    tasks = session.execute(select(Task.__table__).where(Task.node_id.in_(in_structure))).all()
    return {each.id: tuple(each) for each in nodes}, {each.node_id: tuple(each) for each in tasks}


def write_counted(
    witness: Database,
    monkeypatch: pytest.MonkeyPatch,
    write: Writing,
    writer: Writer | None = None,
) -> tuple[Read, Done]:
    """Write on the witness, counting what it reads and runs and listening to its statements.

    The trees read, the engines run, the nodes the replay reads again, every statement sent to the
    base and the rows stored once flushed are kept; then it is rolled back.
    """
    read = read_of(witness)
    trees_counted = trees_read(monkeypatch)
    engines = counting(monkeypatch, (rescheduling,), "dated")
    reread: list[int] = []
    real_among = trees.among

    def among_counted(column: Any, values: Any) -> Any:
        if column is Node.id:
            reread.append(len(values))
        return real_among(column, values)

    monkeypatch.setattr(trees, "among", among_counted)
    # The nodes a write creates are named alike from one write to the next, to compare them.
    made = (UUID(int=(1 << 64) + each) for each in count())
    for module in (node_writes, line_writes):
        monkeypatch.setattr(module, "new_id", lambda: next(made))
    place = read.place
    with listened() as sent, Session(witness.engine) as session:
        try:
            held = writer or Writer(Act(None, read.listed.scheduled_at), None)
            written = write(session, read, held)
            facts = structure_facts(session, place.project_id, place.structure_id, lock=False)
            stored_rows = stored(session, place)
        finally:
            session.rollback()
    done = Done(
        written,
        facts.scheduled_at,
        facts.lock_version,
        trees_counted.count,
        engines.count,
        sum(reread),
        tuple(sent),
        (stored_rows[0], stored_rows[1]),
    )
    return read, done


def moved(read: Read, written: NodesWritten) -> bool:
    """Tell whether a write gave back a task redated or an amount moved.

    A task redated, a node priced again, the totals of the structure, or the dates or the amounts
    of the summaries above the nodes written.
    """
    before = {each.node_id: each for each in read.nodes}
    summaries = [
        (each.task.start, each.task.finish, each.task.amounts)
        for each in written.ancestors
        if each.task is not None
    ]
    former = [
        (task.start, task.finish, task.amounts)
        for each in written.ancestors
        if (task := before[each.node_id].task) is not None
    ]
    return (
        bool(written.rescheduled)
        or bool(written.reinflated)
        or written.totals != read.listed.totals
        or summaries != former
    )


def test_every_column_a_grid_accepts_has_its_write_and_the_inert_are_among_them(
    witness: Database,
) -> None:
    read = read_of(witness)
    accepted = {field for each in read.nodes for field in each.editable_fields}
    assert set(COLUMNS) == accepted
    assert accepted >= INERT
    assert set(facets()[LINE].inert) == set(LINE_INERT)
    # A column that moves is declared nowhere inert.
    assert not {field for field, (_, moves) in COLUMNS.items() if moves} & INERT


@pytest.mark.parametrize("field", list(COLUMNS))
def test_a_column_entered_on_the_witness_takes_the_short_path_only_when_inert(
    witness: Database, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    write, moves = COLUMNS[field]
    read, done = write_counted(witness, monkeypatch, write)
    # Every write of the whole path reads the tree once (#3169): under the lock, never again for
    # the replay; the short path none as objects, its structure as rows (US-2250/L2, #3540).
    assert done.trees_read == (0 if field in INERT else 1)
    assert done.lock_version == done.written.structure_lock_version
    if field in INERT:
        # Neither a task redated nor an amount moved; no engine, the instant of the dates kept.
        assert not moved(read, done.written)
        assert done.engines_run == 0
        assert done.scheduled_at == read.listed.scheduled_at
    else:
        assert done.engines_run == 1
    if moves:
        assert moved(read, done.written)


def test_the_counter_advances_by_one_and_the_instant_stays_on_the_short_path(
    witness: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    read = read_of(witness)
    with witness.transaction() as session:
        place = read.place
        before = structure_facts(session, place.project_id, place.structure_id, lock=False)
    later = Writer(Act(None, before.scheduled_at + timedelta(days=3)), None)
    _, short = write_counted(witness, monkeypatch, label, later)
    _, whole = write_counted(witness, monkeypatch, duration, later)
    assert short.lock_version == before.lock_version + 1
    assert short.scheduled_at == before.scheduled_at
    assert whole.lock_version == before.lock_version + 1
    assert whole.scheduled_at == later.act.at


@pytest.mark.parametrize("field", sorted(INERT))
def test_the_short_path_gives_back_what_the_whole_path_does(
    witness: Database, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    write, _ = COLUMNS[field]
    _, short = write_counted(witness, monkeypatch, write)

    def whole(self: Write, *_: object) -> writing.Redated:
        return self.redate(None)

    monkeypatch.setattr(Write, "count", whole)
    _, replayed = write_counted(witness, monkeypatch, write)
    assert replayed.engines_run == 1
    # The instant of the writes is the structure's: the overdue finishes are judged alike.
    assert short.written == replayed.written
    assert short.written.nodes
    assert short.written.totals is not None


def stacked(witness: Database, read: Read) -> Writer:
    """Give a writer that keeps a stack of the history: an account, a session of sign-in."""
    with witness.transaction() as session:
        author = session.scalars(select(UserAccount.id).order_by(UserAccount.id)).first()
    assert author is not None
    return Writer(Act(author, read.listed.scheduled_at), "inert-session")


@pytest.mark.parametrize("field", sorted(INERT))
def test_a_write_on_the_short_path_is_undone_as_any(witness: Database, field: str) -> None:
    write, _ = COLUMNS[field]
    read = read_of(witness)
    writer = stacked(witness, read)
    place = read.place
    with Session(witness.engine) as session:
        try:
            written = write(session, read, writer)
            node_id = written.nodes[0].node_id
            undone = undo_last_change(session, place.project_id, place.revision_id, writer, ENTRIES)
            again = list_nodes(session, place, NodeFilters())
        finally:
            session.rollback()
    before = next(each for each in read.nodes if each.node_id == node_id)
    after = next(each for each in again.items if each.node_id == node_id)
    assert undone.node_ids == (node_id,)
    # The node is back as it was, but its counter, which the undoing advances again.
    assert replace(after, lock_version=before.lock_version) == before
    assert after.lock_version > written.nodes[0].lock_version


def _children(read: Read) -> dict[UUID | None, list[NodeView]]:
    """Give the children of each node, in the order of the plan, the roots under ``None``."""
    found: dict[UUID | None, list[NodeView]] = {}
    for each in read.nodes:
        found.setdefault(each.parent_id, []).append(each)
    return found


def _untouched(read: Read) -> NodeView:
    """Give the first summary none of whose tasks has started: it may be deleted, or receive."""
    below = _children(read)

    def not_started(node: NodeView) -> bool:
        return (node.task is None or node.task.progress == "not_started") and all(
            not_started(each) for each in below.get(node.node_id, [])
        )

    return read.first(
        lambda each: each.task is not None and each.task.is_summary and not_started(each)
    )


def _facts(session: Session, read: Read) -> StructureFacts:
    place = read.place
    return structure_facts(session, place.project_id, place.structure_id, lock=False)


def create_task(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # At the head of the subtasks of a summary: its subtasks move down by one, in one statement.
    entry = TaskEntry(label="Créée")
    creation = NodeCreation(_untouched(read).node_id, None, after_given=True, task=entry)
    return create_node(session, read.place, creation, writer)


def _head_line(read: Read) -> NodeView:
    """Give the first line of a task not started, at the head of the lines of the task."""
    below = _children(read)
    return read.first(
        lambda each: (
            each.kind == LINE
            and (task := read.first(lambda one: one.node_id == each.parent_id).task) is not None
            and task.progress == "not_started"
            and below[each.parent_id][0].node_id == each.node_id
        )
    )


def create_line(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A line as the first one of a task not started, at the head of its lines, which move down.
    node = _head_line(read)
    view = view_of(node)
    entry = LineEntry(
        label="Créée",
        cost_category_id=view.cost_category_id,
        quantity=view.quantity,
        resource_role_id=view.resource_role_id,
        hours=view.hours,
        unit_disbursement=view.unit_disbursement,
        payment_delay_days=view.payment_delay_days,
        sent=frozenset(
            {
                "label",
                "cost_category_id",
                "quantity",
                "resource_role_id",
                "hours",
                "unit_disbursement",
                "payment_delay_days",
            }
        ),
    )
    creation = NodeCreation(node.parent_id, None, after_given=True, kind=LINE, facet=entry)
    return create_node(session, read.place, creation, writer)


def delete(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A summary deleted with its subtree, which follows it by the keys of the base.
    node = _untouched(read)
    return delete_node(session, read.place, node.node_id, node.lock_version, writer)


def move(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A summary moved at the head of the tasks of the first level: its siblings there move down.
    node = _untouched(read)
    counter = _facts(session, read).lock_version
    moving = NodeMoving((node.node_id,), None, None, after_given=True, lock_version=counter)
    return move_nodes(session, read.place, moving, writer)


def structure(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The start of the structure moved a week on: its automatic tasks are redated.
    facts = _facts(session, read)
    later = facts.planning_start_on + timedelta(days=7)
    change = StructureChange(later, None, facts.lock_version)
    return update_cost_structure(session, read.place, change, writer)


def _undone(session: Session, read: Read, writer: Writer, turn: Any = undo_last_change) -> Any:
    place = read.place
    return turn(session, place.project_id, place.revision_id, writer, ENTRIES).written


def undo_deletion(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The subtree deleted created again.
    delete(session, read, writer)
    return _undone(session, read, writer)


def redo_deletion(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The subtree created again deleted again.
    undo_deletion(session, read, writer)
    return _undone(session, read, writer, redo_last_undo)


def undo_creation(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The task created deleted, its siblings moved back up.
    create_task(session, read, writer)
    return _undone(session, read, writer)


def _leaf_tasks(read: Read, keep: Callable[[NodeView], bool]) -> list[NodeView]:
    """Give the tasks not started and not summaries that ``keep`` retains, in plan order."""
    return [
        each
        for each in read.nodes
        if each.task is not None
        and not each.task.is_summary
        and each.task.progress == "not_started"
        and keep(each)
    ]


def _not_a_milestone(node: NodeView) -> bool:
    return node.task is not None and not node.task.is_milestone


def move_between_parents(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A task moved from its summary to the end of another one, with its lines and its links.
    node = _leaf_tasks(read, _not_a_milestone)[0]
    target = read.first(
        lambda each: (
            each.task is not None
            and each.task.is_summary
            and each.node_id not in (node.node_id, node.parent_id)
            and _is_untouched(read, each)
        )
    )
    counter = _facts(session, read).lock_version
    moving = NodeMoving(
        (node.node_id,), target.node_id, None, after_given=False, lock_version=counter
    )
    return move_nodes(session, read.place, moving, writer)


def move_line(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A line given to another task, by the write of the lines of an import (``write_lines``).
    tasks = _leaf_tasks(read, lambda each: any(one.kind == LINE for one in _under(read, each)))
    giver, receiver = tasks[0], tasks[1]
    line = next(one for one in _under(read, giver) if one.kind == LINE)
    lines = LinesWrite({receiver.node_id: (line.node_id,)}, {}, ())
    return write_lines(session, read.place, lines, writer)


def _under(read: Read, node: NodeView) -> list[NodeView]:
    return _children(read).get(node.node_id, [])


def _is_untouched(read: Read, node: NodeView) -> bool:
    below = _children(read)

    def not_started(one: NodeView) -> bool:
        return (one.task is None or one.task.progress == "not_started") and all(
            not_started(each) for each in below.get(one.node_id, [])
        )

    return not_started(node)


def _made_summary(session: Session, read: Read, writer: Writer) -> tuple[NodeView, NodesWritten]:
    """Make a leaf manual, then give it a subtask: it becomes an automatic summary."""
    leaf = _leaf_tasks(read, _not_a_milestone)[0]
    manual = TaskEntry(
        scheduling_mode="manual",
        sent=frozenset({"scheduling_mode"}),
        lock_version=leaf.lock_version,
    )
    update_task_facet(session, read.place, leaf.node_id, manual, writer)
    creation = NodeCreation(leaf.node_id, None, after_given=True, task=TaskEntry(label="Créée"))
    return leaf, create_node(session, read.place, creation, writer)


def create_under_leaf(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A manual leaf receives a subtask and becomes an automatic summary.
    return _made_summary(session, read, writer)[1]


def delete_only_child(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The only subtask of a summary deleted: the summary is a leaf again, with its own dates.
    leaf, created = _made_summary(session, read, writer)
    child = next(each for each in created.nodes if each.parent_id == leaf.node_id)
    return delete_node(session, read.place, child.node_id, child.lock_version, writer)


# The writes of the whole path, with how many writes each makes: each column that is not inert, a
# line sent with an inert field and another, a re-estimate; then the writes that create, delete or
# move nodes, a write of the structure itself, an undoing and a redoing (US-2250).
WHOLE: dict[str, tuple[Writing, int]] = {
    **{field: (write, 1) for field, (write, _) in COLUMNS.items() if field not in INERT},
    "line label and quantity": (both, 1),
    "remaining": (remaining, 1),
    "createNode task": (create_task, 1),
    "createNode line": (create_line, 1),
    "deleteNode": (delete, 1),
    "moveNodes": (move, 1),
    "updateCostStructure": (structure, 1),
    "undoLastChange deletion": (undo_deletion, 2),
    "redoLastUndo deletion": (redo_deletion, 3),
    "undoLastChange creation": (undo_creation, 2),
    "moveNodes between two parents": (move_between_parents, 1),
    "write_lines moving a line": (move_line, 1),
    "deleteNode giving a leaf back": (delete_only_child, 3),
    "createNode under a leaf": (create_under_leaf, 2),
}


def _shifted_by_task(read: Read) -> int:
    """Count the subtasks a task created at the head of those of a summary moves down."""
    return len(_children(read)[_untouched(read).node_id])


def _shifted_by_line(read: Read) -> int:
    """Count the lines a line created at the head of those of a task moves down."""
    return len(_children(read)[_head_line(read).parent_id])


def _subtree(read: Read) -> int:
    """Count the nodes of the subtree of the summary a deletion takes, itself included."""
    below = _children(read)

    def size(node: UUID) -> int:
        return 1 + sum(size(each.node_id) for each in below.get(node, []))

    return size(_untouched(read).node_id)


# The nodes ``reshaped`` reads again, where a write has nodes past its objects: the node it
# creates, read with its facet, and the siblings it moves down by one in one statement; the nodes
# an undoing creates again, the subtree a deletion took. The others read none: a duration, a
# deletion, a move through the objects, a write of the lines; the redoing of a deletion is held
# by the undoing it follows.
REREAD: dict[str, Callable[[Read], int]] = {
    "createNode task": lambda read: _shifted_by_task(read) + 1,
    "createNode line": lambda read: _shifted_by_line(read) + 1,
    "undoLastChange deletion": _subtree,
    "redoLastUndo deletion": _subtree,
    "undoLastChange creation": lambda read: _shifted_by_task(read) + 1,
    "deleteNode giving a leaf back": lambda _: 1,
    "createNode under a leaf": lambda _: 1,
}


@pytest.mark.parametrize("name", list(WHOLE))
def test_the_whole_path_reads_the_tree_once_and_gives_back_what_it_did_reading_it_twice(
    witness: Database, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    write, writes = WHOLE[name]
    writer = stacked(witness, read_of(witness))
    read, once = write_counted(witness, monkeypatch, write, writer)

    def read_again(session: Session, project_id: UUID, structure_id: UUID, _: object) -> Tree:
        return rescheduling.read_tree(session, project_id, structure_id)

    monkeypatch.setattr(rescheduling, "reshaped", read_again)
    _, twice = write_counted(witness, monkeypatch, write, writer)
    assert once.engines_run == writes
    # Once per write, under the lock: the replay brings that tree to the write (``reshaped``).
    assert once.trees_read == writes
    assert twice.trees_read == 2 * writes
    assert once.written == twice.written
    # The structure as stored is the same: dates, ranks, parents, flags, counters.
    assert once.stored[0] == twice.stored[0]
    assert once.stored[1] == twice.stored[1]
    # The nodes read again are those a statement wrote past their objects, and no others.
    assert once.reread == REREAD.get(name, lambda _: 0)(read)


# The statements of every write, short or whole, as the base received them. The paste, the
# application of an import of an estimate and the skeleton are held where their tests write them,
# through the routes and the worker (``listened``, #3563).
EVERY = {
    **{field: write for field, (write, _) in COLUMNS.items()},
    **{k: w for k, (w, _) in WHOLE.items()},
}


def _set_of(statement: str) -> str:
    return statement.split(" WHERE", maxsplit=1)[0]


# The counter of a node advanced by a statement, not only named in its ``SET`` (#3563); SQLAlchemy
# writes the sum between parentheses.
_ADVANCED = re.compile(r"lock_version\s*=\s*\(?\s*node\.lock_version\s*\+")


# The statement by which a replay writes the tasks it redates (US-5760), as the driver receives it:
# one text whatever the project and the tasks.
REPLAYING = str(writing_of(UUID(int=0), {}).compile(dialect=psycopg_dialect()))


def replays(statement: str) -> bool:
    """Tell whether a statement is, to the letter, the one by which a replay writes its tasks.

    What follows it is the ``RETURNING`` by which the session knows the objects it wrote. Its text
    tells nothing of who sends it: ``_write`` alone does
    (``test_the_statement_of_the_replay_is_sent_by_the_write_that_gives_it_to_the_objects``).
    """
    return statement.removeprefix(REPLAYING).startswith(" RETURNING ")


def _uses(tree: ast.AST, name: str, within: str = "") -> Generator[str]:
    """Give the function around each use of a name, ``""`` at the level of the module."""
    for node in ast.iter_child_nodes(tree):
        if (
            (isinstance(node, ast.Name) and node.id == name)
            or (isinstance(node, ast.Attribute) and node.attr == name)
            or (isinstance(node, ast.alias) and node.name == name)
        ):
            yield within
        inner = node.name if isinstance(node, ast.FunctionDef) else within
        yield from _uses(node, name, inner)


def test_the_statement_of_the_replay_is_sent_by_the_write_that_gives_it_to_the_objects() -> None:
    # ``replays`` admits the statement on its text: sent from elsewhere, the objects would not hold
    # what it wrote, and the tree ``reshaped`` keeps would ignore it (US-5760).
    source = Path(waterfall.__file__).parent
    users = [
        (path.relative_to(source).as_posix(), function)
        for path in sorted(source.rglob("*.py"))
        for function in _uses(ast.parse(path.read_text(encoding="utf-8")), "writing_of")
    ]
    assert users == [("core/planning/dating.py", "_write")]


def unkept(statements: Iterable[Statement]) -> list[str]:
    """Give the statements that break what ``reshaped`` rests on.

    A statement of an instruction that writes a node without advancing its counter, and one that
    writes a facet task, but the one of the replay, whose objects hold what it wrote (``replays``):
    ``test_redated_tasks.py`` holds them to the rows. The flush of the objects of the session is
    left out: a node it writes is one whose object holds the counter, which ``reshaped`` compares
    with the row. The ``UPDATE`` alone: a node an ``INSERT`` creates or a ``DELETE`` takes is
    told by its row (``reshaped``).
    """
    return [
        each.text
        for each in statements
        if not each.flushed
        and not replays(each.text)
        and each.text.startswith(("UPDATE node ", "UPDATE task "))
        and not (each.text.startswith("UPDATE node ") and _ADVANCED.search(_set_of(each.text)))
    ]


@pytest.mark.parametrize("name", list(EVERY))
def test_no_statement_writes_a_node_without_advancing_its_counter_nor_a_task(
    witness: Database, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    writer = stacked(witness, read_of(witness))
    _, done = write_counted(witness, monkeypatch, EVERY[name], writer)
    assert any(each.text.startswith(("UPDATE", "INSERT", "DELETE")) for each in done.statements)
    assert unkept(done.statements) == []


def test_the_statements_that_break_what_reshaped_rests_on_are_told() -> None:
    advancing = (
        "UPDATE node SET rank=node.rank + %(rank_1)s, lock_version=node.lock_version + 1 "
        "WHERE node.id IN (1)"
    )
    assert unkept((Statement(advancing, flushed=False),)) == []
    forgetting = "UPDATE node SET rank=node.rank + %(rank_1)s WHERE node.id IN (1)"
    assert unkept((Statement(forgetting, flushed=False),)) == [forgetting]
    # As SQLAlchemy writes it; named, not advanced, the counter set to itself is told (#3563).
    rendered = "UPDATE node SET lock_version=(node.lock_version + %(lv_1)s::INTEGER) WHERE true"
    assert unkept((Statement(rendered, flushed=False),)) == []
    naming = "UPDATE node SET lock_version=node.lock_version WHERE node.id IN (1)"
    assert unkept((Statement(naming, flushed=False),)) == [naming]
    flushed = "UPDATE node SET rank=%(rank)s::INTEGER WHERE node.id = %(node_id)s::UUID"
    assert unkept((Statement(flushed, flushed=True),)) == []
    by_objects = "UPDATE task SET label=%(label)s WHERE task.node_id = %(task_node_id)s"
    assert unkept((Statement(by_objects, flushed=True),)) == []
    by_statement = "UPDATE task SET label=%(label)s WHERE task.node_id IN (1)"
    assert unkept((Statement(by_statement, flushed=False),)) == [by_statement]
    # The statement of the replay, to the letter: written to other columns, it is told.
    replaying = f"{REPLAYING} RETURNING task.project_id, task.node_id"
    assert unkept((Statement(replaying, flushed=False),)) == []
    more = replaying.replace(" SET ", " SET label='x', ", 1)
    assert unkept((Statement(more, flushed=False),)) == [more]
