# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The log of the imports of the actual costs of a project (WF-CRE-0050; US-1610).

``list_cost_imports`` reads the entries of a project, filtered and sorted on each column — the date,
the author, the four counts —, the most recent first without a sort, each with its author, its
period and its four counts (``listCostImports``, US-1610/L2, whose application writes them:
``applying``; US-4620/L1 for the filters and the sorts);
``load_cost_import`` writes the entry of an import of the witness, at the identifier, the instant
and the author it imposes (US-1610/L3, for the tests and the witness of US-1650/L2): the import of
the exchanges it names is loaded before it, and the lines it brought after it (``load_cost_lines``).

Declared by US-1580/L1; filled by US-1610/L2 and US-1610/L3.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from sqlalchemy import ColumnElement, SQLColumnExpression, func, select

from waterfall.core.costs.tables import CostImport
from waterfall.core.users.interface import author_order, read_authors

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import date, datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.users.interface import Author


@dataclass(frozen=True, slots=True)
class CostImportLoad:
    """An entry of the log the witness imposes: its identifier, its import, its instant, its author.

    Its period as the import declared it, its four counts as its application made them, and the
    columns of its file kept, in their order.
    """

    cost_import_id: UUID
    import_report_id: UUID
    imported_at: datetime
    requested_by: UUID
    period_from: date | None
    period_to: date | None
    created_count: int
    updated_count: int
    unchanged_count: int
    rejected_count: int
    passthrough_columns: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CostImportView:
    """An entry of the log as it is read: its instant, its author, its period, its four counts.

    Its author is the account that confirmed the import, named as it is today.
    """

    cost_import_id: UUID
    imported_at: datetime
    author: Author | None
    period_from: date | None
    period_to: date | None
    created_count: int
    updated_count: int
    unchanged_count: int
    rejected_count: int


@dataclass(frozen=True, slots=True)
class CountBounds:
    """The two bounds of a count, included; a bound absent bounds nothing."""

    least: int | None = None
    most: int | None = None


@dataclass(frozen=True, slots=True)
class CostImportFilters:
    """What retains the entries of the log: a period on the date, an author, a range per count.

    The period is from ``since``, included, to ``until``, excluded; ``counts`` bounds a count by
    its column (``created_count``, ``updated_count``, ``unchanged_count``, ``rejected_count``). The
    filters apply together.
    """

    since: datetime | None = None
    until: datetime | None = None
    actor_id: UUID | None = None
    counts: Mapping[str, CountBounds] = field(default_factory=dict[str, CountBounds])


@dataclass(frozen=True, slots=True)
class CostImportSort:
    """The column the log is sorted by, none for the most recent first, and its way.

    ``actor`` is the displayed name of the author, in code point order; ``period_from`` and
    ``period_to`` put an import that declared none after the others in ascending order.
    """

    column: str | None = None
    descending: bool = False


@dataclass(frozen=True, slots=True)
class CostImportPage:
    """The page of the log asked for: its size, and the entries skipped before it."""

    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class CostImportList:
    """A page of the log of the imports of a project, and how many entries it has."""

    views: list[CostImportView]
    total: int


# The four counts, by their column; the columns a sort names beside the author.
COUNT_COLUMNS = {
    "created_count": CostImport.created_count,
    "updated_count": CostImport.updated_count,
    "unchanged_count": CostImport.unchanged_count,
    "rejected_count": CostImport.rejected_count,
}
SORT_COLUMNS = {
    "imported_at": CostImport.imported_at,
    "period_from": CostImport.period_from,
    "period_to": CostImport.period_to,
    **COUNT_COLUMNS,
}


def _retaining(project_id: UUID, filters: CostImportFilters) -> list[ColumnElement[bool]]:
    conditions = [CostImport.project_id == project_id]
    if filters.since is not None:
        conditions.append(CostImport.imported_at >= filters.since)
    if filters.until is not None:
        conditions.append(CostImport.imported_at < filters.until)
    if filters.actor_id is not None:
        conditions.append(CostImport.requested_by == filters.actor_id)
    for name, column in COUNT_COLUMNS.items():
        bounds = filters.counts.get(name)
        if bounds is None:
            continue
        if bounds.least is not None:
            conditions.append(column >= bounds.least)
        if bounds.most is not None:
            conditions.append(column <= bounds.most)
    return conditions


def _sorted_by(sort: CostImportSort) -> list[ColumnElement[Any]]:
    """Order the entries: the column asked for, then the most recent first, the identifier last."""
    latest: list[ColumnElement[Any]] = [CostImport.imported_at.desc(), CostImport.id.desc()]
    if sort.column is None:
        return latest
    keys: tuple[SQLColumnExpression[Any], ...]
    if sort.column == "actor":
        keys = author_order(CostImport.requested_by)
    else:
        keys = (SORT_COLUMNS[sort.column],)
    # PostgreSQL puts the nulls last in ascending order and first in descending order.
    return [*(key.desc() if sort.descending else key.asc() for key in keys), *latest]


def list_cost_imports(
    session: Session,
    project_id: UUID,
    filters: CostImportFilters,
    sort: CostImportSort,
    page: CostImportPage,
) -> CostImportList:
    """Give a page of the log of the imports of a project (``listCostImports``).

    The entries the filters retain, in the order of the sort, the latest first without one; two
    entries equal on the sort the latest first, then by identifier, so that no entry is read twice
    from a page to the next. ``total`` counts the entries retained (WF-IHM-0130, US-4620/L1).
    """
    conditions = _retaining(project_id, filters)
    total = session.scalar(select(func.count()).select_from(CostImport).where(*conditions))
    rows = session.scalars(
        select(CostImport)
        .where(*conditions)
        .order_by(*_sorted_by(sort))
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    authors = read_authors(session, {row.requested_by for row in rows})
    return CostImportList(
        [
            CostImportView(
                cost_import_id=row.id,
                imported_at=row.imported_at,
                author=authors.get(row.requested_by),
                period_from=row.period_from,
                period_to=row.period_to,
                created_count=row.created_count,
                updated_count=row.updated_count,
                unchanged_count=row.unchanged_count,
                rejected_count=row.rejected_count,
            )
            for row in rows
        ],
        total or 0,
    )


def load_cost_import(session: Session, project_id: UUID, load: CostImportLoad) -> None:
    """Write the entry of an import of the witness, at the identifier and the instant imposed.

    Written once, as the application writes it, and never changed; the base refuses an import of
    the exchanges applied twice, a period reversed and a count below nought.
    """
    session.add(
        CostImport(
            id=load.cost_import_id,
            project_id=project_id,
            import_report_id=load.import_report_id,
            imported_at=load.imported_at,
            requested_by=load.requested_by,
            period_from=load.period_from,
            period_to=load.period_to,
            created_count=load.created_count,
            updated_count=load.updated_count,
            unchanged_count=load.unchanged_count,
            rejected_count=load.rejected_count,
            passthrough_columns=list(load.passthrough_columns),
        )
    )
    session.flush()
