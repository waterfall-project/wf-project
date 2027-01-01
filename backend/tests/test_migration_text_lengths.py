# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4470] The lengths of the free texts the database holds: migration 0073 (#4464, #6525).

A correction of the schema, which no requirement states: the tests cite the story. Each column of a
description, a note, a reason and the item of a document of an actual cost holds a check, posed
``NOT VALID`` then validated apart on the rows that exist, the partitions of a project included. A
row that breaks one is neither cut nor mended: the migration names its table and its column before
it poses anything, the version stays at 0072, and it goes through once the text is shortened. That
each refusal is tried with the service, ``test_value_bounds_texts``.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from costs_support import insert_cost_line, write_import
from estimate_support import Bearer, insert_line, write_reference
from installed_reference import install
from migrations_support import install_before_0077, without_branches, without_technical_accounts
from planning_support import insert_task
from project_rows import insert_project, insert_revision, insert_structure, risk_row
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import IntegrityError

from waterfall.core.risks.tables import Risk
from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from sqlalchemy import ColumnClause, Engine
    from sqlalchemy.sql.base import Executable

    from waterfall.platform.database import Database

# Each check of 0073, with its table, its column and its longest text.
CHECKS = {
    "ck_project_description_length": ("project", "description", 10_000),
    "ck_project_state_transition_reason_length": ("project_state_transition", "reason", 1_000),
    "ck_revision_description_length": ("revision", "description", 10_000),
    "ck_task_description_length": ("task", "description", 10_000),
    "ck_risk_description_length": ("risk", "description", 10_000),
    "ck_risk_mitigation_notes_length": ("risk", "mitigation_notes", 10_000),
    "ck_estimate_line_remaining_reason_length": ("estimate_line", "remaining_reason", 1_000),
    "ck_cost_line_document_item_length": ("cost_line", "document_item", 200),
    "ck_cost_line_excluded_reason_length": ("cost_line", "excluded_reason", 1_000),
}
CONSTRAINTS = text(
    "SELECT conrelid::regclass::text, conname, convalidated FROM pg_constraint "
    "WHERE conname = ANY(:names)"
)


# The transitions of state, which the database never changes, take a row of their own.
TRANSITION = text(
    "INSERT INTO project_state_transition (id, project_id, to_state, occurred_at, reason) "
    "SELECT gen_random_uuid(), id, 'pricing', now(), repeat('é', :size) FROM project"
)


def write(table: str, column: str, size: int | None) -> Executable:
    """Give the statement that writes a text of ``size`` characters, or none, to a column."""
    if table == "project_state_transition":
        return TRANSITION.bindparams(size=0 if size is None else size)
    columns: list[ColumnClause[Any]] = [sa.column(column), sa.column("is_in_tracked_scope")]
    value = None if size is None else func.repeat("é", size)
    values: dict[str, object] = {column: value}
    if column == "excluded_reason":
        values["is_in_tracked_scope"] = False
    return update(sa.table(table, *columns)).values(values)


def shorten(table: str, column: str, longest: int) -> Executable:
    """Give the statement that brings the texts of a column back to their bound."""
    if table == "project_state_transition":
        return text(
            "DELETE FROM project_state_transition WHERE char_length(reason) > :longest"
        ).bindparams(longest=longest)
    return write(table, column, longest)


def seed(engine: Engine) -> UUID:
    """Write a project, a revision, a task, a line, a risk and a line of cost; give the project."""
    project, revision, structure = uuid4(), uuid4(), uuid4()
    with engine.begin() as connection:
        reference = write_reference(connection, ranked=False)
        connection.execute(insert_project(id=project))
        connection.execute(select(func.create_project_partitions(project)))
        connection.execute(insert_revision(project, id=revision))
        connection.execute(insert_structure(project, revision, id=structure))
        task = insert_task(connection, project, revision, structure)
        insert_line(connection, Bearer(project, revision, structure, task), reference)
        connection.execute(insert(Risk).values(**risk_row(project)))
        insert_cost_line(connection, write_import(connection, project))
    return project


def at_0072(engine: Engine) -> None:
    """Bring a database to 0072 and write what the migration reads."""
    upgrade(engine, "0072")
    install_before_0077(engine)
    seed(engine)


def posed(engine: Engine) -> dict[tuple[str, str], bool]:
    """Give the checks of 0073 the tables hold, each with whether it is validated."""
    with engine.connect() as connection:
        rows = connection.execute(CONSTRAINTS, {"names": list(CHECKS)}).all()
    return {(table, name): validated for table, name, validated in rows}


def version(engine: Engine) -> str:
    """Read the version the database is at."""
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


@pytest.mark.story("US-4470")
def test_the_checks_are_validated_on_the_rows_that_exist_at_the_bound_and_the_descent_drops_them(
    empty_engine: Engine,
) -> None:
    # [US-4470] BRC-08, CTB-05: texts of the longest length the contract says — counted in
    # characters, not in bytes — are kept by the migration, which validates every check, on the
    # tables and on each partition of the project; the descent drops them and the version goes back.
    at_0072(empty_engine)
    with empty_engine.begin() as connection:
        for table, column, longest in CHECKS.values():
            connection.execute(write(table, column, longest))
    upgrade(empty_engine, "0073")
    found = posed(empty_engine)
    assert {(table, name) for table, name in found if "_p_" not in table} == {
        (table, name) for name, (table, _, _) in CHECKS.items()
    }
    assert any(table.startswith("estimate_line_p_") for table, _ in found)
    assert any(table.startswith("task_p_") for table, _ in found)
    assert all(found.values())
    assert version(empty_engine) == "0073"
    downgrade(empty_engine, "0072")
    assert posed(empty_engine) == {}
    assert version(empty_engine) == "0072"
    with empty_engine.begin() as connection:
        for table, column, longest in CHECKS.values():
            connection.execute(write(table, column, longest + 1))


@pytest.mark.story("US-4470")
@pytest.mark.parametrize(("name", "check"), list(CHECKS.items()))
def test_a_text_beyond_its_bound_stops_the_migration_which_names_its_table_and_goes_on_once_mended(
    empty_engine: Engine, name: str, check: tuple[str, str, int]
) -> None:
    # [US-4470] #6525: the migration neither cuts nor mends a text: it names the table and the
    # column, tells the operator to shorten the row and run it again; the version stays at 0072 and
    # nothing is posed; shortened, it goes through.
    table, column, longest = check
    at_0072(empty_engine)
    with empty_engine.begin() as connection:
        connection.execute(write(table, column, longest + 1))
    with pytest.raises(RuntimeError) as stopped:
        upgrade(empty_engine, "0073")
    message = str(stopped.value)
    assert f"of {table} have a {column} of more than {longest} characters" in message
    assert "shorten" in message
    assert "run it again" in message
    assert version(empty_engine) == "0072"
    assert posed(empty_engine) == {}
    with empty_engine.begin() as connection:
        connection.execute(shorten(table, column, longest))
    upgrade(empty_engine, "0073")
    assert version(empty_engine) == "0073"
    assert all(posed(empty_engine).values())
    assert name in {name for _, name in posed(empty_engine)}


@pytest.mark.story("US-4470")
@pytest.mark.parametrize(("name", "check"), list(CHECKS.items()))
def test_the_database_refuses_a_text_beyond_its_bound_and_keeps_one_at_it_or_null(
    empty_engine: Engine, name: str, check: tuple[str, str, int]
) -> None:
    # [US-4470] CTB-05, BRC-08: a write around the service is refused by the check the migration
    # posed, which names itself; the text at its bound, a null one and an empty one are kept.
    table, column, longest = check
    upgrade(empty_engine)
    install(empty_engine)
    seed(empty_engine)
    with empty_engine.begin() as connection:
        connection.execute(write(table, column, longest))
        connection.execute(write(table, column, None))
        connection.execute(write(table, column, 0))
    with pytest.raises(IntegrityError, match=name), empty_engine.begin() as connection:
        connection.execute(write(table, column, longest + 1))


@pytest.mark.story("US-4470")
@pytest.mark.heavy
def test_the_migration_goes_through_on_a_database_the_witness_is_loaded_on(
    witness_loaded: Database, owner: Engine
) -> None:
    # [US-4470] the witness — twelve projects, their risks, their lines of cost, their
    # descriptions —, loaded by its command, holds every check: they are dropped, then posed and
    # validated on its rows again.
    without_branches(owner)
    without_technical_accounts(owner)
    downgrade(owner, "0072")
    assert posed(owner) == {}
    upgrade(owner)
    assert len(posed(owner)) >= len(CHECKS)
    assert all(posed(owner).values())
    del witness_loaded
