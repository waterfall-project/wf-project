# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4570] The simple invariants the database holds: migrations 0070 and 0071 (#4469).

A correction of the schema, which no requirement states: the tests cite the story. Each constraint
is posed ``NOT VALID``, then validated apart, on the rows that exist, the partitions of a project
included; a row that breaks one stops the migration, which runs again once it is gone; the descent
drops them; and the witness, loaded, holds them all. That each refuses the row that breaks it is
tried in the tests of the constraints of its table. The role of the service updates the bound of
the avatars alone in the row of the installation, which is all the bootstrap and the loading of
the witness write there; the descent gives it back the whole row (DON-14).
"""

import re
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from estimate_support import rate_row, write_reference
from installed_reference import install
from migrations_support import partition_parts, without_branches, without_technical_accounts
from planning_support import node_row
from project_rows import AT, insert_project, insert_revision, insert_structure
from psycopg.errors import InsufficientPrivilege
from sqlalchemy import delete, event, func, insert, select, text, update
from sqlalchemy.exc import IntegrityError, ProgrammingError
from support import WITNESS, raw_account, service_role

from waterfall.core.estimate.tables import RevisionRate
from waterfall.core.history.tables import PastePlan
from waterfall.core.planning.tables import Node
from waterfall.core.revisions.tables import CostStructure
from waterfall.core.users.tables import UserAccount
from waterfall.migrations.runner import downgrade, upgrade
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.installation import THE_ROW, Installation, set_avatar_max_bytes
from waterfall.witness import installation
from waterfall.witness.description import Witness

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy import Engine
    from sqlalchemy.engine import Connection
    from sqlalchemy.orm import Session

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


# The columns of the row of the installation the role of the service may not update.
NOT_UPDATED = sorted(
    column.name for column in Installation.__table__.columns if column.name != "avatar_max_bytes"
)
# The rights on the installation, the row's and each column's, as the catalogue keeps them.
RIGHTS = text(
    "SELECT attname, attacl::text, relacl::text FROM pg_attribute "
    "JOIN pg_class ON pg_class.oid = attrelid "
    "WHERE attrelid = 'installation'::regclass AND attnum > 0 AND NOT attisdropped"
)
# The columns of the installation a role may update, by the row or by the column.
UPDATED_BY = text(
    "SELECT attname FROM pg_attribute WHERE attrelid = 'installation'::regclass AND attnum > 0 "
    "AND NOT attisdropped AND has_column_privilege(:role, attrelid, attnum, 'UPDATE')"
)


def installation_rights(engine: Engine) -> list[tuple[Any, ...]]:
    """Give the rights the catalogue keeps on the row of the installation and on each column."""
    with engine.connect() as connection:
        return sorted(tuple(row) for row in connection.execute(RIGHTS))


def updated_by_the_service(engine: Engine) -> tuple[bool, set[str]]:
    """Tell whether the service updates the whole row of the installation, and which columns."""
    role = service_role(engine.url)
    with engine.connect() as connection:
        whole = connection.execute(
            text("SELECT has_table_privilege(:role, 'installation', 'UPDATE')"), {"role": role}
        ).scalar_one()
        return whole, set(connection.scalars(UPDATED_BY, {"role": role}))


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


def a_key_twice_tells(connection: Connection, project: UUID, created: UUID) -> None:
    """Check that a key added twice to a partition counts twice, though both read alike."""
    with connection.begin_nested() as doubled:
        key = "ALTER TABLE node_p_{} ADD UNIQUE (project_id, id, kind)"
        connection.execute(text(key.format(project.hex)))
        connection.execute(text(key.format(created.hex)))
        once = partition_parts(connection, created)
        assert partition_parts(connection, project) == once
        connection.execute(text(key.format(created.hex)))
        # The constraint and its index, which differ from the first by their made up names alone.
        assert len(partition_parts(connection, created)) == len(once) + 2
        doubled.rollback()


@pytest.mark.story("US-4570")
def test_the_constraints_are_validated_on_the_rows_that_exist_and_the_descent_drops_them(
    empty_engine: Engine,
) -> None:
    # [US-4570] the rows that exist hold the constraints, which are posed then validated, on the
    # tables and on each partition of a project of before, alike those of a project of after; a
    # plan of a structure gone is deleted first (0070), a plan follows its structure (CASCADE).
    upgrade(empty_engine, "0069")
    rights_before = installation_rights(empty_engine)
    columns = {column.name for column in Installation.__table__.columns}
    assert updated_by_the_service(empty_engine) == (True, columns)
    project, revision, structure, amendment, author = (uuid4() for _ in range(5))
    # The twin of ``project``, its last figure apart: the names PostgreSQL makes up from those of
    # their partitions, cut at 63 bytes, clash and are numbered, as two random ones do at times.
    created = UUID(int=project.int ^ 1)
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
        category = write_reference(connection, ranked=False).category
        connection.execute(insert(RevisionRate).values(**rate_row(project, revision, category)))
        node = UUID(str(task["id"]))
        kept = plan(connection, project, (revision, structure, node, author))
        following = plan(connection, project, (revision, amendment, node, author))
        plan(connection, project, (revision, uuid4(), node, author))
        # A plan whose structure lives in another project is gone too.
        other, other_revision, other_structure = uuid4(), uuid4(), uuid4()
        connection.execute(insert_project(id=other))
        connection.execute(select(func.create_project_partitions(other)))
        connection.execute(insert_revision(other, id=other_revision))
        connection.execute(insert_structure(other, other_revision, id=other_structure))
        plan(connection, project, (revision, other_structure, node, author))
    # Up to 0076: 0077 takes up no differential, which this one is (EP-45, US-4880/L1).
    upgrade(empty_engine, "0076")
    assert plans(empty_engine) == {kept, following}
    # The service updates the bound of the avatars alone (DON-14).
    assert updated_by_the_service(empty_engine) == (False, {"avatar_max_bytes"})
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
        a_key_twice_tells(connection, project, created)
        connection.execute(delete(CostStructure).where(CostStructure.id == amendment))
    assert plans(empty_engine) == {kept}
    downgrade(empty_engine, "0069")
    assert constraints(empty_engine) == {}
    # The descent gives back the rights on the installation as they were, to the letter.
    assert installation_rights(empty_engine) == rights_before
    with empty_engine.begin() as connection:
        connection.execute(insert(RevisionRate).values(**rate_row(project, revision, uuid4())))


@pytest.mark.story("US-4570")
def test_a_row_that_breaks_a_constraint_stops_the_migration_which_runs_again_once_it_is_gone(
    empty_engine: Engine,
) -> None:
    # [US-4570] the validation names the constraint broken, the version stays before 0071, the
    # service still updating the whole row of the installation; the constraint posed not valid by
    # the run stopped is posed again by the next, which goes through.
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
    assert updated_by_the_service(empty_engine)[0] is True
    with empty_engine.begin() as connection:
        connection.execute(delete(Node).where(Node.id == node_id))
    upgrade(empty_engine)
    assert all(constraints(empty_engine).values())
    assert invalid(empty_engine) == 0


@pytest.mark.story("US-4570")
@pytest.mark.heavy
def test_the_migrations_go_through_on_a_database_the_witness_is_loaded_on(
    witness_loaded: Database, owner: Engine
) -> None:
    # [US-4570] the witness — twelve projects, their partitions, marked revisions, rates, lines —,
    # loaded by its command as the service, which updates the bound of the avatars alone, holds
    # every constraint: they are dropped, then posed and validated on its rows again. Loaded in the
    # test, not copied from the template: the role of the service a copy is named after does not
    # exist (``witness_template``), and the migration grants it its right on the installation.
    without_branches(owner)
    without_technical_accounts(owner)
    downgrade(owner, "0069")
    assert constraints(owner) == {}
    assert updated_by_the_service(owner)[0] is True
    upgrade(owner)
    found = constraints(owner)
    assert len(found) > len(POSED)
    assert all(found.values())
    assert invalid(owner) == 0
    assert updated_by_the_service(owner) == (False, {"avatar_max_bytes"})
    del witness_loaded


def statements_of(database: Database, write: Callable[[Session], object]) -> list[str]:
    """Run ``write`` in a transaction of the service; give the statements it sent."""
    sent: list[str] = []

    def kept(*arguments: Any) -> None:
        sent.append(str(arguments[2]))

    event.listen(database.engine, "before_cursor_execute", kept)
    try:
        with database.transaction() as session:
            write(session)
    finally:
        event.remove(database.engine, "before_cursor_execute", kept)
    return sent


def row_of_the_installation(owner: Engine) -> dict[str, Any]:
    """Read the row of the installation, as the owner."""
    with owner.connect() as connection:
        found = connection.execute(select(Installation.__table__).where(Installation.id == THE_ROW))
        return dict(found.mappings().one())


def bound_as_the_bootstrap(session: Session) -> object:
    """Write the bound of the avatars as each run of the bootstrap does, from its settings."""
    return set_avatar_max_bytes(session, 1024**2)


def bound_as_the_witness(session: Session) -> object:
    """Write the bound of the avatars as the loading of the witness does."""
    return installation.load(session, Witness(WITNESS, Act(None, utc_now())))


@pytest.mark.story("US-4570")
@pytest.mark.parametrize("write", [bound_as_the_bootstrap, bound_as_the_witness])
def test_the_bootstrap_and_the_witness_write_the_bound_of_the_avatars_alone_as_the_service(
    database: Database, owner: Engine, write: Callable[[Session], object]
) -> None:
    # [US-4570] the bound is written by ``set_avatar_max_bytes``, which the bootstrap runs at each
    # run (as the owner) and the loading of the witness (as the service): under the service's
    # right on that column alone, it locks the row, then updates the bound and nothing else.
    install(owner)
    before = row_of_the_installation(owner)
    sent = statements_of(database, write)
    after = row_of_the_installation(owner)
    assert after["avatar_max_bytes"] != before["avatar_max_bytes"]
    assert {**after, "avatar_max_bytes": before["avatar_max_bytes"]} == before
    assert any("FOR UPDATE" in statement for statement in sent)
    updates = [statement for statement in sent if statement.startswith("UPDATE installation")]
    assert [re.findall(r"(\w+)=%", statement.split(" WHERE ")[0]) for statement in updates] == [
        ["avatar_max_bytes"]
    ]


@pytest.mark.story("US-4570")
@pytest.mark.parametrize("column", NOT_UPDATED)
def test_the_service_may_update_no_other_column_of_the_installation(
    database: Database, owner: Engine, column: str
) -> None:
    # [US-4570] DON-14: the right to update the row of the installation was withdrawn from the
    # role of the service but for the bound of the avatars.
    install(owner)
    # The column set to itself: the value matters not, the right does.
    itself = {column: Installation.__table__.c[column]}
    with pytest.raises(ProgrammingError) as refused, database.engine.begin() as connection:
        connection.execute(update(Installation).values(itself))
    assert isinstance(refused.value.orig, InsufficientPrivilege), refused.value
    with database.engine.begin() as connection:
        updated = connection.execute(text("UPDATE installation SET avatar_max_bytes = 1024"))
        assert updated.rowcount == 1
