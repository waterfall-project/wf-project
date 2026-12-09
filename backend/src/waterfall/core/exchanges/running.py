# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tasks of an import, run by the worker in their one transaction, private to the module.

The analysis reads the file from the storage, then the format analyses it against the structure
aimed at — the current revision's, or the last marked one's when the application creates the
revision —, in a transaction frozen at its first read (``frozen_reading``, #2679), writing nothing
but the report, which then awaits its decision twenty-four hours (WF-ARC-0100). The application
reads the file and the format prepares it — reads it into its model (#2582, #2739) —, then, under
the lock of the import, of the current revision and of the project, judges again the requester — the
permission of the kind and the quality of contributor, as they stand now —, the state of the project
and the conditions of the kind; refused, the import is ``refused``. It then creates the current
revision if there is none, by the rules of ``createRevision`` (``open_revision_by_task``,
WF-INTF-0090), judges under the lock of the structure it writes that it is the one the report
read (``import_structure_unchanged``, US-3210) — refused otherwise —, and the format applies the
report with the model prepared to the structure, under its lock: a refusal of the format, or
anything that breaks, fails the import. Applied, the import is
inscribed in the journal (WF-SEC-0030); the undo history receives nothing (WF-IHM-0110). The file is
deleted once the transaction is committed, whatever the end. The file is read and prepared before
any lock is taken: nothing slow is done under a lock (python.md). A file the format refuses at the
preparation fails the import where its application failed it before (#2582), once the import is
judged again.

Either fails by ``UndoneError``: the worker undoes the work of the task — nothing of the project
written (WF-INTF-0080) —, then writes the end of the import in its place, ``failed`` or
``refused``, and fails the task with its cause. A worker stopped during either leaves the
database unchanged, the import where it stood; the task runs again from the start (WF-ARC-0090).
So is a file the storage does not give — out of reach at the opening of the stream or in the middle
of it —: the import stays as it stands, its file in place, and the task runs again by its attempts;
spent, the import is ``failed`` and the task names the component (US-3260). Only a file gone fails
the import at once.
"""

from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING, Any
from uuid import UUID

from waterfall.core.exchanges.judgments import (
    IMPORT_KEY,
    KEEP_DATES,
    KEEP_DURATIONS,
    REPORT_LIFETIME,
    REVISION_KEY,
    FormJudgment,
    ImportTarget,
    Judge,
    Standing,
    judge_import,
    judge_own_estimate_import,
    judge_state,
)
from waterfall.core.exchanges.records import (
    aimed_by,
    end_without_writing,
    locked_import,
    remove_once_committed,
)
from waterfall.core.exchanges.states import rule_of
from waterfall.core.exchanges.tables import ImportReport
from waterfall.core.exchanges.unchanged import counter_read, hold_written, judge_unchanged
from waterfall.core.projects.interface import (
    lock_project,
    project_code,
    project_facts,
    project_label,
)
from waterfall.core.revisions.interface import (
    open_revision_by_task,
    revision_draft,
)
from waterfall.core.users.interface import inscribed_actor
from waterfall.platform.audit import (
    Act,
    AuditObject,
    AuditProject,
    AuditRevision,
    Inscription,
    record,
)
from waterfall.platform.database import frozen_reading, utc_now
from waterfall.platform.errors import ServiceError
from waterfall.platform.logs import bind_logging
from waterfall.platform.storage import MissingObjectError, unavailable
from waterfall.platform.tasks import RetriedError, UndoneError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from sqlalchemy.orm import Session

    from waterfall.core.exchanges.interface.imports import Format
    from waterfall.core.exchanges.judgments import DurationRule
    from waterfall.core.projects.interface import Viewer
    from waterfall.platform.storage import Bucket
    from waterfall.platform.tasks import Task

    # What finds the format of a kind of import, ``None`` if no module serves the kind.
    type Formats = Callable[[str], Format[Any, Any] | None]


@dataclass(frozen=True, slots=True)
class Requester:
    """The account that confirmed an import, as it stands when the task runs, and its judge."""

    viewer: Viewer
    judge: Judge


def _content(files: Bucket, key: str, import_id: UUID, status: str) -> bytes:
    """Read the file of an import whole from the storage, by chunks: 10 MiB at most.

    Only a file that is no longer there fails the import (``MissingObjectError``); any other error
    of the reading — the opening of the stream or the chunks, which the platform does not all say
    (#4427) — is the storage out of reach: the import stays as it stands, its file in place,
    and the task runs again, failing on its last attempt with the component named (US-3260).
    """
    try:
        return b"".join(files.stream(key))
    except MissingObjectError as error:
        raise _undone(error, import_id, status, files) from error
    except Exception as error:
        raise _stalled(unavailable(), import_id, status, files) from error


def _format(formats: Formats, kind: str) -> Format[Any, Any]:
    """Give the format of a kind; one withdrawn since the opening fails the task (500)."""
    form = formats(kind)
    if form is None:
        msg = f"no format serves the kind {kind} any more"
        raise LookupError(msg)
    return form


def analyse(
    session: Session, task: Task, files: Bucket, formats: Formats
) -> Mapping[str, Any] | None:
    """Analyse the file of the import a task names, and keep its report for its decision.

    An import that no longer awaits this analysis — abandoned meanwhile, or of a later task — is
    left as it stands, nothing written. The format reads in a transaction of its own, frozen at its
    first read: the structure, its tree and its links as they stood together (#2679), and the
    counter of the structure with them, which the application compares (US-3210). What is read
    before the block — the row of the import, its revision and structure aimed at — is the import's
    own, not the project's: it is read in the session of the task, which the block cannot see, to
    decide whether to analyse at all, and the format reads the project only inside the block. The
    report is written under the lock of the import, read again under it: an abandonment that came
    during the analysis wins. An analysis that fails — the file gone, the format refusing or
    breaking — fails the import, its file deleted; a storage that does not answer does not
    (US-3260).
    """
    import_id = UUID(task.payload[IMPORT_KEY])
    row = session.get(ImportReport, import_id)
    if row is None or row.status != "analysing" or row.task_id != task.task_id:
        return None
    bind_logging(
        project_id=str(row.project_id), import_id=str(import_id), upload_id=str(row.upload_id)
    )
    revision = task.payload.get(REVISION_KEY)
    aimed = None if revision is None else UUID(revision)
    target = ImportTarget(row.project_id, aimed, row.structure_id, duration_rule=_rule(row))
    try:
        form = _format(formats, row.kind)
        content = _content(files, row.object_key, import_id, "analysing")
        with frozen_reading(session) as frozen:
            report = dict(form.analyse(frozen, target, content))
            # The counter of the structure read, in the same frozen transaction (US-3210).
            counter = counter_read(frozen, target) if form.scope == "structure" else None
    except UndoneError:
        raise
    except Exception as error:
        raise _undone(error, import_id, "analysing", files) from error
    row = locked_import(session, import_id)
    if row is None or row.status != "analysing" or row.task_id != task.task_id:
        return None
    now = utc_now()
    row.report = report
    # The rule the report was computed under, kept only for a report in calendar gap (US-2000).
    row.duration_rule = rule_of(report)
    row.structure_lock_version = counter
    row.status = "analysed"
    row.analysed_at = now
    row.expires_at = now + REPORT_LIFETIME
    session.flush()
    return None


def _rule(row: ImportReport) -> DurationRule:
    """Give the rule of the durations an import is analysed and applied under (US-2000)."""
    return KEEP_DATES if row.duration_rule == KEEP_DATES else KEEP_DURATIONS


class RefusedError(UndoneError):
    """An import refused when it was applied: its conditions, judged again, no longer hold.

    The import ends ``refused``; any other failure of the application is an ``UndoneError`` that
    ends it ``failed``, a refusal of the rules of the format included (US-4420).
    """


def _undone(error: Exception, import_id: UUID, status: str, files: Bucket) -> UndoneError:
    """Fail an import that stands ``status`` with its task, once the work of the task is undone."""

    def trace(session: Session) -> None:
        end_without_writing(session, import_id, status, "failed", files)

    return UndoneError(error, trace)


def _stalled(error: Exception, import_id: UUID, status: str, files: Bucket) -> RetriedError:
    """Leave an import as it stands, its task to run again; on its last attempt, fail it."""

    def trace(session: Session) -> None:
        end_without_writing(session, import_id, status, "failed", files)

    return RetriedError(error, trace)


def _refusal(error: Exception, import_id: UUID, files: Bucket) -> RefusedError:
    """Refuse an import being applied with its task: the conditions judged again failed it."""

    def trace(session: Session) -> None:
        end_without_writing(session, import_id, "applying", "refused", files)

    return RefusedError(error, trace)


def apply(
    session: Session, task: Task, files: Bucket, formats: Formats, requester: Requester
) -> Mapping[str, Any] | None:
    """Apply the report of the import a task names, judged again, in the transaction of the task.

    An import that no longer awaits this application is left as it stands, nothing written. The
    format prepares the file before the first lock (#2582, #2739).
    """
    import_id = UUID(task.payload[IMPORT_KEY])
    found = session.get(ImportReport, import_id)
    if found is None or found.status != "applying" or found.task_id != task.task_id:
        return None
    bind_logging(
        project_id=str(found.project_id), import_id=str(import_id), upload_id=str(found.upload_id)
    )
    try:
        content = _content(files, found.object_key, import_id, "applying")
        form = _format(formats, found.kind)
        prepared = _Prepared.of(form, content)
    except UndoneError:
        raise
    except Exception as error:
        raise _undone(error, import_id, "applying", files) from error
    row = locked_import(session, import_id)
    if row is None or row.status != "applying" or row.task_id != task.task_id:
        return None
    try:
        # The report applies as analysed: under the rule it was computed under (US-2000).
        target = replace(_judged(session, row, form, requester, task), duration_rule=_rule(row))
    except ServiceError as refusal:
        raise _refusal(refusal, import_id, files) from refusal
    except Exception as error:
        raise _undone(error, import_id, "applying", files) from error
    act = Act(task.requested_by, utc_now())
    try:
        form.apply(session, target, prepared.model(), row.report or {}, act)
    except Exception as error:
        raise _undone(error, import_id, "applying", files) from error
    row.status = "applied"
    row.applied_at = act.at
    row.revision_id = target.revision_id
    row.structure_id = target.structure_id
    session.flush()
    _inscribe(session, row, act)
    remove_once_committed(session, files, row.object_key)
    return None


@dataclass(frozen=True, slots=True)
class _Prepared:
    """The model a format read a file into, or the error it raised instead."""

    read: Any
    refusal: ServiceError | None

    @classmethod
    def of(cls, form: Format[Any, Any], content: bytes) -> _Prepared:
        """Have a format read a file, holding no lock; keep its refusal for the application.

        A refusal of the file (``FILE_FORMAT_UNREADABLE``, a ``ServiceError``) waits for the
        import to be judged again, as when applying read the file under the locks (#2582): the
        project turned terminal refuses the import. Any other error is a defect of the format: it
        fails the import at once, as the reading of the file from the storage does.
        """
        try:
            return cls(form.prepare(content), None)
        except ServiceError as refusal:
            return cls(None, refusal)

    def model(self) -> Any:
        """Give the model read, or raise again the refusal of the preparation."""
        if self.refusal is not None:
            raise self.refusal
        return self.read


def _judged(
    session: Session, row: ImportReport, form: Format[Any, Any], requester: Requester, task: Task
) -> ImportTarget:
    """Judge an import again as its task runs, then give what it writes; or raise the refusal.

    The requester's reading of the kind, then its permission, and its quality of contributor first,
    as they stand now (WF-ARC-0100); then, under the lock of the current revision, then of the
    project — the order of the locks of EP-04 —, the state of the project, and the revision created
    if there is none, under its own rules; then, under the lock of the structure written, that it is
    the one the report read (US-3210); then the conditions of the kind on what it writes.
    """
    project_id = row.project_id
    requester.judge(session, project_id, form.reading)
    requester.judge(session, project_id, form.permission)
    if form.scope != "structure":
        standing = Standing(project_id, lock_project(session, project_id), form.scope)
        target = ImportTarget(
            project_id,
            None,
            None,
            task.task_id,
            import_id=row.id,
            period_from=row.period_from,
            period_to=row.period_to,
        )
        judge_import(
            session,
            standing,
            requester.viewer,
            FormJudgment(partial(form.judge, session, target), form.judged_first),
            task.task_id,
        )
        return target
    current = project_facts(session, project_id).current_revision_id
    if current is not None:
        revision_draft(session, project_id, current)
    facts = lock_project(session, project_id)
    if facts.current_revision_id != current:
        # A revision marked or opened between the two reads: judged as it stands under the lock.
        current = facts.current_revision_id
        if current is not None:
            revision_draft(session, project_id, current)
    # A format judged first sees the revision as it stands, possibly none: it reads the project.
    provisional = ImportTarget(project_id, current, None, task.task_id, import_id=row.id)
    judge_state(
        session,
        Standing(project_id, facts, form.scope),
        requester.viewer,
        task.task_id,
        partial(form.judge, session, provisional) if form.judged_first else None,
    )
    opened = current is None
    if opened:
        # The opening shares the lock of the reference while this one holds the lock of the
        # project, against the order "reference, then project" (#2510). Safe as long as no holder
        # of the reference waits for the lock of a project (``share_reference``): the change that
        # redates locks only the structures of the current revisions and those revisions, and this
        # project has none.
        # It is not shared before the project's: a write of the planning never locks the reference,
        # and whether the import opens the revision is known only under the lock of the project.
        act = Act(task.requested_by, utc_now())
        current = open_revision_by_task(session, project_id, act, task.task_id)
    target = ImportTarget(
        project_id, current, aimed_by(session, row, current), task.task_id, import_id=row.id
    )
    _judge_unchanged(session, row, None if opened else target.structure_id)
    judge_own_estimate_import(session, target)
    if not form.judged_first:
        form.judge(session, target)
    return target


def _judge_unchanged(session: Session, row: ImportReport, written: UUID | None) -> None:
    """Judge again, under the lock of the structure written, that it is the one the report read.

    The structure is locked as the format's write locks it, after the revision and the project:
    a write of its tree waits for the task, or the task for it, and sees what it did (US-3210).
    ``written`` is ``None`` for the revision the task opened itself, which is not compared.
    """
    if written is not None:
        hold_written(session, row.project_id, written)
    judge_unchanged(session, row, written)


def _inscribe(session: Session, row: ImportReport, act: Act) -> None:
    """Inscribe the application of an import in the journal: it, its revision, its project.

    The revision of an import is the current one, which bears no name yet (WF-SEC-0030).
    """
    label = project_label(session, row.project_id)
    named = (
        None
        if label is None
        else AuditProject(row.project_id, project_code(session, row.project_id), label)
    )
    revision = None if row.revision_id is None else AuditRevision(row.revision_id, None)
    audited = AuditObject("import", row.id, row.filename, revision)
    actor = inscribed_actor(session, act.author)
    params = {"import_kind": row.kind}
    record(session, Inscription("import_apply", actor, audited, act.at, named, params))
