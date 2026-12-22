# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the trend and of the coverage of the risks (US-4730), without a base.

The trend of an identified risk, its product of severity by probability against the one of the
marked revision before (``trend_of``, WF-RIS-0040), and the coverage of the risks of a revision, the
reserve less the provisions left and the cost of the occurred (``coverage_from``, WF-RIS-0050), each
evaluation as a revision holds it, from the fixtures ``fixtures/risks/trend.json`` and
``fixtures/risks/coverage.json``. The reserve is given, but where the example is of the share the
designation of the reference writes (``shares_written``, US-4730/L2); what an occurred risk costs
today is its frozen share and the lines it added (``frozen_share``, ``occurred_costs``). The
amendments that follow the occurrence are merged in memory (``structures_support``, US-4730/L3).
"""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest
from structures_support import Structure, merge

from waterfall.core.estimate.indicating import Row, total_amount
from waterfall.core.estimate.interface import IndicatorLine, Placement
from waterfall.core.estimate.remaining.comparing import budgets_of
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import WorkInstant, weekly_calendar
from waterfall.core.risks.applying import frozen_share
from waterfall.core.risks.commands import IDENTIFIED, OCCURRED
from waterfall.core.risks.interface import RiskFigures, coverage_from
from waterfall.core.risks.reading import occurred_costs, provision_of, trend_of
from waterfall.core.risks.sharing import shares_written
from waterfall.core.risks.tables import RiskEvaluation

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from waterfall.core.estimate.interface import Coverage

Example = dict[str, object]
Figures = dict[str, object]
DAY = WorkInstant(date(2026, 3, 2))
PLACEMENT = Placement(weekly_calendar((Decimal(8),) * 5 + (Decimal(0),) * 2), DAY, DAY)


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


def _estimate_line(amount: Decimal) -> EstimateLine:
    """Give a line of a project without a reference, at an amount: its budget is not set yet."""
    return EstimateLine(
        node_id=uuid4(), cost_category_id=uuid4(), budgeted_amount=None, reestimated_amount=amount
    )


@pytest.mark.requirement("WF-RIS-0050-A")
def test_a_project_costed_at_1000_with_a_risk_of_200_at_30_percent_has_a_reserve_of_60(
    example: Callable[[str], Example],
) -> None:
    # « Sur un projet chiffré à 1 000 portant un risque de gravité 200 à 30 %, le devis totalise
    # 1 060, le budget de référence 1 000 et la réserve 60. » The estimate counts the provision
    # line, the budget leaves it out, and the share the designation writes is the reserve. That it
    # is written, and summed over the risks, is held on the base, by the test of the same name of
    # ``test_risk_coverage.py``.
    data = cast("Figures", example("WF-RIS-0050-A#ba9e53e8bcb3")["designation"])
    evaluation = _evaluation(cast("Figures", data["risk"]))
    severity, probability = evaluation.severity, evaluation.probability
    assert severity is not None
    provision = _estimate_line(provision_of(severity, probability))
    lines = [_estimate_line(_decimal(data, "project_line")), provision]
    rows = [
        Row(each.node_id, each.cost_category_id, None, each.reestimated_amount, is_labour=False)
        for each in lines
    ]
    assert total_amount(rows, {}).value == _decimal(data, "estimate")
    budgets = budgets_of(lines, {provision.node_id})
    assert budgets == {"unassigned": _decimal(data, "reference_budget")}
    shares = shares_written([evaluation], {})
    assert shares == {evaluation.risk_id: _decimal(data, "reserve")}
    risk = RiskFigures(evaluation.risk_id, evaluation.state, severity, probability)
    found = coverage_from(shares[evaluation.risk_id], [risk], {})
    assert (found.reserve, found.coverage_variance) == (_decimal(data, "reserve"), Decimal(0))


def _line(amount: str, origin: UUID | None) -> IndicatorLine:
    """Give a line of a revision at its re-estimated amount, its task added by a risk or not."""
    node, value = uuid4(), Decimal(amount)
    return IndicatorLine(node, node, node, origin, None, Decimal(0), value, 0, PLACEMENT)


@pytest.mark.requirement("WF-RIS-0050-A")
def test_the_lines_of_a_risk_occurred_at_250_reestimated_at_300_leave_the_variance_at_minus_190(
    example: Callable[[str], Example],
) -> None:
    # « Sur le projet dont le risque est survenu à 250, la réestimation à 300 des lignes qui en
    # sont issues présente 300 en regard de 250, et laisse l'écart de couverture à -190. » The
    # lines added hold the whole cost: the occurrence froze nothing beside them.
    data = cast("Figures", example("WF-RIS-0050-A#8bab623f59d2")["reestimated"])
    cost = _decimal(data, "occurrence_cost")
    risk = RiskFigures(uuid4(), "occurred", cost, Decimal("0.30"), cost)
    frozen = [(risk.risk_id, frozen_share(cost, _decimal(data, "added")))]
    for name, presented in (
        ("added_lines", "occurrence_cost"),
        ("added_lines_reestimated", "occurred_reestimated"),
    ):
        lines = [_line(each, risk.risk_id) for each in cast("list[str]", data[name])]
        today = occurred_costs(frozen, lines)
        found = coverage_from(_decimal(data, "reserve"), [risk], today)
        assert found.occurred_reestimated == _decimal(data, presented), name
        assert found.occurred_cost == cost, name
        assert found.coverage_variance == _decimal(data, "coverage_variance"), name


@pytest.mark.requirement("WF-RIS-0050-A")
def test_a_risk_at_250_of_150_added_and_100_modified_follows_the_lines_added_alone(
    example: Callable[[str], Example],
) -> None:
    # « Un risque survenu à 250, dont 150 de lignes ajoutées et 100 de lignes modifiées, présente
    # 250 en regard de 250 ; la réestimation à 200 des lignes ajoutées présente 300, et celle des
    # lignes modifiées ne change pas ce montant. » A line modified names no risk.
    data = cast("Figures", example("WF-RIS-0050-A#a69535a39dd6")["added_and_modified"])
    risk, cost = uuid4(), _decimal(data, "occurrence_cost")
    frozen = [(risk, frozen_share(cost, _decimal(data, "added_line")))]
    for added, modified, presented in (
        ("added_line", "modified_line", "occurred_reestimated"),
        ("added_line_reestimated", "modified_line", "after_the_added_line"),
        ("added_line_reestimated", "modified_line_reestimated", "after_the_modified_line"),
    ):
        lines = [_line(cast("str", data[added]), risk), _line(cast("str", data[modified]), None)]
        assert occurred_costs(frozen, lines) == {risk: _decimal(data, presented)}, presented


def _amended(
    data: Figures, case: str, amend: Callable[[Structure], None], *new: RiskEvaluation
) -> None:
    """Merge an amendment after the occurrence at 250; hold the budget and the coverage of a case.

    ``amend`` what the differential changes, ``new`` the risk declared since, its provision line in
    the main structure. The reserve is the sum of the shares, which the base makes (``reserve_of``).
    """
    occurred = _evaluation(cast("Figures", data["occurred"]))
    occurred.state = OCCURRED
    occurred.occurrence_cost = _decimal(cast("Example", data["occurred"]), "occurrence_cost")
    main = Structure()
    amount = cast("str", data["project_line"])
    main.line(main.task("Étude"), "Plans", disbursement=amount, budgeted=amount)
    issued = main.task("Reprise", origin=occurred.risk_id)
    for label, added in zip(("Pose", "Essai"), cast("list[str]", data["added_lines"]), strict=True):
        main.line(issued, label, disbursement=added, budgeted="0.00")
    evaluations = [occurred, *new]
    for each in new:
        assert each.severity is not None
        main.provision(issued, provision_of(each.severity, each.probability))
    amendment = main.copied()
    amend(amendment)
    merge(main, amendment)
    expected = cast("Example", data[case])
    budgets = budgets_of(list(main.lines.values()), main.provisions)
    assert budgets == {"unassigned": _decimal(expected, "reference_budget")}
    shares = shares_written(evaluations, {occurred.risk_id: _decimal(data, "held_share")})
    risks = [
        RiskFigures(each.risk_id, each.state, each.severity, each.probability, each.occurrence_cost)
        for each in evaluations
        if each.severity is not None
    ]
    found = coverage_from(sum(shares.values(), Decimal(0)), risks, {})
    assert found.reserve == _decimal(expected, "reserve")
    assert found.remaining_provisions == _decimal(expected, "remaining_provisions")
    assert found.coverage_variance == _decimal(expected, "coverage_variance")


@pytest.mark.requirement("WF-RIS-0050-A")
def test_after_an_occurrence_at_250_three_amendments_leave_the_variance_at_minus_190(
    example: Callable[[str], Example],
) -> None:
    # « Sur le projet dont le risque est survenu à 250 : un avenant qui ne touche pas aux risques
    # laisse la réserve à 60 et l'écart de couverture à -190 ; un avenant qui intègre au budget de
    # référence les lignes de ce risque porte le budget de référence à 1 250 et laisse la réserve à
    # 60 et l'écart à -190 ; un avenant qui déclare un nouveau risque de provision 50 porte la
    # réserve à 110 et les provisions restantes à 50, et laisse l'écart à -190. » That the shares
    # are written and summed is held on the base, by the three tests ``test_an_amendment_that_…`` of
    # ``test_risk_coverage_merged.py``: ``…_does_not_touch_the_risks_…``,
    # ``…_integrates_the_lines_of_the_risk_…`` and ``…_declares_a_risk_of_50_…``.
    data = cast("Figures", example("WF-RIS-0050-A#f3002ed87630")["amended_after_the_occurrence"])

    def untouched(amendment: Structure) -> None:
        amendment.task("Recette")

    def integrated(amendment: Structure) -> None:
        amounts = cast("list[str]", data["integrated_lines"])
        for line, amount in zip(list(amendment.lines.values())[1:], amounts, strict=True):
            amendment.reestimate(line, unit_disbursement=Decimal(amount))

    _amended(data, "untouched", untouched)
    _amended(data, "integrated", integrated)
    _amended(data, "declared", untouched, _evaluation(cast("Figures", data["new_risk"])))
