# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the branches cost to carry (US-4870, EP-45; #5851, #5714), rolled back.

``make measure-core ONLY=branches`` reads, on PRJ-001 of the witness (three own estimates) and on
the project of twenty risks the loader writes beside it (``waterfall.witness.branches``), the
duration and the rows written — by table and by structure (``written.py``) — of:

- **the marking** of the current revision, which prunes the own estimates whole and up to date;
- **the locks the marking holds**: the marking as the worker runs it (``run_marking``), and the
  seconds it holds the revision, and the rows of the tasks and of the nodes (``locks.py``, #6753);
- **the opening of a revision after that ordinary marking**, a copy of it: the own estimates pruned;
- **the recomposition** of an own estimate so pruned, in the revision just opened;
- **the opening of a revision after the merge of an amendment**: a differential opened, a duration
  entered in it, merged by the loader's merge (``load_merge``), which marks the revision; the own
  estimates out of date by the merge are pruned against their base, which the copy takes up once
  (US-4890, #6404);
- **the recomposition** of an own estimate so pruned against its base, in the revision just opened:
  the wait at the first opening of its grid (US-4890/L2);
- **the update** of an own estimate whole, out of date by a duration entered in the main structure;
- **the opening of the grid** of an own estimate whole, read as ``listNodes`` serves a branch:
  against its base, each node with its mark and its base (US-4920).

Every duration is read on the path of the service: the operation runs in the transaction of the
run as the service runs it, no savepoint around it. What each step wrote is counted in a pass of
its own, untimed, played after the timed runs: there each step runs in a savepoint (``apart``),
whose identifiers its rows carry — a savepoint the service does not make.

Each of the two openings is decomposed: the replay of each structure by the redating that ends the
copy, summed by kind — the main structure, the own estimates, their bases, the amendments
(``timing_replays``) —, in the timed runs; then, in passes of their own as the owner of the tables
(``explained.py``), the time of every trigger and of every foreign key, and of the statements by
what they write — the statements of the opening alone, the probes read outside the plans. The
passes of the decomposition are slower than the timed ones, the plans being
timed node by node: their parts are read against their own total, which they report.

Each marking and each opening says its own estimates by state — pruned, whole, consumed —, and a
note says when some are whole: a copy takes each whole with its base, and two openings are only
alike when their own estimates are in the same states.

A run is one transaction, rolled back whole, the marking and the merge with it: the next run, and
the other parts, read the witness as it was. One run of each warms the statements first, and is
not counted. No objective is set (US-4870): the figures are reports.
"""

from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from statistics import median
from time import perf_counter
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from measure.explained import (
    Explained,
    as_service,
    explaining,
    owner_address_from_environment,
)
from measure.figures import summarise
from measure.locks import Hold, holding
from measure.reading import measure_whole, read_branch_once
from measure.report import Measure, Scalar
from measure.target import PROJECT_CODE, MeasureError, database_of, locate
from measure.writing import entered_leaf, entry
from measure.written import (
    Counts,
    Rows,
    apart,
    rows_written,
    structure_kinds,
    structure_rows,
    table_rows,
    tables_written,
    timing_replays,
    written_between,
)
from waterfall.core.planning.interface import (
    NodeFilters,
    Place,
    Writer,
    list_nodes,
    load_merge,
    open_differential,
    rebase_differential,
    recompose_own_estimate,
    update_task_facet,
)
from waterfall.core.projects.interface import Viewer
from waterfall.core.revisions.interface import (
    KEPT,
    create_revision,
    list_cost_structures,
    mark_revision,
    own_estimate_state,
    run_marking,
)
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.witness.branches import CODE as BRANCHES_CODE

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from sqlalchemy import Connection

    from measure.target import Target
    from waterfall.platform.database import Database

PROJECTS = (PROJECT_CODE, BRANCHES_CODE)
"""The projects measured: the witness's, and the one of twenty risks beside it."""
OWN_ESTIMATE = "risk"
"""The kind of the structure of an own estimate (``STRUCTURE_KINDS`` of the revisions)."""
_LABEL = "measure"
_VERSION = "measure"
_MILLISECOND = 1000
# The delay of the lock of the API (US-5080, EP-39): what a write that meets a row held waits for.
# To read from ``platform/database.py`` once US-5080 is taken up again in the branch.
_API_LOCK_TIMEOUT_S = 10


@dataclass(frozen=True, slots=True)
class OwnEstimates:
    """The own estimates of a revision, by state: pruned, whole, consumed by their risk's merge."""

    pruned: int
    whole: int
    consumed: int

    def facts(self) -> dict[str, Scalar]:
        """Give the three counts, as the facts of a measure."""
        return {
            "own_estimates_pruned": self.pruned,
            "own_estimates_whole": self.whole,
            "own_estimates_consumed": self.consumed,
        }

    def note(self) -> str | None:
        """Say how many are whole, when some are: a copy takes each whole, with its base."""
        if not self.whole:
            return None
        total = self.pruned + self.whole + self.consumed
        return (
            f"{self.whole} own estimate(s) of {total} whole, not pruned: a revision opened copies "
            "each whole, with its base"
        )


@dataclass(frozen=True, slots=True)
class Step:
    """One operation of a run: its seconds, and what it wrote, by table and by structure.

    ``tables`` the writes by table, a row written twice counted twice; ``rows`` the rows written
    and left, each once, by table and by structure, counted in the pass of the counting alone,
    empty in a timed one; ``kinds`` the kind of every structure of the
    project once it ran, bases included; ``own`` the own estimates of the revision it marked or
    opened, by state.
    """

    seconds: float
    tables: Counts
    rows: Rows
    kinds: Mapping[UUID, str]
    own: OwnEstimates | None = None


@dataclass(slots=True)
class Steps:
    """The steps of the runs of a project, by operation, with what the decomposition read."""

    steps: dict[str, list[Step]] = field(default_factory=dict[str, list[Step]])
    replays: dict[str, list[dict[str, float]]] = field(
        default_factory=dict[str, list[dict[str, float]]]
    )
    notes: dict[str, list[str]] = field(default_factory=dict[str, list[str]])
    # The role of the service, when the plans of the openings are read (``explained.py``) in a
    # session of the owner which took it; and what they gave.
    explain_as: str | None = None
    explained: list[Explained] = field(default_factory=list[Explained])
    # Whether the steps are those of the pass that counts, each in a savepoint, untimed; and the
    # step of each operation that pass gave, for the runs timed.
    counting: bool = False
    counted: dict[str, Step] = field(default_factory=dict[str, Step])
    # What the marking held, run as the worker runs it, one per timed run.
    holds: list[Hold] = field(default_factory=list[Hold])

    def add(self, name: str, step: Step) -> None:
        """Keep the step of an operation."""
        self.steps.setdefault(name, []).append(step)


def _manager_act(target: Target) -> Act:
    return Act(target.manager_id, utc_now())


def _written(session: Session, target: Target, steps: Steps, work: Callable[[], object]) -> Step:
    """Run ``work``, timed as the service runs it, or counted when ``steps`` is the counting's.

    Timed, ``work`` runs in the transaction alone, no savepoint around it, and only the writes by
    table are read, before and after it; counted, it runs in a savepoint of its own (``apart``),
    the rows it wrote counted by table and by structure — its seconds are then not a measure. The
    probes are read outside ``work``, never timed with it.
    """
    project_id = target.place.project_id
    with ExitStack() as stack:
        since = stack.enter_context(apart(session)) if steps.counting else None
        tables = tables_written(session)
        started = perf_counter()
        work()
        session.flush()
        seconds = perf_counter() - started
        rows = Rows({}, Counter()) if since is None else rows_written(session, project_id, since)
        moved = written_between(tables, tables_written(session))
    return Step(seconds, moved, rows, structure_kinds(session, project_id))


def _own_estimates(session: Session, target: Target, revision_id: UUID) -> list[UUID]:
    """Give the own estimates of a revision of the project, in the order of their identifier."""
    viewer = Viewer(target.manager_id, ())
    structures = list_cost_structures(session, target.place.project_id, revision_id, viewer)
    return sorted(each.structure_id for each in structures if each.kind == OWN_ESTIMATE)


def _census(states: Mapping[UUID, tuple[bool, bool]]) -> OwnEstimates:
    """Count the own estimates by state: consumed first, then pruned, the others whole."""
    consumed = sum(1 for _, is_consumed in states.values() if is_consumed)
    pruned = sum(1 for is_pruned, is_consumed in states.values() if is_pruned and not is_consumed)
    return OwnEstimates(pruned, len(states) - consumed - pruned, consumed)


def _states(session: Session, target: Target, revision_id: UUID) -> dict[UUID, tuple[bool, bool]]:
    """Give, for each own estimate of a revision, whether it is pruned, and whether consumed."""
    project_id = target.place.project_id
    found: dict[UUID, tuple[bool, bool]] = {}
    for structure_id in _own_estimates(session, target, revision_id):
        state = own_estimate_state(session, project_id, structure_id)
        found[structure_id] = (state.pruned, state.consumed)
    return found


def _opened(session: Session, target: Target, steps: Steps, opening: str) -> UUID:
    """Open a revision, its replays timed, and keep its step under ``opening``; give it.

    When the plans are read (``steps.explain_as``), they are those of the opening alone: the probes
    of ``_written`` are read outside.
    """
    act, viewer = Act(None, utc_now()), Viewer(target.manager_id, ())
    opened: list[UUID] = []

    def work() -> None:
        with ExitStack() as stack:
            if steps.explain_as is not None:
                steps.explained.append(stack.enter_context(explaining(session, steps.explain_as)))
            opened.append(
                create_revision(session, target.place.project_id, act, viewer).revision_id
            )
            session.flush()

    with timing_replays() as replays:
        step = _written(session, target, steps, work)
    steps.replays.setdefault("open", []).append(replays.by_kind(step.kinds))
    _counted(steps, opening, step, _census(_states(session, target, opened[0])))
    return opened[0]


def _counted(steps: Steps, name: str, step: Step, own: OwnEstimates) -> None:
    """Keep the step of a marking or of an opening, with its own estimates by state."""
    steps.add(name, replace(step, own=own))
    note = own.note()
    if note is not None:
        steps.notes.setdefault(name, []).append(note)


def after_marking(session: Session, target: Target, steps: Steps, *, opening: str) -> None:
    """Mark the current revision, open the next, recompose an own estimate pruned in it.

    ``opening`` the name the opening is kept under. An own estimate the marking left whole — out
    of date at the marking — is not recomposed: the step is then missing, and a note says so.
    """
    act = Act(None, utc_now())
    marking = _written(
        session,
        target,
        steps,
        lambda: mark_revision(session, target.place.revision_id, _name(), KEPT, act),
    )
    _counted(steps, "mark", marking, _census(_states(session, target, target.place.revision_id)))
    revision_id = _opened(session, target, steps, opening)
    _recomposed(session, target, steps, (revision_id, "recompose"))


def held_by_marking(session: Session, target: Target, steps: Steps) -> None:
    """Mark the current revision as the worker does, and keep how long it held its locks (#6753).

    Not the counting's pass, which is untimed: the hold of the timed runs is what is read.
    """
    if steps.counting:
        return
    payload = {"revision_id": str(target.place.revision_id), "version_name": _name()}
    with holding(session) as held:
        run_marking(session, payload, Act(target.manager_id, utc_now()))
    steps.holds.append(held)


def _name() -> str:
    return f"{_VERSION} {uuid4().hex}"


def _recomposed(session: Session, target: Target, steps: Steps, where: tuple[UUID, str]) -> None:
    """Recompose the first own estimate pruned of a revision just opened, kept under a name.

    ``where`` the revision and the name of the step; a note says when none is pruned there.
    """
    revision_id, name = where
    states = _states(session, target, revision_id)
    pruned = [each for each, (is_pruned, consumed) in states.items() if is_pruned and not consumed]
    if not pruned:
        steps.notes.setdefault(name, []).append(
            "no own estimate is pruned in the revision opened: nothing to recompose"
        )
        return
    place = Place(target.place.project_id, revision_id, pruned[0])
    writer = Writer(_manager_act(target), None)
    steps.add(
        name,
        _written(session, target, steps, lambda: recompose_own_estimate(session, place, writer)),
    )


def _merged(session: Session, target: Target) -> None:
    """Open an amendment, enter a duration in it, and merge it by the loader's merge."""
    place = target.place
    act = _manager_act(target)
    opened = open_differential(
        session, (place.project_id, place.revision_id), _LABEL, Writer(act, None)
    )
    session.flush()
    amendment = Place(place.project_id, place.revision_id, opened)
    leaf = entered_leaf(list_nodes(session, amendment, NodeFilters(kinds=("task",))).items)
    update_task_facet(session, amendment, leaf.node_id, entry(leaf, "duration"), Writer(act, None))
    session.flush()
    load_merge(session, amendment, (_VERSION, None), act)
    session.flush()


def after_merge(session: Session, target: Target, steps: Steps, *, opening: str) -> None:
    """Merge an amendment, which marks the revision, open the next one, recompose an own estimate.

    The own estimates the merge put out of date are pruned against their base (US-4890): the one
    recomposed in the revision opened is copied from that base, the wait the screen tells at the
    first opening of its grid.
    """
    _merged(session, target)
    revision_id = _opened(session, target, steps, opening)
    _recomposed(session, target, steps, (revision_id, "recompose against base"))


def update(session: Session, target: Target, steps: Steps) -> None:
    """Enter a duration in the main structure, then update an own estimate whole it put late.

    An own estimate pruned is recomposed first, untimed, when none of the revision is whole.
    """
    place = target.place
    states = _states(session, target, place.revision_id)
    live = [each for each, (_, consumed) in states.items() if not consumed]
    whole = [each for each in live if not states[each][0]]
    if not live:
        steps.notes.setdefault("update", []).append("the project has no own estimate to update")
        return
    chosen = whole[0] if whole else live[0]
    own = Place(place.project_id, place.revision_id, chosen)
    writer = Writer(_manager_act(target), None)
    if not whole:
        recompose_own_estimate(session, own, writer)
        session.flush()
    leaf = entered_leaf(list_nodes(session, place, NodeFilters(kinds=("task",))).items)
    update_task_facet(session, place, leaf.node_id, entry(leaf, "duration"), writer)
    session.flush()
    steps.add(
        "update",
        _written(session, target, steps, lambda: rebase_differential(session, own, writer, None)),
    )


def _rolled_back(database: Database, work: Callable[[Session], None]) -> None:
    with Session(database.engine) as session:
        try:
            work(session)
        finally:
            session.rollback()


def _runs(database: Database, work: Callable[[Session, Steps], None], runs: int) -> Steps:
    """Play ``work`` once to warm it, then ``runs`` times timed, then once to count what it wrote.

    Each play is rolled back. The warming and the timed runs take the path of the service; the
    last play, the counting's, runs each step in a savepoint (``_written``), after the timed runs so
    that nothing it leaves — the locks of its savepoints on the rows it read — precedes them.
    """
    _rolled_back(database, lambda session: work(session, Steps()))
    steps = Steps()
    for _ in range(runs):
        _rolled_back(database, lambda session: work(session, steps))
    counting = Steps(counting=True)
    _rolled_back(database, lambda session: work(session, counting))
    steps.counted = {name: taken[0] for name, taken in counting.steps.items()}
    return steps


def _facts_of(step: Step) -> dict[str, Scalar]:
    """Give the totals of what a step wrote: writes by verb, rows by table and by structure.

    ``rows_written`` is ``rows_written_in_structures`` and ``rows_written_outside_structures``
    together; ``rows_inserted`` and ``rows_updated`` count a row as many times as it was written.
    """
    by_kind: Counter[str] = Counter()
    for structure_id, count in step.rows.structures.items():
        by_kind[step.kinds.get(structure_id, "deleted")] += count
    return {
        "rows_inserted": sum(each[0] for each in step.tables.values()),
        "rows_updated": sum(each[1] for each in step.tables.values()),
        "rows_deleted": sum(each[2] for each in step.tables.values()),
        "rows_written": sum(step.rows.tables.values()),
        "rows_written_in_structures": sum(step.rows.structures.values()),
        "rows_written_outside_structures": step.rows.outside,
        "structures_written": len(step.rows.structures),
        **{f"rows_in_{kind}_structures": count for kind, count in sorted(by_kind.items())},
        **({} if step.own is None else step.own.facts()),
    }


def _replay_facts(replays: Sequence[Mapping[str, float]]) -> dict[str, Scalar]:
    """Give the median seconds of the replays of an opening, by kind of structure, in ms."""
    kinds = sorted({kind for each in replays for kind in each})
    return {
        f"replay_{kind}_median_ms": round(
            median(each.get(kind, 0.0) for each in replays) * _MILLISECOND, 1
        )
        for kind in kinds
    }


# How a foreign key is named among the triggers of a plan (``Explained``).
_FOREIGN_KEY = "fk "
_EXPLAINED_NOTES = (
    (
        "passes as the owner of the tables, each statement of the opening explained and timed "
        "node by node: its parts are read against the total of these passes, slower than the timed "
        "runs"
    ),
    "a trigger deferred to the commit is never fired in a transaction rolled back",
)
_LOCKS_NOTES = (
    (
        "the summary is the seconds from the first statement that writes or locks a row of a task "
        "or of a node to the end of the marking, run as the worker runs it, the constraints "
        "deferred made immediate; the commit itself is not timed"
    ),
    (
        "that window is a lower bound: the marking first locks the cost structures "
        "(locking_order), which a write of the tree takes first as well, so the wait of a write "
        "lies between the rows' window and revision_lock"
    ),
    (
        "revision_lock is the whole marking, which holds the lock of the revision from its first "
        "statement"
    ),
)
_NOT_COUNTED = (
    "the pass that counts did not play this step (the state differed): what it wrote is not "
    "counted, only its durations are reported"
)
_NAMES = {
    "mark": "mark the current revision",
    "open after marking": "open a revision after a marking",
    "recompose": "recompose an own estimate",
    "open after merge": "open a revision after the merge of an amendment",
    "recompose against base": "recompose an own estimate pruned against its base",
    "update": "update an own estimate",
}


def _vacuumed(owner: Database, name: str) -> dict[str, Scalar]:
    """Vacuum and analyse the database as its owner, and say what the pass ``name`` reads.

    ``VACUUM`` runs outside a transaction, hence the autocommit. The statistics are read before
    the vacuum too (``<name>_dead_tuples_before``): what it cleaned, as the previous pass left it.
    """
    with owner.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        before = _statistics(connection)["dead_tuples"]
        connection.execute(text("VACUUM (ANALYZE)"))
        state: dict[str, Scalar] = {f"{name}_dead_tuples_before": before}
        state |= {f"{name}_{key}": value for key, value in _statistics(connection).items()}
    return state


_COPIED = ("node", "task", "estimate_line", "cost_structure", "revision")
_STATISTICS = """
    SELECT coalesce(sum(s.n_dead_tup), 0) AS dead_tuples,
           max(s.last_autovacuum) AS last_autovacuum,
           max(greatest(s.last_analyze, s.last_autoanalyze)) AS last_analyze
    FROM pg_stat_user_tables s JOIN pg_class c ON c.oid = s.relid
    WHERE s.relname = ANY(:tables) OR EXISTS (
        SELECT 1 FROM pg_inherits i JOIN pg_class p ON p.oid = i.inhparent
        WHERE i.inhrelid = c.oid AND p.relname = ANY(:tables)
    )
"""
_STATE = (
    "the database is vacuumed and analysed (VACUUM (ANALYZE)) before each timed pass: the three "
    "chains (marking, merge, update), the two decompositions (marking_decomposed, "
    "merge_decomposed) and the grid; the dead tuples, the last autovacuum and the last analyse "
    "are those of the tables copied (and their partitions), read after the vacuum, as the pass "
    "reads them, the dead tuples read before it too (_dead_tuples_before), to tell what it "
    "cleaned; the statistics of the other sessions can be published with a slight delay, so the "
    "dead tuples may be undercounted"
)


def _statistics(connection: Connection) -> dict[str, Scalar]:
    row = connection.execute(text(_STATISTICS), {"tables": list(_COPIED)}).one()
    return {
        "dead_tuples": int(row.dead_tuples),
        "last_autovacuum": "never"
        if row.last_autovacuum is None
        else row.last_autovacuum.isoformat(timespec="milliseconds"),
        "last_analyze": "never"
        if row.last_analyze is None
        else row.last_analyze.isoformat(timespec="milliseconds"),
    }


def measures_of(
    code: str, steps: Steps, replays: Mapping[str, Sequence[Mapping[str, float]]]
) -> list[Measure]:
    """Pair the durations of the steps with the facts of the counting pass, by operation."""
    found: list[Measure] = []
    for key, name in _NAMES.items():
        taken = steps.steps.get(key)
        notes = tuple(dict.fromkeys(steps.notes.get(key, ())))
        if not taken:
            if notes:
                found.append(Measure(name=f"{name} [{code}]", notes=notes))
            continue
        first = steps.counted.get(key)
        facts = {} if first is None else _facts_of(first)
        if first is None:
            notes = (*notes, _NOT_COUNTED)
        if key in replays:
            facts |= _replay_facts(replays[key])
        found.append(
            Measure(
                name=f"{name} [{code}]",
                summary=summarise([each.seconds for each in taken]),
                facts=facts,
                rows=()
                if first is None
                else (
                    *table_rows(first.tables, first.rows.tables),
                    *structure_rows(first.rows.structures, first.kinds),
                ),
                notes=notes,
            )
        )
    return found


def _explained(
    owner: Database, role: str, chain: Callable[[Session, Steps], None], runs: int
) -> tuple[list[Explained], list[float]]:
    """Play a chain ``runs`` times as the owner, the plans of its opening read; give them, timed."""
    explained: list[Explained] = []
    seconds: list[float] = []

    def once(session: Session) -> None:
        as_service(session, role)
        steps = Steps(explain_as=role)
        chain(session, steps)
        explained.extend(steps.explained)
        seconds.extend(
            step.seconds
            for name, taken in steps.steps.items()
            if name.startswith("open")
            for step in taken
        )

    for _ in range(runs):
        _rolled_back(owner, once)
    return explained, seconds


def _decomposition(name: str, explained: Sequence[Explained], seconds: Sequence[float]) -> Measure:
    """Give the parts of an opening read in its plans: the median of each over the passes."""
    triggers: dict[tuple[str, str], list[float]] = {}
    calls: dict[tuple[str, str], int] = {}
    statements: dict[str, list[float]] = {}
    sent: dict[str, int] = {}
    for each in explained:
        for key, part in each.triggers.items():
            triggers.setdefault(key, []).append(part.milliseconds)
            calls[key] = part.calls
        for kind, part in each.statements.items():
            statements.setdefault(kind, []).append(part.milliseconds)
            sent[kind] = part.calls
    passes = len(explained)
    trigger_parts = sorted(
        (
            (key, median([*values, *([0.0] * (passes - len(values)))]))
            for key, values in triggers.items()
        ),
        key=lambda item: -item[1],
    )
    by_table: dict[str, float] = {}
    for (key, table), value in trigger_parts:
        if key.startswith(_FOREIGN_KEY):
            by_table[table] = by_table.get(table, 0.0) + value
    user = sum(value for (key, _), value in trigger_parts if not key.startswith(_FOREIGN_KEY))
    return Measure(
        name=name,
        summary=summarise(list(seconds)),
        facts={
            "triggers_median_ms": round(user, 1),
            "foreign_keys_median_ms": round(sum(by_table.values()), 1),
            "statements_median_ms": round(sum(median(values) for values in statements.values()), 1),
            **{
                f"foreign_keys_on_{table}_median_ms": round(value, 1)
                for table, value in sorted(by_table.items(), key=lambda item: -item[1])
            },
        },
        rows=(
            *(
                {
                    "trigger": key,
                    "table": table,
                    "median_ms": round(value, 1),
                    "calls": calls[(key, table)],
                }
                for (key, table), value in trigger_parts
            ),
            *(
                {"statement": kind, "median_ms": round(median(values), 1), "count": sent[kind]}
                for kind, values in sorted(statements.items(), key=lambda item: -median(item[1]))
            ),
        ),
        notes=_EXPLAINED_NOTES,
    )


def measure_branches(database: Database, runs: int) -> tuple[Measure, ...]:
    """Measure the branches on PRJ-001 and on the project of twenty risks; see the module."""
    owner = database_of(owner_address_from_environment())
    found: list[Measure] = []
    for code in PROJECTS:
        try:
            target = locate(database, code)
        except MeasureError as missing:
            found.append(Measure(name=f"branches [{code}]", notes=(str(missing),)))
            continue
        found.extend(measure_project(database, owner, target, code, runs))
    return tuple(found)


def measure_project(
    database: Database, owner: Database, target: Target, code: str, runs: int
) -> tuple[Measure, ...]:
    """Measure the branches of one project, named ``code`` in the report; ``owner`` its owner's."""

    def chain_marking(session: Session, kept: Steps) -> None:
        after_marking(session, target, kept, opening="open after marking")

    def chain_merge(session: Session, kept: Steps) -> None:
        after_merge(session, target, kept, opening="open after merge")

    def chain_update(session: Session, kept: Steps) -> None:
        update(session, target, kept)

    def chain_locks(session: Session, kept: Steps) -> None:
        held_by_marking(session, target, kept)

    steps = Steps()
    replays: dict[str, list[dict[str, float]]] = {}
    state: dict[str, Scalar] = {}
    for chain, opening in (
        (chain_marking, "open after marking"),
        (chain_merge, "open after merge"),
        (chain_update, None),
    ):
        state |= _vacuumed(owner, chain.__name__.removeprefix("chain_"))
        played = _runs(database, chain, runs)
        for name, taken in played.steps.items():
            steps.steps.setdefault(name, []).extend(taken)
        steps.counted |= played.counted
        for name, notes in played.notes.items():
            steps.notes.setdefault(name, []).extend(notes)
        if opening is not None:
            replays[opening] = played.replays.get("open", [])
    found = measures_of(code, steps, replays)
    state |= _vacuumed(owner, "locks")
    found.append(locks_measure(code, _runs(database, chain_locks, runs).holds))
    state_at = len(found) - 1
    with database.transaction() as session:
        role = str(session.execute(select(func.current_user())).scalar_one())
    for chain, opening, key in (
        (chain_marking, "open a revision after a marking", "marking_decomposed"),
        (chain_merge, "open a revision after the merge of an amendment", "merge_decomposed"),
    ):
        state |= _vacuumed(owner, key)
        explained, seconds = _explained(owner, role, chain, runs)
        found.append(_decomposition(f"{opening}, decomposed [{code}]", explained, seconds))
    state |= _vacuumed(owner, "grid")
    found.append(_grid(database, target, code, runs))
    found.insert(
        state_at, Measure(name=f"state of the tables copied [{code}]", facts=state, notes=(_STATE,))
    )
    return tuple(found)


def locks_measure(code: str, holds: Sequence[Hold]) -> Measure:
    """Give how long the marking held the rows of the tasks and of the nodes, and the revision."""
    rows = [each.rows for each in holds if each.rows is not None]
    revision = [each.revision for each in holds]
    facts: dict[str, Scalar] = {
        "revision_lock_median_ms": round(median(revision) * _MILLISECOND, 1),
        "revision_lock_worst_ms": round(max(revision) * _MILLISECOND, 1),
        "api_lock_timeout_ms": _API_LOCK_TIMEOUT_S * _MILLISECOND,
    }
    if not rows:
        return Measure(
            name=f"locks held by the marking [{code}]",
            facts=facts,
            notes=("the marking wrote and locked no row of a task or of a node",),
        )
    facts["row_locks_longer_than_timeout"] = sum(1 for each in rows if each > _API_LOCK_TIMEOUT_S)
    return Measure(
        name=f"locks held by the marking [{code}]",
        summary=summarise(rows),
        facts=facts,
        notes=_LOCKS_NOTES,
    )


def _grid(database: Database, target: Target, code: str, runs: int) -> Measure:
    """Measure the reading whole of the grid of an own estimate whole of the current revision.

    Read as ``listNodes`` serves a branch, against its base (``read_branch_once``, US-4920).
    """
    with database.transaction() as session:
        states = _states(session, target, target.place.revision_id)
    whole = [each for each, (pruned, consumed) in states.items() if not pruned and not consumed]
    name = f"open the grid of a whole own estimate against its base [{code}]"
    if not whole:
        return Measure(name=name, notes=("no own estimate of the current revision is whole",))
    place = Place(target.place.project_id, target.place.revision_id, whole[0])
    return replace(measure_whole(database, place, runs, None, read_branch_once), name=name)
