# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the revisions of a list bear is read by an index, one node for each (US-5400).

``listRevisions`` asks of all its revisions at once which bear a kind of node, and which main
structures have a task. Each statement probes each row for one node: what it reads does not grow
with the content of the revisions. The rows come from an ``unnest``, of which the planner knows no
value (sql.md, « Une égalité paramétrée sur toutes les partitions »): the way each probe is written
gives it to its index, with no setting. The partition is never analysed, analysed with one revision,
or before the last revision asked is written; the statement the service sends is played again under
``EXPLAIN (ANALYZE)``, on its connection, and the rows it read are counted.
"""

import json
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

import pytest
from project_rows import MARKED, insert_revision, insert_structure, projects_with_partitions
from sqlalchemy import event, text, update
from sqlalchemy.orm import Session

from waterfall.core.planning.interface import revisions_bearing, structures_with_task
from waterfall.core.revisions.tables import Revision
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from uuid import UUID

    from sqlalchemy import Engine

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5400")

# The revisions written, and the nodes of each, tasks and lines in turn: enough for the planner to
# leave the index of the revisions, when it may, in a partition never analysed.
REVISIONS = 24
NODES = 10000
# After which revision the partition is analysed: never, with one revision seen, or with all but
# the last, which the statistics then do not know.
ANALYSED = (None, 1, REVISIONS - 1)

# Tasks and lines in turn, each with an identifier of the time it is written, as the server gives.
WRITE_NODES = text(
    "INSERT INTO node (project_id, id, revision_id, structure_id, lineage_id, kind, rank,"
    " created_at, updated_at) SELECT :project, uuidv7(), :revision, :structure, uuidv7(),"
    " CASE WHEN number % 2 = 1 THEN 'task' ELSE 'estimate_line' END, number, now(), now()"
    " FROM generate_series(1, :n) AS number"
)


def written(owner: Engine, project_id: UUID, number: int) -> tuple[UUID, UUID]:
    """Write a marked revision, its main structure and its nodes; give the two first."""
    revision_id, structure_id = new_id(), new_id()
    with owner.begin() as connection:
        connection.execute(insert_revision(project_id, id=revision_id))
        connection.execute(insert_structure(project_id, revision_id, id=structure_id))
        connection.execute(
            WRITE_NODES,
            {"project": project_id, "revision": revision_id, "structure": structure_id, "n": NODES},
        )
        marked = {**MARKED, "version_name": f"v{number}"}
        connection.execute(update(Revision).where(Revision.id == revision_id).values(**marked))
    return revision_id, structure_id


@contextmanager
def played(engine: Engine) -> Generator[list[dict[str, Any]]]:
    """Collect the plan of each statement on the nodes, run as the service sends it."""
    plans: list[dict[str, Any]] = []

    def hear(_connection: Any, cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        if "FROM node" not in statement:
            return
        explained = cursor.connection.execute(
            f"EXPLAIN (ANALYZE, FORMAT JSON) {statement}", parameters
        )
        held = explained.fetchone()[0]
        plans.append((json.loads(held) if isinstance(held, str) else held)[0]["Plan"])

    event.listen(engine, "before_cursor_execute", hear)
    try:
        yield plans
    finally:
        event.remove(engine, "before_cursor_execute", hear)


def scans(plan: dict[str, Any], partition: str) -> list[dict[str, Any]]:
    """Give the nodes of a plan that read a partition, in its whole tree."""
    found = [plan] if plan.get("Relation Name") == partition else []
    return found + [each for child in plan.get("Plans", ()) for each in scans(child, partition)]


def the_bearing_revisions(
    session: Session, project_id: UUID, revisions: list[UUID], structures: list[UUID]
) -> frozenset[UUID]:
    """Ask which revisions bear a line."""
    del structures
    return revisions_bearing(session, project_id, revisions, "estimate_line")


def the_structures_with_a_task(
    session: Session, project_id: UUID, revisions: list[UUID], structures: list[UUID]
) -> frozenset[UUID]:
    """Ask which structures have a task at their first level."""
    del revisions
    return structures_with_task(session, project_id, structures)


@pytest.mark.parametrize("analysed", ANALYSED, ids=["never", "after_one", "after_all_but_one"])
@pytest.mark.parametrize(
    ("asked", "key"),
    [(the_bearing_revisions, "revision_id"), (the_structures_with_a_task, "structure_id")],
)
def test_each_row_asked_is_probed_for_one_node_by_its_index(
    database: Database,
    owner: Engine,
    asked: Callable[[Session, UUID, list[UUID], list[UUID]], frozenset[UUID]],
    key: str,
    analysed: int | None,
) -> None:
    # « sur un projet à nombreuses révisions » : whatever the statistics of the partition know of
    # its revisions.
    del database
    with projects_with_partitions(owner) as projects:
        project_id = projects[0]
        partition = f"node_p_{project_id.hex}"
        with owner.begin() as connection:
            # The statistics stay as the case writes them.
            connection.execute(text(f"ALTER TABLE {partition} SET (autovacuum_enabled = false)"))
        held: list[tuple[UUID, UUID]] = []
        for number in range(1, REVISIONS + 1):
            held.append(written(owner, project_id, number))
            if number == analysed:
                with owner.begin() as connection:
                    connection.execute(text(f"ANALYZE {partition}"))
        revisions = [revision_id for revision_id, _ in held]
        structures = [structure_id for _, structure_id in held]
        with played(owner) as plans, Session(owner) as session, session.begin():
            found = asked(session, project_id, revisions, structures)
    assert found == frozenset(revisions if key == "revision_id" else structures)
    assert len(plans) == 1
    read = scans(plans[0], partition)
    assert read, plans
    for scan in read:
        assert scan["Node Type"] in {"Index Scan", "Index Only Scan"}, scan
        assert key in scan["Index Cond"], scan
        rows = scan["Actual Rows"] + scan.get("Rows Removed by Filter", 0)
        # A task then a line: two nodes at most for each row asked, of the two hundred it bears.
        assert rows * scan["Actual Loops"] <= 2 * REVISIONS, scan
