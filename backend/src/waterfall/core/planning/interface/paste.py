# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The paste of a block of cells into the planning: its plan previewed, then applied.

``previewPaste`` judges each cell of the block against what its grid shows, by the very functions
of the entry of a cell (``judge_cell``), and keeps the plan with the counter of the structure
(``history.keep_plan``); ``applyPaste`` reads the plan again, refuses a structure that moved (412),
judges again and writes the rows accepted in one operation and one entry of the history (EP-06,
"L'historique annulable et le collage").

In replacing, the block fills, from the active cell, the columns its grid shows, in their order on
the screen (``paste_matching``), never one the grid hides, nor in the order of ``NodeColumn``
(#200); each row writes the node of the rows shown at the same distance from the active row, in the
order shown (``PasteShown.rows``), never a node the grid does not show — folded, set aside by a
search or a filter, and, under ``planning``, of another kind than the task (the estimate shows
tasks and lines) (#3339). An empty cell writes nothing, and a column no write of
a paste carries — the dates of start and completion, which only the Kanban writes, and the
predecessors, which ``setPredecessors`` writes — is set aside and named, refusing no row. A cell is
refused by its reason, named by its row and its column: a computed value (``COMPUTED_VALUE``), a
column its node does not bear (``FIELD_NOT_ACCEPTED``), a value that is no number, no date, no
mode, no element of the work breakdown, and what the entry of a cell refuses (a non-working day, a
summary's dates, an attachment already borne). A row one of whose cells is refused is refused whole.
The refusals follow the rows of the block, then its columns.

A row of the block past the rows shown creates a node at the end of the structure (#2559, kept by
the author on 2026-12-03), unless the reading is partial — a sort, a search, a filter —: its end
is not on the screen, and the row is refused alone (``PASTE_ROW_NOT_SHOWN``). The node created is
of the kind of the node the block is aimed at: a sibling of the last node of the structure for a
line, of the last task in the order of the plan for a task (#5634) — the anchor, whether its own
row is written or refused —, under the same parent, ranked after it in the order of the block. A
task is created by the function of the creation of ``createNode`` (``judge_creation``); a sibling
of a task is never under a milestone, so ``MILESTONE_HAS_NO_SUBTASK`` has no site here. Its label
is required (``VALIDATION_FAILED`` on ``label``). Its other cells
take first the values of a creation — an automatic task of a day, without predecessor
(WF-DEV-0050) —, then are judged on it as those of a task written. The plan keeps for each row
whether it creates, and the node it creates; the confirmation creates them in its one write, and
its entry of the history has none of them before: undone, they are deleted, redone, created again,
as those of ``createNode``.

A row on a node of another kind than the task — the estimate line, EP-07 — is judged by the hooks
of its kind (``judge_cell``), by the very functions of the entry of a cell, and written by them
(``write_cell``), or creates the line (``write_line_node``, the hook ``create``). A cell on a
column the node does not bear is refused (``FIELD_NOT_ACCEPTED``); on the main structure, every
non-empty cell of a line of a completed task is refused (``STATE_FORBIDS_OPERATION``,
``task_not_completed``, #1767), a line created under one too. A row for a line is judged on the
base and on the rows accepted before it under the same task: the entries of those rows are handed
to the hook (``CellsPasted.earlier``), so that the preview and the confirmation reach the same
verdict.

A paste is asked for by whoever may write one at least of the three grids (#2601), but the columns
of a task's own are the planning's (#2775): a block one of whose rows writes a cell of a task — any
column of ``TASK_COLUMNS``, the label included —, or creates a task with another cell than its
label, as ``createNode`` does from the three grids, is refused whole to whoever does not hold
``planning.write``, by 403 ``PERMISSION_MISSING`` naming it, at its preview before any row is
judged, and again at its confirmation; nothing is kept nor written then. The columns of the
execution of a task — its physical progress and the days it started and completed on, the
Kanban's ``setTaskProgress`` writes them — are the remaining to commit's (#2805, EP-09): they ask
for ``remaining.write`` instead, and a block that writes both kinds asks for both, the planning's
named first when neither is held.

The plan keeps what the grid showed in its JSON and tells the columns the block fills
(``PasteMatching``); a plan kept before it did is refused at its confirmation (404, #5614). A paste
in inserting or of copied rows is refused until its lot (``paste_matching``).

Declared by US-1380/L1; filled by US-1450/L2, L5; the lines by US-1560/L1; the permission of the
columns of a task by US-1570/L7; what the grid shows by US-3950/L1, L2.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from sqlalchemy import inspect, select

from waterfall.core.history.interface import PlanToKeep, drop_plan, keep_plan, read_plan
from waterfall.core.planning.carrying import (
    STATE_FORBIDS_OPERATION,
    TASK_NOT_COMPLETED,
    bearing,
)
from waterfall.core.planning.interface.facets import CellsPasted, FacetWrite, facets
from waterfall.core.planning.interface.lines import (
    judge_line_creation,
    new_line_node,
    write_line_node,
)
from waterfall.core.planning.interface.nodes import (
    Defaults,
    Ground,
    NodeCreation,
    TaskEntry,
    apply_cell,
    judge_cell,
    judge_creation,
    read_defaults,
    traced,
    traced_creation,
    write_cell,
    write_creation,
)
from waterfall.core.planning.paste_cells import CellFault, items_by_label, read_cell
from waterfall.core.planning.paste_columns import (
    ALL_COLUMNS,
    COLUMNS_OF,
    own_columns,
    refuse_written,
)
from waterfall.core.planning.paste_matching import (
    filled,
    kept_columns,
    kept_language,
    matched,
    refuse_unserved,
    refuse_untold,
    told,
)
from waterfall.core.planning.rescheduling import Named
from waterfall.core.planning.shaping import stamp
from waterfall.core.planning.tables import Node
from waterfall.core.planning.tree import TASK, Tree, read_tree
from waterfall.core.planning.views import COMPLETED, state_of
from waterfall.core.planning.writing import NodesWritten, facts_of, judge_revision, writing
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    VALIDATION_FAILED,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from datetime import date

    from sqlalchemy.orm import Session

    from waterfall.core.history.interface import JsonValue, KeptPlan, NodeColumn
    from waterfall.core.planning.attachments import Attached
    from waterfall.core.planning.entries import Facet
    from waterfall.core.planning.interface.facets import CellsJudged
    from waterfall.core.planning.interface.lines import LineJudged
    from waterfall.core.planning.interface.nodes import CreationJudged
    from waterfall.core.planning.interface.paste_shown import PasteMatching, PasteShown
    from waterfall.core.planning.writing import Place, Write, Writer
    from waterfall.core.projects.interface import WorkBreakdownItem
    from waterfall.core.revisions.interface import StructureFacts
    from waterfall.platform.audit import Act

FIELD_NOT_ACCEPTED = "FIELD_NOT_ACCEPTED"
PASTE_TARGET_REMOVED = "PASTE_TARGET_REMOVED"
PASTE_ROW_NOT_SHOWN = "PASTE_ROW_NOT_SHOWN"
# The column that holds the property of the entry a pointer of a refusal designates.
COLUMN_OF: dict[str, NodeColumn] = {
    "label": "label",
    "description": "description",
    "scheduling_mode": "scheduling_mode",
    "duration": "duration",
    "start": "start",
    "finish": "finish",
    "work_package_id": "work_breakdown",
    "order_item_id": "work_breakdown",
}


@dataclass(frozen=True, slots=True)
class PasteBlock:
    """A block pasted: the node and the column it starts from, the cells of its rows.

    ``shown`` what its grid shows; ``removed`` the nodes a differential removes, which its tree
    does not hold and which its read returns in their place; none for any other structure.
    """

    target_node_id: UUID
    target_column: NodeColumn
    rows: tuple[tuple[str, ...], ...]
    shown: PasteShown
    removed: Collection[UUID] = ()


@dataclass(frozen=True, slots=True)
class PasteRefusal:
    """The refusal of a cell of the block, or of its whole row (``column`` none), and its reason."""

    row: int
    column: NodeColumn | None
    code: str
    params: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class PastePlanned:
    """What a paste will write and refuse (``PastePlan``): the plan kept under ``paste_id``.

    ``created`` counts the rows accepted that create a task, counted in ``accepted`` too;
    ``matching`` tells its headers, its columns and what a copy leaves (#5586).
    """

    paste_id: UUID
    accepted: int
    created: int
    rejected: tuple[PasteRefusal, ...]
    matching: PasteMatching


@dataclass(frozen=True, slots=True)
class PasteConfirmation:
    """The confirmation of a plan, at the counter of the structure its sender read."""

    paste_id: UUID
    lock_version: int


@dataclass(frozen=True, slots=True)
class PasteApplied:
    """What a confirmation wrote (``NodesWritten``) and the refusals it repeats or adds."""

    written: NodesWritten
    rejected: tuple[PasteRefusal, ...]


@dataclass(frozen=True, slots=True)
class _Row:
    """A row of the block that writes something: its place in the block, its node, its cells.

    ``creates`` tells that the row falls past the last node, and creates its node, ``node_id``.
    """

    row: int
    node_id: UUID
    cells: tuple[tuple[NodeColumn, str], ...]
    creates: bool = False


@dataclass(frozen=True, slots=True)
class _Outcome:
    """A row judged: what it sends and how the entry of a cell judged it, or why it is refused.

    ``creation`` is the task the row creates, as judged, for a row past the last node; ``cells``
    what the hooks of a line judged of the row, ``placed`` the line it creates and where.
    """

    entry: TaskEntry | None
    judged: tuple[Facet, Attached] | None
    refusals: tuple[PasteRefusal, ...]
    creation: CreationJudged | None = None
    cells: CellsJudged | None = None
    placed: LineJudged | None = None


@dataclass(slots=True)
class _Board:
    """What the rows of a block are judged on, one after the other.

    The ground the rows accepted before leave (``traced``), the elements of the work breakdown by
    label, the structure, act and planning start a task is created at, and the node a row past the
    rows shown is created after: the anchor, the last node of the structure for a line, the last
    task in the order of the plan for a task (``after_task``), then the node the row before
    created; and the node the block is aimed at, whose kind is the kind of what the block
    creates. ``defaults`` are the default calendar and the constants of the units, read once for
    the whole block (#2605); ``columns`` those of the grid the block fills, in its order, which
    orders the refusals; ``language`` the one the cells are read in.
    """

    ground: Ground
    items: Mapping[str, list[WorkBreakdownItem]]
    held: tuple[Place, Act, date]
    after: UUID
    after_task: UUID
    target: UUID
    defaults: Defaults
    columns: tuple[NodeColumn, ...]
    language: str
    lines: dict[UUID, dict[UUID, object]] = field(default_factory=dict[UUID, dict[UUID, object]])


class _NothingToWriteError(Exception):
    """The rows judged again leave none to write; carries the refusals to give."""

    def __init__(self, refusals: list[PasteRefusal]) -> None:
        super().__init__()
        self.refusals = refusals


def _author(writer: Writer) -> UUID:
    """Give the account that pastes: a paste is kept for its account, never for the platform."""
    if writer.act.author is None:
        msg = "a paste is the act of an account"
        raise RuntimeError(msg)
    return writer.act.author


def _entry(sent: dict[str, Any]) -> TaskEntry:
    """Give the entry of a cell that a row sends: what it names, ``sent`` naming it."""
    return TaskEntry(**sent, sent=frozenset(sent))


def _ordered(refusals: Iterable[PasteRefusal], columns: Sequence[NodeColumn]) -> list[PasteRefusal]:
    """Order refusals by the row of the block, then by the column of the block they fall on.

    A whole row first, then a column the block does not fill — the label a row that creates
    requires —, then the columns of the block in its order, that of the grid on the screen.
    """

    def place(refusal: PasteRefusal) -> tuple[int, int, int]:
        column = refusal.column
        if column is None:
            return refusal.row, 0, 0
        if column not in columns:
            return refusal.row, 1, ALL_COLUMNS.index(column)
        return refusal.row, 2, columns.index(column)

    return sorted(refusals, key=place)


def _mapped(row: int, refused: UnprocessableError) -> list[PasteRefusal]:
    """Give the refusals of the entry of a cell as those of the cells that hold them."""
    if not refused.fields:
        return [PasteRefusal(row, None, refused.code, refused.params)]
    return [
        PasteRefusal(row, COLUMN_OF.get(fault.pointer.split("/")[1]), fault.code, fault.params)
        for fault in refused.fields
    ]


def _cells(
    row: _Row, language: str, items: Mapping[str, list[WorkBreakdownItem]]
) -> tuple[dict[str, Any], list[PasteRefusal]]:
    """Read each cell of a row: what the row sends, and the refusals of the cells unread."""
    sent: dict[str, Any] = {}
    refusals: list[PasteRefusal] = []
    for column, text in row.cells:
        read = read_cell(column, text, language, items)
        if isinstance(read, CellFault):
            refusals.append(PasteRefusal(row.row, column, read.code, read.params))
        else:
            sent.update(read)
    return sent, refusals


def _forbidden(row: _Row) -> list[PasteRefusal]:
    """Refuse every cell of a row on a line of a completed task of the main structure (#1767)."""
    named = {"missing_condition": TASK_NOT_COMPLETED}
    return [
        PasteRefusal(row.row, column, STATE_FORBIDS_OPERATION, named) for column, _ in row.cells
    ]


def _line_cells(
    board: _Board, held: tuple[str, UUID | None, UUID], row: _Row
) -> tuple[CellsJudged | None, list[PasteRefusal]]:
    """Judge the cells of a row on a node of another kind than the task, by the hooks of its kind.

    ``held`` is the kind, the node, none if the row creates it, and the task that bears it. A line
    of a completed task refuses every cell; a cell on a column the kind does not bear is refused;
    the others are judged by ``judge_cell``, every refusal at once, on the entries of the lines of
    the same task that the rows before it were accepted with.
    """
    ground = board.ground
    kind, node_id, parent = held
    hooks = facets().get(kind)
    if hooks is None:
        return None, [PasteRefusal(row.row, None, FIELD_NOT_ACCEPTED, {})]
    if ground.is_main and state_of(ground.tree, parent).progress == COMPLETED:
        return None, _forbidden(row)
    borne = COLUMNS_OF[kind]
    refusals = [
        PasteRefusal(row.row, column, FIELD_NOT_ACCEPTED, {})
        for column, _ in row.cells
        if column not in borne
    ]
    given = tuple((column, text) for column, text in row.cells if column in borne)
    bearer = bearing(ground.session, ground.project_id, ground.tree, parent, is_main=ground.is_main)
    earlier = tuple(board.lines.get(parent, {}).items())
    pasted = CellsPasted(
        ground.session, ground.project_id, node_id, bearer, given, board.language, earlier
    )
    judged = hooks.judge_cell(pasted)
    refusals += [
        PasteRefusal(row.row, cast("NodeColumn | None", each.column), each.code, each.params)
        for each in judged.refusals
    ]
    return judged, refusals


def _judged_line(board: _Board, row: _Row) -> _Outcome:
    """Judge a row on a node that is no task: a line of the estimate, by the hooks of its kind."""
    node = board.ground.tree.nodes[row.node_id]
    if node.parent_id is None:
        return _Outcome(None, None, (PasteRefusal(row.row, None, FIELD_NOT_ACCEPTED, {}),))
    judged, refusals = _line_cells(board, (node.kind, row.node_id, node.parent_id), row)
    refusals = _ordered(refusals, board.columns)
    if not refusals and judged is not None:
        board.lines.setdefault(node.parent_id, {})[row.node_id] = judged.entry
    return _Outcome(None, None, tuple(refusals), cells=None if refusals else judged)


def _copied(node: Node, **changes: object) -> Node:
    """Give a copy of a node, never added to the session, with columns changed."""
    held = {attr.key: getattr(node, attr.key) for attr in inspect(Node).column_attrs}
    return Node(**held | changes)


def _traced_line(ground: Ground, held: tuple[Place, Act, date], judged: LineJudged) -> Ground:
    """Give a traced ground that holds a line ``judge_line_creation`` judged, nothing written.

    The lines its rank moves down are copies, so that the ground it comes from is left as it was.
    """
    nodes = dict(ground.tree.nodes)
    for each in judged.shifted:
        nodes[each] = _copied(nodes[each], rank=nodes[each].rank + 1)
    nodes[judged.node_id] = new_line_node(held[0], held[1], judged)
    tree = ground.tree.with_nodes(nodes, ground.tree.tasks)
    return Ground(ground.session, ground.project_id, tree, ground.is_main)


def _last_task(tree: Tree) -> UUID:
    """Give the last task in the order of the plan, the anchor of a task created past the rows.

    Not the last node, which may be an estimate line: a task created after it would be a subtask of
    the last task (#5634). The structure of a block aimed at a task has one; a block aimed at a
    line, which creates no task, never reads it, so the last node stands for it.
    """
    return next((each for each in reversed(tree.order) if each in tree.tasks), tree.order[-1])


def _creating_line(board: _Board, row: _Row, kind: str) -> _Outcome:
    """Judge a row past the last node that creates a line, or a node of another kind than the task.

    A sibling of the anchor, ranked after it (``judge_line_creation``): under the task that bears
    the anchor, which is no task if the anchor stands at the root (``UNKNOWN_TASK``). Its label is
    required (``VALIDATION_FAILED`` on ``label``); its cells are judged by the hooks of its kind,
    every refusal at once. A row refused creates nothing; accepted, its line is traced on the
    board, the next created after.
    """
    tree = board.ground.tree
    creation = NodeCreation(
        parent_id=tree.nodes[board.after].parent_id,
        after_node_id=board.after,
        after_given=True,
        kind=kind,
    )
    refusals: list[PasteRefusal] = []
    judged: CellsJudged | None = None
    placed: LineJudged | None = None
    try:
        placed = judge_line_creation(tree, creation, row.node_id)
    except UnprocessableError as refused:
        refusals += _mapped(row.row, refused)
    if placed is not None:
        judged, refusals = _line_cells(board, (kind, None, placed.parent_id), row)
    if all(column != "label" for column, _ in row.cells):
        refusals.append(PasteRefusal(row.row, "label", VALIDATION_FAILED, {}))
    if refusals or placed is None:
        return _Outcome(None, None, tuple(_ordered(refusals, board.columns)))
    board.ground, board.after = _traced_line(board.ground, board.held, placed), row.node_id
    if judged is not None:
        board.lines.setdefault(placed.parent_id, {})[row.node_id] = judged.entry
    return _Outcome(None, None, (), cells=judged, placed=placed)


def _judged(board: _Board, row: _Row) -> _Outcome:
    """Judge a row of the block on its node: each cell read, then what they send by the entry.

    The refusals of every cell are named at once. A node that is no task is judged by the hooks of
    its kind (``_judged_line``).
    """
    ground = board.ground
    task = ground.tree.tasks.get(row.node_id)
    if task is None:
        return _judged_line(board, row)
    sent, refusals = _cells(row, board.language, board.items)
    entry = _entry(sent) if sent else None
    judged = None
    if entry is not None:
        try:
            judged = judge_cell(ground, row.node_id, entry, board.defaults)
        except UnprocessableError as refused:
            refusals += _mapped(row.row, refused)
    refusals = _ordered(refusals, board.columns)
    return _Outcome(entry, None if refusals else judged, tuple(refusals))


def _creating(board: _Board, row: _Row) -> _Outcome:
    """Judge a row past the last node: the task it creates, then its cells on that task.

    The task is judged by the function of ``createNode`` with the label of the row, required, and
    the values of a creation (WF-DEV-0050); the other cells, then, as those of a task written. A
    row refused creates nothing; accepted, its task is traced on the board, the next created after.
    A row creates a node of the kind of the node the block is aimed at: another kind than the task
    is judged by the hooks of its kind (``_creating_line``).
    """
    kind = board.ground.tree.nodes[board.target].kind
    if kind != TASK:
        return _creating_line(board, row, kind)
    sent, refusals = _cells(row, board.language, board.items)
    label = sent.pop("label", None)
    if label is None:
        if all(each.column != "label" for each in refusals):
            refusals.append(PasteRefusal(row.row, "label", VALIDATION_FAILED, {}))
        return _Outcome(None, None, tuple(_ordered(refusals, board.columns)))
    parent = board.ground.tree.nodes[board.after_task].parent_id
    creation = NodeCreation(
        parent_id=parent,
        after_node_id=board.after_task,
        after_given=True,
        task=TaskEntry(label=label),
    )
    try:
        created = judge_creation(board.ground, creation, row.node_id, board.defaults)
    except UnprocessableError as refused:
        refusals += _mapped(row.row, refused)
        return _Outcome(None, None, tuple(_ordered(refusals, board.columns)))
    ground = traced_creation(board.ground, board.held, created)
    entry = _entry(sent) if sent else None
    judged = None
    if entry is not None:
        try:
            judged = judge_cell(ground, row.node_id, entry, board.defaults, created=True)
        except UnprocessableError as refused:
            refusals += _mapped(row.row, refused)
    if refusals:
        return _Outcome(entry, None, tuple(_ordered(refusals, board.columns)))
    if entry is not None and judged is not None:
        apply_cell(ground.tree.tasks[row.node_id], entry, judged)
    board.ground, board.after, board.after_task = ground, row.node_id, row.node_id
    return _Outcome(entry, judged, (), created)


def _settled(board: _Board, row: _Row) -> _Outcome:
    """Judge a row on the board, and trace it there if accepted, for the rows after it.

    The ground is a copy of the tree (``traced``): the preview and the confirmation judge each row
    on what the rows accepted before it leave, so that the one never promises what the other
    refuses (WF-IHM-0050).
    """
    if row.creates:
        return _creating(board, row)
    outcome = _judged(board, row)
    if outcome.entry is not None and outcome.judged is not None:
        apply_cell(board.ground.tree.tasks[row.node_id], outcome.entry, outcome.judged)
    return outcome


def _encoded(
    rows: list[_Row], rejected: list[PasteRefusal], grid: dict[str, JsonValue]
) -> JsonValue:
    """Give the rows accepted, the refusals and what the grid showed as the plan keeps them."""
    return {
        **grid,
        "rows": [
            {
                "row": each.row,
                "node_id": str(each.node_id),
                "cells": [[column, text] for column, text in each.cells],
                "creates": each.creates,
            }
            for each in rows
        ],
        "rejected": [
            {"row": each.row, "column": each.column, "code": each.code, "params": dict(each.params)}
            for each in rejected
        ],
    }


def _decoded(kept: JsonValue) -> tuple[list[_Row], list[PasteRefusal]]:
    """Give back the accepted rows and the refusals of a plan kept."""
    held = cast("dict[str, list[dict[str, Any]]]", kept)
    rows = [
        _Row(
            each["row"],
            UUID(each["node_id"]),
            tuple((cast("NodeColumn", column), text) for column, text in each["cells"]),
            creates=bool(each.get("creates", False)),
        )
        for each in held["rows"]
    ]
    rejected = [
        PasteRefusal(each["row"], each["column"], each["code"], each["params"])
        for each in held["rejected"]
    ]
    return rows, rejected


def _shown_rows(tree: Tree, block: PasteBlock) -> list[UUID]:
    """Give the nodes the rows of a block write, in their order: the rows shown from the active one.

    The active row first, whether the grid names it so or not; a node a differential removes,
    shown read-only, is skipped without refusal, the next row shown taking its place (#1278), and so
    is a node of a kind the grid does not show, a line of the estimate under ``planning`` (#3339);
    a node named twice is written once. A node the structure does not hold is unknown (404): the
    grid read another structure, or an older one.
    """
    rows = [block.target_node_id]
    for each in block.shown.rows:
        if each in rows or each in block.removed:
            continue
        if each not in tree.nodes:
            raise NotFoundError(NOT_FOUND)
        if block.shown.grid == "planning" and tree.nodes[each].kind != TASK:
            continue
        rows.append(each)
    return rows


def _placed(
    block: PasteBlock, matching: PasteMatching, shown: list[UUID]
) -> tuple[list[_Row], list[PasteRefusal]]:
    """Give the rows of a block that write something, each on its node, and those refused at once.

    A row writes the row shown at the same distance from the active row; past the rows shown, it
    creates a node at the end of the structure, under the identifier the plan keeps for it, unless
    the reading is partial: refused then, alone (``PASTE_ROW_NOT_SHOWN``). A row without any cell
    to write is none of them.
    """
    rows: list[_Row] = []
    refused: list[PasteRefusal] = []
    for index, cells in enumerate(block.rows):
        given = filled(matching, cells)
        if not given:
            continue
        if index < len(shown):
            rows.append(_Row(index, shown[index], given))
        elif block.shown.partial:
            refused.append(PasteRefusal(index, None, PASTE_ROW_NOT_SHOWN, {}))
        else:
            rows.append(_Row(index, new_id(), given, creates=True))
    return rows, refused


def _task_columns(tree: Tree, target: UUID, row: _Row) -> set[str]:
    """Give the columns of a task's own that a row writes (#2775).

    A row on a task writes its columns, whichever they are; a row that creates a task, its label
    alone being a creation the three grids make alike (#2601), writes them with any other cell.
    """
    columns = {column for column, _ in row.cells}
    kept: set[str] = set()
    if row.creates and tree.nodes[target].kind == TASK:
        kept = columns - {"label"}
    elif not row.creates:
        kept = own_columns(columns, is_task=row.node_id in tree.tasks)
    return kept


def _refuse_task_columns(
    tree: Tree, target: UUID, rows: Iterable[_Row], permissions: Collection[str]
) -> None:
    """Refuse a block that writes the columns of a task to whoever may not write them.

    The planning's for the columns of a task's own, the remaining to commit's for those of its
    execution (#2805); whoever holds both writes both, a block that mixes them asks for both.

    The ``REMAINING_WRITE`` branch is defensive: the paste refuses the progress cell by cell and
    sets aside the days of execution, so no plan kept holds one of the three columns and the
    replay at the confirmation never asks for it. It stays so that the day the paste writes them,
    the permission is already asked on both paths; no test carries it, a plan holding such a cell
    being buildable only by hand in the database.
    """
    written: set[str] = set()
    for each in rows:
        written |= _task_columns(tree, target, each)
    refuse_written(written, permissions)


def preview_paste(
    session: Session,
    place: Place,
    block: PasteBlock,
    writer: Writer,
    permissions: Collection[str],
) -> PastePlanned:
    """Judge a block of cells, and keep its plan (``previewPaste``).

    Refused first in inserting or with rows copied (422 ``FIELD_NOT_ACCEPTED`` on ``/mode``,
    ``/source``), then if the structure, the target node or a row shown is unknown (404), the
    column is none of the node's or of the columns shown (422 ``FIELD_NOT_ACCEPTED`` on
    ``/target_column``), or the block is wider than the columns shown from the targeted one (422
    ``PASTE_TOO_WIDE``, ``max_columns``); nothing is kept then. The plan keeps what the grid showed
    and the columns the block fills (``told``). The counter of the structure is read before its
    tree: a write between the two makes the plan stale, never the counter newer than the tree it
    judged. Each row is judged on the tree the rows accepted before it leave — written on a copy,
    never in the session —, as the confirmation judges it; a row past the rows shown creates a node
    at the end of the structure, or is refused under a partial reading (``_placed``). A block that
    writes the columns of a task is refused first to whoever does not hold ``permissions``
    ``planning.write`` — ``remaining.write`` for the columns of its execution (403, #2775, #2805).

    A block aimed at a node ``block.removed`` names, one a differential removes and returns in its
    place, is refused whole (``PASTE_TARGET_REMOVED``, one
    refusal, row 0, no row judged), its plan kept all the same — confirmed, it writes nothing and
    states the refusal again — and the anchor is not carried over to the next node (#1361). A block
    that covers one without being aimed at it never writes it: the row shown after it takes its
    place (#1278).
    """
    refuse_unserved(block.shown)
    facts = facts_of(session, place, lock=False)
    if block.target_node_id in block.removed:
        return _refused_whole(session, place, block, facts, (writer, permissions))
    tree = read_tree(session, place.project_id, place.structure_id)
    if block.target_node_id not in tree.nodes:
        raise NotFoundError(NOT_FOUND)
    borne = COLUMNS_OF.get(tree.nodes[block.target_node_id].kind, ())
    matching = matched(block.shown, block.target_column, borne, block.rows)
    given_rows, beyond = _placed(block, matching, _shown_rows(tree, block))
    _refuse_task_columns(tree, block.target_node_id, given_rows, permissions)
    board = _Board(
        traced(Ground(session, place.project_id, tree, facts.is_main)),
        items_by_label(session, place.project_id),
        (place, writer.act, facts.planning_start_on),
        after=tree.order[-1],
        after_task=_last_task(tree),
        target=block.target_node_id,
        defaults=read_defaults(session),
        columns=tuple(each.column for each in matching.columns if each.column is not None),
        language=block.shown.language,
    )
    accepted: list[_Row] = []
    rejected: list[PasteRefusal] = []
    for row in given_rows:
        outcome = _settled(board, row)
        if outcome.refusals:
            rejected += outcome.refusals
        else:
            accepted.append(row)
    rejected += beyond
    plan = PlanToKeep(
        project_id=place.project_id,
        revision_id=facts.revision_id,
        structure_id=place.structure_id,
        user_account_id=_author(writer),
        target_node_id=block.target_node_id,
        target_column=block.target_column,
        rows=_encoded(accepted, rejected, told(block.shown, matching)),
        structure_lock_version=facts.lock_version,
    )
    kept = keep_plan(session, plan, writer.act.at)
    created = sum(each.creates for each in accepted)
    return PastePlanned(kept.plan_id, len(accepted), created, tuple(rejected), matching)


def _refused_whole(
    session: Session,
    place: Place,
    block: PasteBlock,
    facts: StructureFacts,
    asking: tuple[Writer, Collection[str]],
) -> PastePlanned:
    """Keep the plan of a block aimed at a removed node, refused whole, and give it (#1361).

    ``facts`` are those ``preview_paste`` read; ``asking`` is who writes and their permissions.

    The request is judged first, as for any node (#4016): the node, as the main structure holds
    it (404), the column and the width (422), the permission of a task's columns (403, by the
    columns ``own_columns`` gives, as a block on any task); no plan. A line asks for no
    permission here, nor at an ordinary paste: whoever may write a grid pastes on it (#2601).
    """
    writer, permissions = asking
    kind = session.scalar(
        select(Node.kind).where(
            Node.project_id == place.project_id, Node.id == block.target_node_id
        )
    )
    if kind is None:
        raise NotFoundError(NOT_FOUND)
    matching = matched(block.shown, block.target_column, COLUMNS_OF.get(kind, ()), block.rows)
    written: set[str] = set()
    for cells in block.rows:
        given = {column for column, _ in filled(matching, cells)}
        written |= own_columns(given, is_task=kind == TASK)
    refuse_written(written, permissions)
    refusal = PasteRefusal(0, block.target_column, PASTE_TARGET_REMOVED, {})
    plan = PlanToKeep(
        project_id=place.project_id,
        revision_id=facts.revision_id,
        structure_id=place.structure_id,
        user_account_id=_author(writer),
        target_node_id=block.target_node_id,
        target_column=block.target_column,
        rows=_encoded([], [refusal], told(block.shown, matching)),
        structure_lock_version=facts.lock_version,
    )
    kept = keep_plan(session, plan, writer.act.at)
    return PastePlanned(kept.plan_id, 0, 0, (refusal,), matching)


def _stale(current: int, kept: KeptPlan, confirmation: PasteConfirmation) -> None:
    """Refuse a plan judged on another version of the structure, or confirmed at another (412)."""
    if current != kept.plan.structure_lock_version or current != confirmation.lock_version:
        raise PreconditionFailedError(STALE_LOCK_VERSION, {"expected_lock_version": current})


def _rejudged(
    board: _Board, rows: list[_Row], refused: list[PasteRefusal]
) -> list[tuple[_Row, _Outcome]]:
    """Judge the rows of a plan again, each on the rows accepted before it; add what is refused.

    Nothing is written: the rows are traced on the board, a copy of the tree.
    """
    accepted: list[tuple[_Row, _Outcome]] = []
    for each in rows:
        outcome = _settled(board, each)
        if outcome.refusals:
            refused += outcome.refusals
        else:
            accepted.append((each, outcome))
    return accepted


def _some(written: list[tuple[_Row, _Outcome]], refused: list[PasteRefusal]) -> None:
    """Stop the write of a paste whose rows, judged again, leave none to write."""
    if not written:
        raise _NothingToWriteError(refused)


def _touched(judged: list[tuple[_Row, _Outcome]]) -> tuple[UUID, ...]:
    """Give the nodes a paste touches: those of its rows, and what each creation moves."""
    return tuple(
        dict.fromkeys(node_id for each, outcome in judged for node_id in _moved(each, outcome))
    )


def _moved(row: _Row, outcome: _Outcome) -> tuple[UUID, ...]:
    """Give the nodes a row touches: its own, and what the creation it makes moves."""
    if outcome.creation is not None:
        return outcome.creation.touched
    if outcome.placed is not None:
        return outcome.placed.touched
    return (row.node_id,)


def _written_line(write: Write, row: _Row, outcome: _Outcome) -> None:
    """Write a row judged again on a line: the line it creates, or its cells on the line."""
    cells = outcome.cells
    if cells is None:
        msg = "a row accepted for a line is judged by the hooks of its kind"
        raise RuntimeError(msg)
    if outcome.placed is not None:
        write_line_node(write, outcome.placed, cells.entry)
        return
    session, place, act = write.session, write.place, write.writer.act
    node = write.tree.nodes[row.node_id]
    if node.parent_id is None:
        msg = "a line has a task that bears it"
        raise RuntimeError(msg)
    is_main = write.facts.is_main
    bearer = bearing(session, place.project_id, write.tree, node.parent_id, is_main=is_main)
    change = FacetWrite(session, place.project_id, place.revision_id, row.node_id, bearer, act)
    facets()[node.kind].write_cell(change, cells.entry)
    stamp(node, act)


def _written(write: Write, ground: Ground, row: _Row, outcome: _Outcome) -> None:
    """Write a row judged again: its cells on its node, or the task it creates, then its cells."""
    entry, judged = outcome.entry, outcome.judged
    if outcome.cells is not None:
        _written_line(write, row, outcome)
    elif outcome.creation is not None:
        task = write_creation(write, outcome.creation)
        if entry is not None and judged is not None:
            apply_cell(task, entry, judged)
    elif entry is not None and judged is not None:
        write_cell(ground, row.node_id, entry, judged, write.writer.act)


def _bearer_of(write: Write, row: _Row, outcome: _Outcome) -> UUID | None:
    """Give the task that bears the line a row writes or creates; none for a row of a task."""
    if outcome.placed is not None:
        return outcome.placed.parent_id
    if outcome.cells is not None:
        return write.tree.nodes[row.node_id].parent_id
    return None


def _blamed(write: Write, judged: list[tuple[_Row, _Outcome]]) -> dict[UUID, Named]:
    """Name, by task, the tasks a paste beyond the horizon is refused for, each by its first row.

    A task is named by its node, its label and the row of the block that writes it (#3624), the
    node null for a task created; a row of a line names the task that bears it. The engine finds
    the task that carries the structure beyond the horizon: the refusal names that one, a task of
    the paste (#2606), or, as the tree has it, the one the paste moves that is none of its rows, a
    successor it pushes (WF-PLA-0150-A).
    """
    every: dict[UUID, Named] = {}
    for row, outcome in judged:
        bearer = _bearer_of(write, row, outcome)
        if bearer is not None:
            key, name = bearer, Named(bearer, write.tree.tasks[bearer].label, row.row)
        elif outcome.creation is not None:
            task = outcome.creation.creation.task
            label = "" if task is None else task.label or ""
            key, name = row.node_id, Named(None, label, row.row)
        else:
            label = write.tree.tasks[row.node_id].label
            key, name = row.node_id, Named(row.node_id, label, row.row)
        every.setdefault(key, name)
    return every


def apply_paste(
    session: Session,
    place: Place,
    confirmation: PasteConfirmation,
    writer: Writer,
    permissions: Collection[str],
) -> PasteApplied:
    """Apply the plan of a paste, and give the nodes written (``applyPaste``).

    Judged as a write of the tree: the revision (409), the plan (404 if unknown, of another
    structure or account, abandoned, past its hour, or kept before it said what its grid showed,
    #5614), the counter of the structure, the one sent
    and the one the plan was judged on (412), its rows judged again under the lock — a row refused
    now is added to the refusals of the preview, and not written —, the others written, the nodes
    of the rows past the rows shown created, in one operation, redated once, and one entry of the
    history, ``paste``, which names them all and holds none of those created before it. Without
    any row to write, nothing is written: no entry, the counter as it was. A plan that writes the
    columns of a task is refused, under the lock, to whoever no longer holds ``planning.write``
    among ``permissions`` — ``remaining.write`` for the columns of its execution — (403, #2775,
    #2805); nothing is written then. A line the paste prices past its column is refused without a
    field: the request carries the plan, not the cells (422, ``docs/api/DECISIONS.md``, #3401).
    """
    facts = facts_of(session, place, lock=False)
    judge_revision(session, place.project_id, place.revision_id)
    kept = read_plan(
        session, confirmation.paste_id, place.structure_id, _author(writer), writer.act.at
    )
    if kept is None:
        raise NotFoundError(NOT_FOUND)
    refuse_untold(kept.plan.rows)
    rows, refused = _decoded(kept.plan.rows)
    columns = kept_columns(kept.plan.rows)
    _stale(facts.lock_version, kept, confirmation)
    result: NodesWritten | None = None
    try:
        with writing(session, place, writer, ("paste", ())) as write:
            _stale(write.facts.lock_version, kept, confirmation)
            _refuse_task_columns(write.tree, kept.plan.target_node_id, rows, permissions)
            ground = Ground(session, place.project_id, write.tree, write.facts.is_main)
            held = (place, writer.act, write.facts.planning_start_on)
            items = items_by_label(session, place.project_id)
            defaults = read_defaults(session)
            board = _Board(
                traced(ground),
                items,
                held,
                after=write.tree.order[-1],
                after_task=_last_task(write.tree),
                target=kept.plan.target_node_id,
                defaults=defaults,
                columns=columns,
                language=kept_language(kept.plan.rows),
            )
            judged = _rejudged(board, rows, refused)
            _some(judged, refused)
            node_ids = tuple(each.node_id for each, _ in judged)
            touched = _touched(judged)
            write.name(node_ids)
            write.before(touched)
            for each, outcome in judged:
                _written(write, ground, each, outcome)
            bearers = tuple(
                dict.fromkeys(
                    bearer
                    for each, outcome in judged
                    if (bearer := _bearer_of(write, each, outcome)) is not None
                )
            )
            redated = write.redate(None, None, bearers, among=_blamed(write, judged))
            write.after(touched)
            result = redated.written(list(node_ids))
    except _NothingToWriteError as nothing:
        refused = nothing.refusals
    if result is None:
        count = len(read_tree(session, place.project_id, place.structure_id).tasks)
        result = NodesWritten((), (), (), count, facts.lock_version)
    drop_plan(session, kept.plan_id)
    return PasteApplied(result, tuple(_ordered(refused, columns)))
