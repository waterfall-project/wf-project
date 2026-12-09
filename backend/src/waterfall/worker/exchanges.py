# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tasks of the exchanges: the analysis and the application of an import, an export.

``import_analysis``, ``import_apply`` and ``export`` (WF-ARC-0090): the exchanges run each in the
one transaction of the task, through the format or the exporter of its kind; a refusal fails the
task with its code, nothing of the project written (EP-06, "Le worker"). The file of an import is
read from the bucket the settings name, under ``uploads/``.

The application judges its requester again as it stands when the task runs — its effective
permissions and its quality on the project, read now —: a permission withdrawn since the
confirmation refuses the import (WF-ARC-0100). The permissions are evaluated here, by the module
of the permissions, which sits above the exchanges.

The tasks count their end in the metrics of the worker (US-4420) when they are given them: an import
when its application ends — applied, failed or refused —, or its analysis fails; an export when it
succeeds or fails; the rows an import applied. A task that stalls and will be taken again is not
counted until its last attempt. The labels are the format and the outcome, bounded names, never the
file, the project or the account.

Declared by US-1380/L1; US-1420/L1 fills the analysis and the application, US-1430/L2 the export.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.access_roles.interface import actor_of, require_project
from waterfall.core.exchanges.interface import (
    counted_import,
    run_analysis,
    run_apply,
    run_export,
)
from waterfall.core.projects.interface import Viewer
from waterfall.platform.database import is_deadlock
from waterfall.platform.errors import ServiceError
from waterfall.platform.storage import Bucket
from waterfall.platform.tasks import RetriedError, UndoneError
from waterfall.worker.runner import MAX_ATTEMPTS

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.platform.metrics import WorkerMetrics
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.tasks import Task


def _final(error: Exception, task: Task) -> bool:
    """Tell whether a task that raised ``error`` ends: not one the worker takes again."""
    return task.attempt >= MAX_ATTEMPTS or not (
        isinstance(error, RetriedError) or is_deadlock(error)
    )


@dataclass(frozen=True, slots=True)
class ImportTasks:
    """The analysis and the application of an import, on the bucket their files are kept in."""

    files: Bucket
    metrics: WorkerMetrics | None = None

    @classmethod
    def of(cls, settings: ServiceSettings, metrics: WorkerMetrics | None = None) -> ImportTasks:
        """Open the bucket of the backups the settings name, which keeps the files in transit."""
        return cls(Bucket.of_backups(settings), metrics)

    def analyse(self, session: Session, task: Task) -> Mapping[str, Any] | None:
        """Analyse the file of the import a task names, and keep its report."""
        return self._counted(session, task, lambda: run_analysis(session, task, self.files))

    def _counted(
        self, session: Session, task: Task, run: Callable[[], Mapping[str, Any] | None]
    ) -> Mapping[str, Any] | None:
        """Run a task of an import and count its end; an analysis counts only when it fails."""
        metrics = self.metrics
        counted = None if metrics is None else counted_import(session, task)
        if metrics is None or counted is None:
            return run()
        try:
            result = run()
        except Exception as error:
            if _final(error, task):
                refused = isinstance(error, UndoneError) and isinstance(error.cause, ServiceError)
                applying = task.kind == "import_apply"
                metrics.import_ended(counted.kind, "refused" if refused and applying else "failed")
            raise
        if task.kind == "import_apply":
            ended = counted_import(session, task)
            if ended is not None and ended.applied:
                metrics.import_ended(ended.kind, "applied", ended.rows)
        return result

    def apply(self, session: Session, task: Task) -> Mapping[str, Any] | None:
        """Apply the report of the import a task names, its requester judged as it stands now."""
        if task.requested_by is None:
            msg = "an import is applied for the account that confirmed it"
            raise ValueError(msg)
        actor = actor_of(session, task.requested_by)

        def judge(session: Session, project_id: UUID, permission: str) -> None:
            require_project(session, actor, project_id, permission)

        viewer = Viewer(actor.user_id, actor.permissions)
        return self._counted(
            session, task, lambda: run_apply(session, task, self.files, viewer, judge)
        )


class ExportTask:
    """Write the file of an export, as the worker runs a task of the kind ``export``.

    The file goes to the bucket the settings name, under ``exports/``; the task keeps where.
    """

    def __init__(self, bucket: Bucket, metrics: WorkerMetrics | None = None) -> None:
        self.bucket = bucket
        self.metrics = metrics

    @classmethod
    def of(cls, settings: ServiceSettings, metrics: WorkerMetrics | None = None) -> ExportTask:
        """Write into the bucket the settings name."""
        return cls(Bucket.of_backups(settings), metrics)

    def __call__(self, session: Session, task: Task) -> Mapping[str, Any]:
        """Write the file of the export a task asks for, and give where it is kept."""
        try:
            written = run_export(session, task, self.bucket)
        except Exception as error:
            if self.metrics is not None and _final(error, task):
                self.metrics.export_ended(str(task.payload.get("kind")), "failed")
            raise
        if self.metrics is not None:
            self.metrics.export_ended(str(task.payload["kind"]), "succeeded")
        return written
