# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The warming of the views of the portfolio is a task the platform schedules (US-5390/L2, #5164).

``background_task.kind`` admits ``portfolio_warm``: the planned command deposits it while the cache
of the indicators is not warmed for the current day, and the worker writes the entries the views
read. The kind takes its place last, after those the platform schedules, as ``KINDS`` of
``waterfall.platform.tasks`` lists them. Nothing of the warming but its task is in the database.

No data: the descent deletes the tasks of the kind, which the former constraint refuses, as the
descent of ``0079`` deletes those of the opening of a revision.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0086"
down_revision: str | None = "0085"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TASKS = "background_task"
KINDS_BEFORE = (
    "import_analysis",
    "import_apply",
    "revision_mark",
    "structure_merge",
    "risk_occurrence",
    "export",
    "backup",
    "restore",
    "identity_sync",
    "revision_open",
    "purge",
    "backup_copy",
    "restore_test",
    "partition_reserve",
)
WARMING = "portfolio_warm"
KINDS = (*KINDS_BEFORE, WARMING)


def upgrade() -> None:
    """Admit the kind of the warming."""
    _replace_kinds(KINDS)


def downgrade() -> None:
    """Delete the tasks of the warming, then admit the kinds of before."""
    kind = sa.column("kind", sa.Text())
    op.execute(sa.table(TASKS, kind).delete().where(kind == WARMING))
    _replace_kinds(KINDS_BEFORE)


def _replace_kinds(kinds: tuple[str, ...]) -> None:
    constraint = op.f(f"ck_{TASKS}_kind_known")
    op.drop_constraint(constraint, TASKS, type_="check")
    listed = ", ".join(repr(each) for each in kinds)
    op.create_check_constraint(constraint, TASKS, f"kind IN ({listed})")
