# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activities of the installation (EP-43, US-4150, WF-REF-0200).

``activity``, a table of the reference in ``cost_settings``: a code, unique among the activities
deactivated ones included (WF-DAT-0090), a label, a state, the audit and the counter of the other
objects of the reference. It is born empty, and the installation writes nothing in it: an
installation that declares no activity presents none (WF-REF-0200).

An activity is created, read, changed and deactivated, never deleted (WF-REF-0010): the role of the
service receives no right of deletion on it. No data is taken up.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sqlalchemy.schema import SchemaItem

revision: str = "0064"
down_revision: str | None = "0063"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTIVITY = "activity"
CODE_LENGTH = 20
LABEL_LENGTH = 200
GRANT = f"""
DO $$
BEGIN
    EXECUTE format(
        'GRANT SELECT, INSERT, UPDATE ON {ACTIVITY} TO %I', current_database() || '_service'
    );
END
$$
"""


def _bounded(column: str, longest: int) -> list[SchemaItem]:
    """Bound a text from 1 to ``longest`` characters, and refuse it blank."""
    return [
        sa.CheckConstraint(
            f"char_length({column}) BETWEEN 1 AND {longest}", name=f"{column}_length"
        ),
        sa.CheckConstraint(f"{column} ~ '\\S'", name=f"{column}_not_blank"),
    ]


def upgrade() -> None:
    """Create the table of the activities, and grant the service what it needs on it."""
    op.create_table(
        ACTIVITY,
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.Text(collation="C"), nullable=False),
        sa.Column("label", sa.Text(collation="C"), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("lock_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.ForeignKeyConstraint(["created_by"], ["user_account.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by"], ["user_account.id"], ondelete="RESTRICT"),
        *_bounded("code", CODE_LENGTH),
        *_bounded("label", LABEL_LENGTH),
        sa.CheckConstraint("lock_version >= 0", name="lock_version_not_negative"),
    )
    op.execute(GRANT)


def downgrade() -> None:
    """Drop the table of the activities, which nothing refers to yet."""
    op.drop_table(ACTIVITY)
