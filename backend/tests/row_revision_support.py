# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The rows the tests of the revision of a task and of a line write and judge (0081 to 0084)."""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import psycopg
import pytest
from estimate_support import LineReference, line_row, write_reference
from planning_support import node_row, task_row
from project_rows import (
    MARKED,
    insert_project,
    insert_revision,
    insert_structure,
    projects_with_partitions,
)
from sqlalchemy import MetaData, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node, Task
from waterfall.core.revisions.tables import Revision
from waterfall.migrations.runner import upgrade
from waterfall.platform.database import Base

if TYPE_CHECKING:
    from collections.abc import Generator

    from sqlalchemy import Connection, Engine, Table
    from sqlalchemy.sql import Executable

BEFORE, COLUMN, FILLED, KEYED, REQUIRED = "0080", "0081", "0082", "0083", "0084"
TABLES = ("task", "estimate_line")
REFUSED = "a row of a marked revision is never written: {verb} refused"
RESTRICT_VIOLATION = "23001"
FOREIGN_KEY_VIOLATION = "23503"
NOT_NULL_VIOLATION = "23502"
LOCK_NOT_AVAILABLE = "55P03"


@dataclass(frozen=True)
class Branch:
    """A revision with a task and a line, each beside a node of its kind that bears no facet yet."""

    project: UUID
    revision: UUID
    structure: UUID
    reference: LineReference
    nodes: dict[str, UUID]
    bare: dict[str, UUID]

    def row(self, table: str, **overrides: object) -> dict[str, object]:
        """Give the facet of the bare node of a table, without its revision."""
        if table == "task":
            return task_row(self.project, self.bare[table], self.structure, **overrides)
        return line_row(self.project, self.bare[table], self.reference, **overrides)


def insert_branch(connection: Connection, project: UUID, reference: LineReference) -> Branch:
    """Write a current revision, a task and a line in it, and a bare node of each kind."""
    revision, structure = uuid4(), uuid4()
    connection.execute(insert_revision(project, id=revision))
    connection.execute(insert_structure(project, revision, id=structure))
    held: dict[str, dict[str, UUID]] = {"nodes": {}, "bare": {}}
    for rank, name in enumerate(held, start=1):
        for table in TABLES:
            parent = None if table == "task" else held["nodes"]["task"]
            node = node_row(project, revision, structure, kind=table, parent_id=parent, rank=rank)
            connection.execute(insert(Node).values(**node))
            held[name][table] = UUID(str(node["id"]))
    branch = Branch(project, revision, structure, reference, held["nodes"], held["bare"])
    task = task_row(project, branch.nodes["task"], structure)
    line = line_row(project, branch.nodes["estimate_line"], reference)
    connection.execute(insert(Task).values(**task))
    connection.execute(insert(EstimateLine).values(**line))
    return branch


def mark(connection: Connection, branch: Branch) -> None:
    connection.execute(update(Revision).where(Revision.id == branch.revision).values(**MARKED))


def named_table(table: str, through: str, project: UUID) -> Table:
    """Give the table, or its partition of the project, that a statement of a test names."""
    held = Base.metadata.tables[table]
    if through == "table":
        return held
    return held.to_metadata(MetaData(), name=f"{table}_p_{project.hex}")


def revision_of(connection: Connection, table: str, node_id: UUID) -> UUID | None:
    held = Base.metadata.tables[table]
    return connection.scalars(select(held.c.revision_id).where(held.c.node_id == node_id)).one()


def cause_of(raised: pytest.ExceptionInfo[DBAPIError]) -> psycopg.Error:
    cause = raised.value.orig
    assert isinstance(cause, psycopg.Error)
    return cause


@contextmanager
def two_revisions(owner: Engine) -> Generator[tuple[Branch, Branch]]:
    """Give a marked and a current revision of a project of the migrated database, by its owner."""
    with projects_with_partitions(owner) as (project,):
        with owner.begin() as connection:
            reference = write_reference(connection)
            first = insert_branch(connection, project, reference)
            mark(connection, first)
            second = insert_branch(connection, project, reference)
        yield first, second


def written_before(engine: Engine) -> tuple[Branch, Branch]:
    """Write, before the migrations, a marked and a current revision, each in its own project."""
    upgrade(engine, BEFORE)
    with engine.begin() as connection:
        reference = write_reference(connection)
        branches: list[Branch] = []
        for _ in range(2):
            project = uuid4()
            connection.execute(insert_project(id=project))
            connection.execute(select(func.create_project_partitions(project)))
            branches.append(insert_branch(connection, project, reference))
        mark(connection, branches[0])
        # The marked revision of the first project beside a current one, in the same partition.
        branches.append(insert_branch(connection, branches[0].project, reference))
    marked, current, _ = branches
    return marked, current


FUNCTIONS = text(
    "SELECT proname, pg_get_functiondef(oid) FROM pg_proc "
    "WHERE pronamespace = 'public'::regnamespace ORDER BY proname, oid"
)
FILLING = text(
    "SELECT held.relname, pg_get_triggerdef(own.oid) FROM pg_trigger AS own "
    "JOIN pg_class AS held ON held.oid = own.tgrelid "
    "JOIN pg_proc AS filling ON filling.oid = own.tgfoid "
    "WHERE filling.proname LIKE '%\\_fill\\_revision' ORDER BY held.relname, own.tgname"
)
APPLIED = text("SELECT version_num FROM alembic_version")
FILL_ROWS = (
    "UPDATE <table> SET revision_id = node.revision_id FROM node "
    "WHERE node.project_id = <table>.project_id AND node.id = <table>.node_id"
)


def change(table: str, through: str, branch: Branch) -> Executable:
    """Give a change of the label of the row of a table, by the table or by its partition."""
    named = named_table(table, through, branch.project)
    return update(named).where(named.c.node_id == branch.nodes[table]).values(label="Écrite")


def refuses_a_write_of(engine: Engine, marked: Branch) -> None:
    """Say the guard refuses a change of each row of a marked revision, table or partition."""
    for table in TABLES:
        for through in ("table", "partition"):
            refused(engine, change(table, through, marked))


def refused(engine: Engine, statement: Executable, verb: str = "UPDATE") -> None:
    with pytest.raises(DBAPIError) as raised, engine.begin() as connection:
        connection.execute(statement)
    cause = cause_of(raised)
    assert (cause.sqlstate, cause.diag.message_primary) == (
        RESTRICT_VIOLATION,
        REFUSED.format(verb=verb),
    )
