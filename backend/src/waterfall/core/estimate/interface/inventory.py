# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How many estimate lines the platform holds, which the business metrics give (US-4420).

As the statistics of PostgreSQL say it, the partitions of every project summed: an approximation,
which no reading of the lines makes (EP-42, "Décisions").
"""

from typing import TYPE_CHECKING

from waterfall.core.estimate.tables import EstimateLine
from waterfall.platform.database import estimated_rows

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def estimated_estimate_lines(session: Session) -> int:
    """Give the number of the estimate lines, of every revision, as the statistics say it."""
    return estimated_rows(session, EstimateLine.__tablename__)
