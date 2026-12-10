# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The exports: the exporters a module registers, the task that runs one, and its result.

An exporter gives the file of a kind of export, its type and its name, which the worker deposits
under ``exports/<task_id>.<ext>`` (EP-06, "Les exports"). The exchanges find the one of a kind
(``ExportKind``) in their registry, filled by the module that serves it at the import of its
interface — the planning for ``ms_project_schedule`` and ``task_tree_image`` (US-1430, US-1440),
EP-07 and EP-09 for theirs, the estimate for the monthly breakdown tables of a project
(``spending_detail``, ``workload_detail``, US-4270/L1), which the order hands the parameters of the
reading the screen presented (``ExportReading``). ``request_export`` deposits the task
(``requestExport``), the worker runs it through ``run_export``, and ``result_of`` and ``consumed``
serve its file once (``getBackgroundTaskResult``).

Declared by US-1380/L1; US-1430/L2 fills the mechanics. The purge of the exports whose file nobody
downloaded is US-1420/L2's.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any, Literal, Protocol
from uuid import UUID

from waterfall.core.projects.interface import current_day
from waterfall.core.revisions.interface import MAIN, list_cost_structures, read_revision
from waterfall.platform.database import frozen_reading, utc_now
from waterfall.platform.errors import (
    NOT_FOUND,
    STATE_FORBIDS_OPERATION,
    VALIDATION_FAILED,
    ConflictError,
    FieldError,
    ForbiddenError,
    NotFoundError,
    UnprocessableError,
)
from waterfall.platform.registry import Registry
from waterfall.platform.tasks import BackgroundTask, read_task, submit

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import Viewer
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.storage import Bucket
    from waterfall.platform.tasks import Task

# The kinds of an export, as the contract says them (``ExportKind``). The detail of the aggregated
# workload of the portfolio has no revision, and no command of one: ``request_export`` refuses it at
# ``/kind`` (US-4270).
type ExportKind = Literal[
    "ms_project_schedule",
    "estimate",
    "remaining",
    "task_tree_image",
    "spending_detail",
    "workload_detail",
    "portfolio_workload_detail",
]

# The exports live in the bucket the settings name, under this prefix (EP-06, "Ce que le cadrage
# décide").
EXPORTS_PREFIX = "exports/"
# The command of a revision that judges each kind of export (``RevisionCommand``), and the
# permission that command asks for, which a refusal names (WF-CYC-0110).
EXPORT_COMMANDS: Mapping[ExportKind, tuple[str, str]] = {
    "ms_project_schedule": ("export_planning", "planning.read"),
    "estimate": ("export_estimate", "estimate.read"),
    "remaining": ("export_remaining", "remaining.read"),
    "task_tree_image": ("export_task_tree_image", "planning.read"),
    # The monthly breakdown tables of a project, under the permission of their readings (US-4270).
    "spending_detail": ("export_estimate", "estimate.read"),
    "workload_detail": ("export_estimate", "estimate.read"),
}
# The kinds that export a reading of the project, recomputed from the parameters it was read with:
# they are asked with them (``ExportRequest.reading``), refused without at ``/reading``.
READ_KINDS: frozenset[ExportKind] = frozenset({"spending_detail", "workload_detail"})
# The key of the result of a task ``export`` that says its file is gone — downloaded to the end, or
# expired — and its link with it.
CONSUMED = "consumed"
PERMISSION_MISSING = "PERMISSION_MISSING"
TASK_SUCCEEDED = "task_succeeded"
# The key of the payload that names the project: not ``project_id``, which makes the project wait
# for the task (``project_task_pending``) — an export reads, and blocks no write.
PROJECT = "project"


@dataclass(frozen=True, slots=True)
class ExportReading:
    """The parameters of the reading a monthly breakdown table exports, as the screen asked them.

    Those of ``getProjectSpending`` and ``getProjectWorkload``, the revision apart, which the order
    names (``ExportRequest.reading``); each reading ignores the parameters it does not take:
    ``payment_delays`` and ``subproject_id`` the workload, ``org_node_id`` the spending projection.
    ``subproject_id`` is ``unassigned`` or the identifier of a subproject as the query writes it,
    none for the whole project; ``basis`` is the value of the parameter (``Basis``).
    """

    basis: str
    payment_delays: bool = False
    subproject_id: str | None = None
    org_node_id: UUID | None = None

    def written(self) -> dict[str, Any]:
        """Give the reading as the payload of a task keeps it."""
        return {
            "basis": self.basis,
            "payment_delays": self.payment_delays,
            "subproject_id": self.subproject_id,
            "org_node_id": None if self.org_node_id is None else str(self.org_node_id),
        }

    @classmethod
    def kept(cls, written: Mapping[str, Any] | None) -> ExportReading | None:
        """Read the reading a payload keeps; none for a task without (another kind, or before)."""
        if written is None:
            return None
        node = written.get("org_node_id")
        return cls(
            basis=written["basis"],
            payment_delays=bool(written.get("payment_delays", False)),
            subproject_id=written.get("subproject_id"),
            org_node_id=None if node is None else UUID(node),
        )


@dataclass(frozen=True, slots=True)
class ExportOrder:
    """What an export is asked of: the revision, its structure, and the account that asks.

    ``depth`` is the level an image of the task tree keeps (null, the whole depth), and the account
    names the language of a header; ``review_date`` is the one of a remaining to commit (EP-09);
    ``reading`` the parameters of the reading a monthly breakdown table exports, as asked, none for
    another kind (US-4270).
    """

    project_id: UUID
    revision_id: UUID
    structure_id: UUID
    requested_by: UUID
    depth: int | None
    review_date: date | None
    reading: ExportReading | None = None


@dataclass(frozen=True, slots=True)
class ExportedFile:
    """The file of an export: its content, its type and the name it is downloaded under."""

    content: bytes
    media_type: str
    filename: str


class Exporter(Protocol):
    """What gives the file of a kind of export, for the task ``export``.

    It reads in a transaction frozen at its first read (``REPEATABLE READ``, read only), beside
    that of the task: what commits while it reads is not seen (#2679).
    """

    def export(self, session: Session, order: ExportOrder) -> ExportedFile:
        """Give the file of an export, writing nothing."""
        ...


@dataclass(frozen=True, slots=True)
class ExportAsked:
    """What ``requestExport`` asks: the kind, the revision, its structure and the kind's options."""

    kind: ExportKind
    revision_id: UUID
    structure_id: UUID | None
    depth: int | None
    review_date: date | None
    reading: ExportReading | None = None


@dataclass(frozen=True, slots=True)
class ExportResult:
    """Where the file of an export lies, and how it is given: its key, its name, its type."""

    object_key: str
    filename: str
    media_type: str


# The exporter of each kind of export, in the order of their registration.
_EXPORTERS: Registry[tuple[ExportKind, Exporter]] = Registry("exchanges.exporters")


def register_exporter(kind: ExportKind, exporter: Exporter) -> Callable[[], None]:
    """Add the exporter of a kind of export; give its withdrawal; refused if the kind has one."""
    if kind in exporters():
        msg = f"the kind {kind} has an exporter already"
        raise ValueError(msg)
    return _EXPORTERS.register((kind, exporter))


def exporters() -> Mapping[ExportKind, Exporter]:
    """Give the exporter of each kind of export registered, by kind."""
    return dict(_EXPORTERS.entries())


def request_export(
    session: Session, queue: TaskQueue, project_id: UUID, asked: ExportAsked, viewer: Viewer
) -> UUID:
    """Deposit the task of an export, under the command ``export_*`` of its revision; give it.

    The revision is the project's, and so is the structure, the main one by default, or 404. The
    command of the kind lacks no condition: it is listed to whoever holds the permission to consult
    the function and absent otherwise, which is refused naming that permission (403). The review
    date of a remaining to commit is the day of the request unless it is named. A kind without a
    command of a revision — the portfolio's — is refused at ``/kind``, a monthly breakdown table of
    the project without its reading at ``/reading`` (422), before anything is read. What the
    reading itself refuses, the task does, when it runs (US-4270). Nothing is written but the task,
    which makes no project wait.
    """
    if asked.kind not in EXPORT_COMMANDS:
        raise UnprocessableError(
            VALIDATION_FAILED, fields=(FieldError("/kind", VALIDATION_FAILED),)
        )
    if asked.kind in READ_KINDS and asked.reading is None:
        raise UnprocessableError(
            VALIDATION_FAILED, fields=(FieldError("/reading", VALIDATION_FAILED),)
        )
    revision = read_revision(session, project_id, asked.revision_id, viewer)
    structures = list_cost_structures(session, project_id, asked.revision_id, viewer)
    if asked.structure_id is None:
        named = [each.structure_id for each in structures if each.kind == MAIN]
    else:
        named = [
            each.structure_id for each in structures if each.structure_id == asked.structure_id
        ]
    if not named:
        raise NotFoundError(NOT_FOUND)
    structure_id = named[0]
    command, permission = EXPORT_COMMANDS[asked.kind]
    if command not in {each.command for each in revision.commands}:
        raise ForbiddenError(PERMISSION_MISSING, {"missing_permission": permission})
    review_date = asked.review_date
    if asked.kind == "remaining" and review_date is None:
        review_date = current_day(utc_now())
    payload: dict[str, Any] = {
        PROJECT: project_id,
        "kind": asked.kind,
        "revision_id": asked.revision_id,
        "structure_id": structure_id,
        "depth": asked.depth,
        "review_date": review_date,
    }
    if asked.kind in READ_KINDS and asked.reading is not None:
        # Kept for the kinds that read it alone, another ignoring it: its payload is as it was.
        payload["reading"] = asked.reading.written()
    return submit(session, queue, "export", viewer.user_id, payload)


def run_export(session: Session, task: Task, bucket: Bucket) -> Mapping[str, Any]:
    """Write the file of an export under ``exports/<task_id>.<ext>``, in the task's transaction.

    The exporter of the kind gives the file, reading in a frozen transaction of its own
    (``frozen_reading``: a structure, its tree and its links as they stood together, #2679), and
    the task keeps where it lies. The object is written before the transaction commits: a task run
    again writes the same key.
    """
    payload = task.payload
    if task.requested_by is None:
        message = "an export is asked by an account"
        raise ValueError(message)
    kind: ExportKind = payload["kind"]
    review_date = payload["review_date"]
    order = ExportOrder(
        project_id=UUID(payload[PROJECT]),
        revision_id=UUID(payload["revision_id"]),
        structure_id=UUID(payload["structure_id"]),
        requested_by=task.requested_by,
        depth=payload["depth"],
        review_date=None if review_date is None else date.fromisoformat(review_date),
        reading=ExportReading.kept(payload.get("reading")),
    )
    with frozen_reading(session) as frozen:
        made = exporters()[kind].export(frozen, order)
    key = f"{EXPORTS_PREFIX}{task.task_id}{PurePosixPath(made.filename).suffix}"
    bucket.put(key, made.content, made.media_type)
    return {"object_key": key, "filename": made.filename, "media_type": made.media_type}


def has_file(result: Mapping[str, Any] | None) -> bool:
    """Tell whether the result of a task ``export`` that succeeded still has a file to download."""
    return result is not None and not result.get(CONSUMED)


def result_of(session: Session, task_id: UUID, requested_by: UUID) -> ExportResult:
    """Give where the file of an export that succeeded lies, unless it was consumed.

    A task of another account, or one that gives no file — another kind, or an export whose file
    was downloaded or expired — does not exist for the caller (404); an export that has not
    succeeded has no file yet (409 ``task_succeeded``, WF-ARC-0090).
    """
    row = read_task(session, task_id, requested_by)
    if row is None or row.kind != "export":
        raise NotFoundError(NOT_FOUND)
    if row.status != "succeeded":
        raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": TASK_SUCCEEDED})
    kept = row.result
    if kept is None or not has_file(kept):
        raise NotFoundError(NOT_FOUND)
    return ExportResult(kept["object_key"], kept["filename"], kept["media_type"])


def consumed(session: Session, task_id: UUID) -> None:
    """Mark the result of an export consumed, once its last byte is sent (WF-DAT-0120)."""
    row = session.get(BackgroundTask, task_id)
    if row is not None and row.result is not None:
        row.result = {**row.result, CONSUMED: True}
