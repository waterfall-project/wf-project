# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The schedule of the readings of the accounts: when the platform reads its identity provider.

One row, which the migrations write at its shipped values — every day at 01:30 UTC, enabled, half
an hour after the shipped backup (WF-ADM-0070) — and an administrator then writes whole, as the
schedule of the backups is written (``waterfall.core.backups.schedule``). A writing is judged all
at once, each field in default named with its reason (422), before anything is read; then written
under the counter of the row, read under its lock (412). A restoration keeps it, as it keeps the
schedule of the backups: the periodicity read after it is the one set before it, not the backup's
(WF-ADM-0160, specification 1.0.8, #4126, #6747).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select, update

from waterfall.core.users.tables import SINGLE_ROW, IdentitySyncSchedule
from waterfall.platform import timing
from waterfall.platform.errors import (
    STALE_LOCK_VERSION,
    VALIDATION_FAILED,
    FieldError,
    PreconditionFailedError,
    UnprocessableError,
)
from waterfall.platform.restoration import keep, replace_by_kept
from waterfall.platform.tasks import last_submitted
from waterfall.platform.timing import parsed_time, weekday_faults

if TYPE_CHECKING:
    from datetime import datetime, time

    from sqlalchemy import Connection
    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act


@dataclass(frozen=True, slots=True)
class SyncScheduleWriting:
    """A schedule as a writing sends it, not judged yet: the time as its text."""

    is_enabled: bool
    frequency: str
    at_time: str
    weekday: int | None


@dataclass(frozen=True, slots=True)
class SyncSchedule:
    """A schedule judged: the time in universal time, to the minute."""

    is_enabled: bool
    frequency: str
    at_time: time
    weekday: int | None


@dataclass(frozen=True, slots=True)
class SyncScheduleView:
    """The schedule of the readings as it is, and the counter of its writes."""

    schedule: SyncSchedule
    lock_version: int


def judged_sync_schedule(writing: SyncScheduleWriting) -> SyncSchedule:
    """Give the schedule a writing sends, or refuse (422) every field in default, in their order."""
    faults: list[FieldError] = []
    held = parsed_time(writing.at_time)
    if held is None:
        faults.append(FieldError("/at_time", VALIDATION_FAILED))
    faults.extend(weekday_faults(writing.frequency, writing.weekday))
    if faults or held is None:
        raise UnprocessableError(VALIDATION_FAILED, fields=tuple(faults))
    return SyncSchedule(writing.is_enabled, writing.frequency, held, writing.weekday)


def _view(row: IdentitySyncSchedule) -> SyncScheduleView:
    schedule = SyncSchedule(row.is_enabled, row.frequency, row.at_time, row.weekday)
    return SyncScheduleView(schedule, row.lock_version)


def read_sync_schedule(session: Session) -> SyncScheduleView:
    """Give the schedule of the readings: the one row the migrations write, then the writings."""
    return _view(session.get_one(IdentitySyncSchedule, SINGLE_ROW))


def write_sync_schedule(
    session: Session, schedule: SyncSchedule, lock_version: int, act: Act
) -> SyncScheduleView:
    """Write the schedule whole, under the counter the writer read; give it as written.

    The row is locked, then read: a counter that is not its own is refused (412), and nothing is
    written. ``updated_at`` is the date of every writing (WF-DAT-0070); ``timing_changed_at``, the
    base ``sync_is_due`` takes for what is owed, moves only when the timing — enabled, frequency,
    time, weekday — changes: a writing that changes none of them leaves the occurrence it was
    written just before owed, one that changes it does not catch up the occurrence it has passed.
    """
    held = session.scalars(
        select(IdentitySyncSchedule)
        .where(IdentitySyncSchedule.id == SINGLE_ROW)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    if held.lock_version != lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": held.lock_version}
        )
    retimed = (held.is_enabled, held.frequency, held.at_time, held.weekday) != (
        schedule.is_enabled,
        schedule.frequency,
        schedule.at_time,
        schedule.weekday,
    )
    stamp = {"timing_changed_at": act.at} if retimed else {}
    session.execute(
        update(IdentitySyncSchedule)
        .where(IdentitySyncSchedule.id == SINGLE_ROW)
        .values(
            is_enabled=schedule.is_enabled,
            frequency=schedule.frequency,
            at_time=schedule.at_time,
            weekday=schedule.weekday,
            lock_version=lock_version + 1,
            updated_at=act.at,
            updated_by=act.author,
            **stamp,
        )
    )
    return SyncScheduleView(schedule, lock_version + 1)


# The authors of the schedule, accounts the restored database may not hold.
AUTHORS = frozenset({"created_by", "updated_by"})


def keep_sync_schedule(connection: Connection) -> None:
    """Keep the schedule for a restoration, which writes it back (``write_back_sync_schedule``)."""
    keep(connection, IdentitySyncSchedule)


def write_back_sync_schedule(connection: Connection) -> None:
    """Make the restored database hold the schedule kept, in place of the backup's (WF-ADM-0160).

    Without its authors where the restored database lacks their accounts. Its counter and the last
    change of its timing are the kept ones: a reading owed before the restoration is owed after it.
    """
    replace_by_kept(connection, IdentitySyncSchedule, unsure=AUTHORS)


def sync_is_due(session: Session, now: datetime) -> bool:
    """Tell whether the platform owes a reading of the accounts at ``now`` (WF-ADM-0070).

    It is when the schedule is enabled and its latest occurrence is later than the latest reading
    the platform deposited of itself, and later than the last change of its timing
    (``timing_changed_at``, see ``write_sync_schedule``): a schedule just enabled, moved or
    installed owes nothing for an occurrence it did not announce; one written again unchanged owes
    what it owed. A reading asked for by an administrator is
    another reading, which does not count; one deposited late, or not yet deposited, is deposited
    once, not once per occurrence missed.
    """
    row = session.get_one(IdentitySyncSchedule, SINGLE_ROW)
    if not row.is_enabled:
        return False
    since = max(
        row.timing_changed_at, last_submitted(session, "identity_sync") or row.timing_changed_at
    )
    schedule = _view(row).schedule
    occurrence = timing.latest_occurrence(
        schedule.frequency, schedule.weekday, schedule.at_time, now
    )
    return occurrence > since
