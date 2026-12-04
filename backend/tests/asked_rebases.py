# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the operations of ``api/rebases.py`` ask for (EP-08; the recomposition, EP-30).

``test_access_evaluation.py`` gathers them; US-3050 declares the operations it serves, with the
quality on its project each asks for besides.
"""

import asked_risks

CONSULT = "revisions.read"
CHANGE = "revisions.write"

# The permissions each operation asks for, in the order they are evaluated: the report of an update
# is read by whoever consults the revisions, without a 403, as the report of a merge (US-3050/L3).
ASKED: dict[str, tuple[str, ...]] = {
    "getStructureRebaseReport": (CONSULT,),
    # The update is guarded as the opening of a differential is: ``create_structure`` (US-3050/L4).
    "rebaseCostStructure": (CONSULT, CHANGE),
    # The recomposition of an own estimate pruned, an entry of the risks whatever the structure
    # named: the reading of a risk, the entry of its fields (US-3070/L5).
    "recomposeCostStructure": asked_risks.ASKED["updateRisk"],
}
# The quality on its project each operation that names one asks for, evaluated by
# ``RequiresProject``: ``consultation``, ``contributor`` or ``project_manager`` (WF-ADM-0110).
ON_PROJECT: dict[str, str] = {
    "getStructureRebaseReport": "consultation",
    "rebaseCostStructure": "contributor",
    "recomposeCostStructure": "contributor",
}
# The permissions each operation asks for instead on the own estimate of a risk, in their order:
# the report read by whoever consults the risks, the update an entry of the risks (US-3090/L1). The
# contract says it in prose alone (``revisions.yaml``: « under the entry of the risks »,
# ``RevisionCommand.edit_risks``, ``risks.write``; DECISIONS.md, #4621): no machine-readable
# declaration, so they are those the risks themselves ask for — the reading of a risk, the entry of
# its fields (``asked_risks``). The guard of the route judges them by the nature of the structure
# (``RequiresByNature``).
OWN_ESTIMATE: dict[str, tuple[str, ...]] = {
    "getStructureRebaseReport": asked_risks.ASKED["getRisk"],
    "rebaseCostStructure": asked_risks.ASKED["updateRisk"],
}
