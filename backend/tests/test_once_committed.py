# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What waits for the commit of a transaction, by each use, under a savepoint (#6121, #6140).

SQLAlchemy fires ``after_commit`` at the release of a savepoint too: the worker runs each handler
in one (``Worker.attempted``), and what a handler left for the commit ran before the end of its
task was committed. Each use goes through ``once_committed``, which waits for the root: the file of
an import removed (``remove_once_committed``), a task deposited (``submit``), and what the reading
of the accounts, the rotation of the backups and the purge do once committed. The behaviour of the
helper itself, its rollbacks and the connection it gives back, is tried in ``test_identity_syncs``.
"""

from contextlib import suppress
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import Session
from structlog.testing import capture_logs
from task_handlers import deposit, task

from waterfall.core.exchanges.records import remove_once_committed
from waterfall.platform.database import once_committed, utc_now
from waterfall.platform.errors import UnavailableError
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import RetriedError, Task, submit
from waterfall.worker import purge as purge_module
from waterfall.worker.purge import ARCHIVE_DELAY, PurgeTask
from waterfall.worker.runner import AFTER_END, RETRIED, Worker, after_end, settle

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Never
    from uuid import UUID

    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.storage import Bucket

pytestmark = pytest.mark.story("US-4420")


class UndoneByTestError(Exception):
    """Undo the savepoint, or the transaction, this is raised in."""


def test_the_file_of_an_import_goes_at_the_commit_of_the_root_not_at_a_savepoint_released(
    database: Database, backups_bucket: Bucket
) -> None:
    # [US-4420] #6121: the file of an import whose task ends goes once the end is committed, never
    # at the release of the savepoint its handler runs in, nor for a savepoint rolled back.
    released, undone = f"uploads/{uuid4()}", f"uploads/{uuid4()}"
    for key in (released, undone):
        backups_bucket.put(key, b"file")
    with database.transaction() as session:
        with session.begin_nested():
            remove_once_committed(session, backups_bucket, released)
        with suppress(UndoneByTestError), session.begin_nested():
            remove_once_committed(session, backups_bucket, undone)
            raise UndoneByTestError
        assert backups_bucket.size(released) is not None
    assert backups_bucket.size(released) is None
    assert backups_bucket.size(undone) is not None


def test_a_task_submitted_is_deposited_at_the_commit_of_the_root_not_at_a_savepoint_released(
    database: Database, queue: TaskQueue
) -> None:
    # [US-4420] #6121: a task submitted in a savepoint is deposited once the root commits; one
    # submitted in a savepoint rolled back, its row undone, is never deposited.
    queue.prepare()
    undone: list[UUID] = []
    with logging_context(correlation_id="test-once-committed"), database.transaction() as session:
        with session.begin_nested():
            released = submit(session, queue, "export", None, {"kind": "estimate"})
        with suppress(UndoneByTestError), session.begin_nested():
            undone.append(submit(session, queue, "export", None, {"kind": "estimate"}))
            raise UndoneByTestError
        assert queue.waiting() == set()
    assert len(undone) == 1
    assert queue.waiting() == {released}


def test_what_the_purge_removes_goes_at_the_commit_of_the_root_not_at_a_savepoint_released(
    database: Database,
    queue: TaskQueue,
    private_bucket: Bucket,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-4420] #6121: the purge, as the reading of the accounts and the rotation of the backups,
    # removes from the storage once its task is committed, not when the worker's savepoint of its
    # handler is released.
    stray = f"backup-{uuid4()}.tar"
    private_bucket.put(stray, b"archive")
    monkeypatch.setattr(purge_module, "utc_now", lambda: utc_now() + ARCHIVE_DELAY * 2)
    purge = PurgeTask(private_bucket, timedelta(hours=12), timedelta(days=30))
    kept: list[int | None] = []

    def purging(session: Session, given: Task) -> Mapping[str, Any]:
        with session.begin_nested():
            result = purge(session, given)
        kept.append(private_bucket.size(stray))
        return result

    queue.prepare()
    task_id = deposit(database, queue, "purge")
    assert Worker(database, queue, {"purge": purging}, "worker").run_task(task_id)
    assert task(database, task_id).status == "succeeded"
    assert kept == [len(b"archive")]
    assert private_bucket.size(stray) is None


def test_an_action_left_for_the_commit_runs_once_the_root_commits_after_savepoints(
    database: Database,
) -> None:
    # [US-4420] #6121: released, a savepoint runs nothing; rolled back, it drops what it left, and
    # what the root left runs; rolled back, the root runs nothing.
    ran: list[str] = []
    with database.transaction() as session:
        once_committed(session, lambda: ran.append("root"))
        with session.begin_nested():
            once_committed(session, lambda: ran.append("released"))
            with session.begin_nested():
                once_committed(session, lambda: ran.append("within"))
        with suppress(UndoneByTestError), session.begin_nested():
            once_committed(session, lambda: ran.append("undone"))
            raise UndoneByTestError
        assert ran == []
    assert ran == ["root", "released", "within"]

    def rolled_back() -> None:
        with database.transaction() as session:
            with session.begin_nested():
                once_committed(session, lambda: ran.append("savepoint"))
            raise UndoneByTestError

    with pytest.raises(UndoneByTestError):
        rolled_back()
    assert ran == ["root", "released", "within"]


@pytest.mark.parametrize("ending", ["committed", "rolled back"])
def test_a_session_that_lives_on_gathers_no_listener_and_keeps_no_action_waited_for(
    database: Database, ending: str
) -> None:
    # [US-4420] Actions left for the commit, run or dropped, add no listener to the session and are
    # not kept once their root has ended: a session that lives on (a planning, a script) does not
    # gather them.
    ran: list[int] = []
    names = ("after_soft_rollback", "after_commit", "after_transaction_end")
    with Session(database.engine) as session:
        counts: set[tuple[int, ...]] = set()
        for turn in range(5):
            with suppress(UndoneByTestError), session.begin():
                once_committed(session, lambda turn=turn: ran.append(turn))
                if ending == "rolled back":
                    raise UndoneByTestError
            counts.add(tuple(len(getattr(session.dispatch, name)) for name in names))
            assert session.info["once_committed"] == []
    assert len(counts) == 1
    assert ran == ([] if ending == "rolled back" else [0, 1, 2, 3, 4])


def test_what_a_handler_left_for_its_end_is_dropped_when_the_task_is_taken_again(
    database: Database, queue: TaskQueue
) -> None:
    # [US-4420] #6122: a handler left a hook for the success of its task, then stalled on a failure
    # that may pass: the task is taken again (``RETRIED``), and nothing of this attempt is left on
    # the session to run, whatever ends the task.
    ran: list[str] = []

    def stalling(session: Session, _given: Task) -> Never:
        after_end(session, lambda: ran.append("success"))
        raise RetriedError(UnavailableError("COMPONENT_UNAVAILABLE"), lambda _session: None)

    queue.prepare()
    worker = Worker(database, queue, {"purge": stalling}, "worker")
    task_id = deposit(database, queue, "purge")
    started = worker.start(task_id)
    assert isinstance(started, Task)
    with database.transaction() as session:
        assert worker.execute(session, started) == RETRIED
        assert AFTER_END not in session.info
        settle(session)
    assert ran == []


def test_an_action_that_raises_is_logged_and_the_next_of_the_root_runs(
    database: Database,
) -> None:
    # [US-4420] #6140: each action runs under its own try; the failure is logged with the name of
    # the action, the following ones of the same root run, and the commit does not fail.
    ran: list[str] = []

    def failing() -> None:
        message = "refused"
        raise UndoneByTestError(message)

    with capture_logs() as records, database.transaction() as session:
        once_committed(session, failing)
        once_committed(session, lambda: ran.append("second"))
    assert ran == ["second"]
    failures = [r for r in records if r["event"] == "database.action_once_committed_failed"]
    assert len(failures) == 1
    assert failures[0]["action"].endswith("failing")
    assert failures[0]["log_level"] == "error"


def test_an_action_laid_while_another_runs_is_refused_or_waits_for_a_new_root(
    database: Database,
) -> None:
    # [US-4420] #6140: laid by an action that has not used the session, it finds no transaction
    # begun (logged, the next action runs); laid by one that has, in a root ended by ``commit()``,
    # it waits for the new root the session autobegan, and runs at its end.
    ran: list[str] = []
    with Session(database.engine) as session:

        def bare() -> None:
            once_committed(session, lambda: ran.append("laid by bare"))

        def using() -> None:
            session.execute(text("SELECT 1"))
            once_committed(session, lambda: ran.append("laid by using"))

        session.begin()
        once_committed(session, bare)
        once_committed(session, using)
        once_committed(session, lambda: ran.append("last"))
        with capture_logs() as records:
            session.commit()
        assert ran == ["last"]
        assert [r["event"] for r in records] == ["database.action_once_committed_failed"]
        assert records[0]["action"].endswith("bare")
        assert session.in_transaction()
        session.commit()
        assert ran == ["last", "laid by using"]


def test_an_action_using_the_session_under_begin_is_logged_and_the_next_runs(
    database: Database,
) -> None:
    # [US-4420] #6140: under ``with session.begin()`` the session refuses any use until the block
    # is left: an action laid there that uses it fails (InvalidRequestError), is logged with its
    # name, and the following action of the root runs.
    ran: list[str] = []
    with Session(database.engine) as session:

        def using() -> None:
            try:
                session.execute(text("SELECT 1"))
            except InvalidRequestError:
                ran.append("refused")
                raise

        with capture_logs() as records, session.begin():
            once_committed(session, using)
            once_committed(session, lambda: ran.append("last"))
    assert ran == ["refused", "last"]
    failures = [r for r in records if r["event"] == "database.action_once_committed_failed"]
    assert len(failures) == 1
    assert failures[0]["action"].endswith("using")
