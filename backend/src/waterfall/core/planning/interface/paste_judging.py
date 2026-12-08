# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The types of the paste of a block of cells, and the judgment of each of its rows.

Cut out of ``paste`` (US-3990/L1b) so that it keeps its margin under the limit of a file: the block,
its refusals, its plan and what the rows are judged on (``Board``), then each row judged
against the ground the rows before leave, by the very functions of the entry of a cell. ``paste``
re-exports what the interface names; another module imports from the interface, never from here.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from sqlalchemy import inspect

from waterfall.core.planning.carrying import (
    STATE_FORBIDS_OPERATION,
    TASK_NOT_COMPLETED,
    bearing,
)
from waterfall.core.planning.interface.facets import CellsPasted, facets
from waterfall.core.planning.interface.lines import judge_line_creation, new_line_node
from waterfall.core.planning.interface.nodes import (
    Defaults,
    Ground,
    NodeCreation,
    TaskEntry,
    apply_cell,
    judge_cell,
    judge_creation,
    traced_creation,
)
from waterfall.core.planning.interface.open_lines import held_open
from waterfall.core.planning.interface.paste_shown import (
    REMAINING_GRID,
    PasteRefusal,
)
from waterfall.core.planning.interface.progress import (
    COMPLETION_DATE_REQUIRED,
    LINE_NOT_PROVISION,
    completes_at_nought,
)
from waterfall.core.planning.paste_cells import (
    DATES,
    CellFault,
    dates_ignored,
    read_cell,
    without_unchanged,
)
from waterfall.core.planning.paste_columns import (
    ALL_COLUMNS,
    COLUMNS_OF,
)
from waterfall.core.planning.paste_writing import (
    PastedRow,
    RowJudged,
)
from waterfall.core.planning.tables import Node
from waterfall.core.planning.tree import TASK, Tree
from waterfall.core.planning.views import COMPLETED, state_of
from waterfall.platform.errors import (
    VALIDATION_FAILED,
    UnprocessableError,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from datetime import date

    from waterfall.core.history.interface import NodeColumn
    from waterfall.core.planning.interface.facets import CellsJudged
    from waterfall.core.planning.interface.lines import LineJudged
    from waterfall.core.planning.interface.paste_shown import PasteShown
    from waterfall.core.planning.writing import Place
    from waterfall.core.projects.interface import WorkBreakdownItem
    from waterfall.platform.audit import Act

FIELD_NOT_ACCEPTED = "FIELD_NOT_ACCEPTED"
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


@dataclass(slots=True)
class Board:
    """What the rows of a block are judged on, one after the other.

    The ground the rows accepted before leave (``traced``), the elements of the work breakdown by
    label, the structure, act and planning start a task is created at, and where a row that creates
    places its node (``Anchor``), moved to the node the row before created. ``defaults`` are the
    default calendar and the constants of the units, read once for the whole block (#2605);
    ``columns`` those of the grid the block fills, in its order, which orders the refusals;
    ``language`` the one the cells are read in; ``aliases`` the column each name a cell of an
    export is handed under stands for (``paste_matching.aliases``); ``lines`` the entries of the
    lines accepted, under each task; ``cache`` what the hooks of the kinds read once for the block
    (``CellsPasted.cache``). ``grid`` the grid that pastes; ``lacking``, in the grid of the
    remaining to commit, the condition of the phase of the project its entry lacks, none when it
    lacks none (``remaining_phase``, US-4010); ``remains``, there, whether each line the rows
    accepted re-estimate keeps a remaining to commit once written (``CellsJudged.keeps_open``).
    """

    ground: Ground
    items: Mapping[str, list[WorkBreakdownItem]]
    held: tuple[Place, Act, date]
    anchor: Anchor
    defaults: Defaults
    columns: tuple[NodeColumn, ...]
    language: str
    aliases: Mapping[str, NodeColumn]
    lines: dict[UUID, dict[UUID, object]] = field(default_factory=dict[UUID, dict[UUID, object]])
    cache: dict[str, object] = field(default_factory=dict[str, object])
    grid: str = field(kw_only=True)
    lacking: str | None = None
    remains: dict[UUID, bool] = field(default_factory=dict[UUID, bool])


@dataclass(slots=True)
class Anchor:
    """Where the rows of a block that create place their nodes, and of which kind.

    ``kind`` the kind created; ``under`` the task a line created is under, ``after`` the line it
    follows, none for the end of the lines of ``under``; ``after_task`` the task a task created
    follows, under the same parent; ``inserting`` that the block inserts, every row creating.
    """

    kind: str
    under: UUID | None
    after: UUID | None
    after_task: UUID
    inserting: bool = False


def _entry(sent: dict[str, Any]) -> TaskEntry:
    """Give the entry of a cell that a row sends: what it names, ``sent`` naming it."""
    return TaskEntry(**sent, sent=frozenset(sent))


def ordered(refusals: Iterable[PasteRefusal], columns: Sequence[NodeColumn]) -> list[PasteRefusal]:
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


def _cells(board: Board, row: PastedRow) -> tuple[dict[str, Any], list[PasteRefusal]]:
    """Read each cell of a row on a task: what the row sends, and the refusals of the cells unread.

    A cell of an export handed under another name than its column is refused by that column.
    """
    sent: dict[str, Any] = {}
    refusals: list[PasteRefusal] = []
    for column, text in row.cells:
        read = read_cell(column, text, board.language, board.items)
        if isinstance(read, CellFault):
            named = board.aliases.get(column, column)
            refusals.append(PasteRefusal(row.row, named, read.code, read.params))
        else:
            sent.update(read)
    return sent, refusals


def _forbidden(
    row: PastedRow, columns: Mapping[str, NodeColumn], missing: str = TASK_NOT_COMPLETED
) -> list[PasteRefusal]:
    """Refuse every cell of a row on a line whose entry lacks a condition, ``missing`` named.

    A line of a completed task of the main structure (#1767); in the grid of the remaining to
    commit, a line of provision, or a line of a project whose phase the entry lacks (US-4010). Each
    by its column, that of the grid for a cell of an export handed under another name.
    """
    named = {"missing_condition": missing}
    return [
        PasteRefusal(row.row, columns.get(column, column), STATE_FORBIDS_OPERATION, named)
        for column, _ in row.cells
    ]


def _completing(board: Board, line: tuple[UUID, UUID], row: PastedRow) -> list[PasteRefusal]:
    """Refuse every cell of a row whose re-estimate would complete the task of its line (US-4010).

    ``line`` the line and its task. A paste never completes a task (EP-31, US-4010, out of scope):
    a row that would leave none of its lines a remaining to commit, a task ``setLineRemaining``
    would then complete (``completes_at_nought``), is refused as that entry is without a date
    (``COMPLETION_DATE_REQUIRED``, the task named), and is not written. The other lines are read as
    the rows accepted before it leave them (``Board.remains``), the others as the estimate holds
    them (``held_open``); a line a row of the block creates keeps the task open for none.
    """
    node_id, task_id = line
    ground = board.ground
    if not completes_at_nought(ground.tree, task_id):
        return []
    others = [each for each in ground.tree.lines(task_id) if each != node_id]
    if any(board.remains.get(each, False) for each in others):
        return []
    unpasted = [each for each in others if each not in board.remains]
    if held_open(ground.session, ground.project_id, {task_id: unpasted}):
        return []
    named = {"task_node_id": str(task_id)}
    return [
        PasteRefusal(row.row, board.aliases.get(column, column), COMPLETION_DATE_REQUIRED, named)
        for column, _ in row.cells
    ]


def _line_cells(
    board: Board, held: tuple[str, UUID | None, UUID], row: PastedRow
) -> tuple[CellsJudged | None, list[PasteRefusal]]:
    """Judge the cells of a row on a node of another kind than the task, by the hooks of its kind.

    ``held`` is the kind, the node, none if the row creates it, and the task that bears it. A line
    of a completed task refuses every cell. A cell on a column the kind does not bear is refused;
    the others are judged by ``judge_cell``, every refusal at once, on the entries of the lines of
    the same task that the rows before it were accepted with. In the grid of the remaining to
    commit, a row that re-estimates a line is refused, every cell, as ``setLineRemaining`` would
    refuse it, in its order: a line of provision (``line_not_provision``), then a project whose
    phase the entry lacks (``Board.lacking``) — unless the hook finds nothing to write, every cell
    saying what the line holds —, then a re-estimate that would complete its task
    (``_completing``); a line the row creates is not re-estimated, but created as its « Insérer une
    ligne » creates it (US-4010).
    """
    ground = board.ground
    kind, node_id, parent = held
    hooks = facets().get(kind)
    if hooks is None:
        return None, [PasteRefusal(row.row, None, FIELD_NOT_ACCEPTED, {})]
    if ground.is_main and state_of(ground.tree, parent).progress == COMPLETED:
        return None, _forbidden(row, board.aliases)
    missing = None
    if board.grid == REMAINING_GRID and node_id is not None:
        missing = LINE_NOT_PROVISION if node_id in ground.tree.provisions else board.lacking
    borne = (*COLUMNS_OF[kind], *board.aliases)
    refusals = [
        PasteRefusal(row.row, column, FIELD_NOT_ACCEPTED, {})
        for column, _ in row.cells
        if column not in borne
    ]
    given = tuple((column, text) for column, text in row.cells if column in borne)
    bearer = bearing(ground.session, ground.project_id, ground.tree, parent, is_main=ground.is_main)
    earlier = tuple(board.lines.get(parent, {}).items())
    pasted = CellsPasted(
        ground.session,
        ground.project_id,
        node_id,
        bearer,
        given,
        board.language,
        earlier,
        board.cache,
        grid=board.grid,
    )
    judged = hooks.judge_cell(pasted)
    if missing is not None and (judged.refusals or judged.entry is not None):
        return None, _forbidden(row, board.aliases, missing)
    refusals += [
        PasteRefusal(row.row, cast("NodeColumn | None", each.column), each.code, each.params)
        for each in judged.refusals
    ]
    if not refusals and node_id is not None and judged.keeps_open is False:
        completing = _completing(board, (node_id, parent), row)
        if completing:
            return None, completing
    return judged, refusals


def _judged_line(board: Board, row: PastedRow) -> RowJudged:
    """Judge a row on a node that is no task: a line of the estimate, by the hooks of its kind."""
    node = board.ground.tree.nodes[row.node_id]
    if node.parent_id is None:
        return RowJudged(None, None, (PasteRefusal(row.row, None, FIELD_NOT_ACCEPTED, {}),))
    judged, refusals = _line_cells(board, (node.kind, row.node_id, node.parent_id), row)
    refusals = ordered(refusals, board.columns)
    if refusals or judged is None or judged.entry is None:
        # Refused, or nothing to write: every cell says what the line holds (US-4010, #5818).
        return RowJudged(None, None, tuple(refusals))
    board.lines.setdefault(node.parent_id, {})[row.node_id] = judged.entry
    if judged.keeps_open is not None:
        board.remains[row.node_id] = judged.keeps_open
    return RowJudged(None, None, (), cells=judged)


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


def last_task(tree: Tree) -> UUID:
    """Give the last task in the order of the plan, the anchor of a task created past the rows.

    Not the last node, which may be an estimate line: a task created after it would be a subtask of
    the last task (#5634). The structure of a block aimed at a task has one; a block aimed at a
    line, which creates no task, never reads it, so the last node stands for it.
    """
    return next((each for each in reversed(tree.order) if each in tree.tasks), tree.order[-1])


def _creating_line(board: Board, row: PastedRow, kind: str) -> RowJudged:
    """Judge a row that creates a line, or a node of another kind than the task.

    Placed by the anchor (``judge_line_creation``): under its task, after its line, or after the
    last line of the task if none — which is no task if the anchor stands at the root
    (``UNKNOWN_TASK``). In replacing, its label is required (``VALIDATION_FAILED`` on ``label``); in
    inserting, a line without one takes the label ``createNode`` composes, of its task and its role
    (WF-DEV-0020) — what the import gives an empty « Désignation » (annex B). Its cells are judged
    by the hooks of its kind, every refusal at once. A row refused creates nothing; accepted, its
    line is traced on the board, the next created after.
    """
    tree, anchor = board.ground.tree, board.anchor
    creation = NodeCreation(
        parent_id=anchor.under,
        after_node_id=anchor.after,
        after_given=anchor.after is not None,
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
    if not anchor.inserting and all(column != "label" for column, _ in row.cells):
        refusals.append(PasteRefusal(row.row, "label", VALIDATION_FAILED, {}))
    if refusals or placed is None:
        return RowJudged(None, None, tuple(ordered(refusals, board.columns)))
    board.ground, anchor.after = _traced_line(board.ground, board.held, placed), row.node_id
    if judged is not None:
        board.lines.setdefault(placed.parent_id, {})[row.node_id] = judged.entry
    return RowJudged(None, None, (), cells=judged, placed=placed)


def _judged(board: Board, row: PastedRow) -> RowJudged:
    """Judge a row of the block on its node: each cell read, then what they send by the entry.

    The refusals of every cell are named at once. A node that is no task is judged by the hooks of
    its kind (``_judged_line``).
    """
    ground = board.ground
    task = ground.tree.tasks.get(row.node_id)
    if task is None:
        return _judged_line(board, row)
    sent, refusals = _cells(board, row)
    sent = without_unchanged(ground.tree, row.node_id, sent)
    entry = _entry(sent) if sent else None
    judged = None
    if entry is not None:
        try:
            judged = judge_cell(ground, row.node_id, entry, board.defaults)
        except UnprocessableError as refused:
            refusals += _mapped(row.row, refused)
    refusals = ordered(refusals, board.columns)
    return RowJudged(entry, None if refusals else judged, tuple(refusals))


def _creating(board: Board, row: PastedRow) -> RowJudged:
    """Judge a row that creates a node: the task it creates, then its cells on that task.

    The task is judged by the function of ``createNode`` with the label of the row, required, and
    the values of a creation (WF-DEV-0050); the other cells, then, as those of a task written. A
    row refused creates nothing; accepted, its task is traced on the board, the next created after.
    A row creates a node of the kind of its anchor: another kind than the task is judged by the
    hooks of its kind (``_creating_line``).
    """
    kind = board.anchor.kind
    if kind != TASK:
        return _creating_line(board, row, kind)
    sent, refusals = _cells(board, row)
    ignored = board.anchor.inserting and dates_ignored(sent, row.cells)
    if ignored:
        sent = {column: read for column, read in sent.items() if column not in DATES}
        refusals = [each for each in refusals if each.column not in DATES]
    label = sent.pop("label", None)
    if label is None:
        if all(each.column != "label" for each in refusals):
            refusals.append(PasteRefusal(row.row, "label", VALIDATION_FAILED, {}))
        return RowJudged(None, None, tuple(ordered(refusals, board.columns)))
    parent = board.ground.tree.nodes[board.anchor.after_task].parent_id
    creation = NodeCreation(
        parent_id=parent,
        after_node_id=board.anchor.after_task,
        after_given=True,
        task=TaskEntry(label=label),
    )
    try:
        created = judge_creation(board.ground, creation, row.node_id, board.defaults)
    except UnprocessableError as refused:
        refusals += _mapped(row.row, refused)
        return RowJudged(None, None, tuple(ordered(refusals, board.columns)))
    ground = traced_creation(board.ground, board.held, created)
    entry = _entry(sent) if sent else None
    judged = None
    if entry is not None:
        try:
            judged = judge_cell(ground, row.node_id, entry, board.defaults, created=True)
        except UnprocessableError as refused:
            refusals += _mapped(row.row, refused)
    if refusals:
        return RowJudged(entry, None, tuple(ordered(refusals, board.columns)))
    if entry is not None and judged is not None:
        apply_cell(ground.tree.tasks[row.node_id], entry, judged)
    board.ground, board.anchor.after_task = ground, row.node_id
    return RowJudged(entry, judged, (), created, dates_ignored=ignored)


def settled(board: Board, row: PastedRow) -> RowJudged:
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
