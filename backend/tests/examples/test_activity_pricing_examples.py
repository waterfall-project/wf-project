# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of what a project is priced on (US-4730/L4), without a base.

The rate an activity resolves (``resolve_rates``, WF-REF-0210), the activity of the project a line
is priced at (``basis_from``, WF-PRJ-0100), from ``fixtures/pricing/activity_rate.json``; and the
probability of winning, which enters no calculation of the project (WF-PRJ-0090), from
``fixtures/pricing/win_probability.json``.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import pytest

from waterfall.core.cost_settings.interface.hourly_rates import resolve_rates
from waterfall.core.estimate.costing import Basis, Figures, Priced, basis_from, priced, product_of
from waterfall.core.planning.interface import BearingTask, WorkInstant
from waterfall.core.projects.interface import ProjectFacts

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]
CORE = Path(__file__).resolve().parents[2] / "src" / "waterfall" / "core"
# The modules that calculate the estimate and the indicators of a project.
CALCULATING = ("costs", "estimate", "indicators", "planning", "risks")
CATEGORY, A, B, REVISION = uuid4(), uuid4(), uuid4(), uuid4()
ACTIVITIES: dict[str, UUID | None] = {"A": A, "B": B, "none": None}
WEEK = (Decimal(8),) * 5 + (Decimal(0),) * 2


def _rates(data: Example, *, own: bool = True) -> list[tuple[UUID, UUID | None, Decimal]]:
    """Give the rates of the category for the year: the default one, and A's own unless removed."""
    rates: list[tuple[UUID, UUID | None, Decimal]] = [
        (CATEGORY, None, Decimal(cast("str", data["default_rate"])))
    ]
    if own:
        rates.append((CATEGORY, A, Decimal(cast("str", data["own_rate"]))))
    return rates


def _facts(
    activity_id: UUID | None, *, inflation: str = "0", probability: str = "0"
) -> ProjectFacts:
    """Give the facts of a project in pricing, without a reference."""
    return ProjectFacts(
        "pricing", REVISION, Decimal(inflation), Decimal(probability), None, activity_id
    )


def _priced(product: Decimal | None, basis: Basis, year: int) -> Priced:
    """Price a product on a task of a week in January of a year."""
    assert product is not None
    start, finish = WorkInstant(date(year, 1, 11)), WorkInstant(date(year, 1, 15), Decimal(8))
    bearer = BearingTask(
        uuid4(), REVISION, "Câblage", start, finish, WEEK, "not_started", is_main=True
    )
    return priced(product, bearer, basis, None)


@pytest.mark.requirement("WF-REF-0210-A")
def test_a_category_is_at_120_for_the_activity_a_and_at_the_default_100_for_the_activity_b(
    example: Callable[[str], Example],
) -> None:
    # « Avec un taux par défaut de 100 pour une catégorie en 2027 et un taux propre de 120 pour
    # l'activité A, le taux de la catégorie en 2027 est de 120 pour l'activité A et de 100 pour
    # l'activité B, qui n'en porte pas. » Whatever the order the two rates are read in. That the
    # rates read are those of the category and of the year is held on the base, by
    # ``test_the_rate_the_pricing_reads_is_the_own_rate_and_the_default_one_otherwise``
    # (``test_cost_settings_own_rates.py``).
    data = example("WF-REF-0210-A#496c02d9857b")
    resolved = cast("dict[str, str]", data["resolved"])
    rates = _rates(data)
    for read in (rates, rates[::-1]):
        for name, activity_id in ACTIVITIES.items():
            assert resolve_rates(read, activity_id) == {CATEGORY: Decimal(resolved[name])}


@pytest.mark.requirement("WF-REF-0210-A")
def test_the_activity_a_is_at_the_default_100_once_its_own_rate_is_removed(
    example: Callable[[str], Example],
) -> None:
    # « Après le retrait du taux propre de l'activité A, son taux est de 100. » That the removal
    # takes the rate away is held on the base, by
    # ``test_the_removal_of_an_own_rate_gives_the_activity_the_default_rate_back``
    # (``test_cost_settings_own_rates.py``).
    data = example("WF-REF-0210-A#7eb317379cc7")
    assert resolve_rates(_rates(data), A) != resolve_rates(_rates(data, own=False), A)
    assert resolve_rates(_rates(data, own=False), A) == {
        CATEGORY: Decimal(cast("str", data["after_removal"]))
    }


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_a_line_of_ten_hours_is_worth_1200_on_a_project_of_a_and_1000_on_one_without_activity(
    example: Callable[[str], Example],
) -> None:
    # « Avec un taux par défaut de 100 et un taux propre de 120 pour l'activité A, une ligne de
    # main-d'œuvre de quantité 1 et de 10 heures, consommée dans l'année de référence, vaut 1 200
    # sur un projet de l'activité A et 1 000 sur un projet sans activité. »
    data = example("WF-PRJ-0100-A#2d53b9a4f262")
    year, line = cast("int", data["year"]), cast("Example", data["line"])
    quantity, hours = (Decimal(cast("str", line[name])) for name in ("quantity", "hours"))
    figures = Figures(quantity, hours, None, CATEGORY, None)
    for name, amount in cast("dict[str, str]", line["amounts"]).items():
        basis = basis_from(_facts(ACTIVITIES[name], inflation="0.03"), REVISION, year, None)
        rates = resolve_rates(_rates(data), basis.activity_id)
        found = _priced(product_of(figures, rates[CATEGORY]), basis, year)
        assert (found.base, found.reestimated) == (Decimal(amount), Decimal(amount))


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_the_basis_of_a_project_of_a_prices_every_structure_of_its_revision_at_120(
    example: Callable[[str], Example],
) -> None:
    # « Le devis propre d'un risque et un avenant d'un projet de l'activité A se chiffrent à 120. »
    # The basis is that of the revision: it is given no structure, so that the own estimate and the
    # amendment are priced at the activity of the project, as the main structure is. That a line of
    # each is written at 120 is held on the base, by
    # ``test_the_own_estimate_of_a_risk_and_an_amendment_of_a_project_of_a_are_priced_at_120``
    # (``test_project_activity.py``).
    data = example("WF-PRJ-0100-A#965a4dbdbbcf")
    basis = basis_from(_facts(A), REVISION, cast("int", data["year"]), None)
    assert basis.activity_id == A
    rates = resolve_rates(_rates(data), basis.activity_id)
    assert rates == {CATEGORY: Decimal(cast("str", data["own_rate"]))}


@pytest.mark.requirement("WF-PRJ-0090-A")
def test_the_estimate_is_priced_alike_at_a_probability_of_0_and_of_100_percent(
    example: Callable[[str], Example],
) -> None:
    # « Le devis et les indicateurs du projet lui-même sont identiques à 0 % et à 100 %. » The first
    # of two proofs: what the lines are priced on is the same. The second, below, keeps the
    # probability out of the source of every calculation of the project.
    data = example("WF-PRJ-0090-A#16d1304bee60")
    year = cast("int", data["reference_year"])
    inflation = cast("str", data["inflation_rate"])
    never, always = (
        basis_from(_facts(None, inflation=inflation, probability=each), REVISION, year, None)
        for each in cast("list[str]", data["probabilities"])
    )
    assert never == always
    for basis in (never, always):
        found = _priced(Decimal(cast("str", data["base_amount"])), basis, year + 1)
        assert found.reestimated == Decimal(cast("str", data["reestimated_amount"]))


@pytest.mark.requirement("WF-PRJ-0090-A")
def test_no_calculation_of_a_project_reads_its_probability_of_winning() -> None:
    # The second proof of the same sentence: the source of the modules that calculate the estimate
    # and the indicators of a project never names the probability. One line is excepted: the key
    # under which the cache keeps what a project contributes to the portfolio, whose weight is the
    # probability (WF-PRJ-0090): a probability changed must miss the entry kept. It is a key, no
    # figure.
    # The limits of the guard, which looks for one string in five modules: it sees neither another
    # module of the core, nor an indirect read (``ProjectFacts`` unpacked by position, ``astuple``
    # or ``asdict``, a name composed for ``getattr``), nor a function outside these modules that
    # would weigh a figure itself.
    sources = {name: sorted((CORE / name).rglob("*.py")) for name in CALCULATING}
    assert all(sources.values()), "a module of the core has moved: the guard reads nothing of it"
    named = [
        (path.relative_to(CORE).as_posix(), line.strip())
        for paths in sources.values()
        for path in paths
        for line in path.read_text(encoding="utf-8").splitlines()
        if "win_probability" in line
    ]
    assert named == [
        ("indicators/contributions.py", 'f"win_probability={facts.win_probability}\\n"')
    ]
