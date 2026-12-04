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
from waterfall.core.projects.interface import work_breakdown_items

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.history.interface import NodeColumn
    from waterfall.core.projects.interface import WorkBreakdownItem

COMPUTED_VALUE = "COMPUTED_VALUE"
VALUE_TOO_LONG = "VALUE_TOO_LONG"
UNKNOWN_WORK_BREAKDOWN_ITEM = "UNKNOWN_WORK_BREAKDOWN_ITEM"
LABEL_LENGTH = 300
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
    A column no write of a paste carries is refused here too, though the block sets it aside
    before (``paste_matching.filled``).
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
