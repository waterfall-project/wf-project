# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""When a person last withdrew her agreement from a client of the contract (EP-47, US-5280/L1).

``user_client_closure``, a table of the accounts: one row by account and by client, written again
at each withdrawal, whose moment refuses every token lent to that client before it, while the other
sessions of the account go on (WF-SEC-0020). The client is the identifier the provider gives it,
without a key: Waterfall holds no table of the clients. It is born empty, and no row is taken up;
the code before this migration neither reads nor writes it, and runs on the schema (WF-DAT-0140).

The role of the service reads, adds and changes a row, and deletes none (WF-DAT-0080).

The key to ``user_account`` takes of that table a lock that stops its writes: the step awaits it
``LOCK_WAIT`` at most at a time, in a savepoint that, refused, gives it back, and is tried again
after ``LOCK_RETRY_SECONDS`` (``docs/dev/sql.md``, rule 6), as in ``0089``.

The descent drops the table: a token lent before a withdrawal is admitted again until it expires.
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

revision: str = "0090"
down_revision: str | None = "0089"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "user_client_closure"
ACCOUNTS = "user_account"
GRANT = f"""
DO $$
BEGIN
    EXECUTE format(
        'GRANT SELECT, INSERT, UPDATE ON {TABLE} TO %I', current_database() || '_service'
    );
END
$$
"""
# How long the step that takes the lock of the accounts waits for it, and the pause before it tries
# again; a WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most.
# Not imported from ``0089``: a migration stays on its own.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0


def _create() -> None:
    """Create the table, and grant the service what it needs on it."""
    op.create_table(
        TABLE,
        sa.Column("user_account_id", sa.Uuid(), nullable=False),
        sa.Column("client_id", sa.Text(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("user_account_id", "client_id"),
        sa.ForeignKeyConstraint(["user_account_id"], [f"{ACCOUNTS}.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("char_length(client_id) BETWEEN 1 AND 255", name="client_id_length"),
    )
    op.execute(GRANT)


def upgrade() -> None:
    """Create the table, waiting briefly for the lock of the accounts, until it goes."""
    bind = op.get_bind()
    before = bind.scalar(sa.text("SELECT current_setting('lock_timeout')"))
    bind.execute(sa.select(sa.func.set_config("lock_timeout", LOCK_WAIT, sa.true())))
    refused = 0
    last_logged: float | None = None
    while True:
        try:
            with bind.begin_nested():
                _create()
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
                    ACCOUNTS,
                    "keep the closures of the clients",
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def downgrade() -> None:
    """Drop the table: the moments of the withdrawals are lost."""
    op.drop_table(TABLE)
