# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The state of an account: active, or deactivated; and a deactivated account anonymised.

An account is deactivated, never deleted: its acts stay attributed to it, and it keeps its roles,
which it holds again once reactivated (WF-ADM-0060). Whether a deactivation leaves the
installation an administrator is the guard's to decide, in the module of the roles, which its
caller runs it under (WF-ADM-0120).

A deactivated account is anonymised at the request of its holder, for good: its names, its address
and its avatar are removed, the journal of audit forgets its name, and it is never reactivated
(WF-ADM-0060, WF-SEC-0030); a technical account, which designates nobody, never is (WF-ADM-0210).
Its row stays, its identifier, its roles and the subject the provider knows it by with it: its acts
stay attributed to it. A restoration that brings back an account as the backup held it, before its
anonymisation, anonymises it again (#988).

A copy of the production is anonymised whole before it is opened elsewhere: every account at once,
by the platform, out of any session, and the persons the reports of the readings of the accounts
name with them (WF-EXP-0010, US-2960). The administrators alone stay active, under an identity that
designates nobody, lest nobody enter the copy (WF-ADM-0120).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sqlalchemy import ColumnElement, case, func, literal, or_, select, update

from waterfall.core.users.accounts import Stamp, change_columns, lock_account_at
from waterfall.core.users.commands import DEACTIVATED_CONDITION, IS_PERSON_ACCOUNT, anonymized
from waterfall.core.users.identity import LOCAL, inscribe, inscribed_actor
from waterfall.core.users.provider import forget_reported_persons
from waterfall.core.users.tables import TECHNICAL, UserAccount
from waterfall.platform.audit import (
    Act,
    AuditEntry,
    AuditObject,
    Inscription,
    forget_account,
    forget_accounts,
    record,
)
from waterfall.platform.errors import STATE_FORBIDS_OPERATION, ConflictError

if TYPE_CHECKING:
    from collections.abc import Collection
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

ACTIVE = "active"
DEACTIVATED = "deactivated"
# What an anonymised account no longer holds: nothing replaces it (#832).
FORGOTTEN = ("last_name", "first_name", "email", "avatar", "avatar_media_type")
# The avatar withdrawn, if the account holds one, advances its version, as ``withdraw_avatar`` does
# (US-4600, #4322): a validator held for the image is never that of a later one.
AVATAR_WITHDRAWN = {
    "avatar_version": UserAccount.avatar_version
    + case((UserAccount.avatar.is_not(None), 1), else_=0)
}
# The domain an administrator kept by the anonymisation of a copy is addressed in, reserved: no
# mail reaches it (RFC 2606, WF-EXP-0010). Its first name; its name is its rank.
SYNTHETIC_DOMAIN = "waterfall.test"
SYNTHETIC_FIRST_NAME = "Administrator"


@dataclass(frozen=True, slots=True)
class KeptAdministrator:
    """An administrator a copy keeps active, under an identity that designates nobody (US-2960).

    ``subject`` is the account of the identity provider, given the same identity.
    """

    user_id: UUID
    subject: str
    last_name: str
    first_name: str
    email: str


@dataclass(frozen=True, slots=True)
class CopyAnonymized:
    """What the anonymisation of a copy did: how many accounts it anonymised, whom it kept."""

    accounts: int
    administrators: tuple[KeptAdministrator, ...]


def set_state(
    session: Session, user_id: UUID, *, is_active: bool, lock_version: int, act: Act
) -> UserAccount:
    """Activate or deactivate an account whose version is the one read, and inscribe it.

    The account is locked, then read under the lock: refused if unknown (404), if its version is
    not the one read (412), or if it is anonymised and asked to be active (409). An account already
    in the state asked for is not written.
    """
    account = lock_account_at(session, user_id, lock_version)
    state = ACTIVE if is_active else DEACTIVATED
    if account.state == state:
        return account
    if account.anonymized_at is not None:
        raise anonymized()
    stamp = Stamp(act.author, act.at)
    account = change_columns(session, user_id, {"state": state}, lock_version, stamp)
    inscribe(session, "user_reactivate" if is_active else "user_deactivate", account, act, {})
    return account


def check_anonymization(session: Session, user_id: UUID, lock_version: int) -> UserAccount:
    """Read under its lock an account to anonymise, before the provider is asked; or refuse.

    Refused if unknown (404), if its version is not the one read (412), if it is technical,
    anonymised already or active (409). The anonymisation itself reads it again under the lock: the
    provider is asked between the two, out of any transaction (#669).
    """
    account = lock_account_at(session, user_id, lock_version)
    refuse_anonymization(account)
    return account


def refuse_anonymization(account: UserAccount) -> None:
    """Refuse the anonymisation of an account anonymised already, or active (409, WF-ADM-0060).

    And, before either, that of a technical account, active or not: it designates nobody, and has
    nothing to forget (WF-ADM-0210).
    """
    if account.origin == TECHNICAL:
        raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": IS_PERSON_ACCOUNT})
    if account.anonymized_at is not None:
        raise anonymized()
    if account.state != DEACTIVATED:
        raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": DEACTIVATED_CONDITION})


def anonymize(session: Session, user_id: UUID, lock_version: int, act: Act) -> UserAccount:
    """Anonymise a deactivated account whose version is the one read, and inscribe it.

    The account is locked, then read under the lock: refused if unknown (404), if its version is not
    the one read (412), or if it is technical, anonymised already or active (409). Its names, its
    address and its avatar become null, and the journal forgets its name, in the same transaction;
    the anonymisation is then inscribed, naming the account by no label. Its author is named once
    the names are emptied — an account anonymising itself is named by none — and before the lock of
    the forgetting is taken: an anonymisation of that author holds its row, then waits for that
    lock, which this one would hold while it waits for the row.
    """
    account = lock_account_at(session, user_id, lock_version)
    refuse_anonymization(account)
    values: dict[str, object] = {
        **dict.fromkeys(FORGOTTEN),
        **AVATAR_WITHDRAWN,
        "anonymized_at": act.at,
    }
    account = change_columns(session, user_id, values, lock_version, Stamp(act.author, act.at))
    actor = inscribed_actor(session, act.author)
    forget_account(session, user_id)
    audited = AuditObject("user", account.id, None)
    record(session, Inscription("user_anonymize", actor, audited, act.at, params={}))
    return account


def anonymize_again(session: Session) -> list[str]:
    """Anonymise again the accounts the journal says anonymised and the database holds named (#988).

    A restoration brings back each account as the backup held it, and writes back after it the
    inscriptions of the journal the backup lacks: an account anonymised since the backup is named
    again, while its anonymisation (``user_anonymize``) is in the journal. The anonymisation is
    irreversible (WF-ADM-0060): such an account is anonymised again, as of the date of its
    inscription, by the platform, and the journal forgets its name again (WF-SEC-0030). Nothing new
    is inscribed. Gives the subjects of the local accounts anonymised again, which the provider
    restored with them holds again, and which the caller removes from it, out of any transaction.
    """
    said = (
        select(AuditEntry.object_id, func.min(AuditEntry.occurred_at).label("at"))
        .where(AuditEntry.action == "user_anonymize", AuditEntry.object_kind == "user")
        .group_by(AuditEntry.object_id)
        .subquery()
    )
    named = session.execute(
        select(UserAccount.id, UserAccount.lock_version, said.c.at)
        .join(said, said.c.object_id == UserAccount.id)
        .where(UserAccount.anonymized_at.is_(None))
        .order_by(UserAccount.id)
        .with_for_update(of=UserAccount)
    ).all()
    subjects: list[str] = []
    for user_id, lock_version, at in named:
        values: dict[str, object] = {
            **dict.fromkeys(FORGOTTEN),
            **AVATAR_WITHDRAWN,
            "state": DEACTIVATED,
            "anonymized_at": at,
        }
        account = change_columns(session, user_id, values, lock_version, Stamp(None, at))
        forget_account(session, user_id)
        if account.origin == LOCAL:
            subjects.append(account.idp_subject)
    return subjects


def anonymize_every_account(
    session: Session, at: datetime, administrators: Collection[UUID]
) -> CopyAnonymized:
    """Anonymise every account of a copy of the production but its administrators, by the platform.

    The rules of the anonymisation of one account (``anonymize``), applied to all at once, active
    ones included, before the copy is opened: their names, their addresses and their avatars become
    null, each one deactivated and its sessions closed as of ``at`` (WF-EXP-0010). An account
    anonymised already keeps its date. ``administrators`` — the active accounts that hold the
    administration, which the caller reads — stay active, lest nobody enter the copy (WF-ADM-0120,
    #4068): their names, their address and their avatar are replaced by an identity in the reserved
    domain, of their rank in the order of their identifiers, their sessions closed, and they become
    local, the copy cut off from the directory and the external providers; one replaced already is
    not written again. The journal forgets every name, as authors and as objects (WF-SEC-0030).
    Nothing is inscribed: the copy is not the platform the journal tells. The reports of the
    readings of the accounts forget what names a person: those the provider held and a reading
    left, and the addresses it removed (#918, #811). Every account is locked first, in the order of
    their identifiers, then the lock of the forgetting taken, as one anonymisation takes them.

    A technical account designates nobody, and is never anonymised (WF-ADM-0210): it keeps its
    label, in the journal too. It is deactivated all the same, whatever it holds, the
    administrators alone staying active — a program that has its secret in the production must not
    act on the copy —, and is reactivated by hand.
    """
    session.execute(select(UserAccount.id).order_by(UserAccount.id).with_for_update()).all()
    # GREATEST passes over a null: an account never signed out is closed as of ``at``.
    moment = literal(at, UserAccount.sessions_closed_at.type)
    closed = func.greatest(UserAccount.sessions_closed_at, moment)
    named = session.scalars(
        update(UserAccount)
        .where(
            UserAccount.anonymized_at.is_(None),
            UserAccount.origin != TECHNICAL,
            UserAccount.id.not_in(list(administrators)),
        )
        .values(
            **dict.fromkeys(FORGOTTEN),
            **AVATAR_WITHDRAWN,
            state=DEACTIVATED,
            anonymized_at=at,
            sessions_closed_at=closed,
            lock_version=UserAccount.lock_version + 1,
            updated_at=at,
            updated_by=None,
        )
        .returning(UserAccount.id)
        .execution_options(synchronize_session=False)
    ).all()
    session.execute(
        update(UserAccount)
        .where(UserAccount.origin == TECHNICAL, UserAccount.state != DEACTIVATED)
        .values(
            state=DEACTIVATED,
            sessions_closed_at=closed,
            lock_version=UserAccount.lock_version + 1,
            updated_at=at,
            updated_by=None,
        )
        .execution_options(synchronize_session=False)
    )
    kept = _keep(session, administrators, at, closed)
    forget_accounts(session, select(UserAccount.id).where(UserAccount.origin != TECHNICAL))
    forget_reported_persons(session)
    return CopyAnonymized(len(named), kept)


def _keep(
    session: Session, administrators: Collection[UUID], at: datetime, closed: ColumnElement[Any]
) -> tuple[KeptAdministrator, ...]:
    """Give each administrator its identity in the reserved domain, unless it holds it already."""
    held = session.execute(
        select(UserAccount.id, UserAccount.idp_subject)
        .where(UserAccount.id.in_(list(administrators)), UserAccount.origin != TECHNICAL)
        .order_by(UserAccount.id)
    ).all()
    kept: list[KeptAdministrator] = []
    for rank, (user_id, subject) in enumerate(held, start=1):
        administrator = KeptAdministrator(
            user_id,
            subject,
            last_name=str(rank),
            first_name=SYNTHETIC_FIRST_NAME,
            email=f"administrator-{user_id}@{SYNTHETIC_DOMAIN}",
        )
        identity = {
            "last_name": administrator.last_name,
            "first_name": administrator.first_name,
            "email": administrator.email,
        }
        changed = [
            *(
                getattr(UserAccount, name).is_distinct_from(value)
                for name, value in identity.items()
            ),
            UserAccount.avatar.is_not(None),
            UserAccount.origin != LOCAL,
        ]
        session.execute(
            update(UserAccount)
            .where(UserAccount.id == user_id, or_(*changed))
            .values(
                **identity,
                avatar=None,
                avatar_media_type=None,
                **AVATAR_WITHDRAWN,
                origin=LOCAL,
                sessions_closed_at=closed,
                lock_version=UserAccount.lock_version + 1,
                updated_at=at,
                updated_by=None,
            )
            .execution_options(synchronize_session=False)
        )
        kept.append(administrator)
    return tuple(kept)
