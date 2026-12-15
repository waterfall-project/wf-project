# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The version of the avatar of an account (EP-38, US-4600/L1, #6255, #4322).

``user_account.avatar_version``, an integer, required, 0 by default and at least 0
(``ck_user_account_avatar_version_not_negative``): the service advances it by one at each
``putMyAvatar`` and each ``deleteMyAvatar``, and serves it as the ``ETag`` of the image, so that an
avatar replaced is read again wherever the browser kept the former one. Born at 0, a constant the
database writes for a row the code before this migration inserts: that code neither reads nor
writes the column (WF-DAT-0140), and an avatar it replaces leaves the version where it was, which
the next code advances.

An account that holds an avatar when the migration runs is born at 1, the version the code before
it answered for an avatar held (contract 1.6.0): a version taken once for an image is never taken
again for another, whatever a reader kept. The filling moves neither the counter of the account
(``lock_version``) nor its audit columns, the avatar being its holder's alone (WF-ADM-0080).

No lock that stops the writes is held while it is awaited (``docs/dev/sql.md``, rule 6): the column,
its default and the check, posed ``NOT VALID``, are written in one step under the exclusive lock of
the table, awaited ``LOCK_WAIT`` at most at a time, in a savepoint that, refused, gives back every
lock it took, and tried again after ``LOCK_RETRY_SECONDS``, as ``0074`` does. The check is validated
out of the transaction (``autocommit_block``), then the avatars held are filled.

The descent drops the check and the column: the versions are lost.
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

revision: str = "0075"
down_revision: str | None = "0074"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "user_account"
COLUMN = "avatar_version"
CHECK = "ck_user_account_avatar_version_not_negative"
# How long the step that takes the exclusive lock of the table waits for it, and the pause before
# it tries again; a WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most.
# Not imported from ``0074``: a migration stays on its own.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0
# ``avatar_version = 0``: a version the code after this migration already advanced is never
# brought back to 1 (the code may run while the filling does).
FILL = (
    "UPDATE user_account SET avatar_version = 1 "
    "WHERE avatar_media_type IS NOT NULL AND avatar_version = 0"
)


def _column() -> None:
    """Add the column with its default, and the check, not yet validated."""
    op.add_column(
        TABLE, sa.Column(COLUMN, sa.Integer(), nullable=False, server_default=sa.text("0"))
    )
    op.create_check_constraint(op.f(CHECK), TABLE, f"{COLUMN} >= 0", postgresql_not_valid=True)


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
                _column()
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
                    "add the version of the avatar",
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Add the version under a brief lock, validate its check apart, then fill the avatars held."""
    _locking_briefly()
    with op.get_context().autocommit_block():
        op.execute(f"ALTER TABLE {TABLE} VALIDATE CONSTRAINT {CHECK}")
    op.execute(FILL)


def downgrade() -> None:
    """Drop the check and the column; the versions are lost."""
    op.drop_constraint(op.f(CHECK), TABLE, type_="check")
    op.drop_column(TABLE, COLUMN)
