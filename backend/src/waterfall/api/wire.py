# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the API writes a decimal, an amount, a work instant and the base of a node (the contract).

Shared by the routes that give a start or a finish (``nodes``, ``workload``): one way to write each,
whatever the route; the base of a node (``ComparedNodeBase``) by those that read a comparison or a
branch, and write a branch (``comparison``, ``amendments``, ``branch_writes``; US-4920).
"""

from typing import TYPE_CHECKING, Any

from waterfall.core.estimate.interface import round_to_cent

if TYPE_CHECKING:
    from collections.abc import Mapping
    from decimal import Decimal

    from waterfall.core.planning.interface import WorkInstant


def text_of(value: Decimal) -> str:
    """Give a decimal as the contract writes it: without exponent nor trailing zeros."""
    return format(value.normalize(), "f")


def money_of(value: Decimal) -> str:
    """Give an amount as the contract writes it: to the cent, by ``round_to_cent``.

    A half goes away from zero, as ``Money`` says (#4373), and a nought has no sign: an amount
    that rounds to nought is ``0.00``, never ``-0.00`` (#5527).
    """
    cents = round_to_cent(value)
    return format(abs(cents) if cents == 0 else cents, "f")


def instant_of(instant: WorkInstant) -> dict[str, Any]:
    """Give a start or a finish as the contract writes it (``WorkInstant``)."""
    return {"date": instant.day.isoformat(), "hours": text_of(instant.hours)}


def base_body(
    base: Mapping[str, Any] | None, fields: frozenset[str] | None
) -> dict[str, Any] | None:
    """Write what the base carried of a node (``ComparedNodeBase``), reduced to the fields read.

    The values named as ``task.finish`` in the shape of a node, ``{"task": {"finish": …}}``; a
    facet ``fields`` names whole kept whole, one of which none is left omitted, as ``projected``
    reduces a node.
    """
    if base is None:
        return None
    written: dict[str, Any] = {}
    for name, value in base.items():
        facet, _, key = name.partition(".")
        if fields is not None and name not in fields and (not key or facet not in fields):
            continue
        if key:
            written.setdefault(facet, {})[key] = value
        else:
            written[name] = value
    return written
