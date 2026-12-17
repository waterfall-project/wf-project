# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the provision of a risk (US-4730), without a base.

The severity of a risk weighted by its probability, to the cent, never below nought (WF-RIS-0010),
as ``provision_of`` gives it to the register, the coverage and the provision line, from the fixture
``fixtures/risks/provisions.json``.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast

import pytest

from waterfall.core.risks.reading import provision_of

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]


def _provision(data: Example, name: str) -> tuple[Decimal, dict[str, str]]:
    risk = cast("dict[str, str]", data[name])
    probability = Decimal(cast("str", data["probability"]))
    return provision_of(Decimal(risk["severity"]), probability), risk


@pytest.mark.requirement("WF-RIS-0010-A")
def test_a_risk_of_severity_200_at_30_percent_bears_a_provision_of_60(
    example: Callable[[str], Example],
) -> None:
    # « Un risque de gravité 200 et de probabilité 30 % porte une provision de 60. »
    provision, risk = _provision(example("WF-RIS-0010-A#64f8dd73669b"), "risk")
    assert provision == Decimal(risk["provision"])


@pytest.mark.requirement("WF-RIS-0010-A")
def test_a_risk_of_severity_minus_100_at_the_same_probability_bears_no_provision(
    example: Callable[[str], Example],
) -> None:
    # « Un risque de gravité -100 et de même probabilité porte une provision nulle, et non de
    # -30. »
    provision, risk = _provision(example("WF-RIS-0010-A#7d120fa212cd"), "opportunity")
    assert provision == Decimal(risk["provision"])
    assert provision != Decimal(risk["refused"])
