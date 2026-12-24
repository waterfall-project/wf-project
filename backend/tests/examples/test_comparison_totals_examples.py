# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the totals of a comparison (US-4730), without a base.

The contract carries the totals of the revision read, those of the base and their difference
(``RevisionComparison.totals``, ``base_totals``, ``totals_delta``): the grid displays them without
computing them (WF-ARC-0020), so they are a calculation of the core, which ``compared_totals`` makes
on the union of two structures (``unite``), the nodes counted those a comparison no filter
restricts retains of each structure, as ``compare_united`` counts them (WF-IHM-0160). From the
fixture ``fixtures/estimate/comparison_totals.json``; each line carries the same figure as its
hours, its base amount, its budgeted amount and its re-estimated amount.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest

from waterfall.core.estimate.interface import LineAmounts, UnitedNode, compared_totals, unite
from waterfall.core.planning.interface import UnitConstants

if TYPE_CHECKING:
    from collections.abc import Callable

    from waterfall.core.estimate.interface import CountedTotals

Example = dict[str, object]
Figures = dict[str, object]
CONSTANTS = UnitConstants(Decimal(8), Decimal(40), Decimal(20))
CATEGORY = uuid4()


def _structure(amounts: list[str], lineages: list[str]) -> list[UnitedNode[str]]:
    """Give a task and its lines, one by amount, each of the lineage of the same rank."""
    task = UnitedNode("t", "task", "task", None, (), {"task": {"label": "Câblage"}}, None)
    lines = [
        UnitedNode(
            f"{lineage}-{amount}",
            lineage,
            "estimate_line",
            "t",
            (),
            {"estimate_line": {"budgeted_amount": amount}},
            LineAmounts(
                CATEGORY, None, Decimal(amount), Decimal(amount), Decimal(amount), Decimal(amount)
            ),
        )
        for amount, lineage in zip(amounts, lineages, strict=False)
    ]
    return [task, *lines]


def _totals(data: Figures) -> tuple[CountedTotals, CountedTotals, CountedTotals]:
    lineages = ["l1", "l2", "l3"]
    base = _structure(cast("list[str]", data["base"]), lineages)
    read = _structure(cast("list[str]", data["read"]), lineages)
    union = unite(base, read, CONSTANTS)
    sides = ({each.node_id for each in base}, {each.node_id for each in read})
    return compared_totals(union, sides)


def _amount(totals: CountedTotals) -> Decimal:
    amounts = totals.totals.amounts
    assert amounts.budgeted == amounts.reestimated == amounts.base
    return amounts.budgeted


@pytest.mark.requirement("WF-IHM-0160-A")
def test_between_a_base_at_1000_and_a_revision_at_1200_the_totals_are_1200_1000_and_200(
    example: Callable[[str], Example],
) -> None:
    # « Entre une base à 1 000 et une révision lue à 1 200, la ligne de totaux du devis porte
    # 1 200, 1 000 et l'écart de 200, et se marque modifiée. » A gap that is not nought is what
    # marks the row.
    data = cast("Figures", example("WF-IHM-0160-A#3c0e1839abfb")["modified"])
    read, base, delta = _totals(data)
    assert _amount(read) == Decimal(cast("str", data["totals"]))
    assert _amount(base) == Decimal(cast("str", data["base_totals"]))
    assert _amount(delta) == Decimal(cast("str", data["totals_delta"]))
    assert _amount(delta) != 0


@pytest.mark.requirement("WF-IHM-0160-A")
def test_a_line_of_100_removed_counts_in_the_total_of_the_base_and_the_gap_not_in_the_read(
    example: Callable[[str], Example],
) -> None:
    # « Une ligne de 100 retirée depuis la base compte dans le total de la base et dans l'écart,
    # non dans le total de la révision lue. »
    data = cast("Figures", example("WF-IHM-0160-A#b6001b5b2348")["removed"])
    read, base, delta = _totals(data)
    assert _amount(read) == Decimal(cast("str", data["totals"]))
    assert _amount(base) == Decimal(cast("str", data["base_totals"]))
    assert _amount(delta) == Decimal(cast("str", data["totals_delta"]))
    assert (read.totals.line_count, base.totals.line_count) == (1, 2)
