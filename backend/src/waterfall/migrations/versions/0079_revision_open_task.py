# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The opening of a revision is a background task (EP-45, US-4910/L2, #6456).

``background_task.kind`` admits ``revision_open``: ``createRevision`` judges the opening in the
request and queues the task, which the worker runs, the copy in its one transaction (WF-ARC-0090).
The kind takes its place after those of the contract, before those the platform schedules, as
``KINDS`` of ``waterfall.platform.tasks`` lists them.

No data: the descent deletes the tasks of the kind, which the former constraint refuses, as the
descent of ``0055`` deletes those of the filling of the reserve.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0079"
down_revision: str | None = "0078"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TASKS = "background_task"
CONTRACT_BEFORE = (
    "import_analysis",
    "import_apply",
    "revision_mark",
    "structure_merge",
    "risk_occurrence",
    "export",
    "backup",
    "restore",
    "identity_sync",
)
OPENING = "revision_open"
SCHEDULED = ("purge", "backup_copy", "restore_test", "partition_reserve")
KINDS_BEFORE = (*CONTRACT_BEFORE, *SCHEDULED)
KINDS = (*CONTRACT_BEFORE, OPENING, *SCHEDULED)


def upgrade() -> None:
    """Admit the kind of the opening of a revision."""
    _replace_kinds(KINDS)


def downgrade() -> None:
    """Delete the tasks of the opening, then admit the kinds of before."""
    kind = sa.column("kind", sa.Text())
    op.execute(sa.table(TASKS, kind).delete().where(kind == OPENING))
    _replace_kinds(KINDS_BEFORE)


def _replace_kinds(kinds: tuple[str, ...]) -> None:
    constraint = op.f(f"ck_{TASKS}_kind_known")
    op.drop_constraint(constraint, TASKS, type_="check")
    listed = ", ".join(repr(each) for each in kinds)
    op.create_check_constraint(constraint, TASKS, f"kind IN ({listed})")
