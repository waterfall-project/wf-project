# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The task ``identity_sync``: the accounts of the identity provider read into Waterfall.

The provider is asked first to synchronise each directory it federates, then its accounts are read
by pages (WF-ADM-0070). A directory that gives the provider nobody, while Waterfall holds active
accounts of a directory, stops the reading before it writes anything: the provider says no more of a
directory unreachable, or that refuses its bind, than of an empty one, and holds its persons
disabled meanwhile, whose accounts would all be deactivated (#7541). Each person of the directory or
of an external provider gets an account without any role, or is attached by her address to the
account that holds it if she comes from the directory (#707); the accounts the provider holds follow
its name, first name and address; those it no longer holds are deactivated, each under the guard of
the last administrator, who is kept active and reported (WF-ADM-0120). A local account is never
changed in Waterfall, which is its authority: the provider is given back the identity Waterfall
holds of it, if it holds another (WF-ADM-0050, #919), and whether the provider holds it disabled is
never read. Another account the provider holds disabled — a person her directory deactivated — is
not held: it is deactivated as one gone, and a reading never reactivates an account (#3986). The
local accounts of the provider that Waterfall does not know and that never had a password — left by
a creation Waterfall did not complete (#811) — are removed from the provider, once old enough that
no creation is still under way. Every write of Waterfall is the platform's (WF-DAT-0070), and the
report is kept; it names an account of Waterfall by its identifier alone, a person of the provider
as it holds her — but for one whose address an account bears, named by her subject and that account
(#918, #920). A local account the provider holds of a directory is never given back its identity
there: it is logged.

What the provider is asked comes before the guard is taken: no administrator waits on Keycloak. The
lock of the rule of the last administrator is taken before any row of an account, as the routes
of the administration that change an account take it (``api/users.py``, not those of the caller's
own preferences, avatar and sessions): the reading and such a route never wait each on what the
other holds.
The orphans and the identities to give back are told in the report, and the provider is written
once it is committed, out of any transaction (#669) and with no connection of the database lent
(#977): a reading stopped before writes nothing there,
and the next one, which finds them again, does. Each identity given back is read again first, in a
short transaction of its own that locks nothing: a change of the account committed since is what
the provider gets, and an account anonymised since is left alone (WF-ADM-0060).
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from waterfall.core.access_roles.interface import (
    administrators,
    guard_deactivation,
    lock_administrators,
)
from waterfall.core.users.interface import (
    HeldAccount,
    NotAdmitted,
    NotFollowed,
    Skipped,
    SkippedAccount,
    SkippedAddressHeld,
    SkippedPerson,
    SyncReport,
    admit_all,
    deactivate_all_unheld,
    deactivate_unheld,
    follow,
    holds_directory_accounts,
    identity_to_restore,
    known_subjects,
    record_report,
    unheld_accounts,
)
from waterfall.platform.database import once_committed, utc_now
from waterfall.platform.errors import ConflictError, UnavailableError, UnprocessableError
from waterfall.platform.keycloak import IdentityProviderError, Keycloak
from waterfall.platform.keycloak_admin import KeycloakAdmin, ProviderAccount, RealmAccount
from waterfall.platform.logs import get_logger

if TYPE_CHECKING:
    from sqlalchemy import Connection, Engine

    from waterfall.platform.metrics import WorkerMetrics
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.tasks import Task

# How old a local account of the provider unknown to Waterfall is before it is removed: a creation
# under way has written it in the provider, and not yet in Waterfall.
GRACE = timedelta(hours=1)
# The codes a person left as she was is reported with, by why she has no account.
REPORTED = {
    NotAdmitted.ADDRESS_TAKEN: "ALREADY_EXISTS",
    NotAdmitted.NAME_NOT_STORABLE: "VALIDATION_FAILED",
    NotAdmitted.NO_ADDRESS: "EMAIL_MISSING",
}
LAST_ADMINISTRATOR = "LAST_ADMINISTRATOR"

logger = get_logger(__name__)


class EmptyDirectoryError(IdentityProviderError):
    """A directory gave the provider nobody, while accounts of a directory are active (#7541).

    The task fails as an internal error, whose reference leads to this message in the logs.
    """

    def __init__(self, directories: tuple[str, ...]) -> None:
        """Name the directories, and say what to do of one that is really emptied."""
        named = ", ".join(repr(name) for name in directories)
        super().__init__(
            f"no person read from the directory {named}, while Waterfall holds active accounts of a"
            " directory: the reading is stopped, no account is deactivated. Check that Keycloak"
            " reaches the directory, that its bind is accepted and that its branch holds the"
            " persons. If the directory is really emptied, suspend it or remove it from Keycloak."
            " If another synchronisation of the directory was under way, read the accounts again."
        )


class IdentitySync:
    """Read the accounts of the provider, as the worker runs a task ``identity_sync``."""

    def __init__(
        self, admin: KeycloakAdmin, grace: timedelta = GRACE, metrics: WorkerMetrics | None = None
    ) -> None:
        self.admin = admin
        self.grace = grace
        self.metrics = metrics

    @classmethod
    def of(cls, settings: ServiceSettings, metrics: WorkerMetrics | None = None) -> IdentitySync:
        """Reach the provider the settings name, as the service account of its realm."""
        return cls(KeycloakAdmin(Keycloak(settings), settings), metrics=metrics)

    def __call__(self, session: Session, task: Task) -> dict[str, Any]:
        """Read, follow, deactivate; keep the report, remove the orphans once it is committed.

        The entries of the directories the provider failed to synchronise are counted in the
        metrics of the worker as soon as it says them, whatever the reading becomes (#917): a
        directory that gives nobody stops it only then, before any write (#7541).
        """
        synchronized = self.admin.synchronize_directories()
        if self.metrics is not None:
            self.metrics.directories_failed(synchronized.failed)
        if synchronized.empty and holds_directory_accounts(session):
            raise EmptyDirectoryError(synchronized.empty)
        listed = self.admin.list_accounts()
        known = known_subjects(session)
        people: list[ProviderAccount] = []
        orphans: list[RealmAccount] = []
        for account in listed:
            person = self.person(account, known)
            if isinstance(person, ProviderAccount):
                people.append(person)
            elif person:
                orphans.append(account)
        removable = self.removable(orphans)
        # A person the realm holds disabled — by her directory, through its federation — is not
        # held (#3986): her account is deactivated, as one the realm no longer holds. Read again,
        # one enabled or created since is held still; ``unheld_accounts`` gives no local account,
        # whose ``enabled`` is never read.
        held = {account.subject for account in listed if account.is_enabled}
        unheld = [
            account
            for account in unheld_accounts(session, held)
            if not self.held_still(account.subject)
        ]
        written = write_accounts(session, people, unheld, utc_now())
        counts = written.counts
        report = SyncReport(
            task.task_id,
            utc_now(),
            counts["created"],
            counts["updated"],
            counts["deactivated"],
            counts["restored"],
            written.skipped,
            [account.email for account in removable],
        )
        record_report(session, report)
        bind = session.get_bind()

        def write_provider() -> None:
            self.remove(removable)
            self.restore(bind, written.restorable)

        once_committed(session, write_provider)
        return {
            "created": report.created,
            "updated": report.updated,
            "deactivated": report.deactivated,
        }

    def person(self, account: RealmAccount, known: frozenset[str]) -> ProviderAccount | bool:
        """Describe an account of the realm as a person to follow, or tell a local one unknown.

        ``True`` for a local account Waterfall does not know, ``False`` for one the realm no longer
        holds. Whether an external provider relays an account is asked of one the list does not
        tell the origin of and Waterfall does not know: the origin of a known one is Waterfall's.
        """
        if account.is_federated or account.subject in known:
            return ProviderAccount(
                account.subject,
                account.last_name,
                account.first_name,
                account.email,
                is_federated=account.is_federated,
                is_relayed=False,
                is_enabled=account.is_enabled,
            )
        read = self.admin.read_account(account.subject)
        if read is None:
            return False
        return read if read.is_relayed else True

    def held_still(self, subject: str) -> bool:
        """Tell whether the realm holds an account, enabled, as it is read again."""
        read = self.admin.read_account(subject)
        return read is not None and read.is_enabled

    def removable(self, orphans: list[RealmAccount]) -> list[RealmAccount]:
        """Give the local accounts of the realm unknown to Waterfall, without a password (#811).

        Only those older than the grace: a creation under way is in the provider before Waterfall.
        """
        before = utc_now() - self.grace
        return [
            account
            for account in orphans
            if account.created_at <= before and not self.admin.has_password(account.subject)
        ]

    def remove(self, orphans: list[RealmAccount]) -> None:
        """Remove the orphans from the realm; one the realm does not let go is said in the log.

        The next reading finds it again, and removes it.
        """
        for account in orphans:
            try:
                self.admin.remove_account(account.subject)
            except UnavailableError, IdentityProviderError:
                logger.exception("identity_sync.orphan_not_removed", subject=account.subject)
            else:
                logger.info("identity_sync.orphan_removed", subject=account.subject)

    def restore(self, bind: Engine | Connection, subjects: list[str]) -> None:
        """Give the provider back the identity Waterfall holds of each local account (#919).

        Read again in a short transaction, then written out of any. One the provider does not take
        back — unreachable, refusing a field, or holding its address for another account — is
        said in the log: the next reading finds it again.
        """
        for subject in subjects:
            try:
                with Session(bind) as session, session.begin():
                    identity = identity_to_restore(session, subject)
                if identity is None:
                    continue
                restored = self.admin.change_identity(subject, identity)
            except SQLAlchemyError, UnavailableError, IdentityProviderError, UnprocessableError:
                logger.exception("identity_sync.identity_not_restored", subject=subject)
            else:
                if restored:
                    logger.info("identity_sync.identity_restored", subject=subject)
                else:
                    logger.warning("identity_sync.identity_not_restored", subject=subject)


@dataclass(slots=True)
class Written:
    """What the reading wrote: its counts, what it left as it was, the identities to give back."""

    counts: dict[str, int] = field(
        default_factory=lambda: dict.fromkeys(
            ("created", "updated", "unchanged", "restored", "deactivated"), 0
        )
    )
    skipped: list[Skipped] = field(default_factory=list[Skipped])
    # The subjects of the local accounts whose identity the provider holds otherwise (#919).
    restorable: list[str] = field(default_factory=list[str])


def skipped_of(person: ProviderAccount, not_followed: NotFollowed, code: str) -> Skipped:
    """Name what the reading left: an account of Waterfall by its identifier alone (#920).

    A person whose address an account bears is named by her subject and that account: the address
    is the account's, which the report no more copies than its names.
    """
    if not_followed.user_id is not None:
        return SkippedAccount(not_followed.user_id, code)
    if not_followed.reason == NotAdmitted.ADDRESS_TAKEN:
        return SkippedAddressHeld(person.subject, not_followed.holder, code)
    email = person.email or None
    return SkippedPerson(person.subject, person.last_name, person.first_name, email, code)


def write_accounts(
    session: Session, people: list[ProviderAccount], unheld: list[HeldAccount], at: datetime
) -> Written:
    """Follow the persons, then deactivate the accounts no longer held; tell what was written.

    Under the lock of the rule, taken before any row: the accounts to create are created all at
    once, the deactivation of an administrator runs under the guard of the last one, who is kept
    and reported (WF-ADM-0120), and the others, which take no administration away, are deactivated
    all at once. The journal therefore inscribes the creations first, in a block, and the
    deactivations of the accounts that are not administrators before those of the administrators:
    not the actions in the order the accounts were read.
    """
    lock_administrators(session)
    written = Written()
    # The accounts the provider holds that Waterfall has not are created all at once, then the
    # others followed one by one: the journal inscribes the creations first, in a block.
    created = admit_all(session, people, at)
    written.counts["created"] += len(created)
    for person in people:
        if person.subject in created:
            created.remove(person.subject)
            continue
        followed = follow(session, person, at)
        if isinstance(followed, NotFollowed):
            code = REPORTED.get(followed.reason)
            if code is not None:
                written.skipped.append(skipped_of(person, followed, code))
            reason = followed.reason
            logger.info("identity_sync.not_followed", subject=person.subject, reason=reason)
            continue
        written.counts[followed] += 1
        if followed == "restored":
            written.restorable.append(person.subject)
    # Only the deactivation of an administrator can leave the installation without one: the
    # others are deactivated all at once, and those under the guard one by one (WF-ADM-0120).
    administration = administrators(session)
    others = [account for account in unheld if account.user_id not in administration]
    written.counts["deactivated"] += deactivate_all_unheld(session, others, at)
    for account in unheld:
        if account.user_id not in administration:
            continue
        try:
            with session.begin_nested(), guard_deactivation(session):
                deactivated = deactivate_unheld(session, account, at)
        except ConflictError:
            written.skipped.append(SkippedAccount(account.user_id, LAST_ADMINISTRATOR))
            logger.warning("identity_sync.last_administrator_kept", user_id=str(account.user_id))
        else:
            written.counts["deactivated"] += deactivated
    return written
