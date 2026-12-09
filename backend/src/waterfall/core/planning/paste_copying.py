# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The paste of rows copied from a grid in inserting: its plan previewed, then applied (US-3990/L1).

Private to the planning: ``preview_paste`` and ``apply_paste`` (``interface.paste``) hand it a
block whose request names rows copied from a grid (``PastePreview.source``) in inserting, and a plan
kept so. The copy is judged by ``duplicating``; this module keeps its plan and confirms it.

The plan keeps the identifiers the copy names, never their content (EP-31, decision 8): the
revision, the structure and the nodes, in its JSON with what the grid showed (decision 10), and the
refusals of its preview. It rejects no column and reads no header: its columns are empty, its
first row no header, the dates of no task ignored (``PastePlan``); it tells what the copy leaves
(``dropped``). ``accepted`` counts the rows that create — a task copied, a line copied alone —,
``created`` every node created, subordinates and lines included.

The confirmation reads the source again and judges the copy again under the lock of the structure
(``judged_copy``): a node deleted since refuses its row, a role or a category deactivated since its
line; then writes it in one write of the tree and one entry of the history, ``paste``, which names
the nodes created and holds none of them before — undone, they are deleted with their links,
redone, created again —, and the nodes moved down, as they were and as they are. The engine is
replayed, the lines of the tasks copied priced again on their dates; beyond the horizon the whole
paste is refused, naming the row of the task (``PROJECT_HORIZON_EXCEEDED``, #3624). Without a node
to create, nothing is written: no entry, the counter as it was. The answer names the nodes created
and those whose rank they moved (``NodesWritten``), and repeats the refusals.
"""

from typing import TYPE_CHECKING, cast

from waterfall.core.history.interface import PlanToKeep, drop_plan, keep_plan
from waterfall.core.planning.duplicating import (
    Aim,
    judged_copy,
    named,
    read_source,
    write_copy,
)
from waterfall.core.planning.interface.nodes import Ground
from waterfall.core.planning.interface.paste_shown import (
    PasteApplied,
    PasteGrid,
    PasteMatching,
    PastePlanned,
)
from waterfall.core.planning.paste_matching import (
    author_of,
    encoded_refusals,
    kept_shown,
    kept_source,
    refuse_stale,
    told,
)
from waterfall.core.planning.tree import read_tree
from waterfall.core.planning.writing import NodesWritten, facts_of, writing
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from collections.abc import Collection

    from sqlalchemy.orm import Session

    from waterfall.core.history.interface import KeptPlan
    from waterfall.core.planning.duplicating import Copy
    from waterfall.core.planning.interface.paste import PasteBlock
    from waterfall.core.planning.interface.paste_shown import (
        CopiedRows,
        PasteConfirmation,
        PasteRefusal,
    )
    from waterfall.core.planning.writing import Place, Writer


class _NothingToWriteError(Exception):
    """The copy judged again creates no node; carries the refusals to give."""

    def __init__(self, refusals: list[PasteRefusal]) -> None:
        super().__init__()
        self.refusals = refusals


def _some(copy: Copy) -> None:
    """Stop the write of a copy that, judged again, creates no node."""
    if not copy.created:
        raise _NothingToWriteError(copy.refusals)


def _matching(copy: Copy) -> PasteMatching:
    """Give what the plan of a copy tells: no header, no column, what the copy leaves."""
    return PasteMatching(
        headers=False,
        columns=(),
        dropped_links=copy.dropped_links,
        dropped_provisions=copy.dropped_provisions,
    )


def preview_copy(
    session: Session,
    place: Place,
    block: PasteBlock,
    writer: Writer,
    permissions: Collection[str],
) -> PastePlanned:
    """Judge rows copied from a grid pasted in inserting, and keep the plan (``previewPaste``).

    The counter of the structure read before its tree, as for a block. Refused if the active node
    is unknown (404), the source of no revision of the project (422 ``PASTE_SOURCE_UNKNOWN``), and
    to whoever does not hold ``planning.write`` when it copies a task (403); nothing is kept then.
    Aimed at a node a differential removes, the plan is kept with its one refusal
    (``PASTE_TARGET_REMOVED``).
    """
    facts = facts_of(session, place, lock=False)
    tree = read_tree(session, place.project_id, place.structure_id)
    target = block.target_node_id
    if target not in tree.nodes and target not in block.removed:
        raise NotFoundError(NOT_FOUND)
    copied = cast("CopiedRows", block.shown.source)
    ground = Ground(session, place.project_id, tree, facts.is_main)
    source = read_source(session, place.project_id, copied, ground)
    aim = Aim(target, block.target_column, block.shown.grid, permissions)
    copy = judged_copy(session, (ground, facts.revision_id), aim, copied, source)
    matching = _matching(copy)
    plan = PlanToKeep(
        project_id=place.project_id,
        revision_id=facts.revision_id,
        structure_id=place.structure_id,
        user_account_id=author_of(writer),
        target_node_id=target,
        target_column=block.target_column,
        rows={
            **told(block.shown, matching),
            "rows": [],
            "rejected": encoded_refusals(copy.refusals),
        },
        structure_lock_version=facts.lock_version,
    )
    kept = keep_plan(session, plan, writer.act.at)
    refusals = tuple(copy.refusals)
    return PastePlanned(kept.plan_id, copy.accepted, len(copy.created), refusals, matching)


def apply_copy(
    session: Session,
    place: Place,
    held: tuple[PasteConfirmation, KeptPlan, int],
    writer: Writer,
    permissions: Collection[str],
) -> PasteApplied:
    """Apply the plan of rows copied from a grid, and give the nodes written (``applyPaste``).

    ``held`` is the confirmation, the plan kept, read and judged by ``apply_paste``, and the counter
    of the structure read before its lock. The plan judged on another version of the structure, or
    confirmed at another, is stale (412), before the lock and under it; the copy is judged again
    under the lock, then written; without a node to create, nothing is.
    """
    confirmation, kept, counter = held
    refuse_stale(counter, kept, confirmation)
    copied = cast("CopiedRows", kept_source(kept.plan.rows))
    _, grid, _ = kept_shown(kept.plan.rows)
    aim = Aim(kept.plan.target_node_id, kept.plan.target_column, grid, permissions)
    result: NodesWritten | None = None
    refused: list[PasteRefusal] = []
    cells = 0
    try:
        with writing(session, place, writer, ("paste", ())) as write:
            refuse_stale(write.facts.lock_version, kept, confirmation)
            ground = Ground(session, place.project_id, write.tree, write.facts.is_main)
            source = read_source(session, place.project_id, copied, ground)
            copy = judged_copy(session, (ground, write.facts.revision_id), aim, copied, source)
            refused = copy.refusals
            _some(copy)
            among = named(copy, source, write.tree)
            touched = (*copy.shifted, *copy.closed)
            write.name(copy.created)
            write.before(touched)
            write_copy(write, copy, source)
            alone = () if copy.alone is None else (copy.alone,)
            redated = write.redate(None, None, (*copy.tasks.values(), *alone), among=among)
            write.after((*touched, *copy.created))
            result = redated.written([*copy.created, *copy.shifted])
            cells = len(copy.created)
    except _NothingToWriteError as nothing:
        refused = nothing.refusals
    if result is None:
        count = len(read_tree(session, place.project_id, place.structure_id).tasks)
        result = NodesWritten((), (), (), count, counter)
    drop_plan(session, kept.plan_id)
    return PasteApplied(result, tuple(refused), cast("PasteGrid", grid), cells)
