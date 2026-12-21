# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The task ``revision_open``: the opening of a revision, asked by ``createRevision`` (US-4910/L2).

The revisions open it (``run_opening``), in the one transaction the worker runs the task in: the
copy of the last marked revision, table after table, its progress told beside; a refusal fails the
task with its code, nothing created, and a worker stopped during it leaves the database as it was,
the task taken up again from the start (WF-REV-0010, WF-DAT-0040, WF-ARC-0090). Its author is the
requester of the task, its instant that of the run, at which the revision is created; its result
the revision opened.
"""

from typing import TYPE_CHECKING

from waterfall.core.revisions.interface import run_opening
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from waterfall.platform.tasks import Task


def open_revision(session: Session, task: Task) -> Mapping[str, str]:
    """Open the revision a task asks for, asked for by its requester, now; give it."""
    return run_opening(session, task.payload, Act(task.requested_by, utc_now()), task.task_id)
