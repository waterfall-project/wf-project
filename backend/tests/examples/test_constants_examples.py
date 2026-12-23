# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A constant of calculation changed makes a numeric example fail (WF-QUA-0020, US-4730).

One test for each family of calculation the body of WF-QUA-0020 names: it replays an example of the
harness, which passes with the constants of the core, then replaces a named constant of the core
for its own duration — no source rewritten, the module's attribute set back after the test — and
expects that example to fail. The constant is read by the calculation at each call, in the module
that defines it, so that the replacement reaches it.

A step of rounding serves several families, each with its own example. One family has no constant
of calculation but a neutral element: the aggregations of the portfolio, whose sum starts from
nought (``ZERO_AMOUNT``), which no step or rate of the module replaces.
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
from waterfall.core.indicators.formulas import rounding
from waterfall.core.planning.scheduling import units
from waterfall.core.portfolio.aggregation import sums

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
    # The step an amount is rounded to (an exponent, as ``quantize`` reads it), here the thousand:
    # the amount re-estimated from the 80 hours entered, 4 120, is no longer 4 120
    # (WF-RAE-0040-A#a27e44651c10). The sum of the remaining has no constant of its own but its
    # origin, a neutral element.
    "remaining to commit": Mutation(
        amounts,
        "CENT",
        Decimal("1E+3"),
        remaining_examples.test_80_hours_entered_give_80_times_the_rate_projected_on_the_year_of_consumption,
    ),
    # The step a provision is rounded to, here by the hundred: a risk of severity 200 at 30 %
    # provisions 100, not 60 (WF-RIS-0010-A#64f8dd73669b). The floor of nought of an opportunity
    # is no other constant than that neutral element.
    "provisions": Mutation(
        amounts,
        "CENT",
        Decimal("1E+2"),
        provision_examples.test_a_risk_of_severity_200_at_30_percent_bears_a_provision_of_60,
    ),
    # The step the ratio of a summary is rounded to (``round_ratio``, shared with the indices):
    # to the tenth, 75 % becomes 80 % (WF-IND-0060-A#40f59fb2a26d).
    "earned value": Mutation(
        rounding,
        "RATIO_STEP",
        Decimal("0.1"),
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
    assert list(MUTATIONS) == [
        "dates and critical path",
        "amounts and inflation",
        "remaining to commit",
        "provisions",
        "earned value",
        "indices and projections",
        "aggregations of the portfolio",
    ]
    # A constant may serve two families, each with the example that it makes fail.
    assert len({(id(each.module), each.name, each.replay) for each in MUTATIONS.values()}) == 7
