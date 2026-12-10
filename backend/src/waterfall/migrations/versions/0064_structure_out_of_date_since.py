# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The instant since which a differential or an own estimate is out of date (EP-42, US-4230).

``cost_structure.out_of_date_since``: the instant of the first write of the main structure of its
revision that the structure did not receive, null while it is up to date; only a differential or an
own estimate bears one (a check on the model of ``main_counter_of_its_kind``, ``0038``).

A column of the parent of a table partitioned by project: it reaches every partition, those of the
reserve included (``0055``), and, null and without a default, rewrites none. No data is taken up: a
structure out of date at the migration keeps the column null, and reads out of date without a date;
``updated_at``, the instant of its own last write and not that of the project, would be a false date
read as exact (EP-42, "Tables et migrations").
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0064"
down_revision: str | None = "0063"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STRUCTURES = "cost_structure"


def upgrade() -> None:
    """Add the instant since which a structure is out of date, for its two kinds alone."""
    op.add_column(
        STRUCTURES, sa.Column("out_of_date_since", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_check_constraint(
        "out_of_date_of_its_kind",
        STRUCTURES,
        "out_of_date_since IS NULL OR kind IN ('amendment', 'risk')",
    )


def downgrade() -> None:
    """Drop the instant: a structure out of date then reads so without a date."""
    op.drop_constraint(op.f(f"ck_{STRUCTURES}_out_of_date_of_its_kind"), STRUCTURES, type_="check")
    op.drop_column(STRUCTURES, "out_of_date_since")
