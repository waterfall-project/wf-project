# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5760] A task and a line bear the revision of their node: 0081 to 0084 (#7581).

The base gives its revision to a row inserted without one, in the table as in a partition, made
before the migration as after it, and to a line moved to another node, or a task to another
structure, by a statement that does not give it, which the guard judges by the revision it leaves
and the one it enters. The rows written before are filled, those of a marked revision too, whose
guard no other session ever sees off; the migration checks what it filled, and fails on a fault. Two
keys refuse a revision that is not the node's. The column is then required, and the guard reads it
alone: no write of a marked revision passes meanwhile. The descent takes it all back.
"""

import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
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
    unguarded,
)
from sqlalchemy import MetaData, delete, event, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from waterfall.core.estimate.interface import snapshot_lines
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node, Task
from waterfall.core.revisions.tables import Revision
from waterfall.migrations.runner import downgrade, upgrade
from waterfall.platform.database import Base

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from sqlalchemy import Connection, Engine, Table
    from sqlalchemy.engine import ExceptionContext
    from sqlalchemy.sql import Executable

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5760")

BEFORE, COLUMN, FILLED, KEYED, REQUIRED = "0080", "0081", "0082", "0083", "0084"
TABLES = ("task", "estimate_line")
KEYS = {
    "task": "fk_task_project_id_cost_structure",
    "estimate_line": "fk_estimate_line_revision_id_node",
}
REFUSED = "a row of a marked revision is never written: {verb} refused"
RESTRICT_VIOLATION = "23001"
FOREIGN_KEY_VIOLATION = "23503"
NOT_NULL_VIOLATION = "23502"
LOCK_NOT_AVAILABLE = "55P03"
# The rows of a batch of ``0082``, as its text says it: a structure of a test never fills one.
BATCH = 5_000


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


def _branch(connection: Connection, project: UUID, reference: LineReference) -> Branch:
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


def _mark(connection: Connection, branch: Branch) -> None:
    connection.execute(update(Revision).where(Revision.id == branch.revision).values(**MARKED))


def _named(table: str, through: str, project: UUID) -> Table:
    """Give the table, or its partition of the project, that a statement of a test names."""
    held = Base.metadata.tables[table]
    if through == "table":
        return held
    return held.to_metadata(MetaData(), name=f"{table}_p_{project.hex}")


def _revision_of(connection: Connection, table: str, node_id: UUID) -> UUID | None:
    held = Base.metadata.tables[table]
    return connection.scalars(select(held.c.revision_id).where(held.c.node_id == node_id)).one()


def _cause(raised: pytest.ExceptionInfo[DBAPIError]) -> psycopg.Error:
    cause = raised.value.orig
    assert isinstance(cause, psycopg.Error)
    return cause


# --- A row inserted without its revision --------------------------------------------------------


@pytest.fixture
def made(empty_engine: Engine) -> dict[str, Branch]:
    """Give a branch of a project made before the migrations, and one of a project made after."""
    branches: dict[str, Branch] = {}
    upgrade(empty_engine, BEFORE)
    with empty_engine.begin() as connection:
        reference = write_reference(connection)
    for when in ("before", "after"):
        with empty_engine.begin() as connection:
            project = uuid4()
            connection.execute(insert_project(id=project))
            connection.execute(select(func.create_project_partitions(project)))
            branches[when] = _branch(connection, project, reference)
        upgrade(empty_engine)
    return branches


# The function of a guard, which notes the revisions it would judge.
NOTING = """
CREATE OR REPLACE FUNCTION <table>_refuse_marked_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN INSERT INTO judged SELECT revision_id FROM new_rows; RETURN NULL; END $$
"""


@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("when", ["before", "after"])
@pytest.mark.parametrize("table", TABLES)
def test_a_row_inserted_without_its_revision_receives_it_and_is_judged_and_admitted_filled(
    empty_engine: Engine, made: dict[str, Branch], table: str, when: str, through: str
) -> None:
    # [US-5760] « Une ligne insérée sans elle reçoit de la base la révision de la structure de sa
    # tâche ou du nœud de sa ligne, dans la table comme dans une partition nommée … ; la garde des
    # révisions marquées la juge remplie, et la clé l'admet » : the partitions of a project made
    # before the migrations, and of one made after them by a function they leave as it was.
    branch = made[when]
    named = _named(table, through, branch.project)
    insertion = insert(named).values(**branch.row(table))
    with empty_engine.connect() as connection, connection.begin() as transaction:
        # The function of the guard, replaced in a transaction rolled back, notes what it judges.
        connection.execute(text("CREATE TEMPORARY TABLE judged (revision_id uuid)"))
        connection.execute(text(NOTING.replace("<table>", table)))
        connection.execute(insertion)
        judged = connection.scalars(text("SELECT revision_id FROM judged")).all()
        assert judged == [branch.revision]
        transaction.rollback()
    with empty_engine.begin() as connection:
        connection.execute(insertion)
        assert _revision_of(connection, table, branch.bare[table]) == branch.revision
    with empty_engine.begin() as connection:
        connection.execute(delete(named).where(named.c.node_id == branch.bare[table]))
        _mark(connection, branch)
    with pytest.raises(DBAPIError) as raised, empty_engine.begin() as connection:
        connection.execute(insertion)
    cause = _cause(raised)
    assert (cause.sqlstate, cause.diag.message_primary) == (
        RESTRICT_VIOLATION,
        REFUSED.format(verb="INSERT"),
    )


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


def test_every_partition_bears_the_trigger_that_reads_nothing_when_the_row_has_its_revision(
    empty_engine: Engine,
) -> None:
    # [US-5760] « les projets à venir le portent, déclencheur compris, sans que
    # create_project_partitions change » ; « quand le code la fournit, il ne lit rien » : by the
    # condition of the trigger, on the table, on a partition of a project and of the reserve made
    # before it, and on one made after it. The two functions that make partitions are the same.
    # « quand le nœud change et que l'instruction ne donne pas d'autre révision » (« Décisions »,
    # 2026-12-30), and the same of the structure of a task: each table bears a second trigger, which
    # an update of another column never meets.
    upgrade(empty_engine, BEFORE)
    before, reserved, after = uuid4(), uuid4(), uuid4()
    with empty_engine.begin() as connection:
        functions = {row[0]: row[1] for row in connection.execute(FUNCTIONS)}
        connection.execute(insert_project(id=before))
        connection.execute(select(func.create_project_partitions(before)))
        assert connection.scalar(select(func.reserve_project_partitions(reserved, 1))) is True
    upgrade(empty_engine)
    with empty_engine.begin() as connection:
        connection.execute(insert_project(id=after))
        connection.execute(select(func.create_project_partitions(after)))
        found = [(row[0], row[1]) for row in connection.execute(FILLING)]
        kept = {row[0]: row[1] for row in connection.execute(FUNCTIONS)}
    suffixes = ("", *(f"_p_{each.hex}" for each in (before, reserved, after)))
    inserted = [
        (
            f"{table}{suffix}",
            (
                f"CREATE TRIGGER {table}_fill_revision BEFORE INSERT ON public.{table}{suffix} "
                "FOR EACH ROW WHEN ((new.revision_id IS NULL)) "
                f"EXECUTE FUNCTION {table}_fill_revision()"
            ),
        )
        for table in TABLES
        for suffix in suffixes
    ]
    moved = [
        (
            f"{table}{suffix}",
            (
                f"CREATE TRIGGER {table}_follow_{followed} "
                f"BEFORE UPDATE OF {followed}_id ON public.{table}{suffix} "
                f"FOR EACH ROW WHEN (((new.{followed}_id IS DISTINCT FROM old.{followed}_id) "
                "AND (NOT (new.revision_id IS DISTINCT FROM old.revision_id)))) "
                f"EXECUTE FUNCTION {table}_fill_revision()"
            ),
        )
        for table, followed in (("task", "structure"), ("estimate_line", "node"))
        for suffix in suffixes
    ]
    assert sorted(found) == sorted(inserted + moved)
    for name in ("create_project_partitions", "reserve_project_partitions"):
        assert kept[name] == functions[name]


# --- The keys -----------------------------------------------------------------------------------


@pytest.fixture
def two(database: Database, owner: Engine) -> Iterator[tuple[Branch, Branch]]:
    """Give two current revisions of a project of the migrated database, written as its owner."""
    del database
    with projects_with_partitions(owner) as (project,):
        with owner.begin() as connection:
            reference = write_reference(connection)
            first = _branch(connection, project, reference)
            _mark(connection, first)
            second = _branch(connection, project, reference)
        yield first, second


@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("table", TABLES)
def test_a_row_that_names_another_revision_than_that_of_its_node_is_refused_by_the_key(
    owner: Engine, two: tuple[Branch, Branch], table: str, through: str
) -> None:
    # [US-5760] « une clé étrangère garantit que la révision d'une tâche ou d'une ligne est celle
    # de son nœud ; un test tient qu'une ligne qui en nomme une autre est refusée » : inserted so,
    # changed so, or moved to another node with it, which the base leaves as it is given; the owner
    # its writer, the table or the partition named.
    _, branch = two
    named = _named(table, through, branch.project)
    other = uuid4()
    with owner.begin() as connection:
        # A revision that is not marked, so that the key alone refuses it.
        connection.execute(insert_project(id=(elsewhere := uuid4())))
        connection.execute(insert_revision(elsewhere, id=other))
    statements: tuple[Executable, ...] = (
        insert(named).values(**branch.row(table, revision_id=other)),
        update(named).where(named.c.node_id == branch.nodes[table]).values(revision_id=other),
        update(named)
        .where(named.c.node_id == branch.nodes[table])
        .values(node_id=branch.bare[table], revision_id=other),
    )
    for statement in statements:
        with pytest.raises(IntegrityError) as raised, owner.begin() as connection:
            connection.execute(statement)
        cause = _cause(raised)
        assert (cause.sqlstate, cause.diag.constraint_name) == (FOREIGN_KEY_VIOLATION, KEYS[table])


# --- The code that does not give the column yet -------------------------------------------------


def test_a_task_and_a_line_the_orm_adds_without_their_revision_are_filled_and_written_again(
    database: Database, two: tuple[Branch, Branch]
) -> None:
    # [US-5760] « la base la remplit quand le code ne la fournit pas » : the ORM sends the absence
    # itself (NULL), under the role of the service; the row is filled, and a later write of the same
    # object, whose revision it does not know, leaves it. The history keeps no revision of a line,
    # which the code of before the column could not read back.
    _, branch = two
    with Session(database.engine) as session, session.begin():
        task = Task(**branch.row("task"))
        line = EstimateLine(**branch.row("estimate_line"))
        session.add_all([task, line])
        session.flush()
        task.label = line.label = "Écrite de nouveau"
        session.flush()
        kept = snapshot_lines(session, branch.project, [line.node_id])[line.node_id].rows
        assert isinstance(kept, dict)
        assert "revision_id" not in kept
    with database.engine.connect() as connection:
        for table in TABLES:
            assert _revision_of(connection, table, branch.bare[table]) == branch.revision


# --- The filling --------------------------------------------------------------------------------


@pytest.fixture
def written(empty_engine: Engine) -> tuple[Branch, Branch]:
    """Write, before the migrations, a marked and a current revision, each in its own project."""
    upgrade(empty_engine, BEFORE)
    with empty_engine.begin() as connection:
        reference = write_reference(connection)
        branches: list[Branch] = []
        for _ in range(2):
            project = uuid4()
            connection.execute(insert_project(id=project))
            connection.execute(select(func.create_project_partitions(project)))
            branches.append(_branch(connection, project, reference))
        _mark(connection, branches[0])
        # The marked revision of the first project beside a current one, in the same partition.
        branches.append(_branch(connection, branches[0].project, reference))
    marked, current, _ = branches
    return marked, current


# The rows of the two tables without their revision, or with another than their node's.
UNFILLED = text(
    "SELECT (SELECT count(*) FROM task LEFT JOIN node ON node.id = task.node_id "
    "WHERE task.revision_id IS DISTINCT FROM node.revision_id) "
    "+ (SELECT count(*) FROM estimate_line AS line LEFT JOIN node ON node.id = line.node_id "
    "WHERE line.revision_id IS DISTINCT FROM node.revision_id)"
)
OFF = text("SELECT count(*) FROM pg_trigger WHERE tgenabled <> 'O'")
APPLIED = text("SELECT version_num FROM alembic_version")
COLUMNS = text(
    "SELECT count(*) FROM pg_attribute JOIN pg_class ON pg_class.oid = attrelid "
    "WHERE attname = 'revision_id' AND NOT attisdropped "
    "AND (relname LIKE 'task\\_p\\_%' OR relname LIKE 'estimate\\_line%' OR relname = 'task')"
)


def test_the_migrations_fill_the_rows_already_there_and_their_descent_takes_the_column_back(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # [US-5760] « la migration ajoute et remplit ce que la garde lit, partition par partition … ;
    # sa descente le retire » : the rows of a marked revision and of current ones, in two projects.
    # Between the column and the filling, a row not filled yet is judged by its node. The descent
    # gives back the functions as they were, and the migrations go up again.
    with empty_engine.connect() as connection:
        functions = connection.execute(FUNCTIONS).all()
    upgrade(empty_engine, COLUMN)
    with empty_engine.connect() as connection:
        assert connection.scalar(UNFILLED) == 6
    _refuses_a_write_of(empty_engine, written[0])
    upgrade(empty_engine, FILLED)
    with empty_engine.connect() as connection:
        assert (connection.scalar(UNFILLED), connection.scalar(OFF)) == (0, 0)
        for branch in written:
            for table in TABLES:
                assert _revision_of(connection, table, branch.nodes[table]) == branch.revision
    _refuses_a_write_of(empty_engine, written[0])
    upgrade(empty_engine)
    downgrade(empty_engine, BEFORE)
    with empty_engine.connect() as connection:
        assert connection.execute(FUNCTIONS).all() == functions
        assert connection.execute(FILLING).all() == []
        assert connection.scalar(COLUMNS) == 0
    _refuses_a_write_of(empty_engine, written[0])
    upgrade(empty_engine)
    with empty_engine.connect() as connection:
        assert (connection.scalar(UNFILLED), connection.scalar(OFF)) == (0, 0)


def _change(table: str, through: str, branch: Branch) -> Executable:
    """Give a change of the label of the row of a table, by the table or by its partition."""
    named = _named(table, through, branch.project)
    return update(named).where(named.c.node_id == branch.nodes[table]).values(label="Écrite")


def _refuses_a_write_of(engine: Engine, marked: Branch) -> None:
    """Say the guard refuses a change of each row of a marked revision, table or partition."""
    for table in TABLES:
        for through in ("table", "partition"):
            _refused(engine, _change(table, through, marked))


def _refused(engine: Engine, statement: Executable, verb: str = "UPDATE") -> None:
    with pytest.raises(DBAPIError) as raised, engine.begin() as connection:
        connection.execute(statement)
    cause = _cause(raised)
    assert (cause.sqlstate, cause.diag.message_primary) == (
        RESTRICT_VIOLATION,
        REFUSED.format(verb=verb),
    )


def test_a_revision_of_more_rows_than_a_batch_is_filled_whole_by_batches(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # [US-5760] « par lots bornés en lignes » : a revision of one batch and two rows of tasks is
    # filled by two batches, each its own transaction, none beyond the bound.
    marked, _ = written
    nodes = [
        node_row(marked.project, marked.revision, marked.structure, rank=10 + each)
        for each in range(BATCH + 1)
    ]
    tasks = [task_row(marked.project, UUID(str(each["id"])), marked.structure) for each in nodes]
    with empty_engine.begin() as connection:
        unguarded(connection)
        connection.execute(insert(Node), nodes)
        connection.execute(insert(Task), tasks)
    batches: list[int] = []

    @event.listens_for(empty_engine, "after_cursor_execute")
    def noted(_connection: object, cursor: Any, statement: str, *_: object) -> None:
        if f"UPDATE public.task_p_{marked.project.hex}" in statement:
            batches.append(cursor.rowcount)

    upgrade(empty_engine, FILLED)
    # The other revision of the project has one task, a batch of its own.
    assert sorted(batches) == [1, 2, BATCH]
    with empty_engine.connect() as connection:
        assert connection.scalar(UNFILLED) == 0


def _until(engine: Engine, seen: Callable[[Connection], bool], what: str) -> None:
    """Read the base until ``seen`` holds, thirty seconds at most."""
    deadline = time.monotonic() + 30
    with engine.connect() as watching:
        while time.monotonic() < deadline:
            if seen(watching):
                return
            watching.rollback()
            time.sleep(0.01)
    pytest.fail(f"never seen: {what}")


# The writes that wait for a table or a partition another session holds.
WAITING = text(
    "SELECT count(*) FROM pg_locks JOIN pg_stat_activity AS backend USING (pid) "
    "WHERE NOT granted AND mode = 'RowExclusiveLock' AND backend.datname = current_database()"
)


@pytest.mark.parametrize("table", TABLES)
def test_a_marked_revision_written_while_it_is_filled_waits_for_the_batch_and_is_refused(
    empty_engine: Engine, written: tuple[Branch, Branch], table: str
) -> None:
    # [US-5760] « un test joue l'écriture d'une révision marquée pendant le remplissage et la voit
    # refusée » : the batch has turned the guard of its partition off and written its rows; two
    # writes of the marked revision come then, one by the table, one by the partition. They wait
    # for the batch, no session sees the guard off, and the guard, on again, refuses both.
    marked, _ = written
    upgrade(empty_engine, COLUMN)
    partition = _named(table, "partition", marked.project).name
    seen: list[tuple[int, int]] = []
    writes = ThreadPoolExecutor(2)
    refusals: list[Future[None]] = []

    @event.listens_for(empty_engine, "after_cursor_execute")
    def meanwhile(_connection: object, cursor: Any, statement: str, *_: object) -> None:
        if f"UPDATE public.{partition} AS filled" not in statement or refusals:
            return
        assert cursor.execute(str(OFF)).fetchone() == (1,)
        refusals.extend(
            writes.submit(_refused, empty_engine, _change(table, through, marked))
            for through in ("table", "partition")
        )
        _until(empty_engine, lambda watching: watching.scalar(WAITING) == 2, "two writes waiting")
        with empty_engine.connect() as other:
            seen.append((other.scalar(OFF) or 0, sum(each.done() for each in refusals)))

    with writes:
        upgrade(empty_engine, FILLED)
        for each in refusals:
            each.result(timeout=30)
    assert seen == [(0, 0)]
    with empty_engine.connect() as connection:
        assert (connection.scalar(UNFILLED), connection.scalar(OFF)) == (0, 0)


# What spoils the filling, in the base at ``0081``, and what the migration then says of it.
def _orphan(connection: Connection, branch: Branch) -> None:
    connection.execute(
        text("DELETE FROM node WHERE id = :id"), {"id": branch.nodes["estimate_line"]}
    )


def _another(connection: Connection, branch: Branch) -> None:
    connection.execute(
        text("UPDATE task SET revision_id = :other WHERE node_id = :id"),
        {"other": uuid4(), "id": branch.nodes["task"]},
    )


def _guard_off(connection: Connection, branch: Branch) -> None:
    named = f"task_p_{branch.project.hex}"
    connection.execute(text(f"ALTER TABLE {named} DISABLE TRIGGER task_refuse_marked_insert"))


FAULTS: dict[str, tuple[Callable[[Connection, Branch], None], str]] = {
    "a row without a revision": (
        _orphan,
        r"estimate_line_p_\w+: 1 row\(s\) without a revision, 1 with another",
    ),
    "another revision than that of the node": (
        _another,
        r"task_p_\w+: 0 row\(s\) without a revision, 1 with another than that of their node",
    ),
    "a guard left off": (_guard_off, r"task_p_\w+\.task_refuse_marked_insert: the guard is off"),
}


@pytest.mark.parametrize("fault", FAULTS)
def test_the_filling_checks_what_it_did_and_fails_on_a_fault(
    empty_engine: Engine, written: tuple[Branch, Branch], fault: str
) -> None:
    # [US-5760] « le remplissage se contrôle avant de rendre la main — aucune ligne sans révision,
    # chaque révision celle du nœud, aucune garde restée levée —, et échoue sinon » : the base stays
    # at 0081.
    _, current = written
    spoil, said = FAULTS[fault]
    upgrade(empty_engine, COLUMN)
    with empty_engine.begin() as connection:
        unguarded(connection)
        spoil(connection, current)
    with pytest.raises(RuntimeError, match=said):
        upgrade(empty_engine)
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == COLUMN


def test_the_filling_run_again_after_a_fault_ends_and_the_rows_already_filled_are_not_written(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # [US-5760] « Reprenable : elle ne remplit que les lignes sans révision » (« Tables et
    # migrations ») : the second run, the guard turned on again, writes no row.
    _, current = written
    upgrade(empty_engine, COLUMN)
    with empty_engine.begin() as connection:
        _guard_off(connection, current)
    with pytest.raises(RuntimeError, match="the guard is off"):
        upgrade(empty_engine)
    with empty_engine.begin() as connection:
        named = f"task_p_{current.project.hex}"
        connection.execute(text(f"ALTER TABLE {named} ENABLE TRIGGER task_refuse_marked_insert"))
    again: list[str] = []

    @event.listens_for(empty_engine, "after_cursor_execute")
    def noted(_connection: object, _cursor: object, statement: str, *_: object) -> None:
        if "AS filled SET revision_id" in statement:
            again.append(statement)

    upgrade(empty_engine)
    assert again == []
    with empty_engine.connect() as connection:
        assert connection.scalar(UNFILLED) == 0


# --- A row moved without its revision ------------------------------------------------------------


@pytest.fixture
def three(empty_engine: Engine) -> dict[str, Branch]:
    """Write, before the migrations, a marked revision and two current ones of one project.

    A project has one current revision at most: its index is dropped, for a row to have a node of
    another one to go to that no guard keeps.
    """
    upgrade(empty_engine, BEFORE)
    with empty_engine.begin() as connection:
        reference = write_reference(connection)
        project = uuid4()
        connection.execute(insert_project(id=project))
        connection.execute(select(func.create_project_partitions(project)))
        connection.execute(text("DROP INDEX uq_revision_draft"))
        names = ("marked", "current", "other")
        branches = {name: _branch(connection, project, reference) for name in names}
        _mark(connection, branches["marked"])
    return branches


def _moved(table: str, through: str, source: Branch, target: Branch) -> Executable:
    """Give the change that moves the row of a revision to a node of another, its revision unsaid.

    A line by its node alone; a task by its node and its structure, which its key to it bears.
    """
    named = _named(table, through, source.project)
    moved = {"node_id": target.bare[table]}
    if table == "task":
        moved["structure_id"] = target.structure
    return update(named).where(named.c.node_id == source.nodes[table]).values(**moved)


# The schema a row is moved under, and whether it bears its revision there already.
STATES = {
    "0081, not filled": (COLUMN, False),
    "0081, filled": (COLUMN, True),
    "0082": (FILLED, True),
    "0083": (KEYED, True),
    "0084": (REQUIRED, True),
}
FILL_ROWS = (
    "UPDATE <table> SET revision_id = node.revision_id FROM node "
    "WHERE node.project_id = <table>.project_id AND node.id = <table>.node_id"
)


@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("table", TABLES)
def test_a_row_moved_without_its_revision_takes_it_and_never_leaves_or_enters_a_marked_one(
    empty_engine: Engine, three: dict[str, Branch], table: str, state: str, through: str
) -> None:
    # [US-5760] « elle refuse toujours l'écriture d'une révision marquée, par toute voie » : from
    # the column to its requirement, no moment lets a line leave or enter a marked revision by its
    # node alone, nor a task by its node and its structure (« Décisions », 2026-12-30): the guard
    # refuses it, not the key. Between two current ones, the row takes the revision it enters, and
    # the keys are validated on it.
    marked, current, other = three["marked"], three["current"], three["other"]
    schema, filled = STATES[state]
    upgrade(empty_engine, schema)
    if filled and schema == COLUMN:
        with empty_engine.begin() as connection:
            unguarded(connection)
            connection.execute(text(FILL_ROWS.replace("<table>", table)))
    with empty_engine.connect() as connection:
        for branch in three.values():
            held = _revision_of(connection, table, branch.nodes[table])
            assert held == (branch.revision if filled else None)
    _refused(empty_engine, _moved(table, through, marked, current))
    _refused(empty_engine, _moved(table, through, current, marked))
    with empty_engine.begin() as connection:
        connection.execute(_moved(table, through, current, other))
    upgrade(empty_engine)
    with empty_engine.connect() as connection:
        moved = _revision_of(connection, table, other.bare[table])
        assert moved == other.revision
        assert connection.scalar(UNFILLED) == 0


@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("table", TABLES)
def test_a_row_moved_while_its_revision_is_filled_keeps_that_of_its_new_node(
    empty_engine: Engine, three: dict[str, Branch], table: str, through: str
) -> None:
    # [US-5760] « chaque révision celle du nœud » : the batch has written the row, not committed;
    # the row is moved then without its revision. The move waits for the batch, reads the row again
    # and gives it the revision of its new node, which the migration checks and the keys admit.
    current, other = three["current"], three["other"]
    upgrade(empty_engine, COLUMN)
    writes = ThreadPoolExecutor(1)
    moves: list[Future[None]] = []

    def move() -> None:
        with empty_engine.begin() as connection:
            connection.execute(_moved(table, through, current, other))

    @event.listens_for(empty_engine, "after_cursor_execute")
    def meanwhile(
        _connection: object, _cursor: object, statement: str, asked: Any, *_: object
    ) -> None:
        batch = f"UPDATE public.{table}_p_{current.project.hex} AS filled" in statement
        if not batch or moves or asked["revision"] != current.revision:
            return
        moves.append(writes.submit(move))
        _until(empty_engine, lambda watching: watching.scalar(WAITING) == 1, "the move waiting")
        assert not moves[0].done()

    with writes:
        upgrade(empty_engine, FILLED)
        assert len(moves) == 1
        moves[0].result(timeout=30)
    upgrade(empty_engine, KEYED)
    with empty_engine.connect() as connection:
        moved = _revision_of(connection, table, other.bare[table])
        assert moved == other.revision
        assert connection.scalar(UNFILLED) == 0


# --- The keys posed, then validated -------------------------------------------------------------

VALIDATED = text(
    "SELECT count(*), count(*) FILTER (WHERE convalidated) FROM pg_constraint "
    "WHERE conname = :key AND contype = 'f' AND confrelid = to_regclass(:named)"
)


# The columns of each key, the table it names and its columns there.
REFERENCES = {
    "task": (
        "project_id, structure_id, revision_id",
        "cost_structure",
        "project_id, id, revision_id",
    ),
    "estimate_line": (
        "revision_id, node_id, project_id",
        "node",
        "revision_id, id, project_id",
    ),
}


@pytest.mark.parametrize("table", TABLES)
def test_a_key_a_stopped_run_left_not_validated_is_validated_by_the_next(
    empty_engine: Engine, written: tuple[Branch, Branch], table: str
) -> None:
    # [US-5760] « Posées NOT VALID puis validées à part » (« Tables et migrations ») : posed by a
    # run stopped before the validation — PostgreSQL 18 takes it on a partitioned table —, a key is
    # kept by the next, and validated on the table and on each partition.
    del written
    upgrade(empty_engine, FILLED)
    columns, named, named_columns = REFERENCES[table]
    asked = {"key": KEYS[table], "named": named}
    with empty_engine.begin() as connection:
        connection.execute(
            text(
                f"ALTER TABLE {table} ADD CONSTRAINT {KEYS[table]} FOREIGN KEY ({columns}) "
                f"REFERENCES {named} ({named_columns}) ON DELETE CASCADE NOT VALID"
            )
        )
        # On the table and its two partitions.
        assert connection.execute(VALIDATED, asked).one() == (3, 0)
    upgrade(empty_engine, KEYED)
    with empty_engine.connect() as connection:
        assert connection.execute(VALIDATED, asked).one() == (3, 3)


def test_a_row_of_another_revision_written_before_the_keys_stops_their_validation(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # [US-5760] « la clé étrangère » : nothing between the filling and the keys escapes them. The
    # base stays at 0082, the key posed, which refuses the rows to come.
    _, current = written
    upgrade(empty_engine, FILLED)
    with empty_engine.begin() as connection:
        _another(connection, current)
    with pytest.raises(IntegrityError, match=KEYS["task"]):
        upgrade(empty_engine)
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == FILLED


# --- The revision required, and the guard that reads it alone -----------------------------------

# The ``NOT NULL`` of the column, on the table and on each partition: its name, and whether it is
# validated.
NOT_NULL = text(
    "SELECT held.relname, own.conname, own.convalidated FROM pg_constraint AS own "
    "JOIN pg_class AS held ON held.oid = own.conrelid "
    "JOIN pg_attribute AS bearer "
    "ON bearer.attrelid = held.oid AND own.conkey = ARRAY[bearer.attnum] "
    "WHERE own.contype = 'n' AND bearer.attname = 'revision_id' "
    "AND (held.relname IN ('task', 'estimate_line') OR held.relname LIKE 'task\\_p\\_%' "
    "OR held.relname LIKE 'estimate\\_line\\_p\\_%') ORDER BY held.relname"
)
GUARDS = text(
    "SELECT held.relname, own.tgname FROM pg_trigger AS own "
    "JOIN pg_class AS held ON held.oid = own.tgrelid "
    "JOIN pg_proc AS judging ON judging.oid = own.tgfoid WHERE own.tgenabled = 'O' "
    "AND judging.proname IN ('task_refuse_marked_change', 'estimate_line_refuse_marked_change')"
)


def test_a_project_created_after_the_migrations_requires_the_revision_and_bears_its_guards(
    empty_engine: Engine,
) -> None:
    # [US-5760] « revision_id est NOT NULL sur task et sur estimate_line » ; « les projets à venir
    # le portent, déclencheur compris, sans que create_project_partitions change » : the table, a
    # partition made before, one of the reserve and one made after bear the constraint, validated,
    # and the three guards, whose function does not name ``node``.
    upgrade(empty_engine, KEYED)
    before, reserved, after = uuid4(), uuid4(), uuid4()
    with empty_engine.begin() as connection:
        functions = {row[0]: row[1] for row in connection.execute(FUNCTIONS)}
        connection.execute(insert_project(id=before))
        connection.execute(select(func.create_project_partitions(before)))
        assert connection.scalar(select(func.reserve_project_partitions(reserved, 1))) is True
        assert connection.execute(NOT_NULL).all() == []
    upgrade(empty_engine)
    with empty_engine.begin() as connection:
        connection.execute(insert_project(id=after))
        connection.execute(select(func.create_project_partitions(after)))
        required = [tuple(row) for row in connection.execute(NOT_NULL)]
        guards = [tuple(row) for row in connection.execute(GUARDS)]
        filling = [row[0] for row in connection.execute(FILLING)]
        kept = {row[0]: row[1] for row in connection.execute(FUNCTIONS)}
    suffixes = ("", *(f"_p_{each.hex}" for each in (before, reserved, after)))
    held = [(table, f"{table}{suffix}") for table in TABLES for suffix in suffixes]
    assert sorted(required) == sorted(
        (relation, f"{table}_revision_id_not_null", True) for table, relation in held
    )
    assert sorted(guards) == sorted(
        (relation, f"{table}_refuse_marked_{verb}")
        for table, relation in held
        for verb in ("insert", "update", "delete")
    )
    assert sorted(filling) == sorted(2 * [relation for _, relation in held])
    changed = {name for name, definition in kept.items() if definition != functions[name]}
    judging = {f"{table}_refuse_marked_change" for table in TABLES}
    assert changed == judging | {f"{table}_fill_revision" for table in TABLES}
    assert all("node" not in kept[name] for name in judging)


@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("table", TABLES)
def test_the_revision_of_a_row_is_never_taken_off(
    owner: Engine, two: tuple[Branch, Branch], table: str, through: str
) -> None:
    # [US-5760] « revision_id est NOT NULL » and « elle refuse toujours l'écriture d'une révision
    # marquée, par toute voie » : no row escapes the guard, which reads the column alone, by losing
    # its revision, in a marked revision as in a current one.
    for branch in two:
        named = _named(table, through, branch.project)
        taken = update(named).where(named.c.node_id == branch.nodes[table])
        with pytest.raises(IntegrityError) as raised, owner.begin() as connection:
            connection.execute(taken.values(revision_id=None))
        assert _cause(raised).sqlstate == NOT_NULL_VIOLATION


# The key to its node, which refuses a row whose structure or node does not exist.
KEYS_TO_NODE = {
    "task": "fk_task_node_id_node",
    "estimate_line": "fk_estimate_line_project_id_node",
}


@pytest.mark.parametrize("state", [KEYED, REQUIRED])
@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("table", TABLES)
def test_a_row_of_an_unknown_structure_or_node_is_refused_by_its_key_required_or_not(
    empty_engine: Engine, written: tuple[Branch, Branch], table: str, through: str, state: str
) -> None:
    # [US-5760] « make check-migrations passe sans écart nouveau » : inserted or moved without its
    # revision, which the base then finds nowhere, the row is refused as before the column was
    # required, by the name of the key, which the tests of the 0.4.0 read; not by the NOT NULL.
    _, current = written
    upgrade(empty_engine, state)
    named = _named(table, through, current.project)
    unknown = {"structure_id" if table == "task" else "node_id": uuid4()}
    statements: tuple[Executable, ...] = (
        insert(named).values(**(current.row(table) | unknown)),
        update(named).where(named.c.node_id == current.nodes[table]).values(**unknown),
    )
    for statement in statements:
        with pytest.raises(IntegrityError) as raised, empty_engine.begin() as connection:
            connection.execute(statement)
        cause = _cause(raised)
        assert (cause.sqlstate, cause.diag.table_name) == (
            FOREIGN_KEY_VIOLATION,
            f"{table}_p_{current.project.hex}",
        )
        assert cause.diag.constraint_name == KEYS_TO_NODE[table]


def _deletion(table: str, through: str, branch: Branch) -> Executable:
    named = _named(table, through, branch.project)
    return delete(named).where(named.c.node_id == branch.nodes[table])


def _unfill(engine: Engine, table: str, branch: Branch) -> None:
    """Take its revision off the row of a table, the guards off, as no code can."""
    named = Base.metadata.tables[table]
    with engine.begin() as connection:
        unguarded(connection)
        of_it = named.c.node_id == branch.nodes[table]
        connection.execute(update(named).where(of_it).values(revision_id=None))


@pytest.mark.parametrize("table", TABLES)
def test_a_row_without_its_revision_stops_the_migration_which_leaves_it_guarded_by_its_node(
    empty_engine: Engine, written: tuple[Branch, Branch], table: str
) -> None:
    # [US-5760] « la validation échoue s'il en restait une sans révision » (« Tables et
    # migrations ») : the base stays at 0083, and the guard still finds by its node the revision,
    # marked, of the row. Once filled, the migration run again ends.
    marked, _ = written
    upgrade(empty_engine, KEYED)
    _unfill(empty_engine, table, marked)
    with pytest.raises(IntegrityError, match="contains null values") as raised:
        upgrade(empty_engine)
    assert _cause(raised).sqlstate == NOT_NULL_VIOLATION
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == KEYED
    for through in ("table", "partition"):
        _refused(empty_engine, _deletion(table, through, marked), "DELETE")
    with empty_engine.begin() as connection:
        unguarded(connection)
        connection.execute(text(FILL_ROWS.replace("<table>", table)))
    upgrade(empty_engine)
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == REQUIRED
        # The table and its two partitions, each table.
        assert [row[2] for row in connection.execute(NOT_NULL)] == [True] * 6


def test_the_descent_of_the_requirement_puts_back_the_guard_by_the_node_and_frees_the_column(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # [US-5760] « Sa descente remet la fonction à deux branches et retire la contrainte » : a row
    # that could then lose its revision is judged by its node; the migration goes up again.
    marked, _ = written
    upgrade(empty_engine, KEYED)
    with empty_engine.connect() as connection:
        functions = connection.execute(FUNCTIONS).all()
    upgrade(empty_engine)
    downgrade(empty_engine, KEYED)
    with empty_engine.connect() as connection:
        assert connection.execute(FUNCTIONS).all() == functions
        assert connection.execute(NOT_NULL).all() == []
    _refuses_a_write_of(empty_engine, marked)
    for table in TABLES:
        _unfill(empty_engine, table, marked)
        for through in ("table", "partition"):
            _refused(empty_engine, _deletion(table, through, marked), "DELETE")
    with empty_engine.begin() as connection:
        unguarded(connection)
        for table in TABLES:
            connection.execute(text(FILL_ROWS.replace("<table>", table)))
    upgrade(empty_engine)
    _refuses_a_write_of(empty_engine, marked)


@pytest.mark.parametrize("way", ["up", "down"])
def test_after_each_step_of_the_requirement_a_write_of_a_marked_revision_is_refused_or_waits(
    empty_engine: Engine, written: tuple[Branch, Branch], way: str
) -> None:
    # [US-5760] « elle refuse toujours l'écriture d'une révision marquée, par toute voie » : after
    # each statement of the migration that changes a table or a guard, going up or down, another
    # session changes and deletes the rows of a marked revision, by the table and by the partition:
    # the guard refuses it, or the migration holds the table.
    marked, _ = written
    upgrade(empty_engine, KEYED if way == "up" else REQUIRED)
    answers: list[str | None] = []

    def tried(statement: Executable) -> str | None:
        try:
            with empty_engine.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout = '20ms'"))
                connection.execute(statement)
        except DBAPIError as error:
            return error.orig.sqlstate if isinstance(error.orig, psycopg.Error) else "unknown"
        return None

    steps: list[str] = []

    @event.listens_for(empty_engine, "after_cursor_execute")
    def meanwhile(_connection: object, _cursor: object, statement: str, *_: object) -> None:
        if not statement.lstrip().startswith(("ALTER TABLE", "CREATE OR REPLACE FUNCTION")):
            return
        steps.append(statement)
        for table in TABLES:
            for through in ("table", "partition"):
                answers.append(tried(_change(table, through, marked)))
                answers.append(tried(_deletion(table, through, marked)))

    if way == "up":
        upgrade(empty_engine)
    else:
        downgrade(empty_engine, KEYED)
    # Up: for each table, the function that fills it, the pose, a validation by partition and that
    # of the table; then the guards. Down: for each table, its two functions and the constraint.
    assert len(steps) == (2 * (1 + 1 + 2 + 1) + 2 if way == "up" else 2 * 3)
    assert set(answers) == {RESTRICT_VIOLATION, LOCK_NOT_AVAILABLE}


# The rows of the partition of the nodes of a project the session has read of late, one after the
# other or by an index.
NODES_READ = text(
    "SELECT seq_tup_read + coalesce(idx_tup_fetch, 0) FROM pg_stat_xact_user_tables "
    "WHERE relname = 'node_p_' || :project"
)


def test_the_guard_a_session_planned_on_a_small_project_reads_no_node_once_it_grew(
    owner: Engine, two: tuple[Branch, Branch]
) -> None:
    # [US-5760] « la garde … juge sans joindre node : elle lit la révision que chaque ligne porte »
    # (#7631) : the session keeps the plan it made on a few nodes; the project grows; a line changed
    # by the same session reads none of them, nor does a task.
    _, branch = two
    grown = [
        node_row(branch.project, branch.revision, branch.structure, rank=10 + each)
        for each in range(1_000)
    ]
    with owner.connect() as connection:
        with connection.begin():
            for table in TABLES:
                connection.execute(_change(table, "table", branch))
        with connection.begin():
            connection.execute(insert(Node), grown)
        # A transaction of its own: a row it had written before would have its keys checked again.
        with connection.begin():
            asked = {"project": branch.project.hex}
            before = connection.scalar(NODES_READ, asked)
            for table in TABLES:
                connection.execute(_change(table, "table", branch))
            assert connection.scalar(NODES_READ, asked) == before


# --- The locks, awaited briefly -----------------------------------------------------------------


# Each migration by its revision: the one before it, and the step a refused lock names.
STEPS = {
    COLUMN: (BEFORE, "add the revision"),
    FILLED: (COLUMN, "fill the revision"),
    KEYED: (FILLED, "pose the key"),
    REQUIRED: (KEYED, "require the revision"),
}


@pytest.mark.parametrize("migration", STEPS)
def test_behind_a_write_that_lasts_each_migration_gives_its_locks_back_and_tries_again(
    empty_engine: Engine,
    written: tuple[Branch, Branch],
    caplog: pytest.LogCaptureFixture,
    migration: str,
) -> None:
    # [US-5760] « sans tenir un verrou au-delà du délai de verrou de l'API » : behind a transaction
    # that wrote a task and stays open, the migration asks for its lock, is refused, says so with
    # its step, and gives back what it took: another write of the same table goes meanwhile.
    _, current = written
    before, step = STEPS[migration]
    upgrade(empty_engine, before)
    caplog.set_level("WARNING")
    with ThreadPoolExecutor(1) as pool:
        with empty_engine.connect() as writing, writing.begin():
            writing.execute(_change("task", "table", current))
            migrating = pool.submit(upgrade, empty_engine, migration)
            _until(
                empty_engine,
                lambda _: any("lock refused" in each and step in each for each in caplog.messages),
                "a refused lock written to the log",
            )
            with empty_engine.begin() as meanwhile:
                meanwhile.execute(text("SET LOCAL lock_timeout = '10s'"))
                meanwhile.execute(_change("estimate_line", "table", current))
            assert not migrating.done()
        migrating.result(timeout=60)
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == migration
        assert connection.scalar(OFF) == 0


# --- A deadlock with a write --------------------------------------------------------------------

# What waits for a lock, of a table or of a row, in the database of the test.
BLOCKED = text(
    "SELECT count(*) FROM pg_locks JOIN pg_stat_activity AS backend USING (pid) "
    "WHERE NOT granted AND backend.datname = current_database()"
)


def _row_of(table: str, branch: Branch) -> Executable:
    """Give the reading of the row of a table that locks it, and leaves the table to the others."""
    held = Base.metadata.tables[table]
    return select(held.c.node_id).where(held.c.node_id == branch.nodes[table]).with_for_update()


def _locked(table: str, branch: Branch) -> Executable:
    """Give the lock of a partition alone: a write that names it takes its table too."""
    named = _named(table, "partition", branch.project).name
    return text(f"LOCK TABLE {named} IN ROW EXCLUSIVE MODE")


# What the write holds before the migration comes, which the migration then waits for while it holds
# the table the write asks next: the row for a batch of ``0082``, a table a key names for ``0083``,
# for each key, a partition of the table for ``0084``.
HELD: dict[str, tuple[str, str, Callable[[Branch], Executable]]] = {
    "0082, a task": (FILLED, "task", lambda branch: _row_of("task", branch)),
    "0082, a line": (FILLED, "estimate_line", lambda branch: _row_of("estimate_line", branch)),
    "0083, a task": (
        KEYED,
        "task",
        lambda branch: text("UPDATE cost_structure SET id = id WHERE id = :id").bindparams(
            id=branch.structure
        ),
    ),
    "0083, a line": (
        KEYED,
        "estimate_line",
        lambda branch: (
            update(Node).where(Node.id == branch.nodes["estimate_line"]).values(rank=Node.rank)
        ),
    ),
    "0084, a task": (REQUIRED, "task", lambda branch: _locked("task", branch)),
    "0084, a line": (REQUIRED, "estimate_line", lambda branch: _locked("estimate_line", branch)),
}


@pytest.mark.parametrize("case", HELD)
def test_a_migration_chosen_as_the_victim_of_a_deadlock_tries_again_and_the_write_passes(
    empty_engine: Engine, written: tuple[Branch, Branch], case: str
) -> None:
    # [US-5760] « sans tenir un verrou au-delà du délai de verrou de l'API » : the migration waits
    # for what a write holds, longer than ``deadlock_timeout``; the write then asks the table the
    # migration holds. The migration, which waited first and alone looks for the cycle, is the
    # victim: it gives its locks back, the write passes, and the migration ends.
    _, current = written
    migration, table, holding = HELD[case]
    upgrade(empty_engine, STEPS[migration][0])
    failures: list[type[BaseException]] = []

    @event.listens_for(empty_engine, "handle_error")
    def noted(context: ExceptionContext) -> None:
        failures.append(type(context.original_exception))

    with ThreadPoolExecutor(1) as pool:
        with empty_engine.connect() as writing, writing.begin():
            writing.execute(text("SET LOCAL deadlock_timeout = '30s'"))
            writing.execute(holding(current))
            migrating = pool.submit(upgrade, empty_engine, migration)
            _until(empty_engine, lambda watching: watching.scalar(BLOCKED) == 1, "it waits")
            writing.execute(_change(table, "table", current))
        migrating.result(timeout=60)
    assert failures == [psycopg.errors.DeadlockDetected]
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == migration
        assert connection.scalar(OFF) == 0
        held = Base.metadata.tables[table]
        label = select(held.c.label).where(held.c.node_id == current.nodes[table])
        assert connection.scalar(label) == "Écrite"
