# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The indicators of a project and its lifecycle lose their permission to write (WF-ADM-0100).

The specification 1.0.7 gives the indicators of a project (FBS-4.8) and its lifecycle (FBS-4.9)
the permission to read alone: ``project_indicators.write`` opened nothing, and ``lifecycle.write``
nothing either, the exit from the lifecycle being declared under ``project_exit`` (#3975; EP-29,
US-3530). A migration of data, like ``0006`` and ``0030``: the two leave the roles that grant them,
the predefined project manager included, then the catalogue, and the permissions after each move
up a place, so that the positions stay those of the contract's order. No other grant changes, and
the journal of audit keeps its inscriptions as they were written.

The descent puts the two back into the catalogue, each just after its permission to read, the
others moving down again; it gives them to no role: nothing says which held them.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0061"
down_revision: str | None = "0060"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Each permission withdrawn, its function, and the permission to read it follows, in their order.
WITHDRAWN = (
    ("project_indicators.write", "FBS-4.8", "project_indicators.read"),
    ("lifecycle.write", "FBS-4.9", "lifecycle.read"),
)
CODES = [code for code, _, _ in WITHDRAWN]
# Far beyond any position, so that a shift never meets a position still held: the uniqueness of
# the position is checked row by row during an update.
APART = 10_000

permission = sa.table(
    "permission",
    sa.column("id", sa.Uuid()),
    sa.column("code", sa.Text()),
    sa.column("kind", sa.Text()),
    sa.column("fbs_code", sa.Text()),
    sa.column("position", sa.SmallInteger()),
)
access_role_permission = sa.table(
    "access_role_permission",
    sa.column("access_role_id", sa.Uuid()),
    sa.column("permission_id", sa.Uuid()),
)


def _position(code: str) -> int:
    """Give the position of the permission ``code`` in the catalogue."""
    position: int = (
        op.get_bind()
        .execute(sa.select(permission.c.position).where(permission.c.code == code))
        .scalar_one()
    )
    return position


def _shift(after: int, by: int) -> None:
    """Move by ``by`` the permissions placed after ``after``, through positions apart."""
    later = permission.c.position > after
    op.execute(permission.update().where(later).values(position=permission.c.position + APART))
    op.execute(
        permission.update()
        .where(permission.c.position > after + APART)
        .values(position=permission.c.position - APART + by)
    )


def upgrade() -> None:
    """Take the two out of the roles, then out of the catalogue; close each gap in turn."""
    removed = sa.select(permission.c.id).where(permission.c.code.in_(CODES))
    op.execute(
        access_role_permission.delete().where(access_role_permission.c.permission_id.in_(removed))
    )
    for code in CODES:
        position = _position(code)
        op.execute(permission.delete().where(permission.c.code == code))
        _shift(position, -1)


def downgrade() -> None:
    """Put each back just after its permission to read, the others moving down; no role gets it."""
    for code, fbs_code, after in WITHDRAWN:
        position = _position(after)
        _shift(position, 1)
        op.bulk_insert(
            permission,
            [
                {
                    "id": new_id(),
                    "code": code,
                    "kind": "function_write",
                    "fbs_code": fbs_code,
                    "position": position + 1,
                }
            ],
        )
