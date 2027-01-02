# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How a write of the tree is framed, private to the module (EP-06, "Modules").

A write of the nodes of a structure judges the state of its revision under the lock of the
revision, read ``FOR SHARE`` (``revision_draft``): refused on a terminal project
(``project_not_terminal``), on a marked revision (``revision_draft``), while a background task
other than the writer's own — the application of an import — writes in the project
(``no_background_task_running``), in that order (409, WF-CYC-0100, WF-DAT-0020, WF-IHM-0090).
It then opens its entry of the history (``history.recording``), which
locks the stack of its writer, and only then locks its structure (``cost_structure`` ``FOR
UPDATE``) and reads the tree under that lock: the locks come in one order — the revision, the
stack, the structure — whatever the write, an undoing included. Before them all, the facets of the
other kinds take what they must hold first (``FacetHooks.before_lock``): the estimate shares the
lock of the natures of cost, which a change of a nature takes before the structures it prices again
(#2615).

Before the first of these locks, and without any, a write is refused at once while a background
task writes in the project (``refuse_before_lock``, US-5410): a marking holds them for as long as
it lasts. The conditions named before it are read then, in the same order, and all is judged again
under the lock, for a task submitted meanwhile.

Under the lock, the write hands the history the nodes it touches as they are (``snapshot``),
writes, replays the engine on the whole structure and keeps what it computes (``dating``), moves
the instant of the structure's dates on and advances its counter, hands the nodes as they now are,
and gives back what it wrote (``NodesWritten``) before its transaction commits. The tree is read
once, under the lock: the write hands it to the replay, which brings it to what the write made of
it — the nodes it created, deleted or moved — rather than read it again (``Write.redate``,
``reshaped``, US-2250).

A write that can move no date nor change an amount — every column it sends inert, as the facet of
its kind declares them (``INERT_TASK_FIELDS``, ``FacetHooks.inert``) — takes the short path
(``Write.count``, US-2250, #3169): no engine replayed, no tree read again, the instant of the
structure's dates left as it is (the contract dates ``scheduled_at`` by the last write that
redated the structure), its counter advanced, on which the front leans every write. It gives back
what the whole path would, the nodes written and their ancestors read from the tree it holds. That
tree is read as rows, the nodes it writes alone as objects of the session, when the write knows
before its lock that it takes the short path (``Write.inert``, US-2250/L2, #3540): an entry of a
cell, of a line or of the inscriptions of a task.

A writer whose token carries no session of sign-in (``sid``) has no stack: its write is made, and
no entry kept (#2472).
"""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.history import interface as history
from waterfall.core.history.interface import RecordedChange, Recording, UndoStack
from waterfall.core.planning.calendars import lone_default_calendar
from waterfall.core.planning.counted import CountedReading
from waterfall.core.planning.interface.facets import (
    calendars_of,
    facets,
    refused_at,
)
from waterfall.core.planning.rescheduling import Blamed, Holding, Named, replayed
from waterfall.core.planning.snapshotting import taken
from waterfall.core.planning.tree import (
    read_conflicts,
    read_inert,
    read_link_rows,
    read_links,
    read_tree,
    reshaped,
)
from waterfall.core.planning.views import NodeView, Reading, ScheduleView
from waterfall.core.projects.interface import (
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_NOT_TERMINAL,
    TERMINAL,
    no_background_task_running,
    project_facts,
    refuse_while_task_runs,
)
from waterfall.core.revisions.interface import (
    OWN_ESTIMATE_UP_TO_DATE,
    OWN_ESTIMATE_WHOLE,
    own_estimate_lacks,
    revision_draft,
    structure_counted,
    structure_facts,
)
from waterfall.platform.errors import (
    NOT_FOUND,
    STATE_FORBIDS_OPERATION,
    ConflictError,
    NotFoundError,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Generator, Mapping, Sequence
    from decimal import Decimal
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.history.interface import UndoneKind
    from waterfall.core.planning.interface.facets import Amounts
    from waterfall.core.planning.scheduling import Origin
    from waterfall.core.planning.tables import Node, Task
    from waterfall.core.planning.tree import (
        InertTree,
        LinkColumns,
        NodeColumns,
        TaskColumns,
        Tree,
    )
    from waterfall.core.projects.interface import WorkBreakdownItem
    from waterfall.core.revisions.interface import StructureFacts
    from waterfall.platform.audit import Act


@dataclass(frozen=True, slots=True)
class Place:
    """The structure a request names: its project, its revision, itself."""

    project_id: UUID
    revision_id: UUID
    structure_id: UUID


@dataclass(frozen=True, slots=True)
class Writer:
    """Who writes, and when: the act, and the session of sign-in its stack is kept by.

    ``running`` is the background task that writes, the application of an import, which does not
    suspend its own writes; none for a write of a request. ``holds_revision`` tells that the
    transaction judged the revision under its lock already — a line another module bears, a paste
    whose plan is read first —: no marking holds it then, and the write does not ask before its
    locks whether one runs (US-5410).
    """

    act: Act
    session_id: str | None
    running: UUID | None = None
    holds_revision: bool = False


@dataclass(frozen=True, slots=True)
class InflationView:
    """The amounts of a node a write priced again without writing it (``NodeInflation``)."""

    node_id: UUID
    budgeted: Decimal
    reestimated: Decimal
    consumption_year: int | None


@dataclass(frozen=True, slots=True)
class StructureTotals:
    """The totals of a whole structure (``NodeTotals``): its lines counted, their figures summed."""

    line_count: int
    amounts: Amounts


@dataclass(frozen=True, slots=True)
class NodesWritten:
    """What a write of the tree gives back (``NodesWritten``), the totals of the structure.

    ``nodes`` the nodes written — the siblings whose rank a move or a creation moved among them,
    which it stamps (US-3910) —, ``ancestors`` the summaries above them and above the tasks it
    redated, ``rescheduled`` the other tasks it redated, ``reinflated`` the nodes of the other kinds
    and the tasks whose amounts it changed without writing them, each in the order of the plan;
    ``totals`` none for a write that read no structure (a paste that writes nothing);
    ``deleted_lineages`` the lineages of the nodes it deleted — a deletion, an undoing or a redoing
    —, which a branch gives back removed where its base holds them (US-4920, #6458). No other
    write answered by ``NodesWritten`` takes a node out of the tree — a cell, a creation, a move,
    a link, a paste, a progress —; the import of a file, which does, answers by a report.
    ``of_main`` tells the structure written is the main one, as the write read it under its lock:
    it is no branch, so its answer is numbered and marked against no base, and needs no other
    reading to know it (``written_in``, US-5770); false for a write that does not say.
    """

    nodes: tuple[NodeView, ...]
    ancestors: tuple[NodeView, ...]
    rescheduled: tuple[ScheduleView, ...]
    task_count: int
    structure_lock_version: int
    reinflated: tuple[InflationView, ...] = ()
    totals: StructureTotals | None = None
    deleted_lineages: frozenset[UUID] = frozenset()
    of_main: bool = False


def facts_of(session: Session, place: Place, *, lock: bool, base: bool = False) -> StructureFacts:
    """Read the structure a request names, of its revision and its project; or refuse (404).

    The base of a differential is refused, as no request names it, unless ``base`` asks it: the
    reading of a differential against it (US-3050).
    """
    facts = structure_facts(session, place.project_id, place.structure_id, lock=lock, base=base)
    if facts.revision_id != place.revision_id:
        raise NotFoundError(NOT_FOUND)
    return facts


def judge_revision(
    session: Session, project_id: UUID, revision_id: UUID, running: UUID | None = None
) -> None:
    """Refuse a write the state forbids, the first missing condition named (409).

    The revision is read under ``FOR SHARE``: its marking and its abandonment wait for the write,
    and the project of a current revision cannot leave its cycle meanwhile (``exitProject`` asks
    it to have none). ``running`` is the background task that writes, which is not counted.
    """
    _judge_state(session, project_id, revision_id, lock=True)
    if not no_background_task_running(session, project_id, running):
        raise ConflictError(
            STATE_FORBIDS_OPERATION, {"missing_condition": NO_BACKGROUND_TASK_RUNNING}
        )


def refuse_before_lock(
    session: Session,
    project_id: UUID,
    revision_id: UUID,
    running: UUID | None = None,
    place: Place | None = None,
) -> None:
    """Refuse a write at once while a background task writes, before any lock (409, US-5410).

    What ``judge_revision`` names before the task is named here too, read without a lock; ``place``
    the structure the write names, unknown before anything else (404).
    """

    def earlier() -> None:
        if place is not None:
            facts_of(session, place, lock=False)
        _judge_state(session, project_id, revision_id, lock=False)

    refuse_while_task_runs(session, project_id, running, earlier)


def _judge_state(session: Session, project_id: UUID, revision_id: UUID, *, lock: bool) -> None:
    """Refuse a terminal project, then a marked revision (409), the revision shared if ``lock``."""
    try:
        revision_draft(session, project_id, revision_id, lock=lock)
    except ConflictError:
        if project_facts(session, project_id).state in TERMINAL:
            raise ConflictError(
                STATE_FORBIDS_OPERATION, {"missing_condition": PROJECT_NOT_TERMINAL}
            ) from None
        raise


def judge_own_estimate_write(session: Session, place: Place, *, retraction: bool = False) -> None:
    """Refuse a write of the tree of an own estimate that waits for its update, by the first cause.

    ``own_estimate_whole`` on one a marking pruned, then ``own_estimate_up_to_date`` on one out of
    date, after the conditions of the state of the revision, as its commands say it
    (``StructureCommand``; 409, WF-RIS-0070). Nothing for any other structure, nor for an own
    estimate consumed. The state is read before the lock of the structure: a write of the main
    structure that follows it is ordered after this one.

    ``retraction`` a write that only takes away (``deleteNode``, ``setPredecessors``): on an own
    estimate out of date alone it goes through, the way out of the project manager when the update
    is refused (WF-RIS-0070, #4595); never on one pruned. A write that may add judges that it only
    takes away, under the lock (``set_predecessors``).
    """
    missing = own_estimate_lacks(session, place.project_id, place.structure_id)
    if retraction and missing == (OWN_ESTIMATE_UP_TO_DATE,):
        return
    if missing:
        raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": missing[0]})


@contextmanager
def _recorded(
    session: Session, place: Place, writer: Writer, change: tuple[UndoneKind, tuple[UUID, ...]]
) -> Generator[Recording]:
    """Open the entry of the history of a write, or a frame that keeps nothing without a stack."""
    author, session_id = writer.act.author, writer.session_id
    if author is None or session_id is None:
        yield Recording()
        return
    kind, node_ids = change
    stack = UndoStack(place.revision_id, author, session_id)
    entry = RecordedChange(place.project_id, stack, kind, node_ids, writer.act.at)
    # Named through its package: the function bears the name of the file that declares it.
    with history.recording(session, entry) as frame:
        yield frame


class Write:
    """A write of the tree under the lock of its structure, the tree read under that lock."""

    def __init__(
        self,
        session: Session,
        place: Place,
        writer: Writer,
        frame: Recording,
        inert: Collection[UUID] = (),
    ) -> None:
        """Lock the structure, then read it, its tree and its links under the lock.

        The links in conflict are taken before the write, so that the replay that follows judges
        what moved against them, whatever links the write deletes (``kept``); the links themselves
        are what the short path reads the nodes it gives back with (``count``). A write whose
        columns are all inert names the nodes it writes (``inert``): its structure and its links
        are read as rows, those nodes alone as objects of the session (``read_inert``, #3540).
        """
        self.session = session
        self.place = place
        self.writer = writer
        self.frame = frame
        self.facts = facts_of(session, place, lock=True)
        project_id, structure_id = place.project_id, place.structure_id
        self._tree: Tree | None = None
        self.inert: InertTree | None = None
        self.links: Sequence[LinkColumns]
        if inert:
            self.inert = read_inert(session, project_id, structure_id, inert)
            self.links = read_link_rows(session, project_id, structure_id)
        else:
            self._tree = read_tree(session, project_id, structure_id)
            self.links = read_links(session, project_id, structure_id)
        self.touched: set[UUID] = set()
        self.conflicts = read_conflicts(session, project_id, structure_id)

    @property
    def tree(self) -> Tree:
        """Give the tree of the structure as objects of the session, read under the lock.

        Read with the structure but for a write whose columns are all inert, which holds it as rows
        (``inert``), and reads it only if it takes the whole path after all (``redate``).
        """
        if self._tree is None:
            self._tree = read_tree(self.session, self.place.project_id, self.place.structure_id)
        return self._tree

    def name(self, node_ids: tuple[UUID, ...]) -> None:
        """Name the nodes of the entry when the write knows them only once its rows are judged."""
        self.frame.name(node_ids)

    def before(self, node_ids: Collection[UUID]) -> None:
        """Hand the history the nodes the write touches, as they are before it.

        Those a write whose columns are all inert names were read as objects under the lock of the
        structure (``read_inert``): their rows are taken from them, not read again (US-5770).
        """
        self.touched.update(node_ids)
        inert = self.inert
        held = None if inert is None or inert.nodes.keys() != set(node_ids) else inert
        objects = None if held is None else (held.nodes, held.tasks)
        self.frame.keep_before(taken(self.session, self.place.project_id, node_ids, objects))

    def reshape(self) -> None:
        """Bring the tree the write holds to what it wrote so far, its engine not replayed yet.

        For a write that goes on to judge on the lines it created, moved or removed (US-5420):
        what the replay does at its end (``reshaped``), by the same function.
        """
        self.session.flush()
        place = self.place
        self._tree = reshaped(self.session, place.project_id, place.structure_id, self.tree)

    def redate(
        self,
        blamed: tuple[UUID | None, str] | None,
        origin: Origin = None,
        repriced: Collection[UUID] = (),
        entered: tuple[str, ...] = (),
        among: Mapping[UUID, Named] | None = None,
    ) -> Redated:
        """Replay the engine on the structure written, keep what it computes, advance it.

        Beyond the horizon (WF-PLA-0150), refused naming the task written — its node, null for a
        task created, and its label (422 ``PROJECT_HORIZON_EXCEEDED``) —, or, for a write that
        writes no task (``blamed`` none), the task that finishes last; a loop of links named from
        ``origin`` (422 ``LINK_CYCLE``). Nothing is written. The facts of the structure read under
        its lock are handed to the replay, not read again (#2492). The nodes of the other kinds the
        tasks ``repriced`` bear are priced again with those of the tasks redated, and those of the
        nodes it touches (``before``): a task written, or the task a line written is under. A node
        priced again beyond its column is refused at ``entered``, the pointers of the fields of the
        request that redate (``RepricedBeyondColumnError``, #3094); without them, without a field.
        The tree read under the lock is handed to the replay, which brings it to what the write
        made of it rather than read it again (``reshaped``, US-2250); the write holds it after. A
        write of several tasks names ``among`` them, by task, what each is called when the engine
        finds it beyond the horizon — a paste, the row of its block (#3624) —, a task none of them
        as the tree has it (a successor pushed); ``among`` given, ``blamed`` is none.
        """
        if among is not None and blamed is not None:
            msg = "a write names one task or several, not both"
            raise ValueError(msg)
        named = (
            Blamed(among, origin)
            if among is not None
            else None
            if blamed is None
            else Blamed(Named(*blamed), origin)
        )
        priced = (*repriced, *self.touched)
        held = Holding(self.facts, named, self.conflicts, priced, self.tree)
        with refused_at(entered):
            redated = redated_structure(self.session, self.place, self.writer.act, held)
        self._tree = redated.reading.tree
        return redated

    def count(
        self, items: Mapping[UUID, WorkBreakdownItem] | None = None
    ) -> Redated[NodeColumns, TaskColumns] | Redated:
        """Count a write that can move no date nor change an amount; give the structure it leaves.

        The short path (US-2250): the engine is not replayed and the tree not read again; the
        instant of the structure's dates stays, its counter advances (``structure_counted``). The
        nodes it touched (``before``) and their ancestors are read from the tree it holds — as rows
        but the nodes it wrote, for a write that named them inert (``inert``) —, on the calendars of
        their tasks alone, as the whole path reads them: no task moved, no node priced again.
        ``items`` the work breakdown the write read to judge an attachment, not read again.
        """
        session, place = self.session, self.place
        session.flush()
        counter = structure_counted(
            session, place.project_id, place.structure_id, self.writer.act.at
        )
        if self.inert is None:
            return self._counted(self.tree, counter, items)
        return self._counted(self.inert.tree, counter, items)

    def _counted[N: NodeColumns, T: TaskColumns](
        self,
        tree: Tree[N, T],
        counter: int,
        items: Mapping[UUID, WorkBreakdownItem] | None,
    ) -> Redated[N, T]:
        """Give the structure a write counted leaves, read from the tree it holds."""
        session, place = self.session, self.place
        shown = {each for node_id in self.touched for each in (node_id, *tree.ancestors(node_id))}
        given = shown & tree.tasks.keys()
        default = lone_default_calendar(session)
        calendars = calendars_of(session, place.project_id, given, default=default)
        structure = (place, self.facts.scheduled_at, self.facts.is_main)
        read = (tree, self.links, self.conflicts)
        reading = CountedReading(session, structure, read, calendars, items)
        return Redated(reading, frozenset(), counter)

    def after(self, node_ids: Collection[UUID]) -> None:
        """Hand the history the nodes the write touched, as they are after it, redated."""
        self.frame.keep_after(taken(self.session, self.place.project_id, node_ids))


def redated_structure(
    session: Session,
    place: Place,
    act: Act,
    held: Holding,
) -> Redated:
    """Replay the engine on a structure its caller holds the lock of; give it as it now stands.

    What a write of the tree does once it has written (``Write.redate``), and an undoing or a
    redoing, whose frame holds the lock of the structure (``history.undo``). ``held`` is what the
    caller read under that lock (``Holding``): the facts of the structure, what it names if the
    engine refuses, the links in conflict read before the write, the tasks whose nodes of the other
    kinds are priced again whether they moved or not, and the tree it read before it wrote, brought
    to what it made of it rather than read again (``reshaped``, US-2250).
    """
    done = replayed(session, place.project_id, place.structure_id, act.at, held)
    reading = Reading(session, (place, act.at, done.is_main), done.tree, done.links, done.calendars)
    return Redated(reading, done.moved, done.counter, done.reinflated)


@dataclass(frozen=True, slots=True)
class Redated[N: NodeColumns = Node, T: TaskColumns = Task]:
    """A structure written and redated: its reading, the tasks moved, its counter, what it priced.

    ``reinflated`` the nodes of the other kinds whose amounts or year their hooks changed. Its
    reading is of objects of the session, or of rows but the nodes written (``Write.count``).
    """

    reading: Reading[N, T]
    moved: frozenset[UUID]
    counter: int
    reinflated: frozenset[UUID] = frozenset()

    def written(self, node_ids: Collection[UUID], former: Collection[UUID] = ()) -> NodesWritten:
        """Give what the write gives back: its nodes, their ancestors and the tasks it moved.

        The ancestors are those of the nodes written and of the tasks moved, and ``former`` — the
        ancestors a deletion or a move left, still in the structure —, but the written; the moved
        are the tasks, not summaries nor ancestors, it redated without writing them. The reinflated
        are the nodes of the other kinds priced again without being written, and the leaves that
        bear them, but the written and the ancestors; the totals those of the whole structure.
        """
        tree = self.reading.tree
        written = set(node_ids)
        left = {each for each in former if each in tree.nodes and each not in written}
        rescheduled = {
            each for each in self.moved if each not in written | left and not tree.is_summary(each)
        }
        above = left | {
            ancestor
            for each in written | rescheduled
            for ancestor in tree.ancestors(each)
            if ancestor not in written
        }
        reading = self.reading
        priced = {each for each in self.reinflated if each in tree.nodes and each not in written}
        bearing = {
            parent
            for each in priced
            if (parent := tree.nodes[each].parent_id) is not None
            and parent not in written | above
            and not tree.is_summary(parent)
        }
        reading.prefetch([*written, *above])
        lines = [each for each in tree.nodes if each not in tree.tasks]
        return NodesWritten(
            nodes=tuple(reading.node(each) for each in tree.ordered(written)),
            ancestors=tuple(reading.node(each) for each in tree.ordered(above)),
            rescheduled=tuple(reading.schedule(each) for each in tree.ordered(rescheduled)),
            task_count=len(tree.tasks),
            structure_lock_version=self.counter,
            reinflated=tuple(self._inflation(each) for each in tree.ordered(priced | bearing)),
            totals=StructureTotals(len(lines), reading.totals(lines)),
            of_main=reading.is_main,
        )

    def _inflation(self, node_id: UUID) -> InflationView:
        """Give the amounts of a node priced again: a line's own, a task's summed."""
        reading = self.reading
        if node_id in reading.tree.tasks:
            summed = reading.sums[node_id]
            return InflationView(node_id, summed.budgeted, summed.reestimated, None)
        own = reading.figures[node_id]
        return InflationView(node_id, own.budgeted, own.reestimated, own.consumption_year)


def hold_before_lock(session: Session) -> None:
    """Take what the facets of the other kinds hold before the lock of a structure (#2615).

    Taken by every write of the tree, not only by those of a line: the lock is shared, so cheap
    when nothing changes a nature, and a single order of locks (the natures, then the structure)
    leaves no write to guess whether it may reach a line — a deletion of a task does.
    """
    for hooks in facets().values():
        hooks.before_lock(session)


def _judged(session: Session, place: Place, writer: Writer, *, retraction: bool) -> None:
    """Judge a write of the tree before its lock: the facets, the revision, the own estimate.

    The structure named is read first (404), the revision judged under its lock (409), the own
    estimate after it; what the facets hold before the structure is taken first
    (``FacetHooks.before_lock``, #2615), but once no background task is seen to write (US-5410).
    """
    if not writer.holds_revision:
        refuse_before_lock(session, place.project_id, place.revision_id, writer.running, place)
    hold_before_lock(session)
    facts_of(session, place, lock=False)
    judge_revision(session, place.project_id, place.revision_id, writer.running)
    judge_own_estimate_write(session, place, retraction=retraction)


@contextmanager
def writing(
    session: Session,
    place: Place,
    writer: Writer,
    change: tuple[UndoneKind, tuple[UUID, ...]],
    inert: Collection[UUID] = (),
) -> Generator[Write]:
    """Frame a write of the tree: judged, recorded, under the lock of its structure.

    The structure named is read first (404), the revision judged under its lock (409), the entry
    of the history opened, then the structure locked and its tree read; what the facets hold
    before the structure is taken first (``FacetHooks.before_lock``, #2615). The block hands the
    snapshots (``Write.before``, ``Write.after``); a block that raises keeps nothing. ``inert``
    the nodes a write whose columns are all inert writes, the others read as rows (``Write``).
    """
    _judged(session, place, writer, retraction=False)
    with _recorded(session, place, writer, change) as frame:
        yield Write(session, place, writer, frame, inert)


@contextmanager
def retracting(
    session: Session,
    place: Place,
    writer: Writer,
    change: tuple[UndoneKind, tuple[UUID, ...]],
) -> Generator[Write]:
    """Frame a write that may only take away, as ``writing`` does but for an own estimate.

    An own estimate out of date lets it through (``judge_own_estimate_write``); the write judges,
    under the lock, that it only takes away, and that the own estimate is not pruned meanwhile.
    """
    _judged(session, place, writer, retraction=True)
    with _recorded(session, place, writer, change) as frame:
        write = Write(session, place, writer, frame)
        # Read again under the lock: a marking may have pruned the own estimate since the first
        # reading, which let this write through, and nothing goes through on one pruned.
        missing = own_estimate_lacks(session, place.project_id, place.structure_id)
        if OWN_ESTIMATE_WHOLE in missing:
            raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": OWN_ESTIMATE_WHOLE})
        yield write
