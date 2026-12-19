# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How a cell pasted on a column of a task is read, before the entry of a cell judges it.

Private to the planning: the paste reads each cell of a row on a task into what the entry of a cell
sends (``TaskEntry``), or says why it is refused — a computed value, a column the task does not
bear, a value that is no number, no date, no mode, no element of the work breakdown (WF-IHM-0050).
Moved out of ``interface/paste.py`` by US-3950/L2, which the columns shown made too long; the
reading in the language of the user is ``cell_reading`` (US-3960).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from waterfall.core.planning.cell_reading import (
    Unread,
    label_key,
    read_date,
    read_duration,
    read_mode,
)
from waterfall.core.planning.entries import FIELD_NOT_ACCEPTED
from waterfall.core.planning.interface.nodes import InstantSent
from waterfall.core.planning.interface.paste_shown import TASK_COMPUTED
from waterfall.core.planning.paste_columns import TASK_COLUMNS
from waterfall.core.planning.paste_matching import NOT_CARRIED
from waterfall.core.planning.scheduling import Duration
from waterfall.core.projects.interface import work_breakdown_items
from waterfall.platform.database import DESCRIPTION_LENGTH

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.history.interface import NodeColumn
    from waterfall.core.planning.tree import Tree
    from waterfall.core.projects.interface import WorkBreakdownItem

type Reading = tuple[str, Mapping[str, list[WorkBreakdownItem]]]
"""What the cells of a row are read with: the language of the user, the work breakdown by label."""

COMPUTED_VALUE = "COMPUTED_VALUE"
VALUE_TOO_LONG = "VALUE_TOO_LONG"
UNKNOWN_WORK_BREAKDOWN_ITEM = "UNKNOWN_WORK_BREAKDOWN_ITEM"
LABEL_LENGTH = 300
MANUAL = "manual"
# The dates of a task: those of an automatic task are computed (WF-PLA-0040).
DATES = ("start", "finish")
# The columns the server computes for a task.
COMPUTED = TASK_COMPUTED


@dataclass(frozen=True, slots=True)
class CellFault:
    """Why a cell is refused, before the entry of a cell judges what it sends."""

    code: str
    params: Mapping[str, Any]


def _fault(unread: Unread) -> CellFault:
    """Give the refusal of a cell its reading gave, with the code and the motive that tell why."""
    return CellFault(unread.code, unread.params)


def _timed(column: NodeColumn, text: str, language: str) -> dict[str, Any] | CellFault:
    """Read the cell of the duration or of a date of a task, as the same text typed is read."""
    if column == "duration":
        duration = read_duration(text, language)
        return _fault(duration) if isinstance(duration, Unread) else {column: duration}
    day = read_date(text)
    return _fault(day) if isinstance(day, Unread) else {column: InstantSent(day)}


def _plain(column: NodeColumn, text: str, language: str) -> dict[str, Any] | CellFault | None:
    """Read the cell of a column of text: the label, the description, the mode; none for another."""
    if column == "label":
        if len(text) > LABEL_LENGTH:
            return CellFault(VALUE_TOO_LONG, {"max_length": LABEL_LENGTH})
        return {"label": text}
    if column == "description":
        if len(text) > DESCRIPTION_LENGTH:
            return CellFault(VALUE_TOO_LONG, {"max_length": DESCRIPTION_LENGTH})
        return {"description": text}
    if column == "scheduling_mode":
        mode = read_mode(text, language)
        return _fault(mode) if isinstance(mode, Unread) else {"scheduling_mode": mode}
    return None


def read_cell(
    column: NodeColumn, text: str, language: str, items: Mapping[str, list[WorkBreakdownItem]]
) -> dict[str, Any] | CellFault:
    """Read the cell of a column into what the entry of a cell sends, or say why it is refused.

    ``language`` is the one the user reads the cell in (``PastePreview.language``), ``items`` the
    elements of the work breakdown by label.
    A column computed for every row, or that no write of a paste carries, is refused here too,
    though the block sets it aside before (``paste_matching.filled``, #5755).
    """
    if column not in TASK_COLUMNS or column in NOT_CARRIED:
        return CellFault(FIELD_NOT_ACCEPTED, {})
    if column in COMPUTED:
        return CellFault(COMPUTED_VALUE, {})
    plain = _plain(column, text, language)
    if plain is not None:
        return plain
    if column == "work_breakdown":
        found = items.get(label_key(text), [])
        if len(found) != 1:
            return CellFault(UNKNOWN_WORK_BREAKDOWN_ITEM, {})
        return {f"{found[0].kind}_id": found[0].item_id}
    return _timed(column, text, language)


def items_by_label(session: Session, project_id: UUID) -> dict[str, list[WorkBreakdownItem]]:
    """Give the elements of the work breakdown not marked deleted, by label (``label_key``)."""
    named: dict[str, list[WorkBreakdownItem]] = {}
    for item in work_breakdown_items(session, project_id).values():
        if not item.deleted:
            named.setdefault(label_key(item.label), []).append(item)
    return named


def _held(task: Any, column: str, read: Any) -> bool:
    """Tell whether a cell read says what the task holds already, to what the grid shows of it.

    The grid shows a date to its day, whatever the hours the task begins or ends at, the mode by
    its name, the duration with every digit and its unit, the label, the description and the
    element of the work breakdown as they are: so the cell is compared.
    """
    if column in DATES:
        held = task.start_date if column == "start" else task.finish_date
        return isinstance(read, InstantSent) and read.hours is None and read.day == held
    if column == "duration":
        return (
            isinstance(read, Duration)
            and read.unit == task.duration_unit
            and read.value == task.duration_value
        )
    return read == getattr(task, column)


def without_unchanged(tree: Tree, node_id: UUID, sent: Mapping[str, Any]) -> dict[str, Any]:
    """Give what a row on a task sends, less the cells that say what it holds already.

    A cell copied from the grid and pasted back in replacing says what the task holds: whatever its
    column — computed for this task, the dates of an automatic task, the mode, the duration and the
    dates of a summary (#5750), or entered, the dates of a manual task that ends within its day,
    the duration « 0 j » of a milestone (#5764, #5756) —, it is left aside, neither refused nor
    written, to the precision the grid shows it (US-3980). A manual task keeps so the hours it
    begins and ends at, and moves no task after it. Changed, a cell is judged as an entry is, and
    refused with its motive. Only the paste does so: the entry of a task refuses a computed value,
    sent unchanged too.
    """
    task = tree.tasks[node_id]
    return {column: read for column, read in sent.items() if not _held(task, column, read)}


def changed_columns(
    tree: Tree,
    node_id: UUID,
    cells: Iterable[tuple[NodeColumn, str]],
    reading: Reading,
) -> set[str]:
    """Give the columns a row on a task writes: its cells that remain after the unchanged (#5819).

    ``reading`` is the language of the user and the elements of the work breakdown. A cell that says
    what the task holds is left aside by the judgement (``without_unchanged``) and writes nothing; a
    cell refused, read or not, is kept, for the permission its column asks.
    """
    language, items = reading
    changed: set[str] = set()
    for column, text in cells:
        read = read_cell(column, text, language, items)
        if isinstance(read, CellFault) or without_unchanged(tree, node_id, read):
            changed.add(column)
    return changed


def dates_ignored(sent: Mapping[str, Any], cells: Iterable[tuple[str, str]]) -> bool:
    """Tell whether a row inserted gives the dates of the automatic task it creates (#5754).

    A row whose mode is not « Manuel » creates an automatic task, whose dates the scheduling sets:
    its cells of the start and the finish are neither written nor refused, and the preview counts
    the row (``ignored_dates``). A row that says « Manuel » writes its dates; a date never changes a
    mode.
    """
    return sent.get("scheduling_mode") != MANUAL and any(column in DATES for column, _ in cells)
