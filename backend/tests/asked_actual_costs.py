# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the operations of ``api/actual_costs.py`` ask for (EP-09).

``test_access_evaluation.py`` gathers them; US-1620 declares each operation it serves, with the
quality on its project each asks for besides.
"""

# The permissions each operation asks for, in the order they are evaluated.
ASKED: dict[str, tuple[str, ...]] = {
    "listActualCosts": ("actual_costs.read",),
    "setActualCostTrackedScope": ("cost_line_exclude",),
}
# The quality on its project each operation that names one asks for, evaluated by
# ``RequiresProject``: ``consultation``, ``contributor`` or ``project_manager`` (WF-ADM-0110).
ON_PROJECT: dict[str, str] = {
    "listActualCosts": "consultation",
    "setActualCostTrackedScope": "project_manager",
}
