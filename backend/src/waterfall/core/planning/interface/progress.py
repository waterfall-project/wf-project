# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The state of a task: not started, started, completed (``setTaskProgress``; EP-06, US-1410).

A leaf is started, completed or reopened by a gesture of the Kanban, at the counter read, on the
day of the gesture by default (WF-PLA-0130, WF-RAE-0030). The first condition the gesture lacks is
named by a 409 ``STATE_FORBIDS_OPERATION``, in the order of the card (``KanbanCommand``):
``task_is_milestone`` (a task not started that is no milestone, completed), ``task_without_lines``
(a task that bears a line besides the provisions, completed: the entry of its remaining to commit
completes it), ``task_not_milestone`` (a milestone, started), ``completed_milestone``
(``not_started``, for a task that is not a completed milestone); then the conditions of
``edit_remaining`` the gesture is an entry of: the phase of the project, ``project_in_progress`` on
the main structure alone, by the rule the commands of a structure state
(``structure_phase_conditions``, #2494), then those of the revision (``revision_draft``,
``no_background_task_running``). A summary is refused by 422 ``SUMMARY_TASK_DERIVED``, naming its
direct subordinates: its state and its dates are derived from theirs at the reading (``Reading``,
WF-PLA-0040), never sent. The gestures of a card of the Kanban, and the conditions each lacks, are
judged by the same rule (``progress_commands``, US-1590/L1). A completion is not dated before the
start of its task (422 ``VALUE_OUT_OF_RANGE`` on ``/occurred_on``, the start named; WF-PLA-0130,
#2495); the day of the gesture is the current day by default (``current_day``). A milestone
completed carries ``started_on`` equal to ``completed_on``; reopened, it loses both, the only task
that returns to not started. ``load_progress`` writes the state of a task of the witness at the
instant it imposes.

A task bearing a line besides the provisions is completed by its remaining to commit instead
(US-1580/L2): ``write_remaining`` frames the re-estimate of a line (``setLineRemaining``), whose
facet the estimate writes, and completes its task when the last of its open lines is set to nought
— none of its lines keeps a remaining, the estimate tells (``RemainingChange.keeps_open``) —, in
the same write, at the date the entry sends (``completed_on``, WF-RAE-0040, WF-PLA-0130). A task
not started is started and completed that day, a milestone too, which never goes through the
started state: both carry ``started_on`` equal to ``completed_on`` (WF-RAE-0030); a task started
keeps its start, which the completion may not precede (422 ``VALUE_OUT_OF_RANGE`` on
``/completed_on``). Without a date, 422 ``COMPLETION_DATE_REQUIRED`` on ``/completed_on``, the task
named, and nothing is written. The state of a summary is derived (WF-PLA-0040), its own lines
included (US-1590/L1): one of them set to nought, the last that held open a summary whose
subordinates are all completed, completes it at the date sent — kept on its facet, the latest of
which and of its subordinates' it is completed at (WF-PLA-0130) —, refused as a leaf's is without
a date or before its start. Reopening or restarting a leaf puts back to started the summaries above
it that their own line completed, and clears the day they were completed at (``_closed_above``): a
completion kept on their facet would be stale, and read by the next one (WF-PLA-0130, #2768); the
history keeps them in the entry of the gesture, which undone completes them again at that day.
Several lines are re-estimated in one write, the engine replayed once (``write_remainings``,
US-5420). The line is judged before the revision, in the order of its
``remaining_entry``: ``task_not_completed``, then ``line_not_provision`` — a line of a category of
provision, which the tree holds as the estimate tells it (``Tree.provisions``), never judged by the
risk it came from (EP-08, "Ce qui reconnaît une ligne de provision"; #4378) —, then the phase of
the project (``project_in_progress``), then ``revision_draft``, ``project_not_terminal`` and
``no_background_task_running``.
"""

from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, cast

from sqlalchemy import exists, select

from waterfall.core.planning.carrying import borne
from waterfall.core.planning.entering import enter_lines, lines_named
from waterfall.core.planning.interface.facets import FacetWrite, calendars_of
from waterfall.core.planning.shaping import stamp
from waterfall.core.planning.snapshotting import taken
from waterfall.core.planning.tables import Node, Task
from waterfall.core.planning.tree import TASK, held_again, read_tree
from waterfall.core.planning.views import COMPLETED, NOT_STARTED, STARTED, state_of
from waterfall.core.planning.writing import (
    NodesWritten,
    Place,
    Writer,
    facts_of,
    writing,
)
from waterfall.core.projects.interface import TERMINAL, current_day, project_facts
from waterfall.core.revisions.interface import structure_phase_conditions
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    STATE_FORBIDS_OPERATION,
    VALIDATION_FAILED,
    ConflictError,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from datetime import date
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.calendars import Applicable
    from waterfall.core.planning.entering import LinesWrite
    from waterfall.core.planning.tree import Tree
    from waterfall.core.planning.views import TaskView
    from waterfall.core.planning.writing import Write
    from waterfall.platform.audit import Act

SUMMARY_TASK_DERIVED = "SUMMARY_TASK_DERIVED"
VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
TASK_NOT_COMPLETED = "task_not_completed"
LINE_NOT_PROVISION = "line_not_provision"
COMPLETION_DATE_REQUIRED = "COMPLETION_DATE_REQUIRED"
COMPLETED_ON = "/completed_on"
# The command of a structure a gesture on the state of a task is an entry of (WF-RAE-0040).
EDIT_REMAINING = "edit_remaining"
STATES = (NOT_STARTED, STARTED, COMPLETED)

# The gestures of a card of the Kanban, in their order (``KanbanCommand``); the state a gesture
# sends (``TaskProgress``); the conditions a card names (``CommandCondition``): a gesture's own,
# then those of the entry of the remaining to commit of the main structure (#2714).
type KanbanCommand = Literal["start", "complete", "reopen", "enter_remaining"]
type TaskProgress = Literal["not_started", "started", "completed"]
type GestureCondition = Literal[
    "task_is_milestone", "task_without_lines", "task_not_milestone", "completed_milestone"
]
type KanbanCondition = (
    GestureCondition
    | Literal[
        "is_contributor", "project_in_progress", "revision_draft", "no_background_task_running"
    ]
)


@dataclass(frozen=True, slots=True)
class KanbanCommandAvailability:
    """A gesture of a card, what it lacks and the state it sends (``KanbanCommandAvailability``).

    ``progress`` the state ``setTaskProgress`` receives, none for ``enter_remaining``, which writes
    nothing. The planning gives a gesture's own conditions (``progress_commands``); the board adds
    those of the entry of the remaining to commit after them.
    """

    command: KanbanCommand
    progress: TaskProgress | None
    missing_conditions: tuple[KanbanCondition, ...] = ()

    @property
    def is_available(self) -> bool:
        """Whether nothing is lacking."""
        return not self.missing_conditions


@dataclass(frozen=True, slots=True)
class ProgressEntry:
    """The state a gesture sends, at the counter read, and the day it happened (today if none)."""

    progress: str
    lock_version: int
    occurred_on: date | None = None


@dataclass(frozen=True, slots=True)
class RemainingChange:
    """A re-estimate of a line: the line, the counter read, what writes it, the date it completes.

    ``apply`` writes the facet of the line, the estimate's (``FacetWrite``); ``keeps_open`` tells,
    of the lines a task bears, in their order, whether one still holds a remaining to commit — a
    line besides the provisions whose re-estimated amount is not nought —, read once the facet is
    written; ``completed_on`` the date of the completion of the task, if the entry completes it.
    """

    node_id: UUID
    lock_version: int
    apply: Callable[[FacetWrite], None]
    keeps_open: Callable[[Session, UUID, Sequence[UUID]], bool]
    completed_on: date | None = None


@dataclass(frozen=True, slots=True)
class ProgressLoad:
    """The state of a task of the witness, and its two dates, as the fixture describes them."""

    node_id: UUID
    progress: str
    started_on: date | None
    completed_on: date | None


def _refuse(missing: str) -> ConflictError:
    """Give the 409 of a gesture, or of an entry of the remaining to commit, naming a condition."""
    return ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": missing})


def _lacking(
    progress: str, target: TaskProgress, *, milestone: bool, bears_lines: bool
) -> tuple[GestureCondition, ...]:
    """Name the conditions a gesture to ``target`` lacks on a task, in the order of the card.

    ``progress`` its state, ``bears_lines`` whether it bears a line besides the provisions.
    """
    if target == STARTED:
        return ("task_not_milestone",) if milestone else ()
    if target == COMPLETED:
        found: list[GestureCondition] = []
        if progress == NOT_STARTED and not milestone:
            found.append("task_is_milestone")
        if bears_lines:
            found.append("task_without_lines")
        return tuple(found)
    return () if progress == COMPLETED and milestone else ("completed_milestone",)


def progress_commands(
    task: TaskView, *, bears_lines: bool
) -> tuple[KanbanCommandAvailability, ...]:
    """Give the gestures of the card of a task, in the order of ``KanbanCommand`` (WF-RAE-0030).

    ``bears_lines`` whether it bears a line besides the provisions (WF-PLA-0050). ``start`` on a
    task not started that is no milestone; ``complete`` on one not completed, lacking what
    ``setTaskProgress`` refuses it for; ``reopen`` on one completed, to not started for a milestone
    and to started for another; ``enter_remaining`` on one not completed that bears a line, the
    gesture that completes it. Each with the conditions of its own that it lacks, judged as the 409
    of ``setTaskProgress`` is (``_lacking``), so that the card and the refusal name the same.
    """
    progress, milestone = task.progress, task.is_milestone

    def lacking(target: TaskProgress) -> tuple[KanbanCondition, ...]:
        return _lacking(progress, target, milestone=milestone, bears_lines=bears_lines)

    found: list[KanbanCommandAvailability] = []
    if progress == NOT_STARTED and not milestone:
        found.append(KanbanCommandAvailability("start", "started", lacking("started")))
    if progress != COMPLETED:
        found.append(KanbanCommandAvailability("complete", "completed", lacking("completed")))
    else:
        back: TaskProgress = "not_started" if milestone else "started"
        found.append(KanbanCommandAvailability("reopen", back, lacking(back)))
    if progress != COMPLETED and bears_lines:
        found.append(KanbanCommandAvailability("enter_remaining", None))
    return tuple(found)


def _missing_gesture(tree: Tree, node_id: UUID, target: str) -> str | None:
    """Name the first condition a gesture on a leaf lacks, as the card of the Kanban states it."""
    # A provision is written for information (WF-PLA-0050): it holds a task back from nothing.
    bears = bool(tree.own_lines(node_id))
    # ``ProgressEntry.progress`` is the contract's ``TaskProgress``, validated at the edge.
    found = _lacking(
        tree.tasks[node_id].progress,
        cast("TaskProgress", target),
        milestone=tree.is_milestone(node_id),
        bears_lines=bears,
    )
    return found[0] if found else None


def _judge(
    session: Session, where: tuple[Place, bool], tree: Tree, node_id: UUID, entry: ProgressEntry
) -> None:
    """Refuse a gesture the task, its state or its project forbids; the first reason named.

    The task is no task of the structure (404), the counter read is not its own (412), the task is
    a summary (422), the gesture lacks a condition (409), the project is not in progress while the
    structure is the main one (409, the rule of ``edit_remaining``). ``where`` is the structure
    and whether it is the main one. A terminal project is left to the judgement of its revision
    (``project_not_terminal``).
    """
    place, main = where
    if node_id not in tree.tasks:
        raise NotFoundError(NOT_FOUND)
    node = tree.nodes[node_id]
    if node.lock_version != entry.lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": node.lock_version}
        )
    if tree.is_summary(node_id):
        named = [str(each) for each in tree.subtasks(node_id)]
        raise UnprocessableError(SUMMARY_TASK_DERIVED, {"subordinate_node_ids": named})
    missing = _missing_gesture(tree, node_id, entry.progress)
    if missing is not None:
        raise _refuse(missing)
    state = project_facts(session, place.project_id).state
    if state in TERMINAL:
        return
    phase = structure_phase_conditions(EDIT_REMAINING, state, main=main)
    if phase:
        raise _refuse(phase[0])


def _not_before_start(task: Task, day: date, pointer: str) -> None:
    """Refuse a completion dated before the start of its task, the start named (WF-PLA-0130).

    A task completed without having been started takes its completion for its start, and one
    completed already is left as it is: only a task started has a start to precede (#2495). The
    refusal (422) designates the field of the date, ``pointer``.
    """
    _not_before(task.started_on if task.progress == STARTED else None, day, pointer)


def _not_before(started: date | None, day: date, pointer: str) -> None:
    """Refuse a completion dated before a start, the start named (422 on ``pointer``)."""
    if started is not None and day < started:
        fault = FieldError(pointer, VALUE_OUT_OF_RANGE, {"minimum": started.isoformat()})
        raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))


def _dated(tree: Tree, node_id: UUID, target: str, day: date) -> None:
    """Refuse a completion dated before the start of its task (``/occurred_on``, WF-PLA-0130)."""
    if target == COMPLETED:
        _not_before_start(tree.tasks[node_id], day, "/occurred_on")


def _apply(task: Task, *, milestone: bool, target: str, day: date) -> None:
    """Put a leaf in the state a gesture sends, on the day it names.

    Started from not started: the day is its start. Completed: the day is its completion, and its
    start too when it had none — a milestone's always, it never goes through the started state.
    Reopened: a completed milestone loses both dates, any other task loses its completion. A
    gesture that sends the state the task is in changes nothing.
    """
    if task.progress == target:
        return
    if target == STARTED:
        task.started_on = task.started_on if task.progress == COMPLETED else day
        task.completed_on = None
    elif target == COMPLETED:
        task.started_on = day if milestone or task.started_on is None else task.started_on
        task.completed_on = day
    else:
        task.started_on = None
        task.completed_on = None
    task.progress = target


def set_task_progress(
    session: Session, place: Place, node_id: UUID, entry: ProgressEntry, writer: Writer
) -> NodesWritten:
    """Start, complete or reopen a leaf, at the counter read, and give the nodes written.

    Judged under the lock of the structure, the project read under that of the revision. When the
    revision itself refuses the write — marked, or a background task writing in the project —, the
    gesture is judged on the tree as it is first, for it comes before the conditions of the
    revision in the order of the contract: nothing is written either way, the read only chooses
    the condition named. A completion dated before the start is refused then (422). The dates are
    not redone: the engine replays on the structure, which counts the write and moves the date of
    calculation (``finish_overdue``).
    """
    stack = ExitStack()
    try:
        write = stack.enter_context(writing(session, place, writer, ("progress", (node_id,))))
    except ConflictError:
        main = facts_of(session, place, lock=False).is_main
        tree = read_tree(session, place.project_id, place.structure_id)
        if node_id not in tree.tasks:
            raise NotFoundError(NOT_FOUND) from None
        _judge(session, (place, main), tree, node_id, entry)
        raise
    with stack:
        tree = write.tree
        _judge(session, (place, write.facts.is_main), tree, node_id, entry)
        act = writer.act
        day = entry.occurred_on or current_day(act.at)
        _dated(tree, node_id, entry.progress, day)
        reopened = _closed_above(tree, node_id) if entry.progress != COMPLETED else ()
        kept = (node_id, *reopened)
        write.before(kept)
        _apply(
            tree.tasks[node_id],
            milestone=tree.is_milestone(node_id),
            target=entry.progress,
            day=day,
        )
        for each in reopened:
            tree.tasks[each].progress, tree.tasks[each].completed_on = STARTED, None
            stamp(tree.nodes[each], act)
        node = tree.nodes[node_id]
        node.lock_version += 1
        node.updated_at = act.at
        node.updated_by = act.author
        redated = write.redate((node_id, tree.tasks[node_id].label))
        write.after(kept)
        return redated.written((node_id,))


def _closed_above(tree: Tree, node_id: UUID) -> tuple[UUID, ...]:
    """Give the summaries above a completed task that a reopening of it reopens.

    Their facet keeps the state and the day the last line set to nought gave (``_close``); a
    subordinate reopened makes both stale, and a later completion must not read the old day.
    """
    if tree.tasks[node_id].progress != COMPLETED:
        return ()
    return tuple(each for each in tree.ancestors(node_id) if tree.tasks[each].progress == COMPLETED)


def _bearer_of(tree: Tree, node_id: UUID) -> UUID:
    """Give the task that bears a line of the structure; refuse a node that is none (404)."""
    node = tree.nodes.get(node_id)
    if node is None or node_id in tree.tasks or node.parent_id is None:
        raise NotFoundError(NOT_FOUND)
    return node.parent_id


def _judge_entry(tree: Tree, node_id: UUID, phase: str | None, *, main: bool) -> None:
    """Refuse a re-estimate the line, then the phase of its project, forbid; the first named.

    ``node_id`` the line, refused when the structure holds no such line (404). The lines of a
    completed task of the main structure are not re-estimated (``task_not_completed``,
    WF-RAE-0040); a provision line never is (``line_not_provision``, WF-RIS-0010, WF-RAE-0010), on
    any structure, as its reading says (``remaining_entry``; #4378): the tree holds the lines of a
    category of provision as the estimate tells them (``Tree.provisions``). Then ``phase``, the
    condition the phase of the project lacks (``remaining_phase``).
    """
    task_id = _bearer_of(tree, node_id)
    if main and state_of(tree, task_id).progress == COMPLETED:
        raise _refuse(TASK_NOT_COMPLETED)
    if node_id in tree.provisions:
        raise _refuse(LINE_NOT_PROVISION)
    if phase is not None:
        raise _refuse(phase)


def remaining_phase(session: Session, project_id: UUID, *, main: bool) -> str | None:
    """Name the condition of the phase of the project an entry of the remaining to commit lacks.

    The rule of ``edit_remaining`` (``structure_phase_conditions``): the project in progress, on
    the main structure; none on another structure. A terminal project is left to the judgement of
    its revision (``project_not_terminal``): none here either. A re-estimate (``setLineRemaining``)
    and a block pasted in the grid of the remaining to commit (US-4010) are judged by it alike.
    """
    state = project_facts(session, project_id).state
    if state in TERMINAL:
        return None
    phase = structure_phase_conditions(EDIT_REMAINING, state, main=main)
    return phase[0] if phase else None


def completes_at_nought(tree: Tree, task_id: UUID) -> bool:
    """Tell whether a task none of whose lines keeps a remaining is completed by it, and asks a day.

    A leaf not completed yet; a summary not completed yet whose subordinates all are (WF-PLA-0040).
    A task completed already, as on a differential structure, is left as it is (WF-RAE-0040). The
    rule of ``_complete`` and ``_close``, by which a paste in the grid of the remaining to commit
    refuses the row that would complete its task (US-4010).
    """
    if not tree.is_summary(task_id):
        return tree.tasks[task_id].progress != COMPLETED
    below = (state_of(tree, each) for each in tree.subtasks(task_id))
    if not all(each.progress == COMPLETED for each in below):
        return False
    return state_of(tree, task_id).progress != COMPLETED


def _complete(tree: Tree, task_id: UUID, day: date | None, act: Act) -> bool:
    """Complete a leaf whose last open line is set to nought, on the day sent; or refuse (422).

    Not started, it is started and completed that day, a milestone without going through the
    started state (WF-RAE-0030); started, it keeps its start, which the day may not precede
    (``_not_before_start``). A leaf completed already, as on a differential structure where the
    lines of a completed task are still re-estimated, asks for no date and is left as it is
    (WF-RAE-0040): none is written, and the answer is false.
    """
    task = tree.tasks[task_id]
    if not completes_at_nought(tree, task_id):
        return False
    day = _required(task_id, day)
    _not_before_start(task, day, COMPLETED_ON)
    _apply(task, milestone=tree.is_milestone(task_id), target=COMPLETED, day=day)
    stamp(tree.nodes[task_id], act)
    return True


def _required(task_id: UUID, day: date | None) -> date:
    """Give the date of a completion by the remaining to commit; refuse one not sent (422)."""
    if day is None:
        named = {"task_node_id": str(task_id)}
        fault = FieldError(COMPLETED_ON, COMPLETION_DATE_REQUIRED, named)
        raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))
    return day


def _close(tree: Tree, task_id: UUID, day: date | None, act: Act) -> bool:
    """Complete a summary whose last open own line is set to nought, on the day sent (0040).

    Only once its subordinates are all completed, their own lines included: before, the line set
    to nought completes nothing, and asks for no date. Started — an own line held it open —, it is
    completed on the day sent, refused without one or before its start, the first of its
    subordinates' (422); the day is kept on its facet, the latest of which and of its
    subordinates' completions it is completed at (``own_lines``, WF-PLA-0130). Completed already, as
    on a differential structure, it is left as it is: the answer is false.
    """
    if not completes_at_nought(tree, task_id):
        return False
    state = state_of(tree, task_id)
    day = _required(task_id, day)
    _not_before(state.started_on, day, COMPLETED_ON)
    task = tree.tasks[task_id]
    task.progress, task.started_on, task.completed_on = COMPLETED, state.started_on, day
    stamp(tree.nodes[task_id], act)
    return True


def write_remaining(
    session: Session, place: Place, change: RemainingChange, writer: Writer
) -> NodesWritten:
    """Re-estimate a line at the counter read, and complete its task by it; the nodes written.

    The completion of a task by its remaining to commit (``setLineRemaining``, US-1580/L2), which
    the estimate calls with what writes the facet of the line: the batch of ``write_remainings``,
    of one.
    """
    return write_remainings(session, place, (change,), writer)


def write_remainings(
    session: Session,
    place: Place,
    changes: Sequence[RemainingChange],
    writer: Writer,
    lines: LinesWrite | None = None,
) -> NodesWritten:
    """Re-estimate lines, each at its counter read, and complete their tasks, in one write (#4886).

    One lock of the structure, one reading of its tree, one replay of the engine, one entry of the
    history. Each line is judged, written and its task completed in the order given, on what those
    before it leave (``_reestimated``): the last subordinate of a summary may be completed by one,
    and the summary by the next. What is written is what as many writes of one line would leave,
    but the counter of the structure, which advances once: a re-estimate moves no date — neither a
    figure nor the state of a task is one the engine reads —, so that replaying once is replaying
    each time. The first line refused is the one these writes would refuse, by the same refusal, and
    nothing is written.

    The line and the task written are both kept by the entry of the history, the task only when it
    is completed. When the revision itself refuses the write, the first entry is judged on the tree
    as it is first, as a gesture is. ``lines`` the other lines an import writes in the same write,
    none of them re-estimated by ``changes``: entered before them (``enter_lines``), the entry of
    the history then named as theirs is.
    """
    node_ids = tuple(dict.fromkeys(each.node_id for each in changes))
    others = None if lines is None else lines_named(lines)
    if not node_ids and others is None:
        msg = "a write of the remaining to commit names a line"
        raise ValueError(msg)
    named = () if others is None else others.every
    if not set(named).isdisjoint(node_ids):
        msg = "a line re-estimated is not written otherwise in the same write"
        raise ValueError(msg)
    kind = "remaining" if others is None else "paste"
    stack = ExitStack()
    try:
        write = stack.enter_context(writing(session, place, writer, (kind, (*named, *node_ids))))
    except ConflictError:
        if others is None:
            main = facts_of(session, place, lock=False).is_main
            tree = read_tree(session, place.project_id, place.structure_id)
            phase = remaining_phase(session, place.project_id, main=main)
            _judge_entry(tree, node_ids[0], phase, main=main)
        raise
    with stack:
        bearers = _bearers(write.tree, node_ids)
        touched = (*named, *(each for pair in bearers.items() for each in pair))
        before = taken(session, place.project_id, dict.fromkeys(touched))
        write.touched.update(named)
        former: set[UUID] = set()
        receiving: set[UUID] = set()
        if lines is not None and others is not None:
            former, receiving = enter_lines(write, lines, others)
            write.reshape()
        tree, tasks = write.tree, tuple(dict.fromkeys(bearers.values()))
        calendars = calendars_of(session, place.project_id, tasks)
        phase = remaining_phase(session, place.project_id, main=write.facts.is_main)
        entered: dict[UUID, None] = {}
        for change in changes:
            if entered and tree.is_summary(_bearer_of(tree, change.node_id)):
                held_again(session, place.project_id, tree)
            entered.update(dict.fromkeys(_reestimated(write, change, calendars, phase)))
        # A task enters the entry of the history only when it is written: kept unchanged, it
        # would refuse the undoing of the line after another write of the task (UNDO_CONFLICT).
        written = (*named, *entered)
        write.touched.update(written)
        write.frame.keep_before(tuple(each for each in before if each.object_id in written))
        write.name(written)
        blamed = (tasks[0], tree.tasks[tasks[0]].label) if others is None else None
        redated = write.redate(blamed, None, (*former, *receiving, *tasks))
        write.after(written)
        kept = () if others is None else others.kept
        return redated.written((*kept, *entered), former)


def _bearers(tree: Tree, node_ids: Sequence[UUID]) -> dict[UUID, UUID]:
    """Give the task that bears each line named, those the structure does not hold left out."""
    lines = (each for each in node_ids if each in tree.nodes and each not in tree.tasks)
    return {each: _bearer_of(tree, each) for each in lines}


def _reestimated(
    write: Write,
    change: RemainingChange,
    calendars: Mapping[UUID, Applicable],
    phase: str | None,
) -> tuple[UUID, ...]:
    """Re-estimate a line in a write open already, and complete its task by it; the nodes written.

    The line is no line of the structure (404), the counter read is not its own (412), then its
    entry lacks a condition (409, ``_judge_entry``). The facet is written, refusing what it does not
    accept (422); then, when none of the lines of a task keeps a remaining to commit, the task is
    completed — a leaf (``_complete``), a summary whose subordinates are all completed
    (``_close``). ``calendars`` the calendar applicable to each task, ``phase`` what the phase of
    the project lacks: neither changes from a re-estimate to the next.
    """
    session, place, tree, act = write.session, write.place, write.tree, write.writer.act
    main, node_id = write.facts.is_main, change.node_id
    task_id = _bearer_of(tree, node_id)
    node = tree.nodes[node_id]
    if node.lock_version != change.lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": node.lock_version}
        )
    _judge_entry(tree, node_id, phase, main=main)
    bearer = borne(tree, task_id, calendars[task_id], is_main=main)
    change.apply(FacetWrite(session, place.project_id, place.revision_id, node_id, bearer, act))
    stamp(node, act)
    closes = not change.keeps_open(session, place.project_id, tree.lines(task_id))
    completes = _close if tree.is_summary(task_id) else _complete
    if closes and completes(tree, task_id, change.completed_on, act):
        return (node_id, task_id)
    return (node_id,)


def load_progress(session: Session, project_id: UUID, load: ProgressLoad, act: Act) -> None:
    """Write the state of a task of the witness, at the instant it imposes.

    By the rules of the state: a leaf, its dates those of its state — none when not started,
    a start when started, both when completed, a milestone's equal and never
    started. No gesture is judged: the witness tells where its tasks stand. The task counts one
    write.
    """
    row = session.execute(
        select(Node, Task)
        .join(Task, (Task.project_id == Node.project_id) & (Task.node_id == Node.id))
        .where(Node.project_id == project_id, Node.id == load.node_id)
        .with_for_update(of=Node)
    ).one_or_none()
    if row is None:
        raise NotFoundError(NOT_FOUND)
    node, task = row
    summary = session.scalar(
        select(
            exists().where(
                Node.project_id == project_id, Node.parent_id == node.id, Node.kind == TASK
            )
        )
    )
    faults = _load_faults(load, summary=bool(summary), milestone=task.duration_value == 0)
    if faults:
        raise UnprocessableError(VALIDATION_FAILED, fields=tuple(faults))
    task.progress = load.progress
    task.started_on = load.started_on
    task.completed_on = load.completed_on
    node.lock_version += 1
    node.updated_at = act.at
    node.updated_by = act.author
    session.flush()


def _load_faults(load: ProgressLoad, *, summary: bool, milestone: bool) -> list[FieldError]:
    """Name what a state of the witness gets wrong: its kind of task, its dates."""
    faults: list[FieldError] = []
    if load.progress not in STATES:
        faults.append(FieldError("/progress", VALIDATION_FAILED))
    if summary:
        faults.append(FieldError("/node_id", SUMMARY_TASK_DERIVED))
    if load.progress == STARTED and milestone:
        faults.append(FieldError("/progress", VALIDATION_FAILED))
    if (load.progress == NOT_STARTED) != (load.started_on is None):
        faults.append(FieldError("/started_on", VALIDATION_FAILED))
    if (load.progress == COMPLETED) != (load.completed_on is not None):
        faults.append(FieldError("/completed_on", VALIDATION_FAILED))
    if load.progress == COMPLETED and milestone and load.started_on != load.completed_on:
        faults.append(FieldError("/started_on", VALIDATION_FAILED))
    return faults
