# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The schedule: the one command the planners call, and what it deposits of itself (PBS-5.3).

``waterfall-worker schedule`` asks what is due, writes each task in the table of the background
tasks and puts it in the queue; it runs nothing. A CronJob calls it every five minutes under
Kubernetes, the service ``scheduler`` of the Compose in a loop (EP-13, "Une commande planifiée
unique"). It reaches PostgreSQL and Redis alone (TFX-10): the worker does the work, the purge of
what expired in the object storage included.

A kind is scheduled by one line of ``planned``: the kind, and what says it is due. The reading of
the purge is due at an interval of the installation; the backup (US-2910) and the reading of the
accounts (US-3040) are due when their schedules, which an administrator sets, say so, each asking
the module that holds its planning; the test of a restoration (US-2930), under Kubernetes alone, at
an interval of the installation, once a scheduled backup is there to test. That one the schedule
starts itself rather than queue: it makes the Job of the test (``waterfall.worker.restore_test``),
and writes its task, ended. The filling of the reserve of partitions is due while the reserve holds
fewer sets than its size (US-2830/L4): a creation that takes one deposits it too. The warming of
the views of the portfolio is due while no key of Redis says the current day warmed (US-5390): after
a start on an empty Redis, after a restoration, on the next day, and as the entries expire; one
that failed is not deposited again before ``portfolio_warm.LEAST``. The worker deposits that one
too, at its start, at each of its sweeps and once a maintenance is lifted (``deposit_warming``).
A task of a kind is never deposited while one of that kind is queued or running, and two
schedules, run together, deposit it once: they wait on one advisory lock. A backup is deposited
as ``startBackup`` does, by the same function that takes the same locks in the same order and
reads the same conditions (``lock_backup_deposit``, #4369): none is deposited while a backup or a
restoration is queued or running, and a restoration asked for meanwhile waits for it, or sees it.
The locks of a kind are taken only once it is due, and what is due is read again under them.

The schedule reads besides, itself, the business metrics (US-4420): what the platform holds, from
the database, at an interval of the installation, five minutes by default, kept in Redis with the
moment of the reading (``waterfall.platform.metrics``), which the API serves at each collection
without reading the database. A reading is no task: it writes nothing in the database, and a
reading that fails leaves Redis with the latest, and its date, until the next.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from redis.exceptions import RedisError
from sqlalchemy import func, select

from waterfall.core.backups import interface as backups_interface
from waterfall.core.costs import interface as costs_interface
from waterfall.core.estimate import interface as estimate_interface
from waterfall.core.planning import interface as planning_interface
from waterfall.core.projects import interface as projects_interface
from waterfall.core.revisions import interface as revisions_interface
from waterfall.core.users import interface as users_interface
from waterfall.platform.cache import is_warmed
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Database, utc_now
from waterfall.platform.installation import is_bootstrapped
from waterfall.platform.locks import SCHEDULE_LOCK
from waterfall.platform.logs import PLATFORM, get_logger, logging_context
from waterfall.platform.maintenance import MaintenanceHeldError
from waterfall.platform.metrics import (
    BusinessReading,
    bound_waiting,
    keep_business_reading,
    kept_business_metrics,
)
from waterfall.platform.tasks import (
    ScheduledKind,
    TaskKind,
    last_finished,
    last_submitted,
    pending_task,
    submit,
)
from waterfall.worker.portfolio_warm import LEAST
from waterfall.worker.restore_test import start_restore_test

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from redis import Redis
    from sqlalchemy.orm import Session

    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ScheduleSettings

logger = get_logger(__name__)

# How long the reading of the business metrics waits for a statement, or a lock.
BUSINESS_WAIT = timedelta(seconds=30)
# How much before its interval a reading of the business metrics is due: the planner calls the
# schedule at its own period, which drifts by some seconds, and a reading found just short of its
# interval would wait a whole period more.
BUSINESS_MARGIN = timedelta(seconds=30)


@dataclass(frozen=True, slots=True)
class Planned:
    """A kind of task the platform schedules, and what says it is due at a given moment."""

    kind: TaskKind | ScheduledKind
    due: Callable[[Session, datetime], bool]
    # What holds back a task due, besides its own pending task: the kind takes its locks, then
    # gives the conditions it lacks, read under them. Called only once the kind is due.
    held: Callable[[Session], list[str]] = lambda _session: []
    # What starts a kind the schedule runs itself, rather than queue: it writes its task, ended,
    # and gives it; ``None`` when it did not start, which leaves it due.
    start: Callable[[Session], UUID | None] | None = None


def every(kind: TaskKind | ScheduledKind, seconds: int) -> Planned:
    """Plan a kind at an interval: due when none was deposited for that long, or ever."""
    interval = timedelta(seconds=seconds)

    def due(session: Session, now: datetime) -> bool:
        last = last_submitted(session, kind)
        return last is None or now - last >= interval

    return Planned(kind, due)


def planned(settings: ScheduleSettings, redis: Redis) -> tuple[Planned, ...]:
    """Give the kinds the platform schedules: add one here to schedule one more.

    ``redis`` is that of the platform, where the warming of the portfolio says the day it warmed.
    """
    return (
        Planned("identity_sync", users_interface.sync_is_due),
        every("purge", settings.purge_interval),
        Planned(
            "backup",
            backups_interface.backup_is_due,
            held=backups_interface.lock_backup_deposit,
        ),
        Planned("partition_reserve", reserve_short(settings.partition_reserve_size)),
        warming(redis),
        *restore_test_planned(settings),
    )


def reserve_short(size: int) -> Callable[[Session, datetime], bool]:
    """Say the filling of the reserve of partitions due while it holds fewer sets than ``size``."""

    def due(session: Session, _now: datetime) -> bool:
        return projects_interface.partition_reserve_short(session, size)

    return due


def portfolio_cold(redis: Redis) -> Callable[[Session, datetime], bool]:
    """Say the warming of the portfolio due while ``redis`` does not say the current day warmed.

    Not before the installation is bootstrapped: it has no time zone, hence no current day, and no
    project. Nor when Redis does not answer: nothing could be written there, and what else is due is
    not held back. Nor just after a warming that failed (``failed_lately``).
    """

    def due(session: Session, now: datetime) -> bool:
        if not is_bootstrapped(session):
            return False
        try:
            warmed = is_warmed(redis, projects_interface.current_day(now))
        except RedisError:
            logger.warning("portfolio_warm.state_unread", exc_info=True)
            return False
        return not warmed and not failed_lately(session, now)

    return due


def failed_lately(session: Session, now: datetime) -> bool:
    """Tell whether a warming failed less than ``LEAST`` seconds ago, nothing done since.

    A warming that fails writes no key: due at once, it would be deposited at each sweep, without
    end. A warming that succeeded since, or a restoration, which replaces what it read, lifts the
    wait.
    """
    failed = last_finished(session, "portfolio_warm", "failed")
    if failed is None or now - failed >= timedelta(seconds=LEAST):
        return False
    since = (
        last_finished(session, "portfolio_warm", "succeeded"),
        last_finished(session, "restore", "succeeded"),
    )
    return all(each is None or each < failed for each in since)


def warming(redis: Redis) -> Planned:
    """Plan the warming of the views of the portfolio, whose day ``redis`` says."""
    return Planned("portfolio_warm", portfolio_cold(redis))


def deposit_warming(database: Database, queue: TaskQueue) -> None:
    """Deposit the warming if it is due, as the schedule does, without waiting for it.

    The worker calls it at its start, once a maintenance is lifted, and at each of its sweeps, a
    minute apart: a minute is less
    than what the key leaves before the entries expire (``portfolio_warm.MARGIN``), so that they
    are written again in time, which the schedule, minutes apart, does not. A maintenance held
    meanwhile leaves it to the sweep made once it is lifted.
    """
    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        try:
            deposit_due(database, queue, (warming(queue.client),))
        except MaintenanceHeldError:
            logger.info("portfolio_warm.held_back", reason="maintenance")


def restore_test_planned(settings: ScheduleSettings) -> tuple[Planned, ...]:
    """Plan the test of a restoration when the installation gives its Job, else nothing.

    Without a scheduled backup verified, none is started: the test would have nothing to restore.
    The interval counts from the latest test started, whose task the purge spares.
    """
    path = settings.restore_test_job
    if path is None:
        return ()
    interval = every("restore_test", settings.restore_test_interval)

    def start(session: Session) -> UUID | None:
        return start_restore_test(session, path)

    return (replace(interval, held=backups_interface.restore_test_lacks, start=start),)


def deposit_due(database: Database, queue: TaskQueue, plan: tuple[Planned, ...]) -> list[str]:
    """Deposit the tasks due, none of a kind that has one queued or running; give their kinds.

    A kind pending or not due takes none of its locks; a kind due takes them, then reads again
    whether one is pending, what holds it back and whether it is still due: a deposit made
    meanwhile by another — ``startBackup`` — is seen under them. Each task is written in the
    transaction of the schedule, and put in the queue once it is committed; a deposit Redis
    refuses leaves the task queued, which the worker deposits again. A kind the schedule starts
    itself writes its task, ended, in the same transaction.
    """
    deposited: list[str] = []
    with database.transaction() as session:
        session.execute(select(func.pg_advisory_xact_lock(SCHEDULE_LOCK)))
        now = utc_now()
        for each in plan:
            pending = pending_task(session, each.kind)
            lacking: list[str] = []
            if pending is None:
                if not each.due(session, now):
                    continue
                lacking = each.held(session)
                pending = pending_task(session, each.kind)
            if pending is not None:
                logger.info("task.already_pending", kind=each.kind, task_id=str(pending))
            elif lacking:
                logger.info("task.held_back", kind=each.kind, missing_condition=lacking[0])
            elif each.due(session, now):
                if each.start is None:
                    task_id = submit(session, queue, each.kind, None)
                    logger.info("task.enqueued", kind=each.kind, task_id=str(task_id))
                elif each.start(session) is None:
                    continue
                deposited.append(each.kind)
    return deposited


def deposit_backup(database: Database, queue: TaskQueue) -> UUID | list[str]:
    """Deposit now a backup the platform takes of itself, as the schedule does once one is due.

    Under the lock of the schedule, then the locks of ``lock_backup_deposit``, in that order, which
    reads what holds a backup back: one queued or running, a restoration. Without a requester: the
    backup is the platform's, ``scheduled`` (``add_backup``), as the reference set is kept (US-2950,
    #4114). Gives its task, or the conditions it lacks, none deposited.
    """
    with database.transaction() as session:
        session.execute(select(func.pg_advisory_xact_lock(SCHEDULE_LOCK)))
        lacking = backups_interface.lock_backup_deposit(session)
        if lacking:
            logger.info("task.held_back", kind="backup", missing_condition=lacking[0])
            return lacking
        task_id = submit(session, queue, "backup", None)
        logger.info("task.enqueued", kind="backup", task_id=str(task_id))
        return task_id


def business_reading_due(client: Redis, interval: int, now: datetime) -> bool:
    """Say a reading of the business metrics due: none kept, or the oldest kept read too long ago.

    Redis keeps nothing durable (US-2830): a reading it lost is due at once.
    """
    kept = kept_business_metrics(client)
    if not kept:
        return True
    oldest = min(read.at for read in kept.values())
    return (
        now.timestamp() - oldest >= (timedelta(seconds=interval) - BUSINESS_MARGIN).total_seconds()
    )


def read_business(database: Database) -> BusinessReading:
    """Read the business metrics from the database, in one bounded transaction, each module its own.

    No reading goes through the partitions: the volume is what the statistics of PostgreSQL say,
    and the largest revision is counted among the current revisions alone.
    """
    with database.transaction() as session:
        bound_waiting(session, BUSINESS_WAIT)
        return BusinessReading(
            projects=projects_interface.count_projects_by_state(session),
            marked_revisions=revisions_interface.count_marked_revisions(session),
            active_accounts=users_interface.count_active_accounts(session),
            last_backup=backups_interface.latest_verified_backup(session),
            restorations=backups_interface.count_restorations(session),
            estimate_lines=estimate_interface.estimated_estimate_lines(session),
            actual_cost_lines=costs_interface.estimated_cost_lines(session),
            largest_revision_nodes=planning_interface.largest_current_revision_nodes(session),
        )


def keep_business_metrics(database: Database, queue: TaskQueue, interval: int) -> bool:
    """Read the business metrics and keep them in the Redis of the queue, if due; say if it did.

    Two schedules run together may both read: each keeps a reading whole, the later last.
    """
    if not business_reading_due(queue.client, interval, utc_now()):
        return False
    reading = read_business(database)
    keep_business_reading(queue.client, reading, utc_now())
    return True
