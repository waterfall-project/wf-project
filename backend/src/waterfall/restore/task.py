# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The task ``restore``: both databases replaced whole by a backup, nothing partial (WF-ADM-0160).

The archive is read from the bucket of the backups, its manifest read and each dump checked against
its digest; one of a newer version than the installation is refused, and one that does not pass
the verification — the date confirmed, a database lacking, a digest or a listing that fails, an
archive that does not read — fails the task by the condition it lacks, ``backup_verified``, as the
contract says (#4470), each before anything changes (``waterfall.worker.restore``). Then, in this
order (#981):

1. the platform is held in maintenance, and every session closed, of the identity provider and of
   the front; the runs of the tasks the worker started before are waited for. While nothing is
   kept nor replaced, an identity provider that fails to close its sessions lifts the maintenance
   and fails the task by ``COMPONENT_UNAVAILABLE``, the databases as they were (#4475);
2. the writes admitted before the maintenance are drained (``drained``, #2229), then what the
   restoration keeps — the journal of audit, the backups, a few tasks, the rights of the role of
   the service — is copied aside, once, read at one instant (``keep_for_restoration``);
3. the maintenance says that the databases may change; the token of the client of the bootstrap
   is taken, and each database made again from its dump, as its owner (#701); the migrations that
   follow the backup are applied;
4. what was kept is written back, the tasks restored pending fail, and the accounts anonymised since
   the backup are anonymised again (``write_back_after_restoration``, #892, #893, #894, #987, #988);
5. the caches of Keycloak are cleared, which the maintenance keeps first, and its realm, that of
   the installation, applied again over the database restored (#954, #955, #991); the local
   accounts anonymised again leave it;
6. every session is closed again, and the views of the portfolio are said no longer warmed: the
   entries of the cache are those of the projects replaced, and the worker has them written again
   at its first sweep after the maintenance (US-5390); then the restoration is inscribed in the
   journal, the last of its inscriptions; what runs it ends the task, then lifts the maintenance.

Taken up after an interruption, it starts again from the beginning, the maintenance held
(WF-ARC-0090): what it reads of the task and of who asked for it, the maintenance keeps. So does it
keep that the databases may have changed, said before the first is replaced: Keycloak may then
serve the realm of the backup — its caches cleared, or restarted alone (#1017) —, whose secrets
refuse the service account and the client of the bootstrap, and the attempt taken up first has the
realm of the installation applied again, which gives them theirs back. If
that fails, the log says what the operator does — restart ``keycloak``, then ``keycloak-realm``,
which applies the realm of the installation at its start — and the attempt goes on.
"""

import dataclasses
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Engine, inspect, select
from sqlalchemy.orm import Session

from waterfall.core.backups.interface import (
    VERIFIED,
    confirmed_taken_at,
    inscribe_restoration,
    keep_for_restoration,
    restored_object,
    write_back_after_restoration,
)
from waterfall.core.users.interface import inscribed_actor
from waterfall.platform.audit import AuditActor
from waterfall.platform.cache import forget_warmed
from waterfall.platform.database import create_database_engine, utc_now
from waterfall.platform.errors import (
    NOT_FOUND,
    STATE_FORBIDS_OPERATION,
    ConflictError,
    NotFoundError,
    UnavailableError,
)
from waterfall.platform.keycloak import IdentityProviderError, unavailable
from waterfall.platform.logs import get_logger
from waterfall.platform.maintenance import (
    REQUESTED_CLIENT,
    REQUESTED_REFERENCE,
    Maintenance,
    Restoring,
    bound_waits,
    drained,
)
from waterfall.platform.restoration import kept_for
from waterfall.platform.storage import Bucket, MissingObjectError
from waterfall.platform.tasks import PENDING, BackgroundTask, Task
from waterfall.restore.provider import IdentityProvider, RealmNotAppliedError
from waterfall.worker.backup import DATABASES
from waterfall.worker.restore import UnverifiedArchiveError, extracted, replace
from waterfall.worker.runner import await_run

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from datetime import timedelta

# What the operator does when the realm of the installation cannot be applied again.
GIVE_THE_REALM_BACK = "restart keycloak, then keycloak-realm"

logger = get_logger(__name__)


class RestoreTask:
    """Restore a backup of the two databases, as the service runs a task of the kind ``restore``."""

    def __init__(
        self,
        databases: Mapping[str, str],
        bucket: Bucket,
        maintenance: Maintenance,
        provider: IdentityProvider,
        migrate: Callable[[Engine], None],
    ) -> None:
        """Restore into ``databases``, as their owners, from ``bucket``.

        ``migrate`` brings the database of Waterfall to the revision of the installation.
        """
        self.databases = databases
        self.bucket = bucket
        self.maintenance = maintenance
        self.provider = provider
        self.migrate = migrate

    def __call__(self, session: Session, task: Task) -> dict[str, Any]:
        """Read the archive, hold the maintenance, keep, replace, migrate, write back, renew.

        ``session`` is the transaction that ends the task: it inscribes the restoration, once all is
        done. It holds no lock on a table while the databases are replaced, which would hold up
        the replacement.
        """
        restored = restored_object(task.payload)
        with tempfile.TemporaryDirectory(prefix="waterfall-restore-") as work:
            folder = Path(work)
            archive = folder / "restored.tar"
            try:
                self.bucket.download(task.payload["object_key"], archive)
            except MissingObjectError:
                raise NotFoundError(NOT_FOUND) from None
            try:
                dumps = extracted(archive, folder, confirmed_taken_at(task.payload))
            except UnverifiedArchiveError as error:
                # The contract says ``backup_verified`` for each of the causes: the operator reads
                # which one in the journal, and in the cause chained.
                logger.warning("restore.archive_unverified", reason=str(error))
                unverified = {"missing_condition": VERIFIED}
                raise ConflictError(STATE_FORBIDS_OPERATION, unverified) from error
            owner = create_database_engine(self.databases["waterfall"])
            try:
                taken_up = self.taken_up(task)
                actor = self.requester(owner, task, taken_up)
                held = self.hold(task, actor, taken_up)
                if taken_up is not None and taken_up.caches_cleared:
                    self.give_the_realm_back(task)
                self.close_sessions_first(owner, held)
                await_runs(owner, task.task_id, held.left(utc_now()))
                held = self.keep(owner, held)
                # Marked before anything is replaced: Keycloak may serve the realm of the backup as
                # soon as its database is, its caches cleared or by a restart of its own (#1017).
                self.maintenance.hold(dataclasses.replace(held, caches_cleared=True))
                self.provider.prepare()
                for name in DATABASES:
                    replace(name, dumps[name], self.databases[name], folder)
                self.migrate(owner)
                with owner.begin() as written:
                    subjects = write_back_after_restoration(written, task.task_id, utc_now())
            finally:
                owner.dispose()
        self.provider.clear_caches()
        self.provider.apply_realm(f"{task.task_id}-{task.attempt}")
        self.provider.remove(subjects)
        self.close_sessions()
        # The worker has run nothing since the maintenance: no warming of before writes it again.
        forget_warmed(self.maintenance.client)
        inscribe_restoration(session, restored, actor, utc_now())
        logger.info("restore.done", restored=restored.kind, object_id=str(restored.object_id))
        return {f"{restored.kind}_id": str(restored.object_id)}

    def taken_up(self, task: Task) -> Restoring | None:
        """Give what the maintenance keeps of an attempt of this restoration before, if it does."""
        held = self.maintenance.current()
        return held if held is not None and held.task_id == task.task_id else None

    @staticmethod
    def requester(owner: Engine, task: Task, taken_up: Restoring | None) -> AuditActor | None:
        """Name who asked for the restoration, as they were when they asked.

        As the maintenance keeps them: the database restored may not hold their account, and an
        attempt taken up reads a database already replaced.
        """
        if taken_up is not None and "actor" in taken_up.payload:
            named = taken_up.payload["actor"]
            return None if named is None else AuditActor(UUID(named[0]), named[1])
        with Session(owner) as reading, reading.begin():
            return inscribed_actor(reading, task.requested_by)

    def hold(self, task: Task, actor: AuditActor | None, taken_up: Restoring | None) -> Restoring:
        """Hold the platform in maintenance, its requester and their call named; give what it holds.

        With the client they called through and the reference it gave, for an attempt taken up.
        Whether an attempt before asked for the caches cleared is kept, and since when the
        maintenance is held.
        """
        kept = None if actor is None else [str(actor.user_id), actor.display_name]
        held = Restoring(
            task.task_id,
            {
                **task.payload,
                "actor": kept,
                REQUESTED_CLIENT: task.requested_client,
                REQUESTED_REFERENCE: task.requested_reference,
            },
            task.requested_by,
            task.correlation_id,
            task.attempt,
            caches_cleared=taken_up is not None and taken_up.caches_cleared,
            held_at=None if taken_up is None else taken_up.held_at,
        )
        return self.maintenance.hold(held)

    def keep(self, owner: Engine, held: Restoring) -> Restoring:
        """Drain the writes, then keep what the restoration writes back, read at one instant.

        The lock of the drain is held exclusively while what is kept is read, in a transaction of
        its own, frozen at its first read (``REPEATABLE READ``), which begins once every write
        admitted before the maintenance has committed (#2229). A keeping another restoration left
        and never wrote back is taken over: the databases may then be those of its backup, which
        the maintenance says before the taking over commits. Gives what the maintenance holds.
        """
        with (
            drained(owner, held.left(utc_now())),
            owner.connect().execution_options(isolation_level="REPEATABLE READ") as kept,
            kept.begin(),
        ):
            if kept_for(kept) not in {None, held.task_id} and not held.caches_cleared:
                held = self.maintenance.hold(dataclasses.replace(held, caches_cleared=True))
            keep_for_restoration(kept, held.task_id)
        return held

    def give_the_realm_back(self, task: Task) -> None:
        """Have the realm of the installation applied again, which Keycloak may no longer serve.

        If it is not, the operator is told what to do, and the attempt goes on: Keycloak may still
        serve the realm of the installation, its caches not cleared before the interruption.
        """
        try:
            self.provider.apply_realm(f"{task.task_id}-{task.attempt}-taken-up")
        except RealmNotAppliedError:
            logger.exception("restore.realm_not_given_back", action=GIVE_THE_REALM_BACK)
        else:
            logger.info("restore.realm_given_back")

    def close_sessions_first(self, owner: Engine, held: Restoring) -> None:
        """Close every session before anything is kept; give up at once if the provider fails.

        While nothing is kept nor replaced — no keeping in the database, the caches not marked
        cleared —, a failure of the identity provider lifts the maintenance and fails the task by
        ``COMPONENT_UNAVAILABLE``, the databases as they were (#4475): taken up three times, it
        would leave the platform in maintenance for an operator. Once something is kept or may
        have been replaced, the failure interrupts the attempt, which is taken up.
        """
        try:
            self.provider.close_sessions()
        except (UnavailableError, IdentityProviderError) as error:
            if held.caches_cleared or kept_any(owner):
                raise
            logger.warning(
                "restore.identity_provider_failed", fault=type(error).__name__, message=str(error)
            )
            self.maintenance.lift()
            logger.info("restore.maintenance_lifted")
            raise unavailable() from error
        self.close_front_sessions()

    def close_sessions(self) -> None:
        """Close every session: the identity provider's, then the front's, which Redis keeps."""
        self.provider.close_sessions()
        self.close_front_sessions()

    def close_front_sessions(self) -> None:
        """Close every session of the front, which Redis keeps."""
        closed = self.maintenance.close_front_sessions()
        logger.info("restore.sessions_closed", front_keys=closed)


def kept_any(owner: Engine) -> bool:
    """Tell whether the database holds a keeping, of this restoration or of another (#985)."""
    with owner.connect() as connection:
        return kept_for(connection) is not None


def await_runs(owner: Engine, restoration: UUID, patience: timedelta) -> None:
    """Wait for the end of each run of a task the worker started before the maintenance.

    The worker runs nothing once it reads the maintenance, but a task it started before goes on,
    and writes the database the restoration keeps: the lock of its run says when it has ended. A
    database replaced already, its tables not made again, holds no task. Each lock is waited for
    ``patience`` at most, the time the restoration has left: then the wait fails.
    """
    with Session(owner) as session, session.begin():
        bound_waits(session.connection(), patience)
        if not inspect(session.connection()).has_table(BackgroundTask.__tablename__):
            return
        pending = BackgroundTask.status.in_(PENDING) & (BackgroundTask.id != restoration)
        for task_id in session.scalars(select(BackgroundTask.id).where(pending)).all():
            await_run(session, task_id)
