# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the amounts of a line, inflation included, on the witness (US-0701/L1, L-01).

The budgeted and the re-estimated amounts of a line are « exprimés inflation comprise, à l'année de
consommation de la ligne » (WF-DEV-0020); the amount at the rates of the reference year, before
inflation, is a value read (WF-DEV-0050); a line of provision is not projected (WF-DEV-0030). The
re-estimate of a line re-estimated by nobody, of a task not started, is what the remaining to commit
counts (WF-RAE-0010, M-08).
"""

from datetime import date
from decimal import Decimal
from typing import Any, cast

import pytest

from wftools import mockcore, mockdating, mockindicators, mockstructure, mockwitness
from wftools.mockstructure import CENT, REFERENCE_YEAR, Projection, described
from wftools.mockwitness import Line, Task

LINES_OF_2028 = 1_608
"""The lines of estimate, none a provision, that the witness consumes in 2028, two years after its
reference year, the year of the start of their task (F-07): the number the drawn
structure gives, fixed by its seed."""

PRICED_TWO_YEARS_ON = {
    1002755: ("5080.00", "5389.37"),
    1002756: ("4480.00", "4752.83"),
    1002757: ("38874.24", "41241.68"),
}
"""Three of them, by number: their amount at the rates of 2026 and their re-estimate, 1.03 x 1.03
as much, written out."""

LABOUR_LINES_NOT_STARTED = 2_685
"""The drawn labour lines of the tasks the witness has not started on 3 June 2026."""


def _facet(row: mockcore.Row) -> dict[str, Any]:
    return cast("dict[str, Any]", row.node["estimate_line"])


@pytest.mark.requirement("WF-DEV-0050-A")
def test_a_line_two_years_after_the_reference_year_is_reestimated_4_04_percent_above() -> None:
    # Vérif : « une ligne dont la tâche se place deux ans après l'année de référence, avec une
    # inflation de 2 %, affiche un montant réestimé supérieur de 4,04 % à son montant aux taux de
    # l'année de référence ». The witness bears such lines, at its own 3 %: each is re-estimated
    # 1.03 x 1.03 its amount; priced at 2 %, the first of them, 1.0404 its amount.
    lines = {
        line.number: line for task in mockdating.tasks_in_order(described()) for line in task.lines
    }
    later = [
        row
        for row in mockcore.current()
        if row.kind == mockcore.ESTIMATE_LINE
        and _facet(row)["consumption_year"] == REFERENCE_YEAR + 2
        and not _facet(row)["is_computed"]
    ]
    assert len(later) == LINES_OF_2028
    seen = {
        row.number: (_facet(row)["base_amount"], _facet(row)["reestimated_amount"])
        for row in later
        if row.number in PRICED_TWO_YEARS_ON
    }
    assert seen == PRICED_TWO_YEARS_ON
    first = later[0]
    at_two = mockdating.price(
        lines[first.number], REFERENCE_YEAR + 2, projection=Projection(rate=Decimal("0.02"))
    )
    assert at_two.base == Decimal(_facet(first)["base_amount"])
    assert at_two.reestimated == (at_two.base * Decimal("1.0404")).quantize(CENT)
    assert at_two.reestimated > at_two.base


@pytest.mark.requirement("WF-DEV-0030-A")
def test_a_line_of_provision_two_years_after_the_reference_year_is_not_projected() -> None:
    # Vérif : « une ligne de provision portée par une tâche consommée deux ans après l'année de
    # référence vaut sa gravité pondérée par sa probabilité, sans autre projection », and « une
    # même ligne consommée deux ans après l'année de référence, avec un taux d'inflation de 3 %,
    # vaut 1,03 x 1,03 fois son montant de base ».
    on = date(REFERENCE_YEAR + 2, 1, 3)
    provision = Line(
        592, "Provision", mockwitness.PROVISIONS, unit=Decimal("250.00"), is_provision=True
    )
    equipment = Line(593, "Matériel", mockwitness.EQUIPMENT, unit=Decimal("100.00"))
    later = Task(591, "Plus tard", days=1, manual=(on, on), lines=(provision, equipment))
    rows = {row.number: _facet(row) for row in mockcore.core((later,)) if row.parent is not None}
    amounts = ("base_amount", "budgeted_amount", "reestimated_amount")
    assert [rows[592][key] for key in amounts] == ["250.00", "250.00", "250.00"]
    assert [rows[593][key] for key in amounts] == ["100.00", "106.09", "106.09"]


@pytest.mark.requirement("WF-RAE-0010-A")
def test_a_task_not_started_counts_its_reestimate_at_the_rates_the_revision_keeps() -> None:
    # Vérif : « une tâche non démarrée […] compte pour sa charge au taux de 2027, et non au taux de
    # 2026 corrigé d'une année d'inflation ». In the witness, the revision 102 keeps the rates of
    # 2026 its update accepted; a drawn labour line of a task not started, re-estimated by nobody,
    # keeps the budget the offer fixed at the rates of 2025, projected from 2025 (#467, #1628): it
    # counts its hours at the rate of 2026, projected on its year of consumption — its re-estimate
    # —, not its budget, the rate of 2025 corrected by a year of inflation, 78.50 x 1.03 = 80.855
    # for the electrical engineering, above the 80.00 of 2026.
    reading = mockindicators.today()
    lines = [
        line
        for line in reading.lines
        if line.number >= mockwitness.GENERATED
        and line.hours
        and reading.progress(line) == "not_started"
    ]
    assert len(lines) == LABOUR_LINES_NOT_STARTED
    roles = mockwitness.role_calendars()
    for line in lines:
        facet = reading.facet(line)
        rate = mockstructure.LABOUR_RATES[cast("str", facet["cost_category_id"])]
        task = reading.bearer(line)
        (drawn,) = [each for each in task.task.lines if each.number == line.number]
        span = mockdating.span_of(task, drawn, roles)
        counted = mockindicators.remaining_of(reading, line)
        assert counted == line.amounts.reestimated
        assert counted == span.projected(line.hours * rate, mockstructure.WITNESS)
        assert counted < line.amounts.budgeted
