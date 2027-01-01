# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The hourly rates of the year the measure is played in (US-5410).

A revision the measure opens takes the year of its opening as its year of reference, and its labour
lines are priced at the rates of that year (WF-DEV-0010): the witness and the sets stop at the year
they were written with, so that from the next one every opening was refused,
``HOURLY_RATE_MISSING``. The passage enters them before its parts, as
``frontend/e2e/service/current-rates.ts`` does for the paths: by the interface of the cost settings,
each default rate of the latest year the grid rates, as it is, for a category the year has none of —
the amounts then compare with those of that year. A category the latest year leaves without a rate
stays without one.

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
    ``author`` is who the rates are written by. One transaction; nothing is written when every
    category rated the latest year has a rate for them already.
    """
    years = sorted({(now + timedelta(days=days)).year for days in (-1, 0, 1)})
    with database.transaction() as session:
        entered = sum(_entered(session, year, Act(author, now)) for year in years)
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


def _entered(session: Session, year: int, act: Act) -> int:
    """Copy to ``year`` the rates of the latest year before it, where ``year`` has none."""
    cells = [cell for row in _grid(session).rows for cell in row.cells if cell is not None]
    latest = max((cell.year for cell in cells if cell.year < year), default=None)
    held = {cell.cost_category_id for cell in cells if cell.year == year}
    missing = [cell for cell in cells if cell.year == latest and cell.cost_category_id not in held]
    for cell in missing:
        set_hourly_rate(session, RateKey(cell.cost_category_id, year), cell.amount, None, act)
    return len(missing)
