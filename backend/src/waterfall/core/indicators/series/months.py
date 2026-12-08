# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The month-ends the curves are drawn on (WF-IND-0100-A, WF-IND-0110-A).

A curve has one point per month-end, so a month is named by its civil month and a point by the
last day of it, on the calendar of ``estimate``. Pure: dates in, dates out.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from waterfall.core.estimate.interface import Month, end_of, month_of, months_between

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import date


def month_end(day: date) -> date:
    """Return the last day of the month of a day."""
    return end_of(month_of(day))


def month_ends(first: date, last: date) -> list[date]:
    """Return the month-ends of the months from that of ``first`` to that of ``last``."""
    return [end_of(month) for month in months_between(month_of(first), month_of(last))]


def events_by_month(
    events: Iterable[tuple[date, Decimal]], *, until: date | None = None
) -> dict[Month, Decimal]:
    """Add up, by month of their date, dated amounts; those after ``until`` are left out."""
    total: dict[Month, Decimal] = {}
    for day, amount in events:
        if until is not None and day > until:
            continue
        month = month_of(day)
        total[month] = total.get(month, Decimal(0)) + amount
    return total
