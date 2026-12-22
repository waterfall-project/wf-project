# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The exports: the exporters a module registers, the task that runs one, and its result.

An exporter gives the file of a kind of export, its type and its name, which the worker deposits
under ``exports/<task_id>.<ext>`` (EP-06, "Les exports"). The exchanges find the one of a kind
(``ExportKind``) in their registry, filled by the module that serves it at the import of its
interface — the planning for ``ms_project_schedule`` and ``task_tree_image`` (US-1430, US-1440),
EP-07 and EP-09 for theirs, the estimate for the monthly breakdown tables of a project
(``spending_detail``, ``workload_detail``, US-4270/L1), which the order hands the parameters of the
reading the screen presented (``ExportReading``), and the portfolio for the detail of its
aggregated workload (``portfolio_workload_detail``, US-4270/L2), which has neither project nor
revision: its exporter is a ``PortfolioExporter``, handed the parameters of the reading
(``PortfolioExportReading``) and the account that asked. ``request_export`` and
``request_portfolio_export`` deposit the task (``requestExport``, ``requestPortfolioExport``), the
worker runs it through ``run_export``, and ``result_of`` and ``consumed`` serve its file once
(``getBackgroundTaskResult``).

Declared by US-1380/L1; US-1430/L2 fills the mechanics. The purge of the exports whose file nobody
downloaded is US-1420/L2's.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any, Literal, Protocol, cast, runtime_checkable
from uuid import UUID

from waterfall.core.projects.interface import current_day
from waterfall.core.revisions.interface import (
    MAIN,
    list_cost_structures,
    read_revision,
    structure_facts,
)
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
# ``/kind``, ``request_portfolio_export`` asks it (US-4270).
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
# The permission of the reading each kind of export gives, the one place that names it: it judges
# the file when it is asked — the command of the revision of a kind of a project asks for it, and a
# refusal names it (WF-CYC-0110); the route of the portfolio asks for it —, when the task of the
# portfolio runs, and when the file is served, judged again then (WF-ADM-0110, #6164).
EXPORT_PERMISSIONS: Mapping[ExportKind, str] = {
    "ms_project_schedule": "planning.read",
    "estimate": "estimate.read",
    "remaining": "remaining.read",
    "task_tree_image": "planning.read",
    # The monthly breakdown tables of a project, under the permission of their readings (US-4270).
    "spending_detail": "estimate.read",
    "workload_detail": "estimate.read",
    # The reading of the aggregated workload, ``getPortfolioWorkload`` (US-4270/L2).
    "portfolio_workload_detail": "portfolio_workload.read",
}
# The command of a revision that judges each kind of export of a project (``RevisionCommand``),
# listed to whoever holds the permission of the kind.
EXPORT_COMMANDS: Mapping[ExportKind, str] = {
    "ms_project_schedule": "export_planning",
    "estimate": "export_estimate",
    "remaining": "export_remaining",
    "task_tree_image": "export_task_tree_image",
    "spending_detail": "export_estimate",
    "workload_detail": "export_estimate",
}
# The kinds that export a reading of the project, recomputed from the parameters it was read with:
# they are asked with them (``ExportRequest.reading``), refused without at ``/reading``.
READ_KINDS: frozenset[ExportKind] = frozenset({"spending_detail", "workload_detail"})
# The kinds of an export of the portfolio, without project nor revision, which
# ``requestPortfolioExport`` asks: it refuses any other at ``/kind`` (US-4270/L2).
PORTFOLIO_KINDS: frozenset[ExportKind] = frozenset({"portfolio_workload_detail"})
# The key of the result of a task ``export`` that says its file is gone — downloaded to the end, or
# expired — and its link with it.
CONSUMED = "consumed"
PERMISSION_MISSING = "PERMISSION_MISSING"
TASK_SUCCEEDED = "task_succeeded"
# The key of the payload that names the project: not ``project_id``, which makes the project wait
# for the task (``project_task_pending``) — an export reads, and blocks no write.
PROJECT = "project"
# The kind whose export may be filtered to what a differential designates, and the key of the
# payload that says it, written for a filtered export alone (``ExportRequest.filtered``, US-4950).
FILTERED_KIND: ExportKind = "estimate"
FILTERED = "filtered"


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
    another kind (US-4270); ``filtered`` an estimate of a differential exported filtered to what
    it designates (US-4950).
    """

    project_id: UUID
    revision_id: UUID
    structure_id: UUID
    requested_by: UUID
    depth: int | None
    review_date: date | None
    reading: ExportReading | None = None
    filtered: bool = False


@dataclass(frozen=True, slots=True)
class PortfolioExportReading:
    """The parameters of ``getPortfolioWorkload`` an export of the portfolio repeats, as asked.

    ``states`` empty for the default, the projects in progress; ``as_of`` none for the current day
    of the reading; ``org_node_id`` none for every role (``PortfolioExportRequest``, US-4270/L2).
    The states are the values of the parameter (``ProjectState``), which the reading judges. The
    horizon and the threshold are always given: their defaults are those of the view, in the API.
    """

    states: tuple[str, ...]
    as_of: date | None
    org_node_id: UUID | None
    horizon_months: int
    under_load_threshold: Decimal

    def written(self) -> dict[str, Any]:
        """Give the reading as the payload of a task keeps it, the threshold as its text."""
        return {
            "states": list(self.states),
            "as_of": None if self.as_of is None else self.as_of.isoformat(),
            "org_node_id": None if self.org_node_id is None else str(self.org_node_id),
            "horizon_months": self.horizon_months,
            "under_load_threshold": str(self.under_load_threshold),
        }

    @classmethod
    def kept(cls, written: Mapping[str, Any]) -> PortfolioExportReading:
        """Read the reading the payload of a task of the portfolio keeps."""
        as_of = written["as_of"]
        node = written["org_node_id"]
        return cls(
            states=tuple(written["states"]),
            as_of=None if as_of is None else date.fromisoformat(as_of),
            org_node_id=None if node is None else UUID(node),
            horizon_months=int(written["horizon_months"]),
            under_load_threshold=Decimal(written["under_load_threshold"]),
        )


@dataclass(frozen=True, slots=True)
class PortfolioExportOrder:
    """What an export of the portfolio is asked of: the reading, and the account that asks.

    The exporter reads the portfolio as that account may read it when the task runs, not as it could
    when it asked (WF-ADM-0110).
    """

    requested_by: UUID
    reading: PortfolioExportReading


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


@runtime_checkable
class PortfolioExporter(Protocol):
    """What gives the file of a kind of export of the portfolio, for the task ``export``.

    It reads in a transaction frozen at its first read, as an ``Exporter`` does, and judges the
    account that asked as it stands then (US-4270/L2).
    """

    def export_portfolio(self, session: Session, order: PortfolioExportOrder) -> ExportedFile:
        """Give the file of an export of the portfolio, writing nothing."""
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
    filtered: bool = False


@dataclass(frozen=True, slots=True)
class ExportResult:
    """Where the file of an export lies, and how it is given: its key, its name, its type."""

    object_key: str
    filename: str
    media_type: str


class ServedJudge(Protocol):
    """What judges the caller again when the file of an export is served (WF-ADM-0110).

    Given the permission of the reading the kind exports (``EXPORT_PERMISSIONS``) and the project
    the export is of, none for one of the portfolio; it refuses as that reading refuses, or lets
    the file be served. The permissions are evaluated above the exchanges.
    """

    def __call__(self, permission: str, project_id: UUID | None, /) -> None:
        """Refuse the caller who may no longer read what the export gives, or let it pass."""
        ...


# The exporter of each kind of export, in the order of their registration.
_EXPORTERS: Registry[tuple[ExportKind, Exporter | PortfolioExporter]] = Registry(
    "exchanges.exporters"
)


def register_exporter(
    kind: ExportKind, exporter: Exporter | PortfolioExporter
) -> Callable[[], None]:
    """Add the exporter of a kind of export; give its withdrawal; refused if the kind has one.

    The exporter of a kind of the portfolio is a ``PortfolioExporter``, that of a kind of a project
    an ``Exporter``; one registered under the other's kind is refused.
    """
    if (kind in PORTFOLIO_KINDS) != isinstance(exporter, PortfolioExporter):
        msg = f"the exporter of the kind {kind} does not fit its nature"
        raise ValueError(msg)
    if kind in exporters():
        msg = f"the kind {kind} has an exporter already"
        raise ValueError(msg)
    return _EXPORTERS.register((kind, exporter))


def exporters() -> Mapping[ExportKind, Exporter | PortfolioExporter]:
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
    reading itself refuses, the task does, when it runs (US-4270). An export filtered is refused at
    ``/filtered`` (422) for another kind than the estimate, before anything is read, and once the
    structure is found, for one that is no differential not merged — the main structure, the own
    estimate of a risk —, which designates nothing against a base (WF-INTF-0110; US-4950). Nothing
    is written but the task, which makes no project wait.
    """
    if asked.kind not in EXPORT_COMMANDS:
        raise UnprocessableError(
            VALIDATION_FAILED, fields=(FieldError("/kind", VALIDATION_FAILED),)
        )
    if asked.kind in READ_KINDS and asked.reading is None:
        raise UnprocessableError(
            VALIDATION_FAILED, fields=(FieldError("/reading", VALIDATION_FAILED),)
        )
    if asked.filtered and asked.kind != FILTERED_KIND:
        raise _not_filtered()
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
    if asked.filtered:
        facts = structure_facts(session, project_id, structure_id, lock=False)
        if not facts.is_differential or facts.is_merged:
            raise _not_filtered()
    if EXPORT_COMMANDS[asked.kind] not in {each.command for each in revision.commands}:
        missing = EXPORT_PERMISSIONS[asked.kind]
        raise ForbiddenError(PERMISSION_MISSING, {"missing_permission": missing})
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
    if asked.filtered:
        # Written for a filtered export alone: the payload of a whole one is as it was.
        payload[FILTERED] = True
    return submit(session, queue, "export", viewer.user_id, payload)


def _not_filtered() -> UnprocessableError:
    """Give the refusal of an export asked filtered that cannot be (422 ``/filtered``)."""
    return UnprocessableError(
        VALIDATION_FAILED, fields=(FieldError("/filtered", VALIDATION_FAILED),)
    )


def request_portfolio_export(
    session: Session,
    queue: TaskQueue,
    kind: ExportKind,
    reading: PortfolioExportReading,
    requested_by: UUID,
) -> UUID:
    """Deposit the task of an export of the portfolio, without project nor revision; give it.

    A kind of a project is refused at ``/kind`` (422). No revision judges it: the caller is judged
    by the permission of the reading it exports before it asks (``requestPortfolioExport``), and
    again, with the scope it reads, by the exporter when the task runs (WF-ADM-0110). Nothing is
    written but the task, which makes no project wait (US-4270/L2).
    """
    if kind not in PORTFOLIO_KINDS:
        raise UnprocessableError(
            VALIDATION_FAILED, fields=(FieldError("/kind", VALIDATION_FAILED),)
        )
    payload = {"kind": kind, "reading": reading.written()}
    return submit(session, queue, "export", requested_by, payload)


def _project_order(task: Task, requested_by: UUID) -> ExportOrder:
    """Read the order of an export of a project its task keeps."""
    payload = task.payload
    review_date = payload["review_date"]
    return ExportOrder(
        project_id=UUID(payload[PROJECT]),
        revision_id=UUID(payload["revision_id"]),
        structure_id=UUID(payload["structure_id"]),
        requested_by=requested_by,
        depth=payload["depth"],
        review_date=None if review_date is None else date.fromisoformat(review_date),
        reading=ExportReading.kept(payload.get("reading")),
        filtered=bool(payload.get(FILTERED, False)),
    )


def run_export(
    session: Session, task: Task, bucket: Bucket, judge_of: Callable[[UUID], ServedJudge]
) -> Mapping[str, Any]:
    """Write the file of an export under ``exports/<task_id>.<ext>``, in the task's transaction.

    The account that asked is judged again first, as it stands when the task runs, by the rule that
    judges the file when it is served (``judge_of`` gives it, ``EXPORT_PERMISSIONS``): one that may
    no longer read what the export gives fails the task with that refusal, no file written
    (WF-ADM-0110). The ``judge_of`` of the worker also keeps the account active, whatever the kind
    of export; ``_judge_requester`` repeats that for the exporter of the workload detail of the
    portfolio, which may be called outside ``run_export``.

    The exporter of the kind gives the file, reading in a frozen transaction of its own
    (``frozen_reading``: a structure, its tree and its links as they stood together, #2679), and
    the task keeps where it lies; an exporter of the portfolio is given the reading the task keeps
    and the account that asked (US-4270/L2). The object is written before the transaction commits:
    a task run again writes the same key.
    """
    payload = task.payload
    requested_by = task.requested_by
    if requested_by is None:
        message = "an export is asked by an account"
        raise ValueError(message)
    kind: ExportKind = payload["kind"]
    exporter = exporters()[kind]
    project = payload.get(PROJECT)
    judge_of(requested_by)(EXPORT_PERMISSIONS[kind], None if project is None else UUID(project))
    with frozen_reading(session) as frozen:
        if kind in PORTFOLIO_KINDS:
            # Fitted to its nature when it was registered (``register_exporter``).
            order = PortfolioExportOrder(
                requested_by, PortfolioExportReading.kept(payload["reading"])
            )
            made = cast("PortfolioExporter", exporter).export_portfolio(frozen, order)
        else:
            made = cast("Exporter", exporter).export(frozen, _project_order(task, requested_by))
    key = f"{EXPORTS_PREFIX}{task.task_id}{PurePosixPath(made.filename).suffix}"
    bucket.put(key, made.content, made.media_type)
    return {"object_key": key, "filename": made.filename, "media_type": made.media_type}


def has_file(result: Mapping[str, Any] | None) -> bool:
    """Tell whether the result of a task ``export`` that succeeded still has a file to download."""
    return result is not None and not result.get(CONSUMED)


def result_of(
    session: Session, task_id: UUID, requested_by: UUID, judge: ServedJudge
) -> ExportResult:
    """Give where the file of an export that succeeded lies, unless it was consumed.

    A task of another account, or one that gives no file — another kind, or an export whose file
    was downloaded or expired — does not exist for the caller (404). The caller is then judged again
    by ``judge``, as it stands now, on the permission of the reading the kind exports and the
    project of the export: a right withdrawn since the request refuses the file, as the reading
    refuses it (WF-ADM-0110, #6164), whatever the state of the task. An export that has not
    succeeded has no file yet (409 ``task_succeeded``, WF-ARC-0090).
    """
    row = read_task(session, task_id, requested_by)
    if row is None or row.kind != "export":
        raise NotFoundError(NOT_FOUND)
    payload = row.payload
    project = payload.get(PROJECT)
    kind: ExportKind = payload["kind"]
    judge(EXPORT_PERMISSIONS[kind], None if project is None else UUID(project))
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
