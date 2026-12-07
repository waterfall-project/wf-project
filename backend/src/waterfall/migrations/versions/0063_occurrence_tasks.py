# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The earned value an occurrence brought, by task (EP-30, US-3120, "Les indicateurs").

``risk_evaluation.occurrence_tasks``: JSONB, the signed budgeted amount of each task the occurrence
completed or reopened, by its lineage; null out of the state occurred (a check of the form of
``0062``'s). The curves of the earned value restrict the step of an occurrence to a scope by it.

A column of an existing table: the partitions of the table, their guards and the function of the
truncation are those of ``0062`` and earlier, and hold for it. No data is taken up: an occurrence
written before has no detail, and gives a step at the level of the project alone (the occurrences
by merge exist on the branch of EP-30 only, ``0062``).
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0063"
down_revision: str | None = "0062"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EVALUATIONS = "risk_evaluation"


def upgrade() -> None:
    """Add the detail by task of the earned value of an occurrence."""
    op.add_column(EVALUATIONS, sa.Column("occurrence_tasks", postgresql.JSONB(), nullable=True))
    op.create_check_constraint(
        "tasks_when_occurred", EVALUATIONS, "state = 'occurred' OR occurrence_tasks IS NULL"
    )


def downgrade() -> None:
    """Drop the detail: the steps of the curves are then given at the level of the project alone."""
    op.drop_constraint(op.f(f"ck_{EVALUATIONS}_tasks_when_occurred"), EVALUATIONS, type_="check")
    op.drop_column(EVALUATIONS, "occurrence_tasks")
