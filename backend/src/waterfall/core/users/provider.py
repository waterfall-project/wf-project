# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The accounts of the identity provider, as Waterfall follows them (WF-ADM-0070, WF-ADM-0180).

A person the provider holds and Waterfall does not yet gets an account without any role, the
platform for its author, at her first request or at the reading of the accounts. A person of the
directory whose address an account holds already is attached to that account — the directory
recognises a person by her address (motif of WF-ADM-0050) —, and the attachment is inscribed; one
relayed by an external provider is not: a provider lax about addresses would open the account of
another (#707). The reading follows besides the name, the first name and the address of the
accounts the provider holds, and deactivates those it no longer holds — one it holds disabled, by
its directory, is not held (#3986), and nothing reactivates it. A local account is
Waterfall's, which the reading never changes: the identity the provider holds of it otherwise is the
provider's to take back (WF-ADM-0050, #919). An anonymised one stays so: the reading finds it by the
subject the anonymisation keeps, and neither renames it nor creates another (WF-ADM-0070). Each
write is inscribed in the journal of audit, by the platform (WF-DAT-0070). A technical account is
none of this: the reading follows the persons, and neither creates, changes nor deactivates one
(WF-ADM-0210); it is attached by hand (``technical``). The report names an
account of Waterfall by its identifier alone, read as it is shown when consulted (#920).
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from sqlalchemy import desc, exists, insert, select, update

from waterfall.core.users.accounts import (
    NewAccount,
    Stamp,
    add_account_if_absent,
    add_accounts_if_absent,
    address_holder,
    change_columns,
    find_account_of_subject,
    lock_account,
    unique_address,
)
from waterfall.core.users.identity import IDENTITY_FIELDS, LOCAL, inscribe
from waterfall.core.users.naming import display_name
from waterfall.core.users.tables import TECHNICAL, IdentitySyncReport, UserAccount
from waterfall.platform.audit import (
    Act,
    AuditObject,
    AuditValue,
    Inscription,
    record_all,
)
from waterfall.platform.errors import ConflictError
from waterfall.platform.keycloak_admin import LocalIdentity, ProviderAccount
from waterfall.platform.logs import get_logger

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence
    from datetime import datetime

    from sqlalchemy.orm import Session

NAME_MAX_LENGTH = 100
DIRECTORY = "directory"
DEACTIVATED = "deactivated"
# The accounts the reading neither changes nor deactivates: a local account is Waterfall's, a
# technical one is attached and deactivated by hand alone (WF-ADM-0210).
NOT_FOLLOWED = frozenset({LOCAL, TECHNICAL})

logger = get_logger(__name__)

# What an admission did of a person of the provider, and what the reading did of her: ``restored``,
# a local account whose identity the provider holds otherwise, for it to take back Waterfall's
# (#919), is for the reading alone.
type Admission = Literal["created", "updated", "unchanged"]
type Followed = Admission | Literal["restored"]


class NotAdmitted(StrEnum):
    """Why a person the provider holds has no account in Waterfall."""

    # The realm holds no account for the subject of the token, or no longer.
    UNKNOWN_TO_PROVIDER = "unknown_to_provider"
    # A local account of the provider, which only Waterfall creates (WF-ADM-0070).
    LOCAL_ACCOUNT = "local_account"
    NO_ADDRESS = "no_address"
    # A name or a first name empty, or longer than a column holds.
    NAME_NOT_STORABLE = "name_not_storable"
    # The address is held by another account, and the person is not of the directory.
    ADDRESS_TAKEN = "address_taken"
    # Disabled in the provider — by the directory, through its federation — and not local: not held
    # (#3986, WF-ADM-0070).
    DISABLED = "disabled"


def origin_of(provider: ProviderAccount) -> str | None:
    """Say where an account of the provider comes from, if Waterfall admits it on its own.

    A person of the directory and a person relayed by an external provider are admitted
    (WF-ADM-0180, WF-ADM-0070); a local account of the provider is not: a local account is created
    from Waterfall, which creates it in the provider (WF-ADM-0070). Nor is the service account of a
    client, which the realm holds as a local one: its attachment alone admits it (WF-ADM-0210).
    """
    if provider.is_federated:
        return DIRECTORY
    if provider.is_relayed:
        return "identity_provider"
    return None


def _refusal(provider: ProviderAccount) -> NotAdmitted | None:
    if not provider.email:
        return NotAdmitted.NO_ADDRESS
    names = (provider.last_name, provider.first_name)
    if not all(1 <= len(name) <= NAME_MAX_LENGTH for name in names):
        return NotAdmitted.NAME_NOT_STORABLE
    return None


def _identity(provider: ProviderAccount) -> dict[str, str]:
    return {
        "last_name": provider.last_name,
        "first_name": provider.first_name,
        "email": provider.email,
    }


def admit(
    session: Session, provider: ProviderAccount, at: datetime
) -> tuple[UserAccount, Admission] | NotAdmitted:
    """Give the account of a person the provider holds: created, attached, or found as it was.

    Created without any role, or attached by its address for a person of the directory, the
    platform its author, and inscribed under the correlation of the request or of the task (#703).
    """
    origin = origin_of(provider)
    if origin is None:
        return NotAdmitted.LOCAL_ACCOUNT
    if not provider.is_enabled:
        return NotAdmitted.DISABLED
    refusal = _refusal(provider)
    if refusal is not None:
        return refusal
    new = NewAccount(
        provider.last_name, provider.first_name, provider.email, provider.subject, origin
    )
    account, inserted = add_account_if_absent(session, new, Stamp(None, at))
    if account is None:
        return _attach(session, provider, at) if origin == DIRECTORY else NotAdmitted.ADDRESS_TAKEN
    # A concurrent first request of the same person created it: that one inscribed it.
    if inserted:
        inscribe(session, "user_create", account, Act(None, at), {"origin": origin})
    return account, "created" if inserted else "unchanged"


def admit_all(session: Session, people: Sequence[ProviderAccount], at: datetime) -> set[str]:
    """Create by one write the accounts of the persons the provider holds that Waterfall has not.

    As ``admit`` each, by one insertion and one inscription of all the accounts, not one round
    trip of the database each: the reading holds the lock of the rule for all its writes
    (WF-ARC-0090), and a directory of five hundred persons met for the first time would hold it as
    long as the round trips take. A person Waterfall has no account for, admitted, whose address
    no account holds, is created; give the subjects of those created. The others — an account
    found, a person refused or whose address is held — are left to ``follow``, which finds the
    account again, attaches it or refuses it.
    """
    admissible: dict[str, ProviderAccount] = {}
    for person in people:
        if origin_of(person) is not None and person.is_enabled and _refusal(person) is None:
            # A subject twice: the first is created, as one by one, and ``follow`` updates it.
            admissible.setdefault(person.subject, person)
    if not admissible:
        return set()
    known = session.scalars(
        select(UserAccount.idp_subject).where(UserAccount.idp_subject.in_(list(admissible)))
    )
    for subject in known:
        del admissible[subject]
    news = [
        NewAccount(person.last_name, person.first_name, person.email, person.subject, origin)
        for person in admissible.values()
        if (origin := origin_of(person)) is not None
    ]
    created = add_accounts_if_absent(session, news, Stamp(None, at))
    record_all(
        session,
        [
            Inscription(
                "user_create",
                None,
                AuditObject(
                    "user",
                    created[new.idp_subject],
                    display_name(new.first_name, new.last_name, None),
                ),
                at,
                params={"origin": new.origin},
            )
            for new in news
            if new.idp_subject in created
        ],
    )
    return set(created)


def _attach(
    session: Session, provider: ProviderAccount, at: datetime
) -> tuple[UserAccount, Admission] | NotAdmitted:
    """Attach a person of the directory to the account that holds her address (#707).

    The account takes her subject, her names and her address, and comes from the directory from
    now on; it keeps its roles and its state. A concurrent attachment of hers is found as it is.
    """
    holder = address_holder(session, provider.email)
    if holder is None:
        return NotAdmitted.ADDRESS_TAKEN
    account = lock_account(session, holder)
    if account.idp_subject == provider.subject:
        return account, "unchanged"
    identity = _identity(provider)
    fields = [name for name in IDENTITY_FIELDS if identity[name] != getattr(account, name)]
    values = {**identity, "idp_subject": provider.subject, "origin": DIRECTORY}
    account = change_columns(session, holder, values, account.lock_version, Stamp(None, at))
    params: dict[str, AuditValue] = {"fields": fields, "attached": True}
    inscribe(session, "user_update", account, Act(None, at), params)
    return account, "updated"


@dataclass(frozen=True, slots=True)
class NotFollowed:
    """Why the reading left a person as it was, and her account, ``None`` if she has none.

    ``holder``, for a person without an account whose address another account bears, is that
    account, ``None`` if none bears it any more once refused.
    """

    reason: NotAdmitted
    user_id: UUID | None
    holder: UUID | None = None


def follow(session: Session, provider: ProviderAccount, at: datetime) -> Followed | NotFollowed:
    """Bring Waterfall to what the provider holds of a person (WF-ADM-0070).

    Her account is created or attached if she has none; else its name, its first name and its
    address follow the provider's, refused if another account holds the address — unless it is
    local: Waterfall's identity is then the provider's to take back, if it holds another (#919),
    unless the provider holds it of its directory — then it is never written there, but logged.
    A person the provider holds disabled is neither created nor followed: she is not held, and her
    account is deactivated as if she were gone (#3986); ``enabled`` is never read of a local
    account, which Waterfall deactivates itself (WF-ADM-0070).
    A person refused for her address another account bears is told with that account (#920).
    An account is locked only to be written, then read again under the lock: the reading holds no
    row it leaves as it was.
    """
    found = find_account_of_subject(session, provider.subject)
    if found is None:
        admitted = admit(session, provider, at)
        if isinstance(admitted, NotAdmitted):
            taken = admitted == NotAdmitted.ADDRESS_TAKEN
            return NotFollowed(
                admitted, None, address_holder(session, provider.email) if taken else None
            )
        return admitted[1]
    if found.origin == TECHNICAL:
        return "unchanged"
    if found.origin != LOCAL:
        return _follow_account(session, found, provider, at)
    if provider.is_federated:
        # Waterfall's own, which the provider holds of a directory: never given back there.
        logger.warning(
            "identity_sync.local_account_federated",
            user_id=str(found.id),
            subject=found.idp_subject,
        )
        return "unchanged"
    return "restored" if _held_otherwise(found, provider) else "unchanged"


def _follow_account(
    session: Session, found: UserAccount, provider: ProviderAccount, at: datetime
) -> Followed | NotFollowed:
    """Bring an account of the directory or of a provider to what the provider holds of it."""
    changed = _changes(found, provider)
    if not isinstance(changed, dict):
        return _not_followed(changed, found.id)
    account = lock_account(session, found.id)
    changed = _changes(account, provider)
    if not isinstance(changed, dict):
        return _not_followed(changed, found.id)
    stamp = Stamp(None, at)
    try:
        with unique_address(session, provider.email):
            account = change_columns(session, account.id, changed, account.lock_version, stamp)
    except ConflictError:
        return NotFollowed(NotAdmitted.ADDRESS_TAKEN, found.id)
    inscribe(session, "user_update", account, Act(None, at), {"fields": list(changed)})
    return "updated"


def _not_followed(
    outcome: Literal["unchanged"] | NotAdmitted, user_id: UUID
) -> Literal["unchanged"] | NotFollowed:
    return NotFollowed(outcome, user_id) if isinstance(outcome, NotAdmitted) else outcome


def _held_otherwise(account: UserAccount, provider: ProviderAccount) -> bool:
    """Tell whether the provider holds of a local account another identity than Waterfall's.

    The address compared whatever its case, which the provider does not keep; an anonymised
    account is out of the provider, and never given its identity back (WF-ADM-0060).
    """
    if account.anonymized_at is not None:
        return False
    held = (account.last_name, account.first_name, (account.email or "").lower())
    return held != (provider.last_name, provider.first_name, provider.email.lower())


def _changes(
    account: UserAccount, provider: ProviderAccount
) -> dict[str, str] | Literal["unchanged"] | NotAdmitted:
    """Give what of the identity of an account would follow the provider's, if anything.

    Waterfall's own (#919), technical (WF-ADM-0210), anonymised for good (WF-ADM-0060), or attached
    meanwhile to another subject: the reading changes none. One the provider holds disabled is not
    held: it is not followed, and its deactivation is ``deactivate_unheld``'s (#3986).
    """
    if (
        account.origin in NOT_FOLLOWED
        or account.anonymized_at is not None
        or account.idp_subject != provider.subject
    ):
        return "unchanged"
    if not provider.is_enabled:
        return NotAdmitted.DISABLED
    refusal = _refusal(provider)
    if refusal is not None:
        return refusal
    identity = _identity(provider)
    changed = {
        name: identity[name] for name in IDENTITY_FIELDS if identity[name] != getattr(account, name)
    }
    return changed or "unchanged"


@dataclass(frozen=True, slots=True)
class HeldAccount:
    """An account of Waterfall the provider holds by a subject."""

    user_id: UUID
    subject: str


def known_subjects(session: Session) -> frozenset[str]:
    """Give the subjects of every account Waterfall holds, whatever its origin or state."""
    return frozenset(session.scalars(select(UserAccount.idp_subject)))


def holds_directory_accounts(session: Session) -> bool:
    """Tell whether an active account comes from a directory: which one, Waterfall does not know."""
    held = exists().where(UserAccount.origin == DIRECTORY, UserAccount.state == "active")
    return bool(session.scalar(select(held)))


def unheld_accounts(session: Session, held: Collection[str]) -> list[HeldAccount]:
    """Give the active accounts of the directory or of a provider whose subject is not held.

    A technical account is none of them: the list of the persons the provider holds, which ``held``
    comes of, never names it (WF-ADM-0210).

    ``held`` leaves out the subjects the provider holds disabled (#3986): their accounts are as the
    provider no longer held them, deactivated, and never reactivated by a reading.
    """
    rows = session.execute(
        select(UserAccount.id, UserAccount.idp_subject).where(
            UserAccount.origin.not_in(NOT_FOLLOWED), UserAccount.state == "active"
        )
    )
    kept = frozenset(held)
    return [HeldAccount(*row) for row in rows if row[1] not in kept]


def deactivate_unheld(session: Session, held: HeldAccount, at: datetime) -> bool:
    """Deactivate an account the provider no longer holds, by the platform; ``False`` if it is not.

    Locked, then read under the lock: one local, technical, deactivated or attached to another
    subject meanwhile is left as it is. Whether the installation keeps an administrator is the
    guard's its caller runs it under.
    """
    account = lock_account(session, held.user_id)
    if (
        account.origin in NOT_FOLLOWED
        or account.state == DEACTIVATED
        or account.idp_subject != held.subject
    ):
        return False
    user_id = held.user_id
    stamp = Stamp(None, at)
    account = change_columns(session, user_id, {"state": DEACTIVATED}, account.lock_version, stamp)
    inscribe(session, "user_deactivate", account, Act(None, at), {})
    return True


def deactivate_all_unheld(session: Session, held: Sequence[HeldAccount], at: datetime) -> int:
    """Deactivate the accounts the provider no longer holds, by the platform, all at once.

    As ``deactivate_unheld`` each, but by one lock, one write and one inscription of all the
    accounts, not four round trips of the database each: the reading holds the lock of the rule
    for all its writes (WF-ARC-0090), and a directory of five hundred persons emptied would hold
    it for as long as the round trips take. The caller runs them under the guard only for the
    accounts the rule is about. Give how many were deactivated.

    An account missing from the table is ignored in silence, where ``lock_account`` answers 404:
    unreachable from the worker, whose accounts are anonymised, never deleted, and whose list is
    read under the lock of the rule.
    """
    if not held:
        return 0
    wanted = {account.user_id: account.subject for account in held}
    rows = session.execute(
        select(
            UserAccount.id,
            UserAccount.idp_subject,
            UserAccount.origin,
            UserAccount.state,
            UserAccount.first_name,
            UserAccount.last_name,
            UserAccount.label,
        )
        .where(UserAccount.id.in_(wanted))
        .order_by(UserAccount.id)
        .with_for_update()
    )
    moving = {
        row.id: row
        for row in rows
        if row.origin not in NOT_FOLLOWED
        and row.state != DEACTIVATED
        and row.idp_subject == wanted[row.id]
    }
    session.execute(
        update(UserAccount)
        .where(UserAccount.id.in_(list(moving)))
        .values(
            state=DEACTIVATED,
            lock_version=UserAccount.lock_version + 1,
            updated_at=at,
            updated_by=None,
        )
    )
    # Inscribed in the order the accounts were given, as one by one.
    record_all(
        session,
        [
            Inscription(
                "user_deactivate",
                None,
                AuditObject(
                    "user",
                    account.user_id,
                    display_name(
                        moving[account.user_id].first_name,
                        moving[account.user_id].last_name,
                        moving[account.user_id].label,
                    ),
                ),
                at,
            )
            for account in held
            if account.user_id in moving
        ],
    )
    return len(moving)


def identity_to_restore(session: Session, subject: str) -> LocalIdentity | None:
    """Read the identity Waterfall holds of a local account, for the provider to take it back.

    ``None`` if no local account bears the subject, or if it is anonymised: it is out of the
    provider, which is never given its identity back (WF-ADM-0060, #919). Asked only of a subject
    the reading found local in the provider too: one the provider holds of a directory is never
    given back (``follow``).
    """
    account = find_account_of_subject(session, subject)
    if account is None or account.origin != LOCAL or account.anonymized_at is not None:
        return None
    return LocalIdentity(account.last_name or "", account.first_name or "", account.email or "")


@dataclass(frozen=True, slots=True)
class SkippedAccount:
    """An account of Waterfall the reading left as it was: its identifier alone (#920)."""

    user_id: UUID
    code: str


@dataclass(frozen=True, slots=True)
class SkippedPerson:
    """A person of the provider the reading gave no account, as the provider holds her (#918)."""

    subject: str
    last_name: str
    first_name: str
    # ``None`` if the provider holds no address of hers.
    email: str | None
    code: str


@dataclass(frozen=True, slots=True)
class SkippedAddressHeld:
    """A person of the provider given no account, her address borne by an account of Waterfall.

    Her subject, and that account by its identifier alone, ``None`` if none bore the address any
    more: the address is that account's, and is no more copied than its names (#920).
    """

    subject: str
    user_id: UUID | None
    code: str


type Skipped = SkippedAccount | SkippedPerson | SkippedAddressHeld


@dataclass(frozen=True, slots=True)
class SyncReport:
    """What a reading of the accounts did, as its report says it (``IdentitySyncReport``)."""

    task_id: UUID
    finished_at: datetime
    created: int
    updated: int
    deactivated: int
    # The local accounts whose identity the provider is given back (#919): given back, or to be —
    # it follows the commit; one that fails is logged, and the next reading counts it again.
    restored: int
    # What the reading left as it was, and the code of why.
    skipped: list[Skipped]
    # The addresses of the local accounts the reading removes from the provider (#811): removed,
    # or to be removed — the removal follows the commit; one that fails is logged, and the next
    # reading names the address again.
    removed: list[str]


def _kept(skipped: Skipped) -> dict[str, str | None]:
    if isinstance(skipped, SkippedAccount):
        return {"kind": "account", "user_id": str(skipped.user_id), "code": skipped.code}
    if isinstance(skipped, SkippedAddressHeld):
        user_id = None if skipped.user_id is None else str(skipped.user_id)
        return {
            "kind": "person",
            "subject": skipped.subject,
            "user_id": user_id,
            "last_name": None,
            "first_name": None,
            "email": None,
            "code": skipped.code,
        }
    return {
        "kind": "person",
        "subject": skipped.subject,
        "last_name": skipped.last_name,
        "first_name": skipped.first_name,
        "email": skipped.email,
        "code": skipped.code,
    }


def _read(kept: dict[str, str | None]) -> Skipped:
    """Read an entry kept in the form ``_kept`` writes, the only one a report holds (``0016``)."""
    code = str(kept["code"])
    if kept["kind"] == "account":
        return SkippedAccount(UUID(str(kept["user_id"])), code)
    if "user_id" in kept:
        user_id = kept["user_id"]
        return SkippedAddressHeld(
            str(kept["subject"]), None if user_id is None else UUID(user_id), code
        )
    return SkippedPerson(
        str(kept["subject"]), str(kept["last_name"]), str(kept["first_name"]), kept["email"], code
    )


def record_report(session: Session, report: SyncReport) -> None:
    """Keep the report of a reading of the accounts."""
    session.execute(
        insert(IdentitySyncReport).values(
            task_id=report.task_id,
            finished_at=report.finished_at,
            created=report.created,
            updated=report.updated,
            deactivated=report.deactivated,
            restored=report.restored,
            skipped=[_kept(each) for each in report.skipped],
            removed=report.removed,
        )
    )


def latest_report(session: Session) -> SyncReport | None:
    """Read the report of the latest reading of the accounts, or ``None`` if none has ended.

    Two readings that ended at the same instant are told apart by their task, so that the choice
    is the same each time it is made.
    """
    row = session.scalars(
        select(IdentitySyncReport)
        .order_by(desc(IdentitySyncReport.finished_at), desc(IdentitySyncReport.task_id))
        .limit(1)
    ).first()
    if row is None:
        return None
    return SyncReport(
        row.task_id,
        row.finished_at,
        row.created,
        row.updated,
        row.deactivated,
        row.restored,
        [_read(each) for each in row.skipped],
        row.removed,
    )


def forget_reported_persons(session: Session) -> None:
    """Withdraw from every report what names a person: those left, and the addresses removed.

    For a copy of the production anonymised (US-2960): a person the provider held and a reading
    left is kept with her names and her address (#918), and a local account removed by its address
    (#811). Their entries go; an account of Waterfall, named by its identifier alone, and a person
    whose address an account bore, by her subject alone, stay (#920), and so do the counts.
    """
    reports = session.execute(
        select(IdentitySyncReport.task_id, IdentitySyncReport.skipped).with_for_update()
    ).all()
    for task_id, skipped in reports:
        unnamed = [each for each in skipped if each.get("last_name") is None]
        session.execute(
            update(IdentitySyncReport)
            .where(IdentitySyncReport.task_id == task_id)
            .values(skipped=unnamed, removed=[])
        )
