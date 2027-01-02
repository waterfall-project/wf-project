# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The technical account, a row of the table of the accounts (EP-47, US-5290/L1, WF-ADM-0210).

A program that acts by itself is an account like another for whatever names one — a contributor,
an author, the journal —, and designates nobody: ``user_account.origin`` admits ``technical``, and
``label``, a text of 1 to 100 characters that is not blank, names such an account and it alone,
unique among them whatever its case (``uq_user_account_label_lower``, partial). The names and the
address, null for an anonymised account alone until now, are null for a technical one too
(``ck_user_account_identity_unless_anonymized``), which is never anonymised and has neither avatar
nor node of the organisation.

No row is rewritten: ``label`` is born null, which every account there already satisfies, and the
two checks replaced only widen, so that the code before this migration, which writes neither the
column nor the origin, runs on it (WF-DAT-0140).

No lock that stops the writes is held while it is awaited (``docs/dev/sql.md``, rule 6): the column,
its index and the checks, posed ``NOT VALID``, are written in one step under the exclusive lock of
the table, awaited ``LOCK_WAIT`` at most at a time, in a savepoint that, refused, gives back every
lock it took, and tried again after ``LOCK_RETRY_SECONDS``, as ``0075`` does. The index is made in
that step: partial, on a column born null, it holds no row, and reads once a table of a few hundred
accounts, whose avatars are kept apart. The checks are validated out of the transaction
(``autocommit_block``), which commits that step: stopped there, the migration is run again, and
writes the step again over what it finds.

The descent restores the two checks and drops the rest. It is refused by the database once a
technical account is attached: neither its origin nor its names left null are of the schema before,
and an account is never deleted (WF-DAT-0080).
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

TABLE = "user_account"
COLUMN = "label"
INDEX = "uq_user_account_label_lower"
# How long the step that takes the exclusive lock of the table waits for it, and the pause before
# it tries again; a WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most.
# Not imported from ``0075``: a migration stays on its own.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0

IDENTITY = ("last_name", "first_name", "email")
# The checks this migration widens, as they were and as they are.
WIDENED = {
    "origin_known": (
        "origin IN ('local', 'directory', 'identity_provider')",
        "origin IN ('local', 'directory', 'identity_provider', 'technical')",
    ),
    "identity_unless_anonymized": (
        " AND ".join(f"(anonymized_at IS NULL) = ({name} IS NOT NULL)" for name in IDENTITY),
        " AND ".join(
            f"(anonymized_at IS NULL AND origin <> 'technical') = ({name} IS NOT NULL)"
            for name in IDENTITY
        ),
    ),
}
# Those it adds.
ADDED = {
    "label_length": "char_length(label) BETWEEN 1 AND 100",
    "label_not_blank": r"label ~ '\S'",
    "label_of_a_technical": "(origin = 'technical') = (label IS NOT NULL)",
    "technical_not_anonymized": "origin <> 'technical' OR anonymized_at IS NULL",
    "technical_without_avatar": "origin <> 'technical' OR avatar IS NULL",
    "technical_without_org_node": "origin <> 'technical' OR org_node_id IS NULL",
}
CHECKS = {name: after for name, (_, after) in WIDENED.items()} | ADDED


def _named(check: str) -> str:
    return f"ck_{TABLE}_{check}"


def _pose() -> None:
    """Add the column and its index, then pose the checks, not yet validated."""
    op.execute(f'ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS {COLUMN} text COLLATE "C"')
    op.execute(
        f"CREATE UNIQUE INDEX IF NOT EXISTS {INDEX} ON {TABLE} "
        f'(lower({COLUMN} COLLATE "und-x-icu")) WHERE {COLUMN} IS NOT NULL'
    )
    for check, condition in CHECKS.items():
        op.execute(f"ALTER TABLE {TABLE} DROP CONSTRAINT IF EXISTS {_named(check)}")
        op.create_check_constraint(op.f(_named(check)), TABLE, condition, postgresql_not_valid=True)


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
                    "admit the technical accounts",
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Admit the technical accounts under a brief lock, then validate the checks apart."""
    _locking_briefly()
    with op.get_context().autocommit_block():
        for check in CHECKS:
            op.execute(f"ALTER TABLE {TABLE} VALIDATE CONSTRAINT {_named(check)}")


def downgrade() -> None:
    """Refuse the technical accounts again; refused itself while the table holds one."""
    for check in CHECKS:
        op.drop_constraint(op.f(_named(check)), TABLE, type_="check")
    for check, (before, _) in WIDENED.items():
        op.create_check_constraint(op.f(_named(check)), TABLE, before)
    op.drop_index(INDEX, table_name=TABLE)
    op.drop_column(TABLE, COLUMN)
