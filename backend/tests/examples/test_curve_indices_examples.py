# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric example of the indices of each month of the curves, no database (US-4700/L1).

From its fixture under ``fixtures/indicators``: the indices of each point of the earned value, as
``core.indicators.curving`` deduces them from the series themselves.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

import pytest

from waterfall.core.cost_settings.interface import IndexThresholds
from waterfall.core.indicators.curving import curve_indices

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, Any]


def _series(name: str, points: list[list[str]]) -> dict[str, Any]:
    return {"name": name, "points": [{"date": day, "amount": amount} for day, amount in points]}


def _indices(data: Example) -> list[dict[str, Any]]:
    watch, alert = Decimal(data["thresholds"]["watch"]), Decimal(data["thresholds"]["alert"])
    curves = {
        "series": [
            _series("planned_value", data["planned_value"]),
            _series("earned_value", data["earned_value"]),
            _series("actual_cost", data["actual_cost"]),
        ]
    }
    at_the_day = Decimal(data["planned_value_at_the_day"])
    return curve_indices(curves, at_the_day, IndexThresholds(watch, alert, watch, alert))


@pytest.mark.requirement("WF-IND-0130-A")
def test_four_months_of_curves_give_a_point_by_month_end_and_a_last_one_at_the_day(
    example: Callable[[str], Example],
) -> None:
    # « Sur un projet dont les courbes de valeur acquise couvrent quatre mois, chaque courbe
    # d'indice porte un point par fin de mois et un dernier à la date de calcul »
    data = example("WF-IND-0130-A#d635bdef585d")
    found = _indices(data)
    assert [each["date"] for each in found] == [each["date"] for each in data["indices"]]
    assert [each["date"] for each in found] == [day for day, _ in data["earned_value"]]


@pytest.mark.requirement("WF-IND-0130-A")
@pytest.mark.story("US-4700")
def test_an_earned_value_of_400_for_an_actual_cost_of_500_gives_an_index_of_cost_of_0_8(
    example: Callable[[str], Example],
) -> None:
    # « avec une valeur acquise cumulée de 400 pour un coût réel cumulé de 500 à la fin d'un mois,
    # l'indice de coût de ce mois vaut 0,8 »
    data = example("WF-IND-0130-A#d635bdef585d")
    found = _indices(data)
    for point, expected in zip(found, cast("list[Example]", data["indices"]), strict=True):
        if expected["cost_index"] is not None:
            assert point["cost_index"]["value"]["value"] == expected["cost_index"]
            assert point["cost_index"]["zone"] == expected["cost_zone"]
            assert point["schedule_index"]["value"]["value"] == expected["schedule_index"]
            assert point["schedule_index"]["zone"] == expected["schedule_zone"]
    assert found[1]["cost_index"]["value"]["value"] == "0.8"


@pytest.mark.requirement("WF-IND-0130-A")
@pytest.mark.story("US-4700")
def test_a_month_without_actual_cost_or_planned_value_is_not_computable_never_zero(
    example: Callable[[str], Example],
) -> None:
    # « un mois sans coût réel ne porte pas de point d'indice de coût » : dit non calculable, sans
    # zone, jamais zéro (WF-IND-0010).
    data = example("WF-IND-0130-A#d635bdef585d")
    january = _indices(data)[0]
    reasons = data["not_computable"]["2026-01-31"]
    assert january["cost_index"] == {
        "value": {"is_computable": False, "value": None, "reason": reasons["cost_index"]},
        "zone": None,
    }
    assert january["schedule_index"] == {
        "value": {"is_computable": False, "value": None, "reason": reasons["schedule_index"]},
        "zone": None,
    }
