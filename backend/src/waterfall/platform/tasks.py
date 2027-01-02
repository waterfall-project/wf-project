# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The background tasks: their table, their submission, their reading (WF-ARC-0090).

``background_task`` is the authority on a task, which a request writes in its transaction, and
deposits in the queue once that is committed; a task whose deposit was lost stays queued, and the
worker deposits it again. A task carries the correlation of what submitted it (WF-OBS-0020); its
requester is an account (the module of the accounts declares the key), or the platform (PBS-5.3);
the client of the contract it asked through is kept beside it, and the reference this client gave
its call, for the inscriptions of the task to bear them (US-5310, US-5320).
"""

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal, get_args
from uuid import UUID

from pydantic_core import to_jsonable_python
from redis.exceptions import RedisError
from sqlalchemy import (
    CheckConstraint,
    Connection,
    SmallInteger,
    Text,
    delete,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, aliased, mapped_column
from structlog.contextvars import get_contextvars

from waterfall.platform.database import Base, UtcDateTime, once_committed, utc_now
from waterfall.platform.identifiers import new_id
from waterfall.platform.locks import RESTORE_LOCK
from waterfall.platform.logs import acting_client, get_logger, given_reference
from waterfall.platform.restoration import keep, keep_more, overwrite, write_back

if TYPE_CHECKING:
    from waterfall.platform.queue import TaskQueue

# The kinds and the states of the contract (``BackgroundTaskRef.kind``, ``BackgroundTaskStatus``),
# in its order; a new one is a change of the contract, then a migration of the constraint.
type TaskKind = Literal[
    "import_analysis",
    "import_apply",
    "revision_mark",
    "structure_merge",
    "risk_occurrence",
    "export",
    "backup",
    "restore",
    "identity_sync",
    "revision_open",
]
# The kinds the platform schedules (EP-13): requested by nobody, so listed to nobody, they are not
# the contract's (migration 0048); the filling of the reserve of partitions (migration 0055); the
# warming of the views of the portfolio (migration 0086).
type ScheduledKind = Literal[
    "purge", "backup_copy", "restore_test", "partition_reserve", "portfolio_warm"
]
CONTRACT_KINDS: tuple[str, ...] = get_args(TaskKind.__value__)
SCHEDULED_KINDS: tuple[str, ...] = get_args(ScheduledKind.__value__)
KINDS = (*CONTRACT_KINDS, *SCHEDULED_KINDS)
STATUSES = ("queued", "running", "succeeded", "failed")
PENDING = ("queued", "running")
# The kinds the platform deposits of itself, whose latest the purge spares: those the planned
# command schedules (``waterfall.worker.schedule.planned``), and two it does not always schedule,
# ``backup_copy``, which a backup deposits, and ``restore_test``, which it runs under Kubernetes
# alone (US-2930). A test compares this list to ``planned``, those two excepted.
PLANNED_KINDS: tuple[str, ...] = ("identity_sync", "backup", *SCHEDULED_KINDS)
FINISHED = ("succeeded", "failed")
# The key of the payload of a task that names the project it aims at, which waits for it.
PROJECT = "project_id"
# The key of the payload of a restoration that names the deposit it restores (``startRestore``).
UPLOAD = "upload_id"
# Why a task that a restoration finds pending in the restored database fails (#892).
INTERRUPTED = {"code": "TASK_INTERRUPTED_BY_RESTORE", "status": 409}

logger = get_logger(__name__)


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class BackgroundTask(Base):
    """A task asked of the worker: what, for whom, where it stands, and how it ended."""

    __tablename__ = "background_task"
    __table_args__ = (
        CheckConstraint(_one_of("kind", KINDS), name="kind_known"),
        CheckConstraint(_one_of("status", STATUSES), name="status_known"),
        CheckConstraint("progress BETWEEN 0 AND 100", name="progress_bound"),
        CheckConstraint("attempts >= 0", name="attempts_not_negative"),
        CheckConstraint("jsonb_typeof(payload) = 'object'", name="payload_object"),
        CheckConstraint("(problem IS NOT NULL) = (status = 'failed')", name="problem_of_a_failure"),
        CheckConstraint(
            f"(finished_at IS NOT NULL) = ({_one_of('status', FINISHED)})", name="finished_at_end"
        ),
        CheckConstraint("correlation_id ~ '^[A-Za-z0-9._-]{1,64}$'", name="correlation_id_form"),
        CheckConstraint(
            "char_length(requested_client) BETWEEN 1 AND 255", name="requested_client_length"
        ),
        CheckConstraint(
            "requested_reference ~ '^[A-Za-z0-9._-]{1,64}$'", name="requested_reference_form"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    # The worker looks for the pending tasks, and so does the schedule.
    status: Mapped[str] = mapped_column(Text, index=True)
    progress: Mapped[int] = mapped_column(SmallInteger)
    # An absent result or problem is SQL's null, not JSON's.
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    problem: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Null for the platform; a caller lists its own.
    requested_by: Mapped[UUID | None] = mapped_column(index=True)
    # The client of the contract the request came through; null for the platform. It may outlive
    # the requester: a restoration writes a task back without the account the database lacks.
    requested_client: Mapped[str | None] = mapped_column(Text)
    # The reference given to the call of that request, whoever asks, the platform included: the
    # word of its client, which links nothing, as ``correlation_id`` alone does.
    requested_reference: Mapped[str | None] = mapped_column(Text)
    correlation_id: Mapped[str] = mapped_column(Text)
    # The attempts started: one more each time a worker takes the task up.
    attempts: Mapped[int] = mapped_column(SmallInteger)
    submitted_at: Mapped[datetime] = mapped_column(UtcDateTime)
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


@dataclass(frozen=True, slots=True)
class Task:
    """A task as its handler receives it: what to do, for whom, and which attempt this is.

    ``requested_client`` is the client of the contract it was asked through, ``None`` for a task
    the platform asked for itself, or asked before the client was kept; ``requested_reference`` the
    reference given to that call, ``None`` without one.
    """

    task_id: UUID
    kind: str
    payload: Mapping[str, Any]
    requested_by: UUID | None
    correlation_id: str
    attempt: int
    requested_client: str | None = None
    requested_reference: str | None = None


# What runs a task of one kind, in the transaction of the worker, and what it produced, if anything
# to keep. A refusal is a ``ServiceError``, whose code and parameters the task fails with.
type TaskHandler = Callable[[Session, Task], Mapping[str, Any] | None]


class TaskError(Exception):
    """A task submitted outside a request or a command, without a correlation: a defect."""


class UndoneError(Exception):
    """A task that fails, its work undone, and what it leaves written in its place.

    A handler whose failure must leave a trace on its own rows — the import passed ``failed`` or
    ``refused``, its file to delete once committed (EP-06) — raises this from the cause of its
    failure: the worker undoes the handler's work, then writes ``trace`` in the transaction of the
    task, and fails the task as the cause says, a refusal with its code, anything else as an
    internal error. The trace is written with the end of the task, or not at all.
    """

    def __init__(self, cause: Exception, trace: Callable[[Session], None]) -> None:
        super().__init__(str(cause))
        self.cause = cause
        self.trace = trace


class RetriedError(UndoneError):
    """A task that stalled on a failure that may pass: taken again, unless it is its last attempt.

    A handler raises it from a cause the next attempt may not meet — a component that does not
    answer. The worker undoes the work of the handler, writes nothing, and leaves the entry of the
    task pending: it is claimed again, as after a worker stopped (WF-ARC-0090), and the task runs
    from the start. On the last attempt, it is an ``UndoneError``: the trace is written and the
    task fails with the cause, which a refusal gives its code and parameters.
    """


def _written(
    session: Session,
    kind: TaskKind | ScheduledKind,
    requested_by: UUID | None,
    payload: Mapping[str, Any] | None,
) -> UUID:
    """Write a task, queued, under the correlation of what submits it; give its identifier.

    With the client the request acts through, if an account asks for it (``acting_client``), and the
    reference given to its call, whoever asks (``given_reference``), as an inscription keeps them.
    """
    correlation_id = get_contextvars().get("correlation_id")
    if not isinstance(correlation_id, str):
        message = "a task is submitted inside a request or a command, under its correlation"
        raise TaskError(message)
    task_id = new_id()
    session.execute(
        insert(BackgroundTask).values(
            id=task_id,
            kind=kind,
            status="queued",
            progress=0,
            payload=to_jsonable_python(payload or {}),
            requested_by=requested_by,
            requested_client=None if requested_by is None else acting_client(),
            requested_reference=given_reference(),
            correlation_id=correlation_id,
            attempts=0,
            submitted_at=utc_now(),
        )
    )
    return task_id


def submit_after(
    session: Session, kind: ScheduledKind, payload: Mapping[str, Any] | None = None
) -> UUID:
    """Write a task the platform deposits after another, in the transaction of the one that runs.

    The worker that runs the first puts it in the queue: it deposits again, at its start and at
    each sweep (``Worker.redeposit``, a minute apart), every task queued that the queue does not
    name. A handler holds no queue of its own, and the task waits that long at most; the copy of
    a backup, which follows it, is one (EP-13, "Les sauvegardes").
    """
    return _written(session, kind, None, payload)


def submit(
    session: Session,
    queue: TaskQueue,
    kind: TaskKind | ScheduledKind,
    requested_by: UUID | None,
    payload: Mapping[str, Any] | None = None,
) -> UUID:
    """Write a task, queued, in the transaction of ``session``, and deposit it once committed.

    Once its root commits, not a savepoint of it (#6121). The deposit never fails the transaction,
    which is already committed: if Redis refuses it, the task stays queued, and the worker deposits
    it again.
    """
    task_id = _written(session, kind, requested_by, payload)

    def deposit() -> None:
        try:
            queue.deposit(task_id)
        except RedisError:
            logger.warning("task.deposit_failed", task_id=str(task_id), exc_info=True)

    once_committed(session, deposit)
    return task_id


def report_progress(session: Session, task_id: UUID, progress: int) -> None:
    """Write how far a running task has come, in a transaction of its own, committed at once.

    The task runs in one transaction, which nothing outside reads before it commits: its progress
    is written beside it, on a connection of the same engine, so that ``getBackgroundTask`` reads
    it while the task runs (WF-ARC-0090, WF-IHM-0080). Only a task that runs moves; a progress is
    bounded to 0 and 99 — the end of the task alone writes 100. A task of opening that is taken up
    again starts its progress over (``run_opening`` writes 0 first, as its copy does); no other
    task does.
    """
    bounded = max(0, min(progress, 99))
    engine = session.get_bind().engine
    with engine.begin() as connection:
        connection.execute(
            update(BackgroundTask)
            .where(BackgroundTask.id == task_id, BackgroundTask.status == "running")
            .values(progress=bounded)
        )


def pending_task(session: Session, kind: TaskKind | ScheduledKind) -> UUID | None:
    """Give a task of a kind that is queued or running, if there is one."""
    pending = (BackgroundTask.kind == kind) & BackgroundTask.status.in_(PENDING)
    return session.scalar(select(BackgroundTask.id).where(pending).limit(1))


def last_submitted(session: Session, kind: TaskKind | ScheduledKind) -> datetime | None:
    """Give when the latest task of a kind the platform deposited of itself was submitted.

    Whatever its state: the schedule waits an interval from the last deposit, not from its end.
    """
    kept = (BackgroundTask.kind == kind, BackgroundTask.requested_by.is_(None))
    return session.scalar(select(func.max(BackgroundTask.submitted_at)).where(*kept))


def last_finished(
    session: Session, kind: TaskKind | ScheduledKind, status: Literal["succeeded", "failed"]
) -> datetime | None:
    """Give when the latest task of a kind that ended in a status ended.

    A task a restoration interrupted (``INTERRUPTED``) is not counted: it did not fail of itself.
    """
    kept = (
        BackgroundTask.kind == kind,
        BackgroundTask.status == status,
        BackgroundTask.problem["code"].astext.is_distinct_from(INTERRUPTED["code"]),
    )
    return session.scalar(select(func.max(BackgroundTask.finished_at)).where(*kept))


def record_ran(
    session: Session, task_id: UUID, kind: ScheduledKind, result: Mapping[str, Any]
) -> None:
    """Write a task the schedule ran itself, at once, as succeeded, with what it produced.

    No worker takes it, no queue holds it: it says when the platform did it, which the schedule
    reads as it reads a deposit (``last_submitted``), and which the purge spares as the latest of
    its kind.
    """
    correlation_id = get_contextvars().get("correlation_id")
    if not isinstance(correlation_id, str):
        message = "a task is written inside a request or a command, under its correlation"
        raise TaskError(message)
    now = utc_now()
    session.execute(
        insert(BackgroundTask).values(
            id=task_id,
            kind=kind,
            status="succeeded",
            progress=100,
            payload={},
            result=to_jsonable_python(result),
            requested_by=None,
            correlation_id=correlation_id,
            attempts=1,
            submitted_at=now,
            started_at=now,
            finished_at=now,
        )
    )


def purge_ended(session: Session, before: datetime, spared: Collection[UUID]) -> int:
    """Delete the tasks ended before ``before``, ``spared`` apart, and give how many went.

    A task is kept for the retention of its result (§4.4.1, WF-DAT-0080); the report of a reading
    of the accounts goes with its task (#921). ``spared`` are the tasks another table still names
    and refuses to lose — the task of a backup — which the module of that table gives. The latest
    task the platform deposited of each planned kind is spared as well, however old: the schedule
    reads when it was submitted to know the next is due, and an interval longer than the retention
    would else be due again at each purge.
    """
    ended = BackgroundTask.status.in_(FINISHED) & (BackgroundTask.finished_at < before)
    newer = aliased(BackgroundTask)
    superseded = (
        select(newer.id)
        .where(
            newer.kind == BackgroundTask.kind,
            newer.requested_by.is_(None),
            newer.submitted_at > BackgroundTask.submitted_at,
        )
        .exists()
    )
    latest = BackgroundTask.kind.in_(PLANNED_KINDS) & BackgroundTask.requested_by.is_(None)
    gone = session.execute(
        delete(BackgroundTask)
        .where(ended, BackgroundTask.id.not_in(spared), ~latest | superseded)
        .returning(BackgroundTask.id)
    )
    return len(gone.all())


@dataclass(frozen=True, slots=True)
class Ended:
    """The end of a task: which, when, and whether it succeeded."""

    task_id: UUID
    at: datetime
    succeeded: bool


@dataclass(frozen=True, slots=True)
class Outcome:
    """How the latest run of an operation the platform runs on a schedule ended, and when."""

    at: datetime
    succeeded: bool


def last_ended(
    session: Session, kind: TaskKind | ScheduledKind, *, by_platform: bool = False
) -> Ended | None:
    """Give the latest task of a kind that has ended, or ``None`` if none has yet.

    ``by_platform`` keeps only the tasks the platform deposited of itself, without a requester:
    those it schedules (PBS-5.3).
    """
    kept = [BackgroundTask.kind == kind, BackgroundTask.status.in_(FINISHED)]
    if by_platform:
        kept.append(BackgroundTask.requested_by.is_(None))
    latest = (BackgroundTask.finished_at.desc(), BackgroundTask.id.desc())
    columns = (BackgroundTask.id, BackgroundTask.finished_at, BackgroundTask.status)
    row = session.execute(select(*columns).where(*kept).order_by(*latest).limit(1)).first()
    if row is None or row.finished_at is None:
        return None
    return Ended(row.id, row.finished_at, row.status == "succeeded")


@dataclass(frozen=True, slots=True)
class Waiting:
    """The tasks queued that no worker has taken yet: how many, and since when the oldest waits."""

    count: int
    oldest_since: datetime | None


def waiting(session: Session) -> Waiting:
    """Count the tasks queued, and give the moment the oldest of them was submitted."""
    queued = BackgroundTask.status == "queued"
    count, oldest = session.execute(
        select(func.count(), func.min(BackgroundTask.submitted_at)).where(queued)
    ).one()
    return Waiting(count, oldest)


def project_task_pending(session: Session, project_id: UUID, besides: UUID | None = None) -> bool:
    """Tell whether a task that aims at a project is queued or running, ``besides`` apart.

    A task aims at a project when its payload names it under ``PROJECT``, as the marking of a
    revision does (US-0970); this module knows no table of the projects. ``besides`` is the task
    that asks, running itself: the application of an import, which opens the current revision it
    writes in, is not refused by its own run (EP-06, "L'import en deux temps").
    """
    aimed = BackgroundTask.payload[PROJECT].astext == str(project_id)
    pending = select(BackgroundTask.id).where(BackgroundTask.status.in_(PENDING), aimed)
    if besides is not None:
        pending = pending.where(BackgroundTask.id != besides)
    return session.scalar(pending.limit(1)) is not None


def projects_with_task_pending(session: Session, project_ids: Collection[UUID]) -> frozenset[UUID]:
    """Give, among ``project_ids``, those a task that is queued or running aims at, in one query."""
    if not project_ids:
        return frozenset()
    named = BackgroundTask.payload[PROJECT].astext
    wanted = [str(project_id) for project_id in project_ids]
    rows = session.scalars(
        select(named).where(BackgroundTask.status.in_(PENDING), named.in_(wanted)).distinct()
    )
    return frozenset(UUID(value) for value in rows)


def uploads_restoring(session: Session) -> frozenset[UUID]:
    """Give the deposits a restoration that is queued or running names under ``UPLOAD``.

    Such a deposit is kept until the end of its task, even beyond its day (``startRestore``,
    WF-DAT-0120): the purge spares it, and the pass that follows the end of the task deletes it.
    Read without a lock: it is what the listing of the storage, which never holds one, filters its
    candidates by; the decision reads them by ``uploads_restoring_locked``.
    """
    named = BackgroundTask.payload[UPLOAD].astext
    rows = session.scalars(
        select(named)
        .where(BackgroundTask.kind == "restore", BackgroundTask.status.in_(PENDING))
        .where(named.is_not(None))
    )
    return frozenset(UUID(value) for value in rows)


def uploads_restoring_locked(session: Session) -> frozenset[UUID]:
    """Give the same deposits as ``uploads_restoring``, read under ``RESTORE_LOCK`` taken shared.

    Held to the end of the transaction: ``startRestore``, which reads the deposit and deposits its
    task under that lock exclusive, is either before the purge, which then sees the task, or
    after, and finds the deposit deleted (#4471).
    """
    session.execute(select(func.pg_advisory_xact_lock_shared(RESTORE_LOCK)))
    return uploads_restoring(session)


def read_task(session: Session, task_id: UUID, requested_by: UUID) -> BackgroundTask | None:
    """Give a task its requester asked for; ``None`` if there is none, or another asked for it."""
    row = session.get(BackgroundTask, task_id)
    return None if row is None or row.requested_by != requested_by else row


@dataclass(frozen=True, slots=True)
class TaskFilters:
    """Which tasks of a requester a list keeps: of these states, finished since this moment."""

    statuses: Collection[str] | None = None
    finished_since: datetime | None = None


def list_tasks(
    session: Session, requested_by: UUID, filters: TaskFilters, limit: int, offset: int
) -> tuple[list[BackgroundTask], int]:
    """Give a page of the tasks of a requester, the latest first, and how many the filters keep.

    A task that runs is kept whatever the moment given; one that has ended, if it ended since.
    """
    kept = [BackgroundTask.requested_by == requested_by]
    if filters.statuses is not None:
        kept.append(BackgroundTask.status.in_(filters.statuses))
    if filters.finished_since is not None:
        finished = BackgroundTask.finished_at
        kept.append(finished.is_(None) | (finished >= filters.finished_since))
    total = session.scalar(select(func.count()).select_from(BackgroundTask).where(*kept))
    latest = (BackgroundTask.submitted_at.desc(), BackgroundTask.id.desc())
    page = select(BackgroundTask).where(*kept).order_by(*latest).limit(limit).offset(offset)
    return list(session.scalars(page)), total or 0


def keep_tasks(connection: Connection, task_ids: Collection[UUID]) -> None:
    """Keep, before a restoration, the tasks it writes back: its own, and the backups' (#893)."""
    keep(connection, BackgroundTask, BackgroundTask.id.in_(task_ids))


def keep_more_tasks(connection: Connection, task_ids: Collection[UUID]) -> None:
    """Add tasks to those a restoration keeps, if the database still holds them."""
    keep_more(connection, BackgroundTask, BackgroundTask.id.in_(task_ids))


def write_back_tasks(connection: Connection, restoration: UUID, at: datetime) -> None:
    """Write back the tasks kept, as they were kept; fail the other tasks restored pending.

    A task kept — the restoration's, a backup's — is later than the backup: the restored database
    lacks it, or holds an earlier state of it, the backup that the dump caught running, which is
    listed and verified since; it comes back as it was kept (#987), without its requester where the
    restored database lacks the account. Every other task the restored database holds queued or
    running fails, under its own correlation, but the restoration's (#892): run again, a backup the
    dump caught running would write over its archive.
    """
    write_back(connection, BackgroundTask, unsure={"requested_by"})
    overwrite(connection, BackgroundTask, unsure={"requested_by"})
    problem = func.jsonb_build_object(
        "code",
        INTERRUPTED["code"],
        "status",
        INTERRUPTED["status"],
        "correlation_id",
        BackgroundTask.correlation_id,
    )
    connection.execute(
        update(BackgroundTask)
        .where(BackgroundTask.status.in_(PENDING), BackgroundTask.id != restoration)
        .values(status="failed", problem=problem, finished_at=at)
    )
