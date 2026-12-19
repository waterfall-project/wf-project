# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The ink of a label on a colour the user chose, and the rim a line of a colour needs (US-4630).

The rule of ``frontend/src/components/ui/color-tint.ts`` (``labelInk``, ``needsRim``), written a
second time for the image the worker draws: light or dark ink by the relative luminance of
WCAG 2 — of white and black, the one that contrasts the more with the colour, so at least 4.58:1,
above the 4.5:1 of the level AA. It is a rule of presentation, not a calculation of WF-ARC-0010.
Both suites read the same cases, ``fixtures/planning/label_ink_cases.json``, so that the two
rules do not diverge. The rim is not drawn in the image, which has no frieze behind its boxes: it
is here only to hold the rule common with the front.
"""

import re
from typing import Final

HEX_COLOR: Final = re.compile(r"#[0-9a-f]{6}")
LIGHT_INK: Final = "#ffffff"
DARK_INK: Final = "#000000"
# The backgrounds of the frieze in the charter, light and dark mode, and the least contrast a
# graphic that carries meaning keeps with its background (WCAG 1.4.11).
FRIEZE_BACKGROUNDS: Final = ("#f3f5f8", "#0b111b")
GRAPHIC_CONTRAST: Final = 3
# The channel of the sRGB from which the curve of WCAG 2 is a power, not a slope.
_KNEE: Final = 0.03928


def is_hex_color(text: str) -> bool:
    """Say whether a text is a colour of the contract: ``#rrggbb``, in lower case."""
    return HEX_COLOR.fullmatch(text) is not None


def _linear(channel: int) -> float:
    unit = channel / 255
    return unit / 12.92 if unit <= _KNEE else ((unit + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    """Give the relative luminance of a ``#rrggbb`` colour, from 0 (black) to 1 (white)."""
    if not is_hex_color(color):
        message = f"not a colour of the contract: {color}"
        raise ValueError(message)
    red, green, blue = (int(color[at : at + 2], 16) for at in (1, 3, 5))
    return 0.2126 * _linear(red) + 0.7152 * _linear(green) + 0.0722 * _linear(blue)


def contrast_ratio(first: str, second: str) -> float:
    """Give the contrast ratio of two ``#rrggbb`` colours, from 1 to 21 (WCAG 2)."""
    a, b = relative_luminance(first), relative_luminance(second)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def label_ink(background: str) -> str:
    """Give the ink of a label on a ``#rrggbb`` colour: the one that contrasts the more with it."""
    light = contrast_ratio(background, LIGHT_INK) >= contrast_ratio(background, DARK_INK)
    return LIGHT_INK if light else DARK_INK


def needs_rim(color: str) -> bool:
    """Say whether a line of a colour needs a rim: under 3:1 with a background of the frieze."""
    return any(contrast_ratio(color, each) < GRAPHIC_CONTRAST for each in FRIEZE_BACKGROUNDS)
