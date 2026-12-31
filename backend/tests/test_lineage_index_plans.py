# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The nodes of a project are read by their lineage through an index (US-5400, #4484).

Whether a node still holds a lineage is asked of every revision of the project, at each deletion of
tasks and by the preferences of a user: ``ix_node_project_id`` answers (``0085``), where the whole
partition was read. The readings that name a structure besides are held to an index too, that of the
structures or that of the lineages. The partition is never analysed, analysed with one revision, or
with all; the statements the service sends are run again under ``EXPLAIN (ANALYZE)``, with their
values then by the generic plan (sql.md, « Une égalité paramétrée sur toutes les partitions »).
"""

from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

import pytest
from project_rows import MARKED, insert_revision, insert_structure, projects_with_partitions
from sqlalchemy import event, text, update
from sqlalchemy.orm import Session
from test_revision_facts_plans import scans
from test_subproject_guard_plans import PLANS, explained

from waterfall.core.planning.inscriptions import delete_orphan_inscriptions
from waterfall.core.planning.interface import (
    lineages_held,
    milestone_forecasts,
    nodes_of_lineages,
    task_of_lineage,
)
from waterfall.core.revisions.tables import Revision
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from uuid import UUID

    from sqlalchemy import Connection, Engine

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5400")

# The revisions written, the lineages each holds, and those asked.
REVISIONS = 12
LINEAGES = 2000
ASKED = 3
# After which revision the partition is analysed: never, the first, the last.
ANALYSED = {"never": None, "one": 1, "every": REVISIONS}

WRITE_NODES = text(
    "INSERT INTO node (project_id, id, revision_id, structure_id, lineage_id, kind, rank,"
    " created_at, updated_at) SELECT :project, uuidv7(), :revision, :structure, lineage, 'task',"
    " rank, now(), now()"
    " FROM unnest(CAST(:lineages AS uuid[])) WITH ORDINALITY AS held (lineage, rank)"
)
WRITE_TASKS = text(
    "INSERT INTO task (project_id, node_id, revision_id, structure_id, kind, label,"
    " scheduling_mode, duration_value, duration_unit, start_date, start_hours, finish_date,"
    " finish_hours, progress, is_critical) SELECT project_id, id, revision_id, structure_id,"
    " kind, 'Conception', 'automatic', 1, 'd', '2026-11-09', 0, '2026-11-09', 8, 'not_started',"
    " false FROM node WHERE project_id = :project AND revision_id = :revision"
)


def write_revisions(
    connection: Connection, project_id: UUID, lineages: list[UUID], analysed: int | None
) -> tuple[UUID, UUID]:
    """Write the revisions, each a task of every lineage; give the last and its main structure."""
    partitions = [f"{each}_p_{project_id.hex}" for each in ("node", "task")]
    for each in partitions:
        # The statistics stay as the case writes them.
        connection.execute(text(f"ALTER TABLE {each} SET (autovacuum_enabled = false)"))
    revision_id, structure_id = new_id(), new_id()
    for number in range(1, REVISIONS + 1):
        revision_id, structure_id = new_id(), new_id()
        connection.execute(insert_revision(project_id, id=revision_id))
        connection.execute(insert_structure(project_id, revision_id, id=structure_id))
        place = {"project": project_id, "revision": revision_id}
        nodes = {**place, "structure": structure_id, "lineages": lineages}
        connection.execute(WRITE_NODES, nodes)
        connection.execute(WRITE_TASKS, place)
        if number < REVISIONS:
            named = {**MARKED, "version_name": f"v{number}"}
            connection.execute(update(Revision).where(Revision.id == revision_id).values(**named))
        if number == analysed:
            for each in partitions:
                connection.execute(text(f"ANALYZE {each}"))
    return revision_id, structure_id


@contextmanager
def played(connection: Connection, plan_mode: str) -> Generator[list[dict[str, Any]]]:
    """Collect the plan of each reading of the nodes by lineage, run as the service sends it."""
    plans: list[dict[str, Any]] = []

    def hear(_connection: Any, cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        if "FROM node" in statement and "node.lineage_id" in statement:
            plans.append(explained(cursor, statement, parameters, plan_mode))

    event.listen(connection, "before_cursor_execute", hear)
    try:
        yield plans
    finally:
        event.remove(connection, "before_cursor_execute", hear)


each_state = pytest.mark.parametrize("analysed", ANALYSED.values(), ids=ANALYSED)
each_plan = pytest.mark.parametrize("plan_mode", PLANS, ids=["custom", "generic"])


def rows_of(scan: dict[str, Any]) -> int:
    """Count the rows a scan read, kept or not."""
    return round(
        (scan["Actual Rows"] + scan.get("Rows Removed by Filter", 0)) * scan["Actual Loops"]
    )


def orphans(session: Session, project_id: UUID, lineages: list[UUID]) -> None:
    """Delete the inscriptions of the lineages no node holds, as a deletion of tasks does."""
    delete_orphan_inscriptions(session, project_id, lineages)


def held(session: Session, project_id: UUID, lineages: list[UUID]) -> None:
    """Ask which lineages a node holds, as the preferences of a user do."""
    lineages_held(session, project_id, lineages)


@each_plan
@each_state
@pytest.mark.parametrize("asking", [orphans, held])
def test_whether_a_node_holds_a_lineage_is_read_by_the_index_of_the_lineages(
    database: Database,
    owner: Engine,
    asking: Callable[[Session, UUID, list[UUID]], None],
    analysed: int | None,
    plan_mode: str,
) -> None:
    # « une lecture de node par sa lignée passe par un index » : of a lineage every revision holds,
    # the nodes that hold it and no other; of one no node holds any more, none.
    del database
    lineages = [new_id() for _ in range(LINEAGES)]
    with projects_with_partitions(owner) as projects, owner.connect() as connection:
        project_id = projects[0]
        # Never committed: the rows leave with the connection.
        write_revisions(connection, project_id, lineages, analysed)
        with played(connection, plan_mode) as plans, Session(connection) as session:
            asking(session, project_id, lineages[:ASKED])
            asking(session, project_id, [new_id()])
        connection.rollback()
    read = [scans(plan, f"node_p_{project_id.hex}") for plan in plans]
    assert [len(each) for each in read] == [1, 1], plans
    for (scan,), most in zip(read, (ASKED * REVISIONS, 0), strict=True):
        condition = scan.get("Index Cond", scan.get("Recheck Cond", ""))
        assert "lineage_id" in condition, scan
        assert rows_of(scan) == most, scan


@each_plan
@each_state
def test_a_lineage_of_a_structure_is_read_by_an_index(
    database: Database, owner: Engine, analysed: int | None, plan_mode: str
) -> None:
    # « lines.py, milestone_dates.py » : these name the structure too, whose nodes are the most
    # they read, by its index or by that of the lineages, whichever the planner prefers. One state
    # is not held: never analysed, the partition gives every task of the project, by its key of the
    # kinds, to ``milestone_forecasts``, as before the index.
    del database
    lineages = [new_id() for _ in range(LINEAGES)]
    with projects_with_partitions(owner) as projects, owner.connect() as connection:
        project_id = projects[0]
        revision_id, structure_id = write_revisions(connection, project_id, lineages, analysed)
        with played(connection, plan_mode) as plans, Session(connection) as session:
            asked = lineages[:ASKED]
            nodes = nodes_of_lineages(session, project_id, structure_id, asked)
            dates = milestone_forecasts(session, project_id, asked, [revision_id])
            task = task_of_lineage(session, project_id, structure_id, asked[0])
        connection.rollback()
    assert set(nodes) == set(dates[revision_id]) == set(asked)
    assert task is not None
    read = [scans(plan, f"node_p_{project_id.hex}") for plan in plans]
    assert [len(each) for each in read] == [1, 1, 1], plans
    of_dates = LINEAGES * (REVISIONS if analysed is None else 1)
    for (scan,), most in zip(read, (LINEAGES, of_dates, LINEAGES), strict=True):
        assert scan["Node Type"] != "Seq Scan", scan
        assert rows_of(scan) <= most, scan
