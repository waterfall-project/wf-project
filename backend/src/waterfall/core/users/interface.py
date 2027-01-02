# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the accounts offer to the other modules and to the API.

The label of an account; the author of a row, named as it is shown, and sorted so (``author_order``,
#936); which accounts are active;
the account the identity provider knows by a subject, as the account itself reads it; the account
of a person the provider knows and Waterfall not yet, created without any role or attached by her
address (WF-ADM-0180, #707), and the reading of the accounts of the provider and its report
(``provider``, WF-ADM-0070); a technical account attached among those the provider declares, and
those not attached yet (``technical``, WF-ADM-0210); an
account read, and the table of the accounts, filtered, sorted and read by pages, with the commands
each one carries and the condition the deactivation of the last administrator lacks (WF-ADM-0050,
WF-IHM-0090); a local account created, and the identity of an account changed (``identity``); an
account deactivated or reactivated, and an account locked at the version read for a write of the
roles it holds, which notes the change (``states``); a deactivated account anonymised, for good
(``states``, WF-ADM-0060), and anonymised again after a restoration that named it again (#988);
every account of a copy of the production anonymised at once, before it is opened, its
administrators but kept active under an identity that designates nobody (US-2960);
the moment its sessions were last closed — by its holder, or by its
deactivation —, which refuses a token whose sign-in comes before it (#668, #835), and the one it
last withdrew its agreement from a client at, which refuses the tokens lent to that client before
it (``client_closures``, US-5280); how many accounts
are active (US-4420); the moment it first signed in, and the active accounts of persons, signed in
or not, among which the administrators are counted (WF-ADM-0120, US-3550); the active
accounts found by their displayed name (US-3590); what its holder sets alone, its preferences
and its avatar
(``personal``, WF-ADM-0040, WF-ADM-0080); the schedule of the readings of the accounts, read and
written whole, when a reading is due, and kept through a restoration (``sync_schedule``,
WF-ADM-0070, US-3040, WF-ADM-0160); and the administrator the bootstrap created (WF-EXP-0020). An
anonymised account has no name nor address: what names it is ``None``, which the front shows as
the neutral label of its catalogue. A technical one is named by its label (``naming``).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select

from waterfall.core.resource_settings.interface import node_labels
from waterfall.core.users.accounts import (
    NewTechnicalAccount,
    Stamp,
    address_holder,
    address_taken,
    change_columns,
    find_account,
    find_account_of_subject,
    find_active_accounts,
    find_active_persons,
    find_local_account_of_platform_at,
    lock_account_at,
    note_first_sign_in,
    note_sessions_closed,
)
from waterfall.core.users.client_closures import note_client_closed, read_client_closure
from waterfall.core.users.commands import (
    LAST_ADMINISTRATOR_CONDITION,
    AccountState,
    CommandAvailability,
    account_commands,
)
from waterfall.core.users.identity import (
    LOCAL,
    Identity,
    IdentityChange,
    attachment_faults,
    change,
    changed_identity,
    create_local,
    identity_faults,
    inscribed_actor,
    inscribed_names,
    is_address,
    planned_change,
    refuse,
)
from waterfall.core.users.listing import (
    AccountColumn,
    AccountExpression,
    AccountFilters,
    AccountSort,
    NodeCriterion,
    NodeKey,
    Page,
    author_order,
    find_accounts,
)
from waterfall.core.users.naming import display_name, shown_name, sorted_name, sorting_name
from waterfall.core.users.password_link import (
    inscribe_link,
    lock_link_holder,
    no_judge,
    not_local,
    unknown_to_identity_provider,
)
from waterfall.core.users.personal import (
    Avatar,
    ServedAvatar,
    change_preferences,
    kept_avatar,
    language_faults,
    put_avatar,
    read_avatar,
    read_avatar_version,
    shown_preferences,
    withdraw_avatar,
)
from waterfall.core.users.provider import (
    NAME_MAX_LENGTH,
    Admission,
    Followed,
    HeldAccount,
    NotAdmitted,
    NotFollowed,
    Skipped,
    SkippedAccount,
    SkippedAddressHeld,
    SkippedPerson,
    SyncReport,
    admit,
    admit_all,
    deactivate_all_unheld,
    deactivate_unheld,
    follow,
    holds_directory_accounts,
    identity_to_restore,
    known_subjects,
    latest_report,
    origin_of,
    record_report,
    unheld_accounts,
)
from waterfall.core.users.states import (
    ACTIVE,
    CopyAnonymized,
    KeptAdministrator,
    anonymize,
    anonymize_again,
    anonymize_every_account,
    check_anonymization,
    set_state,
)
from waterfall.core.users.sync_schedule import (
    SyncSchedule,
    SyncScheduleView,
    SyncScheduleWriting,
    judged_sync_schedule,
    keep_sync_schedule,
    read_sync_schedule,
    sync_is_due,
    write_back_sync_schedule,
    write_sync_schedule,
)
from waterfall.core.users.tables import TECHNICAL, UserAccount
from waterfall.core.users.technical import add, attach, unattached
from waterfall.platform.database import contains
from waterfall.platform.errors import NOT_FOUND, ConflictError, NotFoundError

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act
    from waterfall.platform.keycloak_admin import ProviderAccount, ServiceAccount

__all__ = [
    "LAST_ADMINISTRATOR_CONDITION",
    "NAME_MAX_LENGTH",
    "TECHNICAL",
    "Account",
    "AccountColumn",
    "AccountExpression",
    "AccountFilters",
    "AccountLabel",
    "AccountPage",
    "AccountSort",
    "AccountState",
    "Admission",
    "Admitted",
    "AttachedAccount",
    "Author",
    "Avatar",
    "CommandAvailability",
    "CopyAnonymized",
    "Followed",
    "FoundAccount",
    "HeldAccount",
    "Identity",
    "IdentityChange",
    "KeptAdministrator",
    "NewTechnicalAccount",
    "NodeCriterion",
    "NodeKey",
    "NotAdmitted",
    "NotFollowed",
    "Page",
    "ServedAvatar",
    "Skipped",
    "SkippedAccount",
    "SkippedAddressHeld",
    "SkippedPerson",
    "SyncReport",
    "SyncSchedule",
    "SyncScheduleView",
    "SyncScheduleWriting",
    "account_commands",
    "active_accounts",
    "active_accounts_in_nodes",
    "active_persons",
    "add_account_of_provider",
    "address_holder",
    "address_taken",
    "admit_all",
    "anonymize_account",
    "anonymize_again",
    "anonymize_every_account",
    "attach_technical_account",
    "attachment_faults",
    "author_order",
    "change_account",
    "change_preferences",
    "changes_local_address",
    "check_account_anonymization",
    "check_account_change",
    "count_active_accounts",
    "create_local_account",
    "deactivate_all_unheld",
    "deactivate_unheld",
    "follow",
    "holds_directory_accounts",
    "identity_faults",
    "identity_to_restore",
    "inscribe_password_link",
    "inscribed_actor",
    "inscribed_names",
    "is_address",
    "judged_sync_schedule",
    "keep_sync_schedule",
    "kept_avatar",
    "known_subjects",
    "language_faults",
    "latest_report",
    "list_accounts",
    "load_technical_account",
    "lock_account_for_change",
    "no_judge",
    "note_account_change",
    "note_client_closed",
    "note_first_sign_in",
    "note_sessions_closed",
    "origin_of",
    "password_link_holder",
    "password_link_not_local",
    "password_link_unknown_to_identity_provider",
    "put_avatar",
    "read_account",
    "read_account_label",
    "read_account_labels",
    "read_account_of_subject",
    "read_author",
    "read_authors",
    "read_avatar",
    "read_avatar_version",
    "read_client_closure",
    "read_installation_administrator",
    "read_sync_schedule",
    "record_report",
    "refuse",
    "require_active_account",
    "search_active_accounts",
    "set_account_activation",
    "shown_preferences",
    "sync_is_due",
    "unattached_technical_accounts",
    "unheld_accounts",
    "withdraw_avatar",
    "write_back_sync_schedule",
    "write_sync_schedule",
]


@dataclass(frozen=True, slots=True)
class AccountLabel:
    """What another module needs to show an account: who it is, and whether it may sign in.

    The names and the address of an anonymised account are ``None``; so are those of a technical
    one, which ``label`` names (WF-ADM-0210).
    """

    user_id: UUID
    last_name: str | None
    first_name: str | None
    email: str | None
    is_active: bool
    has_avatar: bool
    avatar_version: int
    label: str | None = None

    @property
    def display_name(self) -> str | None:
        """The name it is shown by (``naming``), ``None`` for an anonymised account."""
        return display_name(self.first_name, self.last_name, self.label)

    @property
    def sorting_name(self) -> str | None:
        """What stands for its last name in a sort: the label of a technical account."""
        return sorting_name(self.last_name, self.label)


@dataclass(frozen=True, slots=True)
class Author:
    """The account that wrote a row, named as it is shown; the platform is no author (``None``).

    An anonymised account is named by no name (``None``), and has no avatar; the version of its
    avatar stays (WF-ADM-0060, WF-ADM-0080).
    """

    user_id: UUID
    display_name: str | None
    has_avatar: bool
    avatar_version: int


@dataclass(frozen=True, slots=True)
class AttachedAccount:
    """An active account and the node of the organisation it is attached to (WF-ADM-0030)."""

    user_id: UUID
    display_name: str | None
    org_node_id: UUID


@dataclass(frozen=True, slots=True)
class FoundAccount:
    """An active account a search found: its identifier and its displayed name, nothing else."""

    user_id: UUID
    display_name: str


@dataclass(frozen=True, slots=True)
class Account:
    """An account as it is read, by the person who holds it (``getMe``) or in the table."""

    user_id: UUID
    subject: str
    last_name: str | None
    first_name: str | None
    email: str | None
    anonymized_at: datetime | None
    is_active: bool
    origin: str
    display_preferences: Mapping[str, Any]
    has_avatar: bool
    avatar_version: int
    created_at: datetime
    created_by: Author | None
    updated_at: datetime
    updated_by: Author | None
    lock_version: int
    # When its sessions were last closed, ``None`` until they first are (#668, #835).
    sessions_closed_at: datetime | None
    # When it first signed in, ``None`` until its first authenticated request (US-3550).
    first_signed_in_at: datetime | None
    # The node of the organisation it is attached to, and its label, active or deactivated
    # (WF-ADM-0030, WF-REF-0150); the attachment gives no right.
    org_node_id: UUID | None = None
    org_node_label: str | None = None
    # What names a technical account, ``None`` for any other (WF-ADM-0210).
    label: str | None = None

    @property
    def display_name(self) -> str | None:
        """The name it is shown by (``naming``), ``None`` for an anonymised account."""
        return display_name(self.first_name, self.last_name, self.label)


def read_account_label(session: Session, user_id: UUID) -> AccountLabel | None:
    """Read the label of an account, or ``None`` if there is none."""
    account = find_account(session, user_id)
    return None if account is None else _label(account)


def require_active_account(session: Session, user_id: UUID) -> None:
    """Refuse an account that is absent or deactivated, as a reading refuses it (404).

    The account of a requester is judged as it stands now: one deactivated since its request, or
    that no longer exists, finds the thing it asked for absent (WF-ADM-0110-A).
    """
    account = read_account_label(session, user_id)
    if account is None or not account.is_active:
        raise NotFoundError(NOT_FOUND)


def read_account_labels(session: Session, user_ids: Collection[UUID]) -> dict[UUID, AccountLabel]:
    """Read the labels of the accounts given in one request, deactivated and anonymised included.

    An identifier no account bears is left out. One statement on the columns of the label, where
    ``list_accounts`` would count the table and read the authors and the nodes besides (#2167).
    """
    if not user_ids:
        return {}
    found = session.execute(
        select(
            UserAccount.id,
            UserAccount.last_name,
            UserAccount.first_name,
            UserAccount.email,
            UserAccount.state,
            UserAccount.avatar_media_type,
            UserAccount.avatar_version,
            UserAccount.label,
        ).where(UserAccount.id.in_(set(user_ids)))
    )
    return {
        user_id: AccountLabel(
            user_id,
            last_name,
            first_name,
            email,
            state == "active",
            media_type is not None,
            version,
            label,
        )
        for user_id, last_name, first_name, email, state, media_type, version, label in found
    }


def _label(account: UserAccount) -> AccountLabel:
    return AccountLabel(
        user_id=account.id,
        last_name=account.last_name,
        first_name=account.first_name,
        email=account.email,
        is_active=account.state == "active",
        has_avatar=account.avatar_media_type is not None,
        avatar_version=account.avatar_version,
        label=account.label,
    )


def _author(user_id: UUID, name: str | None, media_type: str | None, version: int) -> Author:
    # The type of the image says whether there is one, without reading it (``_accounts``).
    return Author(
        user_id,
        name,
        has_avatar=media_type is not None,
        avatar_version=version,
    )


def read_author(session: Session, user_id: UUID | None) -> Author | None:
    """Name the author of a row, an account; ``None`` for the platform."""
    if user_id is None:
        return None
    author = session.get_one(UserAccount, user_id)
    return _author(
        user_id,
        display_name(author.first_name, author.last_name, author.label),
        author.avatar_media_type,
        author.avatar_version,
    )


def read_authors(session: Session, user_ids: Collection[UUID]) -> dict[UUID, Author]:
    """Name the accounts given as they are shown today, deactivated ones included.

    An identifier no account bears is left out.
    """
    if not user_ids:
        return {}
    named = (
        UserAccount.id,
        UserAccount.first_name,
        UserAccount.last_name,
        UserAccount.label,
        UserAccount.avatar_media_type,
        UserAccount.avatar_version,
    )
    found = session.execute(select(*named).where(UserAccount.id.in_(user_ids)))
    return {
        user_id: _author(user_id, display_name(first_name, last_name, label), media_type, version)
        for user_id, first_name, last_name, label, media_type, version in found
    }


def read_installation_administrator(session: Session, installed_at: datetime) -> Account | None:
    """Read the administrator the bootstrap created at ``installed_at``, or ``None`` before it did.

    The administrator is the account created in the installation's own instant (WF-EXP-0020): the
    platform creates other local accounts for the witness, at the instants of its chronology.
    """
    account = find_local_account_of_platform_at(session, installed_at)
    return None if account is None else _account(session, account)


def active_accounts(session: Session, user_ids: Collection[UUID]) -> frozenset[UUID]:
    """Keep, of the accounts given, those that are active."""
    return frozenset(find_active_accounts(session, user_ids)) if user_ids else frozenset()


def count_active_accounts(session: Session) -> int:
    """Give the number of the active accounts, for the business metrics (US-4420)."""
    active = select(func.count()).select_from(UserAccount).where(UserAccount.state == ACTIVE)
    return session.scalar(active) or 0


def active_persons(
    session: Session, user_ids: Collection[UUID], *, signed_in_only: bool = True
) -> frozenset[UUID]:
    """Keep, of the accounts given, those of persons that are active (WF-ADM-0120).

    A technical account, which designates nobody, is left out (WF-ADM-0210). So is, unless
    ``signed_in_only`` is false, an account that never signed in — a successor given the
    administration, the administrator of the bootstrap before its first request (US-3550).
    """
    if not user_ids:
        return frozenset()
    return frozenset(find_active_persons(session, user_ids, signed_in_only=signed_in_only))


def active_accounts_in_nodes(
    session: Session, node_ids: Collection[UUID]
) -> tuple[AttachedAccount, ...]:
    """Give the active accounts attached to one of the nodes given, by name then identifier.

    Attached to the node itself, not to one of its descendants: a service is the node a role is
    under (WF-PRJ-0070). An account attached to none is left out, as a technical one always is.
    """
    if not node_ids:
        return ()
    rows = session.execute(
        select(
            UserAccount.id, UserAccount.first_name, UserAccount.last_name, UserAccount.org_node_id
        )
        .where(UserAccount.org_node_id.in_(set(node_ids)), UserAccount.state == "active")
        .order_by(UserAccount.last_name, UserAccount.first_name, UserAccount.id)
    )
    return tuple(
        AttachedAccount(user_id, display_name(first_name, last_name, None), node_id)
        for user_id, first_name, last_name, node_id in rows
        if node_id is not None
    )


def search_active_accounts(
    session: Session, search: str, *, excluding: Collection[UUID], limit: int
) -> tuple[FoundAccount, ...]:
    """Find the active accounts whose displayed name holds the text, ``limit`` of them at most.

    The displayed name is the first name then the name, or the label of a technical account
    (``shown_name``), compared whatever the case and the accents as every search of the accounts is.
    An account that is deactivated, hence one that is anonymised, is never found, nor is one of
    those ``excluding``. Sorted by name then first name, as the table of the accounts is (US-3590),
    a label standing for the name; asking one more than needed says whether others match.
    """
    shown = shown_name()
    found = session.execute(
        select(UserAccount.id, shown)
        .where(
            UserAccount.state == "active",
            UserAccount.anonymized_at.is_(None),
            UserAccount.id.not_in(set(excluding)),
            contains(shown, search),
        )
        .order_by(sorted_name(), UserAccount.first_name, UserAccount.id)
        .limit(limit)
    )
    return tuple(FoundAccount(user_id, name) for user_id, name in found if name is not None)


def read_account_of_subject(session: Session, subject: str) -> Account | None:
    """Read the account the identity provider knows by ``subject``, or ``None`` if there is none."""
    account = find_account_of_subject(session, subject)
    return None if account is None else _account(session, account)


@dataclass(frozen=True, slots=True)
class Admitted:
    """The account of a person the provider holds, and what her admission did of it (#2243).

    ``created``; ``updated``, attached by her address (#707); ``unchanged``, found as a concurrent
    admission of hers left it.
    """

    account: Account
    followed: Admission


def add_account_of_provider(
    session: Session, provider: ProviderAccount, at: datetime
) -> Admitted | NotAdmitted:
    """Give the account of a person the provider holds and Waterfall not yet (``provider``).

    Created without any role, or attached by her address if she comes from the directory, the
    platform its author, and inscribed in the journal of audit (#703, #707), with what the
    admission did of it. When the provider does not admit the person (``origin_of``), when she
    lacks a name or an address, or when her address is held by another account and she comes from
    an external provider, nothing is written, and why is said.
    """
    admitted = admit(session, provider, at)
    if isinstance(admitted, NotAdmitted):
        return admitted
    account, followed = admitted
    return Admitted(_account(session, account), followed)


def unattached_technical_accounts(
    session: Session, declared: Sequence[ServiceAccount]
) -> list[ServiceAccount]:
    """Keep, of the technical accounts the provider declares, those not attached (``technical``)."""
    return unattached(session, declared)


def attach_technical_account(
    session: Session, client_id: str, label: str, declared: Sequence[ServiceAccount], act: Act
) -> Account:
    """Attach the technical account of a client, active and without a role, and inscribe it.

    ``declared`` is what the provider declares, asked out of any transaction (#669). Refused at a
    client it does not declare or a label in fault (422), then at an account attached already or a
    label another technical account bears (409), nothing written (WF-ADM-0210).
    """
    return _account(session, attach(session, client_id, label, declared, act))


def load_technical_account(session: Session, new: NewTechnicalAccount, act: Act) -> Account:
    """Write the technical account the witness imposes, which no provider holds, and inscribe it.

    Under its identifier, for the witness alone: the service attaches the accounts the provider
    declares (``attach_technical_account``).
    """
    return _account(session, add(session, new, act))


def create_local_account(
    session: Session,
    identity: Identity,
    subject: str,
    act: Act,
    account_id: UUID | None = None,
) -> Account:
    """Create the local account the provider holds under ``subject``, and inscribe it.

    Refused if a field is in fault (422), or if another account holds the address (409).
    ``account_id`` is the identifier the witness imposes, for an account no provider holds.
    """
    return _account(session, create_local(session, identity, subject, act, account_id))


def change_account(
    session: Session, user_id: UUID, sent: IdentityChange, lock_version: int, act: Act
) -> Account:
    """Change the identity of an account whose version is the one read (``identity``)."""
    return _account(session, change(session, user_id, sent, lock_version, act))


def changes_local_address(session: Session, user_id: UUID, sent: IdentityChange) -> bool:
    """Tell whether a change gives a local account another address, or refuse it if unknown (404).

    The change that gives the account away: the provider mails the new address the link of a
    forgotten password (US-3560, #3342); the names do not. The address compared as the change
    compares it, by the same function (``changed_identity``): one sent unchanged changes nothing.
    """
    if sent.email is None:
        return False
    account = find_account(session, user_id)
    if account is None:
        raise NotFoundError(NOT_FOUND)
    return account.origin == LOCAL and "email" in changed_identity(account, sent)


def check_account_change(
    session: Session, user_id: UUID, sent: IdentityChange, lock_version: int
) -> tuple[Account, Mapping[str, str]]:
    """Give an account and what a change would write of its identity, before the provider is told.

    Refused as the change would be (``change_account``), another account holding the new address
    included (409): the caller carries a local account's to the provider out of any transaction,
    then changes it (#669, #810).
    """
    account, changed = planned_change(session, user_id, sent, lock_version)
    holder = address_holder(session, changed["email"]) if "email" in changed else None
    if holder not in {None, user_id}:
        raise address_taken(holder)
    return _account(session, account), changed


def set_account_activation(
    session: Session, user_id: UUID, *, is_active: bool, lock_version: int, act: Act
) -> Account:
    """Activate or deactivate an account whose version is the one read (``states``).

    Refused if unknown (404) or at another version (412). A deactivation that leaves the
    installation no administrator is refused by the guard its caller runs it under (WF-ADM-0120).
    """
    return _account(
        session,
        set_state(session, user_id, is_active=is_active, lock_version=lock_version, act=act),
    )


def check_account_anonymization(session: Session, user_id: UUID, lock_version: int) -> Account:
    """Give the account to anonymise, its origin and subject, before the provider is asked.

    Refused as its anonymisation would be (``anonymize_account``): the caller removes a local
    account from the provider out of any transaction, then anonymises it (#669, WF-ADM-0060).
    """
    return _account(session, check_anonymization(session, user_id, lock_version))


def anonymize_account(session: Session, user_id: UUID, lock_version: int, act: Act) -> Account:
    """Anonymise a deactivated account whose version is the one read, for good (``states``).

    Refused if unknown (404), at another version (412), technical, anonymised already or active
    (409). The journal of audit forgets its name in the same transaction (WF-SEC-0030).
    """
    return _account(session, anonymize(session, user_id, lock_version, act))


def lock_account_for_change(session: Session, user_id: UUID, lock_version: int) -> AccountLabel:
    """Lock an account at the version read, for a write of the roles it holds; or refuse (404, 412).

    Taken under the guard of the last administrator, after its lock: never the reverse.
    """
    return _label(lock_account_at(session, user_id, lock_version))


def note_account_change(session: Session, user_id: UUID, lock_version: int, act: Act) -> None:
    """Note on an account locked at the version read a change of its roles: its version advances.

    With the author and the moment of the change, as for any write of the account.
    """
    change_columns(session, user_id, {}, lock_version, Stamp(act.author, act.at))


@dataclass(frozen=True, slots=True)
class AccountPage:
    """A page of the table of the accounts, and the number of accounts the filters keep."""

    accounts: list[Account]
    total: int


def read_account(session: Session, user_id: UUID) -> Account:
    """Read an account, or refuse (404)."""
    account = find_account(session, user_id)
    if account is None:
        raise NotFoundError(NOT_FOUND)
    return _account(session, account)


def list_accounts(
    session: Session, filters: AccountFilters, sort: AccountSort, page: Page
) -> AccountPage:
    """Read a page of the table of the accounts, and count those the filters keep."""
    rows, total = find_accounts(session, filters, sort, page)
    return AccountPage(_accounts(session, rows), total)


def _authors(session: Session, user_ids: Iterable[UUID | None]) -> dict[UUID, Author]:
    """Name the authors of rows at once; the platform, ``None``, is no author."""
    return read_authors(session, {user_id for user_id in user_ids if user_id is not None})


def _account(session: Session, account: UserAccount) -> Account:
    return _accounts(session, [account])[0]


def _accounts(session: Session, accounts: list[UserAccount]) -> list[Account]:
    authors = _authors(
        session, [user_id for each in accounts for user_id in (each.created_by, each.updated_by)]
    )
    labels = node_labels(
        session, {each.org_node_id for each in accounts if each.org_node_id is not None}
    )
    return [
        Account(
            user_id=account.id,
            subject=account.idp_subject,
            last_name=account.last_name,
            first_name=account.first_name,
            email=account.email,
            anonymized_at=account.anonymized_at,
            is_active=account.state == "active",
            origin=account.origin,
            display_preferences=dict(account.display_preferences),
            # The image and its type are set and removed together (``avatar_with_its_media_type``):
            # the type says whether there is one without reading up to 8 MiB.
            has_avatar=account.avatar_media_type is not None,
            avatar_version=account.avatar_version,
            created_at=account.created_at,
            created_by=None if account.created_by is None else authors[account.created_by],
            updated_at=account.updated_at,
            updated_by=None if account.updated_by is None else authors[account.updated_by],
            lock_version=account.lock_version,
            sessions_closed_at=account.sessions_closed_at,
            first_signed_in_at=account.first_signed_in_at,
            org_node_id=account.org_node_id,
            org_node_label=None if account.org_node_id is None else labels[account.org_node_id],
            label=account.label,
        )
        for account in accounts
    ]


def password_link_holder(session: Session, user_id: UUID, judge: Callable[[], object]) -> Account:
    """Read the account a link to set its password is asked for, or refuse (404, 409).

    Only a local and active account has one (WF-ADM-0140, WF-ADM-0060). ``judge`` refuses, once
    the account is known and before its state, what the caller may not obtain of it (US-3560).
    """
    return _account(session, lock_link_holder(session, user_id, judge))


def password_link_not_local() -> ConflictError:
    """Refuse a link to an account the provider says is not local after all (409)."""
    return not_local()


def password_link_unknown_to_identity_provider() -> ConflictError:
    """Refuse a link to an account the provider says it does not hold (409, US-4380)."""
    return unknown_to_identity_provider()


def inscribe_password_link(
    session: Session, user_id: UUID, act: Act, judge: Callable[[], object]
) -> None:
    """Inscribe that a link was made for an account, refused if it may no longer have one (409).

    Without the token of the link, which never reaches the base (WF-SEC-0030). ``judge`` is run
    again under the lock of the account, before its state: a refusal it raises now is the request's
    (US-3560).
    """
    inscribe_link(session, user_id, act, judge)
