# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An account notes when it first signed in (WF-ADM-0120, US-3550, #3987).

The last administrator is the last active account, already signed in, that holds the four
permissions of the administration: a successor who never signed in does not count. Waterfall
knew nothing of a sign-in; ``first_signed_in_at`` says it, null until the first authenticated
request of the account, which writes it (``identify``).

The accounts already there are taken as signed in when they left a trace: the author of an
inscription of the journal of audit, at its earliest ``occurred_at``; an account of origin
``identity_provider``, at its ``created_at``, such an account being born of a sign-in. The earlier
of the two when both are. ``sessions_closed_at`` is not one: a deactivation writes it too. The
others become so at their next request; an installation whose administrators all left a trace
keeps one counted.

Like ``sessions_closed_at`` (``0009``), the column is not a change of the account: the filling
moves neither its version nor its audit columns. Null, it asks nothing of the code before it,
which neither reads nor writes it (WF-DAT-0140).

The descent drops the column, losing it.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0059"
down_revision: str | None = "0058"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "user_account"
COLUMN = "first_signed_in_at"

# The earliest trace of each account, by the index of the latest inscription of each author
# (``ix_audit_entry_actor_latest``); ``LEAST`` passes over a null. Written by hand: a migration
# does not read the code that follows it.
FILL = """
UPDATE user_account AS account
SET first_signed_in_at = traced.at
FROM (
    SELECT candidate.id, LEAST(
        (SELECT min(entry.occurred_at) FROM audit_entry AS entry
         WHERE entry.actor_user_id = candidate.id),
        CASE WHEN candidate.origin = 'identity_provider' THEN candidate.created_at END
    ) AS at
    FROM user_account AS candidate
) AS traced
WHERE account.id = traced.id AND traced.at IS NOT NULL
"""


def upgrade() -> None:
    """Add the moment of the first sign-in, filled for the accounts that left a trace."""
    op.add_column(TABLE, sa.Column(COLUMN, sa.DateTime(timezone=True), nullable=True))
    op.execute(FILL)


def downgrade() -> None:
    """Remove the moment of the first sign-in."""
    op.drop_column(TABLE, COLUMN)
