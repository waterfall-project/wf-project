# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A background task keeps the client its request came through (EP-47, US-5310/L1, WF-SEC-0030).

``background_task.requested_client``, a text of 1 to 255 characters, is the identifier of the client
of the contract its requester (``requested_by``) acted through: the worker reads it again, and what
the task inscribes in the journal of audit bears it. It is null for a task the platform asks for
itself. No check ties it to the requester: a restoration writes a task back without the account the
database restored lacks (``write_back_tasks``), and keeps the rest of it as it was.

No task is rewritten: one asked before this migration has no client, and its inscriptions none. The
code before it does not write the column, and runs on it (WF-DAT-0140).

The column, and its check posed ``NOT VALID``, are written in one step under the exclusive lock of
the table, awaited ``LOCK_WAIT`` at most at a time, in a savepoint that, refused, gives back every
lock it took, and tried again after ``LOCK_RETRY_SECONDS`` (``docs/dev/sql.md``, rule 6), as in
``0088``. The check is validated out of the transaction (``autocommit_block``), which commits that
step: stopped there, the migration is run again, and writes the step again over what it finds.

The descent drops the check and the column: the clients of the tasks are lost.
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

revision: str = "0089"
down_revision: str | None = "0088"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "background_task"
COLUMN = "requested_client"
CHECK = "ck_background_task_requested_client_length"
# How long the step that takes the exclusive lock of the table waits for it, and the pause before
# it tries again; a WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most.
# Not imported from ``0088``: a migration stays on its own.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0


def _pose() -> None:
    """Add the column, then pose its check, not yet validated."""
    op.execute(f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS {COLUMN} text")
    op.execute(f"ALTER TABLE {TABLE} DROP CONSTRAINT IF EXISTS {CHECK}")
    condition = f"char_length({COLUMN}) BETWEEN 1 AND 255"
    op.create_check_constraint(op.f(CHECK), TABLE, condition, postgresql_not_valid=True)


def _locking_briefly() -> None:
    """Run the step on the table, waiting ``LOCK_WAIT`` at most for its lock, until it goes."""
    bind = op.get_bind()
    before = bind.scalar(sa.text("SELECT current_setting('lock_timeout')"))
    bind.execute(sa.select(sa.func.set_config("lock_timeout", LOCK_WAIT, sa.true())))
    refused = 0
    last_logged: float | None = None
    while True:
        try:
            with bind.begin_nested():
                _pose()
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
                    TABLE,
                    "keep the client of the request",
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Add the column under a brief lock, then validate its check apart."""
    _locking_briefly()
    with op.get_context().autocommit_block():
        op.execute(f"ALTER TABLE {TABLE} VALIDATE CONSTRAINT {CHECK}")


def downgrade() -> None:
    """Drop the check and the column: the clients of the tasks are lost."""
    op.drop_constraint(op.f(CHECK), TABLE, type_="check")
    op.drop_column(TABLE, COLUMN)
