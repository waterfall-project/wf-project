# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the earned value, the time/time diagram and the budget curve (US-4730).

Without a base, from their fixtures under ``fixtures/indicators``: the earned value of a task from
the day of its completion (WF-IND-0030) and the schedule index of a project completed on time
(WF-IND-0080), by the series the curves draw; the points of a milestone of the time/time diagram,
review by review, and the mark of its forecast date overdue (``milestone_points``,
WF-IND-0090); the curve of the reference budget, its step
at an amendment merged and its amounts shifted by their payment delay (``cost_curve_document``,
WF-IND-0100). The lines are those the reading of a revision gives, each on a task of a week of
forty hours.
"""

from datetime import date, datetime
from decimal import Decimal
from itertools import pairwise
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import pytest

from waterfall.core.costs.interface import PROJECT
from waterfall.core.estimate.interface import (
    IndicatorLine,
    Placement,
    payment_delay_of,
    planned_value_at,
)
from waterfall.core.indicators.computing import Basis
from waterfall.core.indicators.curving import (
    CurveReading,
    InForce,
    cost_curve_document,
    earned_value_curves_document,
    references_before,
)
from waterfall.core.indicators.interface import milestone_points, schedule_index
from waterfall.core.indicators.series import cumulative_until
from waterfall.core.indicators.shaping import Context
from waterfall.core.planning.interface import IndicatorTask, WorkInstant, weekly_calendar
from waterfall.core.revisions.interface import references_in_force

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]
Figures = dict[str, str]
EIGHT, NOUGHT = Decimal(8), Decimal(0)
HOURS = (EIGHT, EIGHT, EIGHT, EIGHT, EIGHT, NOUGHT, NOUGHT)
WEEK = weekly_calendar(HOURS)
AT = datetime.fromisoformat("2027-03-10T09:00:00Z")
CONTEXT = Context(UUID(int=1), "draft", AT, PROJECT, is_stored=False)


def _day(value: object) -> date:
    return date.fromisoformat(cast("str", value))


def _line(task: Figures, amount: str, *, delay: int = 0, provision: bool = False) -> IndicatorLine:
    """Give a line of a task worked from its start to the end of its finish, its delay given."""
    node = uuid4()
    placement = Placement(
        WEEK, WorkInstant(_day(task["start"])), WorkInstant(_day(task["finish"]), EIGHT)
    )
    value = Decimal(amount)
    held = payment_delay_of(delay, is_provision=provision)
    return IndicatorLine(
        node, node, node, None, None, value, value, held, placement, is_provision=provision
    )


def _series(document: dict[str, object], name: str) -> list[dict[str, str]]:
    found = cast("list[dict[str, object]]", document["series"])
    points = next(each for each in found if each["name"] == name)["points"]
    return cast("list[dict[str, str]]", points)


@pytest.mark.requirement("WF-IND-0030-A")
def test_a_task_completed_on_the_12th_earns_from_that_day_and_not_at_the_next_review(
    example: Callable[[str], Example],
) -> None:
    # « Une tâche terminée le 12 du mois contribue à la valeur acquise dès cette date, non à la
    # revue suivante. » The last point of the series is the day read, the 12th, not the month-end.
    data = example("WF-IND-0030-A#c3aebc79b97d")
    done = _day(data["completed_on"])
    earned = [(done, Decimal(cast("str", data["budgeted_amount"])))]
    # A cost of the month, so that the scope has something to draw.
    costs = [(done.replace(day=1), Decimal(1))]
    for day, expected in ((_day(data["eve"]), "earned_on_the_eve"), (done, "earned_on_completion")):
        document = earned_value_curves_document(CurveReading(day, (), (), earned, costs), CONTEXT)
        last = _series(cast("dict[str, object]", document), "earned_value")[-1]
        assert (last["date"], last["amount"]) == (day.isoformat(), data[expected])


@pytest.mark.requirement("WF-IND-0080-A")
def test_a_project_whose_tasks_are_all_completed_at_the_finish_of_the_reference_shows_1(
    example: Callable[[str], Example],
) -> None:
    # « Un projet dont toutes les tâches sont terminées à la date de fin prévue par la référence
    # affiche 1. » At that date, every line is planned and every task earned.
    data = example("WF-IND-0080-A#5854f69feeaf")
    tasks = cast("list[Figures]", data["tasks"])
    lines = [_line(each, each["budgeted_amount"]) for each in tasks]
    finish = max(_day(each["finish"]) for each in tasks)
    planned = planned_value_at(lines, finish)
    completions = [(_day(each["finish"]), Decimal(each["budgeted_amount"])) for each in tasks]
    earned = cumulative_until(completions, finish)[-1].amount
    assert schedule_index(earned, planned).value == Decimal(cast("str", data["schedule_index"]))


def _milestone_drawn(data: Example, name: str) -> tuple[list[Figures], dict[str, object]]:
    """Draw the milestone of the fixture, not completed: give its reviews named and the drawing."""
    reviews = cast("list[Figures]", cast("dict[str, object]", data[name])["reviews"])
    lineage, finish = uuid4(), _day(data["finish"])
    task = IndicatorTask(
        node_id=lineage,
        lineage_id=lineage,
        label="Réception",
        parent_id=None,
        is_summary=False,
        is_milestone=True,
        progress="not_started",
        started_on=None,
        completed_on=None,
        start=WorkInstant(finish, EIGHT),
        finish=WorkInstant(finish, EIGHT),
        calendar_hours=HOURS,
        origin_risk_id=None,
    )
    kept = [(uuid4(), datetime.fromisoformat(each["marked_at"])) for each in reviews]
    forecasts = {
        revision: {lineage: _day(each["forecast_date"])}
        for (revision, _), each in zip(kept, reviews, strict=True)
    }
    return reviews, milestone_points(task, kept, forecasts)


def _milestone(data: Example, name: str) -> list[tuple[str, str]]:
    """Give the points of a milestone each review of which marks its forecast, not overdue."""
    reviews, milestone = _milestone_drawn(data, name)
    points = cast("list[Figures]", milestone["points"])
    # Only the marked reviews give points, each at its marking: none of the current day.
    drawn = [(each["marked_at"], each["forecast_date"]) for each in points]
    assert drawn == [(each["marked_at"], each["forecast_date"]) for each in reviews]
    assert {each["kind"] for each in points} == {"marking"}
    return drawn


@pytest.mark.requirement("WF-IND-0090-A")
def test_a_milestone_forecast_on_30_june_by_three_successive_reviews_draws_a_horizontal(
    example: Callable[[str], Example],
) -> None:
    # « Un jalon prévu au 30 juin dans trois revues successives trace une horizontale. »
    data = example("WF-IND-0090-A#eee08fe6b818")
    drawn = _milestone(data, "horizontal")
    assert {forecast for _, forecast in drawn} == {data["finish"]}
    assert len({marked for marked, _ in drawn}) == len(drawn)


@pytest.mark.requirement("WF-IND-0090-A")
def test_a_milestone_still_forecast_on_30_june_by_the_review_of_august_is_marked_overdue(
    example: Callable[[str], Example],
) -> None:
    # « Un jalon prévu au 30 juin par une révision marquée en mai, non terminé, que la révision
    # marquée en août prévoit toujours au 30 juin, porte au 30 juin, sur la diagonale, un repère de
    # date prévue dépassée, distinct du point de terminaison. »
    data = example("WF-IND-0090-A#b198d7334a38")
    reviews, milestone = _milestone_drawn(data, "overdue")
    finish = cast("str", data["finish"])
    of_may, of_august = cast("list[Figures]", milestone["points"])
    assert of_may == {"kind": "marking", **reviews[0]}
    # On the diagonal: the instant of the point is the day forecast, not the marking of August.
    assert of_august == {
        "kind": "overdue",
        "marked_at": f"{finish}T00:00:00Z",
        "forecast_date": finish,
    }
    # Not the point of completion: the milestone is not completed, and no point ends it.
    assert milestone["completed_on"] is None


def _months(text: str) -> int:
    day = date.fromisoformat(text[:10])
    return day.year * 12 + day.month


@pytest.mark.requirement("WF-IND-0090-A")
def test_a_milestone_pushed_back_a_month_at_each_of_three_monthly_reviews_draws_a_slope_of_1(
    example: Callable[[str], Example],
) -> None:
    # « Un jalon repoussé d'un mois à chacune de trois revues mensuelles trace une droite de pente
    # 1. » Each review a month after the one before moves the forecast a month further.
    data = example("WF-IND-0090-A#e71e7076f679")
    drawn = _milestone(data, "pushed_back")
    slope = cast("int", cast("dict[str, object]", data["pushed_back"])["slope"])
    for (marked, forecast), (then_marked, then_forecast) in pairwise(drawn):
        moved = _months(then_forecast) - _months(forecast)
        assert moved == slope * (_months(then_marked) - _months(marked)) == slope


@pytest.mark.requirement("WF-IND-0100-A")
def test_an_amendment_from_1000_to_1200_steps_the_budget_by_the_gap_of_the_two_cumulated(
    example: Callable[[str], Example],
) -> None:
    # « Après contractualisation d'un avenant qui porte le budget de 1 000 à 1 200, la courbe du
    # budget présente, au point du mois de l'avenant, une marche égale à l'écart des deux cumulés
    # à cette date, et atteint 1 200 à la date de fin de la nouvelle référence. »
    data = example("WF-IND-0100-A#a494a6a86a06")
    tasks = cast("list[Figures]", data["tasks"])
    before = tuple(_line(each, each["before"]) for each in tasks)
    after = tuple(_line(each, each["after"]) for each in tasks)
    reading = CurveReading(
        _day(data["day"]),
        after,
        (),
        (),
        (),
        earlier=(InForce(_day(data["first_marked_on"]), before),),
        since=_day(data["amendment_merged_on"]),
    )
    document = cast(
        "dict[str, object]", cost_curve_document(reading, CONTEXT, payment_delays=False)
    )
    assert _series(document, "reference_budget") == data["reference_budget"]
    assert document["steps"] == data["steps"]


@pytest.mark.requirement("WF-IND-0100-A")
def test_a_payment_delay_of_60_days_shifts_the_budget_and_the_projection_but_not_the_provisions(
    example: Callable[[str], Example],
) -> None:
    # « Avec un délai de paiement de 60 jours saisi sur toutes les lignes, main-d'œuvre comprise,
    # chaque montant de la courbe du budget de référence est compté au mois de sa date décalée de
    # 60 jours ; ceux de la projection le sont aussi, hormis les lignes de provision, qui restent à
    # leur date ; le coût réel n'est pas décalé. »
    data = example("WF-IND-0100-A#e82fb54dd583")
    delay = cast("int", data["payment_delay_days"])
    labour_task, provision_task = (cast("Figures", data[name]) for name in ("labour", "provision"))
    labour = _line(labour_task, labour_task["amount"], delay=delay)
    provision = _line(provision_task, provision_task["amount"], delay=delay, provision=True)
    costs = [
        (_day(each["date"]), Decimal(each["amount"]))
        for each in cast("list[Figures]", data["costs"])
    ]
    reading = CurveReading(
        _day(data["day"]),
        (labour,),
        ((labour, labour.reestimated_amount), (provision, provision.reestimated_amount)),
        (),
        costs,
    )
    document = cast("dict[str, object]", cost_curve_document(reading, CONTEXT, payment_delays=True))
    for name in ("reference_budget", "project_manager_projection", "actual_cost"):
        assert _series(document, name) == data[name], name


@pytest.mark.requirement("WF-IND-0100-A")
def test_an_offer_designated_by_mistake_and_replaced_before_any_actual_cost_draws_no_step(
    example: Callable[[str], Example],
) -> None:
    # « Un projet dont l'offre v2, désignée par erreur, est remplacée par v3 avant tout coût réel
    # présente la courbe du budget de v3 seule, sans marche. » The designation of v3 corrects that
    # of v2 (v3 marked before v2 was designated): v2 is no reference the project had.
    data = example("WF-IND-0100-A#c0554918c80b")
    task = cast("Figures", data["task"])
    designations: list[tuple[UUID, datetime, datetime]] = []
    held: dict[UUID, IndicatorLine] = {}
    for name in ("v2", "v3"):
        each = cast("Figures", data[name])
        revision = uuid4()
        held[revision] = _line(task, each["amount"])
        designations.append(
            (
                revision,
                datetime.fromisoformat(each["marked_at"]),
                datetime.fromisoformat(each["designated_at"]),
            )
        )
    history = references_in_force(designations)
    v3 = designations[1][0]
    assert [revision for revision, _ in history] == [v3]
    # What ``earlier_references`` draws the curve from, the lines of a reference given (#6610).
    earlier, since = references_before(
        history, Basis(uuid4(), v3, v3), lambda revision: (held[revision],)
    )
    reading = CurveReading(_day(data["day"]), (held[v3],), (), (), (), earlier=earlier, since=since)
    document = cast(
        "dict[str, object]", cost_curve_document(reading, CONTEXT, payment_delays=False)
    )
    assert _series(document, "reference_budget") == data["reference_budget"]
    assert document["steps"] == data["steps"]
