# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The part of the estimate in the pruning of an own estimate at the marking (EP-30, US-3070/L4).

Its part of ``register_prune`` at the stage ``kept``, after the planning's, whose reading of the
structure and of its base says where each line stands (``pruning_lines``). What an own estimate
designates of its lines against its base is the rule of an update (``line_gap``): the lines it adds
and those whose columns or task it changes are kept, their tasks with them; a line it removes from
a task it keeps is abandoned, by its lineage, its task kept to present it there; a line of a task
it removes goes with the task, which the planning abandons.
"""

from typing import TYPE_CHECKING

from waterfall.core.estimate.interface.rebasing import line_gap
from waterfall.core.planning.interface import pruning_lines
from waterfall.core.revisions.interface import Abandonment

if TYPE_CHECKING:
    from waterfall.core.revisions.interface import OwnEstimatePruning


def prune_lines(pruning: OwnEstimatePruning) -> None:
    """Keep the lines an own estimate designates; tell the lines it abandons under a task it keeps.

    Its part of a pruning at the stage ``kept``.
    """
    where = pruning_lines(pruning)
    gap = line_gap(pruning.session, pruning.project_id, (where.base, where.structure))
    pruning.kept.update(
        each.node_id for each in where.structure if each.lineage_id in gap.added | gap.changed
    )
    for line in where.base:
        task = where.tasks.get(line.task_lineage_id)
        if line.lineage_id not in gap.removed or task is None:
            continue
        pruning.kept.add(task)
        pruning.abandoned.append(Abandonment(line.lineage_id))
