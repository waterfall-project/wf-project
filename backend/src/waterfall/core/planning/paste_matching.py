# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the columns of a pasted block match those of its grid, and what the plan keeps of them.

Private to the planning: the paste reads what its grid shows (``PasteShown``) and tells which
column each column of the block fills (``PasteMatching``, WF-IHM-0050). In replacing, a block
without headers fills, from the active cell, the columns the grid shows, in their order on the
screen (``shown_columns``): a column the grid hides is never filled, and the order of
``NodeColumn`` decides nothing (#200). A column no write of a paste carries — the predecessors,
the dates of actual start and completion — is set aside and named (``not_carried``), its cells
written nowhere and refusing no row (US-3950/L2). No first row is read as headers yet, nothing is
copied, and a paste in inserting or of copied rows is refused (422 ``VALIDATION_FAILED``,
``FIELD_NOT_ACCEPTED`` on ``/mode`` or ``/source``) until US-3970 and US-3990 serve them.

The plan keeps what its grid showed in its JSON (``told``, EP-31, decision 10). A plan lives an
hour: one kept before the contract 1.2.0, without those keys, is refused at its confirmation as a
plan past its hour, without conversion (``refuse_untold``, #5614).

Declared by US-3950/L1; the columns shown by US-3950/L2.
"""

from typing import TYPE_CHECKING, cast

from waterfall.core.planning.entries import FIELD_NOT_ACCEPTED
from waterfall.core.planning.interface.paste_shown import MatchedColumn, PasteMatching
from waterfall.platform.errors import (
    NOT_FOUND,
    VALIDATION_FAILED,
    FieldError,
    NotFoundError,
    UnprocessableError,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from waterfall.core.history.interface import JsonValue, NodeColumn
    from waterfall.core.planning.interface.paste_shown import PasteShown

PASTE_TOO_WIDE = "PASTE_TOO_WIDE"
# The columns no write of a paste carries: the Kanban writes the dates of start and completion,
# ``setPredecessors`` the predecessors. A block sets them aside, and names them (#5586).
NOT_CARRIED: frozenset[str] = frozenset({"started_on", "completed_on", "predecessors"})
# What a plan keeps since the contract 1.2.0 (US-3950/L1), and its confirmation reads: a plan
# without one was kept before, and is not confirmed (EP-31, decision 10; #5614).
TOLD = (
    "mode",
    "grid",
    "language",
    "shown_columns",
    "target_rows",
    "partial_reading",
    "source",
    "columns",
    "rows",
    "rejected",
)


def refuse_unserved(shown: PasteShown) -> None:
    """Refuse a paste in inserting, or of rows copied, until their lots serve them (422)."""
    pointers: list[str] = []
    if shown.mode == "insert":
        pointers.append("/mode")
    if shown.source is not None:
        pointers.append("/source")
    if pointers:
        faults = tuple(FieldError(pointer, FIELD_NOT_ACCEPTED) for pointer in pointers)
        raise UnprocessableError(VALIDATION_FAILED, fields=faults)


def matched(
    shown: PasteShown,
    target: NodeColumn,
    borne: Collection[NodeColumn],
    rows: Sequence[Sequence[str]],
) -> PasteMatching:
    """Give the columns of the grid a block without headers fills, from the active cell.

    The columns shown from ``target``, in their order on the screen, as many as the widest row has
    cells. Refused, nothing being kept, when the active column is not one its node bears
    (``borne``) or that the grid shows (422 ``FIELD_NOT_ACCEPTED`` on ``/target_column``), or when
    the block is wider than the columns shown from it (422 ``PASTE_TOO_WIDE``, ``max_columns``).
    """
    columns: list[NodeColumn] = [each.column for each in shown.columns]
    if target not in borne or target not in columns:
        fault = FieldError("/target_column", FIELD_NOT_ACCEPTED)
        raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))
    spanned = columns[columns.index(target) :]
    width = max(map(len, rows))
    if width > len(spanned):
        raise UnprocessableError(PASTE_TOO_WIDE, {"max_columns": len(spanned)})
    filled = tuple(
        MatchedColumn(column, ignored="not_carried" if column in NOT_CARRIED else None)
        for column in spanned[:width]
    )
    return PasteMatching(headers=False, columns=filled)


def filled(matching: PasteMatching, cells: Sequence[str]) -> tuple[tuple[NodeColumn, str], ...]:
    """Give the cells of a row that hold a text on a column the block fills, with that column.

    An empty cell writes nothing; a cell of a column set aside is written nowhere, and refused
    neither.
    """
    return tuple(
        (each.column, text)
        for each, text in zip(matching.columns, cells, strict=False)
        if each.column is not None and each.ignored is None and text.strip()
    )


def told(shown: PasteShown, matching: PasteMatching) -> dict[str, JsonValue]:
    """Give what the plan keeps, in its JSON, of what its grid showed and what it decided."""
    source = shown.source
    copied: JsonValue = None
    if source is not None:
        copied = {
            "revision_id": str(source.revision_id),
            "structure_id": str(source.structure_id),
            "node_ids": [str(each) for each in source.node_ids],
        }
    return {
        "mode": shown.mode,
        "grid": shown.grid,
        "language": shown.language,
        "shown_columns": [{"column": each.column, "header": each.header} for each in shown.columns],
        "target_rows": [str(each) for each in shown.rows],
        "partial_reading": shown.partial,
        "headers": matching.headers,
        "columns": [
            {"column": each.column, "header": each.header, "ignored": each.ignored}
            for each in matching.columns
        ],
        "source": copied,
    }


def refuse_untold(kept: JsonValue) -> None:
    """Refuse a plan kept before the contract 1.2.0, which does not say what its grid showed (404).

    Such a plan was judged on the order of ``NodeColumn`` and of the plan, which the grid no longer
    pastes by: it is not converted, and its confirmation answers as for a plan past its hour.
    """
    if not isinstance(kept, dict) or any(key not in kept for key in TOLD):
        raise NotFoundError(NOT_FOUND)


def kept_columns(kept: JsonValue) -> tuple[NodeColumn, ...]:
    """Give the columns of the grid a plan kept fills, in the order of its block."""
    held = cast("dict[str, list[dict[str, NodeColumn | None]]]", kept)
    return tuple(column for each in held["columns"] if (column := each["column"]) is not None)


def kept_language(kept: JsonValue) -> str:
    """Give the language a plan kept reads its cells in (``PastePreview.language``)."""
    held = cast("dict[str, str]", kept)
    return held["language"]
