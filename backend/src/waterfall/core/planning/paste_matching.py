# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the columns of a pasted block match those of its grid, and what the plan keeps of them.

Private to the planning: the paste reads what its grid shows (``PasteShown``) and tells which column
each column of the block fills (``PasteMatching``, WF-IHM-0050). A first row is read as headers when
one of its cells at least is a known header — one the grid shows, in the language of the user, or
one of the export of the grid (``FacetHooks.export_headers``: the export of the estimate for the
grid ``estimate``, « Reste à engager » for ``remaining``, fixed and in French) — and none reads as a
number or a date in that language; the comparison ignores the case and the spaces (EP-31, decision
3). Its columns are then matched by their headers, in any order, a header shown before one of the
export: a header the grid does not know — that of a hidden column included — is set aside as
``unknown``, a computed column as ``computed``, one no write of a paste carries as ``not_carried``,
each named; a header of the export fills the column its import fills, its cells handed to the kind
under the name the export says (``cell``: « Rôle ou catégorie », a role or a category). The first
row is then neither written nor counted, the other rows keeping their place in the block; a block
with headers has no width to refuse. Two headers that name the same column fill it once, by the
first, the second set aside as ``duplicate`` (``_single``). The headers hold in replacing as in
inserting.

Without headers, the block fills, from the active cell, the columns the grid shows, in their order
on the screen (``shown_columns``): a column the grid hides is never filled, and the order of
``NodeColumn`` decides nothing (#200). A column no write of a paste carries — the predecessors,
the dates of actual start and completion — is set aside and named (``not_carried``), its cells
written nowhere and refusing no row (US-3950/L2); a column computed for every row — the physical
progress, the total float, the critical path, the amounts and the year of consumption of a line —
as well (``computed``), as with headers (#5755): a cell copied alone by Ctrl+C, or a block of a
spreadsheet, refuses no row for it. In the grid of the remaining to commit, the figures at the
previous remaining to commit are computed too (``PREVIOUS_COLUMNS``), and the headers of its export
« Reste à engager » are known (US-4010). Rows copied from a grid are pasted whole in inserting
(``duplicating``, US-3990), and as a block of a spreadsheet in replacing, by their text.

The plan keeps what its grid showed in its JSON (``told``, EP-31, decision 10). A plan lives an
hour: one kept before the contract 1.2.0, without those keys, is refused at its confirmation as a
plan past its hour, without conversion (``refuse_untold``, #5614); one judged on another version of
its structure, or confirmed at another, is stale (``refuse_stale``, 412).

Declared by US-3950/L1; the columns shown by US-3950/L2; the headers by US-3970/L1; the rows copied
and the stale plan by US-3990/L1; the grid of the remaining to commit by US-4010/L1.
"""

import re
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from waterfall.core.planning.cell_reading import SPACES, Unread, read_date, read_decimal
from waterfall.core.planning.entries import FIELD_NOT_ACCEPTED
from waterfall.core.planning.interface.facets import facets
from waterfall.core.planning.interface.paste_shown import (
    ESTIMATE_GRID,
    REMAINING_GRID,
    CopiedRows,
    MatchedColumn,
    PasteMatching,
)
from waterfall.core.planning.paste_columns import COMPUTED_COLUMNS, PREVIOUS_COLUMNS
from waterfall.core.planning.tree import LINE
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    VALIDATION_FAILED,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from waterfall.core.history.interface import JsonValue, KeptPlan, NodeColumn
    from waterfall.core.planning.interface.facets import ExportHeader
    from waterfall.core.planning.interface.paste_shown import (
        IgnoredColumn,
        PasteConfirmation,
        PasteRefusal,
        PasteShown,
    )
    from waterfall.core.planning.writing import Writer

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
# The grids whose export has headers a block is matched by, and the kind whose hooks give them:
# the estimate's (US-3970), the remaining to commit's (US-4010).
EXPORTED_BY: dict[str, str] = {ESTIMATE_GRID: LINE, REMAINING_GRID: LINE}
_SPACE = re.compile(f"[{re.escape(SPACES)}]")


def header_key(text: str) -> str:
    """Give the key a header is compared by: without any space nor its case (decision 3)."""
    return _SPACE.sub("", text).casefold()


def _reads_as_value(text: str, language: str) -> bool:
    """Tell whether a cell reads as a number or a date in a language: no header, then."""
    number = read_decimal(text, language)
    return not isinstance(number, Unread) or not isinstance(read_date(text), Unread)


def _set_aside(column: str, grid: str) -> IgnoredColumn | None:
    """Give why a block sets a column of the grid aside, with headers or not; none if filled.

    The figures at the previous remaining to commit are computed in the grid of the remaining to
    commit, which shows them (US-4010).
    """
    if column in NOT_CARRIED:
        return "not_carried"
    if column in COMPUTED_COLUMNS or (grid == REMAINING_GRID and column in PREVIOUS_COLUMNS):
        return "computed"
    return None


def _exported(grid: str) -> dict[str, ExportHeader]:
    """Give the headers of the export of a grid, by their key; none for a grid without one."""
    kind = EXPORTED_BY.get(grid)
    hooks = None if kind is None else facets().get(kind)
    if hooks is None:
        return {}
    return {header_key(header): each for header, each in hooks.export_headers(grid).items()}


def _header(
    text: str, shown: Mapping[str, NodeColumn], exported: Mapping[str, ExportHeader], grid: str
) -> MatchedColumn:
    """Give the column of the grid a header names: shown first, then of the export; or unknown."""
    key = header_key(text)
    if key in shown:
        column = shown[key]
        return MatchedColumn(column, text, _set_aside(column, grid))
    found = exported.get(key)
    if found is None:
        return MatchedColumn(None, text, "unknown")
    column = cast("NodeColumn | None", found.column)
    ignored = cast("IgnoredColumn | None", found.ignored)
    if ignored is None and column is not None:
        ignored = _set_aside(column, grid)
    return MatchedColumn(column, text, ignored, found.cell)


def _headed(shown: PasteShown, first: Sequence[str]) -> PasteMatching | None:
    """Give the columns a first row read as headers names; none when it is no row of headers.

    One of its cells at least is a known header, shown or of the export, and none reads as a number
    or a date in the language of the request (EP-31, decision 3). An empty cell is neither.
    """
    texts = [text for text in first if text.strip()]
    if any(_reads_as_value(text, shown.language) for text in texts):
        return None
    known: dict[str, NodeColumn] = {
        key: each.column for each in shown.columns if (key := header_key(each.header))
    }
    exported = _exported(shown.grid)
    if not any(header_key(text) in known or header_key(text) in exported for text in texts):
        return None
    headed = (_header(text, known, exported, shown.grid) for text in first)
    return PasteMatching(headers=True, columns=_single(headed))


def _single(headed: Iterable[MatchedColumn]) -> tuple[MatchedColumn, ...]:
    """Keep the first of two columns of the block that fill the same column; set the other aside.

    Two headers that name one column of the grid — « Nom » twice, « Libellé » and « Désignation »,
    « Rôle » and « Rôle ou catégorie » — fill it once, the first: the second is ``duplicate``,
    named, its cells written nowhere, none overwriting the other in silence.
    """
    filled: set[str] = set()
    kept: list[MatchedColumn] = []
    for each in headed:
        again = each.column is not None and each.ignored is None and each.column in filled
        if each.column is not None and each.ignored is None:
            filled.add(each.column)
        kept.append(
            MatchedColumn(each.column, each.header, "duplicate", each.cell) if again else each
        )
    return tuple(kept)


def matched(
    shown: PasteShown,
    target: NodeColumn,
    borne: Collection[NodeColumn],
    rows: Sequence[Sequence[str]],
) -> PasteMatching:
    """Give the columns of the grid a block fills: by its headers, or from the active cell.

    Refused, nothing being kept, when the active column is not one its node bears (``borne``) or
    that the grid shows (422 ``FIELD_NOT_ACCEPTED`` on ``/target_column``). A first row read as
    headers matches the columns by them (``_headed``). Without, the columns shown from ``target``,
    in their order on the screen, as many as the widest row has cells, a computed column or one no
    paste carries set aside (``_set_aside``); refused when the block is wider than the columns
    shown from it (422 ``PASTE_TOO_WIDE``, ``max_columns``).
    """
    columns: list[NodeColumn] = [each.column for each in shown.columns]
    if target not in borne or target not in columns:
        fault = FieldError("/target_column", FIELD_NOT_ACCEPTED)
        raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))
    headed = _headed(shown, rows[0])
    if headed is not None:
        return headed
    spanned = columns[columns.index(target) :]
    width = max(map(len, rows))
    if width > len(spanned):
        raise UnprocessableError(PASTE_TOO_WIDE, {"max_columns": len(spanned)})
    spread = tuple(
        MatchedColumn(column, ignored=_set_aside(column, shown.grid)) for column in spanned[:width]
    )
    return PasteMatching(headers=False, columns=spread)


def filled(matching: PasteMatching, cells: Sequence[str]) -> tuple[tuple[NodeColumn, str], ...]:
    """Give the cells of a row that hold a text on a column the block fills, with that column.

    An empty cell writes nothing; a cell of a column set aside is written nowhere, and refused
    neither. A cell of a column the export reads otherwise is given under its name (``cell``).
    """
    return tuple(
        (cast("NodeColumn", each.cell or each.column), text)
        for each, text in zip(matching.columns, cells, strict=False)
        if each.column is not None and each.ignored is None and text.strip()
    )


def data_rows(
    matching: PasteMatching, rows: Sequence[Sequence[str]]
) -> list[tuple[int, tuple[tuple[NodeColumn, str], ...]]]:
    """Give each row of a block that carries values, its place in the block, and its cells.

    Every row but a first one read as headers, which is neither written nor counted.
    """
    first = 1 if matching.headers else 0
    return [(index, filled(matching, cells)) for index, cells in enumerate(rows) if index >= first]


def aliases(grid: str) -> dict[str, NodeColumn]:
    """Give the column of the grid that each name a cell of its export is handed under stands for.

    A refusal of such a cell is named by that column: the plan names no other (``PasteRejection``).
    """
    return {
        each.cell: cast("NodeColumn", each.column)
        for each in _exported(grid).values()
        if each.cell is not None and each.column is not None
    }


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


def kept_shown(kept: JsonValue) -> tuple[str, str, str]:
    """Give the mode, the grid and the language of a plan kept (``PastePreview``)."""
    held = cast("dict[str, str]", kept)
    return held["mode"], held["grid"], held["language"]


def kept_source(kept: JsonValue) -> CopiedRows | None:
    """Give the rows copied from a grid a plan kept, none for a block of a spreadsheet."""
    held = cast("dict[str, dict[str, Any] | None]", kept)
    source = held["source"]
    if source is None:
        return None
    nodes = tuple(UUID(each) for each in source["node_ids"])
    return CopiedRows(UUID(source["revision_id"]), UUID(source["structure_id"]), nodes)


def refuse_stale(current: int, kept: KeptPlan, confirmation: PasteConfirmation) -> None:
    """Refuse a plan judged on another version of the structure, or confirmed at another (412)."""
    if current != kept.plan.structure_lock_version or current != confirmation.lock_version:
        raise PreconditionFailedError(STALE_LOCK_VERSION, {"expected_lock_version": current})


def author_of(writer: Writer) -> UUID:
    """Give the account that pastes: a paste is kept for its account, never for the platform."""
    if writer.act.author is None:
        msg = "a paste is the act of an account"
        raise RuntimeError(msg)
    return writer.act.author


def encoded_refusals(refusals: Iterable[PasteRefusal]) -> list[JsonValue]:
    """Give the refusals of a preview as the plan keeps them in its JSON, in their order."""
    return [
        {"row": each.row, "column": each.column, "code": each.code, "params": dict(each.params)}
        for each in refusals
    ]
