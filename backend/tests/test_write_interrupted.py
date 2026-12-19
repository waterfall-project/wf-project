# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A write PostgreSQL interrupts for a deadlock is a refusal by name, to send again (US-4120).

The criteria of US-4120, its own (#4442): a request aborted as the victim of a deadlock (SQLSTATE
``40P01``) is answered 503 ``WRITE_INTERRUPTED``, without parameter, nothing written and nothing
replayed, and the same request sent again goes through; the deadlock is provoked between two
sessions, in the window ``core/revisions/interface/shared.py`` leaves open — a revision opened
between the two reads of ``hold_current_revision`` of a designation, which a ``markRevision`` locks
meanwhile. A marking or an abandonment of a revision marked is refused without waiting for its
designation, which locks the project, then the marked revisions (the twin of the test of #3654).
A task of the worker that a deadlock aborts is taken again, as a ``RetriedError``, and fails
``WRITE_INTERRUPTED`` at its last attempt.

The designation runs in a session of the owner, whose wait for a deadlock is longer than the
service's (``deadlock_timeout``): PostgreSQL then always aborts the other session, the request or
the handler, which is what each test proves.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
import test_reference_designation as designation
from projects_support import MANAGING
from psycopg.errors import DeadlockDetected, LockNotAvailable
from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.orm import Session
from task_handlers import deposit, inscribe, inscriptions, task
from test_revision_mark import ask_marking

from waterfall.core.projects.interface import Viewer
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.interface import ReferenceToDesignate, designate_reference
from waterfall.core.revisions.interface import reference as designating_module
from waterfall.core.revisions.tables import Revision
from waterfall.platform.audit import Act
from waterfall.platform.database import is_deadlock, utc_now
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import BackgroundTask, UndoneError
from waterfall.worker.runner import MAX_ATTEMPTS, Timing, Worker

if TYPE_CHECKING:
    from concurrent.futures import Future

    from projects_support import Scene
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.tasks import Task

pytestmark = pytest.mark.story("US-4120")

# The name the marking of the revision opened after the offer asks.
AMENDMENT = "v2.0"
INTERRUPTED = {"code": "WRITE_INTERRUPTED", "status": 503}
REVISION_DRAFT = (409, "STATE_FORBIDS_OPERATION", {"missing_condition": "revision_draft"})
AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
# Longer than the second the service waits before it looks for a deadlock: the session of the owner
# that sets it is never the one PostgreSQL aborts.
PATIENT = "SET LOCAL deadlock_timeout = '60s'"
# Two advisory locks a handler and another session take in opposite orders.
FIRST_KEY, SECOND_KEY = 4_120_001, 4_120_002

# The fixtures of the tests of the designation, read by their names.
api = designation.api
stage = designation.stage


def blocked_by(owner: Engine, holder: int, waiting: Future[Any]) -> bool:
    """Tell whether a session is seen waiting for a lock the session ``holder`` holds.

    Asked of the server until a session waits, or ``waiting`` has ended, or thirty seconds have
    gone: the answer never rests on a delay.
    """
    blocked = text(
        "SELECT count(*) FROM pg_stat_activity WHERE :holder = ANY(pg_blocking_pids(pid))"
    ).bindparams(holder=holder)
    deadline = time.monotonic() + 30
    with owner.connect() as watching:
        while time.monotonic() < deadline and not waiting.done():
            if watching.scalar(blocked):
                return True
            watching.rollback()
            time.sleep(0.05)
    return False


def problem_of(response: Any) -> dict[str, Any]:
    """Give the envelope of a refusal, without its correlation."""
    body = dict(response.json())
    assert body.pop("correlation_id")
    return body


# --- A request ---------------------------------------------------------------------------------


def test_a_marking_deadlocked_with_a_designation_is_refused_by_name_and_goes_through_again(
    api: ContractClient, stage: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « un interblocage provoqué entre deux sessions — la fenêtre que décrit shared.py, une révision
    # ouverte entre les deux lectures de hold_current_revision pendant un markRevision — rend ce
    # refus à l'une, et l'autre aboutit » ; « rien n'est écrit ; le serveur ne rejoue rien ; la même
    # requête, renvoyée, aboutit ». The designation reads no current revision, a revision is opened,
    # the designation locks the project, the marking locks the opened revision and waits for the
    # project, then the designation shares that revision under the lock of the project: each waits
    # for the other. The designation is sent at the counter the project has once the revision is
    # opened, which the opening moves.
    offer = designation.marked(api, stage, "v1.0")
    project_id = UUID(stage.project["project_id"])
    entered, opened, locked, waits = Event(), Event(), Event(), Event()
    holders: list[int] = []
    lock_for_designation = designating_module.lock_for_designation

    def interleaved(session: Session, locked_id: UUID) -> Any:
        entered.set()
        assert opened.wait(30)
        facts = lock_for_designation(session, locked_id)
        holders.append(session.scalar(select(func.pg_backend_pid())) or 0)
        locked.set()
        assert waits.wait(30)
        return facts

    monkeypatch.setattr(designating_module, "lock_for_designation", interleaved)
    counter = designation.project_of(api, stage)["lock_version"]
    to_designate = ReferenceToDesignate(UUID(offer["revision_id"]), counter + 1)
    viewer = Viewer(stage.manager.user_id, MANAGING)

    def designated() -> None:
        with (
            logging_context(correlation_id="designation"),
            Session(stage.owner) as session,
            session.begin(),
        ):
            session.execute(text(PATIENT))
            act = Act(stage.manager.user_id, utc_now())
            designate_reference(session, project_id, to_designate, act, viewer)

    with ThreadPoolExecutor(max_workers=2) as pool:
        designating = pool.submit(designated)
        assert entered.wait(30)
        current = designation.open_revision(api, stage)
        assert designation.project_of(api, stage)["lock_version"] == counter + 1
        opened.set()
        assert locked.wait(30)
        marking = pool.submit(ask_marking, api, stage, current, version_name=AMENDMENT)
        assert blocked_by(stage.owner, holders[0], marking)
        waits.set()
        refused = marking.result(timeout=60)
        designating.result(timeout=60)
    assert (refused.status_code, problem_of(refused)) == (503, INTERRUPTED)
    # The designation went through; the marking wrote nothing, no task among it.
    assert designation.references(stage) == ["v1.0"]
    assert designation.read(api, stage, current["revision_id"])["status"] == "draft"
    with stage.database.transaction() as session:
        # The task that opened the revision apart (US-4910).
        assert (
            session.scalars(
                select(BackgroundTask.id).where(BackgroundTask.kind != "revision_open")
            ).all()
            == []
        )
    # Sent again, the same request goes through.
    assert ask_marking(api, stage, current, version_name=AMENDMENT).status_code == 202


@pytest.mark.parametrize(
    ("who", "late", "expected"),
    [
        ("manager", 0, REVISION_DRAFT),
        ("manager", 1, (412, "STALE_LOCK_VERSION")),
        ("participant", 0, (403, "NOT_PROJECT_MANAGER")),
    ],
    ids=["marked", "stale", "participant"],
)
def test_a_marking_or_an_abandonment_of_a_marked_revision_do_not_wait_for_its_designation(
    api: ContractClient, stage: Scene, who: str, late: int, expected: tuple[Any, ...]
) -> None:
    # « markRevision et abandonRevision adressés à une révision déjà marquée pendant sa désignation
    # sont refusés sans attendre : ils lisent le statut de la révision avant de la verrouiller, dans
    # l'ordre que tient la désignation — le projet, puis les révisions marquées » : the twin of the
    # test of #3654. A designation holds the project, then the marked revision; the marking and the
    # abandonment answer while it holds them, refused in the order of the contract, the writer, then
    # the counter, then the status. Locking the marked revision first, then waiting for the
    # project, they deadlocked with it.
    offer = designation.marked(api, stage, "v1.0")
    headers = getattr(stage, who).headers
    project_id, revision_id = UUID(stage.project["project_id"]), UUID(offer["revision_id"])
    counter = offer["lock_version"] + late
    path = f"{designation.project_path(stage)}/revisions/{offer['revision_id']}"
    with ThreadPoolExecutor(max_workers=2) as pool, stage.owner.begin() as designating:
        designating.execute(select(Project.id).where(Project.id == project_id).with_for_update())
        designating.execute(select(Revision.id).where(Revision.id == revision_id).with_for_update())
        marking = pool.submit(ask_marking, api, stage, offer, headers, lock_version=counter)
        abandonment = pool.submit(api.delete, f"{path}?lock_version={counter}", headers=headers)
        answers = [marking.result(timeout=10), abandonment.result(timeout=10)]
    for answer in answers:
        assert designation.refusal(answer)[: len(expected)] == expected
    assert designation.read(api, stage, offer["revision_id"]) == offer


# --- A task of the worker ----------------------------------------------------------------------


@pytest.fixture
def worker_of(database: Database, queue: TaskQueue) -> Any:
    """Give a maker of a worker that runs one handler for the tasks of ``identity_sync``."""

    def make(handler: Any) -> Worker:
        queue.prepare()
        return Worker(database, queue, {"identity_sync": handler}, "worker", AT_ONCE)

    return make


def test_a_task_a_deadlock_aborts_is_undone_and_taken_again(
    database: Database, queue: TaskQueue, owner: Engine, worker_of: Any
) -> None:
    # « une tâche de fond interbloquée … le worker la reprend, par RetriedError » : at its first
    # attempt the handler takes one advisory lock, another session the second and waits for the
    # first, then the handler waits for the second. PostgreSQL aborts the handler: its work is
    # undone, the task left to run again, and its second attempt goes through.
    def crossing(holder_waits: Event) -> None:
        with owner.begin() as other:
            other.execute(text(PATIENT))
            other.execute(select(func.pg_advisory_xact_lock(SECOND_KEY)))
            holder_waits.set()
            other.execute(select(func.pg_advisory_xact_lock(FIRST_KEY)))

    with ThreadPoolExecutor(max_workers=1) as pool:
        others: list[Future[None]] = []

        def deadlocking(session: Session, running: Task) -> None:
            inscribe(session, running)
            session.execute(select(func.pg_advisory_xact_lock(FIRST_KEY)))
            if running.attempt == 1:
                holding = Event()
                others.append(pool.submit(crossing, holding))
                assert holding.wait(30)
                pid = session.scalar(select(func.pg_backend_pid())) or 0
                assert blocked_by(owner, pid, others[0])
                session.execute(select(func.pg_advisory_xact_lock(SECOND_KEY)))

        worker = worker_of(deadlocking)
        task_id = deposit(database, queue)
        assert worker.run_task(task_id) is False
        others[0].result(timeout=30)
    left = task(database, task_id)
    assert (left.status, left.attempts, left.problem) == ("running", 1, None)
    assert inscriptions(database) == []
    assert worker.run_task(task_id) is True
    ended = task(database, task_id)
    assert (ended.status, ended.attempts) == ("succeeded", 2)
    assert len(inscriptions(database)) == 1


def deadlock() -> OperationalError:
    """Give the error SQLAlchemy raises for a statement PostgreSQL aborted for a deadlock."""
    return OperationalError("SELECT", {}, DeadlockDetected("deadlock detected"))


def test_a_task_a_deadlock_aborts_at_each_attempt_fails_write_interrupted_with_its_trace(
    database: Database, queue: TaskQueue, worker_of: Any
) -> None:
    # At its last attempt, the task fails as the request is refused, ``WRITE_INTERRUPTED``; the
    # trace a handler left of its failure (``UndoneError``) is written then, and only then.
    def interrupted(_session: Session, running: Task) -> None:
        def trace(session: Session) -> None:
            inscribe(session, running)

        raise UndoneError(RuntimeError("deadlocked"), trace) from deadlock()

    worker = worker_of(interrupted)
    task_id = deposit(database, queue)
    for _ in range(MAX_ATTEMPTS - 1):
        assert worker.run_task(task_id) is False
        assert inscriptions(database) == []
    assert worker.run_task(task_id) is True
    failed = task(database, task_id)
    assert failed.status == "failed"
    assert failed.problem is not None
    assert {key: failed.problem[key] for key in ("code", "status")} == INTERRUPTED
    assert "params" not in failed.problem
    assert len(inscriptions(database)) == 1


def caused() -> RuntimeError:
    """Give an error a module raised from a deadlock."""
    raised = RuntimeError("raised from a deadlock")
    raised.__cause__ = deadlock()
    return raised


@pytest.mark.parametrize(
    ("error", "deadlocked"),
    [
        (deadlock(), True),
        (caused(), True),
        (OperationalError("SELECT", {}, LockNotAvailable("lock not available")), False),
        (DBAPIError("SELECT", {}, ValueError("not of the driver")), False),
        (RuntimeError("alone"), False),
    ],
    ids=["deadlock", "caused", "lock_refused", "other_driver_error", "no_database"],
)
def test_a_deadlock_is_told_through_the_causes_and_nothing_else_is(
    error: BaseException, *, deadlocked: bool
) -> None:
    assert is_deadlock(error) is deadlocked
