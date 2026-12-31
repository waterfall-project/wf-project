# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5400] The index of the nodes by their lineage, on the table and each partition: 0085 (#4484).

Made partition by partition, ``CONCURRENTLY``, then attached: valid on every partition, those of the
reserve and those to come too; run again over what a stopped run left; and no write of the nodes nor
creation of a project held back while it waits.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from planning_support import node_row
from project_rows import insert_project
from row_revision_support import APPLIED, REQUIRED, Branch, written_before
from sqlalchemy import func, insert, select, text
from sqlalchemy.exc import DBAPIError

from waterfall.core.planning.tables import Node
from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from collections.abc import Callable
    from concurrent.futures import Future

    from sqlalchemy import Connection, Engine

pytestmark = pytest.mark.story("US-5400")

INDEXED = "0085"
INDEX = "ix_node_project_id"
# The indexes of the lineage, on the table and on its partitions: the relation each is of, whether
# it is valid, and the index it is attached to.
INDEXES = text(
    "SELECT held.relname, own.indisvalid, above.relname FROM pg_index AS own "
    "JOIN pg_class AS held ON held.oid = own.indrelid "
    "LEFT JOIN pg_inherits AS attached ON attached.inhrelid = own.indexrelid "
    "LEFT JOIN pg_class AS above ON above.oid = attached.inhparent "
    "WHERE pg_get_indexdef(own.indexrelid) LIKE '%(project\\_id, lineage\\_id)' "
    "ORDER BY held.relname"
)


@pytest.fixture
def written(empty_engine: Engine) -> tuple[Branch, Branch]:
    """Write, before the migrations, a marked and a current revision, each in its own project."""
    branches = written_before(empty_engine)
    upgrade(empty_engine, REQUIRED)
    return branches


def partition_of(project: UUID) -> str:
    return f"node_p_{project.hex}"


def create(connection: Connection, project: UUID) -> None:
    """Create a project and its partitions, as the service does, ten seconds at most."""
    connection.execute(text("SET LOCAL lock_timeout = '10s'"))
    connection.execute(insert_project(id=project))
    connection.execute(select(func.create_project_partitions(project)))


def write_a_node(connection: Connection, branch: Branch) -> None:
    """Write a node more in the current revision of a branch."""
    row = node_row(branch.project, branch.revision, branch.structure, rank=50)
    connection.execute(insert(Node).values(**row))


def whole(engine: Engine, *projects: UUID) -> None:
    """Check the index valid on the table and on the partition of each project, each attached."""
    with engine.connect() as connection:
        found = [tuple(row) for row in connection.execute(INDEXES)]
        assert connection.scalar(APPLIED) == INDEXED
    held = [("node", True, None), *((partition_of(each), True, INDEX) for each in projects)]
    assert found == sorted(held, key=lambda each: each[0])


def until(migrating: Future[None], seen: Callable[[], bool], what: str) -> None:
    """Wait until ``seen`` holds, the migration still going."""
    deadline = time.monotonic() + 30
    while not seen():
        assert not migrating.done(), migrating.result()
        assert time.monotonic() < deadline, f"never seen: {what}"
        time.sleep(0.01)


def test_every_partition_bears_the_index_those_made_before_in_reserve_and_after(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # « porté par create_project_partitions pour les projets à venir (règle 8) » : the functions
    # that make partitions are unchanged. « Sa descente le retire », from each of them.
    reserved, after = uuid4(), uuid4()
    with empty_engine.begin() as connection:
        assert connection.scalar(select(func.reserve_project_partitions(reserved, 1))) is True
    upgrade(empty_engine, INDEXED)
    with empty_engine.begin() as connection:
        create(connection, after)
    projects = [*(each.project for each in written), reserved, after]
    whole(empty_engine, *projects)
    downgrade(empty_engine, REQUIRED)
    with empty_engine.connect() as connection:
        assert connection.execute(INDEXES).all() == []
    upgrade(empty_engine, INDEXED)
    whole(empty_engine, *projects)


def test_over_the_indexes_a_stopped_run_left_the_migration_runs_again_whole(
    empty_engine: Engine, written: tuple[Branch, Branch]
) -> None:
    # Stopped, a run leaves the index of the table invalid, that of a partition attached, created
    # and not attached, or invalid itself: a unique index over a lineage two revisions hold fails
    # so.
    marked, current = written
    lineage, third = uuid4(), uuid4()
    with empty_engine.begin() as connection:
        create(connection, third)
        for rank in (60, 61):
            row = node_row(current.project, current.revision, current.structure, rank=rank)
            connection.execute(insert(Node).values(**(row | {"lineage_id": lineage})))
    held_by, repeated = (partition_of(each.project) for each in written)
    attached = partition_of(third)
    columns = "(project_id, lineage_id)"
    with empty_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text(f"CREATE INDEX {INDEX} ON ONLY node {columns}"))
        connection.execute(text(f"CREATE INDEX {held_by}_lineage_id_idx ON {held_by} {columns}"))
        connection.execute(text(f"CREATE INDEX {attached}_lineage_id_idx ON {attached} {columns}"))
        connection.execute(text(f"ALTER INDEX {INDEX} ATTACH PARTITION {attached}_lineage_id_idx"))
        with pytest.raises(DBAPIError, match="unique"):
            connection.execute(
                text(
                    f"CREATE UNIQUE INDEX CONCURRENTLY {repeated}_lineage_id_idx "
                    f"ON {repeated} {columns}"
                )
            )
        left = {row[0]: tuple(row[1:]) for row in connection.execute(INDEXES)}
    assert left == {
        "node": (False, None),
        attached: (True, INDEX),
        held_by: (True, None),
        repeated: (False, None),
    }
    upgrade(empty_engine, INDEXED)
    whole(empty_engine, marked.project, current.project, third)


def test_behind_a_write_of_the_table_that_lasts_the_other_writes_go_on(
    empty_engine: Engine, written: tuple[Branch, Branch], caplog: pytest.LogCaptureFixture
) -> None:
    # Rule 6 : the index of the table asks for a lock that refuses its writes. Behind one that
    # stays open, the demand gives way, says so, and another write ends.
    marked, current = written
    caplog.set_level("WARNING")
    with ThreadPoolExecutor(1) as pool:
        with empty_engine.connect() as writing, writing.begin():
            write_a_node(writing, current)
            migrating = pool.submit(upgrade, empty_engine, INDEXED)
            until(
                migrating,
                lambda: any("lock refused" in each for each in caplog.messages),
                "a refused lock written to the log",
            )
            with empty_engine.begin() as meanwhile:
                meanwhile.execute(text("SET LOCAL lock_timeout = '10s'"))
                meanwhile.execute(text("LOCK TABLE ONLY node IN ROW EXCLUSIVE MODE"))
            assert not migrating.done()
        migrating.result(timeout=60)
    whole(empty_engine, marked.project, current.project)


# The creations of an index ``CONCURRENTLY`` under way, held back by a transaction.
CREATING = text(
    "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
    "AND query LIKE 'CREATE INDEX CONCURRENTLY%' AND wait_event_type = 'Lock'"
)


def test_behind_a_read_that_lasts_the_nodes_are_written_and_a_project_is_created(
    empty_engine: Engine, written: tuple[Branch, Branch], caplog: pytest.LogCaptureFixture
) -> None:
    # « CONCURRENTLY partition par partition, lock_timeout court avec reprise » : a reading that
    # keeps its snapshot, as a backup does, holds the creation of an index back. A write of the
    # partition goes on; the creation of a project, whose keys ask for that partition, goes between
    # two tries, before the ten seconds it waits at most.
    marked, current = written
    created = uuid4()
    caplog.set_level("WARNING")
    with ThreadPoolExecutor(1) as pool:
        with (
            empty_engine.connect().execution_options(isolation_level="REPEATABLE READ") as reading,
            reading.begin(),
        ):
            reading.execute(select(func.count()).select_from(Node))
            migrating = pool.submit(upgrade, empty_engine, INDEXED)
            with empty_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as watching:
                until(migrating, lambda: bool(watching.scalar(CREATING)), "an index that waits")
            with empty_engine.begin() as meanwhile:
                meanwhile.execute(text("SET LOCAL lock_timeout = '10s'"))
                write_a_node(meanwhile, current)
            with empty_engine.begin() as meanwhile:
                create(meanwhile, created)
            assert not migrating.done()
        migrating.result(timeout=60)
    assert any("lock refused" in each and "node_p_" in each for each in caplog.messages)
    whole(empty_engine, marked.project, current.project, created)
