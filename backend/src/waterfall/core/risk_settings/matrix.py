# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The rules of the matrix of risks (WF-REF-0160).

The three bounds of each axis are fractions, strictly increasing: a bound that is not above the one
before it is refused at its rank, as one of more than ten decimals or ten digits before the point,
which the database would not keep (#2234), and as one outside its interval — a probability not in
]0, 1[, a severity not above 0 —, which would leave a level no risk reaches (BRC-05, US-4470). A
value is at the level of the bounds it reaches — the first below the lowest bound, the fourth from
the highest on —, and a cell of the matrix is the zone ranked by its level of probability, then of
severity. Pure functions: the settings are read by the interface of ``cost_settings``, which keeps
them.
"""

from typing import TYPE_CHECKING

from waterfall.platform.decimals import exceeds_precision
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, json_pointer

if TYPE_CHECKING:
    from collections.abc import Sequence
    from decimal import Decimal

    from waterfall.core.cost_settings.interface import RiskMatrix

BOUNDS_NOT_ORDERED = "BOUNDS_NOT_ORDERED"
VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
# The levels of an axis: one more than its bounds.
LEVELS = 4


def is_probability(bound: Decimal) -> bool:
    """Tell a bound of probability strictly between 0 and 1: neither is a level's bound."""
    return 0 < bound < 1


def is_severity(bound: Decimal) -> bool:
    """Tell a bound of severity strictly above 0: a share of the base is never negative."""
    return bound > 0


def matrix_faults(matrix: RiskMatrix) -> list[FieldError]:
    """Refuse each bound too precise, out of its interval, or not strictly above the one before it.

    On each axis, probability then severity: ``/risk_matrix/<axis>/<rank>``, the rank of the bound
    counted from zero. A bound too precise is ``VALIDATION_FAILED``, and one outside its interval —
    a probability not in ]0, 1[, a severity not above 0 — ``VALUE_OUT_OF_RANGE`` without a
    parameter, the interval being open (BRC-05): neither is judged in its order, neither against the
    bound before it nor against the one after it: the order is only judged between two bounds kept.
    """
    faults: list[FieldError] = []
    for axis, bounds, inside in (
        ("probability_bounds", matrix.probability_bounds, is_probability),
        ("severity_bounds", matrix.severity_bounds, is_severity),
    ):
        kept = [not exceeds_precision(bound) and inside(bound) for bound in bounds]
        for rank, bound in enumerate(bounds):
            pointer = json_pointer("risk_matrix", axis, rank)
            if exceeds_precision(bound):
                faults.append(FieldError(pointer, VALIDATION_FAILED))
            elif not inside(bound):
                faults.append(FieldError(pointer, VALUE_OUT_OF_RANGE))
            elif rank > 0 and kept[rank - 1] and bound <= bounds[rank - 1]:
                faults.append(FieldError(pointer, BOUNDS_NOT_ORDERED))
    return faults


def level_of(value: Decimal, bounds: Sequence[Decimal]) -> int:
    """Give the level, from 1 to 4, of a fraction on an axis: one more than the bounds it reaches.

    With bounds at 1, 5 and 10 %, a severity of 6 % — or of 5 % — is at the third level, of 3 % at
    the second (WF-REF-0160).
    """
    return 1 + sum(1 for bound in bounds if value >= bound)


def zone_of(matrix: RiskMatrix, probability: Decimal, severity: Decimal) -> str:
    """Give the zone of the cell of a probability and a severity, each a fraction (EP-08)."""
    row = level_of(probability, matrix.probability_bounds)
    column = level_of(severity, matrix.severity_bounds)
    return matrix.zones[LEVELS * (row - 1) + (column - 1)]
