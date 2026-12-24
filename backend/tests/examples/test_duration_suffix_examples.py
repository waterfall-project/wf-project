# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the suffixes of a duration typed (US-4730), without a base.

A duration typed in a language of the interface, read by ``read_duration`` as the grid and the
paste read it (WF-PLA-0160), from the fixture ``fixtures/planning/duration_suffixes_read.json``.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast

import pytest

from waterfall.core.planning.interface import Duration, read_duration

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]
Reading = dict[str, str]


def _read(text: str, language: str) -> tuple[Decimal, str]:
    found = read_duration(text, language)
    assert isinstance(found, Duration), (text, language, found)
    return found.value, found.unit


def _readings(data: Example, name: str) -> list[Reading]:
    return cast("list[Reading]", data[name])


@pytest.mark.requirement("WF-PLA-0160-A")
def test_1_m_is_a_month_and_1_min_a_minute_in_every_language_of_the_interface(
    example: Callable[[str], Example],
) -> None:
    # « « 1 m » est lu comme un mois et « 1 min » comme une minute, dans chacune des langues de
    # l'interface. »
    data = example("WF-PLA-0160-A#2762561c2ef2")
    for language in cast("list[str]", data["languages"]):
        for each in _readings(data, "month_and_minute"):
            assert _read(each["text"], language) == (Decimal(each["value"]), each["unit"])


@pytest.mark.requirement("WF-PLA-0160-A")
def test_in_english_1_j_and_1_d_are_a_day_each_and_3_without_a_suffix_three_days(
    example: Callable[[str], Example],
) -> None:
    # « En anglais, « 1 j » et « 1 d » valent chacun un jour ; « 3 », saisi sans suffixe, vaut trois
    # jours. »
    data = example("WF-PLA-0160-A#b2158fac6000")
    for each in _readings(data, "english"):
        assert _read(each["text"], "en") == (Decimal(each["value"]), each["unit"])
