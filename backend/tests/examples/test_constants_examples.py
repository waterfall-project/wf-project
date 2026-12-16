# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A constant of calculation changed makes a numeric example fail (WF-QUA-0020, US-4730).

One test for each family of calculation the body of WF-QUA-0020 names: it replays an example of the
harness, which passes with the constants of the core, then replaces a named constant of the core
for its own duration — no source rewritten, the module's attribute set back after the test — and
expects that example to fail. The constant is read by the calculation at each call, in the module
that defines it, so that the replacement reaches it.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from tests.examples import (
    test_indicators_examples as indicators_examples,
)
from tests.examples import (
    test_portfolio_loads_and_costs_examples as portfolio_examples,
)
from tests.examples import (
    test_pricing_examples as pricing_examples,
)
from tests.examples import (
    test_remaining_examples as remaining_examples,
)
from tests.examples import (
    test_risk_provision_examples as provision_examples,
)
from tests.examples import (
    test_scheduling_examples as scheduling_examples,
)
from waterfall.core.estimate.pricing import amounts
from waterfall.core.estimate.remaining import summing
from waterfall.core.indicators.formulas import rounding, summaries
from waterfall.core.planning.scheduling import units
from waterfall.core.portfolio.aggregation import sums
from waterfall.core.risks import reading

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType

type Example = dict[str, object]
type Load = Callable[[str], Example]

pytestmark = pytest.mark.requirement("WF-QUA-0020-A")


@dataclass(frozen=True, slots=True)
class Mutation:
    """A named constant of the core, the value it is replaced by, and the example that fails."""

    module: ModuleType
    name: str
    value: object
    replay: Callable[[Load], None]


MUTATIONS = {
    # The percent a lag of the predecessor's duration is a share of: at 50, a lag of 50 % of ten
    # days is worth ten days, not five (WF-PLA-0030-A#0db0c7e480a9).
    "dates and critical path": Mutation(
        units,
        "PERCENT",
        50,
        scheduling_examples.test_a_lag_of_half_the_predecessor_of_ten_days_is_worth_five_days_of_work,
    ),
    # The step an amount is rounded to: to the unit, a line of 5 000 at 1,0609 is worth 5 305, not
    # 5 304,50 (WF-DEV-0020-A#4b83e45d65ae).
    "amounts and inflation": Mutation(
        amounts,
        "CENT",
        Decimal(1),
        pricing_examples.test_labour_line_two_years_later_is_the_product_times_1_0609,
    ),
    # The origin the remaining to commit is summed from: a cent off it, the line budgeted at 100
    # no longer gives a remaining of 100 (WF-RAE-0010-A#05923b0a3a8f).
    "remaining to commit": Mutation(
        summing,
        "NOUGHT",
        Decimal("0.01"),
        remaining_examples.test_a_line_budgeted_at_100_reestimated_at_120_moves_the_remaining_from_100_to_120,
    ),
    # The floor of a provision: below nought, an opportunity of -100 at 30 % provisions -30
    # (WF-RIS-0010-A#7d120fa212cd).
    "provisions": Mutation(
        reading,
        "NOUGHT",
        Decimal("-100.00"),
        provision_examples.test_a_risk_of_severity_minus_100_at_the_same_probability_bears_no_provision,
    ),
    # The origin of what a summary's subtree bears and earns: from 100, two completed subordinates
    # of 100 out of 400 earn 60 %, not 50 % (WF-IND-0060-A#40f59fb2a26d).
    "earned value": Mutation(
        summaries,
        "NOUGHT",
        Decimal(100),
        indicators_examples.test_a_summary_of_subordinates_100_100_200_shows_50_then_75_percent,
    ),
    # The step an index is rounded to: to the unit, 400 earned for 500 spent gives 1, not 0,8
    # (WF-IND-0070-A#c2dde0dac2a2).
    "indices and projections": Mutation(
        rounding,
        "RATIO_STEP",
        Decimal(1),
        indicators_examples.test_an_earned_value_of_400_for_an_actual_cost_of_500_gives_an_index_of_0_8,
    ),
    # The origin of a sum of the portfolio: a cent off it, 100 and 150 hours of two projects no
    # longer give 250 (WF-PTF-0060-A#45748fe78d7c).
    "aggregations of the portfolio": Mutation(
        sums,
        "ZERO_AMOUNT",
        Decimal("0.01"),
        portfolio_examples.test_two_projects_in_progress_of_100_and_150_hours_of_a_role_give_250_hours_the_same_month,
    ),
}


@pytest.mark.parametrize("family", list(MUTATIONS))
def test_a_constant_of_the_family_changed_makes_its_named_example_fail(
    family: str, example: Load, monkeypatch: pytest.MonkeyPatch
) -> None:
    mutation = MUTATIONS[family]
    assert hasattr(mutation.module, mutation.name)
    mutation.replay(example)
    with monkeypatch.context() as patched:
        patched.setattr(mutation.module, mutation.name, mutation.value)
        with pytest.raises(AssertionError):
            mutation.replay(example)
    mutation.replay(example)


def test_each_family_the_requirement_names_has_its_constant() -> None:
    # « dates et chemin critique, montants et inflation, reste à engager, provisions, valeur
    # acquise, indices et projections, agrégations de portefeuille »
    assert len(MUTATIONS) == 7
    assert len({(id(each.module), each.name) for each in MUTATIONS.values()}) == 7
