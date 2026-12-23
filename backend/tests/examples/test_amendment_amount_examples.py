# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the amount of a differential (US-4730c), without a base.

The gap of the re-estimated totals of a differential and of its base (``amount_between``,
WF-REV-0100), from ``fixtures/estimate/amendment_amount.json``. The totals of the two sides are
given by category of cost, one line in each: the lines of one category are summed in SQL, which
``test_a_differential_that_adds_two_lines_of_120_and_80_has_an_amount_of_200``
(``test_amendment_amount.py``) holds on the base, its two lines in one category.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import pytest

from waterfall.core.estimate.indicating import Nature
from waterfall.core.estimate.severities import amount_between

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]


def _check(data: Example, name: str) -> None:
    """Check the amount of an example of the fixture, in total and by cost type."""
    case = cast("Example", data[name])
    natures = cast("dict[str, str]", data["natures"])
    types = {label: uuid4() for label in cast("dict[str, str]", data["codes"])}
    categories = {category: uuid4() for category in natures}

    def totals(side: str) -> dict[UUID, Decimal]:
        amounts = cast("dict[str, str]", case[side])
        return {categories[category]: Decimal(amount) for category, amount in amounts.items()}

    found = amount_between(
        totals("own"),
        totals("base"),
        {
            categories[category]: Nature(types[label], label, "non_labor")
            for category, label in natures.items()
        },
        {types[label]: code for label, code in cast("dict[str, str]", data["codes"]).items()},
    )
    assert found.total == Decimal(cast("str", case["amount"]))
    assert [[each.label, str(each.amount)] for each in found.by_cost_type] == case["by_cost_type"]


@pytest.mark.requirement("WF-REV-0100-A")
def test_a_differential_that_adds_two_lines_of_120_and_80_amounts_to_200(
    example: Callable[[str], Example],
) -> None:
    # « Un différentiel qui ajoute deux lignes de 120 et 80 présente un montant de 200. »
    _check(example("WF-REV-0100-A#67dd85188af3"), "added")


@pytest.mark.requirement("WF-REV-0100-A")
def test_a_differential_that_adds_300_and_removes_a_task_of_100_amounts_to_200(
    example: Callable[[str], Example],
) -> None:
    # « Un différentiel qui ajoute une ligne de 300 et retire une tâche dont les lignes totalisent
    # 100 présente un montant de 200. »
    _check(example("WF-REV-0100-A#36fafebe6e72"), "replaced")


@pytest.mark.requirement("WF-REV-0100-A")
def test_a_differential_that_carries_a_line_from_100_to_130_amounts_to_30(
    example: Callable[[str], Example],
) -> None:
    # « Un différentiel qui porte de 100 à 130 le montant réestimé d'une ligne existante présente un
    # montant de 30. »
    _check(example("WF-REV-0100-A#3d1b134491e4"), "modified")
