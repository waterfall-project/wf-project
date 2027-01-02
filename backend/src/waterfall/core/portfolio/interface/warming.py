# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The cache of the views of the portfolio warmed for the current day (US-5390/L2, #5164).

On three hundred projects, the first view opened of a day computes the indicators of every project;
the next read them in the cache (EP-10, "Le cache"). ``warm_day`` makes that first reading in place
of a user: a task of the worker calls it (``waterfall.worker.portfolio_warm``). It adds no lock and
no state: a view opened meanwhile computes for itself what is not written yet, and both write the
same entries.

The eight views read two entries of a project: its contribution (``documents_of``), and, for a
project In progress or Completed, that of its scope ``project``, which holds the indicators the
performance sums and the curves the S-curve sums. What they read besides is in no cache.
"""

from typing import TYPE_CHECKING

from waterfall.core.costs.interface import PROJECT
from waterfall.core.indicators.interface import day_indicators, day_reading_of
from waterfall.core.portfolio.documents import documents_of
from waterfall.core.portfolio.interface.scope import (
    PeriodRule,
    PortfolioAsked,
    PortfolioReading,
    resolve_scope,
)
from waterfall.core.portfolio.states import COMPLETED, IN_PROGRESS, PRICING

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import ProjectState
    from waterfall.platform.cache import IndicatorsCache

# Every state a view counts.
COUNTED: tuple[ProjectState, ...] = (IN_PROGRESS, PRICING, COMPLETED)


def warm_day(session: Session, cache: IndicatorsCache, at: datetime) -> int:
    """Write in ``cache`` every entry the views of the day of ``at`` read; give how many projects.

    The projects are those of every state a view counts, the Completed ones those of the default
    period, as a view asked without a period retains them: one completed before is computed by the
    view whose period reaches it. What ``cache`` already holds is not computed again, unless it
    gives nothing back (``RefreshingCache``).
    """
    resolved = resolve_scope(
        session,
        PortfolioAsked(states=COUNTED),
        at,
        counted=frozenset(COUNTED),
        period=PeriodRule(),
    )
    documents_of(session, resolved, PortfolioReading(at, cache))
    for project_id, retained in resolved.projects.items():
        if retained.revision_id is None or retained.state == PRICING:
            continue
        reading = day_reading_of(session, project_id, retained.revision_id, at)
        day_indicators(session, reading, (PROJECT,), cache)
    return len(resolved.projects)
