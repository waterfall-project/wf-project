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
succeeds or fails; the rows an import applied. The count is left to the worker (``after_end``),
which makes it once the end of the task is committed: a task whose end is lost runs again, and is
counted then. A task that stalls and will be taken again is not counted until its last attempt. An
import is refused when its conditions, judged again, no longer hold (``RefusedError``); any other
failure of its application is failed. The labels are the format and the outcome, bounded names,
never the file, the project or the account.

Declared by US-1380/L1; US-1420/L1 fills the analysis and the application, US-1430/L2 the export.
"""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from waterfall.core.access_roles.interface import actor_of, reader_judge, require_project
from waterfall.core.exchanges.interface import (
    RefusedError,
    ServedJudge,
    counted_import,
    run_analysis,
    run_apply,
    run_export,
)
from waterfall.core.projects.interface import Viewer
from waterfall.core.users.interface import read_account_label
from waterfall.platform.errors import NOT_FOUND, NotFoundError
from waterfall.platform.storage import Bucket
from waterfall.worker.runner import after_end, retries

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.platform.metrics import WorkerMetrics
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.tasks import Task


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
        """Run a task of an import and count its end once committed; an analysis, if it fails."""
        metrics = self.metrics
        before = None if metrics is None else counted_import(session, task)
        if metrics is None or before is None:
            return run()
        try:
            result = run()
        except Exception as error:
            if not retries(error, task):
                outcome = "refused" if isinstance(error, RefusedError) else "failed"
                after_end(session, partial(metrics.import_ended, before.kind, outcome))
            raise
        if task.kind == "import_apply":
            after = counted_import(session, task)
            if after is not None and not before.applied and after.applied:
                after_end(session, partial(metrics.import_ended, after.kind, "applied", after.rows))
        return result

    def apply(self, session: Session, task: Task) -> Mapping[str, Any] | None:
        """Apply the report of the import a task names, its requester judged as it stands now."""
        if task.requested_by is None:
            msg = "an import is applied for the account that confirmed it"
            raise ValueError(msg)
        actor = actor_of(session, task.requested_by)

        def judge(session: Session, project_id: UUID, permission: str) -> None:
            # An account deactivated since the confirmation is refused as the reading refuses it
            # (404), like the run of an export: the import is refused, nothing applied
            # (WF-ADM-0110-A, #6288).
            account = read_account_label(session, actor.user_id)
            if account is None or not account.is_active:
                raise NotFoundError(NOT_FOUND)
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

        def judge_of(requested_by: UUID) -> ServedJudge:
            # An account deactivated since the request is refused as the reading refuses it (404):
            # the task fails and no file is written (WF-ADM-0110-A, #6262).
            account = read_account_label(session, requested_by)
            if account is None or not account.is_active:
                raise NotFoundError(NOT_FOUND)
            return reader_judge(session, actor_of(session, requested_by))

        try:
            written = run_export(session, task, self.bucket, judge_of)
        except Exception as error:
            if self.metrics is not None and not retries(error, task):
                kind = str(task.payload.get("kind"))
                after_end(session, partial(self.metrics.export_ended, kind, "failed"))
            raise
        if self.metrics is not None:
            kind = str(task.payload["kind"])
            after_end(session, partial(self.metrics.export_ended, kind, "succeeded"))
        return written
