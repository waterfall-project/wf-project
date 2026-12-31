# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5760] The revision of a task and of a line is required, and their guard reads it alone: 0084.

The constraint is posed, then validated, on the table and on each partition, those to come too; the
guard of a marked revision then loses its branch by ``node`` (#7612). No write of a marked revision
passes meanwhile, a row without its revision stops the migration, and a session that planned the
guard on a small project reads none of its nodes once it grew (#7631).
"""

import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING
from uuid import uuid4

import psycopg
import pytest
from planning_support import node_row
from project_rows import insert_project, unguarded
from row_revision_support import (
    APPLIED,
    FILL_ROWS,
    FILLING,
    FOREIGN_KEY_VIOLATION,
    FUNCTIONS,
    KEYED,
    LOCK_NOT_AVAILABLE,
    NOT_NULL_VIOLATION,
    REQUIRED,
    RESTRICT_VIOLATION,
    TABLES,
    Branch,
    cause_of,
    change,
    named_table,
    refused,
    refuses_a_write_of,
    two_revisions,
    written_before,
)
from sqlalchemy import delete, event, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError

from waterfall.core.planning.tables import Node
from waterfall.migrations.runner import downgrade, upgrade
from waterfall.platform.database import Base

if TYPE_CHECKING:
    from collections.abc import Iterator
    from concurrent.futures import Future

    from sqlalchemy import Engine
    from sqlalchemy.sql import Executable

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5760")


@pytest.fixture
def two(database: Database, owner: Engine) -> Iterator[tuple[Branch, Branch]]:
    """Give two revisions of a project of the migrated database, the first marked."""
    del database
    with two_revisions(owner) as revisions:
        yield revisions


@pytest.fixture
def written(empty_engine: Engine) -> tuple[Branch, Branch]:
    """Write, before the migrations, a marked and a current revision, each in its own project."""
    return written_before(empty_engine)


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
    upgrade(empty_engine, REQUIRED)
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
        named = named_table(table, through, branch.project)
        taken = update(named).where(named.c.node_id == branch.nodes[table])
        with pytest.raises(IntegrityError) as raised, owner.begin() as connection:
            connection.execute(taken.values(revision_id=None))
        assert cause_of(raised).sqlstate == NOT_NULL_VIOLATION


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
    named = named_table(table, through, current.project)
    unknown = {"structure_id" if table == "task" else "node_id": uuid4()}
    statements: tuple[Executable, ...] = (
        insert(named).values(**(current.row(table) | unknown)),
        update(named).where(named.c.node_id == current.nodes[table]).values(**unknown),
    )
    for statement in statements:
        with pytest.raises(IntegrityError) as raised, empty_engine.begin() as connection:
            connection.execute(statement)
        cause = cause_of(raised)
        assert (cause.sqlstate, cause.diag.table_name) == (
            FOREIGN_KEY_VIOLATION,
            f"{table}_p_{current.project.hex}",
        )
        assert cause.diag.constraint_name == KEYS_TO_NODE[table]


def _deletion(table: str, through: str, branch: Branch) -> Executable:
    named = named_table(table, through, branch.project)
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
        upgrade(empty_engine, REQUIRED)
    assert cause_of(raised).sqlstate == NOT_NULL_VIOLATION
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == KEYED
    for through in ("table", "partition"):
        refused(empty_engine, _deletion(table, through, marked), "DELETE")
    with empty_engine.begin() as connection:
        unguarded(connection)
        connection.execute(text(FILL_ROWS.replace("<table>", table)))
    upgrade(empty_engine, REQUIRED)
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == REQUIRED
        # The table and its two partitions, each table.
        assert [row[2] for row in connection.execute(NOT_NULL)] == [True] * 6


@pytest.mark.parametrize("table", TABLES)
def test_behind_a_long_read_the_requirement_lets_a_project_be_created(
    empty_engine: Engine,
    written: tuple[Branch, Branch],
    caplog: pytest.LogCaptureFixture,
    table: str,
) -> None:
    # [US-5760] « sans tenir un verrou au-delà du délai de verrou de l'API » : behind a transaction
    # that reads the table and stays open, the pose is refused and keeps nothing for its next try,
    # neither on the table nor on a function: a project is created meanwhile, its partitions
    # cloning the triggers.
    del written
    upgrade(empty_engine, KEYED)
    caplog.set_level("WARNING")
    with ThreadPoolExecutor(1) as pool:
        with empty_engine.connect() as reading, reading.begin():
            reading.execute(select(func.count()).select_from(Base.metadata.tables[table]))
            migrating = pool.submit(upgrade, empty_engine, REQUIRED)
            deadline = time.monotonic() + 30
            while not any("lock refused" in each and table in each for each in caplog.messages):
                assert time.monotonic() < deadline, "no refused lock written to the log"
                time.sleep(0.01)
            project = uuid4()
            with empty_engine.begin() as meanwhile:
                meanwhile.execute(text("SET LOCAL lock_timeout = '10s'"))
                meanwhile.execute(insert_project(id=project))
                meanwhile.execute(select(func.create_project_partitions(project)))
            assert not migrating.done()
        migrating.result(timeout=60)
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == REQUIRED


# The sessions of the database of the test a lock holds back: they wait for it, or sleep between two
# tries, as ``create_project_partitions`` does for its tables.
HELD_BACK = text(
    "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
    "AND (wait_event_type = 'Lock' OR wait_event = 'PgSleep')"
)


def test_a_project_created_while_the_guards_are_replaced_and_the_migration_both_end(
    empty_engine: Engine, written: tuple[Branch, Branch], caplog: pytest.LogCaptureFixture
) -> None:
    # [US-5760] « sans tenir un verrou au-delà du délai de verrou de l'API » (#7768) : a creation of
    # a project begun once the first guard is replaced is held back while the migration replaces the
    # other one; both end, neither the victim of a deadlock. A migration victim of one would try its
    # step again and end too: the log says it was never refused a lock.
    del written
    upgrade(empty_engine, KEYED)
    caplog.set_level("WARNING")
    created: list[Future[None]] = []

    def create() -> None:
        project = uuid4()
        with empty_engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '10s'"))
            connection.execute(insert_project(id=project))
            connection.execute(select(func.create_project_partitions(project)))

    with ThreadPoolExecutor(1) as pool:

        @event.listens_for(empty_engine, "after_cursor_execute")
        def meanwhile(_connection: object, _cursor: object, statement: str, *_: object) -> None:
            replaced = statement.lstrip().startswith("CREATE OR REPLACE FUNCTION task_refuse")
            if not replaced or created:
                return
            created.append(pool.submit(create))
            deadline = time.monotonic() + 10
            with empty_engine.connect() as watching:
                while not watching.scalar(HELD_BACK):
                    assert time.monotonic() < deadline, "the creation was never held back"
                    watching.rollback()
                    time.sleep(0.01)

        upgrade(empty_engine, REQUIRED)
        created[0].result(timeout=60)
    assert not any("lock refused" in each for each in caplog.messages)
    with empty_engine.connect() as connection:
        assert connection.scalar(APPLIED) == REQUIRED


# The tables of the revision a session holds against every other, reads included.
HELD_ALONE = text(
    "SELECT relation::regclass::text FROM pg_locks WHERE granted AND mode = 'AccessExclusiveLock' "
    "AND database = (SELECT oid FROM pg_database WHERE datname = current_database()) "
    "AND relation IN ('public.task'::regclass, 'public.estimate_line'::regclass) ORDER BY 1"
)


def test_the_descent_holds_both_tables_before_it_replaces_a_function(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # [US-5760] « Sa descente remet la fonction à deux branches et retire la contrainte » (#7768) :
    # both constraints are dropped first, so that the lock of a function, which a creation of a
    # project asks for, is never held while that of a table is awaited.
    del written
    upgrade(empty_engine, REQUIRED)
    held: list[list[str]] = []

    @event.listens_for(empty_engine, "before_cursor_execute")
    def meanwhile(_connection: object, _cursor: object, statement: str, *_: object) -> None:
        if statement.lstrip().startswith("CREATE OR REPLACE FUNCTION") and not held:
            with empty_engine.connect() as watching:
                held.append(list(watching.scalars(HELD_ALONE)))

    downgrade(empty_engine, KEYED)
    assert held == [["estimate_line", "task"]]


def test_the_descent_of_the_requirement_puts_back_the_guard_by_the_node_and_frees_the_column(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # [US-5760] « Sa descente remet la fonction à deux branches et retire la contrainte » : a row
    # that could then lose its revision is judged by its node; the migration goes up again. A
    # project created once the column is required loses the constraint of its partitions too.
    marked, _ = written
    upgrade(empty_engine, KEYED)
    with empty_engine.connect() as connection:
        functions = connection.execute(FUNCTIONS).all()
    upgrade(empty_engine, REQUIRED)
    created = uuid4()
    with empty_engine.begin() as connection:
        connection.execute(insert_project(id=created))
        connection.execute(select(func.create_project_partitions(created)))
        held = {row[0] for row in connection.execute(NOT_NULL)}
    of_it = {f"{table}_p_{created.hex}" for table in TABLES}
    assert of_it <= held
    downgrade(empty_engine, KEYED)
    with empty_engine.connect() as connection:
        assert connection.execute(FUNCTIONS).all() == functions
        assert connection.execute(NOT_NULL).all() == []
    refuses_a_write_of(empty_engine, marked)
    for table in TABLES:
        _unfill(empty_engine, table, marked)
        for through in ("table", "partition"):
            refused(empty_engine, _deletion(table, through, marked), "DELETE")
    with empty_engine.begin() as connection:
        unguarded(connection)
        for table in TABLES:
            connection.execute(text(FILL_ROWS.replace("<table>", table)))
    upgrade(empty_engine, REQUIRED)
    refuses_a_write_of(empty_engine, marked)
    with empty_engine.connect() as connection:
        validated = {row[0] for row in connection.execute(NOT_NULL) if row[2]}
    assert of_it <= validated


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
                answers.append(tried(change(table, through, marked)))
                answers.append(tried(_deletion(table, through, marked)))

    if way == "up":
        upgrade(empty_engine, REQUIRED)
    else:
        downgrade(empty_engine, KEYED)
    # Up: for each table, the pose, the function that fills it, a validation by partition and that
    # of the table; then the guards. Down: for each table, the constraint and its two functions.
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
                connection.execute(change(table, "table", branch))
        with connection.begin():
            connection.execute(insert(Node), grown)
        # A transaction of its own: a row it had written before would have its keys checked again.
        with connection.begin():
            asked = {"project": branch.project.hex}
            before = connection.scalar(NODES_READ, asked)
            for table in TABLES:
                connection.execute(change(table, "table", branch))
            assert connection.scalar(NODES_READ, asked) == before
