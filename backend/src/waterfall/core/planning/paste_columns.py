# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The columns a block pasted fills, by kind of node: the task's, the line's (WF-IHM-0050).

Private to the planning: the paste judges a block against the columns of the node it is aimed at.
"""

from typing import TYPE_CHECKING

from waterfall.core.planning.entries import PERMISSION_MISSING, PLANNING_WRITE, REMAINING_WRITE
from waterfall.core.planning.interface.paste_shown import LINE_COMPUTED, TASK_COMPUTED
from waterfall.core.planning.tree import LINE, TASK
from waterfall.platform.errors import ForbiddenError

if TYPE_CHECKING:
    from collections.abc import Collection

    from waterfall.core.history.interface import NodeColumn

# The grid of the remaining to commit (``PasteGrid``), whose quantities are the re-estimated ones.
REMAINING = "remaining"
# The figures of a line at the previous remaining to commit: the grid of the remaining to commit
# shows them, computed, kept by the review, never entered (WF-RAE-0040; US-4010).
PREVIOUS_COLUMNS: frozenset[str] = frozenset(
    {
        "previous_quantity",
        "previous_hours",
        "previous_unit_disbursement",
        "previous_reestimated_amount",
    }
)

# The columns of the facet task, in the order of ``NodeColumn``: the others are the estimate line's.
TASK_COLUMNS: tuple[NodeColumn, ...] = (
    "label",
    "description",
    "scheduling_mode",
    "duration",
    "start",
    "finish",
    "physical_progress",
    "total_float",
    "is_critical",
    "started_on",
    "completed_on",
    "predecessors",
    "work_breakdown",
)
# The columns of a task that its execution writes, which ``setTaskProgress`` writes under
# ``remaining.write`` (EP-09): the others of ``TASK_COLUMNS`` are the planning's.
EXECUTION_COLUMNS: frozenset[str] = frozenset(("physical_progress", "started_on", "completed_on"))
# The columns of the estimate line, after its label, in the order of ``NodeColumn`` (EP-07).
LINE_COLUMNS: tuple[NodeColumn, ...] = (
    "cost_category",
    "resource_role",
    "quantity",
    "hours",
    "unit_disbursement",
    "subproject",
    "payment_delay_days",
    "consumption_year",
    "base_amount",
    "budgeted_amount",
    "reestimated_amount",
    "previous_quantity",
    "previous_hours",
    "previous_unit_disbursement",
    "previous_reestimated_amount",
)
# The columns a block aimed at a node of a kind fills, by kind; the order of the refusals.
COLUMNS_OF: dict[str, tuple[NodeColumn, ...]] = {
    TASK: TASK_COLUMNS,
    LINE: ("label", *LINE_COLUMNS),
}
ALL_COLUMNS: tuple[NodeColumn, ...] = (*TASK_COLUMNS, *LINE_COLUMNS)
# The columns the server computes, of both kinds: a block sets them aside (US-3970, #5755).
COMPUTED_COLUMNS: frozenset[str] = TASK_COMPUTED | LINE_COMPUTED


def own_columns(columns: set[str], *, is_task: bool) -> set[str]:
    """Give the columns of a task's own among those a row writes: none on a node no task."""
    return columns & set(TASK_COLUMNS) if is_task else set()


def refuse_grid(grid: str, permissions: Collection[str]) -> None:
    """Refuse a paste in the grid of the remaining to commit to whoever may not re-estimate (403).

    The block re-estimates there the lines it falls on, as ``setLineRemaining`` does, and creates
    lines as its « Insérer une ligne » does: it asks for ``remaining.write``, as the entry of the
    grid, at its preview and at its confirmation, before anything is judged (US-4010).
    """
    if grid == REMAINING and REMAINING_WRITE not in permissions:
        raise ForbiddenError(PERMISSION_MISSING, {"missing_permission": REMAINING_WRITE})


def refuse_written(written: set[str], permissions: Collection[str]) -> None:
    """Refuse the columns of a task a block writes to whoever holds not ``planning.write`` (#2775).

    The paste sets aside the progress, computed (#5755), and the days of execution, so a block
    writes the columns of a task's own alone: 403 `PERMISSION_MISSING`, whichever they are.
    """
    if written and PLANNING_WRITE not in permissions:
        raise ForbiddenError(PERMISSION_MISSING, {"missing_permission": PLANNING_WRITE})
