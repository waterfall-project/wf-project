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
from support import service_role

from waterfall.platform.database import create_database_engine, engine_url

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
