# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the operations of ``api/reference.py`` ask for: the minimal reference.

``test_access_evaluation.py`` gathers them; US-0810/L2 declares each operation it serves.
"""

# The permissions each operation asks for, in the order they are evaluated: the minimal reference
# is read by whoever holds one at least of them (``one_of``), the first refused to whoever holds
# none (US-3500).
ASKED: dict[str, tuple[str, ...]] = {
    "getReferenceReadiness": (
        "cost_settings.read",
        "resource_settings.read",
        "risk_settings.read",
        "indicator_settings.read",
        "project_create",
    )
}
# The permission a list asks for besides when it asks for deactivated objects.
INACTIVE: dict[str, str] = {}
