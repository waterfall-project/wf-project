# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the revisions of a list bear is read by an index, one node for each (US-5400).

``listRevisions`` asks of all its revisions at once which bear a kind of node, and which main
structures have a task. Each statement probes each row for one node: what it reads does not grow
with the content of the revisions. The rows come from an ``unnest``, of which the planner knows no
value, so the statements are held to their indexes (``planned_with``; sql.md, « Une égalité
paramétrée sur toutes les partitions »). The partition is analysed before the revision asked is
written, so that its sample misses it; the statement the service sends is played again under
``EXPLAIN (ANALYZE)``, on its connection and under its settings, and the rows it read are counted.
"""

import json
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

import pytest
from planning_support import node_row
from project_rows import MARKED, insert_revision, insert_structure, projects_with_partitions
from sqlalchemy import event, insert, text, update
from sqlalchemy.orm import Session

from waterfall.core.planning.interface import revisions_bearing, structures_with_task
from waterfall.core.planning.tables import Node
from waterfall.core.revisions.tables import Revision
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from uuid import UUID

    from sqlalchemy import Engine

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5400")

# The revisions written, and the nodes of each: tasks and lines in turn.
REVISIONS = 6
NODES = 200
KINDS = ("task", "estimate_line")


def written(owner: Engine, project_id: UUID, number: int) -> tuple[UUID, UUID]:
    """Write a marked revision, its main structure and its nodes; give the two first."""
    revision_id, structure_id = new_id(), new_id()
    with owner.begin() as connection:
        connection.execute(insert_revision(project_id, id=revision_id))
        connection.execute(insert_structure(project_id, revision_id, id=structure_id))
        nodes = [
            node_row(
                project_id,
                revision_id,
                structure_id,
                id=new_id(),
                kind=KINDS[rank % 2],
                rank=rank + 1,
            )
            for rank in range(NODES)
        ]
        connection.execute(insert(Node), nodes)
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


@pytest.mark.parametrize(
    ("asked", "key"),
    [(the_bearing_revisions, "revision_id"), (the_structures_with_a_task, "structure_id")],
)
def test_each_row_asked_is_probed_for_one_node_by_its_index(
    database: Database,
    owner: Engine,
    asked: Callable[[Session, UUID, list[UUID], list[UUID]], frozenset[UUID]],
    key: str,
) -> None:
    # « sur un projet à nombreuses révisions » : the last revision is one the statistics of the
    # partition do not know.
    del database
    with projects_with_partitions(owner) as projects:
        project_id = projects[0]
        held = [written(owner, project_id, number) for number in range(REVISIONS - 1)]
        partition = f"node_p_{project_id.hex}"
        with owner.begin() as connection:
            connection.execute(text(f"ANALYZE {partition}"))
        held.append(written(owner, project_id, REVISIONS))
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
