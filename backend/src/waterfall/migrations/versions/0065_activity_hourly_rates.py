# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The own hourly rate of an activity (EP-43, US-4160, WF-REF-0210).

``hourly_rate.activity_id``: null for the default rate (WF-REF-0050), the activity whose own rate
the row is otherwise, a key that refuses the deletion of the activity — an activity is never
deleted. The uniqueness of ``(cost_category_id, year)`` becomes that of ``(cost_category_id, year,
activity_id)``, the nulls equal: at most one default rate and one own rate per activity, for a
category and a year. The constraint keeps its name, which the convention takes from its first
column.

The own rate of an activity is removed (``deleteHourlyRate``): the service receives the right of
deletion on the table. No data is taken up: every rate written before is a default one.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0065"
down_revision: str | None = "0064"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "hourly_rate"
UNIQUE = f"uq_{TABLE}_cost_category_id"
GRANT = f"""
DO $$
BEGIN
    EXECUTE format('GRANT DELETE ON {TABLE} TO %I', current_database() || '_service');
END
$$
"""
REVOKE = f"""
DO $$
BEGIN
    EXECUTE format('REVOKE DELETE ON {TABLE} FROM %I', current_database() || '_service');
END
$$
"""


def upgrade() -> None:
    """Add the activity of a rate, one rate per activity, and the right to remove an own rate."""
    op.add_column(TABLE, sa.Column("activity_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(None, TABLE, "activity", ["activity_id"], ["id"], ondelete="RESTRICT")
    op.drop_constraint(op.f(UNIQUE), TABLE, type_="unique")
    op.create_unique_constraint(
        None, TABLE, ["cost_category_id", "year", "activity_id"], postgresql_nulls_not_distinct=True
    )
    op.execute(GRANT)


def downgrade() -> None:
    """Drop the own rates, their column, and the right; one default rate per category and year.

    The own rates of the activities are lost: the default rates stay as they are.
    """
    op.execute(REVOKE)
    op.execute(sa.text("DELETE FROM hourly_rate WHERE activity_id IS NOT NULL"))
    op.drop_constraint(op.f(UNIQUE), TABLE, type_="unique")
    op.create_unique_constraint(None, TABLE, ["cost_category_id", "year"])
    op.drop_constraint(op.f(f"fk_{TABLE}_activity_id_activity"), TABLE, type_="foreignkey")
    op.drop_column(TABLE, "activity_id")
