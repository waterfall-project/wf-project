# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What counts the activity of the API: the cells a write of a grid wrote (US-4420).

A route that writes one cell of a grid declares ``Depends(cell_written(grid))``: the cell is
counted once the route has answered, and not if it raised — a refused write wrote nothing. A paste
writes as many cells as its plan holds: its route takes a ``PasteCount`` (``Depends(pasted)``) and
fills it with the grid and the cells it wrote. Both are dependencies of the scope of the request,
which closes after the transaction of the route (``Transaction``, of the scope of the function):
what they count is counted once that transaction is committed, and not if its commit fails.
The counters are those of the process that serves the request, and their labels the names of the
grids, never what was written.

What a cell is, for the counter: one write of one cell of a grid. A write of several fields of a
row at once counts one; a paste counts the rows it wrote times the columns of its block, and a
paste of rows copied from a grid the nodes the copy created; the creation of a node, and an undo or
a redo, count none. The count is approximate: it says the activity of the grids, not a tally.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Request

from waterfall.api.system import observed_of
from waterfall.platform.metrics import ApiMetrics

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator


def metrics_of(request: Request) -> ApiMetrics:
    """Give the counters of the process that serves the request."""
    return observed_of(request).requests


Counting = Annotated[ApiMetrics, Depends(metrics_of)]


def cell_written(grid: str) -> Callable[[Counting], Iterator[None]]:
    """Give what counts one cell written in a grid, once the route that declares it has answered."""

    def count(counting: Counting) -> Iterator[None]:
        yield
        counting.cells_written(grid)

    return count


@dataclass(slots=True)
class PasteCount:
    """What a paste says it wrote, for the route to fill: its grid and its cells."""

    grid: str = ""
    cells: int = 0

    def wrote(self, grid: str, cells: int) -> None:
        """Say the grid a paste wrote in and the cells it wrote there."""
        self.grid, self.cells = grid, cells


def pasted(counting: Counting) -> Iterator[PasteCount]:
    """Give what a paste fills; count it once the route has answered and its transaction ended."""
    count = PasteCount()
    yield count
    if count.cells:
        counting.cells_written(count.grid, count.cells)


Pasting = Annotated[PasteCount, Depends(pasted)]
