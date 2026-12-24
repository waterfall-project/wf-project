# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the provisions in the remaining to commit (US-4730), without a base.

The remaining to commit of a project counts the provision of each identified risk, its severity
weighted by its probability (``provision_of``), once, by the provision line the risk bears,
whatever the state of its task (``remaining_sum`` with ``provisions``; WF-RAE-0010). A risk
dismissed bears no provision line any more. From the fixture
``fixtures/remaining/provisions_counted.json``.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest

from waterfall.core.estimate.remaining.summing import LineAmount, remaining_sum
from waterfall.core.risks.reading import provision_of

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]


def _decimal(data: Example, name: str) -> Decimal:
    return Decimal(cast("str", data[name]))


def _lines(data: Example) -> list[LineAmount]:
    """Give the lines of the tasks of the project, none completed, none a provision."""
    return [
        LineAmount(uuid4(), Decimal(each), is_completed=False)
        for each in cast("list[str]", data["lines"])
    ]


def _provision_line(risk: dict[str, str]) -> LineAmount:
    """Give the provision line of an identified risk, at the provision of its evaluation."""
    provision = provision_of(Decimal(risk["severity"]), Decimal(risk["probability"]))
    assert provision == Decimal(risk["provision"])
    return LineAmount(uuid4(), provision, is_completed=False, is_provision=True)


def _remaining(lines: list[LineAmount]) -> Decimal:
    total, _ = remaining_sum(lines, provisions=True)
    return total


@pytest.mark.requirement("WF-RAE-0010-A")
def test_a_project_bearing_a_risk_of_provision_40_counts_that_provision_once(
    example: Callable[[str], Example],
) -> None:
    # « Un projet portant un risque de provision 40 compte cette provision une fois. »
    data = example("WF-RAE-0010-A#2930c2668aa3")
    risk = _provision_line(cast("dict[str, str]", data["risk"]))
    found = _remaining([*_lines(data), risk])
    assert found == _decimal(data, "remaining_with_risk")
    assert found != _decimal(data, "counted_twice")
    # Its task completed, the provision still counts, and once.
    completed = LineAmount(
        risk.node_id, risk.reestimated_amount, is_completed=True, is_provision=True
    )
    assert _remaining([*_lines(data), completed]) == _decimal(data, "remaining_with_risk")


@pytest.mark.requirement("WF-RAE-0010-A")
def test_dismissing_a_risk_of_40_lowers_the_remaining_by_40_and_identifying_one_raises_it(
    example: Callable[[str], Example],
) -> None:
    # « Écarter un risque de provision 40 diminue le reste à engager de 40 ; en identifier un
    # nouveau l'augmente de sa provision. » Dismissed, the risk bears no provision line.
    data = example("WF-RAE-0010-A#1dfcd306dada")
    lines = _lines(data)
    borne = _remaining([*lines, _provision_line(cast("dict[str, str]", data["risk"]))])
    assert borne == _decimal(data, "remaining_with_risk")
    assert _remaining(lines) == _decimal(data, "remaining_dismissed")
    new = _provision_line(cast("dict[str, str]", data["new_risk"]))
    assert _remaining([*lines, new]) == _decimal(data, "remaining_with_new_risk")
