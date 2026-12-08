# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The spreading of a load or an amount over the years and months of a task (US-1520).

Pure: dates, a weekly calendar and an amount in, the shares by period out, without a database or a
clock (WF-DEV-0040-A, WF-DEV-0070-A, WF-DEV-0080-A). The hours of work are counted by the calendar
of the planning (``Calendar.worked``, #2549), one count for the engine and the estimate. The year of
consumption of a line, the workload and the planned value share this module. The names are imported
from here, never from the file that defines them.
"""

# ``months``: the civil month and its calendar.
from waterfall.core.estimate.spreading.months import (
    Month as Month,
)
from waterfall.core.estimate.spreading.months import (
    end_of as end_of,
)
from waterfall.core.estimate.spreading.months import (
    month_before as month_before,
)
from waterfall.core.estimate.spreading.months import (
    month_of as month_of,
)
from waterfall.core.estimate.spreading.months import (
    month_shifted as month_shifted,
)
from waterfall.core.estimate.spreading.months import (
    months_between as months_between,
)

# ``planned``: the planned value on given lines and dates.
from waterfall.core.estimate.spreading.planned import (
    PlannedLine as PlannedLine,
)
from waterfall.core.estimate.spreading.planned import (
    planned_value as planned_value,
)

# ``rounding``: the rounding of the hours and of the amounts, once, from the exact value.
from waterfall.core.estimate.spreading.rounding import (
    HOURS as HOURS,
)
from waterfall.core.estimate.spreading.rounding import (
    MONEY as MONEY,
)
from waterfall.core.estimate.spreading.rounding import (
    Rounding as Rounding,
)

# ``spread``: the shares of a load or an amount by month and by year.
from waterfall.core.estimate.spreading.spread import (
    MonthWeights as MonthWeights,
)
from waterfall.core.estimate.spreading.spread import (
    Placement as Placement,
)
from waterfall.core.estimate.spreading.spread import (
    exact_by_month as exact_by_month,
)
from waterfall.core.estimate.spreading.spread import (
    exact_of as exact_of,
)
from waterfall.core.estimate.spreading.spread import (
    month_weights as month_weights,
)
from waterfall.core.estimate.spreading.spread import (
    spread_by_month as spread_by_month,
)
from waterfall.core.estimate.spreading.spread import (
    spread_by_year as spread_by_year,
)
