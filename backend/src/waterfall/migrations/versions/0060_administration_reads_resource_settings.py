# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The administrator consults the resource settings (WF-ADM-0010, WF-ADM-0020; EP-29, US-3500).

The nodes of the organisation are no longer read by any session, but under
``resource_settings.read``: the administrator attaches an account to a node, and the role delivered
for it did not hold that permission (author's decision of 2026-11-21). A migration of data, like
``0030``: ``resource_settings.read`` is given to each role not deleted that holds the two
permissions of administration of WF-ADM-0120, ``users.write`` and ``access_roles.write``, and does
not hold it already — the table does not say which role is the predefined administrator, its label
being modifiable (author's decision of 2026-11-14). The catalogue does not change.

The descent does not take it back: nothing says which of the roles held it before.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0060"
down_revision: str | None = "0059"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GIVEN = "resource_settings.read"
# The permissions that make an administrator (WF-ADM-0120).
ADMINISTRATION = ("users.write", "access_roles.write")

permission = sa.table(
    "permission",
    sa.column("id", sa.Uuid()),
    sa.column("code", sa.Text()),
)
access_role = sa.table(
    "access_role",
    sa.column("id", sa.Uuid()),
    sa.column("deleted_at", sa.DateTime(timezone=True)),
)
access_role_permission = sa.table(
    "access_role_permission",
    sa.column("access_role_id", sa.Uuid()),
    sa.column("permission_id", sa.Uuid()),
)


def upgrade() -> None:
    """Give the consultation of the resource settings to each administrator without it."""
    granted = access_role_permission.alias("granted")
    held = sa.join(granted, permission, granted.c.permission_id == permission.c.id)
    administrators = (
        sa.select(granted.c.access_role_id)
        .select_from(held)
        .where(permission.c.code.in_(ADMINISTRATION))
        .group_by(granted.c.access_role_id)
        .having(sa.func.count() == len(ADMINISTRATION))
    )
    holders = (
        sa.select(granted.c.access_role_id).select_from(held).where(permission.c.code == GIVEN)
    )
    op.execute(
        access_role_permission.insert().from_select(
            ["access_role_id", "permission_id"],
            # Each administrator with the permission: a product, which the join says.
            sa.select(access_role.c.id, permission.c.id)
            .select_from(sa.join(access_role, permission, sa.true()))
            .where(access_role.c.deleted_at.is_(None))
            .where(access_role.c.id.in_(administrators))
            .where(access_role.c.id.not_in(holders))
            .where(permission.c.code == GIVEN),
        )
    )


def downgrade() -> None:
    """Take nothing back: which roles held the permission before is not known."""
