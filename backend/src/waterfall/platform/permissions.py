# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The permissions that two modules of the core judge alike, defined once below both (#3341).

The access roles evaluate an action on a project with them, and the projects decide with them which
a reader sees: the layers forbid the projects to import the access roles, and a value changed on one
side alone would have the list of the projects keep what the evaluation refuses, or the reverse.
"""

# The permission that opens to consultation the projects its holder does not contribute to
# (WF-ADM-0110, WF-PRJ-0060).
ALL_PROJECTS_READ = "all_projects_read"
# The permissions to consult a function of a project, FBS-4.1 to FBS-4.9, in the order of the
# catalogue: one at least of them opens a project to its holder, its contributor or holding
# ``ALL_PROJECTS_READ`` besides, in the list and by its address (WF-ADM-0110, US-3520). Each
# function still asks for its own. The catalogue declares each a consultation (``CONSULTATION``,
# ``core/access_roles/predefined.py``), which the layers forbid this module to read.
PROJECT_CONSULTATIONS: tuple[str, ...] = (
    "revisions.read",
    "project_settings.read",
    "planning.read",
    "estimate.read",
    "remaining.read",
    "risks.read",
    "actual_costs.read",
    "project_indicators.read",
    "lifecycle.read",
)
