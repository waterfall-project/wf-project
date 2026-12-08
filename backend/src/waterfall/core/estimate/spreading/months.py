# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The civil month and its calendar: the month of a day, its last day, the months between two.

The only calendar of months of the back (WF-ARC-0010-A, #4372, #4373): the spreading, the payment
of a line, the curves of the indicators and the months of the portfolio all read it from here.
Pure: dates in, months and dates out.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date

MONTHS_PER_YEAR = 12


@dataclass(frozen=True, slots=True, order=True)
class Month:
    """A civil month."""

    year: int
    month: int


def month_of(day: date) -> Month:
    """Return the civil month of a day."""
    return Month(day.year, day.month)


def end_of(month: Month) -> date:
    """Return the last day of a month: 28 February 2026, 29 February 2028."""
    return date(month.year, month.month, monthrange(month.year, month.month)[1])


def _index(month: Month) -> int:
    return month.year * MONTHS_PER_YEAR + month.month - 1


def _from_index(index: int) -> Month:
    year, number = divmod(index, MONTHS_PER_YEAR)
    return Month(year, number + 1)


def month_shifted(month: Month, by: int) -> Month:
    """Return the month ``by`` months after a month, before it when ``by`` is negative."""
    return _from_index(_index(month) + by)


def month_before(month: Month) -> Month:
    """Return the month that precedes a month."""
    return month_shifted(month, -1)


def months_between(first: Month, last: Month) -> list[Month]:
    """Return the months from the first to the last, both included."""
    return [_from_index(index) for index in range(_index(first), _index(last) + 1)]
