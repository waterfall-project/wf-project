# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The bounds the projects write once for the modules that keep what a project holds (#6516)."""

from typing import TYPE_CHECKING

from waterfall.core.projects.tables import (
    RATIO_MAXIMUM,
    RATIO_MINIMUM,
    ratio_between_zero_and_one,
)

__all__ = ["RATIO_MAXIMUM", "RATIO_MINIMUM", "ratio_bound"]

if TYPE_CHECKING:
    from sqlalchemy import CheckConstraint


def ratio_bound(column: str) -> CheckConstraint:
    """Give the check that bounds a ratio of a project, from 0 to 1, as its table does.

    What a revision keeps of its project — the rate of inflation, the probability of winning — is
    bounded by this one rule, written once with the project (#6516).
    """
    return ratio_between_zero_and_one(column)
