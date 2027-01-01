# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The projection of a node written whole on the properties ``fields`` names.

``listNodes`` and ``compareRevisions`` answer the same projection of a node, from its rows or from
a reading kept. Moved out of ``nodes`` by US-5430.
"""

from functools import lru_cache
from typing import Any

# What every node returns, whatever ``fields`` names.
ALWAYS = ("node_id", "row_number", "level", "lock_version")


@lru_cache(maxsize=32)
def _named(fields: frozenset[str]) -> tuple[tuple[str, str, str], ...]:
    """Give what ``fields`` names, in order, each with its facet and the property of it.

    Ordered once for the thousands of nodes a reading writes, not once for each (US-5430).
    """
    parted = ((name, name.partition(".")) for name in sorted(fields))
    return tuple((name, facet, held) for name, (facet, _, held) in parted)


def projected(whole: dict[str, Any], fields: frozenset[str]) -> dict[str, Any]:
    """Keep of a node written whole what ``fields`` names, and what every node returns."""
    chosen = {name: whole[name] for name in ALWAYS}
    for name, facet, held in _named(fields):
        if not held:
            if name in whole:
                chosen[name] = whole[name]
        elif isinstance(whole.get(facet), dict) and held in whole[facet]:
            chosen.setdefault(facet, {})[held] = whole[facet][held]
    return chosen
