# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a write of the branches writes, and where its time goes (US-4870, EP-45).

Three probes, for the measure of the branches (``branches.py``), each read inside the transaction
the measure rolls back:

- **the rows written by table**, from what PostgreSQL counts of the transaction itself
  (``pg_stat_xact_user_tables``), the partitions of a project counted under their table: rows
  inserted, updated, deleted, read before and after the operation;
- **the rows written, each once**, by table and by structure: the rows of the project the step
  inserted or updated and left there, the step run in a savepoint of its own (``apart``), whose
  identifiers its rows carry in their ``xmin`` — a row an earlier step of the transaction wrote
  counted if this one writes it again —, in every table that names the project; under a structure
  when the table names one, or a node, by the structure of the node. Every row of a table is
  under a structure, or ``outside``: the two counts cross. They are below the writes by table when
  the step writes a row twice — a node copied, then redated — or deletes one, which ``rows_written``
  does not find any more;
- **the replay of each structure** by the redating that ends the copy of a revision
  (``redate_copy``, US-3070/L6): its call of ``reschedule`` timed, structure by structure, while the
  probe is laid (``timing_replays``); a call of ``reschedule`` from elsewhere is not timed.

The part of each trigger and of each foreign key is read by another probe, the plans of the
statements an opening sends (``explained.py``).
"""

import importlib
import inspect
from annotationlib import Format
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from time import perf_counter
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Text,
    cast,
    column,
    func,
    literal_column,
    null,
    select,
    table,
    text,
)

from waterfall.core.planning.interface import redate_copy
from waterfall.core.planning.tables import Node
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping
    from types import FrameType

    from sqlalchemy.orm import Session

type Counts = dict[str, tuple[int, int, int]]
"""Rows inserted, updated and deleted, by table."""

# The tables of the schema of the service that name a project, partitioned and plain, never a
# partition, which its table stands for; and whether each names a structure, or a node.
_NAMING = text(
    """
    SELECT c.relname,
           bool_or(a.attname = 'structure_id') AS names_structure,
           bool_or(a.attname = 'node_id') AS names_node
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = current_schema()
    JOIN pg_attribute a ON a.attrelid = c.oid AND NOT a.attisdropped
    WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
      AND a.attname IN ('project_id', 'structure_id', 'node_id')
    GROUP BY c.relname
    HAVING bool_or(a.attname = 'project_id')
    ORDER BY c.relname
    """
)
_COUNTED = text(
    """
    SELECT coalesce(pg_partition_root(relid)::regclass::text, relname::text) AS name,
           sum(n_tup_ins)::bigint, sum(n_tup_upd)::bigint, sum(n_tup_del)::bigint
    FROM pg_stat_xact_user_tables
    GROUP BY 1
    """
)
# The savepoint of a step, and its mark: a row of a temporary table, dropped with the transaction,
# whose ``xmin`` is the first identifier the step draws.
_SAVEPOINT = text("SAVEPOINT measure_step")
_RELEASE = text("RELEASE SAVEPOINT measure_step")
_MARK_TABLE = text("CREATE TEMPORARY TABLE IF NOT EXISTS measure_step (step int) ON COMMIT DROP")
_MARK = text("INSERT INTO measure_step VALUES (1) RETURNING xmin::text::bigint")
# What the redating of a copy calls for each structure, in the module that defines it, and the name
# of the argument that tells the structure.
_REPLAY = "reschedule"
_REPLAYED = "structure_id"


def tables_written(session: Session) -> Counts:
    """Give the rows the transaction has inserted, updated and deleted so far, by table."""
    rows = session.execute(_COUNTED).all()
    return {str(name): (int(ins), int(upd), int(dels)) for name, ins, upd, dels in rows}


def written_between(before: Counts, after: Counts) -> Counts:
    """Give what was written between two counts, the tables nothing was written in left out."""
    found: Counts = {}
    for name, (ins, upd, dels) in after.items():
        was = before.get(name, (0, 0, 0))
        moved = (ins - was[0], upd - was[1], dels - was[2])
        if any(moved):
            found[name] = moved
    return found


def table_rows(counts: Counts, rows: Mapping[str, int] | None = None) -> tuple[dict[str, Any], ...]:
    """Give the counts by table as the rows of a report, the most written first.

    ``rows`` the rows written and left, each once, by table (``Rows.tables``): said beside the
    writes of every table that names the project, none of its rows left the step's when absent.
    """
    ordered = sorted(counts.items(), key=lambda item: (-sum(item[1]), item[0]))
    named: Mapping[str, int] = {} if rows is None else rows
    return tuple(
        {
            "table": name,
            "inserted": ins,
            "updated": upd,
            "deleted": dels,
            **({"rows_written": named[name]} if name in named else {}),
        }
        for name, (ins, upd, dels) in ordered
    )


@dataclass(frozen=True, slots=True)
class Rows:
    """The rows of the project a step wrote and left there, each once: by table and by structure.

    ``tables`` every table that names the project, its rows counted whatever they name;
    ``structures`` the same rows, under the structure each names, or the structure of the node it
    names. What ``tables`` holds beyond ``structures`` is ``outside``: rows of a table that names
    neither a structure nor a node — the revision, the structures themselves —, or of a node gone.
    """

    tables: dict[str, int]
    structures: Counter[UUID]

    @property
    def outside(self) -> int:
        """Give the rows written that no structure holds."""
        return sum(self.tables.values()) - sum(self.structures.values())


@contextmanager
def apart(session: Session) -> Generator[int]:
    """Run the block in a savepoint of its own; give the identifier its writes are drawn from.

    A row the block inserts or updates carries in its ``xmin`` the identifier of the savepoint, or
    of one the block opens under it, all drawn after the mark the savepoint writes first — a row of
    a temporary table, whose ``xmin`` the probe reads back. A row an earlier step of the same
    transaction wrote, which the block updates again, is the block's then: its new version carries
    the block's identifier. The savepoint is released on a normal exit; on an error, the
    transaction the measure rolls back takes it with it.

    A savepoint the service does not make: a block is counted in it, never timed (``branches.py``).
    """
    session.execute(_SAVEPOINT)
    session.execute(_MARK_TABLE)
    since = int(session.execute(_MARK).scalar_one())
    yield since
    session.execute(_RELEASE)


def _naming(session: Session) -> list[tuple[str, bool, bool]]:
    return [
        (str(name), bool(structure), bool(node))
        for name, structure, node in session.execute(_NAMING).all()
    ]


def rows_written(session: Session, project_id: UUID, since: int) -> Rows:
    """Count the rows of the project written since the mark ``since`` (``apart``) and still there.

    No other transaction writes the project measured, which the measure holds alone.
    """
    node = Node.__table__
    tables: dict[str, int] = {}
    structures: Counter[UUID] = Counter()
    for name, names_structure, names_node in _naming(session):
        named = table(
            name, column("project_id"), column("structure_id"), column("node_id"), column("xmin")
        )
        own = (named.c.project_id == project_id) & (
            cast(cast(named.c.xmin, Text), BigInteger) >= since
        )
        if names_structure:
            statement = select(named.c.structure_id, func.count()).where(own)
        elif names_node:
            statement = (
                select(node.c.structure_id, func.count())
                .select_from(named)
                .outerjoin(
                    node,
                    (node.c.project_id == named.c.project_id) & (node.c.id == named.c.node_id),
                )
                .where(own)
            )
        else:
            statement = select(null(), func.count()).select_from(named).where(own)
        counted = session.execute(statement.group_by(literal_column("1"))).all()
        tables[name] = sum(int(count) for _, count in counted)
        for structure_id, count in counted:
            if structure_id is not None:
                structures[structure_id] += int(count)
    return Rows({name: count for name, count in tables.items() if count}, structures)


def structure_kinds(session: Session, project_id: UUID) -> dict[UUID, str]:
    """Give the kind of every structure of the project, bases included."""
    rows = session.execute(
        select(CostStructure.id, CostStructure.kind).where(CostStructure.project_id == project_id)
    ).all()
    return {row[0]: str(row[1]) for row in rows}


def structure_rows(
    written: Mapping[UUID, int], kinds: Mapping[UUID, str]
) -> tuple[dict[str, Any], ...]:
    """Give the rows written by structure as the rows of a report, by kind then the most written."""
    ordered = sorted(written.items(), key=lambda item: (kinds.get(item[0], "?"), -item[1]))
    return tuple(
        {
            "structure": str(structure_id),
            "kind": kinds.get(structure_id, "deleted"),
            "rows_written": count,
        }
        for structure_id, count in ordered
    )


@dataclass(slots=True)
class Replays:
    """The replays of the structures the redating of a copy made: seconds, by structure."""

    seconds: dict[UUID, float] = field(default_factory=dict[UUID, float])

    def by_kind(self, kinds: Mapping[UUID, str]) -> dict[str, float]:
        """Give the seconds of the replays by kind of structure: main, amendment, risk, base."""
        found: dict[str, float] = {}
        for structure_id, seconds in self.seconds.items():
            kind = kinds.get(structure_id, "unknown")
            found[kind] = found.get(kind, 0.0) + seconds
        return found


def replayed_structure(
    signature: inspect.Signature, arguments: tuple[Any, ...], named: Mapping[str, Any]
) -> object:
    """Give the structure a call of ``reschedule`` replays, however its arguments are passed."""
    return signature.bind(*arguments, **named).arguments[_REPLAYED]


def _from_copy(frame: FrameType | None) -> bool:
    """Tell whether the frame of a call of ``reschedule`` was called by the redating of a copy."""
    caller = None if frame is None else frame.f_back
    return caller is not None and caller.f_code is redate_copy.__code__


@contextmanager
def timing_replays() -> Generator[Replays]:
    """Time each replay the redating of a copy makes while the block runs, then lift the probe.

    The redating calls ``reschedule`` for each structure of the copy (``redate_copy``): the name it
    calls, in the module that defines it, is replaced by the same function, timed when the redating
    of a copy calls it — and not when the same module calls it otherwise, a change of the reference
    —, then put back, whatever the block raises. Nothing else of the service is touched.
    """
    module = importlib.import_module(redate_copy.__module__)
    original: Callable[..., object] = getattr(module, _REPLAY)
    # Its annotations name what the module imports for its types alone: left unevaluated.
    signature = inspect.signature(original, annotation_format=Format.FORWARDREF)
    replays = Replays()

    def timed(*arguments: Any, **named: Any) -> object:
        if not _from_copy(inspect.currentframe()):
            return original(*arguments, **named)
        try:
            structure_id = replayed_structure(signature, arguments, named)
        except TypeError, KeyError:
            # A call its function refuses: let it say why, untimed.
            return original(*arguments, **named)
        started = perf_counter()
        try:
            return original(*arguments, **named)
        finally:
            if isinstance(structure_id, UUID):
                replays.seconds[structure_id] = replays.seconds.get(structure_id, 0.0) + (
                    perf_counter() - started
                )

    setattr(module, _REPLAY, timed)
    try:
        yield replays
    finally:
        setattr(module, _REPLAY, original)
