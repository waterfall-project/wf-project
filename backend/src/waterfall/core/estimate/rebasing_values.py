# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The two values of what an update keeps of an estimate line, private to the module (US-4980).

A ``kept`` difference that names fields says each by the value the differential keeps and by that
of the main structure, which the update does not write (``ImportKeptValues``, #6462): each in the
shape of a node (``ComparedNodeBase``), under the names of the facet of the column the field names
— the category, the role and the subproject by their identifier and their label, read as the grid
reads them —, the parent being the node of its task in the branch: the node of the task's lineage
there, or, for a task the branch does not hold (one the main structure added), its node in the main
structure (fallback). The unit disbursement is written to the cent, as the contract writes an
amount. It changes nothing of the update: the estimate says what is kept, this only says what each
side holds of it.
"""

from typing import TYPE_CHECKING, Any

from waterfall.core.estimate.pricing import round_to_cent

if TYPE_CHECKING:
    from collections.abc import Callable, Collection
    from decimal import Decimal
    from uuid import UUID

    from waterfall.core.estimate.reading import LineLabels, LineRow

type Json = dict[str, Any]
PARENT = "parent"


def _id(value: UUID | None) -> str | None:
    """Give an identifier as the contract writes it, none for a column that has none."""
    return None if value is None else str(value)


def _decimal(value: Decimal | None) -> str | None:
    """Give a quantity or hours as the contract writes it: no exponent, no trailing zero."""
    return None if value is None else format(value.normalize(), "f")


def _money(value: Decimal | None) -> str | None:
    """Give an amount to the cent, as the contract writes it; a nought has no sign (#5527)."""
    if value is None:
        return None
    cents = round_to_cent(value)
    return format(abs(cents) if cents == 0 else cents, "f")


def _same[T](value: T) -> T:
    """Give a value as it is."""
    return value


# The key of a field in the facet of a line, the column of the row it reads, how it is written.
_FACET: dict[str, tuple[str, str, Callable[[Any], object]]] = {
    "label": ("label", "label", _same),
    "cost_category": ("cost_category_id", "cost_category_id", _id),
    "resource_role": ("resource_role_id", "resource_role_id", _id),
    "quantity": ("quantity", "quantity", _decimal),
    "hours": ("hours", "hours", _decimal),
    "unit_disbursement": ("unit_disbursement", "unit_disbursement", _money),
    "subproject": ("subproject_id", "subproject_id", _id),
    "payment_delay_days": ("payment_delay_days", "payment_delay_days", _same),
}


# The label a field names beside its identifier: the key of the facet, the field of the labels.
_LABEL = {
    "cost_category": ("cost_category_label", "cost_category"),
    "resource_role": ("resource_role_label", "resource_role"),
    "subproject": ("subproject_label", "subproject"),
}


def _node(row: LineRow, labels: LineLabels, parent: UUID | None, names: Collection[str]) -> Json:
    """Give what a structure holds of a line for the fields named, in the shape of a node.

    ``labels`` those of the row, written beside the identifier they follow; ``parent`` the node of
    its task in the branch, written only when the parent is a field named.
    """
    found: Json = {}
    facet: Json = {}
    for name in names:
        if name == PARENT:
            found["parent_id"] = _id(parent)
        else:
            key, column, written = _FACET[name]
            facet[key] = written(getattr(row, column))
            if name in _LABEL:
                label, held = _LABEL[name]
                facet[label] = getattr(labels, held)
    if facet:
        found["estimate_line"] = facet
    return found


def line_values(
    sides: tuple[tuple[LineRow, LineLabels, UUID | None], tuple[LineRow, LineLabels, UUID | None]],
    names: Collection[str],
) -> Json | None:
    """Give the two values of the fields a line keeps: the differential's, then the main's.

    Each side a row, its labels and the node of its task in the branch; none for no field.
    """
    if not names:
        return None
    return {"branch": _node(*sides[0], names), "project": _node(*sides[1], names)}
