# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What waits for the commit of a transaction, by each of its uses, under a savepoint (#6121).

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
from task_handlers import deposit, task

from waterfall.core.exchanges.records import remove_once_committed
from waterfall.platform.database import once_committed, utc_now
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import submit
from waterfall.worker import purge as purge_module
from waterfall.worker.purge import ARCHIVE_DELAY, PurgeTask
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.storage import Bucket
    from waterfall.platform.tasks import Task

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
