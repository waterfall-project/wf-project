# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tasks and the lines written before ``0081`` receive the revision of their node (US-5760).

A data migration, apart from the schema (``docs/dev/sql.md``, rule 3), and out of the transaction of
the migrations, as an index created ``CONCURRENTLY`` is (``0056``): the rows are filled partition by
partition, revision by revision, ``BATCH_ROWS`` at most at a time, each batch a transaction of its
own on a connection beside that of the run, which keeps the lock of the run.

Most of these rows are of marked revisions, whose guard refuses any write. Each batch turns off the
guard of the changes of the partition it writes (``<table>_refuse_marked_update``), for itself
alone, as ``0023`` did (``_unguarded``): it names the partition, whose own guard judges it, and
turns it on again before it commits. ``ALTER TABLE … DISABLE TRIGGER`` takes the partition ``SHARE
ROW EXCLUSIVE`` until then, which refuses the ``ROW EXCLUSIVE`` of any other write, whether it names
the partition or the table: no other session writes the partition while its guard is off, and none
sees it off. A write of a marked revision waits for the batch, then meets its guard. The guard of
the table, and those of the other partitions, stay on.

A line moved to another node meanwhile, or a task moved to another structure, takes the revision
of that node or of that structure, which ``0081`` gives it (``estimate_line_follow_node``,
``task_follow_structure``). Moved before the batch holds the partition, it bears it already, and the
batch, whose write reads the rows once the lock is held, passes it. Moved after, its write waits for
the batch, then reads the row again, filled, and gives it that of its new node or structure.

That lock is awaited ``LOCK_WAIT`` at most, the batch rolled back when it is refused and tried again
after ``LOCK_RETRY_SECONDS`` (rule 6). So is a batch that PostgreSQL chooses as the victim of a
deadlock, with a write that holds a row of the batch, then asks the partition the batch holds: it
waits beyond ``deadlock_timeout``, so it may be the one that finds the cycle. The rows filled call
the autovacuum to the partition being filled, whose lock refuses that of a batch: PostgreSQL cancels
it for who has waited ``deadlock_timeout``, a second by default, which ``LOCK_WAIT`` therefore
exceeds. Under half a second, the filling of the reference set stopped behind each autovacuum, for
minutes. ``BATCH_ROWS`` keeps the hold far below the ten seconds a request of the API waits for a
lock: the longest on the reference set is in the notes of US-5760
(``docs/roadmap/EP-40-lectures-et-performance.md``).

Before it gives back the hand, the migration checks what it did, and fails otherwise: no row without
a revision, none with another than that of its node, no guard of the two tables or of a partition
left off. Stopped or failed, it is run again: it fills only the rows without a revision.

The descent does nothing: the column goes, with its values, in that of ``0081``.
"""

import logging
import time
from typing import TYPE_CHECKING
from uuid import UUID

import sqlalchemy as sa
from alembic import op
from psycopg.errors import DeadlockDetected, LockNotAvailable
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from sqlalchemy.engine import Connection

logger = logging.getLogger(__name__)

revision: str = "0082"
down_revision: str | None = "0081"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The rows a batch fills at most, its guard off and its partition closed to the other writes.
BATCH_ROWS = 5_000
# How long a batch waits for its lock — beyond ``deadlock_timeout``, so that an autovacuum gives
# way —, and the pause before it tries again; a WARNING at the first refusal, then one every
# ``LOG_EVERY_SECONDS`` at most. A migration stays on its own.
LOCK_WAIT = "1500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0

# Each table, named as the kind of the nodes its rows are the facet of.
TABLES = ("task", "estimate_line")
FIRST = UUID(int=0)

PARTITIONS_OF = """
SELECT partition.relname FROM pg_inherits
JOIN pg_class AS partition ON partition.oid = pg_inherits.inhrelid
WHERE pg_inherits.inhparent = to_regclass(:parent)
ORDER BY partition.relname
"""
# The revisions of a partition that hold a row to fill; then, of one of them, the last node of the
# next batch, after the last of the batch before. Read before the lock is asked: a row inserted
# since, or a line moved, is filled by the triggers of ``0081``.
REVISIONS_TO_FILL = """
SELECT DISTINCT node.revision_id FROM public.<partition> AS filled
JOIN public.<nodes> AS node ON node.project_id = filled.project_id AND node.id = filled.node_id
WHERE filled.revision_id IS NULL ORDER BY node.revision_id
"""
LAST_OF_BATCH = """
SELECT (array_agg(batch.id ORDER BY batch.id DESC))[1] FROM (
    SELECT node.id FROM public.<nodes> AS node JOIN public.<partition> AS filled
    ON filled.project_id = node.project_id AND filled.node_id = node.id
    WHERE node.revision_id = :revision AND node.id > :after AND filled.revision_id IS NULL
    ORDER BY node.id LIMIT :rows
) AS batch
"""
FILL_BATCH = """
UPDATE public.<partition> AS filled SET revision_id = node.revision_id
FROM public.<nodes> AS node
WHERE node.project_id = filled.project_id AND node.id = filled.node_id
AND node.revision_id = :revision AND node.id > :after AND node.id <= :last
AND filled.revision_id IS NULL
"""
GUARD_OFF = "ALTER TABLE public.<partition> DISABLE TRIGGER <table>_refuse_marked_update"
GUARD_ON = "ALTER TABLE public.<partition> ENABLE TRIGGER <table>_refuse_marked_update"

# What the migration checks: the rows of a partition without a revision, and those that bear
# another than their node's; the guards left off.
FAULTS = """
SELECT count(*) FILTER (WHERE filled.revision_id IS NULL),
    count(*) FILTER (WHERE filled.revision_id <> node.revision_id OR node.id IS NULL)
FROM public.<partition> AS filled LEFT JOIN public.<nodes> AS node
ON node.project_id = filled.project_id AND node.id = filled.node_id
WHERE filled.revision_id IS DISTINCT FROM node.revision_id OR node.id IS NULL
"""
GUARDS_OFF = """
SELECT held.relname || '.' || guard.tgname FROM pg_trigger AS guard
JOIN pg_class AS held ON held.oid = guard.tgrelid
WHERE held.relnamespace = 'public'::regnamespace AND guard.tgenabled <> 'O'
AND guard.tgname = ANY (:guards)
ORDER BY 1
"""


def _on(statement: str, table: str, partition: str) -> sa.TextClause:
    """Give a statement on a partition of a table, and on that of the nodes of its project."""
    nodes = "node" + partition.removeprefix(table)
    return sa.text(
        statement.replace("<partition>", partition)
        .replace("<nodes>", nodes)
        .replace("<table>", table)
    )


def _partitions(connection: Connection, table: str) -> list[str]:
    """Name the partitions of a table, every project's and every set's of the reserve."""
    with connection.begin():
        named = connection.scalars(sa.text(PARTITIONS_OF), {"parent": f"public.{table}"})
        return list(named)


def _fill_batch(
    connection: Connection, table: str, partition: str, batch: Mapping[str, object]
) -> tuple[int, float]:
    """Fill a batch, the guard of its partition off for it alone; give its rows and its hold.

    The hold is the time the partition was closed to the other writes, in seconds.
    """
    with connection.begin():
        connection.execute(sa.select(sa.func.set_config("lock_timeout", LOCK_WAIT, sa.true())))
        connection.execute(_on(GUARD_OFF, table, partition))
        held = time.monotonic()
        filled = connection.execute(_on(FILL_BATCH, table, partition), batch)
        connection.execute(_on(GUARD_ON, table, partition))
    return filled.rowcount, time.monotonic() - held


def _fill_briefly(
    connection: Connection, table: str, partition: str, batch: Mapping[str, object]
) -> tuple[int, float]:
    """Fill a batch, waiting ``LOCK_WAIT`` at most for its lock, until it goes."""
    refused = 0
    last_logged: float | None = None
    while True:
        try:
            return _fill_batch(connection, table, partition, batch)
        except OperationalError as error:
            if not isinstance(error.orig, DeadlockDetected | LockNotAvailable):
                raise
        refused += 1
        now = time.monotonic()
        if last_logged is None or now - last_logged >= LOG_EVERY_SECONDS:
            logger.warning(
                "lock refused %s time(s) since the last warning: table %s, step %s, "
                "trying again in %ss",
                refused,
                partition,
                "fill the revision",
                LOCK_RETRY_SECONDS,
            )
            refused, last_logged = 0, now
        time.sleep(LOCK_RETRY_SECONDS)


def _fill(connection: Connection, table: str) -> None:
    """Fill the rows of a table without a revision, partition by partition, by batches."""
    rows, batches, longest = 0, 0, 0.0
    for partition in _partitions(connection, table):
        with connection.begin():
            revisions = connection.scalars(_on(REVISIONS_TO_FILL, table, partition)).all()
        for each in revisions:
            after = FIRST
            while True:
                asked = {"revision": each, "after": after, "rows": BATCH_ROWS}
                with connection.begin():
                    last = connection.scalar(_on(LAST_OF_BATCH, table, partition), asked)
                if last is None:
                    break
                batch = {"revision": each, "after": after, "last": last}
                filled, held = _fill_briefly(connection, table, partition, batch)
                rows, batches, longest = rows + filled, batches + 1, max(longest, held)
                after = last
    logger.info(
        "%s: %s rows filled in %s batches, a partition closed to the other writes %.3fs at most",
        table,
        rows,
        batches,
        longest,
    )


def _check(connection: Connection) -> None:
    """Fail unless every row bears the revision of its node, and every guard is on."""
    faults: list[str] = []
    for table in TABLES:
        for partition in _partitions(connection, table):
            with connection.begin():
                absent, other = connection.execute(_on(FAULTS, table, partition)).one()
            if absent or other:
                faults.append(
                    f"{partition}: {absent} row(s) without a revision, "
                    f"{other} with another than that of their node"
                )
    guards = [
        f"{table}_refuse_marked_{verb}"
        for table in TABLES
        for verb in ("insert", "update", "delete")
    ]
    with connection.begin():
        off = connection.scalars(sa.text(GUARDS_OFF), {"guards": guards}).all()
    faults.extend(f"{guard}: the guard is off" for guard in off)
    if faults:
        msg = f"the revision of the tasks and of the lines is not filled: {'; '.join(faults)}"
        raise RuntimeError(msg)


def upgrade() -> None:
    """Fill the revision of every task and line that bears none, then check them all."""
    with op.get_context().autocommit_block(), op.get_bind().engine.connect() as connection:
        for table in TABLES:
            _fill(connection, table)
        _check(connection)


def downgrade() -> None:
    """Do nothing: the column goes with its values in the descent of ``0081``."""
