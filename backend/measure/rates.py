# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The hourly rates of the year the measure is played in (US-5410).

A revision the measure opens takes the year of its opening as its year of reference, and its labour
lines are priced at the rates of that year (WF-DEV-0010): the witness and the sets stop at the year
they were written with, so that from the next one every opening was refused,
``HOURLY_RATE_MISSING``. The passage enters them before its parts, as
``frontend/e2e/service/current-rates.ts`` does for the paths: by the interface of the cost settings,
each default rate of the latest year the grid rates, as it is, to the years of the run after it —
the amounts then compare with those of that year. A year the latest one reaches is left as it is,
and a category the latest year leaves without a rate stays without one.

Unlike what the parts write, the rates are committed: the platform measured is loaded afresh, or
restored, before each passage.
"""

import sys
from datetime import timedelta
from typing import TYPE_CHECKING

from measure.target import MeasureError
from waterfall.core.cost_settings.interface import (
    HourlyRateFilters,
    HourlyRateSort,
    Page,
    RateKey,
    read_hourly_rate_grid,
    set_hourly_rate,
)
from waterfall.platform.audit import Act

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.cost_settings.interface import HourlyRateGridPage
    from waterfall.platform.database import Database

# The largest page of the contract: the grids read here hold fewer categories.
_PAGE = 500
_EVERY_CATEGORY = HourlyRateFilters(states=frozenset({True, False}), with_inactive_years=True)


def enter_rates_of_the_run(database: Database, author: UUID, now: datetime) -> int:
    """Enter the default rates of the years of the run the platform lacks; give their number.

    The years a revision opened during the passage may take: that of ``now``, that of the day
    after, for a passage that passes the new year or an installation whose time zone is ahead, and
    that of the day before, for one whose time zone is behind.
    ``author`` is who the rates are written by. One transaction; nothing is written when the latest
    year rated reaches them all.
    """
    years = sorted({(now + timedelta(days=days)).year for days in (-1, 0, 1)})
    with database.transaction() as session:
        entered = _entered(session, years, Act(author, now))
    if entered:
        named = ", ".join(str(year) for year in years)
        sys.stderr.write(f"measure: {entered} hourly rate(s) entered for {named}\n")
    return entered


def _grid(session: Session) -> HourlyRateGridPage:
    grid = read_hourly_rate_grid(session, _EVERY_CATEGORY, HourlyRateSort(), Page(_PAGE, 0))
    if grid.total > len(grid.rows):
        message = f"the grid of the hourly rates holds {grid.total} categories, over {_PAGE}"
        raise MeasureError(message)
    return grid


def _entered(session: Session, years: list[int], act: Act) -> int:
    """Copy the rates of the latest year rated to each of ``years`` after it; give their number.

    The latest year is read once, over the whole grid, and no later than the last of ``years``: a
    column further ahead, that a path adds, is no year to copy from.
    """
    cells = [cell for row in _grid(session).rows for cell in row.cells if cell is not None]
    latest = max((cell.year for cell in cells if cell.year <= max(years)), default=None)
    if latest is None:
        return 0
    copied = [cell for cell in cells if cell.year == latest]
    after = [year for year in years if year > latest]
    for year in after:
        for cell in copied:
            set_hourly_rate(session, RateKey(cell.cost_category_id, year), cell.amount, None, act)
    return len(after) * len(copied)
