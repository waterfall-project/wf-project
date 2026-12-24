# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric example of the hours a total counts, replayed without a database (US-5350).

The quantity of a line times its hours (WF-DEV-0050-A), from
``fixtures/estimate/hours_totals.json``, on ``counted_hours``, the ``Amounts`` the totals of the
grid and of a summary add up, and the loads of the workload. That each reading of the API sums them
so is carried by ``tests/test_hours_totals.py``, on the database.
"""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest

from waterfall.core.estimate.placing import Placed
from waterfall.core.estimate.reading import counted_hours
from waterfall.core.estimate.spreading import Placement
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.estimate.workloading import loads_of, monthly_totals, spread_loads
from waterfall.core.planning.interface import Amounts, WorkInstant, weekly_calendar

if TYPE_CHECKING:
    from collections.abc import Callable

    from waterfall.core.planning.interface import TaskView

Example = dict[str, object]
WEEK = (Decimal(8),) * 5 + (Decimal(0),) * 2
START = WorkInstant(date(2026, 11, 2), Decimal(0))
FINISH = WorkInstant(date(2026, 12, 31), Decimal(8))


@pytest.mark.requirement("WF-DEV-0050-A")
def test_a_line_of_quantity_3_and_10_hours_presents_10_and_its_totals_and_workload_count_30(
    example: Callable[[str], Example],
) -> None:
    # « Une ligne de quantité 3 et de charge 10 heures présente une charge de 10 heures ; le total
    # des heures de la grille, comme celui d'une récapitulative qui la porte, en compte 30, comme
    # le plan de charge. »
    data = example("WF-DEV-0050-A#f73bfc1507bd")
    line = EstimateLine(
        node_id=uuid4(),
        resource_role_id=uuid4(),
        quantity=Decimal(cast("str", data["quantity"])),
        hours=Decimal(cast("str", data["hours"])),
    )
    counted = Decimal(cast("str", data["counted_hours"]))
    # The total of the grid, and that of a summary over the task that bears the line.
    task_total = Amounts() + Amounts(counted_hours(line.quantity, line.hours))
    assert task_total.hours == counted
    assert (Amounts() + task_total).hours == counted
    task_id = uuid4()
    placed = Placed(line, cast("TaskView", None), task_id, 1)
    placements = {line.node_id: Placement(weekly_calendar(WEEK), START, FINISH)}
    loads = loads_of([placed], placements, reference=False, remaining=False)
    spread = spread_loads(loads, None)
    months = (by_task[task_id] for by_task in spread.values())
    assert sum(hours for _, hours in monthly_totals(months)) == counted
    # The line still presents the hours of one unit.
    assert line.hours == Decimal(cast("str", data["line_hours"]))
