# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activity of a project (EP-43, US-4170, WF-PRJ-0100).

``project.activity_id``: null for a project without an activity, priced at the default rates, the
activity whose rates price its labour lines otherwise — a key that refuses the deletion of the
activity, which is never deleted. Indexed: the rate of an activity written prices again the current
revisions of its projects, which are found by it.

No data is taken up: every project created before carries no activity.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0066"
down_revision: str | None = "0065"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "project"
COLUMN = "activity_id"


def upgrade() -> None:
    """Add the activity of a project, its key and its index."""
    op.add_column(TABLE, sa.Column(COLUMN, sa.Uuid(), nullable=True))
    op.create_foreign_key(None, TABLE, "activity", [COLUMN], ["id"], ondelete="RESTRICT")
    op.create_index(op.f(f"ix_{TABLE}_{COLUMN}"), TABLE, [COLUMN])


def downgrade() -> None:
    """Drop the activity of the projects, which is lost."""
    op.drop_index(op.f(f"ix_{TABLE}_{COLUMN}"), table_name=TABLE)
    op.drop_constraint(op.f(f"fk_{TABLE}_{COLUMN}_activity"), TABLE, type_="foreignkey")
    op.drop_column(TABLE, COLUMN)
