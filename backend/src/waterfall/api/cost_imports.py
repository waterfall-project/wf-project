# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The log of the imports of the actual costs of a project (WF-CRE-0050).

``listCostImports`` (US-1610/L2), under ``actual_costs.read``; the opening, the application and the
abandonment of an import stay with the router of the exchanges, which asks the format of its kind.
Each entry is the one the application of an import wrote, its author the account that confirmed
it: how recent the figures read are. The log is filtered on the date of the import, its author and
each of its four counts, sorted on each column, the most recent first without a sort; the page and
``meta.total`` are those of the entries retained (WF-IHM-0130, US-4620/L1).
"""

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime, BaseModel, Field

from waterfall.api.actors import actor_ref
from waterfall.api.authentication import Transaction
from waterfall.api.contract.models import CostImport, PaginationMeta, SortOrder
from waterfall.api.evaluation import RequiresProject
from waterfall.api.queries import (
    Offset,
    count_bounds,
    inverted_period,
    refuse_query,
)
from waterfall.core.costs.interface import (
    CostImportFilters,
    CostImportPage,
    CostImportSort,
    CostImportView,
    CountBounds,
    list_cost_imports,
)

router = APIRouter(tags=["actual-costs"])

READ = "actual_costs.read"
# The size of a page the contract gives when none is asked for, and the largest it allows.
DEFAULT_LIMIT = 50
GREATEST_LIMIT = 500
# The columns a sort names; none, the most recent import first.
type CostImportColumn = Literal[
    "imported_at",
    "actor",
    "period_from",
    "period_to",
    "created_count",
    "updated_count",
    "unchanged_count",
    "rejected_count",
]


def cost_import(view: CostImportView) -> dict[str, Any]:
    """Describe an entry of the log as the contract does."""
    return CostImport.model_validate(
        {
            "cost_import_id": view.cost_import_id,
            "imported_at": view.imported_at,
            "actor": actor_ref(view.author),
            "period_from": view.period_from,
            "period_to": view.period_to,
            "created_count": view.created_count,
            "updated_count": view.updated_count,
            "unchanged_count": view.unchanged_count,
            "rejected_count": view.rejected_count,
        }
    ).model_dump(mode="json", exclude_unset=True)


class CostImportQuery(BaseModel):
    """The filters of ``listCostImports`` the service reads typed: period, author, counts."""

    from_instant: Annotated[AwareDatetime | None, Field(alias="from")] = None
    to_instant: Annotated[AwareDatetime | None, Field(alias="to")] = None
    actor_id: UUID | None = None
    created_count_min: int | None = None
    created_count_max: int | None = None
    updated_count_min: int | None = None
    updated_count_max: int | None = None
    unchanged_count_min: int | None = None
    unchanged_count_max: int | None = None
    rejected_count_min: int | None = None
    rejected_count_max: int | None = None


def cost_import_filters(query: Annotated[CostImportQuery, Query()]) -> CostImportFilters:
    """Read the filters of the log: a period on the date, an author, two bounds per count.

    Every fault is named at once (422): an end that precedes its start, a bound that is negative or
    under its lower one.
    """
    faults = inverted_period(query.from_instant, query.to_instant)
    counts: dict[str, CountBounds] = {}
    asked = {
        "created_count": (query.created_count_min, query.created_count_max),
        "updated_count": (query.updated_count_min, query.updated_count_max),
        "unchanged_count": (query.unchanged_count_min, query.unchanged_count_max),
        "rejected_count": (query.rejected_count_min, query.rejected_count_max),
    }
    for name, (least, most) in asked.items():
        (low, high), wrong = count_bounds(name, least, most)
        faults += wrong
        counts[name] = CountBounds(low, high)
    refuse_query(faults)
    return CostImportFilters(query.from_instant, query.to_instant, query.actor_id, counts)


def cost_import_sort(
    sort_by: CostImportColumn | None = None,
    sort_order: SortOrder = SortOrder.asc,
) -> CostImportSort:
    """Read the sort the log asks for; none, the most recent import first."""
    return CostImportSort(sort_by, descending=sort_order is SortOrder.desc)


def cost_import_page(
    limit: Annotated[int, Query(ge=1, le=GREATEST_LIMIT)] = DEFAULT_LIMIT,
    offset: Offset = 0,
) -> CostImportPage:
    """Read the page asked for: its size and the entries skipped before it."""
    return CostImportPage(limit, offset)


@router.get(
    "/projects/{project_id}/cost-imports",
    operation_id="listCostImports",
    dependencies=[Depends(RequiresProject(READ))],
    response_model=None,
)
def get_cost_imports(
    project_id: UUID,
    session: Transaction,
    filters: Annotated[CostImportFilters, Depends(cost_import_filters)],
    sort: Annotated[CostImportSort, Depends(cost_import_sort)],
    page: Annotated[CostImportPage, Depends(cost_import_page)],
) -> dict[str, Any]:
    """Give a page of the log of the imports of a project, the latest first by default."""
    read = list_cost_imports(session, project_id, filters, sort, page)
    meta = PaginationMeta(limit=page.limit, offset=page.offset, total=read.total)
    return {"items": [cost_import(view) for view in read.views], "meta": meta.model_dump()}
