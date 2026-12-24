# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the severity of a risk (US-4730/L4), without a base.

The gap its own estimate makes to the project (``severity_of``, WF-RIS-0080), which is its cost once
it occurs (WF-RIS-0050), from ``fixtures/risks/severity.json``. The totals of the two sides are
given by category of cost, one line in each: the lines of one category are summed in SQL, which
``test_an_own_estimate_that_adds_two_lines_of_120_and_80_gives_a_severity_of_200``
(``test_risk_severity.py``) holds on the base, its two lines in one category.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import pytest

from waterfall.core.estimate.costing import Basis, basis_from, priced
from waterfall.core.estimate.indicating import Row, total_amount
from waterfall.core.estimate.provisioning import ProvisionEntry, provision_line
from waterfall.core.estimate.severities import severity_of
from waterfall.core.planning.interface import BearingTask, FacetCreation, WorkInstant
from waterfall.core.projects.interface import ProjectFacts
from waterfall.core.risks.commands import IDENTIFIED
from waterfall.core.risks.reading import provision_of, recorded_severity
from waterfall.core.risks.tables import RiskEvaluation
from waterfall.platform.audit import Act

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.tables import EstimateLine

Example = dict[str, object]
AT = datetime(2026, 3, 2, 9, tzinfo=UTC)
WEEK = (Decimal(8),) * 5 + (Decimal(0),) * 2
# ``provision_line`` reads no session: none is given.
NO_SESSION = cast("Session", None)
CATEGORIES = {name: uuid4() for name in ("Études", "Matériel", "Transport", "Montage", "Câbles")}


def _totals(case: Example, side: str) -> dict[UUID, Decimal]:
    """Give the totals by category of a side of an example, its own estimate or its base."""
    amounts = cast("dict[str, str]", case[side])
    return {CATEGORIES[name]: Decimal(amount) for name, amount in amounts.items()}


def _severity(case: Example) -> Decimal:
    """Give the severity of an example, none of whose categories is of a provision."""
    return severity_of(_totals(case, "own"), _totals(case, "base"), set(CATEGORIES.values()))


@pytest.mark.requirement("WF-RIS-0080-A")
def test_two_lines_of_120_and_80_added_give_a_severity_of_200(
    example: Callable[[str], Example],
) -> None:
    # « Un devis propre qui ajoute deux lignes de 120 et 80 donne une gravité de 200. »
    case = cast("Example", example("WF-RIS-0080-A#3a9a16157bae")["added"])
    assert _severity(case) == Decimal(cast("str", case["severity"]))


@pytest.mark.requirement("WF-RIS-0080-A")
def test_a_line_of_300_added_and_a_task_of_100_abandoned_give_a_severity_of_200(
    example: Callable[[str], Example],
) -> None:
    # « Un devis propre qui ajoute une ligne de 300 et abandonne une tâche dont les lignes
    # totalisent 100 donne une gravité de 200. »
    case = cast("Example", example("WF-RIS-0080-A#b9862643d55d")["replaced"])
    assert _severity(case) == Decimal(cast("str", case["severity"]))


@pytest.mark.requirement("WF-RIS-0080-A")
def test_a_line_carried_from_100_to_130_gives_a_severity_of_30(
    example: Callable[[str], Example],
) -> None:
    # « Un devis propre qui porte de 100 à 130 le montant réestimé d'une ligne existante donne une
    # gravité de 30. »
    case = cast("Example", example("WF-RIS-0080-A#f6d9bb91f45c")["modified"])
    assert _severity(case) == Decimal(cast("str", case["severity"]))


@pytest.mark.requirement("WF-RIS-0080-A")
def test_a_line_of_1000_pushed_into_the_next_year_at_3_percent_counts_30(
    example: Callable[[str], Example],
) -> None:
    # « Sur un projet au taux d'inflation de 3 %, un devis propre dont une tâche ajoutée repousse de
    # l'année de référence à la suivante la consommation d'une ligne de 1 000 compte 30 dans la
    # gravité. » The two amounts are those of the pricing, on the dates of the two years. That the
    # task added pushes the line there is the engine's, held on the base by
    # ``test_a_task_added_that_pushes_a_line_of_1000_into_the_next_year_counts_30_at_3_percent``
    # (``test_risk_severity.py``).
    case = cast("Example", example("WF-RIS-0080-A#a89181f35d17")["pushed"])
    year, revision = cast("int", case["reference_year"]), uuid4()
    inflation = Decimal(cast("str", case["inflation_rate"]))
    facts = ProjectFacts("pricing", revision, inflation, Decimal(0), None, None)
    basis = basis_from(facts, revision, year, None)
    line = Decimal(cast("str", case["line"]))

    def totals(consumed: int) -> dict[UUID, Decimal]:
        start = WorkInstant(date(consumed, 1, 11))
        finish = WorkInstant(date(consumed, 1, 15), Decimal(8))
        bearer = BearingTask(
            uuid4(), revision, "Livraison", start, finish, WEEK, "not_started", is_main=True
        )
        return {CATEGORIES["Matériel"]: priced(line, bearer, basis, None).reestimated}

    base, own = totals(year), totals(year + 1)
    assert base == {CATEGORIES["Matériel"]: line}
    assert severity_of(own, base, base.keys()) == Decimal(cast("str", case["severity"]))


def _provision_line(amount: Decimal) -> EstimateLine:
    """Give the provision line of a risk declared on a task of a week, at this amount."""
    revision = uuid4()
    start, finish = WorkInstant(date(2026, 3, 2)), WorkInstant(date(2026, 3, 6), Decimal(8))
    bearer = BearingTask(
        uuid4(), revision, "Étude", start, finish, WEEK, "not_started", is_main=True
    )
    entry = ProvisionEntry("Retard", uuid4(), None, amount)
    creation = FacetCreation(NO_SESSION, uuid4(), revision, uuid4(), bearer, entry, Act(None, AT))
    basis = Basis(revision, 2026, Decimal(0), has_reference=False, activity_id=None)
    return provision_line(creation, entry, basis)


@pytest.mark.requirement("WF-RIS-0080-A")
def test_an_own_estimate_that_only_abandons_a_task_of_100_bears_no_provision_and_changes_no_total(
    example: Callable[[str], Example],
) -> None:
    # « Un devis propre qui n'abandonne qu'une tâche de 100 donne une gravité de -100 : le registre
    # présente le risque comme une opportunité, sa provision est nulle, et le total du devis est
    # celui du projet sans lui. » That the register gives the severity signed, and that the total of
    # the project is unchanged once its lines are written, are held on the base, by
    # ``test_an_own_estimate_that_only_abandons_a_task_of_100_is_an_opportunity_of_minus_100``
    # (``test_risk_severity.py``). Here the total counts the provision line the production gives
    # (``provision_line``), not written.
    case = cast("Example", example("WF-RIS-0080-A#bf900fdf50f0")["abandoned"])
    severity = _severity(case)
    assert severity == Decimal(cast("str", case["severity"]))
    provision = provision_of(severity, Decimal(cast("str", case["probability"])))
    assert provision == Decimal(cast("str", case["provision"]))
    lines = [
        Row(uuid4(), category, None, amount, is_labour=False)
        for category, amount in _totals(case, "base").items()
    ]
    line = _provision_line(provision)
    borne = Row(line.node_id, line.cost_category_id, None, line.reestimated_amount, is_labour=False)
    expected = Decimal(cast("str", case["estimate"]))
    assert total_amount([*lines, borne], {}).value == total_amount(lines, {}).value == expected


@pytest.mark.requirement("WF-RIS-0050-A")
def test_a_risk_that_abandons_a_task_of_100_and_adds_a_line_of_300_costs_200_at_its_occurrence(
    example: Callable[[str], Example],
) -> None:
    # « Un risque survenu qui abandonne une tâche de 100 et ajoute une ligne de 300 a un coût à la
    # survenance de 200. » The cost is the severity recorded when the risk occurs
    # (``recorded_severity``). That the occurrence writes it is held on the base, by the test of the
    # same name of ``test_risk_occurred_cost.py``.
    case = cast("Example", example("WF-RIS-0050-A#805fb12808c2")["replaced"])
    evaluation = RiskEvaluation(state=IDENTIFIED, severity=_severity(case), occurrence_cost=None)
    assert recorded_severity(evaluation) == Decimal(cast("str", case["occurrence_cost"]))


@pytest.mark.requirement("WF-RIS-0080-A")
def test_a_category_that_does_not_count_is_left_out_of_the_severity_on_both_sides(
    example: Callable[[str], Example],
) -> None:
    # « … lignes de provision exclues » (WF-RIS-0080): the categories a provision holds are not
    # among those counted. Which they are is read from the base (``_counted_natures``), held by
    # ``test_the_gap_of_an_own_estimate_counts_no_provision_line`` (``test_amendment_amount.py``).
    case = cast("Example", example("WF-RIS-0080-A#3a9a16157bae")["added"])
    own, base = _totals(case, "own"), _totals(case, "base")
    added, removed = uuid4(), uuid4()
    severity = severity_of(
        {**own, added: Decimal(500)}, {**base, removed: Decimal(70)}, set(CATEGORIES.values())
    )
    assert severity == Decimal(cast("str", case["severity"]))
