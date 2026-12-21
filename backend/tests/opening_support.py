# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The opening of a revision through the service, which runs in the background (US-4910/L2).

``createRevision`` judges the opening and answers 202 with its task, ``revision_open``; the worker
opens the revision (WF-ARC-0090). A test that opens one through the service asks for it, then runs
its task as the worker of the platform does — by its handler, under its runner, the task named —,
then reads the revision the task designates (``result_url``, ``getRevision``). The application
under test is the one the client drives: its database and its queue are those of its services. The
entry the request deposited is acknowledged once the task has run, as the worker that reads it
does: a worker of the test that takes the next entry takes the task that follows, not the opening.
"""

from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from redis.exceptions import RedisError
from sqlalchemy import select

from waterfall.platform.queue import FIELD
from waterfall.platform.tasks import BackgroundTask
from waterfall.worker.opening import open_revision
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from fastapi import FastAPI
    from support import ContractClient

    from waterfall.api.authentication import Services
    from waterfall.platform.queue import TaskQueue

# The kind of the task of an opening, as the contract names it (``BackgroundTaskRef.kind``).
OPENING = "revision_open"
TASKS = "/api/v1/tasks"
# The tasks besides those that opened a revision: what a test that says no task was queued reads.
OTHER_TASKS = select(BackgroundTask.id).where(BackgroundTask.kind != OPENING)


def opening_worker(api: ContractClient) -> Worker:
    """Give a worker that runs the openings, on the database and the queue of the application."""
    services = cast("Services", cast("FastAPI", api.client.app).state.services)
    return Worker(services.database, services.queue, {OPENING: open_revision}, "opening", Timing())


def request_opening(
    api: ContractClient, path: str, headers: dict[str, str], body: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Ask for the opening of a revision at ``path`` (``…/revisions``); give its task, queued."""
    answer = api.post(path, headers=headers, json={} if body is None else body)
    assert answer.status_code == 202, answer.text
    task: dict[str, Any] = answer.json()
    assert (task["kind"], task["status"], task["progress"]) == (OPENING, "queued", 0)
    return task


def acknowledged(queue: TaskQueue, task_id: str) -> None:
    """Acknowledge the entries of the queue that name a task, as the worker that ran it does.

    A queue out of reach — the application of most tests has none — holds no entry.
    """
    try:
        raw = queue.client.xrange(queue.stream) or []
    except RedisError:
        return
    for entry_id, fields in cast("list[tuple[str, dict[str, str] | None]]", raw):
        if (fields or {}).get(FIELD) == task_id:
            queue.acknowledge(entry_id)


def run_opening(api: ContractClient, task_id: str, headers: dict[str, str]) -> dict[str, Any]:
    """Run the task of an opening as the worker does; give the task read by its requester then."""
    worker = opening_worker(api)
    assert worker.run_task(UUID(task_id))
    acknowledged(worker.queue, task_id)
    answer = api.get(f"{TASKS}/{task_id}", headers=headers)
    assert answer.status_code == 200, answer.text
    read: dict[str, Any] = answer.json()
    return read


def opened_revision(
    api: ContractClient, path: str, headers: dict[str, str], body: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Open a revision through the service and the worker; give it, read where its task points."""
    task = request_opening(api, path, headers, body)
    ended = run_opening(api, task["task_id"], headers)
    assert ended["status"] == "succeeded", ended
    answer = api.get(ended["result_url"], headers=headers)
    assert answer.status_code == 200, answer.text
    revision: dict[str, Any] = answer.json()
    return revision


def opening_failed(
    api: ContractClient, path: str, headers: dict[str, str], body: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Ask for an opening the worker refuses; give the problem its task failed with."""
    task = request_opening(api, path, headers, body)
    ended = run_opening(api, task["task_id"], headers)
    assert ended["status"] == "failed", ended
    assert ended["result_url"] is None
    problem: dict[str, Any] = ended["problem"]
    return problem
