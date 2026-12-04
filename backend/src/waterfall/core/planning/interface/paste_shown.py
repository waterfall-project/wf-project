# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the grid of a paste shows, and what its plan tells of the columns (WF-IHM-0050, 0180).

A block is pasted with what its grid shows (``PastePreview``): the mode, the grid, the language of
the cells, the columns shown in their order on the screen with their headers, the rows shown from
the active row, whether the reading is partial, and the rows copied from a grid. The plan tells
whether a first row was read as headers, which column of the grid each column of the block fills,
and what a copy leaves behind (``PastePlan``); it keeps them in its JSON, with the mode, the grid,
the language and the copy, without a table of its own (EP-31, decision 10).

The planning reads and keeps them by its private ``paste_matching``.

Declared by US-3950/L1.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from uuid import UUID

    from waterfall.core.history.interface import NodeColumn

# The modes of a paste, and the grids that paste (``PasteMode``, ``PasteGrid``).
type PasteMode = Literal["replace", "insert"]
type PasteGrid = Literal["planning", "estimate", "remaining"]
# Why a column of a block is set aside (``PasteIgnoredColumn``).
type IgnoredColumn = Literal["unknown", "computed", "not_carried"]
# The columns the server computes, by kind: a cell on one is refused (``COMPUTED_VALUE``), and a
# block with headers sets the column aside and names it (``computed``, US-3970). The estimate reads
# those of its line here, so that the two never drift.
TASK_COMPUTED: frozenset[str] = frozenset({"physical_progress", "total_float", "is_critical"})
LINE_COMPUTED: frozenset[str] = frozenset(
    {"consumption_year", "base_amount", "budgeted_amount", "reestimated_amount"}
)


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

    ``header`` the text its first row gives it, when that row was read as headers; ``cell`` the
    name its cells are handed to the kind under when they are not read as those of ``column`` are —
    the « Rôle ou catégorie » of the export of the estimate (US-3970), which the plan names as the
    role's column.
    """

    column: NodeColumn | None
    header: str | None = None
    ignored: IgnoredColumn | None = None
    cell: str | None = None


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
