# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Every counter of the writes of a resource is born at 1, as the contract says (EP-38, US-4560).

The default of each column that counts the writes of an object goes from ``0`` to ``1``: a
resource that the code inserts without naming its counter is born at the value the contract gives
its creation. No data is taken up: a row that exists keeps its counter, which is opaque, and only
the value of birth changes; the check ``>= 0`` of the tables stays, a counter at ``0`` being still
read and written back.

On a table partitioned by project, the default of the parent reaches every partition, those of the
reserve included (``0055``) and those created after.
"""

from typing import TYPE_CHECKING

from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0069"
down_revision: str | None = "0068"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Each table, with the counters whose default is moved.
COUNTERS: dict[str, tuple[str, ...]] = {
    "user_account": ("lock_version",),
    "access_role": ("lock_version",),
    "activity": ("lock_version",),
    "actual_cost_mapping": ("lock_version",),
    "calendar": ("lock_version",),
    "cost_type": ("lock_version",),
    "duration_unit": ("lock_version",),
    "org_node": ("lock_version",),
    "reference_setting": ("lock_version",),
    "cost_category": ("lock_version",),
    "project": ("lock_version", "contributors_lock_version", "work_breakdown_lock_version"),
    "hourly_rate": ("lock_version",),
    "resource_role": ("lock_version",),
    "revision": ("lock_version",),
    "risk": ("lock_version",),
    "subproject": ("lock_version",),
    "cost_structure": ("lock_version",),
    "node": ("lock_version",),
    "estimate_line": ("lock_version",),
    "cost_line": ("lock_version",),
}


def _set(default: str) -> None:
    for table, columns in COUNTERS.items():
        for column in columns:
            op.alter_column(table, column, server_default=default)


def upgrade() -> None:
    """Make the counters of the new rows start at 1; the rows kept keep theirs."""
    _set("1")


def downgrade() -> None:
    """Give the counters their default of 0 back; the rows kept keep theirs."""
    _set("0")
