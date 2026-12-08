# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the API writes an amount: the one rounding of the cent, and no negative nought (US-4140).

``listNodes`` writes its amounts by ``money_of`` and ``compareRevisions`` its differences by the
cent; both rounded to the nearest even by default, where ``round_to_cent`` rounds a half away from
zero (#4373). The first tests say whether a value served changes; the last two say what the answer
is now, a half away from zero and a nought without a sign (#5527).
"""

from decimal import ROUND_HALF_EVEN, Decimal

import pytest

from waterfall.api.wire import money_of
from waterfall.core.estimate.interface import round_to_cent
from waterfall.core.estimate.tables import EstimateLine

D = Decimal
SERVED_COLUMNS = (
    "base_amount",
    "budgeted_amount",
    "reestimated_amount",
    "previous_reestimated_amount",
)
CENTS_AROUND_NOUGHT = 50_000


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
@pytest.mark.parametrize("column", SERVED_COLUMNS)
def test_every_amount_the_nodes_and_the_comparison_serve_is_held_to_the_cent(column: str) -> None:
    # A line holds its amounts in columns of two decimals, and the differences of the comparison
    # are sums of them: no served amount has a third decimal, so no half is left to round.
    assert getattr(EstimateLine, column).type.scale == 2


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
def test_the_two_roundings_agree_on_every_value_held_to_the_cent() -> None:
    # On a value of two decimals, which is all a served amount is, the two roundings are the
    # identity: no value the nodes or the comparison serve changes with ``round_to_cent``.
    for cents in range(-CENTS_AROUND_NOUGHT, CENTS_AROUND_NOUGHT):
        value = D(cents).scaleb(-2)
        assert value.quantize(D("0.01"), rounding=ROUND_HALF_EVEN) == round_to_cent(value)
        assert f"{value:.2f}" == format(round_to_cent(value), "f")


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
def test_an_amount_with_a_half_cent_is_written_a_half_away_from_zero() -> None:
    # The projected rate of the contract, 73.50 x 1.03 = 75.705, gives 75.71, not 75.70.
    assert money_of(D("73.50") * D("1.03")) == "75.71"
    assert money_of(D("-75.705")) == "-75.71"
    assert money_of(D("0.125")) == "0.13"


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
@pytest.mark.parametrize("value", [D("-0.00"), D("-0.001"), D("-0.004"), D("0E-10").copy_negate()])
def test_a_negative_nought_is_written_without_its_sign(value: Decimal) -> None:
    assert money_of(value) == "0.00"


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
def test_an_amount_that_is_not_nought_keeps_its_sign() -> None:
    assert money_of(D("-0.01")) == "-0.01"
    assert money_of(D("-0.005")) == "-0.01"
