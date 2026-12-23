# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the backups offer to the API, the worker and the restoration (FBS-1.4, WF-ADM-0150, 0160).

The list of the backups, the latest first, and one backup read; a backup taken by the worker,
recorded with the outcome of its verification and inscribed in the journal of audit at its date,
the instant of the state it copies (WF-SEC-0030). Around the replacement of the databases, a
restoration keeps the journal, the list of the backups and their tasks, and the deposits, and
writes back what the restored database lacks: the archives of the backups taken since stay in the
bucket, and stay listed (#893), under the schedule set before the restoration (#1743), as the
accounts are read under theirs (#6747); the deposits are those of the installation, not the
source's; the accounts the journal says anonymised since are anonymised again (#988). The date a
backup deposited from elsewhere says is read from the head of its archive (#350). The outcome of
the latest backup the platform scheduled is a gauge of the metrics, which its alert reads
(WF-OBS-0030). The schedule of the backups, read and written
whole (``waterfall.core.backups.schedule``, US-2910), is offered here, with when a backup is due,
the list filtered and sorted (``listing``), the mark of a backup and the rotation (``rotation``).
The test of a restoration reads here the backup it restores, and inscribes its outcome; the
status screen and the schedule read the latest test and what holds one back (``restore_tests``,
US-2930). The business metrics read the latest backup verified and the number of restorations
(US-4420).
"""

import io
import json
import tarfile
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Connection, delete, exists, func, insert, select
from sqlalchemy.orm import Session

from waterfall.core.backups.conditions import (
    NO_BACKUP_RUNNING,
    NO_RESTORE_RUNNING,
    VERIFIED,
    Platform,
    backup_start_lacks,
    deposit_restoration_lacks,
    download_lacks,
    lock_backup_deposit,
    marking_lacks,
    platform_of,
    refuse_if_lacking,
    restoration_lacks,
)
from waterfall.core.backups.copies import (
    CopyMade,
    CopyToMake,
    FailedCopy,
    copies_beyond,
    copy_to_make,
    deposit_copy,
    failed_copy,
    last_copy_outcome,
    record_copy,
)
from waterfall.core.backups.listing import (
    BackupColumn,
    BackupFilters,
    BackupSort,
    BackupView,
    list_backups,
    view_of,
)
from waterfall.core.backups.restore_tests import (
    RESTORE_TEST_PERIOD,
    BackupToTest,
    RestoreCounts,
    RestoreTestOutcome,
    RestoreTestResult,
    backup_to_test,
    latest_restore_test,
    record_restore_test,
    restore_test_lacks,
    restore_test_reasons,
)
from waterfall.core.backups.rotation import mark_backup, rotate
from waterfall.core.backups.schedule import (
    BackupScheduleView,
    ExternalCopy,
    Schedule,
    ScheduleWriting,
    backup_is_due,
    judged_schedule,
    path_faults,
    read_backup_schedule,
    write_backup_schedule,
)
from waterfall.core.backups.tables import (
    FAILED,
    MANUAL,
    PASSED,
    SCHEDULED,
    Backup,
    BackupSchedule,
)
from waterfall.core.users.interface import (
    anonymize_again,
    inscribed_actor,
    keep_sync_schedule,
    write_back_sync_schedule,
)
from waterfall.platform.audit import (
    Act,
    AuditActor,
    AuditEntry,
    AuditObject,
    Inscription,
    record,
)
from waterfall.platform.errors import NOT_FOUND, NotFoundError
from waterfall.platform.identifiers import new_id
from waterfall.platform.restoration import (
    AUTHORS,
    begin_keeping,
    end_keeping,
    keep,
    keep_grants,
    kept,
    kept_for,
    replace_by_kept,
    table_of,
    take_over,
    write_back,
)
from waterfall.platform.tasks import (
    PENDING,
    UPLOAD,
    BackgroundTask,
    Outcome,
    keep_more_tasks,
    keep_tasks,
    last_ended,
    write_back_tasks,
)
from waterfall.platform.uploads import FileUpload

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

__all__ = [
    "MANIFEST",
    "MANIFEST_HEAD",
    "NO_BACKUP_RUNNING",
    "NO_RESTORE_RUNNING",
    "PASSED",
    "RESTORE_TEST_PERIOD",
    "VERIFIED",
    "BackupColumn",
    "BackupFilters",
    "BackupScheduleView",
    "BackupSort",
    "BackupToTest",
    "BackupView",
    "CopyMade",
    "CopyToMake",
    "ExternalCopy",
    "FailedCopy",
    "Platform",
    "RestoreCounts",
    "RestoreTestOutcome",
    "RestoreTestResult",
    "Schedule",
    "ScheduleWriting",
    "TakenBackup",
    "add_backup",
    "archive_taken_at",
    "archives_named",
    "backup_is_due",
    "backup_start_lacks",
    "backup_task_ids",
    "backup_to_test",
    "confirmed_taken_at",
    "copies_beyond",
    "copy_to_make",
    "count_restorations",
    "deposit_copy",
    "deposit_restoration_lacks",
    "download_lacks",
    "failed_copy",
    "holds_what_a_restoration_keeps",
    "inscribe_restoration",
    "judged_schedule",
    "keep_for_restoration",
    "last_copy_outcome",
    "last_scheduled_outcome",
    "latest_restore_test",
    "latest_verified_backup",
    "list_backups",
    "lock_backup_deposit",
    "mark_backup",
    "marking_lacks",
    "path_faults",
    "platform_of",
    "read_backup",
    "read_backup_schedule",
    "record_copy",
    "record_restore_test",
    "refuse_if_lacking",
    "restoration_lacks",
    "restore_test_lacks",
    "restore_test_reasons",
    "restored_object",
    "rotate",
    "write_back_after_restoration",
    "write_backup_schedule",
]

# The member an archive of a backup holds first: what it holds, and when it was taken.
MANIFEST = "manifest.json"
# How many bytes of the head of an archive hold its manifest: its header, then the manifest.
MANIFEST_HEAD = 64 * 1024
# The kind of the task of a backup.
BACKUP = "backup"
# The action of the journal of audit that inscribes a restoration.
RESTORE = "restore"


@dataclass(frozen=True, slots=True)
class TakenBackup:
    """A backup the worker has stored and verified: what the row and the journal keep of it."""

    task_id: UUID
    taken_at: datetime
    size_bytes: int
    object_key: str
    application_version: str
    schema_revision: str
    is_verified: bool


def read_backup(session: Session, backup_id: UUID) -> BackupView:
    """Give a backup, or refuse it as an object that does not exist (404)."""
    row = session.get(Backup, backup_id)
    if row is None:
        raise NotFoundError(NOT_FOUND)
    return view_of(row)


def backup_task_ids(session: Session) -> frozenset[UUID]:
    """Give the tasks of the backups still listed: the table refuses that they be deleted.

    Only the rotation deletes a backup, and its task goes after it (EP-13, "La sauvegarde").
    """
    return frozenset(session.scalars(select(Backup.task_id)))


def archives_named(session: Session, keys: Sequence[str]) -> frozenset[str]:
    """Give, among the keys of archives, those a backup still listed names (#4679).

    What the purge of the backups leaves out of the archives it sweeps: an archive no row names is
    one a task left behind, its validation failed or its worker dead.
    """
    return frozenset(session.scalars(select(Backup.object_key).where(Backup.object_key.in_(keys))))


def last_scheduled_outcome(session: Session) -> Outcome | None:
    """Give how the latest backup the platform scheduled ended; ``None`` if none has ended yet.

    The failure of a backup is that of its task (contract, ``OperationOutcome.problem``): the table
    of the backups is not read, so that a backup the rotation has removed still says how it ended.
    """
    ended = last_ended(session, "backup", by_platform=True)
    return None if ended is None else Outcome(ended.at, succeeded=ended.succeeded)


def latest_verified_backup(session: Session) -> tuple[datetime, int] | None:
    """Give when the latest backup verified was taken, and its size in bytes; ``None`` if none is.

    A backup whose archive did not read back whole is no success: the latest that did is given.
    Whatever its origin, manual or scheduled: a manual backup verified, later than a scheduled one,
    is the latest (US-4420, "la dernière sauvegarde réussie").
    """
    latest = (
        select(Backup.taken_at, Backup.size_bytes)
        .where(Backup.verification == PASSED)
        .order_by(Backup.taken_at.desc())
        .limit(1)
    )
    found = session.execute(latest).first()
    return None if found is None else (found[0], found[1])


def count_restorations(session: Session) -> int:
    """Give the number of the restorations done, as the journal of audit inscribes them.

    The journal is kept across a restoration (#894): a restoration counts the earlier ones. The
    count never decreases, as the journal of audit is never purged: it is a counter, which
    ``waterfall_restorations_total`` serves.
    """
    restorations = select(func.count()).select_from(AuditEntry).where(AuditEntry.action == RESTORE)
    return session.scalar(restorations) or 0


def add_backup(session: Session, taken: TakenBackup, act: Act) -> UUID:
    """Record a backup taken, and inscribe it at its date by whom asked for it, or the platform.

    A backup the platform takes of itself is scheduled; one an account asks for, manual. The
    inscription carries no parameter: the contract gives a backup an empty ``params`` until the
    EPIC that realises its data, the row keeping its verification and its origin.
    """
    backup_id = new_id()
    verification = PASSED if taken.is_verified else FAILED
    origin = SCHEDULED if act.author is None else MANUAL
    session.execute(
        insert(Backup).values(
            id=backup_id,
            taken_at=taken.taken_at,
            size_bytes=taken.size_bytes,
            verification=verification,
            origin=origin,
            is_retained=False,
            object_key=taken.object_key,
            application_version=taken.application_version,
            schema_revision=taken.schema_revision,
            task_id=taken.task_id,
        )
    )
    audited = AuditObject("backup", backup_id, None)
    actor = inscribed_actor(session, act.author)
    record(session, Inscription("backup", actor, audited, act.at))
    return backup_id


def archive_taken_at(head: bytes) -> datetime | None:
    """Read the date of a backup from the head of its archive; ``None`` if it does not say one.

    The manifest is the first member of an archive (``waterfall.worker.backup``): the head holds it
    whole. A head that holds no manifest, or one without a date, says none.
    """
    try:
        with tarfile.open(fileobj=io.BytesIO(head), mode="r:") as tar:
            first = tar.next()
            member = None if first is None or first.name != MANIFEST else tar.extractfile(first)
            if member is None:
                return None
            taken_at = datetime.fromisoformat(str(json.loads(member.read())["taken_at"]))
    except tarfile.TarError, OSError, KeyError, TypeError, ValueError, RecursionError:
        return None
    return taken_at if taken_at.tzinfo is not None else None


def restored_object(payload: Mapping[str, Any]) -> AuditObject:
    """Name what a restoration restores, from its task: a backup of the list, or a deposit (#350).

    A deposit of a backup copied out of a platform is named by its file, as the journal names it.
    """
    if "backup_id" in payload:
        return AuditObject("backup", UUID(str(payload["backup_id"])), None)
    upload_id = UUID(str(payload[UPLOAD]))
    return AuditObject("external_backup_upload", upload_id, str(payload["filename"]))


def confirmed_taken_at(payload: Mapping[str, Any]) -> datetime | None:
    """Give the date the restoration of a deposit was confirmed by, which its manifest must say.

    ``None`` for a backup of the list, whose date is the one its row says.
    """
    said = payload.get("backup_taken_at")
    return None if said is None else datetime.fromisoformat(str(said))


def inscribe_restoration(
    session: Session, restored: AuditObject, actor: AuditActor | None, at: datetime
) -> None:
    """Inscribe a restoration, once it is done: the last inscription (WF-ADM-0160).

    ``restored`` is the backup or the deposit restored (``restored_object``); ``actor`` who asked
    for it, named as they were when they asked: the restored database may not hold their account.
    The inscription carries no parameter, as that of a backup.
    """
    record(session, Inscription(RESTORE, actor, restored, at))


def keep_for_restoration(connection: Connection, restoration: UUID) -> None:
    """Keep, once, what a restoration writes back once it has replaced the databases.

    The journal of audit (WF-ADM-0160, #894), the list of the backups (#893) and their schedule —
    its retention and its external copy included (#1743) —, the schedule of the readings of the
    accounts (#6747), the deposits — the one restored among them, whose object the purge finds by
    its row (#350) —, the task of the restoration and those of the backups, and the rights of the
    role of the service and of the routines (#4475), copied aside in the database the restoration
    replaces; a restoration taken up finds them kept already, and does not read again a database
    half replaced.

    ``connection`` holds one transaction, which the caller commits before it replaces anything: the
    rows kept are then those of one instant. The rights are kept last, then the restoration marked,
    which marks the whole kept; a keeping cut short — by a caller that committed on the way — is
    made again from the beginning, the database not being replaced yet. A keeping another
    restoration left whole, and never wrote back, holds what the installation held before it, the
    database being replaced since or not: it is taken over, this restoration's task added to it,
    and the task of the other, kept running, fails when it is written back (#985).
    """
    held = kept_for(connection)
    if held == restoration:
        return
    if held is not None:
        keep_more_tasks(connection, [restoration])
        take_over(connection, restoration)
        return
    begin_keeping(connection)
    keep(connection, AuditEntry)
    keep(connection, Backup)
    keep(connection, BackupSchedule)
    keep_sync_schedule(connection)
    keep(connection, FileUpload)
    keep_tasks(connection, [restoration, *connection.scalars(select(Backup.task_id))])
    keep_grants(connection, restoration)


def write_back_after_restoration(
    connection: Connection, restoration: UUID, at: datetime, *, fresh: bool = False
) -> list[str]:
    """Write back, in the restored database, what ``keep_for_restoration`` kept, then forget it.

    The backups of the restored database go first, with their tasks that ended and that no backup
    kept names: listed succeeded, they would name a backup the list does not hold (#2879); a task
    of a backup the restored database holds pending is kept, which fails with the others. Then the
    tasks kept, which the backups name, in their state kept (#987); the backups, which the
    restored database holds only as kept, so that none names an archive of another installation
    (#2230); the schedule kept in place of the backup's, so that a retention the backup held
    smaller deletes nothing more of the list kept (#1743), without its authors where the restored
    database lacks their accounts, and so the schedule of the readings of the accounts (#6747);
    the inscriptions the restored database lacks, by their identifier — an inscription made while
    the database was dumped is in the dump already, and is not written twice —; the
    deposits kept in place of those of the source, without their account where the restored
    database lacks it, so that none names an object of another installation; the tasks restored
    pending fail (#892); the accounts the journal says anonymised since the backup are anonymised
    again (#988), and the role of the service gets its rights back, and the routines theirs
    (#4475). ``at`` ends the tasks that fail. Gives the subjects of the local accounts anonymised
    again, which the caller removes from the identity provider restored.

    ``fresh`` says a platform made from the archive before it starts (``waterfall.restore.fresh``,
    US-2950), not restored by an account: the tasks of a backup it holds pending — the backup that
    took the archive among them — are forgotten with those that ended, rather than failed. Failed,
    the latest backup the platform scheduled would be said failed (``last_scheduled_outcome``) on a
    platform that has never scheduled one; a restoration by an account fails them still (#892).

    The restored database must be migrated first, to the revision of the installation: the rows and
    the rights kept are those of its tables, which a backup of an earlier revision lacks — the
    columns of a table, or the table itself — until its migrations have run.
    """
    connection.execute(delete(Backup))
    forget_backup_tasks(connection, pending=fresh)
    write_back_tasks(connection, restoration, at)
    write_back(connection, Backup)
    replace_by_kept(connection, BackupSchedule, unsure=AUTHORS)
    write_back_sync_schedule(connection)
    write_back(connection, AuditEntry)
    replace_by_kept(connection, FileUpload, unsure={"uploaded_by"})
    with Session(bind=connection) as session:
        subjects = anonymize_again(session)
    end_keeping(connection)
    return subjects


def forget_backup_tasks(connection: Connection, *, pending: bool = False) -> None:
    """Delete the tasks of a backup the restored database holds ended, that no backup kept names.

    Those it holds pending are left, which the restoration fails (WF-ADM-0160); with ``pending``,
    they are deleted too.
    """
    named = kept(table_of(Backup))
    which = [BackgroundTask.kind == BACKUP, ~exists().where(named.c.task_id == BackgroundTask.id)]
    if not pending:
        which.append(BackgroundTask.status.not_in(PENDING))
    connection.execute(delete(BackgroundTask).where(*which))


def holds_what_a_restoration_keeps(connection: Connection) -> bool:
    """Tell whether the database holds a row of what a restoration keeps, and writes back.

    An inscription, a backup, a deposit or a task: none is in a database its migrations alone
    wrote, and each would be written back into the database restored (``keep_for_restoration``).
    """
    tables = (AuditEntry, Backup, FileUpload, BackgroundTask)
    return any(connection.scalar(select(exists().select_from(table))) for table in tables)
