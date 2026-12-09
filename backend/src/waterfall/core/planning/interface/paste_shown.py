# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the grid of a paste shows, and what its plan tells of the columns (WF-IHM-0050, 0180).

A block is pasted with what its grid shows (``PastePreview``): the mode, the grid, the language of
the cells, the columns shown in their order on the screen with their headers, the rows shown from
the active row, whether the reading is partial, and the rows copied from a grid. The plan tells
whether a first row was read as headers, which column of the grid each column of the block fills,
and what a copy leaves behind (``PastePlan``); it keeps them in its JSON, with the mode, the grid,
the language and the copy, without a table of its own (EP-31, decision 10).

The planning reads and keeps them by its private ``paste_matching``. What the plan will write and
refuse (``PastePlanned``, ``PasteRefusal``), its confirmation and what it wrote
(``PasteConfirmation``, ``PasteApplied``) are those of a block and of rows copied alike
(``interface.paste``, ``duplicating``).

Declared by US-3950/L1; the plan, its confirmation and what it wrote moved out of ``paste`` by
US-3990/L1.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from waterfall.core.history.interface import NodeColumn
    from waterfall.core.planning.writing import NodesWritten

# The modes of a paste, and the grids that paste (``PasteMode``, ``PasteGrid``).
type PasteMode = Literal["replace", "insert"]
type PasteGrid = Literal["planning", "estimate", "remaining"]
# Each grid that pastes, by its name: the planning and the hooks of the kinds compare the grid of a
# paste to these alone, never to a text of their own (US-4010).
PLANNING_GRID: PasteGrid = "planning"
ESTIMATE_GRID: PasteGrid = "estimate"
REMAINING_GRID: PasteGrid = "remaining"
# Why a column of a block is set aside (``PasteIgnoredColumn``).
type IgnoredColumn = Literal["unknown", "computed", "not_carried", "duplicate"]
# The columns the server computes, by kind: a block sets the column aside and names it
# (``computed``), with headers (US-3970) or without (#5755), refusing no row. The estimate reads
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

    ``accepted`` counts the rows the paste writes: a row whose cells all say what its node holds
    is neither counted nor refused (US-3980); ``created`` counts the rows accepted that create a
    node, counted in ``accepted`` too — for rows copied from a grid, every node the copy creates,
    subordinates and lines included (US-3990); ``matching`` tells its headers, its columns and what
    a copy leaves (#5586); ``ignored_dates`` counts the rows accepted in inserting whose dates are
    ignored, their task created automatic (#5754).
    """

    paste_id: UUID
    accepted: int
    created: int
    rejected: tuple[PasteRefusal, ...]
    matching: PasteMatching
    ignored_dates: int = 0


@dataclass(frozen=True, slots=True)
class PasteConfirmation:
    """The confirmation of a plan, at the counter of the structure its sender read."""

    paste_id: UUID
    lock_version: int


@dataclass(frozen=True, slots=True)
class PasteApplied:
    """What a confirmation wrote (``NodesWritten``) and the refusals it repeats or adds.

    ``grid`` the grid it wrote in, and ``cells`` the cells it wrote there for the metrics
    (US-4420): a row written times the columns of the block; for rows copied from a grid, the
    nodes the copy created.
    """

    written: NodesWritten
    rejected: tuple[PasteRefusal, ...]
    grid: PasteGrid = PLANNING_GRID
    cells: int = 0
