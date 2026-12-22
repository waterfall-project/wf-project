# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The hourly rates of the categories of labour, by year: the default ones, and an activity's own.

The grid, the rates of a category, one rate set or removed, and the rate a category is priced at
for a year and an activity (WF-REF-0050, 0060, 0210).

A default rate belongs to a category of labour and a year, at most one for the pair; it is set
once, then corrected at the version read, and never deleted. An activity may bear its own rate for
a category of labour and a year, at most one, even where the default rate is missing: set and
corrected alike, it is also removed at the version read, which gives the category back the default
rate (WF-REF-0210). The rate of a category for a year and an activity is its own rate, the default
rate otherwise: ``resolved_rates`` resolves it for the whole pricing, and the grid read for an
activity shows it.

A year enters the grid by its first rate, default or own to any activity: no column is created of
itself, and the columns are common to the default rate and to every activity (WF-REF-0060,
WF-REF-0210). The grid is read in two steps: the years of the whole grid, whatever the page, then
the page of the categories with the rates of those years.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Literal

from sqlalchemy import ColumnElement, SQLColumnExpression, func, insert, not_, or_, select
from sqlalchemy.dialects.postgresql import distinct_on

from waterfall.core.cost_settings.employment import RateWritten, price_after_rate
from waterfall.core.cost_settings.records import (
    ALREADY_EXISTS,
    Audit,
    Page,
    lock_natures,
)
from waterfall.core.cost_settings.tables import Activity, CostCategory, CostType, HourlyRate
from waterfall.core.users.interface import read_authors
from waterfall.platform.database import contains
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    VALIDATION_FAILED,
    ConflictError,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Sequence
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy import Select, UnaryExpression
    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act

LABOUR_CATEGORY_REQUIRED = "LABOUR_CATEGORY_REQUIRED"
VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
UNKNOWN_ACTIVITY = "UNKNOWN_ACTIVITY"
VALUE_REQUIRED = "VALUE_REQUIRED"
# Where the contract names the activity of a rate read, set or removed: a parameter of the query.
ACTIVITY_POINTER = "/query/activity_id"
# The smallest rate, and the greatest the column holds (``numeric(12, 2)``).
SMALLEST_RATE = Decimal("0.01")
GREATEST_RATE = Decimal("9999999999.99")
LABOUR = "labor"
# The counter of a rate at its first writing, as the examples of the contract say it.
FIRST_VERSION = 1

type GridColumn = Literal["code", "label", "is_active", "rate"]
# A rate of a year as the reference holds it: its category, the activity whose own rate it is, none
# for the default one, and its amount.
type RateHeld = tuple[UUID, UUID | None, Decimal]


@dataclass(frozen=True, slots=True)
class RateKey:
    """What names a rate: its category, its year, and the activity whose own rate it is.

    ``activity_id`` ``None`` names the default rate (WF-REF-0050, WF-REF-0210).
    """

    cost_category_id: UUID
    year: int
    activity_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class HourlyRateView:
    """A rate as it is read: its category, year and activity name it, its amount, its audit.

    ``activity_id`` is the activity whose own rate it is, ``None`` for a default rate — the one an
    activity without an own rate takes over (WF-REF-0210).
    """

    cost_category_id: UUID
    year: int
    amount: Decimal
    audit: Audit
    activity_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class HourlyRateRow:
    """A category of the grid, and its rate of each year of the grid, in the order of the years."""

    cost_category_id: UUID
    code: str
    label: str
    is_active: bool
    cells: tuple[HourlyRateView | None, ...]


@dataclass(frozen=True, slots=True)
class HourlyRateFilters:
    """What the grid keeps; a filter absent keeps everything (WF-IHM-0130).

    ``states`` are the values of ``is_active`` kept: the active categories alone unless asked.
    The bounds, included, hold on the rate of ``rate_year``: a category without a rate that year
    is kept by none of them. ``rate_year`` alone filters nothing. ``with_inactive_years`` tells that
    the years of the grid count the deactivated categories too: it does not follow ``states``.
    """

    search: str | None = None
    states: frozenset[bool] = frozenset({True})
    rate_year: int | None = None
    rate_min: Decimal | None = None
    rate_max: Decimal | None = None
    with_inactive_years: bool = False


@dataclass(frozen=True, slots=True)
class HourlyRateSort:
    """The column of the sort and its direction; the code unless said otherwise (WF-IHM-0060).

    The column ``rate`` is the rate of ``year``.
    """

    column: GridColumn = "code"
    year: int | None = None
    descending: bool = False


@dataclass(frozen=True, slots=True)
class HourlyRateGridPage:
    """A page of the grid: the years of the whole grid, the categories of the page, their count."""

    years: list[int]
    rows: list[HourlyRateRow]
    total: int


def category_is_rated(session: Session, category_ids: Collection[UUID]) -> frozenset[UUID]:
    """Give, of the categories given, those that bear a rate, whatever its year (WF-REF-0030).

    A nature whose category bears one, and a category that bears one, keep their kind (WF-REF-0050).
    The own rate of an activity counts as the default one does: a rate of labour all the same.
    """
    found = session.scalars(
        select(HourlyRate.cost_category_id)
        .where(HourlyRate.cost_category_id.in_(category_ids))
        .distinct()
    )
    return frozenset(found)


@dataclass(frozen=True, slots=True)
class RatesStamp:
    """The hourly rates of the platform: their number, the sum of their counters, the last write."""

    count: int
    versions: int
    updated_at: datetime | None


def rates_stamp(session: Session) -> RatesStamp:
    """Give the stamp of every hourly rate of the reference (EP-11, #4283; WF-DAT-0130-A).

    What a key of a cache reads when what it keeps says a rate missing: the structure of the costs
    of the portfolio names, on the current day, the rates the labour of a revision lacks, so a rate
    set moves the stamp — its number and its instant —, and a rate corrected its counter. An own
    rate removed lowers the number: the rates left were all there before, unchanged since their
    last write, so no two different sets of rates share a stamp. One statement.
    """
    count, versions, written = session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(HourlyRate.lock_version), 0),
            func.max(HourlyRate.updated_at),
        )
    ).one()
    return RatesStamp(count, int(versions), written)


def _views(session: Session, rates: Sequence[HourlyRate]) -> list[HourlyRateView]:
    authors = read_authors(
        session,
        {user for rate in rates for user in (rate.created_by, rate.updated_by) if user is not None},
    )
    return [
        HourlyRateView(
            rate.cost_category_id,
            rate.year,
            rate.amount,
            Audit(
                rate.created_at,
                None if rate.created_by is None else authors.get(rate.created_by),
                rate.updated_at,
                None if rate.updated_by is None else authors.get(rate.updated_by),
                rate.lock_version,
            ),
            rate.activity_id,
        )
        for rate in rates
    ]


def _resolving(activity_id: UUID | None) -> ColumnElement[bool]:
    """Keep the rates that resolve the rate of an activity: the default ones, and its own.

    The default ones alone for no activity. Of a category and a year, at most two rows are kept,
    which ``_own_first`` orders.
    """
    if activity_id is None:
        return HourlyRate.activity_id.is_(None)
    return or_(HourlyRate.activity_id.is_(None), HourlyRate.activity_id == activity_id)


def _own_first() -> UnaryExpression[UUID | None]:
    """Order the own rate of an activity before the default one, whose activity is null."""
    return HourlyRate.activity_id.asc().nulls_last()


def _exactly(activity_id: UUID | None) -> ColumnElement[bool]:
    """Keep the own rates of an activity, or the default ones for no activity."""
    if activity_id is None:
        return HourlyRate.activity_id.is_(None)
    return HourlyRate.activity_id == activity_id


def _resolved_amount(year: int | None, activity_id: UUID | None) -> SQLColumnExpression[Decimal]:
    """Give the rate of the category of the row for a year and an activity; null without one."""
    return (
        select(HourlyRate.amount)
        .where(
            HourlyRate.cost_category_id == CostCategory.id,
            HourlyRate.year == year,
            _resolving(activity_id),
        )
        .order_by(_own_first())
        .limit(1)
        .scalar_subquery()
    )


def _refuse_with_activity(session: Session, activity_id: UUID | None, *faults: FieldError) -> None:
    """Refuse the faults given, and an activity the reference does not have, all at once (422).

    A deactivated activity is not refused: the projects that carry it are still priced at its
    rates, which stay readable and correctable (WF-REF-0200). ``None``, the default rate, is none.
    """
    named = list(faults)
    if activity_id is not None and session.get(Activity, activity_id) is None:
        named.append(FieldError(ACTIVITY_POINTER, UNKNOWN_ACTIVITY))
    if named:
        raise UnprocessableError(VALIDATION_FAILED, fields=tuple(named))


def resolve_rates(rates: Iterable[RateHeld], activity_id: UUID | None) -> dict[UUID, Decimal]:
    """Give the rate of each category for an activity, from the rates of a year.

    The own rate of the activity, the default rate otherwise, whatever their order (WF-REF-0210);
    the default rate alone for no activity (WF-REF-0050). The own rate of another activity counts
    for nothing, and a category with neither is left out. Pure: the numeric examples replay it.

    The grid resolves the same rate in SQL (``_own_first``), as its bounds and its sort read it;
    ``test_the_rate_resolved_in_python_is_the_one_the_grid_and_the_followers_resolve_in_sql``
    compares the two.
    """
    resolved: dict[UUID, Decimal] = {}
    for category_id, bearer_id, amount in rates:
        if bearer_id is None:
            resolved.setdefault(category_id, amount)
        elif bearer_id == activity_id:
            resolved[category_id] = amount
    return resolved


def resolved_rates(
    session: Session, category_ids: Collection[UUID], year: int, *, activity_id: UUID | None
) -> dict[UUID, Decimal]:
    """Give the rate of each category named for a year and an activity, in one statement.

    The rate ``resolve_rates`` chooses: the own rate of the activity, the default one otherwise. The
    rate every pricing reads from the reference — the rate a revision keeps comes before it
    (``revision_rate``).

    The projects that follow a rate are told by ``projects.interface.projects.rate_followers``, the
    same rule from the other side: the layers forbid one module to hold both, so that they change
    together.
    """
    if not category_ids:
        return {}
    found = session.execute(
        select(HourlyRate.cost_category_id, HourlyRate.activity_id, HourlyRate.amount)
        .where(
            HourlyRate.cost_category_id.in_(category_ids),
            HourlyRate.year == year,
            _resolving(activity_id),
        )
        .order_by(HourlyRate.cost_category_id)
    )
    return resolve_rates(found, activity_id)


def activities_rated(session: Session, category_id: UUID, year: int) -> frozenset[UUID]:
    """Give the activities that bear an own rate for a category and a year (WF-REF-0210).

    Their projects are priced at it, not at the default rate of the category for the year.
    """
    found = session.scalars(
        select(HourlyRate.activity_id).where(
            HourlyRate.cost_category_id == category_id,
            HourlyRate.year == year,
            HourlyRate.activity_id.is_not(None),
        )
    )
    return frozenset(each for each in found if each is not None)


def _scope(states: frozenset[bool]) -> list[ColumnElement[bool]]:
    """Keep the categories of labour of the states given."""
    return [CostType.kind == LABOUR, CostCategory.is_active.in_(states)]


def _years(session: Session, *, with_inactive: bool) -> list[int]:
    """Give the years of the whole grid: the ones a category in the scope of the read bears.

    A rate counts, default or own to any activity: the columns are common to all (WF-REF-0210).
    The deactivated categories count only when the read asks for them, the active ones always.
    """
    scope = frozenset({True, False}) if with_inactive else frozenset({True})
    return list(
        session.scalars(
            select(HourlyRate.year)
            .join(CostCategory, CostCategory.id == HourlyRate.cost_category_id)
            .join(CostType, CostType.id == CostCategory.cost_type_id)
            .where(*_scope(scope))
            .distinct()
            .order_by(HourlyRate.year)
        )
    )


def _criteria(filters: HourlyRateFilters, activity_id: UUID | None) -> list[ColumnElement[bool]]:
    """Keep what the filters keep; the bounds hold on the rate the activity resolves."""
    criteria = _scope(filters.states)
    if filters.search is not None:
        texts = (CostCategory.code, CostCategory.label)
        criteria.append(or_(*(contains(text, filters.search) for text in texts)))
    if filters.rate_year is not None:
        # A category without a rate that year compares to nothing: no bound keeps it.
        rate = _resolved_amount(filters.rate_year, activity_id)
        if filters.rate_min is not None:
            criteria.append(rate >= filters.rate_min)
        if filters.rate_max is not None:
            criteria.append(rate <= filters.rate_max)
    return criteria


def _keys(
    sort: HourlyRateSort, activity_id: UUID | None
) -> tuple[SQLColumnExpression[object], ...]:
    """Give the keys of the sort asked for, before the code and the identifier break the ties.

    The rate of a year is the one the activity resolves.
    """
    if sort.column == "rate":
        rate = _resolved_amount(sort.year, activity_id)
        # No rate that year comes after the others ascending, before them descending.
        return (rate.desc().nulls_first() if sort.descending else rate.asc().nulls_last(),)
    keys: dict[str, SQLColumnExpression[object]] = {
        "code": CostCategory.code,
        "label": CostCategory.label,
        # False before true: the active categories first in the ascending order.
        "is_active": not_(CostCategory.is_active),
    }
    key = keys[sort.column]
    return (key.desc() if sort.descending else key,)


def read_hourly_rate_grid(
    session: Session,
    filters: HourlyRateFilters,
    sort: HourlyRateSort,
    page: Page,
    *,
    activity_id: UUID | None = None,
) -> HourlyRateGridPage:
    """Read the grid: the years of the whole grid, then a page of the categories of labour.

    The years do not depend on the page, the search, the bounds nor the sort, nor on the activity.
    For an activity, each cell holds the rate it resolves — its own, the default one otherwise —,
    which the bounds and the sort by the rate of a year read; the default rates alone without one
    (WF-REF-0210). An activity the reference does not have is refused (422), a deactivated one is
    read. Equals keep the order of the code, then come by identifier, ascending whatever the
    direction. A page beyond the last one is empty, and counts the same.
    """
    _refuse_with_activity(session, activity_id)
    years = _years(session, with_inactive=filters.with_inactive_years)
    criteria = _criteria(filters, activity_id)
    from_categories = select(CostCategory).join(CostType, CostType.id == CostCategory.cost_type_id)
    total = session.scalars(
        select(func.count()).select_from(from_categories.where(*criteria).subquery())
    ).one()
    order = (*_keys(sort, activity_id), CostCategory.code, CostCategory.id)
    categories = list(
        session.scalars(
            from_categories.where(*criteria).order_by(*order).limit(page.limit).offset(page.offset)
        )
    )
    rates = session.scalars(
        select(HourlyRate)
        .ext(distinct_on(HourlyRate.cost_category_id, HourlyRate.year))
        .where(
            HourlyRate.cost_category_id.in_([category.id for category in categories]),
            _resolving(activity_id),
        )
        .order_by(HourlyRate.cost_category_id, HourlyRate.year, _own_first())
    )
    held = {(view.cost_category_id, view.year): view for view in _views(session, list(rates))}
    rows = [
        HourlyRateRow(
            category.id,
            category.code,
            category.label,
            category.is_active,
            tuple(held.get((category.id, year)) for year in years),
        )
        for category in categories
    ]
    return HourlyRateGridPage(years, rows, total)


def list_hourly_rates(
    session: Session, category_id: UUID, *, activity_id: UUID | None = None
) -> list[HourlyRateView]:
    """Give the rates of a category, by year: the default ones, or those an activity resolves.

    For an activity, each year holds its own rate, the default one otherwise, and a year with
    neither is absent (WF-REF-0210). An activity the reference does not have is refused (422),
    before an unknown category (404).
    """
    _refuse_with_activity(session, activity_id)
    if session.get(CostCategory, category_id) is None:
        raise NotFoundError(NOT_FOUND)
    rates = session.scalars(
        select(HourlyRate)
        .ext(distinct_on(HourlyRate.year))
        .where(HourlyRate.cost_category_id == category_id, _resolving(activity_id))
        .order_by(HourlyRate.year, _own_first())
    )
    return _views(session, list(rates))


def _amount_fault(amount: Decimal) -> FieldError | None:
    """Name the bound a rate breaks: positive, and no greater than the column holds."""
    if amount < SMALLEST_RATE:
        return FieldError("/amount", VALUE_OUT_OF_RANGE, {"minimum": str(SMALLEST_RATE)})
    if amount > GREATEST_RATE:
        return FieldError("/amount", VALUE_OUT_OF_RANGE, {"maximum": str(GREATEST_RATE)})
    return None


def _refuse_unless_labour(session: Session, category_id: UUID) -> None:
    """Refuse a category that is unknown (404), or whose nature is not of labour (422)."""
    kind = session.scalars(
        select(CostType.kind)
        .join(CostCategory, CostCategory.cost_type_id == CostType.id)
        .where(CostCategory.id == category_id)
    ).first()
    if kind is None:
        raise NotFoundError(NOT_FOUND)
    if kind != LABOUR:
        raise UnprocessableError(LABOUR_CATEGORY_REQUIRED)


def _rate_at(key: RateKey) -> Select[HourlyRate]:
    """Select the rate a key names, an activity's own or the default one, as it is now."""
    return (
        select(HourlyRate)
        .where(
            HourlyRate.cost_category_id == key.cost_category_id,
            HourlyRate.year == key.year,
            _exactly(key.activity_id),
        )
        .execution_options(populate_existing=True)
    )


def _refuse_stale(rate: HourlyRate, lock_version: int) -> None:
    """Refuse a rate whose version is not the one read, naming the current one (412)."""
    if rate.lock_version != lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": rate.lock_version}
        )


def set_hourly_rate(
    session: Session, key: RateKey, amount: Decimal, lock_version: int | None, act: Act
) -> HourlyRateView:
    """Set the rate a key names, once, then correct it at the version read.

    The default rate (WF-REF-0050), or the own rate of the activity of the key (WF-REF-0210): the
    same rules for both, and an own rate is set even where the default one is missing. Without
    ``lock_version``, the rate is set: the year must bear none of the activity, or no default one
    (409 ``ALREADY_EXISTS``, nothing written). With it, the rate is corrected: refused if there is
    none (404) or if its version is another (412). An amount under 0.01, or beyond what the column
    holds, and an activity the reference does not have, are refused (422) first, together; then a
    category whose nature is not of labour (422, ``LABOUR_CATEGORY_REQUIRED``), or unknown (404).

    The lock of the natures comes first, as for every write that reads the kind of a nature: a
    nature never changes kind between the reading of the category and the writing of its rate,
    and two settings of one year never meet. Once written, the current revisions whose lines of the
    category are priced at the rate written — the category kept no rate of its own — are priced
    again (``register_employment``, EP-07), under that lock still.
    """
    fault = _amount_fault(amount)
    _refuse_with_activity(session, key.activity_id, *(() if fault is None else (fault,)))
    lock_natures(session)
    _refuse_unless_labour(session, key.cost_category_id)
    current = session.scalars(_rate_at(key).with_for_update()).first()
    if lock_version is None:
        if current is not None:
            raise ConflictError(ALREADY_EXISTS)
        session.execute(
            insert(HourlyRate).values(
                id=new_id(),
                cost_category_id=key.cost_category_id,
                year=key.year,
                activity_id=key.activity_id,
                amount=amount,
                lock_version=FIRST_VERSION,
                created_at=act.at,
                created_by=act.author,
                updated_at=act.at,
                updated_by=act.author,
            )
        )
    else:
        if current is None:
            raise NotFoundError(NOT_FOUND)
        _refuse_stale(current, lock_version)
        current.amount = amount
        current.lock_version += 1
        current.updated_at = act.at
        current.updated_by = act.author
        session.flush()
    # The current revisions that price the category at the rate written follow it, their
    # structures locked after the natures (EP-07, US-1500).
    price_after_rate(session, _written(key, act))
    return _views(session, [session.scalars(_rate_at(key)).one()])[0]


def delete_hourly_rate(session: Session, key: RateKey, lock_version: int, act: Act) -> None:
    """Remove the own rate of an activity for a category and a year, at the version read.

    The category goes back to the default rate for the activity and the year, or to none where the
    default one is missing (WF-REF-0210). The default rate is never removed: a key without an
    activity is refused (422, ``VALUE_REQUIRED``), as is an activity the reference does not have
    (``UNKNOWN_ACTIVITY``); then an unknown category, or a year the activity bears no own rate of —
    the default rate taken over, or nothing — (404); a version that is not the one read (412).
    Nothing is removed then.

    Under the lock of the natures, as a rate set: the current revisions of the projects of the
    activity that priced the category at the own rate are priced again (``register_employment``).
    """
    if key.activity_id is None:
        raise UnprocessableError(
            VALIDATION_FAILED, fields=(FieldError(ACTIVITY_POINTER, VALUE_REQUIRED),)
        )
    _refuse_with_activity(session, key.activity_id)
    lock_natures(session)
    if session.get(CostCategory, key.cost_category_id) is None:
        raise NotFoundError(NOT_FOUND)
    current = session.scalars(_rate_at(key).with_for_update()).first()
    if current is None:
        raise NotFoundError(NOT_FOUND)
    _refuse_stale(current, lock_version)
    session.delete(current)
    session.flush()
    price_after_rate(session, _written(key, act))


def _written(key: RateKey, act: Act) -> RateWritten:
    """Tell what the rate a key names, just set, corrected or removed, prices again."""
    return RateWritten(key.cost_category_id, key.year, key.activity_id, act.at)
