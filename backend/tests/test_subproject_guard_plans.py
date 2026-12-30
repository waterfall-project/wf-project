# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the guard of the deletion of the subprojects reads does not grow with the revisions.

``listSubprojects`` asks the estimate, of all its subprojects at once, which a marked revision cites
by a line and which the current one bears (US-5750, #7724). It gave the lines of every revision to
the service, thousands for eight subprojects: the database now gives the subprojects alone, and
reads as many lines for twice as many revisions. The statements the service sends are played again
under ``EXPLAIN (ANALYZE)``, on its connection, and the rows they read of the lines and of the nodes
of the project are counted: no duration. The partitions are never analysed, analysed with one
revision, or before the current one is written, which the statistics then do not know (sql.md,
« Une égalité paramétrée sur toutes les partitions »).
"""

import json
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import write_reference
from project_rows import (
    MARKED,
    STAMP,
    insert_revision,
    insert_structure,
    projects_with_partitions,
)
from sqlalchemy import event, insert, text, update
from sqlalchemy.orm import Session

from waterfall.core.estimate.interface import subproject_is_cited, subproject_is_estimated
from waterfall.core.projects.tables import Project, Subproject
from waterfall.core.revisions.tables import Revision
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Generator
    from uuid import UUID

    from sqlalchemy import Connection, Engine

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5750")

# The marked revisions written, then twice as many; the lines of each revision.
MARKED_REVISIONS = 12
LINES = 200

WRITE_NODES = text(
    "INSERT INTO node (project_id, id, revision_id, structure_id, lineage_id, kind, rank,"
    " created_at, updated_at) SELECT :project, uuidv7(), :revision, :structure, uuidv7(),"
    " 'estimate_line', number, now(), now() FROM generate_series(1, :lines) AS number"
)
# The lines of a revision bear in turn each of the subprojects given.
WRITE_LINES = text(
    "INSERT INTO estimate_line (project_id, node_id, revision_id, kind, label, cost_category_id,"
    " resource_role_id, quantity, hours, payment_delay_days, subproject_id, base_amount,"
    " reestimated_amount, consumption_year, created_at, updated_at)"
    " SELECT project_id, id, revision_id, kind, 'Conception', :category, :role, 1, 1, 0,"
    " (CAST(:subprojects AS uuid[]))[1 + rank % cardinality(CAST(:subprojects AS uuid[]))],"
    " 1, 1, 2026, now(), now() FROM node WHERE project_id = :project AND revision_id = :revision"
)


@dataclass(frozen=True)
class Subprojects:
    """The subprojects of a project, by the revisions whose lines bear them."""

    everywhere: UUID
    marked_alone: UUID
    current_alone: UUID
    nowhere: UUID

    def every(self) -> list[UUID]:
        """Give them all."""
        return [self.everywhere, self.marked_alone, self.current_alone, self.nowhere]


def written_subprojects(connection: Connection, project_id: UUID) -> Subprojects:
    """Write the four subprojects of a project."""
    found = Subprojects(new_id(), new_id(), new_id(), new_id())
    connection.execute(
        insert(Subproject),
        [
            {"id": each, "project_id": project_id, "code": f"SP{rank}", "label": "Lot", **STAMP}
            for rank, each in enumerate(found.every())
        ],
    )
    return found


def write_revisions(
    connection: Connection, project_id: UUID, *, marked: int, analysed: int | None
) -> Subprojects:
    """Write marked revisions then the current one, each with its lines; give the subprojects.

    The partitions are analysed once ``analysed`` marked revisions are written, never if none.
    """
    subprojects = written_subprojects(connection, project_id)
    reference = write_reference(connection)
    partitions = [f"{each}_p_{project_id.hex}" for each in ("node", "estimate_line")]
    for each in partitions:
        # The statistics stay as the case writes them.
        connection.execute(text(f"ALTER TABLE {each} SET (autovacuum_enabled = false)"))
    revision_id = new_id()
    for number in range(1, marked + 2):
        revision_id, structure_id = new_id(), new_id()
        is_current = number > marked
        other = subprojects.current_alone if is_current else subprojects.marked_alone
        connection.execute(insert_revision(project_id, id=revision_id))
        connection.execute(insert_structure(project_id, revision_id, id=structure_id))
        place = {"project": project_id, "revision": revision_id}
        connection.execute(WRITE_NODES, {**place, "structure": structure_id, "lines": LINES})
        connection.execute(
            WRITE_LINES,
            {
                **place,
                "category": reference.category,
                "role": reference.role,
                "subprojects": [subprojects.everywhere, other],
            },
        )
        if not is_current:
            named = {**MARKED, "version_name": f"v{number}"}
            connection.execute(update(Revision).where(Revision.id == revision_id).values(**named))
        if number == analysed:
            for each in partitions:
                connection.execute(text(f"ANALYZE {each}"))
    connection.execute(
        update(Project).where(Project.id == project_id).values(current_revision_id=revision_id)
    )
    return subprojects


@contextmanager
def played(connection: Connection) -> Generator[list[dict[str, Any]]]:
    """Collect the plan of each statement on the lines or the nodes, run as the service sends it."""
    plans: list[dict[str, Any]] = []

    def hear(_connection: Any, cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        if "FROM node" not in statement and "FROM estimate_line" not in statement:
            return
        explained = cursor.connection.execute(
            f"EXPLAIN (ANALYZE, FORMAT JSON) {statement}", parameters
        )
        held = explained.fetchone()[0]
        plans.append((json.loads(held) if isinstance(held, str) else held)[0]["Plan"])

    event.listen(connection, "before_cursor_execute", hear)
    try:
        yield plans
    finally:
        event.remove(connection, "before_cursor_execute", hear)


def rows_read(plan: dict[str, Any], partition: str) -> int:
    """Count the rows a plan reads of a partition, kept or not, in its whole tree."""
    own = 0
    if plan.get("Relation Name") == partition:
        each = plan["Actual Rows"] + plan.get("Rows Removed by Filter", 0)
        own = round(each * plan["Actual Loops"])
    return own + sum(rows_read(child, partition) for child in plan.get("Plans", ()))


@dataclass(frozen=True)
class Asked:
    """What the guard answered of the subprojects, and what its statements read and gave."""

    cited: frozenset[UUID]
    estimated: frozenset[UUID]
    lines: int
    nodes: int
    given: int


def ask(connection: Connection, project_id: UUID, subprojects: list[UUID]) -> Asked:
    """Ask the estimate which of the subprojects are cited, and which are estimated."""
    with played(connection) as plans, Session(connection) as session:
        cited = subproject_is_cited(session, project_id, subprojects)
        estimated = subproject_is_estimated(session, project_id, subprojects)
    lines, nodes = (
        sum(rows_read(plan, f"{table}_p_{project_id.hex}") for plan in plans)
        for table in ("estimate_line", "node")
    )
    return Asked(cited, estimated, lines, nodes, sum(round(plan["Actual Rows"]) for plan in plans))


@pytest.mark.parametrize("analysed", [None, 1, MARKED_REVISIONS], ids=["never", "one", "marked"])
def test_the_guard_reads_as_many_lines_for_twice_as_many_revisions(
    database: Database, owner: Engine, analysed: int | None
) -> None:
    # « un test tient le compte de lignes lues quand les révisions doublent »: of a subproject the
    # lines of every revision bear, of one the marked ones alone, the current one alone, or none.
    del database
    asked: list[Asked] = []
    for marked in (MARKED_REVISIONS, 2 * MARKED_REVISIONS):
        with projects_with_partitions(owner) as projects, owner.connect() as connection:
            project_id = projects[0]
            # Never committed: the reference and the lines leave with the connection.
            held = write_revisions(connection, project_id, marked=marked, analysed=analysed)
            found = ask(connection, project_id, held.every())
            connection.rollback()
        assert found.cited == {held.everywhere, held.marked_alone}
        assert found.estimated == {held.everywhere, held.current_alone}
        asked.append(found)
    once, twice = asked
    assert (twice.lines, twice.nodes) == (once.lines, once.nodes)
    # Fewer than two revisions hold, one of them walked whole for the subproject it does not bear.
    assert once.lines <= 2 * LINES, once
    # Two subprojects cited and two estimated: they are given, never their lines.
    assert (once.given, twice.given) == (4, 4)


def test_a_subproject_no_line_bears_is_answered_without_reading_a_line(
    database: Database, owner: Engine
) -> None:
    # The worst of an existence: nothing stops the search. The index of the subprojects answers.
    del database
    with projects_with_partitions(owner) as projects, owner.connect() as connection:
        project_id = projects[0]
        held = write_revisions(connection, project_id, marked=MARKED_REVISIONS, analysed=1)
        found = ask(connection, project_id, [held.nowhere])
        connection.rollback()
    assert found == Asked(frozenset(), frozenset(), lines=0, nodes=0, given=0)


def test_a_project_without_a_current_revision_cites_by_every_line_and_estimates_none(
    database: Database, owner: Engine
) -> None:
    # Every revision is marked once none is current: a line of any cites its subproject.
    del database
    with projects_with_partitions(owner) as projects, owner.connect() as connection:
        project_id = projects[0]
        held = write_revisions(connection, project_id, marked=1, analysed=None)
        connection.execute(
            update(Project).where(Project.id == project_id).values(current_revision_id=None)
        )
        found = ask(connection, project_id, held.every())
        connection.rollback()
    assert found.cited == {held.everywhere, held.marked_alone, held.current_alone}
    assert found.estimated == frozenset()
