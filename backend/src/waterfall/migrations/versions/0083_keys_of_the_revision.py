# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The revision of a task and of a line is that of its node: two keys hold it (US-5760).

A task names its structure with its revision, as a node and a link do (``0022``): its structure is
already that of its node. A line, which does not bear its structure, names its node with its
revision, by the uniqueness of ``node`` the evaluation of a risk names (``0035``). Each follows what
it names in a current revision, as the other key of the row does. No index is added.

After ``0082``, not before: each row it filled would have paid their check. The keys are posed ``NOT
VALID``, which reads no row, then validated apart (``docs/dev/sql.md``, rule 6): PostgreSQL 18 takes
a key ``NOT VALID`` on a partitioned table. From the first step on, a row written is checked.

Each key is posed in a transaction of its own, whose locks — ``SHARE ROW EXCLUSIVE`` on the two
tables and their partitions — are awaited ``LOCK_WAIT`` at most at a time, given back when one is
refused, and asked again after ``LOCK_RETRY_SECONDS``, as in ``0082``, whose rows filled the
autovacuum may be cleaning: ``LOCK_WAIT`` is long enough for it to give way. It is therefore beyond
``deadlock_timeout`` too: a write that holds the table a key names, then asks that of the key, makes
a deadlock whose victim the step may be. It gives its locks back to its savepoint and is tried
again, as a refused one. The victim may also be the write, which then fails (``40P01``), in a brief
window: at the pose of the key of ``estimate_line``, a request that has inserted a node waits for
the migration on ``estimate_line`` while the migration waits for ``node``. Seen by reading, not
played. The validation, out of any transaction, goes partition by partition, then marks the key of
the table, whose partitions are then all validated: each reads its partition under a lock that lets
the writes go, and none holds the table itself long, which the creation of a project asks for ten
seconds at most (``create_project_partitions``).

Stopped, the migration is run again: a key already posed is kept, a partition already validated is
passed. The descent drops the two keys; no data is lost.
"""

import logging
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op
from psycopg.errors import DeadlockDetected, LockNotAvailable
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

logger = logging.getLogger(__name__)

revision: str = "0083"
down_revision: str | None = "0082"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# How long a step waits for a lock — beyond ``deadlock_timeout``, so that an autovacuum gives way —,
# and the pause before it tries again; a WARNING at the first refusal, then one every
# ``LOG_EVERY_SECONDS`` at most. A migration stays on its own.
LOCK_WAIT = "1500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0


@dataclass(frozen=True, slots=True)
class Key:
    """A key: its name, its table and its columns, the table and the columns it names."""

    name: str
    table: str
    columns: tuple[str, ...]
    named: str
    named_columns: tuple[str, ...]


KEYS = (
    Key(
        "fk_task_project_id_cost_structure",
        "task",
        ("project_id", "structure_id", "revision_id"),
        "cost_structure",
        ("project_id", "id", "revision_id"),
    ),
    Key(
        "fk_estimate_line_revision_id_node",
        "estimate_line",
        ("revision_id", "node_id", "project_id"),
        "node",
        ("revision_id", "id", "project_id"),
    ),
)

POSED = "SELECT count(*) FROM pg_constraint WHERE conrelid = to_regclass(:table) AND conname = :key"
# The key of each partition of the table that is not validated, by the partition and its name there.
NOT_VALIDATED = """
SELECT quote_ident(partition.relname), quote_ident(own.conname) FROM pg_constraint AS key
JOIN pg_constraint AS own ON own.conparentid = key.oid AND own.conrelid <> key.conrelid
JOIN pg_class AS partition ON partition.oid = own.conrelid
WHERE key.conrelid = to_regclass(:table) AND key.conname = :key AND NOT own.convalidated
ORDER BY partition.relname
"""


def _pose(key: Key) -> None:
    op.create_foreign_key(
        op.f(key.name),
        key.table,
        key.named,
        list(key.columns),
        list(key.named_columns),
        ondelete="CASCADE",
        postgresql_not_valid=True,
    )


def _drop(key: Key) -> None:
    op.drop_constraint(op.f(key.name), key.table, type_="foreignkey")


def _validate(key: Key) -> None:
    """Validate a key on each partition of its table, then on the table."""
    named = {"table": f"public.{key.table}", "key": key.name}
    for partition, own in op.get_bind().execute(sa.text(NOT_VALIDATED), named).all():
        op.execute(f"ALTER TABLE public.{partition} VALIDATE CONSTRAINT {own}")
    op.execute(f"ALTER TABLE public.{key.table} VALIDATE CONSTRAINT {key.name}")


def _locking_briefly(step: Callable[[Key], None], key: Key, name: str) -> None:
    """Run a step on a key, waiting ``LOCK_WAIT`` at most for its locks, until it goes."""
    bind = op.get_bind()
    before = bind.scalar(sa.text("SELECT current_setting('lock_timeout')"))
    bind.execute(sa.select(sa.func.set_config("lock_timeout", LOCK_WAIT, sa.true())))
    refused = 0
    last_logged: float | None = None
    while True:
        try:
            with bind.begin_nested():
                step(key)
        except OperationalError as error:
            if not isinstance(error.orig, DeadlockDetected | LockNotAvailable):
                raise
            refused += 1
            now = time.monotonic()
            if last_logged is None or now - last_logged >= LOG_EVERY_SECONDS:
                logger.warning(
                    "lock refused %s time(s) since the last warning: tables %s, step %s, "
                    "trying again in %ss",
                    refused,
                    f"{key.table}, {key.named}",
                    name,
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Pose the two keys without reading a row, then validate them, partition by partition."""
    context = op.get_context()
    for key in KEYS:
        posed = {"table": f"public.{key.table}", "key": key.name}
        if not op.get_bind().scalar(sa.text(POSED), posed):
            _locking_briefly(_pose, key, "pose the key")
        # Leaving the transaction commits the key, and gives back its locks.
        with context.autocommit_block():
            _validate(key)


def downgrade() -> None:
    """Drop the two keys; no data is lost."""
    for key in KEYS:
        _locking_briefly(_drop, key, "drop the key")
