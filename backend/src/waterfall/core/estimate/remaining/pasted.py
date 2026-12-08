# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The figures a paste gives a line in the grid of the remaining to commit, private (US-4010/L1).

In that grid the figures of a line — its quantity, its hours, its unit disbursement — are its
re-estimated remaining (``PastePreview.grid``): a row on a line re-estimates it as
``setLineRemaining`` does, its figures alone (``FIGURES``), written by the function of the
re-estimate (``reviewing.reestimate``: the line marked, its reason that of an entry without one),
never completing its task (EP-31, US-4010, out of scope): the planning refuses the row that would
leave its task none of its lines keeping a remaining (``CellsJudged.keeps_open``); a row that
creates a line creates it as the « Insérer une ligne » of the grid does, a line not anticipated, of
budgeted amount nought on a project that has a reference (WF-RAE-0050, ``create_line``).

A block copied from a tab of lines of the export « Reste à engager » (annex B) is matched by its
headers (``layout.HEADERS``): « Jours restants » fills the hours, read in days at the hours of a
day of the installation — eight hours a day, three days pasted give a remaining of twenty-four
hours (WF-INTF-0120) —, « Débours restant » the unit disbursement, read as an amount, inflation
included; each as the import reads them (``analysing``): the quantity of the line kept, brought to
one when nought, one for a line created; the effort, days x hours per day ÷ quantity; the unit
disbursement, amount ÷ (quantity x the mean inflation coefficient of the years of its task). Days on
a line other than labour, or an amount on a labour line, are refused as the import refuses them
(``FIELD_NOT_ACCEPTED``), by the column they fill.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from waterfall.core.estimate.costing import basis_of
from waterfall.core.estimate.entries import FIELD_NOT_ACCEPTED
from waterfall.core.estimate.remaining.analysing import effort, task_coefficient, unit_disbursement
from waterfall.core.planning.interface import CellRefusal
from waterfall.core.resource_settings.interface import get_duration_units

if TYPE_CHECKING:
    from waterfall.core.estimate.costing import Basis
    from waterfall.core.estimate.entries import LineEntry
    from waterfall.core.estimate.tables import EstimateLine
    from waterfall.core.planning.interface import CellsPasted

# The names the cells of « Jours restants » and « Débours restant » of the export are handed under:
# days and an amount, which fill the hours and the unit disbursement (US-4010).
REMAINING_DAYS = "remaining_days"
REMAINING_DISBURSEMENT = "remaining_disbursement"
# What a row re-estimates of a line: the figures of ``reestimated_amount_basis``, and the cells of
# the export that fill them.
FIGURES = frozenset(
    {"quantity", "hours", "unit_disbursement", REMAINING_DAYS, REMAINING_DISBURSEMENT}
)
ONE = Decimal(1)
# The key what a block reads once for the remaining to commit is kept under, in its cache.
_READS = "estimate.remaining.pasted"


@dataclass(frozen=True, slots=True)
class Reestimated:
    """What a row re-estimates of a line: its figures, written as ``setLineRemaining`` does."""

    figures: LineEntry


@dataclass(frozen=True, slots=True)
class _Scale:
    """What the cells of the export are read at, once for a block: the hours of a day, the basis."""

    hours_per_day: Decimal
    basis: Basis


def _scale(pasted: CellsPasted) -> _Scale:
    """Give the hours of a day and the basis of the revision, read the first time a row asks."""
    held = pasted.cache.get(_READS)
    if not isinstance(held, _Scale):
        hours = get_duration_units(pasted.session).units.hours_per_day
        basis = basis_of(pasted.session, pasted.project_id, pasted.bearer.revision_id)
        held = _Scale(hours, basis)
        pasted.cache[_READS] = held
    return held


def from_export(
    pasted: CellsPasted, current: EstimateLine | None, fields: dict[str, Any]
) -> list[CellRefusal]:
    """Turn the days and the amount of the export a row gives into figures of the line, in place.

    ``fields`` what the cells of the row read; ``current`` the line, none for a line created. Days
    on a line other than labour, an amount on a labour line, are refused by the column they fill.
    """
    days = fields.pop(REMAINING_DAYS, None)
    amount = fields.pop(REMAINING_DISBURSEMENT, None)
    if days is None and amount is None:
        return []
    labour = (
        current.resource_role_id is not None
        if current is not None
        else fields.get("resource_role_id") is not None
    )
    refusals: list[CellRefusal] = []
    if days is not None and not labour:
        refusals.append(CellRefusal("hours", FIELD_NOT_ACCEPTED, {}))
    if amount is not None and labour:
        refusals.append(CellRefusal("unit_disbursement", FIELD_NOT_ACCEPTED, {}))
    if refusals:
        return refusals
    kept = fields.get("quantity", ONE if current is None else current.quantity)
    quantity = kept or ONE
    scale = _scale(pasted)
    fields["quantity"] = quantity
    if days is not None:
        fields["hours"] = effort(days, scale.hours_per_day, quantity)
    if amount is not None:
        year = scale.basis.reference_year if current is None else current.consumption_year
        coefficient = task_coefficient(scale.basis, pasted.bearer, year)
        fields["unit_disbursement"] = unit_disbursement(amount, quantity, coefficient)
    return []
