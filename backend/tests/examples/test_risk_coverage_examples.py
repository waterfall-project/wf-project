# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the trend and of the coverage of the risks (US-4730), without a base.

The trend of an identified risk, its product of severity by probability against the one of the
marked revision before (``trend_of``, WF-RIS-0040), and the coverage of the risks of a revision, the
reserve less the provisions left and the cost of the occurred (``coverage_from``, WF-RIS-0050), each
evaluation as a revision holds it, from the fixtures ``fixtures/risks/trend.json`` and
``fixtures/risks/coverage.json``. The reserve is given: the designation of the reference writes it,
which the base holds.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest

from waterfall.core.risks.commands import IDENTIFIED
from waterfall.core.risks.interface import RiskFigures, coverage_from
from waterfall.core.risks.reading import trend_of
from waterfall.core.risks.tables import RiskEvaluation

if TYPE_CHECKING:
    from collections.abc import Callable

    from waterfall.core.estimate.interface import Coverage

Example = dict[str, object]
Figures = dict[str, object]


def _decimal(data: Example, name: str) -> Decimal:
    return Decimal(cast("str", data[name]))


def _evaluation(figures: Figures) -> RiskEvaluation:
    """Give an evaluation of a risk in a revision, of the severity and probability: its trend."""
    return RiskEvaluation(
        risk_id=uuid4(),
        state=IDENTIFIED,
        severity=Decimal(cast("str", figures["severity"])),
        probability=Decimal(cast("str", figures["probability"])),
    )


def _figures(figures: Figures) -> RiskFigures:
    """Give a risk as the coverage counts it: its state, severity, probability, cost."""
    cost = figures.get("occurrence_cost")
    return RiskFigures(
        uuid4(),
        cast("str", figures.get("state", IDENTIFIED)),
        Decimal(cast("str", figures["severity"])),
        Decimal(cast("str", figures["probability"])),
        None if cost is None else Decimal(cast("str", cost)),
    )


def _coverage(reserve: str, *risks: Figures) -> Coverage:
    return coverage_from(Decimal(reserve), [_figures(each) for each in risks], {})


@pytest.mark.requirement("WF-RIS-0040-A")
def test_a_product_from_60_to_75_is_up_to_45_down_and_kept_at_60_stable(
    example: Callable[[str], Example],
) -> None:
    # « Un risque identifié dont le produit de la gravité par la probabilité est passé de 60 à 75
    # depuis la révision marquée précédente est présenté en hausse ; passé de 60 à 45, en baisse ;
    # resté à 60, stable. »
    data = example("WF-RIS-0040-A#8b79aae81ee1")
    for each in cast("list[dict[str, str]]", data["now"]):
        now = _evaluation({"severity": each["severity"], "probability": data["probability"]})
        product = Decimal(each["severity"]) * _decimal(data, "probability")
        assert product == Decimal(each["product"])
        assert trend_of(now, {now.risk_id: _decimal(data, "before")}) == each["trend"]


@pytest.mark.requirement("WF-RIS-0050-A")
def test_after_the_occurrence_at_250_the_provisions_left_are_0_and_the_variance_minus_190(
    example: Callable[[str], Example],
) -> None:
    # « Après survenance de ce risque, réévalué à 250, le budget de référence vaut toujours 1 000,
    # les provisions restantes 0, le coût des survenus 250, et l'écart de couverture -190. »
    data = cast("Figures", example("WF-RIS-0050-A#ac2fca05619d")["occurred"])
    found = _coverage(cast("str", data["reserve"]), *cast("list[Figures]", data["risks"]))
    assert found.reserve == _decimal(data, "reserve")
    assert found.remaining_provisions == _decimal(data, "remaining_provisions")
    assert found.occurred_cost == _decimal(data, "occurred_cost")
    assert found.coverage_variance == _decimal(data, "coverage_variance")


@pytest.mark.requirement("WF-RIS-0050-A")
def test_dismissing_a_second_risk_of_40_moves_the_variance_from_minus_190_to_minus_150(
    example: Callable[[str], Example],
) -> None:
    # « Sur le même projet, un second risque de provision 40 présent dans la référence porte la
    # réserve à 100 ; l'écarter fait passer les provisions restantes de 40 à 0 sans toucher le
    # budget de référence, et l'écart de couverture de -190 à -150. » Dismissed, it counts nowhere.
    data = cast("Figures", example("WF-RIS-0050-A#b4385225e6ae")["second_risk"])
    reserve, occurred = cast("str", data["reserve"]), cast("Figures", data["occurred"])
    second = cast("Figures", data["second"])
    before = _coverage(reserve, occurred, second)
    assert before.remaining_provisions == _decimal(data, "remaining_before")
    assert before.coverage_variance == _decimal(data, "variance_before")
    after = _coverage(reserve, occurred, {**second, "state": "dismissed"})
    assert after.reserve == _decimal(data, "reserve")
    assert after.remaining_provisions == _decimal(data, "remaining_after")
    assert after.coverage_variance == _decimal(data, "variance_after")


@pytest.mark.requirement("WF-RIS-0050-A")
def test_a_risk_of_provision_30_identified_after_a_reference_without_reserve_gives_minus_30(
    example: Callable[[str], Example],
) -> None:
    # « Sur un projet dont la réserve est nulle et sans risque survenu, un risque identifié après la
    # référence, de provision 30, porte les provisions restantes à 30 et l'écart de couverture à
    # -30. »
    data = example("WF-RIS-0050-A#921a20810dcf")
    data = cast("Figures", data["identified_after_reference"])
    found = _coverage(cast("str", data["reserve"]), *cast("list[Figures]", data["risks"]))
    assert found.remaining_provisions == _decimal(data, "remaining_provisions")
    assert found.occurred_cost == _decimal(data, "occurred_cost")
    assert found.coverage_variance == _decimal(data, "coverage_variance")


@pytest.mark.requirement("WF-RIS-0050-A")
def test_an_opportunity_of_minus_50_occurring_brings_the_cost_to_200_and_the_variance_to_minus_140(
    example: Callable[[str], Example],
) -> None:
    # « Sur un projet de réserve 60 dont un risque est survenu à 250, la survenance d'une
    # opportunité de -50 porte le coût des survenus à 200 et l'écart de couverture de -190 à -140. »
    data = cast("Figures", example("WF-RIS-0050-A#afaa6ba57e95")["opportunity"])
    reserve, occurred = cast("str", data["reserve"]), cast("Figures", data["occurred"])
    before = _coverage(reserve, occurred)
    assert before.occurred_cost == _decimal(data, "cost_before")
    assert before.coverage_variance == _decimal(data, "variance_before")
    after = _coverage(reserve, occurred, cast("Figures", data["realised"]))
    assert after.occurred_cost == _decimal(data, "cost_after")
    assert after.coverage_variance == _decimal(data, "variance_after")
