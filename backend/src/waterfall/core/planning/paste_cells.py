# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How a cell pasted on a column of a task is read, before the entry of a cell judges it.

Private to the planning: the paste reads each cell of a row on a task into what the entry of a cell
sends (``TaskEntry``), or says why it is refused — a computed value, a column the task does not
bear, a value that is no number, no date, no mode, no element of the work breakdown (WF-IHM-0050).
Moved out of ``interface/paste.py`` by US-3950/L2, which the columns shown made too long; the
reading in the language of the user comes with US-3960.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from waterfall.core.planning.entries import FIELD_NOT_ACCEPTED
from waterfall.core.planning.interface.nodes import InstantSent
from waterfall.core.planning.paste_columns import TASK_COLUMNS
from waterfall.core.planning.paste_matching import NOT_CARRIED
from waterfall.core.planning.scheduling import Duration
from waterfall.core.planning.tables import DURATION_UNITS
from waterfall.core.projects.interface import work_breakdown_items
from waterfall.platform.errors import VALIDATION_FAILED

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.history.interface import NodeColumn
    from waterfall.core.projects.interface import WorkBreakdownItem

COMPUTED_VALUE = "COMPUTED_VALUE"
NUMBER_INVALID = "NUMBER_INVALID"
DATE_INVALID = "DATE_INVALID"
VALUE_TOO_LONG = "VALUE_TOO_LONG"
UNKNOWN_WORK_BREAKDOWN_ITEM = "UNKNOWN_WORK_BREAKDOWN_ITEM"
LABEL_LENGTH = 300
# The columns the server computes for a task.
COMPUTED = frozenset({"physical_progress", "total_float", "is_critical"})
MODES = ("automatic", "manual")
DURATION = re.compile(r"([0-9]+(?:[.,][0-9]+)?)\s*([a-z]+)?")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True, slots=True)
class CellFault:
    """Why a cell is refused, before the entry of a cell judges what it sends."""

    code: str
    params: Mapping[str, Any]


def _duration(text: str, unit: str) -> Duration | CellFault:
    """Read a duration: a number, then its unit if it names one, the task's own by default."""
    found = DURATION.fullmatch(text)
    if found is None:
        return CellFault(NUMBER_INVALID, {})
    named = found.group(2) or unit
    if named not in DURATION_UNITS:
        return CellFault(VALIDATION_FAILED, {})
    return Duration(Decimal(found.group(1).replace(",", ".")), named)


def _day(text: str) -> InstantSent | CellFault:
    """Read a day written ``YYYY-MM-DD``; the hours are the calendar's to complete."""
    if DAY.fullmatch(text) is not None:
        try:
            return InstantSent(date.fromisoformat(text))
        except ValueError:
            pass
    return CellFault(DATE_INVALID, {})


def _plain(column: NodeColumn, text: str) -> dict[str, Any] | CellFault | None:
    """Read the cell of a column of text: the label, the description, the mode; none for another."""
    if column == "label":
        if len(text) > LABEL_LENGTH:
            return CellFault(VALUE_TOO_LONG, {"max_length": LABEL_LENGTH})
        return {"label": text}
    if column == "description":
        return {"description": text}
    if column == "scheduling_mode":
        if text.lower() not in MODES:
            return CellFault(VALIDATION_FAILED, {})
        return {"scheduling_mode": text.lower()}
    return None


def read_cell(
    column: NodeColumn, text: str, unit: str, items: Mapping[str, list[WorkBreakdownItem]]
) -> dict[str, Any] | CellFault:
    """Read the cell of a column into what the entry of a cell sends, or say why it is refused.

    ``unit`` is the task's unit of duration, ``items`` the elements of the work breakdown by label.
    A column no write of a paste carries is refused here too, though the block sets it aside
    before (``paste_matching.filled``).
    """
    if column not in TASK_COLUMNS or column in NOT_CARRIED:
        return CellFault(FIELD_NOT_ACCEPTED, {})
    if column in COMPUTED:
        return CellFault(COMPUTED_VALUE, {})
    plain = _plain(column, text)
    if plain is not None:
        return plain
    if column == "work_breakdown":
        found = items.get(text, [])
        if len(found) != 1:
            return CellFault(UNKNOWN_WORK_BREAKDOWN_ITEM, {})
        return {f"{found[0].kind}_id": found[0].item_id}
    read = _duration(text, unit) if column == "duration" else _day(text)
    return read if isinstance(read, CellFault) else {column: read}


def items_by_label(session: Session, project_id: UUID) -> dict[str, list[WorkBreakdownItem]]:
    """Give the elements of the work breakdown not marked deleted, by label."""
    named: dict[str, list[WorkBreakdownItem]] = {}
    for item in work_breakdown_items(session, project_id).values():
        if not item.deleted:
            named.setdefault(item.label, []).append(item)
    return named
