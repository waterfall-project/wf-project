# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A comparison a grid asks reads the reading kept of its base, as the rows give it (US-5430).

The criterion of US-5430 this lot closes, its own: « les réponses sont inchangées ». The planning,
the estimate and the remaining to commit compare the current revision under their kinds, a sort or a
progress, which ``compared_body`` judges on what the nodes are written with, the base read as it is
kept (``read_whole``): each body is the one the rows give, to the byte, on the two pairs of the
witness — two marked revisions, and the current one with the marked one it copies —, the
inscriptions of the tasks joined. The sort of lines already written orders them as the sort that
reads them does (``sort_lines``), on every column.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_kept_readings import kept_row, place_of
from test_reading_bodies import ESTIMATE_FIELDS
from test_witness_projects import PRJ_001, REVISION_100, REVISION_101, REVISION_102

import waterfall.api.comparison
from waterfall.api.comparison import compared_body, comparison_body
from waterfall.api.contract.models import NodeColumn
from waterfall.api.nodes import node_body, nodes_body, read_body
from waterfall.core.estimate.interface import ComparisonAsked, compare_revisions, line_sort
from waterfall.core.estimate.reading import sort_written
from waterfall.core.planning.interface import LineSort, NodeFilters, list_records
from waterfall.core.planning.tables import Node, TrackingEntry

if TYPE_CHECKING:
    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5430")

PAIRS = {
    "two marked revisions": (REVISION_100, REVISION_101),
    "the current one": (REVISION_101, REVISION_102),
}
PLANNING = frozenset({"task.label", "task.start", "task.finish", "task.tracking", "predecessors"})
ESTIMATE = frozenset(ESTIMATE_FIELDS.split(","))
DESCENDING = LineSort("base_amount", descending=True)
# The filters a comparison judges on the nodes written, alone then together, and what it asks
# besides: the marks kept, the nodes in difference retained, the fields.
ASKED: dict[str, tuple[NodeFilters, tuple[str, ...] | None, bool, frozenset[str] | None]] = {
    "the planning": (NodeFilters(kinds=("task",)), None, False, PLANNING),
    "the tasks whole": (NodeFilters(kinds=("task",)), None, False, None),
    "the lines": (NodeFilters(kinds=("estimate_line",)), None, False, None),
    "the estimate sorted": (NodeFilters(sort=DESCENDING), None, False, ESTIMATE),
    "sorted by a label": (
        NodeFilters(sort=LineSort("subproject", descending=False)),
        None,
        False,
        None,
    ),
    "sorted by a column of the task": (
        NodeFilters(sort=LineSort("start", descending=True)),
        None,
        False,
        None,
    ),
    "the remaining to commit": (NodeFilters(progress=("started",)), None, True, None),
    "a progress alone": (NodeFilters(progress=("not_started",)), None, False, None),
    "two progresses, the differences": (
        NodeFilters(progress=("not_started", "started")),
        None,
        True,
        ESTIMATE,
    ),
    "the differences, no progress": (NodeFilters(kinds=("task",)), None, True, None),
    "every filter together": (
        NodeFilters(kinds=("estimate_line",), progress=("started", "completed"), sort=DESCENDING),
        ("modified", "removed"),
        True,
        ESTIMATE,
    ),
}


def _inscribed(session: Session) -> None:
    """Inscribe every tenth task of the project to the time/time tracking, those not inscribed."""
    now = session.execute(select(func.now())).scalar_one()
    held = set(session.scalars(select(TrackingEntry.lineage_id)))
    tasks = session.scalars(
        select(Node.lineage_id)
        .where(Node.project_id == PRJ_001, Node.kind == "task")
        .distinct()
        .order_by(Node.lineage_id)
    ).all()
    for lineage in tasks[::10]:
        if lineage not in held:
            session.add(
                TrackingEntry(
                    id=uuid4(),
                    project_id=PRJ_001,
                    lineage_id=lineage,
                    kind="milestone_tracking",
                    timeline_id=None,
                    created_at=now,
                    updated_at=now,
                )
            )
    session.flush()


@pytest.mark.parametrize("pair", list(PAIRS))
def test_a_comparison_of_a_grid_reads_what_is_kept_the_same_body_as_the_rows(
    witness: Database, monkeypatch: pytest.MonkeyPatch, pair: str
) -> None:
    # Each form is read from the rows, then by the route, which is refused the rows; the tasks
    # inscribed after the reading of the base is kept bear their inscriptions alike.
    def refused(*_: object) -> None:
        pytest.fail("the comparison reads the rows")

    monkeypatch.setattr(waterfall.api.comparison, "compare_revisions", refused)
    with Session(witness.engine) as session:
        compared_body(session, PRJ_001, ComparisonAsked(*PAIRS[pair], NodeFilters()), None)
        _inscribed(session)
        for name, (filters, differences, widened, fields) in ASKED.items():
            asked = ComparisonAsked(*PAIRS[pair], filters, differences, widened)
            rows = comparison_body(compare_revisions(session, PRJ_001, asked, node_body), fields)
            kept = compared_body(session, PRJ_001, asked, fields)
            assert read_body(kept).body == read_body(rows).body, name
            assert kept["items"], name
            if name == "the planning":
                inscribed = [each for each in kept["items"] if each["task"]["tracking"]]
                assert len(inscribed) > len(kept["items"]) / 20
        session.rollback()


def test_a_filter_the_nodes_written_do_not_answer_reads_the_rows(
    witness: Database,
) -> None:
    # A search, asked with the kinds of the planning, is the database's: nothing is kept for it.
    asked = ComparisonAsked(
        REVISION_100, REVISION_101, NodeFilters(kinds=("task",), search="revue")
    )
    with witness.transaction() as session:
        compared_body(session, PRJ_001, asked, None)
    assert kept_row(witness, place_of(witness, REVISION_100)) is None


def _lines(body: dict[str, Any]) -> dict[UUID, dict[str, Any]]:
    return {
        UUID(each["node_id"]): each["estimate_line"]
        for each in body["items"]
        if each["estimate_line"] is not None
    }


@pytest.mark.parametrize("descending", [False, True])
def test_lines_written_are_sorted_as_the_lines_read_on_every_column(
    witness: Database, *, descending: bool
) -> None:
    place = place_of(witness, REVISION_102)
    with witness.transaction() as session:
        lines = _lines(nodes_body(list_records(session, place, NodeFilters())))
        sorted_by = 0
        for column in NodeColumn:
            sort = LineSort(column.value, descending=descending)
            expected = line_sort(session, PRJ_001, [*lines], sort)
            assert sort_written(lines, sort) == expected, column
            sorted_by += expected is not None
    assert sorted_by == 16
