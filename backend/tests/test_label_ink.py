# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The ink of a label on a colour and the rim of a line, held to the rule of the screens (US-4630).

The cases are those of ``fixtures/planning/label_ink_cases.json``, which the suite of the front
reads as well for ``labelInk`` and ``needsRim`` (``components/ui/color-tint.ts``): the two rules
cannot diverge without one of the suites failing.
"""

import json
from pathlib import Path

import pytest

from waterfall.core.planning.label_ink import (
    DARK_INK,
    LIGHT_INK,
    contrast_ratio,
    label_ink,
    needs_rim,
    relative_luminance,
)

CASES = json.loads(
    (
        Path(__file__).resolve().parents[2] / "fixtures" / "planning" / "label_ink_cases.json"
    ).read_text(encoding="utf-8")
)["cases"]
AA = 4.5


@pytest.mark.requirement("WF-PLA-0120-A")
@pytest.mark.story("US-4630")
@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_the_ink_and_the_rim_of_a_colour_are_those_of_the_cases_the_screens_share(
    case: dict[str, object],
) -> None:
    assert label_ink(str(case["background"])) == case["ink"]
    assert needs_rim(str(case["background"])) == case["rim"]


@pytest.mark.requirement("WF-PLA-0120-A")
@pytest.mark.story("US-4630")
def test_the_cases_hold_both_inks_and_both_rims_and_the_threshold_between_two_greys() -> None:
    assert {case["ink"] for case in CASES} == {LIGHT_INK, DARK_INK}
    assert {case["rim"] for case in CASES} == {True, False}
    by_colour = {case["background"]: case["ink"] for case in CASES}
    assert (by_colour["#757575"], by_colour["#767676"]) == (LIGHT_INK, DARK_INK)


@pytest.mark.requirement("WF-PLA-0120-A")
@pytest.mark.story("US-4630")
def test_the_ink_chosen_keeps_the_contrast_of_the_level_aa_on_every_colour_of_the_cases() -> None:
    for case in CASES:
        assert contrast_ratio(str(case["background"]), str(case["ink"])) >= AA, case["name"]


@pytest.mark.requirement("WF-PLA-0120-A")
@pytest.mark.story("US-4630")
def test_a_colour_that_is_not_one_of_the_contract_is_refused() -> None:
    assert relative_luminance("#000000") == 0
    assert relative_luminance("#ffffff") == pytest.approx(1)
    for text in ("#FFF", "#ABCDEF", "red", "#12345g", "#1234567", "#0a1b2c\n", ""):
        with pytest.raises(ValueError, match="not a colour"):
            relative_luminance(text)
