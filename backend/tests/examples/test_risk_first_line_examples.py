# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric example of a risk declared with a line of cost (US-4730c), without a base.

The line priced (``product_of``, ``priced``), the gap it makes to the project (``severity_of``), the
provision of that severity (``provision_of``) and the own estimate read against its base (``unite``,
WF-RIS-0010), from ``fixtures/risks/first_line.json``.
"""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest

from waterfall.core.estimate.costing import Basis, Figures, priced, product_of
from waterfall.core.estimate.interface import UnitedNode, unite
from waterfall.core.estimate.severities import severity_of
from waterfall.core.planning.interface import BearingTask, UnitConstants, WorkInstant
from waterfall.core.risks.reading import provision_of

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]
WEEK = (Decimal(8),) * 5 + (Decimal(0),) * 2
CONSTANTS = UnitConstants(Decimal(8), Decimal(40), Decimal(20))


def _reestimated(disbursement: Decimal) -> Decimal:
    """Price a line of one unit at this disbursement, under a task of the year of reference."""
    revision, category = uuid4(), uuid4()
    product = product_of(Figures(Decimal(1), None, disbursement, category, None), None)
    assert product is not None
    start, finish = WorkInstant(date(2026, 3, 2)), WorkInstant(date(2026, 3, 6), Decimal(8))
    bearer = BearingTask(
        uuid4(), revision, "Réalisation", start, finish, WEEK, "not_started", is_main=False
    )
    basis = Basis(revision, 2026, Decimal(0), has_reference=False, activity_id=None)
    return priced(product, bearer, basis, None).reestimated


@pytest.mark.requirement("WF-RIS-0010-A")
def test_a_risk_declared_with_a_line_of_200_at_30_percent_has_a_provision_of_60(
    example: Callable[[str], Example],
) -> None:
    # « Un risque déclaré avec une ligne de coût de 200 et une probabilité de 30 % présente, dès sa
    # déclaration, une gravité de 200 et une provision de 60, et son devis propre présente cette
    # ligne ajoutée sous la tâche désignée. » That the declaration writes the line under the task of
    # the own estimate of the lineage designated, and records the two amounts at once, is held on
    # the base, by
    # ``test_a_line_of_200_at_30_percent_gives_a_severity_of_200_and_a_provision_of_60``
    # (``test_risks_first_line.py``).
    data = example("WF-RIS-0010-A#777af2ed0c32")
    line = cast("dict[str, str]", data["line"])
    base = {uuid4(): Decimal(amount) for amount in cast("dict[str, str]", data["project"]).values()}
    own = {**base, uuid4(): _reestimated(Decimal(line["amount"]))}
    severity = severity_of(own, base, own.keys())
    assert severity == Decimal(cast("str", data["severity"]))
    provision = provision_of(severity, Decimal(cast("str", data["probability"])))
    assert provision == Decimal(cast("str", data["provision"]))

    def tasks(prefix: str) -> list[UnitedNode[str]]:
        return [
            UnitedNode(
                f"{prefix}-{label}", label, "task", None, (), {"task": {"label": label}}, None
            )
            for label in cast("list[str]", data["tasks"])
        ]

    designated = f"own-{line['task']}"
    facet = {"estimate_line": {"label": line["label"]}}
    added = UnitedNode("own-line", line["label"], "estimate_line", designated, (), facet, None)
    union = unite(tasks("main"), [*tasks("own"), added], CONSTANTS)
    read = union.placed("own-line")
    assert (read.difference, read.parent_id) == ("added", designated)
    assert [each for each in union.order if union.placed(each).difference == "added"] == [
        "own-line"
    ]
