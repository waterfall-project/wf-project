# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4470] The numeric bounds the database holds: migration 0072 (#4464).

A correction of the schema, which no requirement states: the tests cite the story. The checks of
the bounds of the matrix of risks and of the payment delay are posed ``NOT VALID``, then validated
apart on the rows that exist, the partitions of a project included; the headcount of a role and of
its image become ``numeric(12, 2)``; a row that breaks a check stops the validation, and a headcount
the column would round stops the change of type, neither being mended by the migration; the descent
gives the columns their type back and drops the checks, and the witness, loaded, holds them all.
That each refuses the row that breaks it is tried with the service, ``test_value_bounds_*``.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import pytest
from estimate_support import Bearer, insert_line, role_image_row, write_reference
from migrations_support import install_before_0077, without_branches, without_technical_accounts
from planning_support import node_row
from project_rows import insert_project, insert_revision, insert_structure
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import IntegrityError

from waterfall.core.estimate.tables import RevisionRole
from waterfall.core.planning.tables import Node
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from sqlalchemy import Engine, Numeric

    from waterfall.platform.database import Database

# Each check of 0072, with its table.
POSED = {
    "ck_reference_setting_probability_bounds_open": "reference_setting",
    "ck_reference_setting_severity_bounds_positive": "reference_setting",
    "ck_estimate_line_payment_delay_days_at_most": "estimate_line",
}
CONSTRAINTS = text(
    "SELECT conrelid::regclass::text, conname, convalidated FROM pg_constraint "
    "WHERE conname = ANY(:names)"
)
# What a column of a headcount is: its type, its precision and its scale.
HEADCOUNT = text(
    "SELECT data_type, numeric_precision, numeric_scale FROM information_schema.columns "
    "WHERE table_name = :table AND column_name = 'headcount'"
)
KEPT = ("numeric", 12, 2)
UNBOUNDED = ("numeric", None, None)


def constraints(engine: Engine) -> dict[tuple[str, str], bool]:
    """Give the checks of 0072 the tables hold, each with whether it is validated."""
    with engine.connect() as connection:
        rows = connection.execute(CONSTRAINTS, {"names": list(POSED)}).all()
    return {(table, name): validated for table, name, validated in rows}


def headcount_type(engine: Engine, table: str) -> tuple[object, ...]:
    """Give the type of the column of the headcount of a table of the database."""
    with engine.connect() as connection:
        return tuple(connection.execute(HEADCOUNT, {"table": table}).one())


def invalid(engine: Engine) -> int:
    """Count the constraints of the database that are not validated, of any table."""
    with engine.connect() as connection:
        return connection.execute(
            text("SELECT count(*) FROM pg_constraint WHERE NOT convalidated")
        ).scalar_one()


def version(engine: Engine) -> str:
    """Read the version the database is at."""
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def line_under_a_task(engine: Engine, delay: int = 0) -> tuple[UUID, UUID]:
    """Write a project, a role, an image of it and a line of the delay given; give them."""
    project, revision, structure = uuid4(), uuid4(), uuid4()
    with engine.begin() as connection:
        reference = write_reference(connection, ranked=False)
        connection.execute(insert_project(id=project))
        connection.execute(select(func.create_project_partitions(project)))
        connection.execute(insert_revision(project, id=revision))
        connection.execute(insert_structure(project, revision, id=structure))
        task = node_row(project, revision, structure)
        connection.execute(insert(Node).values(**task))
        task_id = task["id"]
        assert isinstance(task_id, UUID)
        line = insert_line(connection, Bearer(project, revision, structure, task_id), reference)
        connection.execute(
            text("UPDATE estimate_line SET payment_delay_days = :delay WHERE node_id = :node"),
            {"delay": delay, "node": line},
        )
        connection.execute(
            insert(RevisionRole).values(**role_image_row(project, revision, reference))
        )
    return reference.role, line


@pytest.mark.story("US-4470")
def test_the_two_headcount_columns_of_the_tables_have_the_type_the_migration_gives_them() -> None:
    # [US-4470] the precision lives in two modules of the core, which do not read each other: the
    # two columns of the metadata agree between them, and with the type of 0072, the one the real
    # columns of the database hold at the head (the test below).
    kept: dict[str, tuple[int | None, int | None]] = {}
    for model in (ResourceRole, RevisionRole):
        column_type = cast("Numeric[Decimal]", model.__table__.c.headcount.type)
        kept[str(model.__tablename__)] = (column_type.precision, column_type.scale)
    assert kept == {"resource_role": KEPT[1:], "revision_role": KEPT[1:]}


@pytest.mark.story("US-4470")
def test_the_checks_are_validated_on_the_rows_that_exist_and_the_headcounts_keep_two_decimals(
    empty_engine: Engine,
) -> None:
    # [US-4470] the rows that exist hold the checks, posed then validated, on the tables and on
    # each partition of the project; the headcount of the role and of its image, a half and two,
    # are kept as they are by the change of type; the descent gives the type back and drops them.
    upgrade(empty_engine, "0071")
    install_before_0077(empty_engine)
    role, line = line_under_a_task(empty_engine, delay=3650)
    assert headcount_type(empty_engine, "resource_role") == UNBOUNDED
    with empty_engine.begin() as connection:
        connection.execute(
            update(ResourceRole).where(ResourceRole.id == role).values(headcount=Decimal("0.5"))
        )
    upgrade(empty_engine)
    found = constraints(empty_engine)
    assert {(table, name) for (table, name) in found if "_p_" not in table} == {
        (table, name) for name, table in POSED.items()
    }
    # The partitions of the project hold the check of their table, validated too.
    assert any(table.startswith("estimate_line_p_") for table, _ in found)
    assert all(found.values())
    assert invalid(empty_engine) == 0
    assert headcount_type(empty_engine, "resource_role") == KEPT
    assert headcount_type(empty_engine, "revision_role") == KEPT
    with empty_engine.connect() as connection:
        kept = connection.execute(select(ResourceRole.headcount).where(ResourceRole.id == role))
        assert kept.scalar_one() == Decimal("0.50")
        assert connection.execute(select(RevisionRole.headcount)).scalar_one() == Decimal("2.00")
        delay = text("SELECT payment_delay_days FROM estimate_line WHERE node_id = :node")
        assert connection.execute(delay, {"node": line}).scalar_one() == 3650
    downgrade(empty_engine, "0071")
    assert constraints(empty_engine) == {}
    assert version(empty_engine) == "0071"
    assert headcount_type(empty_engine, "resource_role") == UNBOUNDED
    assert headcount_type(empty_engine, "revision_role") == UNBOUNDED
    with empty_engine.begin() as connection:
        connection.execute(
            update(ResourceRole).where(ResourceRole.id == role).values(headcount=Decimal("0.125"))
        )
        connection.execute(text("UPDATE estimate_line SET payment_delay_days = 4000"))
        connection.execute(text("UPDATE reference_setting SET probability_bound_1 = 0"))


@pytest.mark.story("US-4470")
@pytest.mark.parametrize("headcount", ["0.125", "10000000000"])
def test_a_headcount_the_column_would_change_stops_the_migration_which_goes_on_once_it_is_mended(
    empty_engine: Engine, headcount: str
) -> None:
    # [US-4470] 0.125 would be kept as 0.13, and ten billion does not fit: the migration does not
    # choose the figure kept, it names the table and the version stays at 0071; mended, it goes on.
    upgrade(empty_engine, "0071")
    install_before_0077(empty_engine)
    role, _ = line_under_a_task(empty_engine)
    with empty_engine.begin() as connection:
        connection.execute(
            update(ResourceRole).where(ResourceRole.id == role).values(headcount=Decimal(headcount))
        )
    with pytest.raises(RuntimeError, match=r"1 headcount\(s\) of resource_role"):
        upgrade(empty_engine)
    assert version(empty_engine) == "0071"
    assert headcount_type(empty_engine, "resource_role") == UNBOUNDED
    with empty_engine.begin() as connection:
        connection.execute(
            update(ResourceRole).where(ResourceRole.id == role).values(headcount=Decimal("1.25"))
        )
    upgrade(empty_engine, "0072")
    assert version(empty_engine) == "0072"
    assert headcount_type(empty_engine, "resource_role") == KEPT
    assert invalid(empty_engine) == 0


@pytest.mark.story("US-4470")
@pytest.mark.parametrize(
    ("write", "name"),
    [
        (
            "UPDATE reference_setting SET probability_bound_1 = 0",
            "ck_reference_setting_probability_bounds_open",
        ),
        (
            "UPDATE reference_setting SET probability_bound_3 = 1",
            "ck_reference_setting_probability_bounds_open",
        ),
        (
            "UPDATE reference_setting SET severity_bound_1 = -1",
            "ck_reference_setting_severity_bounds_positive",
        ),
        (
            "UPDATE estimate_line SET payment_delay_days = 3651",
            "ck_estimate_line_payment_delay_days_at_most",
        ),
    ],
)
def test_a_row_that_breaks_a_check_stops_the_migration_which_runs_again_once_it_is_mended(
    empty_engine: Engine, write: str, name: str
) -> None:
    # [US-4470] the validation names the check broken, the version stays at 0071, the check posed
    # not valid by the run stopped is posed again by the next, which goes through.
    upgrade(empty_engine, "0071")
    install_before_0077(empty_engine)
    line_under_a_task(empty_engine)
    with empty_engine.begin() as connection:
        connection.execute(text(write))
    with pytest.raises(IntegrityError, match=name):
        upgrade(empty_engine)
    assert version(empty_engine) == "0071"
    assert constraints(empty_engine)[(POSED[name], name)] is False
    with empty_engine.begin() as connection:
        connection.execute(text("UPDATE estimate_line SET payment_delay_days = 30"))
        connection.execute(
            text(
                "UPDATE reference_setting SET probability_bound_1 = 0.25, "
                "probability_bound_3 = 0.75, severity_bound_1 = 0.01"
            )
        )
    upgrade(empty_engine, "0072")
    assert version(empty_engine) == "0072"
    assert all(constraints(empty_engine).values())
    assert invalid(empty_engine) == 0


@pytest.mark.story("US-4470")
@pytest.mark.heavy
def test_the_migration_goes_through_on_a_database_the_witness_is_loaded_on(
    witness_loaded: Database, owner: Engine
) -> None:
    # [US-4470] the witness — twelve projects, their roles, their lines, the matrix of risks —,
    # loaded by its command, holds every check and its headcounts fit the type: the checks are
    # dropped, the type given back, then posed and validated, changed, on its rows again.
    without_branches(owner)
    without_technical_accounts(owner)
    downgrade(owner, "0071")
    assert constraints(owner) == {}
    assert headcount_type(owner, "revision_role") == UNBOUNDED
    upgrade(owner)
    assert all(constraints(owner).values())
    assert len(constraints(owner)) >= len(POSED)
    assert invalid(owner) == 0
    assert headcount_type(owner, "resource_role") == KEPT
    assert headcount_type(owner, "revision_role") == KEPT
    del witness_loaded
