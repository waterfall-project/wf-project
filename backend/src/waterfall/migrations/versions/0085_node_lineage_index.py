# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The nodes of a project are read by their lineage through an index (US-5400, #4484).

Whether a node of the project still holds a lineage, whatever its revision, is asked at each
deletion of tasks (``delete_orphan_inscriptions``) and by the preferences of a user
(``lineages_held``): no index began by the lineage, and each question read the whole partition, the
nodes of every revision. What the index brings and what it costs a write are in the notes of
US-5400 (``docs/roadmap/EP-40-lectures-et-performance.md``).

``CREATE INDEX CONCURRENTLY`` does not take a partitioned table: the index is made in three steps
(``docs/dev/sql.md``, rule 6). First, on ``node`` alone (``ON ONLY``), which reads no row: it is
invalid until every partition has its own, and from then on a partition made by
``create_project_partitions`` or ``reserve_project_partitions``, as they are, receives its own when
it is attached. Then, partition by partition, out of any transaction, the index of the partition is
created ``CONCURRENTLY``, which lets it be read and written. Last, each is attached to that of the
table, which becomes valid with the last one.

Each step waits for its locks ``LOCK_WAIT`` at most, gives them back when one is refused, and is
tried again after ``LOCK_RETRY_SECONDS``, as in ``0084``. The first takes ``node`` ``SHARE``, which
refuses its writes; the last the index of a partition ``ACCESS EXCLUSIVE``, which its reads ask for
too. A creation ``CONCURRENTLY`` lets the reads and the writes of its partition go, but waits for
the transactions that wrote it, and for those older than itself, as long as they last; meanwhile it
refuses the creation of a project, whose keys to ``node`` ask for each of its partitions and which
gives up after ten seconds. It is therefore bounded too: refused, or the victim of a deadlock with
that creation, it leaves an invalid index, which the next try drops first, and the pause lets the
creation go. Behind a transaction that lasts, a backup say, the index of a partition may be built
again at each try, until that transaction ends.

Stopped, the migration is run again: the index of the table is kept, a partition that has its own
attached is passed, and one a stopped creation left, invalid or not attached, is dropped first. The
descent drops the index of the table, and those of its partitions with it; no data is lost.
"""

import logging
import time
from functools import partial
from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op
from psycopg.errors import DeadlockDetected, LockNotAvailable
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

logger = logging.getLogger(__name__)

revision: str = "0085"
down_revision: str | None = "0084"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# How long a step waits for a lock — beyond ``deadlock_timeout``, so that an autovacuum gives way —,
# and the pause before it tries again; a WARNING at the first refusal, then one every
# ``LOG_EVERY_SECONDS`` at most. A migration stays on its own.
LOCK_WAIT = "1500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0

TABLE = "node"
INDEX = "ix_node_project_id"
COLUMNS = "(project_id, lineage_id)"
# The name of the index of a partition: the partition's, then this. Written in full, it holds in the
# 63 bytes of a name, which the one PostgreSQL would give does not.
OWN = "_lineage_id_idx"

# The partitions of the table without an index attached to that of the table.
WITHOUT_INDEX = """
SELECT partition.relname FROM pg_inherits
JOIN pg_class AS partition ON partition.oid = pg_inherits.inhrelid
WHERE pg_inherits.inhparent = to_regclass(:table) AND NOT EXISTS (
    SELECT FROM pg_index AS own
    JOIN pg_inherits AS attached ON attached.inhrelid = own.indexrelid
    WHERE own.indrelid = partition.oid AND attached.inhparent = to_regclass(:index)
)
ORDER BY partition.relname
"""


def _on_the_table() -> None:
    op.execute(f"CREATE INDEX IF NOT EXISTS {INDEX} ON ONLY public.{TABLE} {COLUMNS}")


def _create(partition: str) -> None:
    """Create the index of a partition, one a stopped or refused creation left dropped first."""
    own = f"{partition}{OWN}"
    op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS public.{own}")
    op.execute(f"CREATE INDEX CONCURRENTLY {own} ON public.{partition} {COLUMNS}")


def _attach(partition: str) -> None:
    op.execute(f"ALTER INDEX public.{INDEX} ATTACH PARTITION public.{partition}{OWN}")


def _drop() -> None:
    op.execute(f"DROP INDEX public.{INDEX}")


def _in_savepoint(step: Callable[[], None]) -> None:
    """Run a step in the transaction, so that a refusal gives back every lock it took."""
    with op.get_bind().begin_nested():
        step()


def _locking_briefly(step: Callable[[], None], relation: str, name: str) -> None:
    """Run a step, waiting ``LOCK_WAIT`` at most for each of its locks, until it goes.

    The ``lock_timeout`` is that of the session, a creation ``CONCURRENTLY`` being in no
    transaction, and is given back after the step.
    """
    bind = op.get_bind()
    before = bind.scalar(sa.text("SELECT current_setting('lock_timeout')"))
    bind.execute(sa.select(sa.func.set_config("lock_timeout", LOCK_WAIT, sa.false())))
    refused = 0
    last_logged: float | None = None
    while True:
        try:
            step()
        except OperationalError as error:
            if not isinstance(error.orig, DeadlockDetected | LockNotAvailable):
                raise
            refused += 1
            now = time.monotonic()
            if last_logged is None or now - last_logged >= LOG_EVERY_SECONDS:
                logger.warning(
                    "lock refused %s time(s) since the last warning: relation %s, step %s, "
                    "trying again in %ss",
                    refused,
                    relation,
                    name,
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.false())))


def upgrade() -> None:
    """Index the nodes by project and lineage, no write of a partition stopped while it is read."""
    context = op.get_context()
    _locking_briefly(partial(_in_savepoint, _on_the_table), TABLE, "index the table alone")
    # Entering the block commits the step before it, and gives back its locks.
    with context.autocommit_block():
        named = {"table": f"public.{TABLE}", "index": f"public.{INDEX}"}
        partitions = op.get_bind().scalars(sa.text(WITHOUT_INDEX), named).all()
        # Out of any transaction, each statement gives back its locks as it ends.
        for partition in partitions:
            _locking_briefly(partial(_create, partition), partition, "index a partition")
            _locking_briefly(partial(_attach, partition), partition, "attach its index")


def downgrade() -> None:
    """Drop the index of the table and those of its partitions; no data is lost."""
    _locking_briefly(partial(_in_savepoint, _drop), TABLE, "drop the index")
