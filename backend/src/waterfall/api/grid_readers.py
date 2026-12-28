# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The permissions of the readers of a grid, written once for the operations they open (US-5450).

The three grids — the planning, the estimate and the remaining — read in their banner the
revisions of the project (``api/revisions.py``) and compare them (``api/comparison.py``, US-2320,
WF-REV-0080). A fourth grid adds its permission here, and both follow (#3776).
"""

# One at least of which the operation asks for; the first is judged when the caller holds none.
GRID_READERS = ("planning.read", "estimate.read", "remaining.read")
