# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``make measure-core ONLY=remaining-apply``: a remaining to commit that completes many tasks.

``applyImport`` on the workbook of a remaining to commit deposits a task the worker runs, which
completes every task in one write of the tree (US-5420, #4886). The measure goes the whole way,
through the interface of the exchanges: the remaining to commit of the project measured is exported
as the export writes it, every « Jours restants » and « Débours restant » of its tabs is set to
nought — the review dated today —, the file is deposited and opened (``open_import``), analysed
(``ImportTasks.analyse``) and confirmed (``apply_import``); then the task of the application is run
and timed (``run_apply``, what the handler of the worker calls), for the manager of the project,
given the permissions the import asks. Everything holds in one transaction, rolled back: each pass
starts from the same structure and the same file. No pass warms first, as when the application took
minutes (US-5420/L1): the first pass bears the warming of the statements and of the connections. The
file is read from memory, not from the object storage; the commit is left out.

What is read (``measure.watched``), on the task of the application alone: its duration, its
statements and the longest of them, how long its locks are held, the replays of the engine counted
on ``replayed``, which every replay goes through, and the calls of ``set_lines_remaining``, one for
the whole application. Where its time goes, by the seconds inside the functions it goes through: the
structure read under the locks (``aimed``), the file analysed again against it (``analyse``), the
write (``set_lines_remaining``), and, inside the write, the lines changed and created
(``enter_lines``) and the replay (``replayed``).
"""

from dataclasses import dataclass
from io import BytesIO
from typing import TYPE_CHECKING, Any, cast

from openpyxl import load_workbook
from openpyxl.cell import Cell
from sqlalchemy.orm import Session

from measure.figures import summarise
from measure.report import Measure, Scalar
from measure.role_move import longest_note
from measure.target import MeasureError
from measure.watched import Calls, Watched, counting, watching
from waterfall.core.access_roles.interface import Actor, require_project
from waterfall.core.estimate import importing
from waterfall.core.estimate.interface import REMAINING_EXPORTER, set_lines_remaining
from waterfall.core.estimate.remaining import analysing
from waterfall.core.exchanges.interface import (
    Confirmer,
    ExportOrder,
    ImportMeans,
    ImportOpening,
    ImportRefused,
    apply_import,
    deposit,
    open_import,
    parse_head,
    read_import,
    run_apply,
)
from waterfall.core.planning.entering import enter_lines
from waterfall.core.planning.rescheduling import replayed
from waterfall.core.projects.interface import Viewer, current_day
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.identifiers import new_id
from waterfall.platform.permissions import ALL_PROJECTS_READ, PROJECT_CONSULTATIONS
from waterfall.platform.queue import TaskQueue
from waterfall.platform.tasks import BackgroundTask, Task
from waterfall.worker.exchanges import ImportTasks

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from uuid import UUID

    from measure.target import Target
    from waterfall.platform.cache import IndicatorsCache
    from waterfall.platform.database import Database
    from waterfall.platform.storage import Bucket

_KIND = "remaining"
_CLEARED = ("Jours restants", "Débours restant")
_FILE = "remaining.xlsx"
# The witness grants its accounts no access role: what the application asks of its requester, given.
_PERMISSIONS = (*PROJECT_CONSULTATIONS, "remaining.write", ALL_PROJECTS_READ)
_MILLISECOND = 1000
_NOTES = (
    (
        "the task of applyImport, what the handler of the worker calls, in process: one user, each "
        "pass rolled back, the file read from memory, without object storage, queue or commit"
    ),
    (
        "unlike the worker, whose effect is not measured: the project judged on permissions "
        "given, without the check of the account nor the reading of its permissions; the task "
        "played in the transaction of the confirmation, whose locks (deposit, import, project) it "
        "holds already; no savepoint around the task"
    ),
    (
        "the worker's session bounds neither a statement nor a wait: the bounds are those of the "
        "API requests that would wait for the locks the task holds"
    ),
    (
        "locked_ms: from the first statement that takes a lock to the end of the transaction; "
        "rows_ms: from the first write, or the first lock, of a row of a task or of a node"
    ),
    (
        "in_reading_ms, in_analysis_ms and in_write_ms follow one another under the locks; "
        "in_write_entry_ms (lines changed and created) and in_write_replay_ms are parts of "
        "in_write_ms"
    ),
)


@dataclass(frozen=True, slots=True)
class _Held:
    """The file of the pass, held in memory, read as the task reads the storage: by chunks."""

    content: bytes

    def stream(self, _key: str) -> Iterator[bytes]:
        yield self.content


def emptied(content: bytes) -> bytes:
    """Set to nought every remaining the workbook asks of a line, its other cells as they are."""
    book = load_workbook(BytesIO(content))
    for sheet in book.worksheets:
        columns: list[int] = []
        for row in sheet.iter_rows():
            if not columns:
                columns = [index for index, cell in enumerate(row) if cell.value in _CLEARED]
                continue
            for index in columns:
                # The cells asked of a line: the formula of the total under the table is left.
                cell = row[index]
                if isinstance(cell, Cell) and isinstance(cell.value, int | float):
                    cell.value = 0
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def _task(session: Session, task_id: UUID) -> Task:
    row = session.get_one(BackgroundTask, task_id)
    return Task(
        row.id, row.kind, row.payload, row.requested_by, row.correlation_id, row.attempts + 1
    )


def _confirmer(manager_id: UUID) -> Confirmer:
    """Give the manager of the project, with the permissions the import asks of him."""
    actor = Actor(manager_id, _PERMISSIONS)

    def judge(session: Session, project_id: UUID, permission: str) -> None:
        require_project(session, actor, project_id, permission)

    return Confirmer(Act(manager_id, utc_now()), Viewer(manager_id, _PERMISSIONS), judge)


@dataclass(frozen=True, slots=True)
class Confirmed:
    """The task of an application confirmed, waiting to run, and the report it applies."""

    files: Bucket
    confirmer: Confirmer
    task: Task
    report: Mapping[str, Any]
    size: int


def confirm(session: Session, target: Target, queue: TaskQueue) -> Confirmed:
    """Export, empty, deposit, analyse and confirm a remaining to commit, up to its task."""
    place, manager_id = target.place, target.manager_id
    confirmer = _confirmer(manager_id)
    order = ExportOrder(
        place.project_id,
        place.revision_id,
        place.structure_id,
        manager_id,
        None,
        current_day(confirmer.act.at),
    )
    content = emptied(REMAINING_EXPORTER.export(session, order).content)
    files = cast("Bucket", _Held(content))
    handlers = ImportTasks(files)
    upload_id = new_id()
    deposit(session, upload_id, _FILE, len(content), confirmer.act)
    opening = ImportOpening(place.project_id, _KIND, upload_id)
    opened = open_import(session, queue, opening, parse_head(_KIND, content), confirmer)
    row = read_import(session, place.project_id, opened.import_id, confirmer.viewer, utc_now())
    if row.task_id is None:
        message = "the import was opened without a task of analysis"
        raise MeasureError(message)
    handlers.analyse(session, _task(session, row.task_id))
    analysed = read_import(session, place.project_id, opened.import_id, confirmer.viewer, utc_now())
    report = analysed.report
    if analysed.status != "analysed" or report is None:
        message = f"the analysis of the remaining to commit ended {analysed.status}"
        raise MeasureError(message)
    means = ImportMeans(queue, files)
    applied = apply_import(session, means, place.project_id, opened.import_id, confirmer)
    if isinstance(applied, ImportRefused):
        message = f"the application of the remaining to commit was refused: {applied.refusal}"
        raise MeasureError(message)
    return Confirmed(files, confirmer, _task(session, applied), report, len(content))


@dataclass(frozen=True, slots=True)
class Applied:
    """What one application cost, what it counted and what its report announced."""

    watched: Watched
    reading: Calls
    analysis: Calls
    write: Calls
    entry: Calls
    replay: Calls
    report: Mapping[str, Any]
    size: int


def apply_once(database: Database, target: Target, queue: TaskQueue) -> Applied:
    """Apply a remaining to commit that empties the project, and roll everything back."""
    with Session(database.engine) as session:
        try:
            confirmed = confirm(session, target, queue)
            session.flush()
            # The task reads what it writes, as in a worker: nothing kept from the confirmation.
            session.expire_all()
            with (
                watching(session) as watched,
                counting(
                    importing.aimed, analysing.analyse, set_lines_remaining, enter_lines, replayed
                ) as calls,
            ):
                # What the handler of the worker calls (``ImportTasks.apply``), with the judge of
                # the confirmation in place of the roles of the account.
                confirmer = confirmed.confirmer
                run_apply(
                    session, confirmed.task, confirmed.files, confirmer.viewer, confirmer.judge
                )
        finally:
            session.rollback()
    reading, analysis, write, entry, replay = calls
    return Applied(
        watched, reading, analysis, write, entry, replay, confirmed.report, confirmed.size
    )


def _row(passed: Applied) -> Mapping[str, Scalar]:
    watched = passed.watched
    return {
        "total_ms": round(watched.seconds * _MILLISECOND),
        "in_reading_ms": round(passed.reading.seconds * _MILLISECOND),
        "in_analysis_ms": round(passed.analysis.seconds * _MILLISECOND),
        "in_write_ms": round(passed.write.seconds * _MILLISECOND),
        "in_write_entry_ms": round(passed.entry.seconds * _MILLISECOND),
        "in_write_replay_ms": round(passed.replay.seconds * _MILLISECOND),
        "longest_statement_ms": round(watched.longest * _MILLISECOND),
        "locked_ms": round(watched.locked * _MILLISECOND),
        "rows_ms": round(watched.rows * _MILLISECOND),
        "statements": watched.statements,
    }


def measure_remaining_apply(
    database: Database, target: Target, cache: IndicatorsCache, runs: int
) -> tuple[Measure, ...]:
    """Measure the application of a remaining that empties the project, ``runs`` passes."""
    # A queue on the Redis of the slot, which nothing reaches: a task is deposited once committed.
    queue = TaskQueue(cache.client)
    passes = [apply_once(database, target, queue) for _ in range(runs)]
    last = passes[-1]
    facts: dict[str, Scalar] = {
        "file_kib": round(last.size / 1024),
        "rows_read": int(last.report.get("read_count", 0)),
        "rows_rejected": len(last.report.get("rejected", ())),
        "tasks_completed": len(last.report.get("completed_tasks", ())),
        "set_lines_remaining_calls": last.write.count,
        "engine_replays": last.replay.count,
    }
    return (
        Measure(
            "apply a remaining to commit",
            summary=summarise([each.watched.seconds for each in passes]),
            facts=facts,
            rows=tuple(_row(each) for each in passes),
            notes=(*_NOTES, longest_note([each.watched for each in passes])),
        ),
    )
