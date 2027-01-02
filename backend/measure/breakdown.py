# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A long operation broken down: what PostgreSQL takes, what Python does, and by which steps.

The merge of a differential, the occurrence of a risk, the opening and the marking of a revision
(US-5780): each is given as a ``Ready``, which prepares the operation in the transaction of a run —
nothing of it timed — and gives the work to time. ``measured`` plays it once to warm it, then:

- **timed**, ``runs`` times, as the service runs it, its plans never asked: the whole duration, its
  statements and the seconds the client waits for them (``clocking``) — the part of PostgreSQL, the
  transfer included; what remains is the computation of Python. The steps it went through
  (``tracing``) are read in the same runs: each copy, deletion and replay of a structure, by the
  step that asked for it, with the structure it touched and what became of it;
- **decomposed**, ``EXPLAINED_RUNS`` times at most, in passes of their own as the owner of the
  tables (``explained.py``): the statements by what they write, each trigger and each foreign key,
  those to a partitioned table apart. ``EXPLAIN ANALYZE`` slows them: their parts are read against
  their own total, never against the duration above.

Every run is one transaction, rolled back whole; the database is vacuumed and analysed after the
passes decomposed, whose rows are dead, before what is measured next. An operation refused because
own estimates are out of date (409, ``OWN_ESTIMATES_OUT_OF_DATE``) is said not measured, with its
reason; any other refusal is raised. ``widen`` gives the database more sets of partitions, empty,
for what their number costs; ``partition_sets`` counts those it holds.
"""

import inspect
import sys
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from statistics import median
from time import perf_counter
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import event, func, select, text
from sqlalchemy.orm import Session

from measure.explained import Explained, as_service, decomposition, explaining
from measure.figures import summarise
from measure.report import Measure
from measure.written import structure_kinds
from waterfall.core.planning.interface import rebase_unless_signalled, recompose_own_estimate
from waterfall.core.planning.interface.closing import (
    delete_structure_nodes_among,
    delete_structure_nodes_but,
)
from waterfall.core.planning.interface.copying import copy_nodes, copy_structure_nodes
from waterfall.core.planning.interface.differential_deletion import delete_structure_nodes
from waterfall.core.planning.interface.reference import redate_copy
from waterfall.core.planning.rescheduling import replayed
from waterfall.core.revisions.interface import (
    before_marking,
    create_project_partitions,
    mark_revision,
    merge_parts,
    prune_own_estimates,
)
from waterfall.core.risks.marking import OWN_ESTIMATES_OUT_OF_DATE
from waterfall.platform.errors import ConflictError
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping, Sequence
    from types import CodeType

    from measure.report import Scalar
    from waterfall.platform.database import Database

type Work = Callable[[], object]
type Ready = Callable[[Session], Work]
"""Prepares an operation in the transaction of a run, and gives what of it is timed."""

EXPLAINED_RUNS = 3
"""The passes whose plans are read, at most: they say the parts, the timed runs the duration."""

_MILLISECOND = 1000
_TOOL = 3
_SETS = text(
    "SELECT count(*) FROM pg_inherits "
    "WHERE inhparent = to_regclass('node') AND NOT inhdetachpending"
)


@dataclass(slots=True)
class Clocked:
    """The statements a block sent, and the seconds their client waited for them."""

    statements: int = 0
    seconds: float = 0.0


@contextmanager
def clocking(session: Session) -> Generator[Clocked]:
    """Time the statements the block sends on the connection of ``session``, from the client.

    A statement sent with many rows of parameters is one here.
    """
    connection = session.connection()
    clocked = Clocked()
    sent: list[float] = []

    def before(*_arguments: object) -> None:
        sent.append(perf_counter())

    def after(*_arguments: object) -> None:
        clocked.seconds += perf_counter() - sent.pop()
        clocked.statements += 1

    event.listen(connection, "before_cursor_execute", before)
    event.listen(connection, "after_cursor_execute", after)
    try:
        yield clocked
    finally:
        event.remove(connection, "before_cursor_execute", before)
        event.remove(connection, "after_cursor_execute", after)


# --- The steps ------------------------------------------------------------------------------------


def _copied(held: Mapping[str, Any]) -> tuple[UUID, ...]:
    """Give the structures a copy fills: the identifiers of the copy, its nodes not yet added."""
    return tuple(held["copy"].identifiers.values())


def _placed(held: Mapping[str, Any]) -> tuple[UUID, ...]:
    return (held["place"].structure_id,)


def _named(held: Mapping[str, Any]) -> tuple[UUID, ...]:
    return (held["structure_id"],)


def _none(_held: Mapping[str, Any]) -> tuple[UUID, ...]:
    return ()


type _Step = tuple[str, Callable[[Mapping[str, Any]], tuple[UUID, ...]]]
# What an operation goes through, by the code of its function: its name, and the structures it
# writes, read in its arguments.
_STEPS: dict[CodeType, _Step] = {
    before_marking.__code__: ("before the marking", _none),
    recompose_own_estimate.__code__: ("recompose an own estimate", _placed),
    rebase_unless_signalled.__code__: ("update an own estimate", _placed),
    merge_parts.__code__: ("merge the parts", _none),
    mark_revision.__code__: ("mark", _none),
    prune_own_estimates.__code__: ("prune the own estimates", _none),
    redate_copy.__code__: ("redate the copy", _none),
    copy_nodes.__code__: ("copy the nodes", _copied),
    copy_structure_nodes.__code__: ("copy the nodes", _copied),
    delete_structure_nodes.__code__: ("delete the nodes", _placed),
    delete_structure_nodes_but.__code__: ("delete the nodes but those kept", _named),
    delete_structure_nodes_among.__code__: ("delete some nodes", _named),
    replayed.__code__: ("replay the engine", _named),
}


@dataclass(slots=True)
class Call:
    """One call of a step: the steps it was called within, its structures, its seconds."""

    code: CodeType
    path: tuple[str, ...]
    structures: tuple[UUID, ...]
    started: float
    seconds: float = 0.0


@contextmanager
def tracing() -> Generator[list[Call]]:
    """Read the steps the block goes through, in their order; their code alone is read.

    A step an exception leaves is closed as one that returns: PostgreSQL's refusal caught by its
    caller leaves the steps after it under the same ones as before.
    """
    calls: list[Call] = []
    under: list[Call] = []

    def started(code: CodeType, _offset: int) -> None:
        name, structures_of = _STEPS[code]
        # The callback is called by the function it watches: its arguments are in that frame.
        callback = inspect.currentframe()
        watched = None if callback is None else callback.f_back
        held = {} if watched is None else watched.f_locals
        path = (*(under[-1].path if under else ()), name)
        call = Call(code, path, structures_of(held), perf_counter())
        calls.append(call)
        under.append(call)

    def left(code: CodeType, _offset: int, _value: object) -> None:
        # An exception unwinds every function: that event cannot be asked of a code alone.
        if code not in _STEPS:
            return
        while under:
            call = under.pop()
            if call.code is code:
                call.seconds = perf_counter() - call.started
                return

    monitoring = sys.monitoring
    events = monitoring.events
    monitoring.use_tool_id(_TOOL, "measure steps")
    try:
        monitoring.register_callback(_TOOL, events.PY_START, started)
        monitoring.register_callback(_TOOL, events.PY_RETURN, left)
        monitoring.register_callback(_TOOL, events.PY_UNWIND, left)
        monitoring.set_events(_TOOL, events.PY_UNWIND)
        for code in _STEPS:
            monitoring.set_local_events(_TOOL, code, events.PY_START | events.PY_RETURN)
        yield calls
    finally:
        for code in _STEPS:
            monitoring.set_local_events(_TOOL, code, 0)
        monitoring.set_events(_TOOL, 0)
        monitoring.register_callback(_TOOL, events.PY_START, None)
        monitoring.register_callback(_TOOL, events.PY_RETURN, None)
        monitoring.register_callback(_TOOL, events.PY_UNWIND, None)
        monitoring.free_tool_id(_TOOL)


def _touched(
    structures: Sequence[UUID], before: Mapping[UUID, str], after: Mapping[UUID, str]
) -> str:
    """Say what a step wrote: the kind of its structure, and whether the operation left it there.

    A base alone is born and deleted by the operations measured: one of neither reading is a base.
    """
    if not structures:
        return ""
    if len(structures) > 1:
        return f"{len(structures)} structures"
    one = structures[0]
    kind = after.get(one) or before.get(one) or "base"
    born = "" if one in before else ", born in the operation"
    gone = "" if one in after else ", deleted before its end"
    return f"{kind}{born}{gone}"


# --- The runs -------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Run:
    """One run timed: its seconds, its statements, its steps by path and by structure touched.

    ``prepared`` the copies of nodes its preparation asked, which nothing else counts: an operation
    read by its whole transaction would count them as its own.
    """

    seconds: float
    clocked: Clocked
    prepared: int
    steps: Mapping[tuple[str, str], tuple[int, float]]


def _played[T](database: Database, work: Callable[[Session], T]) -> T:
    with Session(database.engine) as session:
        try:
            return work(session)
        finally:
            session.rollback()


def run_once(database: Database, project_id: UUID, ready: Ready) -> Run:
    """Play the operation once as the service does, timed to its last flush, and roll it back."""

    def work(session: Session) -> Run:
        with tracing() as prepared:
            operation = ready(session)
            session.flush()
        before = structure_kinds(session, project_id)
        with clocking(session) as clocked, tracing() as calls:
            started = perf_counter()
            operation()
            session.flush()
            seconds = perf_counter() - started
        after = structure_kinds(session, project_id)
        counts: Counter[tuple[str, str]] = Counter()
        taken: dict[tuple[str, str], float] = {}
        for call in calls:
            key = (" > ".join(call.path), _touched(call.structures, before, after))
            counts[key] += 1
            taken[key] = taken.get(key, 0.0) + call.seconds
        copied = sum(_STEPS[call.code][1] is _copied for call in prepared)
        steps = {key: (counts[key], taken[key]) for key in taken}
        return Run(seconds, clocked, copied, steps)

    return _played(database, work)


def _explained_once(owner: Database, role: str, ready: Ready) -> tuple[Explained, float]:
    """Play the operation once in a session of the owner that took the service's role."""

    def work(session: Session) -> tuple[Explained, float]:
        as_service(session, role)
        operation = ready(session)
        session.flush()
        with explaining(session, role) as explained:
            started = perf_counter()
            operation()
            session.flush()
            seconds = perf_counter() - started
        return explained, seconds

    return _played(owner, work)


def _steps_of(runs: Sequence[Run]) -> tuple[dict[str, Scalar], ...]:
    """Give the steps of the last run, in their order, each with its median over the runs."""
    return tuple(
        {
            "step": path,
            "structure": structure,
            "calls": calls,
            "median_ms": round(
                median(each.steps.get((path, structure), (0, 0.0))[1] for each in runs)
                * _MILLISECOND,
                1,
            ),
        }
        for (path, structure), (calls, _) in runs[-1].steps.items()
    )


_PARTS_NOTE = (
    "postgres: the client waiting for its statements, the transfer included; python: the rest; a "
    "step counts those named under it"
)


def _ms(seconds: Sequence[float]) -> float:
    return round(median(seconds) * _MILLISECOND, 1)


@dataclass(frozen=True, slots=True)
class Operation:
    """An operation to measure: its name, its project, how it is prepared, what to say of it."""

    name: str
    project_id: UUID
    ready: Ready
    notes: tuple[str, ...] = field(default=())


def _vacuumed(owner: Database) -> None:
    """Vacuum and analyse the database as its owner, outside a transaction."""
    with owner.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("VACUUM (ANALYZE)"))


def measured(
    database: Database, operation: Operation, runs: int, owner: Database | None
) -> tuple[Measure, ...]:
    """Measure an operation, then decompose it as the ``owner`` of the tables, if one is given.

    Refused at its first run for own estimates out of date, it is given alone, not measured: the
    other parts of the report are kept. Any other refusal is raised, a defect of the product.
    """
    try:
        run_once(database, operation.project_id, operation.ready)
    except ConflictError as refused:
        if refused.code != OWN_ESTIMATES_OUT_OF_DATE:
            raise
        reason = f"not measured: {refused.code} {dict(refused.params)}"
        return (Measure(operation.name, notes=(*operation.notes, reason)),)
    timed = [run_once(database, operation.project_id, operation.ready) for _ in range(runs)]
    with database.transaction() as session:
        sets = partition_sets(session)
        role = str(session.execute(select(func.current_user())).scalar_one())
    found = Measure(
        name=operation.name,
        summary=summarise([each.seconds for each in timed]),
        facts={
            "partition_sets": sets,
            "copies_prepared": timed[-1].prepared,
            "statements": timed[-1].clocked.statements,
            "postgres_median_ms": _ms([each.clocked.seconds for each in timed]),
            "python_median_ms": _ms([each.seconds - each.clocked.seconds for each in timed]),
        },
        rows=_steps_of(timed),
        notes=(
            *operation.notes,
            _PARTS_NOTE,
        ),
    )
    if owner is None:
        return (found,)
    passes = [
        _explained_once(owner, role, operation.ready) for _ in range(min(runs, EXPLAINED_RUNS))
    ]
    _vacuumed(owner)
    explained, seconds = [each for each, _ in passes], [each for _, each in passes]
    return found, decomposition(f"{operation.name}, decomposed", explained, seconds)


# --- The sets of partitions -----------------------------------------------------------------------


def partition_sets(session: Session) -> int:
    """Count the sets of partitions of the database: a project's each, or held in reserve."""
    return int(session.execute(_SETS).scalar_one())


def widen(database: Database, sets: int) -> int:
    """Bring the database to ``sets`` sets of partitions, those added empty and no project's.

    Written for good: the set measured is loaded or restored again before the next measure. A
    database that holds as many already is left as it is. Gives the sets added.
    """
    with database.transaction() as session:
        missing = max(0, sets - partition_sets(session))
    for _ in range(missing):
        with database.transaction() as session:
            create_project_partitions(session, new_id())
    return missing
