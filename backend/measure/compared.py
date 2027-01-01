# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Where the time of ``compareRevisions`` goes, as each grid of the journey asks it (US-5430).

The current revision of the project measured against the last marked one, by the functions of the
route (``compared_body``, then ``read_body``): the tasks of the planning, the estimate sorted by a
column of the line, as a user who keeps a sort opens it, and unsorted, as one who keeps none does,
and the remaining to commit, by its progress and with the nodes in difference besides. Each asks
the fields its grid reads, taken from the sources of the front (``fields_of``). Left out: the guards
of the route, the reading of its query, the transfer and Next.

A comparison is split in three: the execution of its statements by PostgreSQL, the Python that
fetches their rows, reads, unites and writes the nodes, and the response rendered. Each run plays
the same comparison from the rows of both structures besides (``compare_revisions``), what every
other filter still reads: the two in an order that alternates, so that the load of the workstation
weighs on both alike. In one transaction rolled back: the first comparison keeps the reading of the
base if it reads one, and is not counted.
"""

from dataclasses import dataclass
from statistics import median
from time import perf_counter
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from measure.document import marked_place
from measure.figures import ratio, summarise
from measure.page import SOURCES, fields_of
from measure.reading import counting_statements
from measure.report import Measure
from waterfall.api.comparison import compared_body, comparison_body
from waterfall.api.nodes import node_body, read_body
from waterfall.core.estimate.interface import ComparisonAsked, compare_revisions
from waterfall.core.planning.interface import LineSort, NodeFilters

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from typing import Any
    from uuid import UUID

    from measure.target import Target
    from waterfall.platform.database import Database

_MILLISECOND = 1000
_MEGABYTE = 1e6
_NOTE = (
    "sql_ms is the time PostgreSQL executes the statements, the rows fetched after it; python_ms "
    "the rest of the reading, the union and the nodes written as values; render_ms the response "
    "rendered. Each is a median of its own: they need not sum to the median of the whole. rows_ms "
    "is the same comparison read from the rows of both structures, in turn with it"
)


@dataclass(frozen=True, slots=True)
class Form:
    """A comparison as a grid asks it: the grid, what its request names, and its filters."""

    grid: str
    query: str
    filters: NodeFilters
    include_differences: bool = False


FORMS = (
    Form("planning", "kinds=task", NodeFilters(kinds=("task",))),
    Form(
        "estimate",
        "sort_by=base_amount&sort_order=desc",
        NodeFilters(sort=LineSort("base_amount", descending=True)),
    ),
    Form("estimate", "neither filter nor sort", NodeFilters()),
    Form(
        "remaining",
        "progress=started&include_differences",
        NodeFilters(progress=("started",)),
        include_differences=True,
    ),
)


@dataclass(frozen=True, slots=True)
class Compared:
    """One comparison: its whole, its part in PostgreSQL and its rendering, in seconds."""

    seconds: float
    sql: float
    render: float
    statements: int
    nodes: int
    size: int

    @property
    def python(self) -> float:
        """What neither PostgreSQL nor the rendering takes."""
        return self.seconds - self.sql - self.render


def _from_rows(
    session: Session, project_id: UUID, asked: ComparisonAsked, fields: frozenset[str]
) -> dict[str, Any]:
    """Give the body of the comparison read from the rows of both structures."""
    return comparison_body(compare_revisions(session, project_id, asked, node_body), fields)


def _timed(database: Database, comparison: Callable[[], dict[str, Any]]) -> Compared:
    with counting_statements(database) as statements:
        started = perf_counter()
        body = comparison()
        written = perf_counter()
        size = len(read_body(body).body)
        ended = perf_counter()
    return Compared(
        ended - started,
        statements.seconds,
        ended - written,
        statements.count,
        len(body["items"]),
        size,
    )


def _played(
    database: Database,
    project_id: UUID,
    asked: tuple[ComparisonAsked, frozenset[str]],
    runs: int,
) -> tuple[list[Compared], list[Compared]]:
    """Play a comparison as the route gives it and from the rows, in turn; the first is left out."""
    route: list[Compared] = []
    rows: list[Compared] = []
    with Session(database.engine) as session:
        ways = [(compared_body, route), (_from_rows, rows)]
        try:
            for _ in range(runs + 1):
                for way, kept in ways:
                    kept.append(_timed(database, lambda way=way: way(session, project_id, *asked)))
                ways.reverse()
        finally:
            session.rollback()
    return route[1:], rows[1:]


def _ms(values: list[float]) -> float:
    return round(median(values) * _MILLISECOND, 1)


def measure_compared(
    database: Database, target: Target, runs: int, sources: Path = SOURCES
) -> tuple[Measure, ...]:
    """Measure ``compareRevisions`` in each form of ``FORMS``, ``runs`` times after one that warms.

    The current revision of the project against its last marked one; every write rolled back.
    """
    base, current = marked_place(database, target), target.place
    measures: list[Measure] = []
    for form in FORMS:
        asked = ComparisonAsked(
            base.revision_id,
            current.revision_id,
            form.filters,
            include_differences=form.include_differences,
        )
        fields = frozenset(fields_of(sources, form.grid).split(","))
        played, rows = _played(database, current.project_id, (asked, fields), runs)
        whole = summarise([each.seconds for each in played])
        from_rows = summarise([each.seconds for each in rows])
        measures.append(
            Measure(
                f"compareRevisions, {form.grid}, {form.query}",
                whole,
                {
                    "sql_ms": _ms([each.sql for each in played]),
                    "python_ms": _ms([each.python for each in played]),
                    "render_ms": _ms([each.render for each in played]),
                    "statements": played[0].statements,
                    "nodes": played[0].nodes,
                    "body_mb": round(played[0].size / _MEGABYTE, 2),
                    "rows_ms": round(from_rows.median * _MILLISECOND, 1),
                    "rows_spread_ms": round(from_rows.spread * _MILLISECOND, 1),
                    "over_rows": round(ratio(whole.median, from_rows.median), 3),
                },
                notes=(_NOTE,),
            )
        )
    return tuple(measures)
