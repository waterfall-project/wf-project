# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The parameters of a query that several operations of the API share, typed once."""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

from fastapi import Query, Request
from pydantic import AwareDatetime, BaseModel, Field

from waterfall.api.contract.base import Text
from waterfall.api.contract.models import AuditActorKind, ProjectState
from waterfall.api.wire import money_of
from waterfall.core.portfolio.interface import PortfolioAsked
from waterfall.platform.audit_columns import AuditColumnFilters, AuthorFilter, Period
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
NUMBER_INVALID = "NUMBER_INVALID"
VALUE_TOO_LONG = "VALUE_TOO_LONG"
VALUE_REQUIRED = "VALUE_REQUIRED"
# The form of an amount, as the pattern of ``Money`` says it: its digits are 0 to 9.
MONEY = re.compile(r"-?[0-9]+(\.[0-9]{1,2})?")
# ``passthrough[<column>]`` of a query, a parameter object (``style: deepObject``): the bounds of
# the contract, twenty columns at most, a name of 200 characters, a text of 500.
PASSTHROUGH = re.compile(r"passthrough\[(.+)\]", re.DOTALL)
PASSTHROUGH_POINTER = "/query/passthrough"
MOST_COLUMNS = 20
NAME_LENGTH = 200
TEXT_LENGTH = 500
# The greatest count of a column of ``integer``: a bound beyond it keeps what it would have kept.
GREATEST_COUNT = 2**31 - 1
# The form of an integer, as the contract writes it.
INTEGER = re.compile(r"-?[0-9]+")
# The horizon, in months, of the views that look ahead: its default and its greatest.
DEFAULT_HORIZON = 6
GREATEST_HORIZON = 240

# The parameter ``search`` of the contract, absent by default; a text, which refuses a NUL.
Search = Annotated[Text | None, Query(min_length=1, max_length=200)]

# The largest ``offset`` of a list, that of ``LockVersion``: beyond it, 422 and no query (#2778).
GREATEST_OFFSET = 2147483647
# The parameter ``offset`` of the contract, the items skipped before the page, 0 by default.
Offset = Annotated[int, Query(ge=0, le=GREATEST_OFFSET)]


def money_bounds(
    name: str, least: str | None, most: str | None
) -> tuple[Decimal | None, Decimal | None, list[FieldError]]:
    """Read the two bounds of a column of amounts, ``<name>_min`` and ``<name>_max`` (README).

    A bound that is no amount is ``NUMBER_INVALID`` at its parameter; the upper bound under the
    lower one ``VALUE_OUT_OF_RANGE`` at ``<name>_max``, the lower bound sent its minimum.
    """
    faults: list[FieldError] = []
    read: list[Decimal | None] = []
    for suffix, text in (("min", least), ("max", most)):
        if text is not None and MONEY.fullmatch(text) is None:
            faults.append(FieldError(f"/query/{name}_{suffix}", NUMBER_INVALID))
        read.append(Decimal(text) if text is not None and MONEY.fullmatch(text) else None)
    low, high = read
    if low is not None and high is not None and high < low:
        named = {"minimum": money_of(low)}
        faults.append(FieldError(f"/query/{name}_max", VALUE_OUT_OF_RANGE, named))
    return low, high, faults


def count_bounds(
    name: str, least: int | None, most: int | None
) -> tuple[tuple[int | None, int | None], list[FieldError]]:
    """Read the two bounds of a column of counts, ``<name>_min`` and ``<name>_max`` (README).

    A negative bound is a malformed number (``NUMBER_INVALID``), the upper bound under the lower
    one ``VALUE_OUT_OF_RANGE`` at ``<name>_max``, the lower bound its minimum. A bound beyond the
    integers of the column is brought back to the greatest of them.
    """
    faults = [
        FieldError(f"/query/{name}_{suffix}", NUMBER_INVALID)
        for suffix, bound in (("min", least), ("max", most))
        if bound is not None and bound < 0
    ]
    if not faults and least is not None and most is not None and most < least:
        faults.append(FieldError(f"/query/{name}_max", VALUE_OUT_OF_RANGE, {"minimum": least}))
    bounds = tuple(None if bound is None else min(bound, GREATEST_COUNT) for bound in (least, most))
    return (bounds[0], bounds[1]), faults


def passthrough_filters(request: Request) -> tuple[dict[str, str], list[FieldError]]:
    """Read ``passthrough[<column>]=<text>`` of the query: a text each kept column must contain.

    The parameter is an object the framework does not read, so the query is read here. A column
    given twice keeps its last text. At most one fault, at ``/query/passthrough``: more than twenty
    columns, a name or a text too long (``VALUE_TOO_LONG``, the bound named), an empty text
    (``VALUE_REQUIRED``), a NUL (``VALIDATION_FAILED``).
    """
    found: dict[str, str] = {}
    for key, text in request.query_params.multi_items():
        matched = PASSTHROUGH.fullmatch(key)
        if matched is not None:
            found[matched.group(1)] = text
    too_long = (
        (len(found), MOST_COLUMNS),
        (max(map(len, found), default=0), NAME_LENGTH),
        (max(map(len, found.values()), default=0), TEXT_LENGTH),
    )
    for size, bound in too_long:
        if size > bound:
            return {}, [FieldError(PASSTHROUGH_POINTER, VALUE_TOO_LONG, {"max_length": bound})]
    if not all(found.values()):
        return {}, [FieldError(PASSTHROUGH_POINTER, VALUE_REQUIRED)]
    if any("\x00" in value for pair in found.items() for value in pair):
        return {}, [FieldError(PASSTHROUGH_POINTER, VALIDATION_FAILED)]
    return found, []


def inverted_period(since: datetime | None, until: datetime | None) -> list[FieldError]:
    """Name the end of a period of instants that precedes its start, the start named (``to``)."""
    if since is None or until is None or until >= since:
        return []
    return [FieldError("/query/to", VALUE_OUT_OF_RANGE, {"minimum": since.astimezone(UTC)})]


def horizon_faults(text: str) -> list[FieldError]:
    """Name the horizon that is malformed or out of its bounds, as every view that takes one does.

    A malformed one is ``NUMBER_INVALID``; one outside its bounds is ``VALUE_OUT_OF_RANGE`` with
    them.
    """
    if INTEGER.fullmatch(text) is None:
        return [FieldError("/query/horizon_months", NUMBER_INVALID)]
    if not 1 <= int(text) <= GREATEST_HORIZON:
        bounds = {"minimum": 1, "maximum": GREATEST_HORIZON}
        return [FieldError("/query/horizon_months", VALUE_OUT_OF_RANGE, bounds)]
    return []


def refuse_query(faults: Iterable[FieldError]) -> None:
    """Refuse a query at every parameter at fault, all named at once (422); none, nothing."""
    named = tuple(faults)
    if named:
        raise UnprocessableError(VALIDATION_FAILED, fields=named)


def read_list[T](
    name: str, text: str | None, read: Callable[[str], T]
) -> tuple[tuple[T, ...] | None, tuple[FieldError, ...]]:
    """Read a list of the query, its values separated by commas (``explode: false``), and its fault.

    ``None`` when the parameter is absent. A value that ``read`` refuses (``ValueError``), an empty
    one included, is the fault of the parameter, which the caller names with its others.
    """
    if text is None:
        return None, ()
    try:
        return tuple(read(value) for value in text.split(",")), ()
    except ValueError:
        return None, (FieldError(f"/query/{name}", VALIDATION_FAILED),)


def listed[T](name: str, text: str | None, read: Callable[[str], T]) -> tuple[T, ...] | None:
    """Read a list of the query, as ``read_list`` does; its fault refuses the parameter (422)."""
    values, faults = read_list(name, text, read)
    refuse_query(faults)
    return values


class AuditColumnsQuery(BaseModel):
    """The filters of the columns of audit of a flat table, as the query names them (#936)."""

    created_at_from: AwareDatetime | None = None
    created_at_to: AwareDatetime | None = None
    created_by_user_id: UUID | None = None
    created_by_kind: AuditActorKind | None = None
    updated_at_from: AwareDatetime | None = None
    updated_at_to: AwareDatetime | None = None
    updated_by_user_id: UUID | None = None
    updated_by_kind: AuditActorKind | None = None


def _inverted(name: str, since: datetime | None, until: datetime | None) -> FieldError | None:
    """Name the end of a period of a column of dates that precedes its start, the start named."""
    if since is None or until is None or until >= since:
        return None
    return FieldError(f"/query/{name}_to", VALUE_OUT_OF_RANGE, {"minimum": since.astimezone(UTC)})


def _author(user_id: UUID | None, kind: AuditActorKind | None) -> AuthorFilter:
    return AuthorFilter(user_id, None if kind is None else kind.value)


@dataclass(frozen=True, slots=True)
class FiltersRead[T]:
    """Filters as the query gives them, and its faults, given rather than raised.

    The table that reads several of them names all their faults at once (``refuse_query``).
    """

    filters: T
    faults: tuple[FieldError, ...] = ()


def audit_column_filters(
    query: Annotated[AuditColumnsQuery, Query()],
) -> FiltersRead[AuditColumnFilters]:
    """Read the filters of the columns of audit of a flat table (WF-IHM-0130, #936).

    A period whose end precedes its start is a fault at its end, the start named, the rule of
    every period of the contract; both are if both are. The faults are given, not raised: the
    table names them with its own, in one refusal (422).
    """
    faults = tuple(
        fault
        for fault in (
            _inverted("created_at", query.created_at_from, query.created_at_to),
            _inverted("updated_at", query.updated_at_from, query.updated_at_to),
        )
        if fault is not None
    )
    filters = AuditColumnFilters(
        created=Period(query.created_at_from, query.created_at_to),
        created_by=_author(query.created_by_user_id, query.created_by_kind),
        updated=Period(query.updated_at_from, query.updated_at_to),
        updated_by=_author(query.updated_by_user_id, query.updated_by_kind),
    )
    return FiltersRead(filters, faults)


class DatedQuery(BaseModel):
    """What every view of the portfolio is asked: its states and its date, no node and no period.

    ``states`` is a list in one parameter, its values separated by commas; ``as_of`` as the
    contract writes it. The view that takes a node (``ScopeQuery``) or a period (``PortfolioQuery``)
    adds it; one that takes a period without a node (``getPortfolioCostCurve``) overrides
    ``period`` alone.
    """

    states: str | None = None
    as_of: date | None = None

    def period(self) -> tuple[date | None, date | None]:
        """Give the period asked, its two bounds: none for a view that takes no period."""
        return None, None

    def node(self) -> UUID | None:
        """Give the node asked: none for a view that takes no node."""
        return None


class ScopeQuery(DatedQuery):
    """What every view of the portfolio that takes a node is asked, as its query names it.

    A view that retains no period (``getPortfolioWorkload``) asks no more than this.
    """

    org_node_id: UUID | None = None

    def node(self) -> UUID | None:
        """Give the node asked, none when the query leaves it out."""
        return self.org_node_id


class PortfolioQuery(ScopeQuery):
    """What a view that retains a period is asked: the scope, and its ``from`` and ``to``."""

    period_from: Annotated[date | None, Field(alias="from")] = None
    period_to: Annotated[date | None, Field(alias="to")] = None

    def period(self) -> tuple[date | None, date | None]:
        """Give the period asked, each bound absent when the query leaves it out."""
        return self.period_from, self.period_to


class NodelessQuery(DatedQuery):
    """What a view that takes a period and no node is asked (``getPortfolioRisks``, the cost curve).

    A node is not a parameter of such a view: one sent is not read, and ``org_node_id`` is none.
    """

    period_from: Annotated[date | None, Field(alias="from")] = None
    period_to: Annotated[date | None, Field(alias="to")] = None

    @property
    def org_node_id(self) -> None:
        """Give no node: the view is asked of the whole portfolio."""
        return None

    def period(self) -> tuple[date | None, date | None]:
        """Give the period asked, each bound absent when the query leaves it out."""
        return self.period_from, self.period_to


class PeriodlessQuery(DatedQuery):
    """What a view that takes neither a node nor a period is asked (``getPortfolioPilotHealth``).

    ``from`` and ``to`` are not parameters of such a view: one sent is not read.
    """

    @property
    def org_node_id(self) -> None:
        """Give no node: the view is asked of the whole portfolio."""
        return None


# The permission of every view of the portfolio: that of its function alone (EP-11).
PORTFOLIO_READ = "portfolio_projects.read"


def portfolio_asked(query: DatedQuery, other_faults: Iterable[FieldError] = ()) -> PortfolioAsked:
    """Read what a view of the portfolio is asked; a state that is none of the six is refused (422).

    ``other_faults`` are those the view found in its own parameters: refused at once with the
    state's, the parameters read here named in one answer.

    The refusals of the period and of the node are the portfolio's own, one rule for every view
    (``resolve_scope``), which needs the database: they come in a second answer, once the states
    and the view's own parameters are right.
    """
    states, faults = read_list("states", query.states, ProjectState)
    refuse_query((*faults, *other_faults))
    period_from, period_to = query.period()
    return PortfolioAsked(
        states=() if states is None else tuple(state.value for state in states),
        period_from=period_from,
        period_to=period_to,
        as_of=query.as_of,
        org_node_id=query.node(),
    )
