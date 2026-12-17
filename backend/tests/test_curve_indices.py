# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The indices of each month, served with the curves of the earned value (US-4700/L1).

At each point of the earned value, the two indices deduced from the series themselves, not
computable where their denominator is nought, classified on the thresholds of the day; the last,
at the date of calculation, those of the indicators; the curves a marking kept read the same way,
their document untouched; the cost curve carries none. The project is the one of ``curves_support``.
Every answer is checked against the contract.
"""

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from costs_support import load_import
from curves_support import COST_CURVE, EARNED_VALUE_CURVES, TODAY, curve, over_three_months, series
from day_indicators_support import Planned, completed, dated, indicators, priced
from indicators_support import clock_setter, marked, thresholds
from planning_support import DAY
from projects_support import scene as make_scene

from waterfall.core.indicators.interface import stored_document
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from day_indicators_support import Priced
    from indicators_support import Clock
    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Give the means to set the day the curves are computed on."""
    return clock_setter(monkeypatch)


def overspent(api: ContractClient, stage: Scene, clock: Clock) -> Priced:
    """Write the project of ``curves_support`` with 1 000 spent for 400 earned; set the clock."""
    found = priced(
        api, stage, [Planned("Études", "400", None, "30"), Planned("Câblage", "600", None, "60")]
    )
    completed(found.tree, "Études", DAY + timedelta(days=4))
    load_import(
        stage,
        UUID(stage.project["project_id"]),
        [dated("FA-1", None, "1000.00", DAY + timedelta(days=3))],
    )
    clock(TODAY)
    return found


def month(point: dict[str, Any], name: str) -> tuple[Any, str | None, Any]:
    """Give an index of a point as its value, its reason and its zone."""
    value = point[name]["value"]
    return value["value"], value["reason"], point[name]["zone"]


@pytest.mark.requirement("WF-IND-0130-A")
def test_the_curves_give_a_point_of_indices_at_each_point_of_the_earned_value(
    api: ContractClient, stage: Scene, clock: Clock
) -> None:
    # « chaque courbe d'indice porte un point par fin de mois et un dernier à la date de calcul »
    # The indices are served with the curves, at the dates of the series of the earned value: the
    # end of October, then the day of the calculation, the reading of the scenario.
    over_three_months(api, stage, clock)
    body = curve(api, stage, EARNED_VALUE_CURVES)
    earned = series(body, "earned_value")
    assert [each["date"] for each in body["indices"]] == [day for day, _ in earned]
    assert [each["date"] for each in body["indices"]][-1] == TODAY.isoformat()
    assert len(body["indices"]) > 1


@pytest.mark.requirement("WF-IND-0130-A")
def test_a_month_without_actual_cost_or_planned_value_is_not_computable_never_zero(
    api: ContractClient, stage: Scene, clock: Clock
) -> None:
    # « un mois sans coût réel ne porte pas de point d'indice de coût » : the end of October, where
    # nothing is spent nor planned, says so and has no zone, instead of a zero (WF-IND-0010).
    over_three_months(api, stage, clock)
    first = curve(api, stage, EARNED_VALUE_CURVES)["indices"][0]
    assert first["date"] == "2026-10-31"
    assert month(first, "cost_index") == (None, "no_actual_cost", None)
    assert month(first, "schedule_index") == (None, "no_planned_value", None)


@pytest.mark.requirement("WF-IND-0130-A")
def test_the_last_point_has_the_indices_of_the_card_zones_included(
    api: ContractClient, stage: Scene, clock: Clock
) -> None:
    # Propre à l'US : the last point, at the date of calculation, carries the indices the card
    # shows for the project — 400 earned for 100 spent, and the planned value of the day.
    over_three_months(api, stage, clock)
    card = indicators(api, stage)
    last = curve(api, stage, EARNED_VALUE_CURVES)["indices"][-1]
    assert last["cost_index"] == card["cost_index"]
    assert last["schedule_index"] == card["schedule_index"]
    assert month(last, "cost_index")[0] == "4"


@pytest.mark.requirement("WF-IND-0130-A")
def test_the_zones_of_the_points_follow_the_thresholds_of_the_day(
    api: ContractClient, stage: Scene, clock: Clock
) -> None:
    # « les deux seuils sont tracés » : 400 earned for 1 000 spent, the cost index of the last point
    # is 0.4, in alert on the thresholds 0.9 and 0.8; with them lowered to 0.5 and 0.3 the same
    # value is in watch — the card agreeing.
    overspent(api, stage, clock)
    last = curve(api, stage, EARNED_VALUE_CURVES)["indices"][-1]
    assert month(last, "cost_index") == ("0.4", None, "alert")
    thresholds(stage, "0.5", "0.3")
    last = curve(api, stage, EARNED_VALUE_CURVES)["indices"][-1]
    assert month(last, "cost_index") == ("0.4", None, "watch")
    assert last["cost_index"] == indicators(api, stage)["cost_index"]
    assert last["schedule_index"] == indicators(api, stage)["schedule_index"]


@pytest.mark.requirement("WF-IND-0130-A")
def test_the_cost_curve_carries_no_indices(api: ContractClient, stage: Scene, clock: Clock) -> None:
    # Propre à l'US : the cost curve carries no earned value, its ``indices`` are null, for both
    # kinds of the cost curve.
    over_three_months(api, stage, clock)
    for query in ("", "?payment_delays=true"):
        assert curve(api, stage, COST_CURVE, query)["indices"] is None


@pytest.mark.requirement("WF-DAT-0040-A")
def test_the_curves_a_marking_kept_have_their_indices_deduced_at_the_reading(
    api: ContractClient, stage: Scene, clock: Clock, database: Database
) -> None:
    # « l'évolution d'une révision marquée, lue à sa date, est celle de ses courbes conservées » :
    # the document kept is not rewritten — it holds no ``indices`` — and the reading deduces them
    # from its series, classified on the thresholds of the day, the last the card the marking kept.
    found = overspent(api, stage, clock)
    revision_id = found.tree.revision["revision_id"]
    clock(utc_now().date() + timedelta(days=1))
    marked(stage, found.tree.revision, "Revue de novembre")
    query = f"?revision_id={revision_id}"
    kept = curve(api, stage, EARNED_VALUE_CURVES, query)
    assert kept["context"]["is_stored"] is True
    assert [each["date"] for each in kept["indices"]] == [
        day for day, _ in series(kept, "earned_value")
    ]
    assert month(kept["indices"][-1], "cost_index") == ("0.4", None, "alert")
    thresholds(stage, "0.5", "0.3")
    last = curve(api, stage, EARNED_VALUE_CURVES, query)["indices"][-1]
    assert month(last, "cost_index") == ("0.4", None, "watch")
    assert last["schedule_index"] == indicators(api, stage, query)["schedule_index"]
    assert curve(api, stage, COST_CURVE, query)["indices"] is None
    with database.transaction() as session:
        document = stored_document(session, UUID(revision_id), "earned_value_curves", "project")
    assert document is not None
    assert "indices" not in document
