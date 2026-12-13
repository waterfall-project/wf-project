# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4570] The simple invariants the database holds: migrations 0070 and 0071 (#4469).

A correction of the schema, which no requirement states: the tests cite the story. Each constraint
is posed ``NOT VALID``, then validated apart, on the rows that exist, the partitions of a project
included; a row that breaks one stops the migration, which runs again once it is gone; the descent
drops them; and the witness, loaded, holds them all. That each refuses the row that breaks it is
tried in the tests of the constraints of its table.
"""

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from estimate_support import rate_row, write_reference
from migrations_support import partition_parts
from planning_support import node_row
from project_rows import AT, insert_project, insert_revision, insert_structure
from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.exc import IntegrityError
from support import raw_account

from waterfall.core.estimate.tables import RevisionRate
from waterfall.core.history.tables import PastePlan
from waterfall.core.planning.tables import Node
from waterfall.core.revisions.tables import CostStructure
from waterfall.core.users.tables import UserAccount
from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from sqlalchemy import Engine
    from sqlalchemy.engine import Connection

    from waterfall.platform.database import Database

# Each constraint of 0071, with its table.
POSED = {
    "ck_node_parent_not_self": "node",
    "ck_revision_reference_when_marked": "revision",
    "ck_revision_inflation_rate_between_zero_and_one": "revision",
    "ck_revision_win_probability_between_zero_and_one": "revision",
    "ck_import_report_period_ordered": "import_report",
    "fk_revision_rate_cost_category_id_cost_category": "revision_rate",
    "fk_paste_plan_project_id_cost_structure": "paste_plan",
}
# The constraints of the tables, each with whether it is validated: those of the partitions too.
CONSTRAINTS = text(
    "SELECT conrelid::regclass::text, conname, convalidated FROM pg_constraint "
    "WHERE conname = ANY(:names)"
)


def constraints(engine: Engine) -> dict[tuple[str, str], bool]:
    """Give the constraints of 0071 the tables hold, each with whether it is validated."""
    with engine.connect() as connection:
        rows = connection.execute(CONSTRAINTS, {"names": list(POSED)}).all()
    return {(table, name): validated for table, name, validated in rows}


def invalid(engine: Engine) -> int:
    """Count the constraints of the database that are not validated, of any table."""
    with engine.connect() as connection:
        return connection.execute(
            text("SELECT count(*) FROM pg_constraint WHERE NOT convalidated")
        ).scalar_one()


def plan(connection: Connection, project_id: UUID, ids: tuple[UUID, UUID, UUID, UUID]) -> UUID:
    """Write a plan of a paste: ``ids`` its revision, its structure, its node and its author."""
    revision_id, structure_id, node_id, author = ids
    plan_id = uuid4()
    connection.execute(
        insert(PastePlan).values(
            id=plan_id,
            project_id=project_id,
            revision_id=revision_id,
            structure_id=structure_id,
            user_account_id=author,
            target_node_id=node_id,
            target_column="label",
            rows=[["Conception"]],
            structure_lock_version=1,
            created_at=AT,
            expires_at=AT,
        )
    )
    return plan_id


def plans(engine: Engine) -> set[UUID]:
    """Give the plans of a paste the database keeps."""
    with engine.connect() as connection:
        return set(connection.scalars(select(PastePlan.id)))


@pytest.mark.story("US-4570")
def test_the_constraints_are_validated_on_the_rows_that_exist_and_the_descent_drops_them(
    empty_engine: Engine,
) -> None:
    # [US-4570] the rows that exist hold the constraints, which are posed then validated, on the
    # tables and on each partition of a project of before, alike those of a project of after; a
    # plan of a structure gone is deleted first (0070), a plan follows its structure (CASCADE).
    upgrade(empty_engine, "0069")
    project, created, revision, structure, amendment, author = (uuid4() for _ in range(6))
    with empty_engine.begin() as connection:
        connection.execute(insert_project(id=project))
        connection.execute(select(func.create_project_partitions(project)))
        connection.execute(insert(UserAccount).values(**raw_account(id=author)))
        connection.execute(insert_revision(project, id=revision))
        connection.execute(insert_structure(project, revision, id=structure))
        connection.execute(
            insert_structure(project, revision, id=amendment, kind="amendment", main_lock_version=1)
        )
        task = node_row(project, revision, structure)
        connection.execute(insert(Node).values(**task))
        line = node_row(project, revision, structure, kind="estimate_line", parent_id=task["id"])
        connection.execute(insert(Node).values(**line))
        category = write_reference(connection).category
        connection.execute(insert(RevisionRate).values(**rate_row(project, revision, category)))
        node = UUID(str(task["id"]))
        kept = plan(connection, project, (revision, structure, node, author))
        following = plan(connection, project, (revision, amendment, node, author))
        plan(connection, project, (revision, uuid4(), node, author))
    upgrade(empty_engine)
    assert plans(empty_engine) == {kept, following}
    found = constraints(empty_engine)
    assert {(table, name) for (table, name) in found if table in POSED.values()} == {
        (table, name) for name, table in POSED.items()
    }
    # The partitions of the project hold the constraints of their table, validated too.
    assert any(table.startswith("node_p_") for table, _ in found)
    assert all(found.values())
    assert invalid(empty_engine) == 0
    with empty_engine.begin() as connection:
        connection.execute(insert_project(id=created))
        connection.execute(select(func.create_project_partitions(created)))
        assert partition_parts(connection, project) == partition_parts(connection, created)
        connection.execute(delete(CostStructure).where(CostStructure.id == amendment))
    assert plans(empty_engine) == {kept}
    downgrade(empty_engine, "0069")
    assert constraints(empty_engine) == {}
    with empty_engine.begin() as connection:
        connection.execute(insert(RevisionRate).values(**rate_row(project, revision, uuid4())))


@pytest.mark.story("US-4570")
def test_a_row_that_breaks_a_constraint_stops_the_migration_which_runs_again_once_it_is_gone(
    empty_engine: Engine,
) -> None:
    # [US-4570] the validation names the constraint broken, the version stays before 0071; the
    # constraint posed not valid by the run stopped is posed again by the next, which goes through.
    upgrade(empty_engine, "0070")
    project, revision, structure = uuid4(), uuid4(), uuid4()
    with empty_engine.begin() as connection:
        connection.execute(insert_project(id=project))
        connection.execute(select(func.create_project_partitions(project)))
        connection.execute(insert_revision(project, id=revision))
        connection.execute(insert_structure(project, revision, id=structure))
        node_id = uuid4()
        connection.execute(
            insert(Node).values(
                **node_row(project, revision, structure, id=node_id, parent_id=node_id)
            )
        )
    with pytest.raises(IntegrityError, match="ck_node_parent_not_self"):
        upgrade(empty_engine)
    with empty_engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version"))
        assert version.scalar_one() == "0070"
    assert constraints(empty_engine)[("node", "ck_node_parent_not_self")] is False
    with empty_engine.begin() as connection:
        connection.execute(delete(Node).where(Node.id == node_id))
    upgrade(empty_engine)
    assert all(constraints(empty_engine).values())
    assert invalid(empty_engine) == 0


@pytest.mark.story("US-4570")
def test_the_migrations_go_through_on_a_database_the_witness_is_loaded_on(
    witness: Database, owner: Engine
) -> None:
    # [US-4570] the witness — twelve projects, their partitions, marked revisions, rates, lines —
    # holds every constraint: they are dropped, then posed and validated on its rows again.
    downgrade(owner, "0069")
    assert constraints(owner) == {}
    upgrade(owner)
    found = constraints(owner)
    assert len(found) > len(POSED)
    assert all(found.values())
    assert invalid(owner) == 0
    del witness
