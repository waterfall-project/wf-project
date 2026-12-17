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

from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import psycopg
import pytest
from estimate_support import (
    Bearer,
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
from sqlalchemy import Engine, delete, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError, OperationalError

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
    from collections.abc import Iterator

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

    ``rows`` gives, for each table, the condition that names that row alone: a row no key of
    another table names but by a cascade, so that the guard alone refuses its deletion.
    """

    project: UUID
    revision: UUID
    rows: dict[str, ColumnElement[bool]]


def _fill(connection: Connection, project: UUID, revision: UUID) -> dict[str, ColumnElement[bool]]:
    """Write a row of each guarded table in a current revision; give the condition of each."""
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
        "node": Node.id == line,
        "task": Task.node_id == alone,
        "task_link": TaskLink.id == link["id"],
        "task_link_conflict": TaskLinkConflict.link_id == link["id"],
        "estimate_line": EstimateLine.node_id == line,
        "revision_rate": RevisionRate.id == rate["id"],
        **{table.__tablename__: table.id == image["id"] for table, image in images.items()},
        "revision_indicator": RevisionIndicator.id == indicator["id"],
        "risk_evaluation": RiskEvaluation.risk_id == risk,
        "risk_review": RiskReview.id == review["id"],
        "own_estimate_abandonment": OwnEstimateAbandonment.id == abandonment["id"],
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


def _statement(
    connection: Connection, model: type[Base], verb: str, row: ColumnElement[bool]
) -> Executable:
    """Give the statement of a verb on the row: its deletion, a change, or its insertion again.

    The change writes a column to its own value, one no key holds if the table has one; the
    insertion writes back the row as it was, deleted first with the guards and the keys off.
    """
    table = _table(model)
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


@pytest.mark.parametrize("verb", VERBS)
@pytest.mark.parametrize("model", GUARDED, ids=[model.__tablename__ for model in GUARDED])
def test_a_row_of_a_marked_revision_is_refused_by_the_database_and_one_of_a_current_one_written(
    owner: Engine, filled: Filled, model: type[Base], verb: str
) -> None:
    # [US-4900] « toute écriture d'une révision marquée, table par table, est encore refusée par la
    # base elle-même » : the statement, the owner its writer, is refused with the message and the
    # code of the guard by row; the same statement on the same row, the revision turned back to
    # current with the guards off, writes it — and its transaction is rolled back.
    row = filled.rows[model.__tablename__]
    with pytest.raises(DBAPIError) as raised, owner.begin() as connection:
        connection.execute(_statement(connection, model, verb, row))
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
        connection.execute(_statement(connection, model, verb, row))
        left = connection.scalar(select(func.count()).select_from(_table(model)).where(row))
        assert left == (0 if verb == "DELETE" else 1)
        transaction.rollback()
    with owner.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(_table(model)).where(row)) == 1


@dataclass(frozen=True)
class Current:
    """A current revision of a project, its main structure and a task of it."""

    revision: UUID
    structure: UUID
    task: UUID


@pytest.fixture
def current(database: Database, owner: Engine) -> Iterator[tuple[UUID, Current]]:
    """Write a current revision with a task, around the service; give its project too."""
    del database
    with projects_with_partitions(owner) as (project,):
        revision, structure = uuid4(), uuid4()
        with owner.begin() as connection:
            connection.execute(insert_revision(project, id=revision))
            connection.execute(insert_structure(project, revision, id=structure))
            task = insert_task(connection, project, revision, structure)
        yield project, Current(revision, structure, task)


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


def test_a_statement_holds_the_revision_it_wrote_once_it_is_done(
    owner: Engine, current: tuple[UUID, Current]
) -> None:
    # [US-4900] « prend une fois par révision touchée le verrou partagé que chaque ligne prenait
    # (FOR KEY SHARE) » : a node written by its revision, a task changed through its node — the two
    # readings —, and the revision is held until the transaction ends, which holds the marking off.
    project, revision = current
    node = node_row(
        project,
        revision.revision,
        revision.structure,
        kind="estimate_line",
        parent_id=revision.task,
        rank=2,
    )
    statements = (
        insert(Node).values(**node),
        update(Task).where(Task.node_id == revision.task).values(label=Task.label),
    )
    assert not _held(owner, revision.revision)
    for statement in statements:
        with owner.connect() as connection, connection.begin() as transaction:
            connection.execute(statement)
            assert _held(owner, revision.revision)
            transaction.rollback()
        assert not _held(owner, revision.revision)


# --- The triggers, and the descent --------------------------------------------------------------

TRIGGERS = text(
    "SELECT tgrelid::regclass::text, tgname, pg_get_triggerdef(oid) FROM pg_trigger "
    "WHERE NOT tgisinternal AND tgname LIKE '%refuse_marked%' ORDER BY 1, 2"
)
FUNCTIONS = text(
    "SELECT proname, pg_get_functiondef(oid) FROM pg_proc "
    "WHERE pronamespace = 'public'::regnamespace AND proname LIKE '%refuse_marked_change' "
    "ORDER BY 1"
)


def test_the_guards_of_the_copy_run_by_statement_those_of_a_revision_and_a_structure_by_row(
    database: Database, owner: Engine
) -> None:
    # [US-4900] « ne sont plus payés ligne à ligne par la copie d'une révision » : each table the
    # copy fills has three triggers after a statement, one per verb, with the rows it wrote; the
    # revisions and the structures keep theirs before each row.
    del database
    with owner.connect() as connection:
        triggers = {(table, name): form for table, name, form in connection.execute(TRIGGERS)}
    structure = triggers["cost_structure", "cost_structure_refuse_marked_change"]
    assert "BEFORE INSERT OR DELETE OR UPDATE ON public.cost_structure FOR EACH ROW" in structure
    revision = triggers["revision", "revision_refuse_marked_change"]
    assert "BEFORE DELETE OR UPDATE ON public.revision FOR EACH ROW" in revision
    guarded = sorted(model.__tablename__ for model in GUARDED)
    transitions = {
        "insert": "REFERENCING NEW TABLE AS new_rows",
        "update": "REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows",
        "delete": "REFERENCING OLD TABLE AS old_rows",
    }
    expected = {
        (table, f"{table}_refuse_marked_{verb}"): (
            f"CREATE TRIGGER {table}_refuse_marked_{verb} AFTER {verb.upper()} ON public.{table} "
            f"{transition} FOR EACH STATEMENT "
            f"EXECUTE FUNCTION {table}_refuse_marked_change()"
        )
        for table in guarded
        for verb, transition in transitions.items()
    }
    assert {key: form for key, form in triggers.items() if key[0] in guarded} == expected
    of_partitions = [
        key for key in triggers if any(key[0].startswith(f"{table}_p_") for table in guarded)
    ]
    assert of_partitions == []


def test_the_descent_puts_back_the_guards_by_row_as_their_migrations_wrote_them(
    empty_engine: Engine,
) -> None:
    # [US-4900] « la règle ne change pas » : at 0075, the triggers by row — of the tables and of a
    # partition — and their functions; the descent from 0076 gives them back as they were.
    upgrade(empty_engine, "0075")
    project = uuid4()
    with empty_engine.begin() as connection:
        connection.execute(insert_project(id=project))
        connection.execute(select(func.create_project_partitions(project)))
    with empty_engine.connect() as connection:
        before = (connection.execute(TRIGGERS).all(), connection.execute(FUNCTIONS).all())
    upgrade(empty_engine, "0076")
    with empty_engine.connect() as connection:
        after = (connection.execute(TRIGGERS).all(), connection.execute(FUNCTIONS).all())
    assert after[0] != before[0]
    assert after[1] != before[1]
    downgrade(empty_engine, "0075")
    with empty_engine.connect() as connection:
        assert (connection.execute(TRIGGERS).all(), connection.execute(FUNCTIONS).all()) == before
