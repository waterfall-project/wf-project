# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The history that can be undone, and the paste of a block (WF-IHM-0110, 0050).

``previewPaste`` and ``applyPaste`` (the two steps of a paste of a block of cells, WF-IHM-0050),
``undoLastChange`` and ``redoLastUndo`` (the last change of the caller undone or redone,
WF-IHM-0110) — US-1450/L2. The preview passes what the grid shows, and answers what its plan
tells of the columns of the block (``PasteShown``, ``PasteMatching``) — US-3950/L1.

They are asked for by a contributor of the project who may write one at least of the three grids
(``planning.write``, ``estimate.write`` or ``remaining.write``, #2601), which share the tree and its
history. A paste is judged so at its preview and again at its confirmation, and refused besides,
by the planning, to whoever does not hold ``planning.write`` when it writes the columns of a task's
own (#2775). The history is kept per revision, per account and per session of sign-in: a token
without one is refused by 403 ``SESSION_ID_MISSING``. An undoing or a redoing asks for the
permission the write it turns asked for, which the planning judges once it knows the entry
(#2774): one at least of the three for a node created, deleted, moved or pasted that writes no
column of a task, ``planning.write`` for one that does, ``estimate.write`` for a cell of a line,
``remaining.write`` for the state of a task and for a paste of its execution (#2905),
``risks.write`` for an entry of a risk (US-2590/L2), whose answer names the risks and writes no
node.
"""

from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from waterfall.api.authentication import Transaction
from waterfall.api.contract.models import PasteApply, PastePreview
from waterfall.api.counting import PasteCount, Pasting
from waterfall.api.evaluation import Acting, RequiresProject
from waterfall.api.nodes import STRUCTURE, Placed, Writing, node_body, written_in
from waterfall.api.numbering import removed_in, rows_of
from waterfall.core.access_roles.interface import Actor
from waterfall.core.planning.interface import (
    ENTRIES,
    CopiedRows,
    PasteBlock,
    PasteConfirmation,
    PasteMatching,
    PasteRefusal,
    PasteShown,
    Place,
    ShownColumn,
    UndoDone,
    apply_paste,
    preview_paste,
    redo_last_undo,
    undo_last_change,
)

router = APIRouter(tags=["revisions"])

CONSULT = "planning.read"
# What lets a caller undo or redo: the permission of any kind of entry; the service judges it.
UNDOING = (*ENTRIES, "risks.write")
REVISION = "/projects/{project_id}/revisions/{revision_id}"


def _refused(each: PasteRefusal) -> dict[str, Any]:
    """Write the refusal of a cell of a block as the contract does (``PasteRejection``)."""
    refusal: dict[str, Any] = {"row": each.row, "code": each.code}
    if each.column is not None:
        refusal["column"] = each.column
    if each.params:
        refusal["params"] = dict(each.params)
    return refusal


def _shown(body: PastePreview) -> PasteShown:
    """Give what the grid of a paste shows, as the request says it (``PastePreview``)."""
    source = body.source
    copied = None
    if source is not None:
        nodes = tuple(each.root for each in source.node_ids)
        copied = CopiedRows(source.revision_id.root, source.structure_id.root, nodes)
    return PasteShown(
        mode=body.mode.value,
        grid=body.grid.value,
        language=body.language.value,
        columns=tuple(ShownColumn(each.column.value, each.header) for each in body.shown_columns),
        rows=tuple(each.root for each in body.target_rows or ()),
        partial=bool(body.partial_reading),
        source=copied,
    )


def _matched(matching: PasteMatching) -> dict[str, Any]:
    """Write what a plan tells of the columns of a block as the contract does (``PastePlan``)."""
    columns = [
        {
            name: value
            for name, value in (
                ("column", each.column),
                ("header", each.header),
                ("ignored", each.ignored),
            )
            if value is not None
        }
        for each in matching.columns
    ]
    dropped = {"links": matching.dropped_links, "provision_lines": matching.dropped_provisions}
    return {"headers": matching.headers, "columns": columns, "dropped": dropped}


def _undone(
    session: Session, project_id: UUID, revision_id: UUID, done: UndoDone
) -> dict[str, Any]:
    """Write what an undoing or a redoing did as the contract does (``UndoResult``).

    ``written`` is numbered as the structure of the entry is read (``written_in``); null for an
    entry of a risk, which names its risks instead (``risk_ids``, #2538).
    """
    written = None
    if done.written is not None and done.structure_id is not None:
        place = Place(project_id, revision_id, done.structure_id)
        written = written_in(session, place, done.written)
    return {
        "undone": {
            "kind": done.kind,
            "node_ids": [str(each) for each in done.node_ids],
            "risk_ids": [str(each) for each in done.object_ids],
        },
        "written": written,
        "remaining_depth": done.remaining_depth,
    }


@router.post(
    f"{STRUCTURE}/nodes/paste-preview",
    operation_id="previewPaste",
    dependencies=[Depends(RequiresProject(CONSULT, one_of=ENTRIES))],
    response_model=None,
)
def post_paste_preview(
    place: Placed, body: PastePreview, actor: Acting, writer: Writing, session: Transaction
) -> dict[str, Any]:
    """Judge a block pasted from a spreadsheet, and keep its plan; nothing is written."""
    block = PasteBlock(
        target_node_id=body.target_node_id.root,
        target_column=body.target_column.value,
        rows=tuple(tuple(cells) for cells in body.rows),
        shown=_shown(body),
        removed=removed_in(rows_of(session, place, node_body)),
    )
    planned = preview_paste(session, place, block, writer, actor.permissions)
    return {
        "paste_id": str(planned.paste_id),
        "accepted": planned.accepted,
        "created": planned.created,
        "rejected": [_refused(each) for each in planned.rejected],
        **_matched(planned.matching),
        "ignored_dates": planned.ignored_dates,
    }


@dataclass(frozen=True, slots=True)
class Confirmer:
    """Who confirms a paste, and what counts the cells it writes (``Pasting``)."""

    actor: Actor
    count: PasteCount


def confirmer(actor: Acting, count: Pasting) -> Confirmer:
    """Give who confirms a paste and where it says the cells it wrote."""
    return Confirmer(actor, count)


Confirming = Annotated[Confirmer, Depends(confirmer)]


@router.post(
    f"{STRUCTURE}/nodes/paste",
    operation_id="applyPaste",
    dependencies=[Depends(RequiresProject(CONSULT, one_of=ENTRIES))],
    response_model=None,
)
def post_paste(
    place: Placed, body: PasteApply, confirming: Confirming, writer: Writing, session: Transaction
) -> dict[str, Any]:
    """Write the accepted rows of a plan in one operation, at the counter of the structure read."""
    confirmation = PasteConfirmation(body.paste_id.root, body.lock_version.root)
    applied = apply_paste(session, place, confirmation, writer, confirming.actor.permissions)
    confirming.count.wrote(applied.grid, applied.cells)
    return {
        **written_in(session, place, applied.written),
        "rejected": [_refused(each) for each in applied.rejected],
    }


@router.post(
    f"{REVISION}/undo",
    operation_id="undoLastChange",
    dependencies=[Depends(RequiresProject(CONSULT, one_of=UNDOING))],
    response_model=None,
)
def post_undo(
    project_id: UUID, revision_id: UUID, actor: Acting, writer: Writing, session: Transaction
) -> dict[str, Any]:
    """Undo the last change of the caller in a revision, one by one, in reverse order."""
    done = undo_last_change(session, project_id, revision_id, writer, actor.permissions)
    return _undone(session, project_id, revision_id, done)


@router.post(
    f"{REVISION}/redo",
    operation_id="redoLastUndo",
    dependencies=[Depends(RequiresProject(CONSULT, one_of=UNDOING))],
    response_model=None,
)
def post_redo(
    project_id: UUID, revision_id: UUID, actor: Acting, writer: Writing, session: Transaction
) -> dict[str, Any]:
    """Redo the last undoing of the caller in a revision, in the order of the changes."""
    done = redo_last_undo(session, project_id, revision_id, writer, actor.permissions)
    return _undone(session, project_id, revision_id, done)
