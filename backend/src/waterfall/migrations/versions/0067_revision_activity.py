# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activity a revision keeps, and the rates kept from an activity left (EP-43, US-4180).

``revision.activity_id``, ``activity_code`` and ``activity_label``: on a marked revision, the
activity of its project at the marking, with its code and its label of that day (WF-REV-0030); on
the current one, the activity whose rates it keeps from before a change of the activity of its
project, which its proposal of the rates names (#6028). Null without one, the three together; the
key refuses the deletion of the activity, which is never deleted.

``revision_rate.origin`` admits ``previous_activity``: a rate kept from an activity the project
left, proposed against the rates of its new one (WF-PRJ-0100, WF-REV-0060). The check of the
partitioned table goes to each partition, as ``0038`` replaced the kinds of a structure.

No data is taken up: a revision marked before carries no activity, as every project did. The
descent refuses ``previous_activity`` again; it fails while a rate bears it.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0067"
down_revision: str | None = "0066"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REVISION = "revision"
RATES = "revision_rate"
# The origins of a rate kept before and after.
FORMER_ORIGINS = ("reference", "projected")
ORIGINS = (*FORMER_ORIGINS, "previous_activity")
# The activity of a revision is named whole or not at all.
WHOLE = (
    "(activity_id IS NULL) = (activity_code IS NULL)"
    " AND (activity_id IS NULL) = (activity_label IS NULL)"
)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def _origins(origins: tuple[str, ...]) -> None:
    constraint = op.f(f"ck_{RATES}_origin_known")
    op.drop_constraint(constraint, RATES, type_="check")
    op.create_check_constraint(constraint, RATES, _in("origin", origins))


def upgrade() -> None:
    """Keep the activity of a revision, and admit a rate kept from an activity left."""
    op.add_column(REVISION, sa.Column("activity_id", sa.Uuid(), nullable=True))
    op.add_column(REVISION, sa.Column("activity_code", sa.Text(collation="C"), nullable=True))
    op.add_column(REVISION, sa.Column("activity_label", sa.Text(collation="C"), nullable=True))
    op.create_foreign_key(None, REVISION, "activity", ["activity_id"], ["id"], ondelete="RESTRICT")
    op.create_check_constraint("activity_whole", REVISION, WHOLE)
    _origins(ORIGINS)


def downgrade() -> None:
    """Drop the activity of the revisions, which is lost, and the origin of an activity left."""
    _origins(FORMER_ORIGINS)
    op.drop_constraint(op.f(f"ck_{REVISION}_activity_whole"), REVISION, type_="check")
    op.drop_constraint(op.f(f"fk_{REVISION}_activity_id_activity"), REVISION, type_="foreignkey")
    op.drop_column(REVISION, "activity_label")
    op.drop_column(REVISION, "activity_code")
    op.drop_column(REVISION, "activity_id")
