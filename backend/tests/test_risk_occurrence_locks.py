# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The occurrence of a risk against the abandonment and the marking of its revision (#7645).

Each scene holds one side right after its first lock of the project or of the revision, whichever
it is, starts the other, and lets the first go once PostgreSQL has shown where the second stands:
the crossing is reached, not hoped for. An abandonment and the request of a marking read the
background task without a lock first, and are refused there (US-5410): they meet the occurrence when
its task is submitted once they have read there was none. They lock the revision, then the project,
and judge the task again under the two. Its worker takes the same order, or each would hold what the
other awaits (40P01). Its request locks the project and never the revision.
"""

import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Event
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
import test_risk_occurrence as occurrence
from nodes_support import refusal
from projects_support import PROJECTS
from risks_support import concurrently
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError
from test_revision_mark import ask_marking
from test_write_interrupted import blocked_by

from waterfall.core.revisions.tables import Revision
from waterfall.worker.marking import mark
from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from contextlib import AbstractContextManager

    from occurrence_support import Occurring
    from projects_support import Scene

    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

pytestmark = pytest.mark.story("US-5440")

FIRST_LOCK = re.compile(r"\bFROM (project|revision)\b.*\bFOR (?:UPDATE|SHARE)\b", re.DOTALL)
REVISION_LOCK = re.compile(r"\bFROM revision\b.*\bFOR (?:UPDATE|SHARE)\b", re.DOTALL)
# What the reading of the background tasks of a project asks of their payload, and no other does.
TASK_READ = re.compile(r"background_task\.payload ->>")
TASK_RUNNING = (409, occurrence.CONDITION, {"missing_condition": "no_background_task_running"})

# The fixtures of the tests of the occurrence, read by their names.
api = occurrence.api
stage = occurrence.stage
project = occurrence.project
ready = occurrence.ready


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the occurrences and the markings."""
    queue.prepare()
    handlers = {"risk_occurrence": occur, "revision_mark": mark}
    return Worker(database, queue, handlers, "worker", occurrence.AT_ONCE)


def abandoned(ready: Occurring) -> Any:
    """Abandon the current revision; give the answer."""
    held = ready.revision
    path = f"{PROJECTS}/{ready.project.project_id}/revisions/{held['revision_id']}"
    return ready.api.delete(
        f"{path}?lock_version={held['lock_version']}", headers=ready.risks.headers
    )


def marking_asked(ready: Occurring) -> Any:
    """Ask for the marking of the current revision; give the answer."""
    return ask_marking(ready.api, ready.project.stage, ready.revision, version_name="v2.0")


# What closes the revision, and the status of its answer when nothing forbids it.
CLOSINGS = pytest.mark.parametrize(
    ("close", "accepted"), [(abandoned, 204), (marking_asked, 202)], ids=["abandon", "marking"]
)

# The same closings, for the tests of the request of an occurrence, whose task refuses both.
REFUSED_CLOSINGS = pytest.mark.parametrize(
    "close", [abandoned, marking_asked], ids=["abandon", "marking"]
)


@dataclass
class Held:
    """A session of the service held after a statement: its backend, the table it locked if any."""

    pid: int = 0
    table: str = ""
    reached: Event = field(default_factory=Event)
    release: Event = field(default_factory=Event)


@contextmanager
def held_at_first(stage: Scene, sought: re.Pattern[str]) -> Generator[Held]:
    """Hold the first session that sends the statement sought, once it has, until released."""
    held = Held()

    def hear(connection: Any, _cursor: Any, statement: str, *_: Any) -> None:
        found = sought.search(statement)
        if found is None or held.reached.is_set():
            return
        held.pid = connection.connection.driver_connection.info.backend_pid
        held.table = found[1] if found.groups() else ""
        held.reached.set()
        assert held.release.wait(30)

    event.listen(stage.database.engine, "after_cursor_execute", hear)
    try:
        yield held
    finally:
        held.release.set()
        event.remove(stage.database.engine, "after_cursor_execute", hear)


def held_at_first_lock(stage: Scene) -> AbstractContextManager[Held]:
    """Hold the first session that locks a project or a revision, once it has, until released."""
    return held_at_first(stage, FIRST_LOCK)


def revision_locked(ready: Occurring) -> bool:
    """Tell whether another session holds the current revision against a share of it."""
    row = select(Revision.id).where(Revision.id == UUID(ready.revision["revision_id"]))
    with ready.project.stage.owner.connect() as connection:
        try:
            connection.execute(row.with_for_update(read=True, nowait=True))
        except OperationalError:
            return True
    return False


def task_status(ready: Occurring, asked: Any) -> str:
    """Read how the task an answer names stands."""
    path = f"{occurrence.TASKS}/{asked.json()['task_id']}"
    return ready.api.get(path, headers=ready.risks.headers).json()["status"]


@CLOSINGS
def test_a_closing_that_read_no_task_waits_for_the_worker_of_an_occurrence_and_finds_it_done(
    ready: Occurring, worker: Worker, close: Callable[[Occurring], Any], accepted: int
) -> None:
    # The occurrence is asked once the closing has read that no task runs: its worker holds the
    # revision, the closing waits for it, and both end. The request of the occurrence locks no
    # revision: the first to do so is its worker. Both listeners are set before any session runs,
    # which the engine requires.
    stage = ready.project.stage
    with (
        concurrently() as started,
        held_at_first(stage, TASK_READ) as judged,
        held_at_first(stage, REVISION_LOCK) as held,
    ):
        closing = started(lambda: close(ready))
        assert judged.reached.wait(30)
        asked = occurrence.confirm(ready)
        assert asked.status_code == 202, asked.text
        running = started(worker.step)
        assert held.reached.wait(30)
        judged.release.set()
        assert blocked_by(stage.owner, held.pid, closing)
        held.release.set()
        assert running.result(timeout=60)
        answer = closing.result(timeout=60)
    assert answer.status_code == accepted, answer.text
    assert task_status(ready, asked) == "succeeded"


@REFUSED_CLOSINGS
def test_the_worker_of_an_occurrence_waits_for_a_closing_that_holds_the_revision_and_is_refused(
    ready: Occurring, worker: Worker, close: Callable[[Occurring], Any]
) -> None:
    # The other way round: the closing holds the revision when the occurrence is asked, and its
    # worker waits for it; the closing, which reads the task under its locks, is refused. A worker
    # that locked the project before the revision would deadlock with the closing here, and
    # PostgreSQL would abort one of the two.
    stage = ready.project.stage
    with concurrently() as started, held_at_first_lock(stage) as held:
        closing = started(lambda: close(ready))
        assert held.reached.wait(30)
        assert held.table == "revision"
        asked = occurrence.confirm(ready)
        assert asked.status_code == 202, asked.text
        running = started(worker.step)
        assert blocked_by(stage.owner, held.pid, running)
        held.release.set()
        assert refusal(closing.result(timeout=60)) == TASK_RUNNING
        assert running.result(timeout=60)
    assert task_status(ready, asked) == "succeeded"


@REFUSED_CLOSINGS
def test_a_request_of_an_occurrence_holds_the_project_a_closing_awaits_and_asks_no_revision(
    ready: Occurring, close: Callable[[Occurring], Any]
) -> None:
    # The crossing itself: the request holds the project, the closing the revision, and waits for
    # the project. The request ends all the same; the closing is then refused for its task.
    stage = ready.project.stage
    with concurrently() as started, held_at_first_lock(stage) as held:
        asking = started(lambda: occurrence.confirm(ready))
        assert held.reached.wait(30)
        assert held.table == "project"
        closing = started(lambda: close(ready))
        assert blocked_by(stage.owner, held.pid, closing)
        assert revision_locked(ready)
        held.release.set()
        assert asking.result(timeout=60).status_code == 202
        assert refusal(closing.result(timeout=60)) == TASK_RUNNING


@REFUSED_CLOSINGS
def test_a_request_of_an_occurrence_does_not_wait_for_a_closing_that_holds_the_revision(
    ready: Occurring, close: Callable[[Occurring], Any]
) -> None:
    # The other way round: the request answers while the closing holds the revision and has not
    # asked for the project yet, so that no lock of the request, implicit or not, is on it.
    with concurrently() as started, held_at_first_lock(ready.project.stage) as held:
        closing = started(lambda: close(ready))
        assert held.reached.wait(30)
        assert held.table == "revision"
        assert occurrence.confirm(ready).status_code == 202
        assert not closing.done()
        held.release.set()
        assert refusal(closing.result(timeout=60)) == TASK_RUNNING


def test_the_worker_of_a_marking_meets_no_occurrence_its_task_refuses_the_request(
    ready: Occurring, worker: Worker
) -> None:
    # Each request judges the task of the other under the lock of the project: the two workers
    # never run at once. While that of the marking holds the revision, the request of an
    # occurrence is refused without waiting for it.
    report = ready.reported()
    marking = marking_asked(ready)
    assert marking.status_code == 202, marking.text
    with concurrently() as started, held_at_first_lock(ready.project.stage) as held:
        running = started(worker.step)
        assert held.reached.wait(30)
        assert held.table == "revision"
        sent = {
            "confirmed": True,
            "main_structure_lock_version": report["main_structure_lock_version"],
            "risk_lock_version": report["risk_lock_version"],
        }
        path = f"{ready.path}/occurrence"
        assert refusal(ready.api.post(path, headers=ready.risks.headers, json=sent)) == TASK_RUNNING
        assert not running.done()
        held.release.set()
        assert running.result(timeout=60)
    assert task_status(ready, marking) == "succeeded"
