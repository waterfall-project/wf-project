# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The refusals of the bounds the database holds on the reference (US-4470/L1, BRC-05).

Added to those of ``test_database_constraints.py``, which tries that every named constraint of the
reference refuses the row that breaks it, and keeps within the lines a module may have.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from waterfall.core.cost_settings.tables import ReferenceSetting

if TYPE_CHECKING:
    from waterfall.platform.database import Base

PROBABILITIES = "ck_reference_setting_probability_bounds_open"
SEVERITIES = "ck_reference_setting_severity_bounds_positive"
# A probability bound at 0 or at 1, a severity bound at 0: each is in order, so that the bounds are
# refused by these checks alone.
BOUNDS_REFUSALS: list[tuple[type[Base], dict[str, object], str]] = [
    (ReferenceSetting, {"probability_bound_1": Decimal(0)}, PROBABILITIES),
    (ReferenceSetting, {"probability_bound_3": Decimal(1)}, PROBABILITIES),
    (ReferenceSetting, {"severity_bound_1": Decimal(0)}, SEVERITIES),
]
