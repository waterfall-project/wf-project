# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The journal of audit names the client its author acted through (EP-47, US-5310/L1, WF-SEC-0030).

``audit_entry.client_id``, a text of 1 to 255 characters compared code point by code point, is the
identifier of the client of the contract as it was at the moment of the action, and no foreign key:
the clients live at the identity provider, and an inscription outlives what it names. It is null for
the platform, which acts through none (``client_of_an_author``). ``client_reference``, of the form
of the correlation, is the reference the client gave its call, which US-5320/L2 inscribes (#6815).
A composite index serves the latest inscription of each client, as ``0056`` made it for the authors
and the projects: the facet, the filter and the sort of the journal.

No inscription is rewritten: those there keep a null in both columns, which no one may change since.
The trigger of the journal (``audit_entry_refuse_change``) compares the whole row but the two labels
an anonymisation forgets, and the service holds ``UPDATE`` on those two alone: both guard the new
columns as they are. The code before this migration writes neither, and runs on it (WF-DAT-0140).

The journal is a table nothing purges: no lock that stops its writes is held while it is read or
awaited (``docs/dev/sql.md``, rule 6), as in ``0056``. The columns, and the checks posed ``NOT
VALID``, are written in one step under its exclusive lock, awaited ``LOCK_WAIT`` at most at a time,
in a savepoint that, refused, gives back every lock it took, and tried again after
``LOCK_RETRY_SECONDS``. Out of the transaction (``autocommit_block``), which commits that step, the
checks are validated and the index created ``CONCURRENTLY``. Stopped there, the migration is run
again: it writes the step again over what it finds, and drops first an index left invalid.

The descent drops the index, the checks and the columns: the clients inscribed are lost.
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

revision: str = "0087"
down_revision: str | None = "0086"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "audit_entry"
INDEX = "ix_audit_entry_client_latest"
# How long the step that takes the exclusive lock of the journal waits for it, and the pause before
# it tries again; a WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most.
# Not imported from ``0086``: a migration stays on its own.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0

COLUMNS = {"client_id": 'text COLLATE "C"', "client_reference": "text"}
CHECKS = {
    "client_of_an_author": "actor_user_id IS NOT NULL OR client_id IS NULL",
    "client_id_length": "char_length(client_id) BETWEEN 1 AND 255",
    "client_reference_form": "client_reference ~ '^[A-Za-z0-9._-]{1,64}$'",
}


def _named(check: str) -> str:
    return f"ck_{TABLE}_{check}"


def _pose() -> None:
    """Add the columns, then pose their checks, not yet validated."""
    for column, kind in COLUMNS.items():
        op.execute(f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS {column} {kind}")
    for check, condition in CHECKS.items():
        op.execute(f"ALTER TABLE {TABLE} DROP CONSTRAINT IF EXISTS {_named(check)}")
        op.create_check_constraint(op.f(_named(check)), TABLE, condition, postgresql_not_valid=True)


def _locking_briefly() -> None:
    """Run the step on the journal, waiting ``LOCK_WAIT`` at most for its lock, until it goes."""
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
                    "keep the client",
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Add the columns under a brief lock, then validate the checks and index the clients apart."""
    _locking_briefly()
    with op.get_context().autocommit_block():
        for check in CHECKS:
            op.execute(f"ALTER TABLE {TABLE} VALIDATE CONSTRAINT {_named(check)}")
        op.drop_index(INDEX, table_name=TABLE, postgresql_concurrently=True, if_exists=True)
        op.create_index(
            INDEX,
            TABLE,
            ["client_id", sa.text("occurred_at DESC"), sa.text("id DESC")],
            postgresql_concurrently=True,
        )


def downgrade() -> None:
    """Drop the index, the checks and the columns: the clients inscribed are lost."""
    op.drop_index(INDEX, table_name=TABLE)
    for check in CHECKS:
        op.drop_constraint(op.f(_named(check)), TABLE, type_="check")
    for column in COLUMNS:
        op.drop_column(TABLE, column)
