# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The last administrator: an active person always holds the administration (WF-ADM-0120).

An administrator is an active account of a person, already signed in, that holds, by its roles that
are not deleted, the four permissions of the administration: to consult and to change the accounts,
to consult and to change the roles — without a permission to consult, its screens answer 404
(US-3550). A successor who never signed in does not count: the administrator who gave it the role
may not leave before its first sign-in. A technical account, a program that acts by itself
(WF-ADM-0210), is never counted, whatever it holds: its roles and its deactivation are never refused
for the sake of the rule, and it never takes the place of a person. An installation with no
administrator counted — the bootstrap's, before its first request — is refused nothing for having
none after. Every write that may take one of them from an account — a role changed or deleted, the
roles of an account set, an account deactivated — runs under one advisory lock of transaction,
always the same, and reads the administrators under it: two such writes never decide each on what
the other is changing.

The reading of the accounts of the provider holds that lock for all its writes, which it commits
together (WF-ARC-0090): a write of the administration asked meanwhile waits for it. That wait is
bounded (#924): such a write waits ``ADMINISTRATION_WAIT`` at most for each lock it needs, and is
refused beyond (503, the database), having written nothing.
"""

from contextlib import AbstractContextManager, contextmanager
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy import distinct, func, select

from waterfall.core.access_roles.tables import (
    AccessRole,
    AccessRolePermission,
    Permission,
    UserAccessRole,
)
from waterfall.core.users.interface import (
    LAST_ADMINISTRATOR_CONDITION,
    active_persons,
)
from waterfall.platform.database import bound_lock_waits
from waterfall.platform.errors import STATE_FORBIDS_OPERATION, ConflictError

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

LAST_ADMINISTRATOR = "LAST_ADMINISTRATOR"
ADMINISTRATION = ("users.read", "users.write", "access_roles.read", "access_roles.write")

# The key of the advisory lock of the rule, distinct from that of the migrations.
ADMINISTRATORS_LOCK = 1_200_120
# How long a write of the administration waits for a lock it needs (#924). A change of an account
# asked while the worker reads five hundred persons of a directory — the effective of table 13 —
# waited on a workstation 1.5 s as it deactivated them all, 0.7 s as it created them
# (``test_users_under_load.py``), and renaming them takes 0.9 s: some six times that leaves a loaded
# platform its margin, and a reading of a directory many times larger refuses the writes asked
# meanwhile, rather than holding them its whole length, longer than a person waits for an answer.
ADMINISTRATION_WAIT = timedelta(seconds=10)


def lock_administrators(session: Session) -> None:
    """Wait for, then hold until the end of the transaction, the lock of the rule."""
    session.execute(select(func.pg_advisory_xact_lock(ADMINISTRATORS_LOCK)))


def bound_administration_waits(session: Session) -> None:
    """Bound the waits of a write of the administration for its locks, the rule's included (#924).

    For the rest of its transaction: taken before the lock of the rule, it bounds that wait, and
    those for the rows of the accounts a reading of the accounts holds until it is committed.
    """
    bound_lock_waits(session, ADMINISTRATION_WAIT)


def administrators(session: Session, *, signed_in_only: bool = True) -> frozenset[UUID]:
    """Give the active persons, already signed in, that hold the four permissions of it.

    ``signed_in_only=False`` drops the condition of the first sign-in: the anonymisation of a copy
    keeps every active account of a person that holds the administration, signed in or not — it
    is not the guard of WF-ADM-0120.
    """
    holders = session.scalars(
        select(UserAccessRole.user_account_id)
        .join(AccessRole, AccessRole.id == UserAccessRole.access_role_id)
        .join(AccessRolePermission, AccessRolePermission.access_role_id == AccessRole.id)
        .join(Permission, Permission.id == AccessRolePermission.permission_id)
        .where(AccessRole.deleted_at.is_(None), Permission.code.in_(ADMINISTRATION))
        .group_by(UserAccessRole.user_account_id)
        .having(func.count(distinct(Permission.code)) == len(ADMINISTRATION))
    ).all()
    return active_persons(session, holders, signed_in_only=signed_in_only)


def sole_administrator(session: Session) -> UUID | None:
    """Give the account that alone holds the administration, if a single one does.

    Its deactivation is unavailable, which its commands say (WF-ADM-0120, WF-IHM-0090): a reading,
    not a guard — the write that would take the administration away runs under the guard.
    """
    held = administrators(session)
    return next(iter(held)) if len(held) == 1 else None


@contextmanager
def guard_last_administrator(
    session: Session, code: str = LAST_ADMINISTRATOR, params: Mapping[str, Any] | None = None
) -> Generator[None]:
    """Run a write under the lock of the rule, and refuse it if it leaves no administrator.

    The administrators are read under the lock before the write and after it: a write that takes
    the last one away raises ``ConflictError(code, params)``, the refusal of the write it guards,
    and the transaction, rolled back, writes nothing. An installation that had none — before its
    bootstrap, or before the first sign-in of its administrator — is not refused for having none
    after.
    """
    lock_administrators(session)
    held = administrators(session)
    yield
    session.flush()
    if held and not administrators(session):
        raise ConflictError(code, params)


def guard_deactivation(session: Session) -> AbstractContextManager[None]:
    """Run the change of the state of an account under the guard of the last administrator.

    The deactivation that takes the last one away is refused as its command says in advance
    (WF-ADM-0120, WF-IHM-0090): ``STATE_FORBIDS_OPERATION``, with the condition the command lacks,
    which the accounts name. A reactivation takes the administration from nobody.
    """
    return guard_last_administrator(
        session, STATE_FORBIDS_OPERATION, {"missing_condition": LAST_ADMINISTRATOR_CONDITION}
    )
