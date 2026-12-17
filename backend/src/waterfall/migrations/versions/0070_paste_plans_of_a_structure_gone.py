# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Delete the plans of a paste that aim at a structure gone (EP-38, US-4570, #4469).

``paste_plan.structure_id`` named its structure without a key since EP-06: a structure deleted by a
path that did not forget its plans first (``forget_structure``) — the own estimate of a risk
deleted, before #4154 — left them pointing at nothing, their application refused by a 404 alone.
The key of the next migration would fail on them, so they go first, in a migration of their own, as
data, as ``0040`` did for the imports: a plan lives an hour, and one aimed at what no longer exists
is never applied.

The descent does nothing: the plans deleted are not given back.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0070"
down_revision: str | None = "0069"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The plans whose structure is gone, its project's or another's.
DEAD_POINTERS = sa.text(
    "DELETE FROM paste_plan AS planned WHERE NOT EXISTS (SELECT FROM cost_structure AS aimed "
    "WHERE aimed.project_id = planned.project_id AND aimed.id = planned.structure_id)"
)


def upgrade() -> None:
    """Delete the plans of a structure gone."""
    op.execute(DEAD_POINTERS)


def downgrade() -> None:
    """Do nothing: the plans the ascent deleted are lost."""
