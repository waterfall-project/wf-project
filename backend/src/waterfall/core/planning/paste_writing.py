# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The write of a paste confirmed: the rows of its plan, judged again, written in one write.

Private to the planning: ``apply_paste`` (``interface.paste``) judges the rows of a plan again
under the lock of its structure, then writes each here — the cells of a task, those of a line by
the hooks of its kind, the task or the line a row creates —, names the nodes the write touches and
those a creation moves down, and the tasks a paste beyond the horizon is refused for.

Taken out of ``interface.paste`` by US-3970/L1, which the insertion brought to its thousand lines.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.planning.carrying import bearing
from waterfall.core.planning.interface.facets import FacetWrite, facets
from waterfall.core.planning.interface.lines import write_line_node
from waterfall.core.planning.interface.nodes import apply_cell, write_cell, write_creation
from waterfall.core.planning.rescheduling import Named
from waterfall.core.planning.shaping import stamp

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable
    from uuid import UUID

    from waterfall.core.history.interface import NodeColumn
    from waterfall.core.planning.attachments import Attached
    from waterfall.core.planning.entries import Facet
    from waterfall.core.planning.interface.facets import CellsJudged
    from waterfall.core.planning.interface.lines import LineJudged
    from waterfall.core.planning.interface.nodes import CreationJudged, Ground, TaskEntry
    from waterfall.core.planning.interface.paste import PasteRefusal
    from waterfall.core.planning.writing import Write


@dataclass(frozen=True, slots=True)
class PastedRow:
    """A row of the block that writes something: its place in the block, its node, its cells.

    ``creates`` tells that the row creates its node, ``node_id``: past the rows shown, or in
    inserting.
    """

    row: int
    node_id: UUID
    cells: tuple[tuple[NodeColumn, str], ...]
    creates: bool = False


@dataclass(frozen=True, slots=True)
class RowJudged:
    """A row judged: what it sends and how the entry of a cell judged it, or why it is refused.

    ``creation`` is the task the row creates, as judged, for a row past the last node; ``cells``
    what the hooks of a line judged of the row, ``placed`` the line it creates and where;
    ``dates_ignored`` that the row, inserted, gives the dates of the automatic task it creates,
    neither written nor refused (#5754).
    """

    entry: TaskEntry | None
    judged: tuple[Facet, Attached] | None
    refusals: tuple[PasteRefusal, ...]
    creation: CreationJudged | None = None
    cells: CellsJudged | None = None
    placed: LineJudged | None = None
    dates_ignored: bool = False

    @property
    def writes(self) -> bool:
        """Tell whether the row writes anything: a row of cells all left as they are writes none."""
        return not (self.entry is None and self.creation is None and self.cells is None)


def touched_by(judged: list[tuple[PastedRow, RowJudged]]) -> tuple[UUID, ...]:
    """Give the nodes a paste touches: those of its rows, and what each creation moves."""
    return tuple(
        dict.fromkeys(node_id for each, outcome in judged for node_id in _moved(each, outcome))
    )


def _moved(row: PastedRow, outcome: RowJudged) -> tuple[UUID, ...]:
    """Give the nodes a row touches: its own, and what the creation it makes moves."""
    if outcome.creation is not None:
        return outcome.creation.touched
    if outcome.placed is not None:
        return outcome.placed.touched
    return (row.node_id,)


def _written_line(write: Write, row: PastedRow, outcome: RowJudged) -> None:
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


def write_row(write: Write, ground: Ground, row: PastedRow, outcome: RowJudged) -> None:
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


def bearer_of(write: Write, row: PastedRow, outcome: RowJudged) -> UUID | None:
    """Give the task that bears the line a row writes or creates; none for a row of a task."""
    if outcome.placed is not None:
        return outcome.placed.parent_id
    if outcome.cells is not None:
        return write.tree.nodes[row.node_id].parent_id
    return None


def blamed(write: Write, judged: list[tuple[PastedRow, RowJudged]]) -> dict[UUID, Named]:
    """Name, by task, the tasks a paste beyond the horizon is refused for, each by its first row.

    A task is named by its node, its label and the row of the block that writes it (#3624), the
    node null for a task created; a row of a line names the task that bears it. The engine finds
    the task that carries the structure beyond the horizon: the refusal names that one, a task of
    the paste (#2606), or, as the tree has it, the one the paste moves that is none of its rows, a
    successor it pushes (WF-PLA-0150-A).
    """
    every: dict[UUID, Named] = {}
    for row, outcome in judged:
        bearer = bearer_of(write, row, outcome)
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


def _moved_down(outcome: RowJudged) -> tuple[UUID, ...]:
    """Give the nodes the creation of a row moves down: the siblings, or the lines, after it."""
    if outcome.creation is not None:
        return outcome.creation.shifted
    if outcome.placed is not None:
        return outcome.placed.shifted
    return ()


def shifted(judged: Iterable[tuple[PastedRow, RowJudged]], written: Collection[UUID]) -> list[UUID]:
    """Give the nodes the creations of a paste moved down without writing them, once each.

    The answer names them with the nodes written, as a write of the structure that moves a rank
    does (US-3970).
    """
    moved = dict.fromkeys(each for _, outcome in judged for each in _moved_down(outcome))
    return [each for each in moved if each not in written]
