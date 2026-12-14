# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The imports in two steps (WF-ARC-0100, WF-INTF-0080, WF-INTF-0090).

``uploadFile``, ``openImport``, ``getImport``, ``listImports``, ``abandonImport`` and
``applyImport`` (US-1420/L1); ``setImportDurationRule``, the rule of the durations of a planning
of MS Project in calendar gap, which analyses the import again (US-2000/L2). A file is deposited
whole, written to the storage under ``uploads/<upload_id>`` before its row; an import opens on it,
is analysed by the worker, then applied or abandoned. The storage is asked out of any transaction:
the head of a file is read, and parsed by its format, before the opening is judged — a workbook read
holds neither the lock of the project nor a connection (US-3190/L2, #4419) —, and a file is deleted
once the transaction that ends its import is committed (WF-DAT-0120).

Each operation of a project is guarded by ``RequiresProject`` on the visibility of the project
alone: the project exists only for who may consult it (404). The kind of an import is judged by
the exchanges (US-2660/L1, #2473): its imports exist only for who consults the function of the kind
— the planning, the estimate, the remaining to commit, the actual costs —, which a guard ahead of
the route, the same for every kind, could not tell; a list leaves the others out, a reading or a
command refuses them as unknown (404). The permission an import of a kind asks — ``planning.write``
for a planning, the format's — and the quality of contributor are judged by the exchanges with the
import itself, under its lock: an application whose requester lost them since the analysis refuses
the import for good, ``refused``, its file deleted, which a guard ahead of the route could not
write (WF-ARC-0100, #1789). An answer is built before its transaction is committed; a refusal that
leaves the import refused is answered once it is committed.
"""

from contextlib import suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException

from waterfall.api.authentication import Caller, ServicesOf, Transaction
from waterfall.api.contract.base import Text
from waterfall.api.contract.models import (
    BackgroundTaskRef,
    FileUpload,
    Import,
    ImportApply,
    ImportDetail,
    ImportDurationRule,
    ImportDurationRuleWrite,
    ImportRequest,
    ImportStatus,
    PaginationMeta,
    SortOrder,
)
from waterfall.api.evaluation import Acting, Requires, RequiresProject
from waterfall.api.lengths import announced_length
from waterfall.api.queries import Offset, inverted_period, refuse_query
from waterfall.api.tasks import task_ref
from waterfall.core.access_roles.interface import Actor, require_project
from waterfall.core.exchanges.interface import (
    KEEP_DATES,
    KEEP_DURATIONS,
    LARGEST_FILE,
    Confirmer,
    ExchangeKind,
    ImportFilters,
    ImportMeans,
    ImportOpening,
    ImportPage,
    ImportRefused,
    ImportSort,
    ImportView,
    RuleChange,
    abandon_import,
    apply_import,
    deposit,
    head_to_read,
    judge_deposit,
    judge_room,
    list_imports,
    open_import,
    parse_head,
    read_import,
    set_duration_rule,
)
from waterfall.core.projects.interface import Viewer
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import BadRequestError, PayloadTooLargeError, UnavailableError
from waterfall.platform.identifiers import new_id
from waterfall.platform.logs import get_logger
from waterfall.platform.storage import MissingObjectError
from waterfall.platform.tasks import BackgroundTask
from waterfall.platform.uploads import object_key_of

if TYPE_CHECKING:
    from starlette.types import Message

router = APIRouter(tags=["exchanges"])
logger = get_logger(__name__)

FILE_TOO_LARGE = "FILE_TOO_LARGE"
MALFORMED_REQUEST = "MALFORMED_REQUEST"
DEFAULT_LIMIT = 50
GREATEST_LIMIT = 500
# What a request that carries a file of an import may weigh besides it: its boundaries and the
# field of its use. Beyond, the file is too large, said before the body is read.
ENVELOPE = 64 * 1024
IMPORTS = "/projects/{project_id}/imports"
IMPORT_PATH = f"{IMPORTS}/{{import_id}}"
# The project the path names, visible to the caller; the kind of its imports is judged by the
# exchanges.
VISIBLE = [Depends(RequiresProject())]
# The permissions of the four kinds of an import, any of which opens the deposit of a file: a
# deposit writes to the storage, which keeps the backups too, and an account that may import nothing
# has nothing to deposit (WF-ADM-0020; #4423). The refusal names the first.
DEPOSITORS = ("planning.write", "estimate.write", "remaining.write", "actual_costs.write")


@dataclass(frozen=True, slots=True)
class Sent:
    """What a deposit carries: the file, its name as the user chose it, and its use."""

    content: bytes
    filename: str | None
    purpose: str


def _bounded(request: Request) -> Request:
    """Give the request whose body is counted as it is read: beyond the bound, 413.

    A body sent in chunks has no length to judge ahead; it is stopped as it overruns what a
    deposit may weigh, before it is all written to disk.
    """
    received = 0

    async def receive() -> Message:
        nonlocal received
        message = await request.receive()
        received += len(message.get("body", b""))
        if received > LARGEST_FILE + ENVELOPE:
            raise PayloadTooLargeError(FILE_TOO_LARGE)
        return message

    return Request(request.scope, receive)


async def sent_file(request: Request) -> Sent:
    """Read the file a deposit carries, and its use; one too large is refused unread (413).

    A body that is no form, or a form without the file or its use, is refused by the deposit
    itself (422); a form that cannot be read, as a request that cannot be (400). The body is
    bounded as it is read, with or without a length announced.
    """
    length = announced_length(request.headers)
    if length is not None and length > LARGEST_FILE + ENVELOPE:
        raise PayloadTooLargeError(FILE_TOO_LARGE)
    try:
        async with _bounded(request).form(max_files=1, max_fields=1) as form:
            purpose = form.get("purpose")
            sent = form.get("file")
            if not isinstance(sent, UploadFile):
                return Sent(b"", None, purpose if isinstance(purpose, str) else "")
            # One byte beyond the bound says the file is too large, without reading it whole.
            content = await sent.read(LARGEST_FILE + 1)
            return Sent(content, sent.filename, purpose if isinstance(purpose, str) else "")
    except MultiPartException:
        raise BadRequestError(MALFORMED_REQUEST) from None


@router.post(
    "/file-uploads",
    operation_id="uploadFile",
    status_code=201,
    dependencies=[Depends(Requires(one_of=DEPOSITORS))],
)
def post_file_upload(
    account: Caller, sent: Annotated[Sent, Depends(sent_file)], services: ServicesOf
) -> FileUpload:
    """Deposit a file for an import, in one piece, for twenty-four hours (WF-DAT-0120).

    Asked by an account that holds one of the permissions of an import at least (403 otherwise,
    the first named). Refused before anything is written, in this order: a backup, deposited by
    parts (422 ``/purpose``), a file beyond 10 MiB (413), an empty one, one without a name, with a
    name too long or holding the NUL character (422 ``/file``); then, the request valid, a deposit
    beyond the twenty an account keeps pending (409 ``pending_uploads_below_limit``), counted in a
    transaction of its own, without a lock (US-3240). The file is written to the storage, then its
    deposit recorded: a deposit is recorded once its file is there.
    """
    judge_deposit(sent.purpose, sent.filename, len(sent.content))
    with services.database.transaction() as session:
        judge_room(session, Act(account.user_id, utc_now()))
    filename = sent.filename or ""
    upload_id = new_id()
    key = object_key_of(upload_id)
    services.backups.put(key, sent.content)
    try:
        with services.database.transaction() as session:
            kept = deposit(
                session, upload_id, filename, len(sent.content), Act(account.user_id, utc_now())
            )
            deposited = FileUpload.model_validate(
                {
                    "upload_id": kept.upload_id,
                    "purpose": "import",
                    "filename": kept.filename,
                    "size_bytes": kept.size_bytes,
                    "uploaded_at": kept.uploaded_at,
                    "expires_at": kept.expires_at,
                    "backup_taken_at": None,
                }
            )
    except BaseException:
        # No row keeps the object: it goes (a process that dies between the two leaves it to the
        # purge, US-1420/L2).
        with suppress(UnavailableError, MissingObjectError):
            services.backups.remove(key)
        raise
    # Said once the deposit is committed, under the correlation of the request: the import that
    # opens on it names the deposit, so that a search by the import finds this line (WF-OBS-0020).
    logger.info("upload.deposited", upload_id=str(upload_id), size_bytes=deposited.size_bytes)
    return deposited


def confirmer_of(actor: Actor) -> Confirmer:
    """Give the caller as the exchanges judge it: now, its permissions, and its evaluation."""

    def judge(session: Session, project_id: UUID, permission: str) -> None:
        require_project(session, actor, project_id, permission)

    return Confirmer(Act(actor.user_id, utc_now()), Viewer(actor.user_id, actor.permissions), judge)


def _commands(view: ImportView) -> list[dict[str, Any]]:
    return [
        {
            "command": command.command,
            "is_available": command.is_available,
            "missing_conditions": list(command.missing_conditions),
        }
        for command in view.commands
    ]


def _listed(view: ImportView) -> dict[str, Any]:
    """Give what the list says of an import: its opening and where it stands."""
    return {
        "import_id": view.import_id,
        "kind": view.kind,
        "filename": view.filename,
        "structure_id": view.structure_id,
        "revision_id": view.revision_id,
        "period_from": view.period_from,
        "period_to": view.period_to,
        "status": view.status,
        "created_at": view.created_at,
        "expires_at": view.expires_at,
    }


def _report(view: ImportView) -> dict[str, Any] | None:
    """Give the report of an import, the keys an analysis may not have written nil or empty.

    The analysis of a planning of MS Project writes its unit constants and its calendar gap
    (US-2000/L2). A report analysed before ``unit_constants`` (#2580) or ``calendar_gap`` (#2977),
    or by the code that precedes them during an update (WF-DAT-0140), lacks a key the contract
    requires, as the reports of the other kinds do: it is read as the constants and the calendars
    of the file not differing. The analysis of an extraction writes ``unknown_wbs_elements``
    (#3966); a report of another kind, or analysed before it, is read without an unknown element.
    """
    if view.report is None:
        return None
    return {
        "unit_constants": None,
        "calendar_gap": None,
        "unknown_wbs_elements": [],
        **view.report,
    }


def detailed(session: Session, view: ImportView) -> ImportDetail:
    """Describe an import as reading it does: with its report, its last task and its commands.

    The task is read, not required: the purge of the background tasks deletes one at the end of the
    retention of its result, and an import of the witness never had one, so ``task`` is null for
    either (WF-DAT-0080-A, US-3250).
    """
    task = None if view.task_id is None else session.get(BackgroundTask, view.task_id)
    return ImportDetail.model_validate(
        {
            **_listed(view),
            "report": _report(view),
            "task": None if task is None else task_ref(task),
            "available_commands": _commands(view),
        }
    )


# The columns a sort of the list names; none, the latest opened first.
type ImportColumn = Literal["created_at", "kind", "filename", "status", "period_from", "period_to"]


class ImportQuery(BaseModel):
    """The parameters of ``listImports`` the service reads typed: filters, sort and kind."""

    kind: ExchangeKind | None = None
    status: ImportStatus | None = None
    filename: Annotated[Text | None, Field(min_length=1, max_length=255)] = None
    from_instant: Annotated[AwareDatetime | None, Field(alias="from")] = None
    to_instant: Annotated[AwareDatetime | None, Field(alias="to")] = None
    sort_by: ImportColumn | None = None
    sort_order: SortOrder = SortOrder.asc


def imports_page(
    query: Annotated[ImportQuery, Query()],
    limit: Annotated[int, Query(ge=1, le=GREATEST_LIMIT)] = DEFAULT_LIMIT,
    offset: Offset = 0,
) -> ImportPage:
    """Read the page of the list of the imports: how many, from which, which, in what order.

    The nature, the state, the name of the file and the date of the opening retain the imports, the
    column sorts them; a period whose end precedes its start is refused (422).
    """
    refuse_query(inverted_period(query.from_instant, query.to_instant))
    status = None if query.status is None else query.status.value
    filters = ImportFilters(status, query.filename, query.from_instant, query.to_instant)
    sort = ImportSort(query.sort_by, descending=query.sort_order is SortOrder.desc)
    return ImportPage(limit, offset, query.kind, filters, sort)


@router.get(IMPORTS, operation_id="listImports", dependencies=VISIBLE, response_model=None)
def get_imports(
    project_id: UUID,
    actor: Acting,
    session: Transaction,
    page: Annotated[ImportPage, Depends(imports_page)],
) -> dict[str, Any]:
    """Give a page of the imports of a project the caller reads, the latest opened first.

    Those of the kinds the caller consults alone, counted as listed (WF-INTF-0080, #2473); with
    ``kind``, those of that kind alone, counted as listed (US-4260, #6132).
    """
    viewer = Viewer(actor.user_id, actor.permissions)
    read = list_imports(session, project_id, viewer, page, utc_now())
    meta = PaginationMeta(limit=page.limit, offset=page.offset, total=read.total)
    return {
        "items": [
            Import.model_validate(_listed(view)).model_dump(mode="json", exclude_unset=True)
            for view in read.views
        ],
        "meta": meta.model_dump(),
    }


@router.post(
    IMPORTS,
    operation_id="openImport",
    dependencies=VISIBLE,
    status_code=202,
    response_model_exclude_unset=True,
)
def post_import(
    project_id: UUID, body: ImportRequest, actor: Acting, services: ServicesOf
) -> ImportDetail:
    """Open an import of a deposited file, and deposit its analysis for the worker (202).

    The head of the file is read from the storage and parsed by its format before the transaction
    that judges the opening under the lock of the project, which waits neither for the storage nor
    for a workbook opened; it judges the deposit again, and the head as its format parsed it.
    """
    confirmer = confirmer_of(actor)
    opening = ImportOpening(
        project_id,
        body.kind.value,
        body.upload_id.root,
        None if body.structure_id is None else body.structure_id.root,
        None if body.period_from is None else body.period_from.root,
        None if body.period_to is None else body.period_to.root,
    )
    with services.database.transaction() as session:
        where = head_to_read(session, opening.upload_id, opening.kind, confirmer.act)
    head = None
    if where is not None:
        with suppress(MissingObjectError):
            head = parse_head(opening.kind, services.backups.head(where.object_key, where.length))
    with services.database.transaction() as session:
        view = open_import(session, services.queue, opening, head, confirmer)
        opened = detailed(session, view)
    logger.info(
        "import.opened",
        import_id=str(view.import_id),
        upload_id=str(opening.upload_id),
        task_id=str(view.task_id),
        status=view.status,
    )
    return opened


@router.get(
    IMPORT_PATH,
    operation_id="getImport",
    dependencies=VISIBLE,
    response_model_exclude_unset=True,
)
def get_import(
    project_id: UUID, import_id: UUID, actor: Acting, session: Transaction
) -> ImportDetail:
    """Give an import, its report in codes, its last task and the commands of its reader.

    An import of a kind the caller does not consult is unknown to it (404, #2473).
    """
    viewer = Viewer(actor.user_id, actor.permissions)
    return detailed(session, read_import(session, project_id, import_id, viewer, utc_now()))


@router.delete(IMPORT_PATH, operation_id="abandonImport", dependencies=VISIBLE, status_code=204)
def delete_import(
    project_id: UUID, import_id: UUID, actor: Acting, session: Transaction, services: ServicesOf
) -> Response:
    """Abandon an import: the project unchanged, its file deleted once committed (204)."""
    abandon_import(session, project_id, import_id, confirmer_of(actor), services.backups)
    return Response(status_code=204)


@router.post(
    f"{IMPORT_PATH}/apply",
    operation_id="applyImport",
    dependencies=VISIBLE,
    status_code=202,
    response_model_exclude_unset=True,
)
def post_application(
    project_id: UUID,
    import_id: UUID,
    body: ImportApply,
    actor: Acting,
    services: ServicesOf,
) -> BackgroundTaskRef:
    """Deposit the application of an import for the worker, judged again (202).

    Refused for good — the report rejects the file, a condition of the opening lacks, the requester
    lost the right to apply it —, the import is written ``refused`` and committed, then the refusal
    is answered (WF-ARC-0100).
    """
    del body
    means = ImportMeans(services.queue, services.backups)
    with services.database.transaction() as session:
        outcome = apply_import(session, means, project_id, import_id, confirmer_of(actor))
        answer = (
            outcome
            if isinstance(outcome, ImportRefused)
            else task_ref(session.get_one(BackgroundTask, outcome))
        )
    if isinstance(answer, ImportRefused):
        raise answer.refusal
    logger.info(
        "import.apply_requested", import_id=str(import_id), task_id=str(answer.task_id.root)
    )
    return answer


@router.put(
    f"{IMPORT_PATH}/duration-rule",
    operation_id="setImportDurationRule",
    dependencies=VISIBLE,
    response_model=None,
)
def put_duration_rule(
    project_id: UUID,
    import_id: UUID,
    body: ImportDurationRuleWrite,
    actor: Acting,
    services: ServicesOf,
) -> JSONResponse:
    """Set the rule of the durations of an import in calendar gap (WF-INTF-0080).

    Another rule than the report's analyses the import again, its task deposited for the worker
    (202); the same one gives the import back as it stands (200). The answer is built before the
    transaction is committed.
    """
    rule = KEEP_DATES if body.duration_rule is ImportDurationRule.keep_dates else KEEP_DURATIONS
    change = RuleChange(project_id, import_id, rule)
    with services.database.transaction() as session:
        view = set_duration_rule(session, services.queue, change, confirmer_of(actor))
        answer = detailed(session, view).model_dump(mode="json", by_alias=True, exclude_unset=True)
    return JSONResponse(answer, status_code=202 if view.status == "analysing" else 200)
