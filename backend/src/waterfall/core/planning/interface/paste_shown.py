# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the grid of a paste shows, and what its plan tells of the columns (WF-IHM-0050, 0180).

A block is pasted with what its grid shows (``PastePreview``): the mode, the grid, the language of
the cells, the columns shown in their order on the screen with their headers, the rows shown from
the active row, whether the reading is partial, and the rows copied from a grid. The plan tells
whether a first row was read as headers, which column of the grid each column of the block fills,
and what a copy leaves behind (``PastePlan``); it keeps them in its JSON, with the mode, the grid,
the language and the copy, without a table of its own (EP-31, decision 10).

US-3950/L1 accepts them without changing what the paste does: the block still fills the columns of
its node's facet from the targeted one, no first row is read as headers, nothing is copied, and a
paste in inserting or of copied rows is refused (422 ``VALIDATION_FAILED``, ``FIELD_NOT_ACCEPTED``
on ``/mode`` or ``/source``) until US-3970 and US-3990 serve them.

Declared by US-3950/L1.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from waterfall.platform.errors import VALIDATION_FAILED, FieldError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from uuid import UUID

    from waterfall.core.history.interface import JsonValue, NodeColumn

FIELD_NOT_ACCEPTED = "FIELD_NOT_ACCEPTED"
# The modes of a paste, and the grids that paste (``PasteMode``, ``PasteGrid``).
type PasteMode = Literal["replace", "insert"]
type PasteGrid = Literal["planning", "estimate", "remaining"]
# Why a column of a block is set aside (``PasteIgnoredColumn``).
type IgnoredColumn = Literal["unknown", "computed", "not_carried"]


@dataclass(frozen=True, slots=True)
class ShownColumn:
    """A column the grid shows, with its header as displayed."""

    column: NodeColumn
    header: str


@dataclass(frozen=True, slots=True)
class CopiedRows:
    """The rows copied from a grid of the project: its revision, its structure, its nodes."""

    revision_id: UUID
    structure_id: UUID
    node_ids: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class PasteShown:
    """What the grid that pastes shows (``PastePreview``).

    ``rows`` the nodes shown from the active row, in replacing; ``partial`` that a sort, a search
    or a filter shows a part of the structure; ``source`` the rows copied, if any.
    """

    mode: PasteMode
    grid: PasteGrid
    language: str
    columns: tuple[ShownColumn, ...]
    rows: tuple[UUID, ...] = ()
    partial: bool = False
    source: CopiedRows | None = None


@dataclass(frozen=True, slots=True)
class MatchedColumn:
    """A column of the block: the one of the grid it fills, or, ``ignored``, why it is set aside.

    ``header`` the text its first row gives it, when that row was read as headers.
    """

    column: NodeColumn | None
    header: str | None = None
    ignored: IgnoredColumn | None = None


@dataclass(frozen=True, slots=True)
class PasteMatching:
    """What the plan tells of the block: its headers read, its columns, what a copy leaves.

    ``dropped_links`` the links that leave the rows copied, ``dropped_provisions`` the provision
    lines a copy does not carry (``PasteDropped``).
    """

    headers: bool
    columns: tuple[MatchedColumn, ...]
    dropped_links: int = 0
    dropped_provisions: int = 0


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


def matched(columns: Sequence[NodeColumn], rows: Sequence[Sequence[str]]) -> PasteMatching:
    """Give what the plan tells of a block that fills ``columns`` in their order, without headers.

    One column of the grid for each column of the block, as wide as its widest row.
    """
    width = max(map(len, rows))
    filled = tuple(MatchedColumn(column) for column in columns[:width])
    return PasteMatching(headers=False, columns=filled)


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
        "headers": matching.headers,
        "columns": [
            {"column": each.column, "header": each.header, "ignored": each.ignored}
            for each in matching.columns
        ],
        "source": copied,
    }
