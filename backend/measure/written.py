# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a write of the branches writes, and where its time goes (US-4870, EP-45).

Three probes, for the measure of the branches (``branches.py``), each read inside the transaction
the measure rolls back:

- **the rows written by table**, from what PostgreSQL counts of the transaction itself
  (``pg_stat_xact_user_tables``), the partitions of a project counted under their table: rows
  inserted, updated, deleted, read before and after the operation;
- **the rows written by structure**: the rows of the project the transaction inserted or updated
  (their ``xmin`` is its own, or one of its savepoints'), in every table that names a structure,
  and in every table that names a node, by the structure of the node — the rows deleted are not
  there, which the count by table gives;
- **the replay of each structure** by the redating that ends the copy of a revision
  (``redate_copy``, US-3070/L6): its call of ``reschedule`` timed, structure by structure, while the
  probe is laid (``timing_replays``).

The part of each trigger and of each foreign key is read by another probe, the plans of the
statements an opening sends (``explained.py``).
"""

import importlib
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from time import perf_counter
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import BigInteger, Text, cast, column, func, select, table, text

from waterfall.core.planning.interface import redate_copy
from waterfall.core.planning.tables import Node
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping

    from sqlalchemy import ColumnElement, TableClause
    from sqlalchemy.orm import Session

type Counts = dict[str, tuple[int, int, int]]
"""Rows inserted, updated and deleted, by table."""

# The tables of the schema of the service that name a project and a structure, or a project and a
# node: partitioned tables and plain ones, never a partition, which its table stands for.
_NAMING = text(
    """
    SELECT c.relname, bool_or(a.attname = 'structure_id') AS names_structure
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = current_schema()
    JOIN pg_attribute a ON a.attrelid = c.oid AND NOT a.attisdropped
    WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
      AND a.attname IN ('structure_id', 'node_id')
      AND EXISTS (
        SELECT 1 FROM pg_attribute p
        WHERE p.attrelid = c.oid AND p.attname = 'project_id' AND NOT p.attisdropped
      )
    GROUP BY c.relname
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
# The name the redating of a copy calls for each structure, in the module that defines it.
_REPLAY = "reschedule"
# The identifier of the transaction, on 32 bits as ``xmin`` is: its savepoints draw theirs after it.
_TRANSACTION = text("SELECT (pg_current_xact_id()::text::bigint % 4294967296)::bigint")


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


def table_rows(counts: Counts) -> tuple[dict[str, Any], ...]:
    """Give the counts by table as the rows of a report, the most written first."""
    ordered = sorted(counts.items(), key=lambda item: (-sum(item[1]), item[0]))
    return tuple(
        {"table": name, "inserted": ins, "updated": upd, "deleted": dels}
        for name, (ins, upd, dels) in ordered
    )


def transaction_of(session: Session) -> int:
    """Give the identifier of the transaction of ``session``, drawn now if it has none yet."""
    return int(session.execute(_TRANSACTION).scalar_one())


def _own(named: TableClause, transaction: int) -> ColumnElement[bool]:
    """Give the condition of a row the transaction wrote: its ``xmin`` not below its identifier."""
    return cast(cast(named.c.xmin, Text), BigInteger) >= transaction


def _naming(session: Session) -> list[tuple[str, bool]]:
    return [(str(name), bool(direct)) for name, direct in session.execute(_NAMING).all()]


def structures_written(session: Session, project_id: UUID, transaction: int) -> Counter[UUID]:
    """Count the rows of the project the transaction inserted or updated, by structure.

    ``transaction`` its identifier (``transaction_of``), read before it wrote: a row whose
    ``xmin`` is not below it is its own, or a savepoint's; no other transaction writes the project
    measured, which the measure holds alone.
    """
    node = Node.__table__
    found: Counter[UUID] = Counter()
    for name, direct in _naming(session):
        named = table(
            name, column("project_id"), column("structure_id"), column("node_id"), column("xmin")
        )
        own = _own(named, transaction)
        if direct:
            statement = (
                select(named.c.structure_id, func.count())
                .where(named.c.project_id == project_id, own)
                .group_by(named.c.structure_id)
            )
        else:
            statement = (
                select(node.c.structure_id, func.count())
                .select_from(named)
                .join(
                    node,
                    (node.c.project_id == named.c.project_id) & (node.c.id == named.c.node_id),
                )
                .where(named.c.project_id == project_id, own)
                .group_by(node.c.structure_id)
            )
        for structure_id, count in session.execute(statement).all():
            if structure_id is not None:
                found[structure_id] += int(count)
    return found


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


@contextmanager
def timing_replays() -> Generator[Replays]:
    """Time each replay the redating of a copy makes while the block runs, then lift the probe.

    The redating calls ``reschedule`` for each structure of the copy (``redate_copy``): the name it
    calls, in the module that defines it, is replaced by the same function timed, then put back,
    whatever the block raises. Nothing else of the service is touched.
    """
    module = importlib.import_module(redate_copy.__module__)
    original: Callable[..., object] = getattr(module, _REPLAY)
    replays = Replays()

    def timed(*arguments: Any, **named: Any) -> object:
        started = perf_counter()
        try:
            return original(*arguments, **named)
        finally:
            structure_id = arguments[2]
            replays.seconds[structure_id] = replays.seconds.get(structure_id, 0.0) + (
                perf_counter() - started
            )

    setattr(module, _REPLAY, timed)
    try:
        yield replays
    finally:
        setattr(module, _REPLAY, original)
