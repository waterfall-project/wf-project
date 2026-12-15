# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The database holds the numeric bounds the contract says (EP-38, US-4470/L1, #4464).

Checks: the bounds of the matrix of risks leave no level no risk reaches — the first probability
above 0 and the last below 1 (the bounds are increasing already), the first severity above 0
(``reference_setting``, BRC-05) —; a payment delay is at most 3 650 days, ten years
(``estimate_line``, CTB-04), the delay is not negative already (``0025``). And the headcount of a
role is ``numeric(12, 2)``: ten digits before the point, two decimals (``resource_role`` and the
image a revision keeps, ``revision_role``, BRC-06), where it was ``numeric`` without precision. The
service refuses what the contract bounds before it reaches the database (422); the database holds
the same, for what is written by another way.

A row that breaks a bound is not mended here, and the type is not changed over it: ``ALTER COLUMN
TYPE`` would round a headcount of three decimals to two, a figure the migration has no right to
choose. A headcount that is not what its column keeps stops the migration, which names the table;
a row that breaks a check stops the validation, which names the constraint. The migration runs
again once the row is corrected, as ``0071`` does.

No lock that stops the writes is held while a table is read (``docs/dev/sql.md``, rule 6), except
by the change of type, which rewrites its table: the roles are few, and so are the images of a
revision. The checks are posed ``NOT VALID`` table by table, taking their lock without reading the
table, then validated out of a transaction (``autocommit_block``), under a lock that lets the
writes go. The exclusive lock of a step is awaited ``LOCK_WAIT`` at most at a time, in a savepoint
that, refused, gives back every lock it took, and tried again after ``LOCK_RETRY_SECONDS``, as
``0056`` and ``0071`` do. Each step runs again if a later one stopped: the version stays ``0071``
until the last, a constraint a stopped run posed is dropped and posed again — validated again too,
even one a stopped run had validated, so that a resumption pays its validation twice —, and a
column already of the type is left as it is.

The descent drops the checks and gives the columns their type back.
"""

import logging
import time
from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op
from psycopg.errors import LockNotAvailable
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

logger = logging.getLogger(__name__)

revision: str = "0072"
down_revision: str | None = "0071"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The checks of each table, by the part of their name the convention does not give.
CHECKS: dict[str, dict[str, str]] = {
    "reference_setting": {
        "probability_bounds_open": "probability_bound_1 > 0 AND probability_bound_3 < 1",
        "severity_bounds_positive": "severity_bound_1 > 0",
    },
    "estimate_line": {"payment_delay_days_at_most": "payment_delay_days <= 3650"},
}
# The tables whose headcount is kept to two decimals and ten digits before the point.
HEADCOUNTS = ("resource_role", "revision_role")
KEPT = "numeric(12, 2)"
# How long a step that takes the exclusive lock of a table waits for it, the readings and writings
# queued behind it all the while; and the pause before it tries again.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
# A WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most; not imported from
# ``0056``, a migration stays on its own.
LOG_EVERY_SECONDS = 10.0
# A headcount the column cannot keep as it is: more than two decimals, or ten digits before the
# point and one more (``numeric(12, 2)`` holds up to 9 999 999 999.99).
WHOLE = 10**10


def _check_name(table: str, name: str) -> str:
    return f"ck_{table}_{name}"


def _drop(table: str, name: str) -> None:
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}")


def _pose(table: str) -> None:
    """Pose the checks of a table ``NOT VALID``, one a stopped run posed dropped first."""
    for name in CHECKS[table]:
        _drop(table, _check_name(table, name))
    for name, condition in CHECKS[table].items():
        op.create_check_constraint(
            op.f(_check_name(table, name)), table, condition, postgresql_not_valid=True
        )


def _keep_two_decimals(table: str) -> None:
    """Change the type of the headcount of a table, refused when it would change a figure.

    The table is locked first, so that no headcount is written between the count of those the
    column would not keep as they are and the change.
    """
    op.execute(f"LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE")
    headcount = sa.column("headcount", sa.Numeric())
    changed = sa.or_(headcount != sa.func.round(headcount, 2), sa.func.abs(headcount) >= WHOLE)
    counted = sa.select(sa.func.count()).select_from(sa.table(table)).where(changed)
    broken = op.get_bind().scalar(counted)
    if broken:
        msg = (
            f"{broken} headcount(s) of {table} have more than two decimals or ten digits before "
            "the point: correct them, the migration does not choose the figure that is kept"
        )
        raise RuntimeError(msg)
    op.execute(f"ALTER TABLE {table} ALTER COLUMN headcount TYPE {KEPT}")


def _locking_briefly(step: Callable[[str], None], table: str, what: str) -> None:
    """Run a step on a table, waiting ``LOCK_WAIT`` at most for its lock, until it goes.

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
                step(table)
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
                    what,
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Pose each check ``NOT VALID``, table by table, validate it out of a transaction; retype."""
    context = op.get_context()
    for table, checks in CHECKS.items():
        _locking_briefly(_pose, table, "pose the checks not valid")
        with context.autocommit_block():
            for name in checks:
                op.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT {_check_name(table, name)}")
    for table in HEADCOUNTS:
        _locking_briefly(_keep_two_decimals, table, "change the type of the headcount")


def downgrade() -> None:
    """Give the headcounts their type back, and drop the checks."""
    for table in reversed(HEADCOUNTS):
        op.execute(f"ALTER TABLE {table} ALTER COLUMN headcount TYPE numeric")
    for table, checks in reversed(CHECKS.items()):
        for name in reversed(checks):
            op.drop_constraint(op.f(_check_name(table, name)), table)
