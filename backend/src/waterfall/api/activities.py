# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activities of the installation (FBS-3.1, WF-REF-0200).

``listActivities``, ``createActivity``, ``updateActivity`` and ``setActivityActivation``.

The active activities are read by whoever consults the cost settings (``cost_settings.read``), or
creates a project (``project_create``), or modifies the settings of a project
(``project_settings.write``): whoever chooses the activity of a project reads its code and its label
without reading any rate (decision of the author of 2026-12-06, #1745). The list is not that of a
project: ``project_settings.write`` opens it for any account one of whose roles grants it, and no
quality on a project is asked (#6029). A caller who holds none of the three is refused by 404, as
for a list that does not exist. The deactivated activities — ``include_inactive``, ``is_active``
false — and every write ask for the permission to change the cost settings
(``cost_settings.write``, WF-REF-0150, WF-ADM-0100): a list so asked, without it, is refused by 403
before it reads. The commands of an activity are those of a caller who may change the cost
settings; the others have none.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends

from waterfall.api.authentication import Caller, Transaction
from waterfall.api.contract.models import (
    Activity,
    ActivityUpdate,
    ActivityWrite,
    PaginationMeta,
    SortOrder,
)
from waterfall.api.cost_types import (
    CHANGE,
    WRITE,
    ActivationBody,
    audit,
    commands,
    kept_states,
    page_of,
)
from waterfall.api.evaluation import Acting, Requires, RequiresForInactive
from waterfall.api.queries import Search
from waterfall.core.cost_settings.interface import (
    ActivityDraft,
    ActivityFilters,
    ActivitySort,
    ActivityView,
    Page,
    create_activity,
    list_activities,
    set_activity_activation,
    update_activity,
)
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

router = APIRouter(tags=["reference"])

# One at least of them, the first refused to a caller who holds none (404, as for a list that does
# not exist): the permission to consult the cost settings, or one of the two that choose the
# activity of a project.
READERS = ("cost_settings.read", "project_create", "project_settings.write")
READ = [Depends(Requires(one_of=READERS)), Depends(RequiresForInactive(CHANGE))]


def activity(view: ActivityView) -> Activity:
    """Describe an activity as the contract does."""
    return Activity.model_validate(
        {
            "activity_id": view.activity_id,
            "code": view.code,
            "label": view.label,
            "is_active": view.is_active,
            "available_commands": commands(view.commands),
            "audit": audit(view),
            "lock_version": view.audit.lock_version,
        }
    )


def activity_sort(
    sort_by: Literal["code", "label", "is_active"] = "code",
    sort_order: SortOrder = SortOrder.asc,
) -> ActivitySort:
    """Read the sort the table of the activities asks for: the code unless said otherwise."""
    return ActivitySort(sort_by, descending=sort_order is SortOrder.desc)


def activity_filters(
    states: Annotated[frozenset[bool], Depends(kept_states)], search: Search = None
) -> ActivityFilters:
    """Read the filters of the table of the activities."""
    return ActivityFilters(search, states)


@router.get(
    "/reference/activities",
    operation_id="listActivities",
    dependencies=READ,
    response_model=None,
)
def get_activities(
    actor: Acting,
    session: Transaction,
    filters: Annotated[ActivityFilters, Depends(activity_filters)],
    sort: Annotated[ActivitySort, Depends(activity_sort)],
    page: Annotated[Page, Depends(page_of)],
) -> dict[str, object]:
    """Give a page of the activities, filtered and sorted by the server (WF-REF-0200)."""
    read = list_activities(session, filters, sort, page, may_change=CHANGE in actor.permissions)
    meta = PaginationMeta(limit=page.limit, offset=page.offset, total=read.total)
    return {
        "items": [
            activity(view).model_dump(mode="json", exclude_unset=True) for view in read.activities
        ],
        "meta": meta.model_dump(),
    }


@router.post(
    "/reference/activities",
    operation_id="createActivity",
    dependencies=WRITE,
    status_code=201,
    response_model_exclude_unset=True,
)
def post_activity(body: ActivityWrite, account: Caller, session: Transaction) -> Activity:
    """Create an activity, with a code no activity holds (WF-REF-0200)."""
    draft = ActivityDraft(body.code, body.label)
    return activity(create_activity(session, draft, Act(account.user_id, utc_now())))


@router.patch(
    "/reference/activities/{activity_id}",
    operation_id="updateActivity",
    dependencies=WRITE,
    response_model_exclude_unset=True,
)
def patch_activity(
    activity_id: UUID, body: ActivityUpdate, account: Caller, session: Transaction
) -> Activity:
    """Change the code and the label of an activity, deactivated or not (WF-REF-0200)."""
    draft = ActivityDraft(body.code, body.label)
    act = Act(account.user_id, utc_now())
    return activity(update_activity(session, activity_id, draft, body.lock_version.root, act))


@router.put(
    "/reference/activities/{activity_id}/activation",
    operation_id="setActivityActivation",
    dependencies=WRITE,
    response_model_exclude_unset=True,
)
def put_activity_activation(
    activity_id: UUID, body: ActivationBody, account: Caller, session: Transaction
) -> Activity:
    """Deactivate an activity, which is never refused, or reactivate it (WF-REF-0200)."""
    act = Act(account.user_id, utc_now())
    return activity(
        set_activity_activation(
            session,
            activity_id,
            is_active=body.is_active,
            lock_version=body.lock_version.root,
            act=act,
        )
    )
