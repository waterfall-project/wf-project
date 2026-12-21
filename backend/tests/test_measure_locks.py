# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The locks the marking holds, as the measure reads them (US-4870/L2, #6753).

The tool is no requirement's: its tests cite the story whose criteria it carries.
"""

from typing import TYPE_CHECKING

import pytest
from estimate_support import costing
from occurrence_support import occurring
from projects_support import scene as make_scene
from risks_support import Costed, costed
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from measure.branches import Steps, held_by_marking, locks_measure, measure_project
from measure.locks import Hold, holding, takes_rows
from measure.target import Target
from waterfall.core.planning.interface import Place
from waterfall.core.projects.interface import Viewer
from waterfall.core.revisions.interface import MAIN, list_cost_structures
from waterfall.core.revisions.tables import Revision
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Database
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

pytestmark = pytest.mark.story("US-4870")


@pytest.fixture
def project(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give a project costed, its risk declared, its own estimate whole in its second revision."""
    stage = make_scene(api, owner, database, realm)
    made = costed(api, stage, costing(stage.database))
    occurring(api, made)
    return made


def _target(project: Costed) -> Target:
    database = project.stage.database
    manager = project.stage.manager.user_id
    with database.transaction() as session:
        revision_id = session.scalars(
            select(Revision.id).where(
                Revision.project_id == project.project_id, Revision.status == "draft"
            )
        ).one()
        structures = list_cost_structures(
            session, project.project_id, revision_id, Viewer(manager, ())
        )
    main = next(each.structure_id for each in structures if each.kind == MAIN)
    return Target(Place(project.project_id, revision_id, main), 0, manager)


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO node (id, project_id) VALUES (%(id)s, %(project_id)s)",
        "UPDATE node SET label = %(label)s WHERE id = %(id)s",
        'DELETE FROM "task" WHERE project_id = %(project_id)s',
        "WITH moved AS (DELETE FROM node WHERE id = 1 RETURNING id) SELECT id FROM moved",
        "SELECT task.id FROM task WHERE task.id = %(id)s FOR UPDATE",
        "SELECT node.id FROM revision JOIN node ON node.id = 1 FOR NO KEY UPDATE",
    ],
)
def test_a_statement_that_writes_or_locks_a_row_of_a_task_or_a_node_is_one_that_holds(
    statement: str,
) -> None:
    """[US-4870] a statement that writes or locks a row of a task or of a node opens the window."""
    assert takes_rows(statement)


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT node.id FROM node WHERE node.id = %(id)s",
        "SELECT revision.id FROM revision WHERE revision.id = %(id)s FOR UPDATE",
        "UPDATE task_link SET kind = 'fs' WHERE id = 1",
        "INSERT INTO node_label (id) VALUES (1)",
        "DELETE FROM estimate_line WHERE id = 1",
    ],
)
def test_a_reading_or_another_table_holds_no_row_of_a_task_or_a_node(statement: str) -> None:
    """[US-4870] a reading, or another table, opens no window."""
    assert not takes_rows(statement)


def test_a_block_that_writes_no_row_of_a_task_reads_none_held(
    project: Costed, owner: Engine
) -> None:
    """[US-4870] a block that writes no row says none held, and holds the revision."""
    with Session(owner) as session, holding(session) as held:
        session.execute(text("SELECT 1"))
        session.execute(select(Revision.id).where(Revision.project_id == project.project_id))
    assert held.rows is None
    assert held.revision > 0


def _listeners(session: Session) -> int:
    return len(session.connection().dispatch.before_cursor_execute)


def test_a_block_holds_the_rows_from_its_first_write_and_the_probe_is_lifted_after(
    project: Costed, owner: Engine
) -> None:
    """[US-4870] the rows are held from the first write, and the probe is lifted after."""
    with Session(owner) as session:
        try:
            before = _listeners(session)
            with holding(session) as held:
                assert _listeners(session) == before + 1
                session.execute(text("SELECT pg_sleep(0.05)"))
                session.execute(
                    text("UPDATE node SET id = id WHERE project_id = :project AND false"),
                    {"project": project.project_id},
                )
                session.execute(text("SELECT pg_sleep(0.05)"))
            assert held.rows is not None
            assert 0.05 <= held.rows < held.revision
            assert held.revision >= 0.1
            assert _listeners(session) == before
        finally:
            session.rollback()


def _refused(session: Session) -> None:
    with holding(session):
        message = "refused"
        raise RuntimeError(message)


def test_a_block_that_raises_lifts_the_probe_and_says_what_it_raised(owner: Engine) -> None:
    """[US-4870] a block that raises lifts the probe, and the error goes on."""
    with Session(owner) as session:
        try:
            before = _listeners(session)
            with pytest.raises(RuntimeError, match="refused"):
                _refused(session)
            assert _listeners(session) == before
        finally:
            session.rollback()


def test_the_marking_run_as_the_worker_runs_it_says_how_long_it_held_the_rows(
    project: Costed, owner: Engine
) -> None:
    """[US-4870] #6753: the hold of the rows is in the report, the marking rolled back."""
    database = project.stage.database
    target = _target(project)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        measures = {
            each.name: each for each in measure_project(database, Database(owner), target, "P", 2)
        }

    held = measures["locks held by the marking [P]"]
    assert held.summary is not None
    assert held.summary.runs == 2
    assert held.summary.median <= float(held.facts["revision_lock_median_ms"]) / 1000
    assert held.summary.worst <= float(held.facts["revision_lock_worst_ms"]) / 1000
    assert held.facts["api_lock_timeout_ms"] == 10_000
    assert held.facts["row_locks_longer_than_timeout"] == 0
    with database.transaction() as session:
        status = session.scalar(
            select(Revision.status).where(Revision.id == target.place.revision_id)
        )
    assert status == "draft"


def test_the_pass_that_counts_does_not_mark_again(project: Costed, owner: Engine) -> None:
    target = _target(project)
    steps = Steps(counting=True)
    with Session(owner) as session:
        held_by_marking(session, target, steps)
        session.rollback()
    assert steps.holds == []


def test_a_row_lock_longer_than_the_timeout_of_the_api_is_counted() -> None:
    """[US-4870] #6753: only the holds above the 10 s of the API count, the others do not."""
    measure = locks_measure("P", [Hold(32.0, 29.0), Hold(32.0, 9.0)])
    assert measure.facts["row_locks_longer_than_timeout"] == 1
    assert measure.summary is not None
    assert len(measure.notes) == 3


def test_a_marking_that_locked_no_row_has_no_summary_and_says_so() -> None:
    """[US-4870] #6753: no row held, no summary, a note, and the revision still reported."""
    measure = locks_measure("P", [Hold(1.0, None)])
    assert measure.summary is None
    assert "row_locks_longer_than_timeout" not in measure.facts
    assert measure.facts["revision_lock_worst_ms"] == 1000.0
    assert measure.notes == ("the marking wrote and locked no row of a task or of a node",)
