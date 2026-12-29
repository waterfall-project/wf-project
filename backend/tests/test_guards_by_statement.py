# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4900] The guards of a marked revision judge a statement: migration 0076 (EP-45, #5714).

The thirteen revised tables the copy of a revision fills keep their guard, now run once per
statement with the rows it wrote: an insertion, a change and a deletion of a row of a marked
revision are refused by the database itself, owner included, with the message of the guard by row;
the same statement on the same rows, the revision not marked, passes. The revision written is held
``FOR KEY SHARE`` once the statement is done, as each row held it. The guards of ``revision`` and
``cost_structure`` stay by row, and the descent puts back the guards by row as they were.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import psycopg
import pytest
from estimate_support import (
    Bearer,
    LineReference,
    calendar_image_row,
    category_image_row,
    insert_line,
    rate_row,
    role_image_row,
    write_reference,
)
from indicators_support import indicator_row
from planning_support import insert_task, link_row, node_row
from project_rows import (
    MARKED,
    insert_project,
    insert_revision,
    insert_structure,
    projects_with_partitions,
    risk_row,
    unguarded,
)
from risks_support import evaluation_row, review_row
from sqlalchemy import Engine, MetaData, delete, false, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError, OperationalError
from support import wait_for_a_lock

from waterfall.core.estimate.tables import (
    EstimateLine,
    RevisionCalendar,
    RevisionCategory,
    RevisionRate,
    RevisionRole,
)
from waterfall.core.indicators.tables import RevisionIndicator
from waterfall.core.planning.tables import Node, Task, TaskLink, TaskLinkConflict
from waterfall.core.revisions.tables import OwnEstimateAbandonment, Revision
from waterfall.core.risks.tables import Risk, RiskEvaluation, RiskReview
from waterfall.migrations.runner import downgrade, upgrade
from waterfall.platform.database import Base

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from sqlalchemy import ColumnElement, Connection, Table
    from sqlalchemy.sql import Executable

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-4900")

# The tables the copy of a revision fills, whose guard judges a statement.
GUARDED: tuple[type[Base], ...] = (
    Node,
    Task,
    TaskLink,
    TaskLinkConflict,
    EstimateLine,
    RevisionRate,
    RevisionRole,
    RevisionCalendar,
    RevisionCategory,
    RevisionIndicator,
    RiskEvaluation,
    RiskReview,
    OwnEstimateAbandonment,
)
VERBS = ("INSERT", "UPDATE", "DELETE")
REFUSED = "a row of a marked revision is never written: {verb} refused"
RESTRICT_VIOLATION = "23001"
DRAFT = {"status": "draft", "version_name": None, "marked_at": None}


@dataclass(frozen=True)
class Filled:
    """A revision that holds one row a test writes in each guarded table, and its project.

    ``rows`` gives, for each table, the column and the value that name that row alone: a row no
    key of another table names but by a cascade, so that the guard alone refuses its deletion.
    """

    project: UUID
    revision: UUID
    rows: dict[str, tuple[str, object]]

    def row(self, table: Table) -> ColumnElement[bool]:
        """Give the condition that names the row of a table, or of one of its partitions."""
        column, value = self.rows[table.name.split("_p_")[0]]
        return table.c[column] == value


def _fill(connection: Connection, project: UUID, revision: UUID) -> dict[str, tuple[str, object]]:
    """Write a row of each guarded table in a current revision; give its column and its value."""
    structure, own, risk = uuid4(), uuid4(), uuid4()
    reference = write_reference(connection)
    connection.execute(insert_revision(project, id=revision))
    connection.execute(insert_structure(project, revision, id=structure))
    connection.execute(insert(Risk).values(**risk_row(project, id=risk)))
    connection.execute(insert_structure(project, revision, id=own, kind="risk", risk_id=risk))
    first = insert_task(connection, project, revision, structure, rank=1)
    second = insert_task(connection, project, revision, structure, rank=2)
    alone = insert_task(connection, project, revision, structure, rank=3)
    link = link_row(project, revision, structure, first, second, in_conflict=True)
    connection.execute(insert(TaskLink).values(**link))
    connection.execute(
        insert(TaskLinkConflict).values(
            project_id=project,
            link_id=link["id"],
            node_id=second,
            revision_id=revision,
            structure_id=structure,
        )
    )
    line = insert_line(connection, Bearer(project, revision, structure, first), reference)
    rate = rate_row(project, revision, reference.category)
    images = {
        RevisionRole: role_image_row(project, revision, reference),
        RevisionCalendar: calendar_image_row(project, revision, reference),
        RevisionCategory: category_image_row(project, revision, reference),
    }
    connection.execute(insert(RevisionRate).values(**rate))
    for table, image in images.items():
        connection.execute(insert(table).values(**image))
    evaluation = evaluation_row(project, risk, (revision, own), reference.category)
    connection.execute(insert(RiskEvaluation).values(**evaluation))
    review = review_row(project, risk, revision)
    connection.execute(insert(RiskReview).values(**review))
    abandonment = {
        "project_id": project,
        "id": uuid4(),
        "revision_id": revision,
        "structure_id": own,
        "node_lineage_id": uuid4(),
        "predecessor_lineage_id": None,
        "successor_lineage_id": None,
        "created_at": MARKED["marked_at"],
        "created_by": None,
    }
    connection.execute(insert(OwnEstimateAbandonment).values(**abandonment))
    # A document of the indicators is written by the marking of its revision alone, at its instant.
    indicator = indicator_row(project, revision, computed_at=MARKED["marked_at"])
    connection.execute(insert(RevisionIndicator).values(**indicator))
    return {
        "node": ("id", line),
        "task": ("node_id", alone),
        "task_link": ("id", link["id"]),
        "task_link_conflict": ("link_id", link["id"]),
        "estimate_line": ("node_id", line),
        "revision_rate": ("id", rate["id"]),
        **{table.__tablename__: ("id", image["id"]) for table, image in images.items()},
        "revision_indicator": ("id", indicator["id"]),
        "risk_evaluation": ("risk_id", risk),
        "risk_review": ("id", review["id"]),
        "own_estimate_abandonment": ("id", abandonment["id"]),
    }


@pytest.fixture
def filled(database: Database, owner: Engine) -> Iterator[Filled]:
    """Fill a revision with a row of each guarded table, then mark it, around the service."""
    del database
    with projects_with_partitions(owner) as (project,):
        revision = uuid4()
        with owner.begin() as connection:
            rows = _fill(connection, project, revision)
            connection.execute(update(Revision).where(Revision.id == revision).values(**MARKED))
        yield Filled(project, revision, rows)


def _table(model: type[Base]) -> Table:
    return Base.metadata.tables[model.__tablename__]


def _partition(model: type[Base], project: UUID) -> Table:
    """Give the partition of a project of a guarded table, with the columns of its table."""
    return _table(model).to_metadata(MetaData(), name=f"{model.__tablename__}_p_{project.hex}")


def _statement(
    connection: Connection, table: Table, verb: str, row: ColumnElement[bool]
) -> Executable:
    """Give the statement of a verb on the row: its deletion, a change, or its insertion again.

    The change writes a column to its own value, one no key holds if the table has one; the
    insertion writes back the row as it was, deleted first with the guards and the keys off.
    ``table`` is the guarded table, or one of its partitions, which the statement names.
    """
    if verb == "DELETE":
        return delete(table).where(row)
    if verb == "UPDATE":
        kept = [column for column in table.columns if not column.primary_key]
        free = next((column for column in kept if not column.foreign_keys), kept[0])
        return update(table).where(row).values({free: free})
    held = connection.execute(select(table).where(row)).mappings().one()
    unguarded(connection)
    connection.execute(delete(table).where(row))
    connection.execute(text("SET LOCAL session_replication_role = origin"))
    return insert(table).values(dict(held))


@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("verb", VERBS)
@pytest.mark.parametrize("model", GUARDED, ids=[model.__tablename__ for model in GUARDED])
def test_a_row_of_a_marked_revision_is_refused_by_the_database_and_one_of_a_current_one_written(
    owner: Engine, filled: Filled, model: type[Base], verb: str, through: str
) -> None:
    # [US-4900] « toute écriture d'une révision marquée, table par table, est encore refusée par la
    # base elle-même » : the statement, the owner its writer, is refused with the message and the
    # code of the guard by row, whether it names the table or the partition of the project; the
    # same statement on the same row, the revision turned back to current with the guards off,
    # writes it — and its transaction is rolled back.
    named = _table(model) if through == "table" else _partition(model, filled.project)
    row = filled.row(named)
    with pytest.raises(DBAPIError) as raised, owner.begin() as connection:
        connection.execute(_statement(connection, named, verb, row))
    cause = raised.value.orig
    assert isinstance(cause, psycopg.Error)
    assert (cause.sqlstate, cause.diag.message_primary) == (
        RESTRICT_VIOLATION,
        REFUSED.format(verb=verb),
    )
    with owner.connect() as connection, connection.begin() as transaction:
        unguarded(connection)
        of_it = Revision.id == filled.revision
        connection.execute(update(Revision).where(of_it).values(**DRAFT))
        connection.execute(text("SET LOCAL session_replication_role = origin"))
        connection.execute(_statement(connection, named, verb, row))
        left = connection.scalar(select(func.count()).select_from(named).where(row))
        assert left == (0 if verb == "DELETE" else 1)
        transaction.rollback()
    with owner.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(named).where(row)) == 1


@dataclass(frozen=True)
class Current:
    """A current revision of a project, its main structure, a task of it and a line of the task."""

    revision: UUID
    structure: UUID
    task: UUID
    line: UUID


@pytest.fixture
def current(database: Database, owner: Engine) -> Iterator[tuple[UUID, Current]]:
    """Write a current revision with a task and its line, around the service; give its project."""
    del database
    with projects_with_partitions(owner) as (project,):
        revision, structure = uuid4(), uuid4()
        with owner.begin() as connection:
            reference = write_reference(connection)
            connection.execute(insert_revision(project, id=revision))
            connection.execute(insert_structure(project, revision, id=structure))
            task = insert_task(connection, project, revision, structure)
            line = insert_line(connection, Bearer(project, revision, structure, task), reference)
        yield project, Current(revision, structure, task, line)


def _held(owner: Engine, revision: UUID) -> bool:
    """Say whether another transaction holds the revision: its lock for change is not given."""
    try:
        with owner.begin() as connection:
            connection.execute(
                select(Revision.id).where(Revision.id == revision).with_for_update(nowait=True)
            )
    except OperationalError as error:
        if not isinstance(error.orig, psycopg.errors.LockNotAvailable):
            raise
        return True
    return False


# The writes of a current revision whose key columns stay as they were: no key takes the revision,
# its guard alone does. A node by its revision, a task and a line through their node.
WRITES: dict[str, Callable[[Current], Executable]] = {
    "node": lambda current: (
        update(Node).where(Node.id == current.line).values(lock_version=Node.lock_version + 1)
    ),
    "task": lambda current: (
        update(Task).where(Task.node_id == current.task).values(label="Écrite avant le marquage")
    ),
    "estimate_line": lambda current: (
        update(EstimateLine)
        .where(EstimateLine.node_id == current.line)
        .values(label="Écrite avant le marquage")
    ),
}


@pytest.mark.parametrize("written", WRITES)
def test_a_statement_holds_the_revision_it_wrote_once_it_is_done(
    owner: Engine, current: tuple[UUID, Current], written: str
) -> None:
    # [US-4900] « prend une fois par révision touchée le verrou partagé que chaque ligne prenait
    # (FOR KEY SHARE) » : a node changed by its revision, a task and a line through their node — the
    # two readings —, no key column written, and the revision is held until the transaction ends,
    # which holds the marking off.
    _, revision = current
    assert not _held(owner, revision.revision)
    with owner.connect() as connection, connection.begin() as transaction:
        connection.execute(WRITES[written](revision))
        assert _held(owner, revision.revision)
        transaction.rollback()
    assert not _held(owner, revision.revision)


def _marking(owner: Engine, revision: UUID) -> None:
    """Mark a revision as the marking does: its row locked for change first (#2104), then marked."""
    with owner.begin() as connection:
        of_it = Revision.id == revision
        connection.execute(select(Revision.id).where(of_it).with_for_update())
        connection.execute(update(Revision).where(of_it).values(**MARKED))


@pytest.mark.parametrize("written", ["node", "estimate_line"])
def test_the_marking_waits_for_a_write_of_a_node_or_a_line_begun_before_it(
    database: Database, owner: Engine, current: tuple[UUID, Current], written: str
) -> None:
    # [US-4900] « tient le marquage à l'écart d'une écriture en cours » (#2104): a write of the
    # revision, its keys as they were, holds it once its statement is done; the marking, which locks
    # the revision for change, waits for it to end, then marks what it wrote.
    _, revision = current
    statement = WRITES[written](revision)
    with ThreadPoolExecutor(1) as others, owner.connect() as writing:
        writing.execute(statement)
        marked = others.submit(_marking, owner, revision.revision)
        wait_for_a_lock(database)
        assert not marked.done()
        writing.commit()
        marked.result(timeout=10)
    with owner.connect() as connection:
        status = connection.scalar(select(Revision.status).where(Revision.id == revision.revision))
        kept = connection.execute(
            select(Node.lock_version, EstimateLine.label)
            .join(EstimateLine, EstimateLine.node_id == Node.id)
            .where(Node.id == revision.line)
        ).one()
    assert status == "marked"
    if written == "node":
        assert kept.lock_version == 2
    else:
        assert kept.label == "Écrite avant le marquage"


# --- A change of the revision of a row, and a statement over two revisions -----------------------


@dataclass(frozen=True)
class Branch:
    """A revision, and what a row may leave or enter in it: a line, a bare node, a review."""

    revision: UUID
    line: UUID
    bare: UUID
    review: UUID


@dataclass(frozen=True)
class Two:
    """A marked revision and the current one of a project, each a ``Branch``."""

    project: UUID
    marked: UUID
    current: UUID
    of: dict[UUID, Branch]


def _branch(
    connection: Connection, project: UUID, revision: UUID, risk: UUID, reference: LineReference
) -> Branch:
    """Write a revision with a task, a line of it, a node of a line without facet, and a review."""
    structure = uuid4()
    connection.execute(insert_revision(project, id=revision))
    connection.execute(insert_structure(project, revision, id=structure))
    task = insert_task(connection, project, revision, structure)
    line = insert_line(connection, Bearer(project, revision, structure, task), reference)
    bare = node_row(project, revision, structure, kind="estimate_line", parent_id=task, rank=2)
    connection.execute(insert(Node).values(**bare))
    review = review_row(project, risk, revision)
    connection.execute(insert(RiskReview).values(**review))
    bare_id, review_id = bare["id"], review["id"]
    assert isinstance(bare_id, UUID)
    assert isinstance(review_id, UUID)
    return Branch(revision, line, bare_id, review_id)


@pytest.fixture
def two(database: Database, owner: Engine) -> Iterator[Two]:
    """Write a revision, mark it, then the current one, around the service."""
    del database
    with projects_with_partitions(owner) as (project,):
        marked, current, risk = uuid4(), uuid4(), uuid4()
        with owner.begin() as connection:
            reference = write_reference(connection)
            connection.execute(insert(Risk).values(**risk_row(project, id=risk)))
            of_marked = _branch(connection, project, marked, risk, reference)
            connection.execute(update(Revision).where(Revision.id == marked).values(**MARKED))
            of_current = _branch(connection, project, current, risk, reference)
        yield Two(project, marked, current, {marked: of_marked, current: of_current})


def _refused(owner: Engine, statement: Executable, verb: str) -> None:
    """Run the statement as the owner; say it is refused by the guard, with its message."""
    with pytest.raises(DBAPIError) as raised, owner.begin() as connection:
        connection.execute(statement)
    cause = raised.value.orig
    assert isinstance(cause, psycopg.Error)
    assert (cause.sqlstate, cause.diag.message_primary) == (
        RESTRICT_VIOLATION,
        REFUSED.format(verb=verb),
    )


# A row moved from a revision to the other: a review by its own revision, a line by its node and
# the revision it bears with it (US-5760) — by its node alone, a key refuses it before the guard
# (``test_migration_task_and_line_revision.py``).
# The statement names the table, or the partition of the project that the test passes.
MOVES: dict[str, Callable[[Table, Branch, Branch], Executable]] = {
    "risk_review": lambda named, moved, there: (
        update(named).where(named.c.id == moved.review).values(revision_id=there.revision)
    ),
    "estimate_line": lambda named, moved, there: (
        update(named)
        .where(named.c.node_id == moved.line)
        .values(node_id=there.bare, revision_id=there.revision)
    ),
}
MODELS = {"risk_review": RiskReview, "estimate_line": EstimateLine}


def _named(table: str, through: str, project: UUID) -> Table:
    """Give the table, or its partition of the project, that a statement of a test names."""
    model = MODELS[table]
    return _table(model) if through == "table" else _partition(model, project)


@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("way", ["out of the marked", "into the marked"])
@pytest.mark.parametrize("table", MOVES)
def test_a_change_that_moves_a_row_out_of_or_into_a_marked_revision_is_refused(
    owner: Engine, two: Two, table: str, way: str, through: str
) -> None:
    # [US-4900] « toute écriture d'une révision marquée, table par table, est encore refusée par la
    # base elle-même » : a change judged on the rows before it and after it — a review given
    # another revision, a line another node, whose revision is the marked one before the change,
    # or after it; the statement names the table or the partition of the project.
    source, target = (
        (two.marked, two.current) if way == "out of the marked" else (two.current, two.marked)
    )
    statement = MOVES[table](_named(table, through, two.project), two.of[source], two.of[target])
    _refused(owner, statement, "UPDATE")
    with owner.connect() as connection:
        assert (
            connection.scalar(
                select(RiskReview.revision_id).where(RiskReview.id == two.of[source].review)
            )
            == source
        )
        assert (
            connection.scalar(
                select(func.count())
                .select_from(EstimateLine)
                .where(EstimateLine.node_id == two.of[source].line)
            )
            == 1
        )


# A statement over a row of each revision, or of the current one alone.
OVER: dict[str, Callable[[Table, str, list[Branch]], Executable]] = {
    "risk_review": lambda named, verb, branches: (
        delete(named) if verb == "DELETE" else update(named).values(state=named.c.state)
    ).where(named.c.id.in_([branch.review for branch in branches])),
    "estimate_line": lambda named, verb, branches: (
        delete(named) if verb == "DELETE" else update(named).values(label=named.c.label)
    ).where(named.c.node_id.in_([branch.line for branch in branches])),
}


@pytest.mark.parametrize("through", ["table", "partition"])
@pytest.mark.parametrize("verb", ["UPDATE", "DELETE"])
@pytest.mark.parametrize("table", OVER)
def test_a_statement_over_a_current_and_a_marked_revision_is_refused_whole(
    owner: Engine, two: Two, table: str, verb: str, through: str
) -> None:
    # [US-4900] « toute écriture d'une révision marquée … est encore refusée » : one statement that
    # writes a row of the current revision and one of the marked is refused, and writes neither;
    # the same statement on the row of the current revision alone writes it; the statement names
    # the table or the partition of the project.
    named = _named(table, through, two.project)
    both = [two.of[two.current], two.of[two.marked]]
    _refused(owner, OVER[table](named, verb, both), verb)
    with owner.connect() as connection, connection.begin() as transaction:
        written = connection.execute(OVER[table](named, verb, [two.of[two.current]]))
        assert written.rowcount == 1
        transaction.rollback()
    with owner.connect() as connection:
        reviews = select(func.count()).select_from(RiskReview)
        lines = select(func.count()).select_from(EstimateLine)
        kept = (
            connection.scalar(reviews.where(RiskReview.id.in_([b.review for b in both]))),
            connection.scalar(lines.where(EstimateLine.node_id.in_([b.line for b in both]))),
        )
    assert kept == (2, 2)


# --- The triggers, and the descent --------------------------------------------------------------

TRIGGERS = text(
    "SELECT tgrelid::regclass::text, tgname, pg_get_triggerdef(oid) FROM pg_trigger "
    "WHERE NOT tgisinternal AND tgname LIKE '%refuse_marked%' ORDER BY 1, 2"
)
FUNCTIONS = text(
    "SELECT proname, pg_get_functiondef(oid) FROM pg_proc "
    "WHERE pronamespace = 'public'::regnamespace AND (proname LIKE '%refuse_marked_change' "
    "OR proname IN ('create_project_partitions', 'reserve_project_partitions')) "
    "ORDER BY 1"
)
TRANSITIONS = {
    "insert": "REFERENCING NEW TABLE AS new_rows",
    "update": "REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows",
    "delete": "REFERENCING OLD TABLE AS old_rows",
}
GUARDED_TABLES = sorted(model.__tablename__ for model in GUARDED)


def _expected(suffix: str = "") -> dict[tuple[str, str], str]:
    """Give the three triggers by statement of each guarded table, or of its partitions."""
    return {
        (f"{table}{suffix}", f"{table}_refuse_marked_{verb}"): (
            f"CREATE TRIGGER {table}_refuse_marked_{verb} AFTER {verb.upper()} "
            f"ON public.{table}{suffix} {transition} FOR EACH STATEMENT "
            f"EXECUTE FUNCTION {table}_refuse_marked_change()"
        )
        for table in GUARDED_TABLES
        for verb, transition in TRANSITIONS.items()
    }


def _guards_of(connection: Connection, suffix: str = "") -> dict[tuple[str, str], str]:
    """Read the guards of the guarded tables, or of their partitions ``suffix``."""
    named = {f"{table}{suffix}" for table in GUARDED_TABLES}
    return {
        (table, name): form for table, name, form in connection.execute(TRIGGERS) if table in named
    }


def test_the_guards_of_the_copy_run_by_statement_those_of_a_revision_and_a_structure_by_row(
    database: Database, owner: Engine
) -> None:
    # [US-4900] « ne sont plus payés ligne à ligne par la copie d'une révision » : each table the
    # copy fills has three triggers after a statement, one per verb, with the rows it wrote, and
    # each of its partitions the same three — a partition made for a project, one made for the
    # reserve, one made to complete a set of the reserve —; the revisions and the structures keep
    # theirs before each row.
    del database
    with owner.connect() as connection:
        triggers = {(table, name): form for table, name, form in connection.execute(TRIGGERS)}
        assert _guards_of(connection) == _expected()
    structure = triggers["cost_structure", "cost_structure_refuse_marked_change"]
    assert "BEFORE INSERT OR DELETE OR UPDATE ON public.cost_structure FOR EACH ROW" in structure
    revision = triggers["revision", "revision_refuse_marked_change"]
    assert "BEFORE DELETE OR UPDATE ON public.revision FOR EACH ROW" in revision
    with projects_with_partitions(owner) as (project,), owner.connect() as connection:
        suffix = f"_p_{project.hex}"
        assert _guards_of(connection, suffix) == _expected(suffix)
    reserved, incomplete = uuid4(), uuid4()
    with owner.connect() as connection, connection.begin() as transaction:
        # A set without its partitions is completed by the filling, then the reserve is filled.
        connection.execute(
            text("INSERT INTO project_partition_reserve (id) VALUES (:id)"), {"id": incomplete}
        )
        held = connection.scalar(text("SELECT count(*) FROM project_partition_reserve"))
        made = select(func.reserve_project_partitions(reserved, (held or 0) + 1))
        assert connection.scalar(made) is True
        for each in (reserved, incomplete):
            suffix = f"_p_{each.hex}"
            assert _guards_of(connection, suffix) == _expected(suffix)
        transaction.rollback()


def test_a_statement_is_judged_by_the_guard_of_the_table_it_names_alone(
    database: Database, owner: Engine
) -> None:
    # [US-4900] the guard of a partition runs for a statement that names the partition, that of
    # the table for one that names the table, never both: no statement is judged twice. The
    # function of the guard, replaced in a transaction rolled back, notes where it runs.
    del database
    noting = text(
        "CREATE OR REPLACE FUNCTION node_refuse_marked_change() RETURNS trigger "
        "LANGUAGE plpgsql AS $$ BEGIN "
        "INSERT INTO judged VALUES (TG_TABLE_NAME, TG_OP); RETURN NULL; END $$"
    )
    with projects_with_partitions(owner) as (project,):
        named = (_table(Node), _partition(Node, project))
        with owner.connect() as connection, connection.begin() as transaction:
            connection.execute(text("CREATE TEMPORARY TABLE judged (named text, verb text)"))
            connection.execute(noting)
            for table in named:
                none = select(table).where(false())
                connection.execute(insert(table).from_select(list(table.columns), none))
                connection.execute(update(table).where(false()).values(rank=table.c.rank))
                connection.execute(delete(table).where(false()))
            judged = connection.execute(text("SELECT named, verb FROM judged")).all()
            transaction.rollback()
    assert [tuple(row) for row in judged] == [
        (table.name, verb) for table in named for verb in VERBS
    ]


def test_the_descent_puts_back_the_guards_by_row_as_their_migrations_wrote_them(
    empty_engine: Engine,
) -> None:
    # [US-4900] « la règle ne change pas » : at 0075, the triggers by row — of the tables and of a
    # partition of a project, of the reserve, and of a set the reserve completed — and their
    # functions; the descent from 0076 gives them back as they were.
    upgrade(empty_engine, "0075")
    project, reserved, incomplete = uuid4(), uuid4(), uuid4()
    with empty_engine.begin() as connection:
        connection.execute(insert_project(id=project))
        connection.execute(select(func.create_project_partitions(project)))
        connection.execute(
            text("INSERT INTO project_partition_reserve (id) VALUES (:id)"), {"id": incomplete}
        )
        held = connection.scalar(text("SELECT count(*) FROM project_partition_reserve"))
        made = select(func.reserve_project_partitions(reserved, (held or 0) + 1))
        assert connection.scalar(made) is True
    with empty_engine.connect() as connection:
        before = (connection.execute(TRIGGERS).all(), connection.execute(FUNCTIONS).all())
    # The comparison holds the triggers of the partitions of the reserve and of the completed set.
    tables = {table for table, _, _ in before[0]}
    assert {f"node_p_{each.hex}" for each in (reserved, incomplete)} <= tables
    upgrade(empty_engine, "0076")
    with empty_engine.connect() as connection:
        after = (connection.execute(TRIGGERS).all(), connection.execute(FUNCTIONS).all())
    assert after[0] != before[0]
    assert after[1] != before[1]
    downgrade(empty_engine, "0075")
    with empty_engine.connect() as connection:
        assert (connection.execute(TRIGGERS).all(), connection.execute(FUNCTIONS).all()) == before


PARTITIONS = text(
    "SELECT parent.relname, child.relname FROM pg_inherits "
    "JOIN pg_class parent ON parent.oid = pg_inherits.inhparent "
    "JOIN pg_class child ON child.oid = pg_inherits.inhrelid "
    "WHERE parent.relnamespace = 'public'::regnamespace AND parent.relname = ANY(:guarded) "
    "ORDER BY 1, 2"
)


def test_every_partition_of_a_guarded_table_holds_its_three_guards_by_statement(
    database: Database, owner: Engine
) -> None:
    # [US-4900] a partition holds its three triggers after a statement, which a partition does not
    # take from its table: the test finds the partitions in the catalogue, at the head of the
    # migrations, those of a project, of the reserve, of a set completed — so that a migration that
    # creates or attaches a partition without ``create_project_partitions`` or
    # ``reserve_project_partitions`` makes it fail. Its limit: it sees only the partitions of the
    # test database; a migration that loops over projects already in a database leaves none in an
    # empty one, which the migrations' own tests and the review keep.
    del database
    reserved = uuid4()
    with (
        projects_with_partitions(owner) as (project,),
        owner.connect() as connection,
        connection.begin() as transaction,
    ):
        held = connection.scalar(text("SELECT count(*) FROM project_partition_reserve"))
        made = select(func.reserve_project_partitions(reserved, (held or 0) + 1))
        assert connection.scalar(made) is True
        found = connection.execute(PARTITIONS, {"guarded": GUARDED_TABLES}).all()
        guards = {(table, name): form for table, name, form in connection.execute(TRIGGERS)}
        transaction.rollback()
    partitions = {child for _, child in found}
    assert {f"node_p_{project.hex}", f"node_p_{reserved.hex}"} <= partitions
    assert {parent for parent, _ in found} == set(GUARDED_TABLES)
    # The definition, not the name alone: a trigger by row, or without ``REFERENCING``, fails.
    wrong = {
        (child, f"{parent}_refuse_marked_{verb}"): guards.get(
            (child, f"{parent}_refuse_marked_{verb}")
        )
        for parent, child in found
        for verb in TRANSITIONS
        if guards.get((child, f"{parent}_refuse_marked_{verb}"))
        != _expected(child.removeprefix(parent))[(child, f"{parent}_refuse_marked_{verb}")]
    }
    assert wrong == {}
