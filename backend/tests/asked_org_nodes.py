# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the operations of ``api/org_nodes.py`` ask for: the tree of the organisation.

``test_access_evaluation.py`` gathers them; US-0840 declares each operation it serves.
"""

CONSULT = "resource_settings.read"
CHANGE = "resource_settings.write"

# The permissions each operation asks for, in the order they are evaluated: the active nodes are
# read under the permission to consult the resource settings (US-3500), every write asks for the
# permission to change them.
ASKED: dict[str, tuple[str, ...]] = {
    "listOrgNodes": (CONSULT,),
    "createOrgNode": (CHANGE,),
    "updateOrgNode": (CHANGE,),
    "setOrgNodeActivation": (CHANGE,),
}
# The permission a list asks for besides when it asks for deactivated objects.
INACTIVE: dict[str, str] = {"listOrgNodes": CHANGE}
