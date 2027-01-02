# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The revisions of a project and their structures (FBS-4.1).

``listRevisions``, ``getRevision`` — with, for a marked revision, what it keeps of the reference
(``snapshot``, US-1500) —, ``abandonRevision`` and ``listCostStructures`` (US-0960);
``createRevision`` and ``markRevision``, which submit their task to the worker and answer 202
with it, which ``getBackgroundTask`` follows (US-0970, EP-45 US-4910/L2, WF-ARC-0090).

Each names the project and is judged by ``RequiresProject``: the permission of the function of
the revisions and the quality of the caller on the project (WF-ADM-0110, WF-PRJ-0060). The
history, a revision and its structures are read by whoever consults the revisions, or one of the
three grids, whose banner reads them to open a grid and choose the base of a comparison
(``READERS``, US-2320, WF-REV-0080); what a marked revision keeps of the reference (``snapshot``)
is read by whoever consults the revisions alone: the rates, the roles, the calendars and the
categories it keeps are guarded elsewhere by ``cost_settings.read`` and its peers, which a reader of
a grid need not hold. The inflation rate and the win probability of a revision are described, in
every answer that carries one, to the holder of ``project_settings.read`` alone, which guards them
on the project (US-5450). A revision is opened by a contributor holding the permission to manage
them, and marked or abandoned by a project manager holding the permission of that action, a
structuring action of its own (WF-ADM-0100). These keep ``CONSULT`` first: a reader of a grid who
does not consult the revisions is refused them as before, by a 404.
"""

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from waterfall.api.actors import actor_ref
from waterfall.api.authentication import Caller, ServicesOf, Transaction
from waterfall.api.contract.models import (
    BackgroundTaskRef,
    CostStructure,
    PaginationMeta,
    Revision,
    RevisionCreate,
    RevisionMark,
    RevisionStatus,
    RevisionUpdate,
)
from waterfall.api.evaluation import Acting, RequiresProject
from waterfall.api.grid_readers import GRID_READERS
from waterfall.api.queries import Offset, Search, listed
from waterfall.api.tasks import task_ref
from waterfall.api.wire import money_of
from waterfall.core.estimate.interface import (
    BranchAmount,
    KeptReference,
    Stamp,
    amendment_amounts,
    kept_reference,
)
from waterfall.core.projects.interface import CommandAvailability, Viewer
from waterfall.core.revisions.interface import (
    KEPT,
    MarkingRequest,
    RevisionAsked,
    RevisionDescribed,
    RevisionFilters,
    RevisionPage,
    RevisionToAbandon,
    RevisionView,
    StructureView,
    abandon_revision,
    list_cost_structures,
    list_revisions,
    read_revision,
    request_revision,
    submit_marking,
    update_revision_description,
)
from waterfall.core.users.interface import Author, read_authors
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.tasks import BackgroundTask

router = APIRouter(tags=["revisions"])

CONSULT = "revisions.read"
# The permissions one at least of which a reading of the history, of a revision or of its
# structures asks for: that of the revisions, or that of one of the three grids, which read them in
# their banner. The first is judged when the caller holds none: a 404, as before (US-2320).
READERS = (CONSULT, *GRID_READERS)
# What guards on the project the inflation rate and the win probability a revision keeps.
SETTINGS = "project_settings.read"
MANAGE = "revisions.write"
ABANDON = "revision_abandon"
MARK = "revision_mark"
DEFAULT_LIMIT = 50
GREATEST_LIMIT = 500
REVISIONS = "/projects/{project_id}/revisions"
REVISION = f"{REVISIONS}/{{revision_id}}"
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _plain(value: Decimal) -> str:
    """Write a decimal as the contract's examples do, without a useless zero: ``0.03``."""
    return format(value.normalize(), "f")


def _commands(commands: tuple[CommandAvailability, ...]) -> list[dict[str, Any]]:
    return [
        {
            "command": command.command,
            "is_available": command.is_available,
            "missing_conditions": list(command.missing_conditions),
        }
        for command in commands
    ]


def amount_body(amount: BranchAmount | None) -> dict[str, Any] | None:
    """Write the amount of a differential as the contract does (``AmendmentAmount``), signed."""
    if amount is None:
        return None
    return {
        "total": money_of(amount.total),
        "by_cost_type": [
            {
                "cost_type_id": each.cost_type_id,
                "label": each.label,
                "amount": money_of(each.amount),
            }
            for each in amount.by_cost_type
        ],
    }


def amounts_of(
    session: Session, project_id: UUID, revision_id: UUID, views: Sequence[StructureView]
) -> dict[UUID, BranchAmount]:
    """Compute, by the service, the amount of each differential not merged among the views.

    The amount of the other kinds is null (``CostStructure.amount``, US-4940): they are not asked.
    """
    asked = [view.structure_id for view in views if view.kind == "amendment" and not view.is_merged]
    return amendment_amounts(session, project_id, revision_id, asked)


def structure_body(view: StructureView, amount: BranchAmount | None = None) -> dict[str, Any]:
    """Write a cost structure as the contract does (``CostStructure``), with its commands.

    ``amount`` is that of a differential not merged, computed by the caller (``amounts_of``); the
    other structures have none.
    """
    return CostStructure.model_validate(
        {
            "structure_id": view.structure_id,
            "revision_id": view.revision_id,
            "kind": view.kind,
            "label": view.label,
            "planning_start_on": view.planning_start_on,
            "is_merged": view.is_merged,
            # Whether a differential not merged, or an own estimate not consumed, is up to date,
            # null for any other (US-3050, EP-30); whether an own estimate is pruned, null for
            # any other structure.
            "is_up_to_date": view.is_up_to_date,
            # The instant since which it is out of date, null for any structure that is not, and
            # for one out of date since before the service kept it (US-4230, #5975).
            "out_of_date_since": view.out_of_date_since,
            "is_pruned": view.is_pruned,
            # The amount of a differential not merged, null for any other structure (US-4940).
            "amount": amount_body(amount),
            "available_commands": _commands(view.commands),
            "lock_version": view.lock_version,
            # The risk of an own estimate, null for the other kinds: always returned (#4467).
            "risk_id": view.risk_id,
        }
    ).model_dump(mode="json", exclude_unset=True)


def _audit(stamp: Stamp, authors: Mapping[UUID, Author]) -> dict[str, Any]:
    """Describe the audit an image keeps, its authors named as they are today."""
    created, updated = stamp.created_by, stamp.updated_by
    return {
        "created_at": stamp.created_at,
        "created_by": actor_ref(None if created is None else authors.get(created)),
        "updated_at": stamp.updated_at,
        "updated_by": actor_ref(None if updated is None else authors.get(updated)),
    }


def snapshot(session: Session, kept: KeptReference) -> dict[str, Any]:
    """Describe what a marked revision keeps of the reference (``RevisionSnapshot``, WF-REV-0030).

    Every field as it was at the marking; the authors, accounts, named as they are today.
    """
    stamps = [each.stamp for each in (*kept.resource_roles, *kept.calendars, *kept.cost_categories)]
    authors = read_authors(
        session,
        {
            author
            for stamp in stamps
            for author in (stamp.created_by, stamp.updated_by)
            if author is not None
        },
    )
    roles = [
        {
            "resource_role_id": role.resource_role_id,
            "code": role.code,
            "label": role.label,
            "org_node_id": role.org_node_id,
            "org_node_label": role.org_node_label,
            "cost_category_id": role.cost_category_id,
            "cost_category_label": role.cost_category_label,
            "calendar_id": role.calendar_id,
            "calendar_label": role.calendar_label,
            "capacity": {
                "monthly_hours": _plain(role.monthly_hours),
                "headcount": _plain(role.headcount),
            },
            "is_active": role.stamp.is_active,
            "audit": _audit(role.stamp, authors),
            "lock_version": role.stamp.lock_version,
        }
        for role in kept.resource_roles
    ]
    calendars = [
        {
            "calendar_id": calendar.calendar_id,
            "label": calendar.label,
            "weekly_hours": {day: _plain(calendar.weekly_hours.of(day)) for day in DAYS},
            "is_default": calendar.is_default,
            "is_active": calendar.stamp.is_active,
            "audit": _audit(calendar.stamp, authors),
            "lock_version": calendar.stamp.lock_version,
        }
        for calendar in kept.calendars
    ]
    categories = [
        {
            "cost_category_id": category.cost_category_id,
            "code": category.code,
            "label": category.label,
            "cost_type_id": category.cost_type_id,
            "cost_type_label": category.cost_type_label,
            "cost_type_kind": category.cost_type_kind,
            "cost_type_is_active": category.cost_type_is_active,
            "accounting_code": category.accounting_code,
            "is_active": category.stamp.is_active,
            "audit": _audit(category.stamp, authors),
            "lock_version": category.stamp.lock_version,
        }
        for category in kept.cost_categories
    ]
    rates = [
        {
            "cost_category_id": rate.cost_category_id,
            "year": rate.year,
            "amount": money_of(rate.amount),
        }
        for rate in kept.hourly_rates
    ]
    return {
        "employed_reference": {
            "resource_roles": roles,
            "calendars": calendars,
            "cost_categories": categories,
            "hourly_rates": rates,
        }
    }


def _settings(view: RevisionView) -> dict[str, str]:
    """Write what a revision keeps of the settings of its project, or follows of them."""
    return {
        "inflation_rate": _plain(view.inflation_rate),
        "win_probability": _plain(view.win_probability),
    }


def described(
    session: Session,
    views: list[RevisionView],
    reader: Viewer,
    snapshots: Mapping[UUID, dict[str, Any]] | None = None,
) -> list[Revision]:
    """Describe revisions as the contract does, their authors named as they are today.

    The inflation rate and the win probability are described to the holder of
    ``project_settings.read`` alone, and absent, never null, for any other ``reader``: the
    permission that guards them on the project guards them here (US-5450, #3768). So for every
    response that carries a revision, a write's included.

    ``snapshots`` what each marked revision ``getRevision`` reads keeps of the reference, by
    revision: omitted for the others, the current one and every revision of a list or a write.
    """
    snapshots = snapshots or {}
    wanted = {
        author
        for view in views
        for author in (view.created_by, view.updated_by)
        if author is not None
    }
    authors = read_authors(session, wanted)
    settings = SETTINGS in reader.permissions
    return [
        Revision.model_validate(
            {
                "revision_id": view.revision_id,
                "project_id": view.project_id,
                "version_name": view.version_name,
                "description": view.description,
                "status": view.status,
                "marked_at": view.marked_at,
                "is_reference": view.is_reference,
                "reference_year": view.reference_year,
                **(_settings(view) if settings else {}),
                # Omitted, never null, without one (WF-REV-0030, WF-PRJ-0100).
                **(
                    {}
                    if view.activity is None
                    else {"activity": {"code": view.activity.code, "label": view.activity.label}}
                ),
                "source_revision_id": view.source_revision_id,
                "source_version_name": view.source_version_name,
                # The course of the differentials, as the revisions read it (US-4250, #5976).
                "differentials": [
                    {
                        "lineage_id": each.lineage_id,
                        "structure_id": each.structure_id,
                        "label": each.label,
                        "created_revision_id": each.created_revision_id,
                        "outcome": each.outcome,
                        "ended_revision_id": each.ended_revision_id,
                    }
                    for each in view.differentials
                ],
                "available_commands": _commands(view.commands),
                "audit": {
                    "created_at": view.created_at,
                    "created_by": actor_ref(
                        None if view.created_by is None else authors.get(view.created_by)
                    ),
                    "updated_at": view.updated_at,
                    "updated_by": actor_ref(
                        None if view.updated_by is None else authors.get(view.updated_by)
                    ),
                },
                "lock_version": view.lock_version,
                **(
                    {"snapshot": snapshots[view.revision_id]}
                    if view.revision_id in snapshots
                    else {}
                ),
            }
        )
        for view in views
    ]


def viewer_of(actor: Acting) -> Viewer:
    """Give the caller as the modules of the projects read it: its account and its permissions."""
    return Viewer(actor.user_id, actor.permissions)


def revision_filters(
    *, status: Annotated[str | None, Query()] = None, search: Search = None
) -> RevisionFilters:
    """Read the filters of the history: the statuses named, a text searched."""
    named = listed("status", status, RevisionStatus)
    return RevisionFilters(
        statuses=None if named is None else frozenset(each.value for each in named),
        search=search,
    )


def page_of(
    limit: Annotated[int, Query(ge=1, le=GREATEST_LIMIT)] = DEFAULT_LIMIT,
    offset: Offset = 0,
) -> RevisionPage:
    """Read the page asked for: fifty revisions from the latest, unless said otherwise."""
    return RevisionPage(limit, offset)


@router.get(
    REVISIONS,
    operation_id="listRevisions",
    dependencies=[Depends(RequiresProject(one_of=READERS))],
    response_model=None,
)
def get_revisions(
    project_id: UUID,
    actor: Acting,
    session: Transaction,
    filters: Annotated[RevisionFilters, Depends(revision_filters)],
    page: Annotated[RevisionPage, Depends(page_of)],
) -> dict[str, Any]:
    """Give a page of the history of a project, the latest revision first (WF-REV-0070)."""
    reader = viewer_of(actor)
    read = list_revisions(session, project_id, reader, filters, page)
    meta = PaginationMeta(limit=page.limit, offset=page.offset, total=read.total)
    items = described(session, read.revisions, reader)
    return {
        "items": [item.model_dump(mode="json", exclude_unset=True) for item in items],
        "meta": meta.model_dump(),
    }


@router.post(
    REVISIONS,
    operation_id="createRevision",
    dependencies=[Depends(RequiresProject(CONSULT, MANAGE))],
    status_code=202,
    response_model_exclude_unset=True,
)
def post_revision(
    project_id: UUID,
    body: RevisionCreate,
    account: Caller,
    session: Transaction,
    services: ServicesOf,
) -> BackgroundTaskRef:
    """Deposit the opening of the current revision of a project for the worker (WF-REV-0010).

    Judged under the lock of the project, nothing deposited if refused; the task is written in the
    transaction of the request, and deposited once it is committed (WF-ARC-0090, US-4910/L2). The
    body's ``apply_rate_update`` accepts the update of the rates the proposal would present at
    the rate of the reference (WF-REV-0060, #1764); its ``description`` is kept on the revision,
    which its marking takes up (#2171): both travel with the task.
    """
    act = Act(account.user_id, utc_now())
    description = None if body.description is None else body.description.root
    asked = RevisionAsked(description, apply_rate_update=bool(body.apply_rate_update))
    task_id = request_revision(session, services.queue, project_id, act, asked)
    return task_ref(session.get_one(BackgroundTask, task_id))


@router.get(
    REVISION,
    operation_id="getRevision",
    dependencies=[Depends(RequiresProject(one_of=READERS))],
    response_model_exclude_unset=True,
)
def get_revision(
    project_id: UUID, revision_id: UUID, actor: Acting, session: Transaction
) -> Revision:
    """Give a revision of a project, with the commands its reader holds on it (WF-REV-0090).

    A marked revision with what it keeps of the reference (``snapshot``, WF-REV-0030), to whoever
    consults the revisions: a reader of a grid alone reads it without, the values it keeps being
    guarded elsewhere (US-2320). The current one follows the reference, and has none.
    """
    reader = viewer_of(actor)
    view = read_revision(session, project_id, revision_id, reader)
    kept: dict[UUID, dict[str, Any]] = {}
    if view.status == "marked" and CONSULT in actor.permissions:
        kept[view.revision_id] = snapshot(session, kept_reference(session, project_id, revision_id))
    return described(session, [view], reader, kept)[0]


@router.patch(
    REVISION,
    operation_id="updateRevision",
    dependencies=[Depends(RequiresProject(CONSULT, MANAGE))],
    response_model_exclude_unset=True,
)
def patch_revision(
    project_id: UUID,
    revision_id: UUID,
    body: RevisionUpdate,
    actor: Acting,
    session: Transaction,
) -> Revision:
    """Write the description of the current revision, and nothing else (WF-REV-0090, #5182).

    Under ``revisions.write`` and the counter read (412); refused on a marked revision (409
    ``revision_draft``). The revision is answered as ``getRevision`` reads it, without its snapshot.
    """
    act = Act(actor.user_id, utc_now())
    description = None if body.description is None else body.description.root
    written = RevisionDescribed(description, body.lock_version.root)
    update_revision_description(session, project_id, revision_id, written, act)
    reader = viewer_of(actor)
    view = read_revision(session, project_id, revision_id, reader)
    return described(session, [view], reader)[0]


@router.delete(
    REVISION,
    operation_id="abandonRevision",
    dependencies=[Depends(RequiresProject(CONSULT, ABANDON, manager=True))],
    status_code=204,
)
def delete_revision(
    project_id: UUID,
    revision_id: UUID,
    lock_version: Annotated[int, Query(ge=0, le=2147483647)],
    actor: Acting,
    session: Transaction,
) -> Response:
    """Abandon the current revision of a project at the counter read; its rows are deleted."""
    act = Act(actor.user_id, utc_now())
    abandoned = RevisionToAbandon(revision_id, lock_version)
    abandon_revision(session, project_id, abandoned, act, viewer_of(actor))
    return Response(status_code=204)


def marking_request(project_id: UUID, revision_id: UUID, body: RevisionMark) -> MarkingRequest:
    """Read the marking asked for: the revision of the path, the name, the counter read."""
    # A description absent keeps the one given at the creation; a null one clears it (#2171).
    sent = None if body.description is None else body.description.root
    description = sent if "description" in body.model_fields_set else KEPT
    return MarkingRequest(
        project_id, revision_id, body.version_name, description, body.lock_version.root
    )


@router.post(
    f"{REVISION}/mark",
    operation_id="markRevision",
    dependencies=[Depends(RequiresProject(CONSULT, MARK, manager=True))],
    status_code=202,
    response_model_exclude_unset=True,
)
def post_marking(
    request: Annotated[MarkingRequest, Depends(marking_request)],
    actor: Acting,
    session: Transaction,
    services: ServicesOf,
) -> BackgroundTaskRef:
    """Deposit the marking of the current revision for the worker, and say where it stands.

    Judged under the lock of the revision at the counter read, nothing deposited if refused; the
    task is written in the transaction of the request, and deposited once it is committed.
    """
    act = Act(actor.user_id, utc_now())
    task_id = submit_marking(session, services.queue, request, act, viewer_of(actor))
    return task_ref(session.get_one(BackgroundTask, task_id))


@router.get(
    f"{REVISION}/structures",
    operation_id="listCostStructures",
    dependencies=[Depends(RequiresProject(one_of=READERS))],
    response_model=None,
)
def get_structures(
    project_id: UUID, revision_id: UUID, actor: Acting, session: Transaction
) -> list[dict[str, Any]]:
    """Give the structures of a revision, the main one first, with their commands (WF-REV-0100)."""
    views = list_cost_structures(session, project_id, revision_id, viewer_of(actor))
    amounts = amounts_of(session, project_id, revision_id, views)
    return [structure_body(view, amounts.get(view.structure_id)) for view in views]
