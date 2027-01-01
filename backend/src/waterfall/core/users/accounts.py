# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The data access of the accounts, private to the module.

It offers no deletion: an account is deactivated, never removed (WF-DAT-0080). The author of a
write is the identifier of an account, or ``None`` for the platform itself (WF-DAT-0070); the
moment is an argument, never read here.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import Text, func, literal, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from waterfall.core.users.tables import (
    ADDRESS_INDEX,
    LABEL_INDEX,
    SUBJECT_KEY,
    TECHNICAL,
    UserAccount,
)
from waterfall.platform.database import EVERY_LETTER, unique_violated
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    ConflictError,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
)
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Collection, Generator, Mapping, Sequence
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

ALREADY_EXISTS = "ALREADY_EXISTS"


@dataclass(frozen=True, slots=True)
class Stamp:
    """Who writes, and when: the author is an account, or ``None`` for the platform."""

    author: UUID | None
    at: datetime


@dataclass(frozen=True, slots=True)
class NewAccount:
    """What an account is born with."""

    last_name: str
    first_name: str
    email: str
    idp_subject: str
    origin: str
    org_node_id: UUID | None = None
    # The identifier the witness imposes; the service draws its own otherwise (WF-DAT-0060).
    account_id: UUID | None = None


def add_account(session: Session, new: NewAccount, stamp: Stamp) -> UserAccount:
    """Insert an active account, with a new identifier unless one is imposed, and return it."""
    account = UserAccount(
        id=new_id() if new.account_id is None else new.account_id,
        last_name=new.last_name,
        first_name=new.first_name,
        email=new.email,
        idp_subject=new.idp_subject,
        origin=new.origin,
        org_node_id=new.org_node_id,
        created_at=stamp.at,
        created_by=stamp.author,
        updated_at=stamp.at,
        updated_by=stamp.author,
    )
    session.add(account)
    session.flush()
    session.refresh(account)
    return account


def add_account_if_absent(
    session: Session, new: NewAccount, stamp: Stamp
) -> tuple[UserAccount | None, bool]:
    """Insert an active account unless its subject or address is taken; give that of its subject.

    Two first requests of one person at once insert her once: the second waits for the first,
    then finds its row. An address another account holds inserts nothing, and the subject then
    has no account (``None``). The flag says whether this call inserted the account.
    """
    inserted = session.scalars(
        insert(UserAccount)
        .values(
            id=new_id(),
            last_name=new.last_name,
            first_name=new.first_name,
            email=new.email,
            idp_subject=new.idp_subject,
            origin=new.origin,
            created_at=stamp.at,
            created_by=stamp.author,
            updated_at=stamp.at,
            updated_by=stamp.author,
        )
        .on_conflict_do_nothing()
        .returning(UserAccount.id)
    ).first()
    return find_account_of_subject(session, new.idp_subject), inserted is not None


def add_accounts_if_absent(
    session: Session, news: Sequence[NewAccount], stamp: Stamp
) -> dict[str, UUID]:
    """Insert active accounts by one write, but those whose subject or address is taken.

    As ``add_account_if_absent`` each, without finding the account an address keeps from its
    person: give the identifier of each account inserted, by its subject.
    """
    if not news:
        return {}
    rows = [
        {
            "id": new_id() if new.account_id is None else new.account_id,
            "last_name": new.last_name,
            "first_name": new.first_name,
            "email": new.email,
            "idp_subject": new.idp_subject,
            "origin": new.origin,
            "org_node_id": new.org_node_id,
            "created_at": stamp.at,
            "created_by": stamp.author,
            "updated_at": stamp.at,
            "updated_by": stamp.author,
        }
        for new in news
    ]
    inserted = session.execute(
        insert(UserAccount)
        .on_conflict_do_nothing()
        .returning(UserAccount.idp_subject, UserAccount.id),
        rows,
    )
    return dict(inserted.all())


def address_holder(session: Session, email: str) -> UUID | None:
    """Give the account that holds an address, whatever its case (WF-ADM-0050), if one does.

    The address is lowered as the unique index lowers it, in every letter: the index serves it.
    """
    lowered = func.lower(literal(email, Text).collate(EVERY_LETTER))
    return session.scalars(
        select(UserAccount.id).where(func.lower(UserAccount.email.collate(EVERY_LETTER)) == lowered)
    ).first()


def address_taken(holder: UUID | None) -> ConflictError:
    """Refuse an address another account holds, naming that account when Waterfall has it (409)."""
    return already_borne({"/email": holder})


@contextmanager
def unique_address(session: Session, email: str) -> Generator[None]:
    """Run a write that gives an account ``email``, refused if another account holds it (409).

    The unique index decides, whatever wrote first: a write that breaks it is undone alone, in a
    savepoint, and refused with the account that holds the address — by then committed, since the
    index made the write wait for it.
    """
    try:
        with session.begin_nested():
            yield
    except IntegrityError as error:
        if unique_violated(error) != ADDRESS_INDEX:
            raise
        raise address_taken(address_holder(session, email)) from None


def label_holder(session: Session, label: str) -> UUID | None:
    """Give the technical account that bears a label, whatever its case (WF-ADM-0210), if one does.

    Lowered as the unique index lowers it, as an address is (``address_holder``).
    """
    lowered = func.lower(literal(label, Text).collate(EVERY_LETTER))
    return session.scalars(
        select(UserAccount.id).where(
            UserAccount.label.is_not(None),
            func.lower(UserAccount.label.collate(EVERY_LETTER)) == lowered,
        )
    ).first()


def subjects_held(session: Session, subjects: Collection[str]) -> frozenset[str]:
    """Keep, of the subjects given, those an account is known by, whatever its state."""
    if not subjects:
        return frozenset()
    return frozenset(
        session.scalars(
            select(UserAccount.idp_subject).where(UserAccount.idp_subject.in_(set(subjects)))
        )
    )


def subject_holder(session: Session, subject: str) -> UUID | None:
    """Give the account the identity provider knows by ``subject``, if there is one."""
    return session.scalars(select(UserAccount.id).where(UserAccount.idp_subject == subject)).first()


def already_borne(holders: Mapping[str, UUID | None]) -> ConflictError:
    """Refuse the values other accounts bear, each by its pointer and the account that bears it."""
    return ConflictError(
        ALREADY_EXISTS,
        fields=tuple(
            FieldError(
                pointer,
                ALREADY_EXISTS,
                {} if holder is None else {"conflicting_object_id": str(holder)},
            )
            for pointer, holder in holders.items()
        ),
    )


@contextmanager
def unique_label(session: Session, label: str) -> Generator[None]:
    """Run a write that gives a technical account ``label``, refused if another bears it (409).

    By the unique index, in a savepoint, as an address is (``unique_address``).
    """
    try:
        with session.begin_nested():
            yield
    except IntegrityError as error:
        if unique_violated(error) != LABEL_INDEX:
            raise
        raise already_borne({"/label": label_holder(session, label)}) from None


@dataclass(frozen=True, slots=True)
class NewTechnicalAccount:
    """What a technical account is born with: its subject and its label, nothing of a person."""

    idp_subject: str
    label: str
    # The identifier the witness imposes; the service draws its own otherwise (WF-DAT-0060).
    account_id: UUID | None = None


def add_technical_account(session: Session, new: NewTechnicalAccount, stamp: Stamp) -> UserAccount:
    """Insert an active technical account, refused if its subject or its label is borne (409).

    The two unique indexes decide, whatever wrote first, each value borne named by its field, both
    when both are: the subject by ``/client_id``, the client it is of (WF-ADM-0210).
    """
    account = UserAccount(
        id=new_id() if new.account_id is None else new.account_id,
        idp_subject=new.idp_subject,
        label=new.label,
        origin=TECHNICAL,
        created_at=stamp.at,
        created_by=stamp.author,
        updated_at=stamp.at,
        updated_by=stamp.author,
    )
    try:
        with session.begin_nested():
            session.add(account)
            session.flush()
    except IntegrityError as error:
        broken = unique_violated(error)
        if broken not in {SUBJECT_KEY, LABEL_INDEX}:
            raise
        holders = {
            "/client_id": subject_holder(session, new.idp_subject),
            "/label": label_holder(session, new.label),
        }
        # The one the database named is refused even if its holder is gone since.
        named = "/client_id" if broken == SUBJECT_KEY else "/label"
        raise already_borne(
            {
                pointer: holder
                for pointer, holder in holders.items()
                if holder is not None or pointer == named
            }
        ) from None
    session.refresh(account)
    return account


def lock_account(session: Session, user_id: UUID) -> UserAccount:
    """Lock an account, then read it under the lock; or refuse (404)."""
    account = session.scalars(
        select(UserAccount)
        .where(UserAccount.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if account is None:
        raise NotFoundError(NOT_FOUND)
    return account


def lock_account_at(session: Session, user_id: UUID, lock_version: int) -> UserAccount:
    """Lock an account and read it under the lock, at the version read; or refuse (404, 412)."""
    account = lock_account(session, user_id)
    if account.lock_version != lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": account.lock_version}
        )
    return account


def find_account(session: Session, user_id: UUID) -> UserAccount | None:
    """Read an account, or ``None`` if there is none."""
    return session.get(UserAccount, user_id)


def find_active_accounts(session: Session, user_ids: Collection[UUID]) -> list[UUID]:
    """Give, of the accounts given, the identifiers of those that are active."""
    return list(
        session.scalars(
            select(UserAccount.id).where(
                UserAccount.id.in_(user_ids), UserAccount.state == "active"
            )
        )
    )


def find_active_persons(
    session: Session, user_ids: Collection[UUID], *, signed_in_only: bool
) -> list[UUID]:
    """Give, of the accounts given, the identifiers of those active that designate a person.

    A technical account never does (WF-ADM-0210). With ``signed_in_only``, those that already
    signed in alone.
    """
    query = select(UserAccount.id).where(
        UserAccount.id.in_(user_ids),
        UserAccount.state == "active",
        UserAccount.origin != TECHNICAL,
    )
    if signed_in_only:
        query = query.where(UserAccount.first_signed_in_at.is_not(None))
    return list(session.scalars(query))


def find_account_of_subject(session: Session, subject: str) -> UserAccount | None:
    """Read the account the identity provider knows by ``subject``, or ``None`` if there is none."""
    return session.scalars(
        select(UserAccount)
        .where(UserAccount.idp_subject == subject)
        .execution_options(populate_existing=True)
    ).first()


def find_local_account_of_platform_at(session: Session, at: datetime) -> UserAccount | None:
    """Read the local account the platform created at the instant ``at``, or ``None`` if none.

    The bootstrap creates the administrator in the transaction that writes the installation, at
    the instant of the installation. The platform creates another local account only for the
    witness, at the instants of its chronology, never at that one (WF-ADM-0070).
    """
    return session.scalars(
        select(UserAccount)
        .where(
            UserAccount.origin == "local",
            UserAccount.created_by.is_(None),
            UserAccount.created_at == at,
        )
        .order_by(UserAccount.id)
        .limit(1)
    ).first()


def change_columns(
    session: Session, user_id: UUID, values: Mapping[str, object], lock_version: int, stamp: Stamp
) -> UserAccount:
    """Change columns of an account whose version is the one read, and advance its version.

    The version is tested by the write itself: a write that finds another version changes
    nothing and is refused (412), whatever happened between the reading and now. No column
    changed notes all the same a change of what the account holds, its roles.
    """
    changed = session.scalars(
        update(UserAccount)
        .where(UserAccount.id == user_id, UserAccount.lock_version == lock_version)
        .values(
            **values,
            lock_version=UserAccount.lock_version + 1,
            updated_at=stamp.at,
            updated_by=stamp.author,
        )
        .returning(UserAccount.id)
    ).first()
    if changed is None:
        current = session.scalars(
            select(UserAccount.lock_version).where(UserAccount.id == user_id)
        ).first()
        if current is None:
            raise NotFoundError(NOT_FOUND)
        raise PreconditionFailedError(STALE_LOCK_VERSION, {"expected_lock_version": current})
    return session.get_one(UserAccount, user_id, populate_existing=True)


def note_first_sign_in(session: Session, user_id: UUID, at: datetime) -> None:
    """Note that an account signed in at ``at``, unless it already had (WF-ADM-0120, US-3550).

    Written once: the write that finds the moment already there changes nothing, a concurrent first
    request's included. Not a change of the account, like the closing of its sessions: neither its
    version nor its audit columns move. A row another transaction holds — a reading of the accounts
    that follows it — is skipped rather than waited for: the request goes on, and the next one
    writes it. Never of a technical account, which acts without signing in (WF-ADM-0210).
    """
    held = (
        select(UserAccount.id)
        .where(
            UserAccount.id == user_id,
            UserAccount.first_signed_in_at.is_(None),
            UserAccount.origin != TECHNICAL,
        )
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    session.execute(
        update(UserAccount)
        .where(UserAccount.id == held)
        .values(first_signed_in_at=at)
        .execution_options(synchronize_session=False)
    )


def note_sessions_closed(session: Session, user_id: UUID, at: datetime) -> None:
    """Note that the sessions of an account were closed at ``at``, unless later already.

    By its holder's sign-out, its deactivation (#835), or the withdrawal of all its roles (#855).
    Not a change of the account: neither its version nor its audit columns move, and a form opened
    on it stays valid. Two closings at once keep the later moment, whichever writes last.
    """
    # GREATEST passes over a null: the first sign-out writes its moment.
    moment = literal(at, UserAccount.sessions_closed_at.type)
    session.execute(
        update(UserAccount)
        .where(UserAccount.id == user_id)
        .values(sessions_closed_at=func.greatest(UserAccount.sessions_closed_at, moment))
    )
