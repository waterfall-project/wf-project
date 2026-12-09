# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What counts the activity of the API: the cells a write of a grid wrote (US-4420).

A route that writes one cell of a grid declares ``Depends(cell_written(grid))``: the cell is
counted once the route has answered, and not if it raised — a refused write wrote nothing. A paste
writes as many cells as its plan holds: its route says how many with ``count_pasted`` and declares
``Depends(pasted_cells, scope="function")``, the scope of the transaction it reads that in: the
cells are counted as the route returns, a moment before the transaction commits. The counters
are those of the process that serves the request, and their labels the names of the grids, never
what was written.
"""

from typing import TYPE_CHECKING, Annotated, cast

from fastapi import Depends, Request

from waterfall.api.authentication import Transaction
from waterfall.platform.metrics import ApiMetrics

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from sqlalchemy.orm import Session

# Where a paste says, in the session of its transaction, the grid it wrote and how many cells.
PASTED = "cells_pasted"


def metrics_of(request: Request) -> ApiMetrics:
    """Give the counters of the process that serves the request."""
    return cast("ApiMetrics", request.app.state.observed.requests)


Counting = Annotated[ApiMetrics, Depends(metrics_of)]
# The transaction of the request, the one its route writes in and says its cells in.
Pasting = Transaction


def cell_written(grid: str) -> Callable[[Counting], Iterator[None]]:
    """Give what counts one cell written in a grid, once the route that declares it has answered."""

    def count(counting: Counting) -> Iterator[None]:
        yield
        counting.cells_written(grid)

    return count


def count_pasted(session: Session, grid: str, cells: int) -> None:
    """Say, in the transaction of a paste, the grid it wrote and the cells it wrote there."""
    session.info[PASTED] = (grid, cells)


def pasted_cells(counting: Counting, session: Pasting) -> Iterator[None]:
    """Count the cells a paste said it wrote, once its route has answered."""
    yield
    grid, cells = session.info.pop(PASTED, ("", 0))
    if cells:
        counting.cells_written(grid, cells)
