# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the guard of the deletion of the subprojects reads does not grow with the revisions.

``listSubprojects`` asks the estimate, of all its subprojects at once, which a marked revision cites
by a line and which the current one bears (US-5750, #7724). It gave the lines of every revision to
the service, thousands for eight subprojects: the database now gives the subprojects alone, reads as
many lines for twice as many revisions, and walks the current one once for all the subprojects. The
statements the service sends are played again under ``EXPLAIN (ANALYZE)``, on its connection, and
the rows they read of the lines and of the nodes of the project are counted: no duration. The
partitions are never analysed, analysed with one revision, before the current one is written, which
the statistics then do not know (sql.md, « Une égalité paramétrée sur toutes les partitions »), or
after it. Each statement is planned with its values, then as the generic plan a connection keeps of
a statement it repeats, which knows none of them. In that plan, a partition never analysed gives the
nodes of every revision to the walk (``subproject_is_estimated``): the walk is still one for all.
"""

import json
import re
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import psycopg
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
# The subprojects the marked revisions alone cite, besides the four: more than a walk each allows.
MANY = 40

# The statistics of the partitions: never analysed, analysed once so many marked revisions are
# written, or once the current one is.
STATISTICS = {"never": None, "one": 1, "marked": MARKED_REVISIONS, "current": 0}
PLANS = ("force_custom_plan", "force_generic_plan")
PARAMETER = re.compile(r"%\((\w+)\)s")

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
    # Borne by the marked revisions alone, as ``marked_alone``.
    others: tuple[UUID, ...]

    def every(self) -> list[UUID]:
        """Give them all."""
        four = [self.everywhere, self.marked_alone, self.current_alone, self.nowhere]
        return [*four, *self.others]


def written_subprojects(connection: Connection, project_id: UUID, others: int) -> Subprojects:
    """Write the four subprojects of a project, and ``others`` more."""
    more = tuple(new_id() for _ in range(others))
    found = Subprojects(new_id(), new_id(), new_id(), new_id(), more)
    connection.execute(
        insert(Subproject),
        [
            {"id": each, "project_id": project_id, "code": f"SP{rank}", "label": "Lot", **STAMP}
            for rank, each in enumerate(found.every())
        ],
    )
    return found


def write_revisions(
    connection: Connection, project_id: UUID, *, marked: int, analysed: int | None, others: int = 0
) -> Subprojects:
    """Write marked revisions then the current one, each with its lines; give the subprojects.

    The partitions are analysed once ``analysed`` marked revisions are written — after the current
    one for 0 —, never if none.
    """
    subprojects = written_subprojects(connection, project_id, others)
    reference = write_reference(connection)
    partitions = [f"{each}_p_{project_id.hex}" for each in ("node", "estimate_line")]
    for each in partitions:
        # The statistics stay as the case writes them.
        connection.execute(text(f"ALTER TABLE {each} SET (autovacuum_enabled = false)"))
    revision_id = new_id()
    for number in range(1, marked + 2):
        revision_id, structure_id = new_id(), new_id()
        is_current = number > marked
        bore = (
            [subprojects.current_alone]
            if is_current
            else [subprojects.marked_alone, *subprojects.others]
        )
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
                "subprojects": [subprojects.everywhere, *bore],
            },
        )
        if not is_current:
            named = {**MARKED, "version_name": f"v{number}"}
            connection.execute(update(Revision).where(Revision.id == revision_id).values(**named))
        if number == analysed or (is_current and analysed == 0):
            for each in partitions:
                connection.execute(text(f"ANALYZE {each}"))
    connection.execute(
        update(Project).where(Project.id == project_id).values(current_revision_id=revision_id)
    )
    return subprojects


def explained(cursor: Any, statement: str, parameters: Any, plan_mode: str) -> dict[str, Any]:
    """Run a statement as prepared, under a mode of the plan cache, and give its plan."""
    connection: psycopg.Connection[Any] = cursor.connection
    names = list(dict.fromkeys(PARAMETER.findall(statement)))
    numbered = PARAMETER.sub(lambda found: f"${1 + names.index(found[1])}", statement)
    connection.execute(f"SET LOCAL plan_cache_mode = {plan_mode}".encode())
    connection.execute(f"PREPARE played AS {numbered}".encode())
    given = f" ({', '.join(['%s'] * len(names))})" if names else ""
    # The values of ``EXECUTE`` are written in its text: a utility takes no parameter.
    row = (
        psycopg.ClientCursor(connection)
        .execute(
            f"EXPLAIN (ANALYZE, FORMAT JSON) EXECUTE played{given}".encode(),
            [parameters[each] for each in names],
        )
        .fetchone()
    )
    assert row is not None
    held = row[0]
    connection.execute("DEALLOCATE played")
    return (json.loads(held) if isinstance(held, str) else held)[0]["Plan"]


@contextmanager
def played(connection: Connection, plan_mode: str) -> Generator[list[dict[str, Any]]]:
    """Collect the plan of each statement on the lines or the nodes, run as the service sends it."""
    plans: list[dict[str, Any]] = []

    def hear(_connection: Any, cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        if "FROM node" in statement or "FROM estimate_line" in statement:
            plans.append(explained(cursor, statement, parameters, plan_mode))

    event.listen(connection, "before_cursor_execute", hear)
    try:
        yield plans
    finally:
        event.remove(connection, "before_cursor_execute", hear)


def rows_read(plan: dict[str, Any], partition: str) -> int:
    """Count the rows a plan reads of a partition, kept or not, in its whole tree.

    With the entries a bitmap lists of its primary key, which no row of the table shows.
    """
    own = 0
    if plan.get("Index Name") == f"{partition}_pkey" and plan["Node Type"] == "Bitmap Index Scan":
        own = round(plan["Actual Rows"] * plan["Actual Loops"])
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


def ask(connection: Connection, project_id: UUID, subprojects: list[UUID], plan_mode: str) -> Asked:
    """Ask the estimate which of the subprojects are cited, and which are estimated."""
    with played(connection, plan_mode) as plans, Session(connection) as session:
        cited = subproject_is_cited(session, project_id, subprojects)
        estimated = subproject_is_estimated(session, project_id, subprojects)
    lines, nodes = (
        sum(rows_read(plan, f"{table}_p_{project_id.hex}") for plan in plans)
        for table in ("estimate_line", "node")
    )
    return Asked(cited, estimated, lines, nodes, sum(round(plan["Actual Rows"]) for plan in plans))


each_state = pytest.mark.parametrize("analysed", STATISTICS.values(), ids=STATISTICS)
each_plan = pytest.mark.parametrize("plan_mode", PLANS, ids=["custom", "generic"])


def most_nodes(analysed: int | None, plan_mode: str, marked: int) -> int:
    """Give the most nodes one walk reads: those of the current revision, but in one state."""
    every_revision = analysed is None and plan_mode == "force_generic_plan"
    return (marked + 1) * LINES if every_revision else LINES


@each_plan
@each_state
def test_the_guard_reads_as_many_lines_for_twice_as_many_revisions(
    database: Database, owner: Engine, analysed: int | None, plan_mode: str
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
            found = ask(connection, project_id, held.every(), plan_mode)
            connection.rollback()
        assert found.cited == {held.everywhere, held.marked_alone}
        assert found.estimated == {held.everywhere, held.current_alone}
        assert found.nodes <= most_nodes(analysed, plan_mode, marked), found
        asked.append(found)
    once, twice = asked
    assert twice.lines == once.lines
    # Fewer than two revisions hold, the current one walked once.
    assert once.lines <= 2 * LINES, once
    # Two subprojects cited and two estimated: they are given, never their lines.
    assert (once.given, twice.given) == (4, 4)


@each_plan
@each_state
def test_the_current_revision_is_walked_once_for_all_the_subprojects_cited_alone(
    database: Database, owner: Engine, analysed: int | None, plan_mode: str
) -> None:
    # A walk for each subproject cited and not estimated would read their number of revisions.
    del database
    with projects_with_partitions(owner) as projects, owner.connect() as connection:
        project_id = projects[0]
        held = write_revisions(
            connection, project_id, marked=MARKED_REVISIONS, analysed=analysed, others=MANY
        )
        found = ask(connection, project_id, held.every(), plan_mode)
        connection.rollback()
    assert found.cited == {held.everywhere, held.marked_alone, *held.others}
    assert found.estimated == {held.everywhere, held.current_alone}
    assert found.nodes <= most_nodes(analysed, plan_mode, MARKED_REVISIONS), found
    assert found.lines <= 2 * LINES, found


@each_plan
@each_state
def test_a_subproject_no_line_bears_is_answered_without_reading_a_line(
    database: Database, owner: Engine, analysed: int | None, plan_mode: str
) -> None:
    # The worst of an existence: nothing stops the search. The index of the subprojects answers,
    # and the current revision is not walked.
    del database
    with projects_with_partitions(owner) as projects, owner.connect() as connection:
        project_id = projects[0]
        held = write_revisions(connection, project_id, marked=MARKED_REVISIONS, analysed=analysed)
        found = ask(connection, project_id, [held.nowhere], plan_mode)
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
        found = ask(connection, project_id, held.every(), PLANS[0])
        connection.rollback()
    assert found.cited == {held.everywhere, held.marked_alone, held.current_alone}
    assert found.estimated == frozenset()
