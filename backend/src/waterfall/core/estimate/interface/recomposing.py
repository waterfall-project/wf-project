# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The part of the estimate in the recomposition of an own estimate pruned (US-3070/L5).

Its part of ``register_compose`` at the stage ``nodes``, after the planning's, which has copied the
main structure of the marked revision the own estimate names into its structure and laid its tasks
on the copy (EP-30, "La recomposition, la mise à jour et l'élagage"): each line the own estimate
holds replaces the copy of its lineage — its figures, its task, are the own estimate's —, and each
line it abandons leaves the copy. Its lines the copy lacks, those it adds, complete it as they are.
The lines are priced again by the replay that ends the recomposition, the planning's.
"""

from typing import TYPE_CHECKING

from waterfall.core.planning.interface import composed_lines, drop_composed

if TYPE_CHECKING:
    from waterfall.core.revisions.interface import OwnEstimateComposing


def compose_lines(composing: OwnEstimateComposing) -> None:
    """Take out of the copy the lines the own estimate holds or abandons.

    Its part of a recomposition at the stage ``nodes``.
    """
    lines = composed_lines(composing)
    abandoned = {each.lineage_id for each in composing.abandoned if each.lineage_id is not None}
    gone = [
        node
        for lineage, node in lines.copied.items()
        if lineage in lines.held or lineage in abandoned
    ]
    drop_composed(composing, gone)
