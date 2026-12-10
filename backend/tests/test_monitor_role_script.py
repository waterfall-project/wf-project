# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The role of the exporter of PostgreSQL reads the statistics of the server, no data (US-4410).

The script the platform runs at each start (``deploy/compose/monitor-database-role.sql``), and the
hook of the chart before each upgrade, makes ``waterfall_monitor``, a member of ``pg_monitor``, by
which ``postgres_exporter`` signs in. Here it runs by ``psql``, as the administrator does, on the
server of the tests, the role renamed for the run, then the role signs in to a database migrated,
as Waterfall's is: it reads the statistics, and no table of a project.
"""

import os
import re
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
import sqlalchemy
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from test_migrations_as_owner import PSQL, require_psql

from waterfall.platform.database import create_database_engine, engine_url

if TYPE_CHECKING:
    from collections.abc import Iterator

pytestmark = pytest.mark.story("US-4410")

SCRIPT = Path(__file__).parents[2] / "deploy" / "compose" / "monitor-database-role.sql"
NAME = re.compile(r"\bwaterfall_monitor\b")
PASSWORD = "monitor" + uuid4().hex


class Monitor:
    """The role of the exporter, renamed for the run, and the database it signs in to."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.role = f"wf_monitor_{uuid4().hex[:12]}"

    def run_script(self) -> None:
        """Run the script by ``psql``, as the administrator of the server does."""
        require_psql(PSQL)
        address = engine_url(self.database_url).set(drivername="postgresql")
        ran = subprocess.run(
            [
                PSQL,
                "--no-psqlrc",
                "--quiet",
                "--set=ON_ERROR_STOP=1",
                f"--dbname={address.render_as_string(hide_password=False)}",
                "--file=-",
            ],
            input=NAME.sub(self.role, SCRIPT.read_text(encoding="utf-8")),
            env={**os.environ, "MONITOR_DATABASE_PASSWORD": PASSWORD},
            capture_output=True,
            text=True,
            check=False,
        )
        assert ran.returncode == 0, ran.stderr.replace(PASSWORD, "***")

    def engine(self) -> sqlalchemy.Engine:
        """Give an engine on the database, as the role of the exporter signs in."""
        url = engine_url(self.database_url).set(username=self.role, password=PASSWORD)
        return create_database_engine(url.render_as_string(hide_password=False))


@pytest.fixture
def monitor(database_url: str) -> Iterator[Monitor]:
    """Give the role of the exporter, made by the script; remove it after the test."""
    made = Monitor(database_url)
    yield made
    server = create_database_engine(database_url).execution_options(isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f'DROP ROLE IF EXISTS "{made.role}"'))
    server.dispose()


def test_the_role_of_the_exporter_reads_the_statistics_and_no_table(monitor: Monitor) -> None:
    # [US-4410] « l'exportateur de PostgreSQL lit par un rôle qui ne lit aucune donnée de projet » :
    # a member of pg_monitor, granted nothing on the tables of the database migrated, which it
    # cannot read, while the statistics the exporter collects are open to it. At each start: a
    # second run changes nothing and fails nothing.
    monitor.run_script()
    monitor.run_script()
    engine = monitor.engine()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT pg_has_role('pg_monitor', 'MEMBER')")).scalar()
        attributes = connection.execute(
            text(
                "SELECT rolsuper, rolbypassrls, rolcreatedb, rolcreaterole, rolreplication"
                " FROM pg_roles WHERE rolname = current_user"
            )
        ).one()
        assert tuple(attributes) == (False, False, False, False, False)
        granted = connection.execute(
            text(
                "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
                " WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f')"
                " AND n.nspname NOT IN ('pg_catalog', 'information_schema')"
                " AND has_table_privilege(c.oid, 'SELECT, INSERT, UPDATE, DELETE')"
            )
        ).scalar()
        tables = connection.execute(
            text(
                "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
                " WHERE c.relkind IN ('r', 'p')"
                " AND n.nspname NOT IN ('pg_catalog', 'information_schema')"
            )
        ).scalar()
        assert tables
        assert granted == 0
        # What postgres_exporter reads: the activity, the databases and their sizes, the settings.
        assert connection.execute(text("SELECT count(*) FROM pg_stat_activity")).scalar()
        assert connection.execute(text("SELECT pg_database_size(current_database())")).scalar()
        assert connection.execute(text("SELECT count(*) FROM pg_stat_database")).scalar()
    with engine.connect() as connection, pytest.raises(ProgrammingError) as refused:
        # The table of the projects, as the migrations make it.
        connection.execute(text("SELECT * FROM project"))
    assert "permission denied" in str(refused.value)
    engine.dispose()
