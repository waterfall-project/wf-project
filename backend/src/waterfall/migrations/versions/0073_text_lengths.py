# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The database holds the lengths the contract says of the free texts (EP-38, US-4470/L2, #4464).

Checks, each ``char_length(<column>) <= <longest>`` — a null or an empty text passes —: the
description of a project, of a revision, of a task and of a risk, and the notes of mitigation of a
risk, at 10 000 characters (CTB-05); the reason of a transition of state, the reason of the last
re-estimate of a line (``remaining_reason``) and the reason of the exclusion of an actual cost, at
1 000; the item of the document of an actual cost, at 200, the length of its document (BRC-08).
The service refuses what the contract bounds before it reaches the database (422
``VALUE_TOO_LONG``, an import rejecting the line); the database holds the same, for what is
written by another way.

A row that breaks a bound is neither truncated nor mended here: the migration counts them table by
table before it poses a check, and stops naming the table and the column, as ``0072`` does for a
headcount. The operator corrects the row — shortens the text — and runs the migration again
(#6525). A row written between the count and the validation stops the validation, which names the
check.

No lock that stops the writes is held while a table is read (``docs/dev/sql.md``, rule 6). The
checks are posed ``NOT VALID`` table by table, taking their lock without reading the table, then
validated out of a transaction (``autocommit_block``), under a lock that lets the writes go. The
exclusive lock of a step is awaited ``LOCK_WAIT`` at most at a time, in a savepoint that, refused,
gives back every lock it took, and tried again after ``LOCK_RETRY_SECONDS``, as ``0056``, ``0071``
and ``0072`` do. Each step runs again if a later one stopped: the version stays ``0072`` until the
last, a constraint a stopped run posed is dropped and posed again.

The descent drops the checks.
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

revision: str = "0073"
down_revision: str | None = "0072"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DESCRIPTION = 10_000
REASON = 1_000
ITEM = 200
# The texts each table bounds: the column, with its longest length; the check is named after it.
LENGTHS: dict[str, dict[str, int]] = {
    "project": {"description": DESCRIPTION},
    "project_state_transition": {"reason": REASON},
    "revision": {"description": DESCRIPTION},
    "task": {"description": DESCRIPTION},
    "risk": {"description": DESCRIPTION, "mitigation_notes": DESCRIPTION},
    "estimate_line": {"remaining_reason": REASON},
    "cost_line": {"document_item": ITEM, "excluded_reason": REASON},
}
# How long a step that takes the exclusive lock of a table waits for it, the readings and writings
# queued behind it all the while; and the pause before it tries again.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
# A WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most; not imported from
# ``0056``, a migration stays on its own.
LOG_EVERY_SECONDS = 10.0


def _check_name(table: str, column: str) -> str:
    return f"ck_{table}_{column}_length"


def _refuse_beyond(table: str) -> None:
    """Stop, naming the table and the column, if a text of the table is longer than its bound.

    Nothing is truncated: the figure kept is the operator's to choose (#6525).
    """
    bind = op.get_bind()
    for column, longest in LENGTHS[table].items():
        text = sa.column(column, sa.Text())
        beyond = sa.select(sa.func.count()).select_from(sa.table(table))
        broken = bind.scalar(beyond.where(sa.func.char_length(text) > longest))
        if broken:
            msg = (
                f"{broken} row(s) of {table} have a {column} of more than {longest} characters: "
                "shorten them, the migration does not truncate a text; then run it again"
            )
            raise RuntimeError(msg)


def _pose(table: str) -> None:
    """Pose the checks of a table ``NOT VALID``, one a stopped run posed dropped first."""
    for column in LENGTHS[table]:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {_check_name(table, column)}")
    for column, longest in LENGTHS[table].items():
        op.create_check_constraint(
            op.f(_check_name(table, column)),
            table,
            f"char_length({column}) <= {longest}",
            postgresql_not_valid=True,
        )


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
    """Count the texts beyond their bound, pose each check ``NOT VALID``, validate it apart."""
    for table in LENGTHS:
        _refuse_beyond(table)
    context = op.get_context()
    for table, columns in LENGTHS.items():
        _locking_briefly(_pose, table, "pose the checks not valid")
        with context.autocommit_block():
            for column in columns:
                op.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT {_check_name(table, column)}")


def downgrade() -> None:
    """Drop the checks."""
    for table, columns in reversed(LENGTHS.items()):
        for column in reversed(columns):
            op.drop_constraint(op.f(_check_name(table, column)), table)
