# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The database holds the simple invariants the service alone held (EP-38, US-4570, #4469).

Checks: no node is its own parent (``node``); only a marked revision is the reference, and the
rate of inflation and the probability of winning it keeps of its project lie from 0 to 1 as the
project's do (``revision``); the period of an import is ordered (``import_report``). Keys: the
category of a rate of a revision, which refuses — a category is deactivated, never deleted
(WF-REF-0010) —; the structure a plan of a paste aims at, with its project, which the plan follows
(``CASCADE``), as an import does (``0041``), the plans of a structure gone deleted before
(``0070``). Every row the service writes holds them already. And the role of the service updates
in ``installation`` the bound of the avatars alone (DON-14): ``0002`` granted it ``UPDATE`` on the
whole row, of which the service writes that one column, by ``set_avatar_max_bytes``, when the
witness is loaded (#3965) — the bootstrap, which writes it too, runs as the owner —; an ``UPDATE``
on a column is enough to lock the row (``SELECT … FOR UPDATE``).

``node`` and ``revision_rate`` are partitioned by project, and ``paste_plan`` names a partitioned
table: a constraint posed on the parent reaches each partition, those of the reserve included
(``0055``), and those created after; its validation reads each partition. ``cost_category`` is
among the tables a creation of partitions locks already, by the key of a line of the estimate
(``create_project_partitions`` reads them in the catalogue); ``paste_plan`` joins them. No index
serves the key of a rate: a category is never deleted, and no deletion reads it.

No lock that stops the writes is held while a table is read (``docs/dev/sql.md``, rule 6). Table
by table, a transaction poses its constraints ``NOT VALID``, taking its lock without reading it,
and commits; out of it (``autocommit_block``, which commits the migrations applied before), each is
validated, reading the table under a lock that lets the writes go. The exclusive lock is awaited
``LOCK_WAIT`` at most at a time, in a savepoint that, refused, gives back every lock it took, and
tried again after ``LOCK_RETRY_SECONDS``, as ``0056`` does: behind a reading of the table that
stays open — a backup, an export —, its demand in the queue would hold every reading and writing
after it. Each step runs again if a later one stopped: the version stays ``0070`` until the last,
and a constraint a stopped run posed is dropped and posed again.

The right is restricted in the transaction that stamps the version, after the last validation.
The descent drops the constraints and gives the role of the service back its ``UPDATE`` on the whole
row, as ``0002`` granted it, in one transaction.
"""

import logging
import time
from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op
from psycopg.errors import LockNotAvailable
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from collections.abc import Sequence

logger = logging.getLogger(__name__)

revision: str = "0071"
down_revision: str | None = "0070"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The checks of each table, by the part of their name the convention does not give.
CHECKS: dict[str, dict[str, str]] = {
    "node": {
        "parent_not_self": "parent_id <> id",
    },
    "revision": {
        "reference_when_marked": "NOT is_reference OR status = 'marked'",
        "inflation_rate_between_zero_and_one": "inflation_rate BETWEEN 0 AND 1",
        "win_probability_between_zero_and_one": "win_probability BETWEEN 0 AND 1",
    },
    "import_report": {"period_ordered": "period_from <= period_to"},
}
# The keys: the table, its columns, the table referred to, its columns, the action of a deletion.
KEYS: tuple[tuple[str, list[str], str, list[str], str], ...] = (
    ("revision_rate", ["cost_category_id"], "cost_category", ["id"], "RESTRICT"),
    (
        "paste_plan",
        ["project_id", "structure_id"],
        "cost_structure",
        ["project_id", "id"],
        "CASCADE",
    ),
)
# The role of the service updates in the row of the installation the bound of the avatars alone; the
# descent gives it back the whole row (``0002``). Revoked on the table, an ``UPDATE`` is revoked on
# each of its columns too: whatever the role held, it holds after either what the statement grants.
UPDATE_OF_THE_BOUND_ALONE = """
DO $$
DECLARE
    service text := current_database() || '_service';
BEGIN
    EXECUTE format('REVOKE UPDATE ON installation FROM %I', service);
    EXECUTE format('GRANT UPDATE (avatar_max_bytes) ON installation TO %I', service);
END
$$
"""
UPDATE_OF_THE_ROW = """
DO $$
DECLARE
    service text := current_database() || '_service';
BEGIN
    EXECUTE format('REVOKE UPDATE ON installation FROM %I', service);
    EXECUTE format('GRANT UPDATE ON installation TO %I', service);
END
$$
"""
# How long a step that takes the exclusive lock of a table waits for it, the readings and writings
# queued behind it all the while; and the pause before it tries again.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
# A WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most; not imported from
# ``0056``, a migration stays on its own.
LOG_EVERY_SECONDS = 10.0


def _check_name(table: str, name: str) -> str:
    return f"ck_{table}_{name}"


def _key_name(table: str, columns: list[str], referred: str) -> str:
    return f"fk_{table}_{columns[0]}_{referred}"


def _constraints() -> dict[str, list[str]]:
    """Give the names of the constraints of each table, in the order they are posed."""
    named = {
        table: [_check_name(table, name) for name in checks] for table, checks in CHECKS.items()
    }
    for table, columns, referred, _, _ in KEYS:
        named[table] = [_key_name(table, columns, referred)]
    return named


def _drop(table: str, name: str) -> None:
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}")


def _pose(table: str) -> None:
    """Pose the constraints of a table ``NOT VALID``, one a stopped run posed dropped first."""
    for name in _constraints()[table]:
        _drop(table, name)
    for name, condition in CHECKS.get(table, {}).items():
        op.create_check_constraint(
            op.f(_check_name(table, name)), table, condition, postgresql_not_valid=True
        )
    for keyed, columns, referred, referred_columns, action in KEYS:
        if keyed == table:
            op.create_foreign_key(
                op.f(_key_name(table, columns, referred)),
                table,
                referred,
                columns,
                referred_columns,
                ondelete=action,
                postgresql_not_valid=True,
            )


def _locking_briefly(table: str) -> None:
    """Pose the constraints of a table, waiting ``LOCK_WAIT`` at most for its lock, until it goes.

    Refused, the step is rolled back to its savepoint, which gives back every lock it took, and
    tried again after a pause, a WARNING naming the table written at the first refusal, then every
    ``LOG_EVERY_SECONDS`` at most with the count since the last; the ``lock_timeout`` of the
    transaction is given back after it.
    """
    bind = op.get_bind()
    before = bind.scalar(sa.text("SELECT current_setting('lock_timeout')"))
    bind.execute(sa.select(sa.func.set_config("lock_timeout", LOCK_WAIT, sa.true())))
    refused = 0
    last_logged: float | None = None
    while True:
        try:
            with bind.begin_nested():
                _pose(table)
        except OperationalError as error:
            if not isinstance(error.orig, LockNotAvailable):
                raise
            refused += 1
            now = time.monotonic()
            if last_logged is None or now - last_logged >= LOG_EVERY_SECONDS:
                logger.warning(
                    "lock refused %s time(s) since the last warning: table %s, step %s, "
                    "trying again in %ss",
                    refused,
                    table,
                    "pose the constraints not valid",
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Pose each constraint ``NOT VALID``, table by table, then validate it out of a transaction.

    Last, restrict the update of the row of the installation to the bound of the avatars.
    """
    context = op.get_context()
    for table, names in _constraints().items():
        _locking_briefly(table)
        with context.autocommit_block():
            for name in names:
                op.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT {name}")
    op.execute(UPDATE_OF_THE_BOUND_ALONE)


def downgrade() -> None:
    """Give back the update of the whole row of the installation; drop the constraints."""
    op.execute(UPDATE_OF_THE_ROW)
    for table, names in reversed(_constraints().items()):
        for name in reversed(names):
            op.drop_constraint(op.f(name), table)
