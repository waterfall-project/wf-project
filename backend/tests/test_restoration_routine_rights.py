# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A restoration gives the routines of the schema ``public`` their rights back (#4475).

The dump is restored without its rights (``pg_restore --no-privileges``): a routine is then made
again with the default of PostgreSQL, ``EXECUTE`` to ``PUBLIC``, and ``create_project_partitions``,
which runs as the owner of the tables, could be run by any role that reaches the schema. The
restoration keeps the rights of the routines before the replacement, and gives them back after,
whichever routine: no migration sets them again. Each test makes an installation of its own
(``installations``), backs it up, restores it, then reads the rights of the routines.
"""

from typing import TYPE_CHECKING

import pytest
from installations import Installation, Take, restore
from sqlalchemy import text
from structlog.testing import capture_logs
from support import service_role

from waterfall.platform.database import create_database_engine, engine_url
from waterfall.platform.restoration import begin_keeping, end_keeping

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy import Engine

pytestmark = pytest.mark.story("US-5020")

# Who may execute a routine, ``PUBLIC`` for every role, its default rights when none were set.
RIGHTS = text(
    "SELECT ARRAY(SELECT CASE WHEN acl.grantee = 0 THEN 'PUBLIC' "
    "ELSE pg_get_userbyid(acl.grantee) END || ':' || acl.privilege_type "
    "FROM aclexplode(coalesce(proacl, acldefault('f', proowner))) AS acl ORDER BY 1), "
    "pg_get_userbyid(proowner) FROM pg_proc WHERE oid = CAST(:routine AS regprocedure)"
)
PARTITIONS = "public.create_project_partitions(uuid)"
# Two routines no migration makes, as a migration of tomorrow would: one whose rights are set, one
# left to the default of PostgreSQL.
SET = "public.wf_test_rights_set(integer)"
LEFT = "public.wf_test_rights_left()"
# Two routines of one name, the rights of one set, the other's left; and a name that wants quotes.
OVER_SET = "public.wf_test_over(integer)"
OVER_LEFT = "public.wf_test_over(text)"
QUOTED = 'public."Wf Test ""Quoted"" Rights"(integer)'
# A routine made after the backup: the restored database lacks it, the rights kept name it.
AFTER = "public.wf_test_after_backup()"


def rights(owner: Engine, routine: str) -> tuple[list[str], str]:
    """Give who may execute a routine, and its owner."""
    with owner.connect() as connection:
        granted, held_by = connection.execute(RIGHTS, {"routine": routine}).one()
    return sorted(granted), held_by


def test_after_a_restoration_the_service_alone_executes_the_partitions_of_a_project(
    installation: Installation, take: Take, tmp_path: Path
) -> None:
    # [US-5020] (#4475, BSO-03, DON-06) « après une restauration, `EXECUTE` sur
    # `create_project_partitions` n'appartient qu'au rôle du service, et pas à `PUBLIC` » — as the
    # migration 0020 set it (WF-DAT-0050-A, ``test_migrations``).
    service = service_role(engine_url(installation.owner["waterfall"]))
    owner = create_database_engine(installation.owner["waterfall"])
    before = rights(owner, PARTITIONS)
    restore(installation, take(), tmp_path)
    granted, held_by = rights(owner, PARTITIONS)
    owner.dispose()
    assert granted == sorted([f"{held_by}:EXECUTE", f"{service}:EXECUTE"])
    assert (granted, held_by) == before


def test_after_a_restoration_any_routine_has_the_rights_set_before_it_or_its_default(
    installation: Installation, take: Take, tmp_path: Path
) -> None:
    # [US-5020] (#4475) The rights are read of every routine of ``public``, not named one by one: a
    # routine a migration adds tomorrow has its rights back without anyone thinking of it; one
    # whose rights were never set keeps the default of PostgreSQL.
    service = service_role(engine_url(installation.owner["waterfall"]))
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        connection.execute(
            text(f"CREATE FUNCTION {SET} RETURNS integer LANGUAGE sql AS 'SELECT 1'")
        )
        connection.execute(text(f"REVOKE ALL ON FUNCTION {SET} FROM PUBLIC"))
        connection.execute(text(f'GRANT EXECUTE ON FUNCTION {SET} TO "{service}"'))
        connection.execute(
            text(f"CREATE FUNCTION {LEFT} RETURNS integer LANGUAGE sql AS 'SELECT 1'")
        )
    restore(installation, take(), tmp_path)
    set_rights, held_by = rights(owner, SET)
    left_rights, _ = rights(owner, LEFT)
    owner.dispose()
    assert set_rights == sorted([f"{held_by}:EXECUTE", f"{service}:EXECUTE"])
    assert left_rights == sorted([f"{held_by}:EXECUTE", "PUBLIC:EXECUTE"])


def test_after_a_restoration_overloads_and_quoted_names_have_each_their_own_rights(
    installation: Installation, take: Take, tmp_path: Path
) -> None:
    # [US-5020] (#4475) Two routines of one name — one whose rights are set, one left to the
    # default — are told apart by their arguments; a name that wants quotes is written back as
    # read. (``WITH GRANT OPTION`` is not kept; no routine of the repository has it.)
    service = service_role(engine_url(installation.owner["waterfall"]))
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        for routine in (OVER_SET, OVER_LEFT, QUOTED):
            name, _, argument = routine.partition("(")
            kind = argument.removesuffix(")")
            connection.execute(
                text(f"CREATE FUNCTION {name}(x {kind}) RETURNS integer LANGUAGE sql AS 'SELECT 1'")
            )
        for routine in (OVER_SET, QUOTED):
            connection.execute(text(f"REVOKE ALL ON FUNCTION {routine} FROM PUBLIC"))
            connection.execute(text(f'GRANT EXECUTE ON FUNCTION {routine} TO "{service}"'))
    restore(installation, take(), tmp_path)
    set_rights, held_by = rights(owner, OVER_SET)
    left_rights, _ = rights(owner, OVER_LEFT)
    quoted_rights, _ = rights(owner, QUOTED)
    owner.dispose()
    assert set_rights == sorted([f"{held_by}:EXECUTE", f"{service}:EXECUTE"])
    assert left_rights == sorted([f"{held_by}:EXECUTE", "PUBLIC:EXECUTE"])
    assert quoted_rights == set_rights


def test_a_routine_kept_and_absent_from_the_restored_database_is_skipped(
    installation: Installation, take: Take, tmp_path: Path
) -> None:
    # [US-5020] (#4475) A routine made after the backup is kept with its rights, and the restored
    # database does not hold it: the rights written back skip it, and the restoration succeeds.
    service = service_role(engine_url(installation.owner["waterfall"]))
    backup = take()
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        connection.execute(
            text(f"CREATE FUNCTION {AFTER} RETURNS integer LANGUAGE sql AS 'SELECT 1'")
        )
        connection.execute(text(f"REVOKE ALL ON FUNCTION {AFTER} FROM PUBLIC"))
        connection.execute(text(f'GRANT EXECUTE ON FUNCTION {AFTER} TO "{service}"'))
    with capture_logs() as records:
        restore(installation, backup, tmp_path)
    with owner.connect() as connection:
        absent = connection.scalar(text("SELECT to_regprocedure(:routine)"), {"routine": AFTER})
    owner.dispose()
    assert absent is None
    # Twice: ``SERVICE_GRANTS`` writes two statements a routine (REVOKE and GRANT), each skipped
    # with its warning; the set holds the one routine.
    said = {r["routine"] for r in records if r["event"] == "restoration.routine_absent"}
    assert said == {AFTER}


# The table of the rights kept, as the code before and after the rights of the routines made it.
OLD_GRANTS = "CREATE TABLE restoring.service_grant (statement text)"
NEW_GRANTS = "CREATE TABLE restoring.service_grant (statement text, routine text)"
KEEP = "INSERT INTO restoring.service_grant VALUES (:statement, :routine)"
KEEP_OLD = "INSERT INTO restoring.service_grant VALUES (:statement)"


def test_a_keeping_made_before_the_rights_of_the_routines_is_replayed_without_condition(
    installation: Installation,
) -> None:
    # [US-5020] (#6776) The rights kept by the code before the routines' — a table with the column
    # ``statement`` alone — and taken up by a worker of today: every statement is replayed.
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.connect() as connection:
        begin_keeping(connection)
        connection.execute(text(OLD_GRANTS))
        connection.execute(
            text(KEEP_OLD),
            {"statement": "CREATE TABLE public.wf_replayed (x int)"},
        )
        end_keeping(connection)
        replayed = connection.scalar(text("SELECT to_regclass('public.wf_replayed')"))
        connection.rollback()
    owner.dispose()
    assert replayed is not None


@pytest.mark.parametrize("name", [":wf", "wf%x"])
def test_a_statement_that_names_a_colon_word_or_a_percent_is_replayed_as_written(
    installation: Installation, name: str
) -> None:
    # [US-5020] (#6777) The statements kept are replayed with no parameter read: a routine named
    # ``:wf`` is no bound parameter for ``text``, nor ``wf%x`` a placeholder for the driver.
    routine = f'public."{name}"'
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.connect() as connection:
        connection.exec_driver_sql(
            f"CREATE FUNCTION {routine}(x integer) RETURNS integer LANGUAGE sql AS 'SELECT 1'",
            execution_options={"no_parameters": True},
        )
        begin_keeping(connection)
        connection.execute(text(NEW_GRANTS))
        connection.execute(
            text(KEEP),
            {
                "statement": f"REVOKE ALL ON ROUTINE {routine}(integer) FROM PUBLIC",
                "routine": f"{routine}(integer)",
            },
        )
        end_keeping(connection)
        revoked = connection.execute(
            text("SELECT proacl IS NOT NULL FROM pg_proc WHERE proname = :name"), {"name": name}
        ).scalar()
        connection.rollback()
    owner.dispose()
    assert revoked is True


def test_the_replay_leaves_no_execution_option_on_the_connection_of_the_caller(
    installation: Installation,
) -> None:
    # [US-5020] (#6867) ``no_parameters`` is set for the call alone, not on the caller's connection.
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.connect() as connection:
        begin_keeping(connection)
        connection.execute(text(NEW_GRANTS))
        connection.execute(
            text(KEEP),
            {"statement": "CREATE TABLE public.wf_replayed (x int)", "routine": None},
        )
        end_keeping(connection)
        options = dict(connection.get_execution_options())
        connection.rollback()
    owner.dispose()
    assert "no_parameters" not in options
