# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Accounts and roles written around the service, for the tests that read or change them."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import insert, select
from support import raw_account

from waterfall.core.access_roles.tables import (
    AccessRole,
    AccessRolePermission,
    Permission,
    UserAccessRole,
)
from waterfall.core.users.tables import UserAccount

if TYPE_CHECKING:
    from waterfall.platform.database import Database

DAY = datetime(2026, 10, 1, 9, 0, tzinfo=UTC)
# The four permissions an administrator holds, which an active account always keeps (WF-ADM-0120,
# US-3550).
ADMINISTRATION = ("users.read", "users.write", "access_roles.read", "access_roles.write")
# When the accounts a test writes first signed in: an administrator is counted once signed in
# (US-3550); a test of an account that never did writes it ``None``.
SIGNED_IN = DAY


def anonymized_account(database: Database, **columns: object) -> UUID:
    """Write an account anonymised: deactivated for good, with neither name nor address."""
    row = raw_account(
        last_name=None,
        first_name=None,
        email=None,
        state="deactivated",
        anonymized_at=datetime(2026, 10, 2, tzinfo=UTC),
        **columns,
    )
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**row))
    return UUID(str(row["id"]))


def technical_account(database: Database, label: str, **columns: object) -> UUID:
    """Write a technical account around the service, its attachment; give its identifier."""
    row = raw_account(
        **{
            "origin": "technical",
            "label": label,
            "last_name": None,
            "first_name": None,
            "email": None,
            **columns,
        }
    )
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**row))
    return UUID(str(row["id"]))


def holder(database: Database, *, active: bool = True) -> UUID:
    """Write an account that holds no role yet, and give its identifier."""
    state = "active" if active else "deactivated"
    row = raw_account(email=f"{uuid4().hex}@example.org", state=state, first_signed_in_at=SIGNED_IN)
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**row))
    return UUID(str(row["id"]))


def account(
    database: Database,
    last_name: str,
    first_name: str,
    *,
    roles: tuple[UUID, ...] = (),
    **columns: object,
) -> UUID:
    """Write an account around the service, with the roles it holds; give its identifier."""
    email = f"{first_name}.{last_name}@example.org".lower().replace(" ", "")
    row = raw_account(
        **{
            "last_name": last_name,
            "first_name": first_name,
            "email": email,
            "first_signed_in_at": SIGNED_IN,
            **columns,
        }
    )
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**row))
        for held in roles:
            session.execute(
                insert(UserAccessRole).values(user_account_id=row["id"], access_role_id=held)
            )
    return UUID(str(row["id"]))


def cited(
    user_id: UUID | str, name: str | None, *, has_avatar: bool = False, avatar_version: int = 0
) -> dict[str, Any]:
    """Give an account as the contract names the author of a write (``ActorRef``)."""
    return {
        "kind": "user",
        "user_id": str(user_id),
        "display_name": name,
        "has_avatar": has_avatar,
        "avatar_version": avatar_version,
    }


@dataclass(frozen=True, slots=True)
class Row:
    """A role as a test writes it: its label, permissions, nature, holders, deletion and author."""

    label: str
    permissions: tuple[str, ...] = ()
    is_predefined: bool = False
    holders: tuple[UUID, ...] = ()
    deleted: bool = False
    author: UUID | None = None


def role(database: Database, label: str, **columns: Any) -> UUID:
    """Write a role around the service, as ``Row`` describes it; give its identifier."""
    row = Row(label, **columns)
    identifier = uuid4()
    with database.transaction() as session:
        session.execute(
            insert(AccessRole).values(
                id=identifier,
                label=row.label,
                is_predefined=row.is_predefined,
                deleted_at=DAY + timedelta(days=1) if row.deleted else None,
                created_at=DAY,
                created_by=row.author,
                updated_at=DAY,
                updated_by=row.author,
            )
        )
        granted = session.scalars(
            select(Permission.id).where(Permission.code.in_(row.permissions))
        ).all()
        for permission_id in granted:
            session.execute(
                insert(AccessRolePermission).values(
                    access_role_id=identifier, permission_id=permission_id
                )
            )
        for user_id in row.holders:
            session.execute(
                insert(UserAccessRole).values(user_account_id=user_id, access_role_id=identifier)
            )
    return identifier
