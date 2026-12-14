# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The filters and the sorts of the list of the imports of a project, private to the module.

``listImports`` filters on the state, the name of the file and the date of the opening, sorts on
each column, and counts what the filters retain (WF-IHM-0130, WF-IHM-0060; US-4620/L1). The state
is the one the import is read in, as ``status_read`` judges it at the reading — the expiry of a
report, the end of a task that failed — and not the one its row keeps: the filter and the sort
state it in SQL, ``read_status``, and a test holds the two to one judgment.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sqlalchemy import and_, case, collate

from waterfall.core.exchanges.states import RUNNING
from waterfall.core.exchanges.tables import EXCHANGE_KINDS, IMPORT_STATUSES, ImportReport
from waterfall.platform.database import CODE_POINTS, contains
from waterfall.platform.tasks import BackgroundTask

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy import ColumnElement, SQLColumnExpression


@dataclass(frozen=True, slots=True)
class ImportFilters:
    """What retains the imports: a state, a name of file, a period on the date of the opening.

    The state is the one the import is read in; the name is a text the file name contains, whatever
    its case and accents; the period is from ``since``, included, to ``until``, excluded. The
    filters apply together.
    """

    status: str | None = None
    filename: str | None = None
    since: datetime | None = None
    until: datetime | None = None


@dataclass(frozen=True, slots=True)
class ImportSort:
    """The column the imports are sorted by, none for the most recent opening first, and its way.

    The nature and the state in the order of their enumeration, the name of the file in code point
    order; ``period_from`` and ``period_to`` put an import that declared none after the others in
    ascending order.
    """

    column: str | None = None
    descending: bool = False


def read_status(now: datetime) -> ColumnElement[str]:
    """Give the state an import is read in at ``now``, as ``status_read`` does, in SQL.

    The task is the one the query joins (``BackgroundTask``, outer): an ``analysed`` import whose
    report expired reads ``expired``, one that runs and whose task failed reads ``failed``.
    """
    return case(
        (
            and_(
                ImportReport.status == "analysed",
                ImportReport.expires_at.is_not(None),
                ImportReport.expires_at <= now,
            ),
            "expired",
        ),
        (and_(ImportReport.status.in_(RUNNING), BackgroundTask.status == "failed"), "failed"),
        else_=ImportReport.status,
    )


def retaining(filters: ImportFilters, now: datetime) -> list[ColumnElement[bool]]:
    """Give the conditions the filters put on the imports; none for a filter absent."""
    conditions: list[ColumnElement[bool]] = []
    if filters.status is not None:
        conditions.append(read_status(now) == filters.status)
    if filters.filename is not None:
        conditions.append(contains(ImportReport.filename, filters.filename))
    if filters.since is not None:
        conditions.append(ImportReport.created_at >= filters.since)
    if filters.until is not None:
        conditions.append(ImportReport.created_at < filters.until)
    return conditions


def sorted_by(sort: ImportSort, now: datetime) -> list[ColumnElement[Any]]:
    """Order the imports: the column asked for, the latest opened first, the identifier last."""
    latest: list[ColumnElement[Any]] = [ImportReport.created_at.desc(), ImportReport.id.desc()]
    if sort.column is None:
        return latest
    keys: dict[str, SQLColumnExpression[Any]] = {
        "created_at": ImportReport.created_at,
        "kind": case(
            {name: rank for rank, name in enumerate(EXCHANGE_KINDS)}, value=ImportReport.kind
        ),
        "filename": collate(ImportReport.filename, CODE_POINTS),
        "status": case(
            {name: rank for rank, name in enumerate(IMPORT_STATUSES)}, value=read_status(now)
        ),
        "period_from": ImportReport.period_from,
        "period_to": ImportReport.period_to,
    }
    key = keys[sort.column]
    # PostgreSQL puts the nulls last in ascending order and first in descending order.
    return [key.desc() if sort.descending else key.asc(), *latest]
