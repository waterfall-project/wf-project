# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the step an occurrence makes on the earned value curves (US-3120).

From their fixtures under ``fixtures/indicators``: the curves of a scope as the indicators write
them without the database (``earned_value_curves_document``), the occurrence as
``occurrence_steps`` gives it, the earned value as the tasks completed give it.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID

import pytest

from waterfall.core.costs.interface import PROJECT
from waterfall.core.indicators.curving import (
    CurveReading,
    OccurrenceMark,
    earned_value_curves_document,
)
from waterfall.core.indicators.shaping import Context

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]
RISK = UUID(int=751)
AT = datetime(2026, 6, 30, 9, tzinfo=UTC)
CONTEXT = Context(UUID(int=1), "draft", AT, PROJECT, is_stored=False)


def _points(data: object) -> list[tuple[date, Decimal]]:
    return [
        (date.fromisoformat(cast("str", each["date"])), Decimal(cast("str", each["amount"])))
        for each in cast("list[dict[str, object]]", data)
    ]


def _mark(data: Example, amount: Decimal) -> OccurrenceMark:
    day = date.fromisoformat(cast("str", data["occurred_on"]))
    return OccurrenceMark(RISK, "Sol instable", day, amount)


def _curves(earned: list[tuple[date, Decimal]], mark: OccurrenceMark) -> dict[str, object]:
    # 80 spent on the 5th, so that the scope has something to draw (a scope without a line or a
    # cost has no point): the actual cost is not what these examples hold.
    costs = [(date(2026, 6, 5), Decimal("80.00"))]
    reading = CurveReading(date(2026, 6, 30), (), (), earned, costs, occurrences=(mark,))
    return cast("dict[str, object]", earned_value_curves_document(reading, CONTEXT))


def _earned_points(document: dict[str, object]) -> list[dict[str, str]]:
    series = cast("list[dict[str, object]]", document["series"])
    found = next(each for each in series if each["name"] == "earned_value")
    return cast("list[dict[str, str]]", found["points"])


@pytest.mark.requirement("WF-IND-0030-A")
def test_a_task_budgeted_at_100_that_a_risk_abandons_contributes_100_at_the_occurrence(
    example: Callable[[str], Example],
) -> None:
    # « Une tâche budgétée à 100 qu'un risque survenu abandonne contribue pour 100 à la valeur
    # acquise à la date de la survenance. » The task, completed by the occurrence on its day, earns
    # its budgeted amount there: the earned value of the curve, read at the end of that month.
    data = example("WF-IND-0030-A#fb843cd7529a")
    earned = _points(data["earned_value"])
    day = date.fromisoformat(cast("str", data["occurred_on"]))
    before = sum((amount for done, amount in earned if done != day), Decimal(0))
    after = sum((amount for _, amount in earned), Decimal(0))
    # The step is what the series gains at the occurrence: the difference of its totals, the
    # budgeted amount of the task; the series reaches the total before plus the step.
    assert after - before == Decimal(cast("str", data["budgeted_amount"]))
    document = _curves(earned, _mark(data, after - before))
    steps = cast("list[dict[str, str]]", document["steps"])
    assert [Decimal(each["amount"]) for each in steps] == [after - before]
    assert Decimal(_earned_points(document)[-1]["amount"]) == before + Decimal(steps[0]["amount"])


@pytest.mark.requirement("WF-IND-0140-A")
def test_after_an_occurrence_on_the_20th_that_abandons_a_task_of_100_the_curve_has_a_step_of_100(
    example: Callable[[str], Example],
) -> None:
    # « Après la survenance, le 20 du mois, d'un risque qui abandonne une tâche budgétée à 100, la
    # courbe de valeur acquise porte au point de ce mois une marche de 100, datée du 20 et
    # attribuée à la survenance. »
    data = example("WF-IND-0140-A#44efc2c3b752")
    step = cast("dict[str, str]", data["step"])
    document = _curves(_points(data["earned_value"]), _mark(data, Decimal(step["amount"])))
    assert document["steps"] == [{**step, "risk_id": str(RISK), "risk_label": "Sol instable"}]
    assert _earned_points(document)[-1]["amount"] == step["amount"]


@pytest.mark.requirement("WF-IND-0140-A")
def test_the_occurrence_of_a_risk_that_reopens_a_completed_task_of_60_makes_a_step_of_minus_60(
    example: Callable[[str], Example],
) -> None:
    # « La survenance d'un risque qui rouvre une tâche terminée budgétée à 60 porte une marche de
    # -60. » The task, completed on the 10th, is open again on the 20th: the earned value, 60
    # before, is nought after, and the step is of what it lost.
    data = example("WF-IND-0140-A#da0d70895bd8")
    step = cast("dict[str, str]", data["step"])
    before = sum((amount for _, amount in _points(data["earned_value_before"])), Decimal(0))
    after = sum((amount for _, amount in _points(data["earned_value_after"])), Decimal(0))
    document = _curves(_points(data["earned_value_after"]), _mark(data, after - before))
    assert document["steps"] == [{**step, "risk_id": str(RISK), "risk_label": "Sol instable"}]
