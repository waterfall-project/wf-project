# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the operations of ``api/activities.py`` ask for: the activities.

``test_access_evaluation.py`` gathers them; US-4150/L2 declares each operation it serves.
"""

CHANGE = "cost_settings.write"

# The permissions each operation asks for, in the order they are evaluated. The active activities
# are read by whoever holds one at least of the permissions to consult the cost settings, to create
# a project or to modify the settings of a project (``one_of``), the first refused to whoever holds
# none; every write asks for the permission to change the cost settings.
ASKED: dict[str, tuple[str, ...]] = {
    "listActivities": ("cost_settings.read", "project_create", "project_settings.write"),
    "createActivity": (CHANGE,),
    "updateActivity": (CHANGE,),
    "setActivityActivation": (CHANGE,),
}
# The permission a list asks for besides when it asks for deactivated objects.
INACTIVE: dict[str, str] = {"listActivities": CHANGE}
