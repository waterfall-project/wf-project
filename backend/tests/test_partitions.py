# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The revised tables, partitioned by project (WF-DAT-0050; EP-04, "Tables et migrations").

One partition per project, by list on its identifier, created by the function of the owner in the
transaction that creates the project; the plan of a reading of a revision reads the partition of
its project alone. The rows are written around the service, by the owner; the volumes, six hundred
projects, are EP-13's. Two questions of the planning that read every partition until US-5400 —
whether a structure has a task, whether an element of the work breakdown is cited — are held to
that of their project on the statements they send.

The creation waits for no lock while it holds one (migration ``0026``; #2603, #2667): a reading or
a write of another project that holds one of the tables it locks does not wait for it in return,
and eight creations at once meet no deadlock; a vacuum another session holds up at its truncation
is waited out (#2982). Where a state of the locks is awaited, ``pg_locks``
and ``pg_stat_activity`` are read until it comes, never a fixed pause.
"""

import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from installed_reference import install
from planning_support import insert_task, node_row
from project_rows import (
    drop_partitions,
    insert_project,
    insert_revision,
    insert_structure,
    partition_of,
    projects_with_partitions,
)
from projects_support import complete_reference
from sqlalchemy import event, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session
from test_plans_by_the_index import new_items
from test_revision_reads_in_partition import partitions_read, statements_of

import waterfall
from waterfall.core.planning.interface import generate_skeleton, work_breakdown_item_cited
from waterfall.core.planning.tables import Node
from waterfall.core.planning.writing import Place, Writer
from waterfall.core.projects.interface import ProjectDraft, Viewer, create_project
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.interface import create_project_partitions
from waterfall.core.revisions.interface.revisions import PARTITIONS_LOCK
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ConflictError
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from sqlalchemy import Engine
    from sqlalchemy.engine import Connection

    from waterfall.platform.database import Database

pytestmark = pytest.mark.requirement("WF-DAT-0050-A")


def scanned(plan: Any) -> set[str]:
    """Give the relations a plan of PostgreSQL reads, in its whole tree."""
    found: set[str] = {plan["Relation Name"]} if "Relation Name" in plan else set()
    for child in plan.get("Plans", []):
        found |= scanned(child)
    return found


def plan_of(connection: Connection, query: str, **values: UUID) -> set[str]:
    """Give the relations the plan of a query reads."""
    explained = connection.execute(text(f"EXPLAIN (FORMAT JSON) {query}"), values).scalar_one()
    return scanned(explained[0]["Plan"])


def partitions(connection: Connection) -> set[str]:
    """Name the partitions of the cost structures."""
    rows = connection.execute(
        text(
            "SELECT inhrelid::regclass::text FROM pg_inherits "
            "WHERE inhparent = 'cost_structure'::regclass"
        )
    )
    return set(rows.scalars())


def test_the_plan_of_a_reading_of_a_revision_reads_the_partition_of_its_project_alone(
    database: Database, owner: Engine
) -> None:
    # « Le plan d'exécution d'une lecture de révision ne parcourt que la partition du projet. » A
    # reading by the revision alone would read every partition: the plan says which it reads.
    del database
    with projects_with_partitions(owner, 3) as projects, owner.begin() as connection:
        revisions: dict[UUID, UUID] = {}
        for project_id in projects:
            revisions[project_id] = uuid4()
            connection.execute(insert_revision(project_id, id=revisions[project_id]))
            connection.execute(insert_structure(project_id, revisions[project_id]))
        connection.execute(text("ANALYZE cost_structure"))
        first = projects[0]
        reading = (
            "SELECT * FROM cost_structure WHERE project_id = :project AND revision_id = :revision"
        )
        assert plan_of(connection, reading, project=first, revision=revisions[first]) == {
            partition_of(first)
        }
        everywhere = "SELECT * FROM cost_structure WHERE revision_id = :revision"
        assert plan_of(connection, everywhere, revision=revisions[first]) == {
            partition_of(project_id) for project_id in projects
        }


@pytest.mark.story("US-5400")
def test_the_questions_of_the_tasks_of_a_structure_and_of_an_element_read_their_project_alone(
    database: Database, owner: Engine
) -> None:
    # « Le plan d'exécution d'une lecture de révision ne parcourt que la partition du projet. » The
    # statements the code sends, explained with their parameters: whether a structure has a task,
    # which the skeleton asks and refuses on, and whether a task of a marked revision bears an
    # element, on three projects that each hold one. The revision of the first is current, so its
    # element is borne but not cited; that of the second is marked.
    with projects_with_partitions(owner, 3) as projects:
        held: list[tuple[UUID, UUID, UUID, UUID]] = []
        with owner.begin() as connection:
            for project_id in projects:
                revision_id, structure_id = uuid4(), uuid4()
                connection.execute(insert_revision(project_id, id=revision_id))
                connection.execute(insert_structure(project_id, revision_id, id=structure_id))
                (item,) = new_items(connection, project_id, 1)
                insert_task(connection, project_id, revision_id, structure_id, order_item_id=item)
                held.append((project_id, revision_id, structure_id, item))
            connection.execute(
                update(Revision)
                .where(Revision.id == held[1][1])
                .values(status="marked", marked_at=utc_now(), version_name="V1")
            )
        first, second, _ = held
        writer = Writer(Act(None, utc_now()), None)
        with statements_of(database.engine) as skeleton, database.transaction() as session:
            with pytest.raises(ConflictError) as refused:
                generate_skeleton(session, Place(*first[:3]), writer)
            assert refused.value.params == {"missing_condition": "main_structure_without_tasks"}
        with statements_of(database.engine) as cited, database.transaction() as session:
            answers = [
                work_breakdown_item_cited(session, project_id, item)
                for project_id, _, _, item in (first, second)
            ]
        assert answers == [False, True]
        asked = [each for each in skeleton if "ORDER BY node.parent_id" in each[0]]
        borne = [each for each in cited if "JOIN task" in each[0]]
        assert (len(asked), len(borne)) == (1, 2)
        with owner.connect() as connection:
            assert partitions_read(connection, *asked[0]) == {"node": {f"node_p_{first[0].hex}"}}
            for (project_id, *_), sent in zip((first, second), borne, strict=True):
                assert partitions_read(connection, *sent) == {
                    name: {f"{name}_p_{project_id.hex}"} for name in ("node", "task")
                }


def test_the_service_creates_the_partitions_of_a_project_in_the_transaction_that_creates_it(
    database: Database, owner: Engine
) -> None:
    # Through the interface of the revisions, as the creation of a project will: rolled back with
    # its transaction, written with it; a second time, refused.
    project_id = uuid4()
    with Session(database.engine) as session:
        session.execute(insert_project(id=project_id))
        create_project_partitions(session, project_id)
        assert partition_of(project_id) in partitions(session.connection())
        session.rollback()
    try:
        with database.engine.connect() as connection:
            assert partition_of(project_id) not in partitions(connection)
        with database.transaction() as session:
            session.execute(insert_project(id=project_id))
            create_project_partitions(session, project_id)
        with pytest.raises(DBAPIError) as twice, database.transaction() as session:
            create_project_partitions(session, project_id)
        assert getattr(twice.value.orig, "sqlstate", None) == "42P07"
    finally:
        with owner.begin() as connection:
            drop_partitions(connection, project_id)


def test_a_row_of_a_project_without_its_partitions_is_refused(
    database: Database, owner: Engine
) -> None:
    # Each project has its partition, or no revised row: none holds the rows of several projects.
    project_id = uuid4()
    with owner.begin() as connection:
        connection.execute(insert_project(id=project_id))
        revision_id = uuid4()
        connection.execute(insert_revision(project_id, id=revision_id))
    with pytest.raises(IntegrityError) as refused, database.engine.begin() as connection:
        connection.execute(insert_structure(project_id, revision_id))
    assert getattr(refused.value.orig, "sqlstate", None) == "23514"


# The tables the function creates partitions in: partitioned by list on ``project_id`` alone, as
# it reads them in the catalogue.
REVISED_TABLES = text(
    "SELECT parent.relname FROM pg_partitioned_table AS partitioned "
    "JOIN pg_class AS parent ON parent.oid = partitioned.partrelid "
    "JOIN pg_attribute AS key "
    "ON key.attrelid = partitioned.partrelid AND key.attnum = partitioned.partattrs[0] "
    "WHERE parent.relnamespace = 'public'::regnamespace AND NOT parent.relispartition "
    "AND partitioned.partstrat = 'l' AND partitioned.partnatts = 1 "
    "AND key.attname = 'project_id' ORDER BY parent.relname"
)
# The tables the keys of the revised tables bind, both ways, by name: the function locks them
# ``SHARE ROW EXCLUSIVE``, and the other revised tables ``SHARE UPDATE EXCLUSIVE``.
BOUND_TABLES = text(
    "SELECT confrelid::regclass::text FROM pg_constraint "
    "WHERE contype = 'f' AND conparentid = 0 AND conrelid::regclass::text = ANY (:revised) "
    "UNION SELECT conrelid::regclass::text FROM pg_constraint "
    "WHERE contype = 'f' AND conparentid = 0 AND confrelid::regclass::text = ANY (:revised) "
    "ORDER BY 1"
)
# The keys of the advisory locks the transaction holds.
ADVISORY_KEYS = text(
    "SELECT (classid::bigint << 32) | objid::bigint FROM pg_locks "
    "WHERE locktype = 'advisory' AND pid = pg_backend_pid() AND granted"
)
# The creations asleep between two attempts at their locks — holding the advisory lock of the
# creations —, each with the tables of ``:locked`` it holds a lock on, granted.
ASLEEP = text(
    "SELECT ARRAY(SELECT held.relation::regclass::text FROM pg_locks AS held "
    "WHERE held.pid = activity.pid AND held.granted AND held.locktype = 'relation' "
    "AND held.relation::regclass::text = ANY (:locked)) "
    "FROM pg_stat_activity AS activity JOIN pg_locks AS creating ON creating.pid = activity.pid "
    "WHERE activity.datname = current_database() AND activity.wait_event = 'PgSleep' "
    "AND creating.locktype = 'advisory' AND creating.granted "
    "AND (creating.classid::bigint << 32) | creating.objid::bigint = :key"
)
# How many creations wait for the advisory lock of the partitions, held by another — in this
# database only: the xdist workers share the instance.
WAITING_FOR_PARTITIONS = text(
    "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted "
    "AND database = (SELECT oid FROM pg_database WHERE datname = current_database()) "
    "AND (classid::bigint << 32) | objid::bigint = :key"
)
SIXTEEN_REVISED = [
    "cost_structure",
    "estimate_line",
    "node",
    "own_estimate_abandonment",
    "revision_calendar",
    "revision_category",
    "revision_indicator",
    "revision_rate",
    "revision_role",
    "risk_evaluation",
    "risk_reference_share",
    "risk_review",
    "structure_reading",
    "task",
    "task_link",
    "task_link_conflict",
]
NINETEEN_BOUND = [
    "cost_category",
    "cost_structure",
    "estimate_line",
    "import_report",
    "node",
    "order_item",
    "own_estimate_abandonment",
    "paste_plan",
    "resource_role",
    "revision",
    "risk",
    "risk_evaluation",
    "structure_reading",
    "subproject",
    "task",
    "task_link",
    "task_link_conflict",
    "user_account",
    "work_package",
]
ACT = Act(None, utc_now())


def locked_tables(connection: Connection) -> list[str]:
    """Name the tables the function locks: the revised, and those their keys bind."""
    revised = connection.scalars(REVISED_TABLES).all()
    return sorted({*revised, *connection.scalars(BOUND_TABLES, {"revised": revised})})


def until(owner: Engine, seen: Callable[[Connection], bool], what: str) -> None:
    """Read the catalogue until ``seen`` holds, ten seconds at most, never by a fixed pause."""
    deadline = time.monotonic() + 10
    with owner.connect() as watching:
        while time.monotonic() < deadline:
            if seen(watching):
                return
            watching.rollback()
            time.sleep(0.01)
    pytest.fail(f"never seen: {what}")


def asleep_holding_nothing(owner: Engine) -> None:
    """Wait, ten seconds at most, for a creation asleep that holds none of the tables it locks.

    A creation that kept its locks while it waits for another would never be seen so; one that
    gives them back is seen so at its first pause, or at the next if it was caught between two.
    """
    with owner.connect() as connection:
        locked = locked_tables(connection)
    values = {"locked": locked, "key": PARTITIONS_LOCK}
    until(
        owner,
        lambda watching: [] in watching.scalars(ASLEEP, values).all(),
        "a creation asleep without a lock on the tables it locks",
    )


def created_alone(database: Database, project_id: UUID) -> None:
    """Create the partitions of a project in a transaction of their own."""
    with database.transaction() as session:
        create_project_partitions(session, project_id)


def test_the_revised_tables_the_catalogue_partitions_by_project_are_the_sixteen_expected(
    owner: Engine,
) -> None:
    # What the function reads at each call: a table partitioned by another column, or by range,
    # would not be one; a table an epic adds enters by itself, and this list with it — the
    # indicators of EP-10, the risks of EP-08, the conflicts of EP-32 and the abandonments of EP-30
    # among them. The keys of the sixteen bind nineteen tables, the risks and their evaluations
    # among them, which it locks besides; a key an epic adds enters too, as the imports' to their
    # structure did (US-3060, #4139), and the plans' of a paste (US-4570).
    with owner.connect() as connection:
        assert connection.scalars(REVISED_TABLES).all() == SIXTEEN_REVISED
        bound = connection.scalars(BOUND_TABLES, {"revised": SIXTEEN_REVISED}).all()
        assert bound == NINETEEN_BOUND
        assert locked_tables(connection) == sorted({*SIXTEEN_REVISED, *NINETEEN_BOUND})


def test_the_creation_takes_the_advisory_lock_of_the_revisions_distinct_from_the_others(
    database: Database,
) -> None:
    # The key the function takes is the constant the revisions name, and no other lock of the
    # service shares it.
    with Session(database.engine) as session:
        create_project_partitions(session, uuid4())
        held = session.scalars(ADVISORY_KEYS).all()
        session.rollback()
    assert held == [PARTITIONS_LOCK]


# A key of an advisory lock, as the modules of the service name it: ``<NAME>_LOCK = <number>``.
LOCK_KEY = re.compile(r"^([A-Z_]+_LOCK) = ([0-9_]+)$", re.MULTILINE)


def test_the_keys_of_the_advisory_locks_of_the_service_are_distinct() -> None:
    # Read in the sources, so that a key a lot adds is checked without a list to keep: the key of
    # the partitions among them, the migrations' too.
    keys: dict[str, int] = {}
    for module in Path(waterfall.__file__).parent.rglob("*.py"):
        for name, number in LOCK_KEY.findall(module.read_text(encoding="utf-8")):
            assert name not in keys, name
            keys[name] = int(number)
    assert keys["PARTITIONS_LOCK"] == PARTITIONS_LOCK
    assert "MIGRATION_LOCK" in keys
    assert len(set(keys.values())) == len(keys), keys


def test_the_creation_holds_no_access_exclusive_lock_on_a_relation_that_existed_before_it(
    database: Database,
) -> None:
    # ``PARTITION OF`` locked each parent ``ACCESS EXCLUSIVE``, which every reading waits for: the
    # attachment leaves that lock to the partitions it creates, their indexes and their toast.
    exclusive = text(
        "SELECT relation FROM pg_locks WHERE pid = pg_backend_pid() AND locktype = 'relation' "
        "AND mode = 'AccessExclusiveLock'"
    )
    with Session(database.engine) as session:
        before = set(session.scalars(text("SELECT oid FROM pg_class")))
        create_project_partitions(session, uuid4())
        held = set(session.scalars(exclusive))
        session.rollback()
    assert held
    assert held & before == set()


def test_a_reading_that_holds_the_nodes_then_reads_the_structures_does_not_meet_a_creation(
    database: Database,
) -> None:
    # #2603, step by step: a reading holds ``node``; a creation ends meanwhile, neither waiting
    # more than two seconds for a lock; the reading reads ``cost_structure`` after.
    timeout = text("SET LOCAL lock_timeout = '2s'")
    project_id = uuid4()
    with database.engine.connect() as reading, reading.begin():
        reading.execute(timeout)
        reading.execute(select(Node.id).limit(1)).all()
        with database.transaction() as creating:
            creating.execute(timeout)
            create_project_partitions(creating, project_id)
        reading.execute(select(CostStructure.id).limit(1)).all()
    with database.engine.connect() as connection:
        assert partition_of(project_id) in partitions(connection)


def test_a_creation_holds_nothing_while_a_write_holds_the_nodes_which_writes_the_structures(
    database: Database, owner: Engine
) -> None:
    # #2667: a write of a node of another project is open; the creation, which cannot take
    # ``node``, holds none of its tables between two attempts, and the write writes
    # ``cost_structure`` without waiting more than two seconds. Once it commits, the creation ends.
    project_id = uuid4()
    with projects_with_partitions(owner) as (other,):
        revision_id, structure_id = uuid4(), uuid4()
        with owner.begin() as connection:
            connection.execute(insert_revision(other, id=revision_id))
            connection.execute(insert_structure(other, revision_id, id=structure_id))
        with ThreadPoolExecutor(1) as pool:
            with database.engine.connect() as writing, writing.begin():
                writing.execute(text("SET LOCAL lock_timeout = '2s'"))
                writing.execute(insert(Node).values(**node_row(other, revision_id, structure_id)))
                creation = pool.submit(created_alone, database, project_id)
                asleep_holding_nothing(owner)
                writing.execute(
                    update(CostStructure)
                    .where(CostStructure.project_id == other, CostStructure.id == structure_id)
                    .values(label="Révisée")
                )
            creation.result(timeout=15)
        with database.engine.connect() as connection:
            assert partition_of(project_id) in partitions(connection)


def test_a_creation_held_ten_seconds_gives_up_and_the_one_that_waited_for_it_tries_again(
    database: Database, owner: Engine
) -> None:
    # The attempts are bounded: past about ten seconds, ``lock_not_available`` (``55P03``), which
    # the service answers by a 500 it logs; the creation leaves no partition, and the write that
    # held the lock goes on. A second creation, which waited for the first at the advisory lock all
    # that time, counts its ten seconds from that lock: it tries again, and ends once the write
    # commits.
    given_up, following = uuid4(), uuid4()
    with owner.connect() as connection:
        values = {"locked": locked_tables(connection), "key": PARTITIONS_LOCK}
    with ThreadPoolExecutor(2) as pool:
        with database.engine.connect() as writing, writing.begin():
            writing.execute(text("LOCK TABLE ONLY node IN ROW EXCLUSIVE MODE"))
            started = time.monotonic()
            first = pool.submit(created_alone, database, given_up)
            until(owner, lambda watching: bool(watching.scalars(ASLEEP, values).all()), "first")
            second = pool.submit(created_alone, database, following)
            queued = time.monotonic()
            until(
                owner,
                lambda watching: watching.scalar(WAITING_FOR_PARTITIONS, values) == 1,
                "the second waiting for the first",
            )
            with pytest.raises(DBAPIError) as refused:
                first.result(timeout=30)
            waited = time.monotonic() - started
            # Past ten seconds from its call, and not the lock, a second counting from its call
            # would have given up: it is still asleep, holding the advisory lock.
            time.sleep(max(0, queued + 11 - time.monotonic()))
            assert not second.done()
            until(owner, lambda watching: bool(watching.scalars(ASLEEP, values).all()), "second")
            writing.execute(select(Node.id).limit(1)).all()
        second.result(timeout=15)
    assert getattr(refused.value.orig, "sqlstate", None) == "55P03"
    assert 9 < waited < 30
    with database.engine.connect() as connection:
        assert partition_of(given_up) not in partitions(connection)
        assert partition_of(following) in partitions(connection)


def test_eight_creations_of_a_project_at_once_meet_no_deadlock(
    database: Database, owner: Engine
) -> None:
    # As the service creates a project, its default work package and order item written after
    # the partitions: none of the eight fails, by a deadlock (``DeadlockDetected``) or otherwise.
    install(owner)
    complete_reference(database)
    start = Barrier(8)

    def create(rank: int) -> UUID:
        viewer = Viewer(uuid4(), ("all_projects_read",))
        start.wait(timeout=10)
        with logging_context(correlation_id=f"creation-{rank}"), database.transaction() as session:
            return create_project(session, ProjectDraft(f"Course {rank}"), ACT, viewer).project_id

    with ThreadPoolExecutor(8) as pool:
        created = list(pool.map(create, range(8), timeout=60))
    with database.engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(Project)) == 8
        assert {partition_of(project_id) for project_id in created} <= partitions(connection)
    assert len(set(created)) == 8


# The vacuum of the process ``vacuum`` between two attempts at truncating the accounts, holding
# ``SHARE UPDATE EXCLUSIVE`` on the table: it waits for none, and tries again every fifty
# milliseconds, five seconds at most, before it gives the truncation up. That process alone: an
# autovacuum of the accounts waits the same way, and is not the vacuum the test times (#3109).
TRUNCATING_ACCOUNTS = text(
    "SELECT count(*) FROM pg_stat_activity AS activity JOIN pg_locks AS held "
    "ON held.pid = activity.pid AND held.locktype = 'relation' AND held.granted "
    "AND held.mode = 'ShareUpdateExclusiveLock' AND held.relation = 'user_account'::regclass "
    "WHERE activity.pid = :vacuum AND activity.wait_event = 'VacuumTruncate'"
)
# Accounts written then deleted at the end of the table: the pages they leave empty are what a
# vacuum truncates.
EMPTIED_ACCOUNTS = (
    text(
        "INSERT INTO user_account (id, last_name, first_name, email, idp_subject, origin, "
        "created_at, updated_at) SELECT gen_random_uuid(), 'Vide', 'Page', "
        "'vide-' || rank || '@example.org', 'vide-' || rank, 'local', now(), now() "
        "FROM generate_series(1, 2000) AS rank"
    ),
    text("DELETE FROM user_account WHERE idp_subject LIKE 'vide-%'"),
)
# The pages of the accounts, those at the end of the table with no line pointer in use among them:
# the ones a vacuum truncates, counted from the pages themselves (``pageinspect``), not from the
# rows a snapshot sees. A deleted row no snapshot needs any more is removed by a vacuum, and leaves
# its page empty; one that a snapshot still needs keeps its page in use.
PAGES_OF_THE_ACCOUNTS = text(
    "SELECT pg_relation_size('user_account') / current_setting('block_size')::int"
)
LAST_PAGE_IN_USE = text(
    "SELECT coalesce(max(page), -1) FROM generate_series(0, :pages - 1) AS page WHERE EXISTS ("
    "SELECT 1 FROM heap_page_items(get_raw_page('user_account', page)) WHERE lp_flags <> 0)"
)
# PostgreSQL's REL_TRUNCATE_MINIMUM and REL_TRUNCATE_FRACTION: a vacuum tries to truncate when the
# empty pages at the end are 1000, or a sixteenth of the table, at least.
TRUNCATE_MINIMUM = 1000
TRUNCATE_FRACTION = 16


def empty_pages_at_the_end(connection: Connection) -> tuple[int, int]:
    """Give the empty pages at the end of the accounts, and the pages of the table."""
    pages = connection.execute(PAGES_OF_THE_ACCOUNTS).scalar_one()
    last = connection.execute(LAST_PAGE_IN_USE, {"pages": pages}).scalar_one()
    return pages - last - 1, pages


def truncation_is_certain(owner: Engine) -> bool:
    """Say whether the next vacuum of the accounts tries to truncate them, not hopes it does.

    The test first removes the rows it deleted, with a vacuum that truncates nothing. A snapshot
    that is still too old, an autoanalyze for instance, keeps those rows, and their pages stay in
    use. The pages themselves are then counted, not the sessions seen, and the call is made again
    until the empty pages at the end are enough for a vacuum to try (#4813).
    """
    with owner.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("VACUUM (TRUNCATE false) user_account"))
        empty, pages = empty_pages_at_the_end(connection)
    return empty > 0 and (empty >= TRUNCATE_MINIMUM or empty >= pages // TRUNCATE_FRACTION)


def vacuumed_accounts(vacuuming: Connection) -> float:
    """Vacuum the accounts by ``vacuuming``, outside any transaction, and give how long it took.

    A manual vacuum truncates the empty pages at the end of the table as an autovacuum does; the
    duration is in seconds.
    """
    started = time.monotonic()
    vacuuming.execute(text("VACUUM user_account"))
    return time.monotonic() - started


def test_a_creation_waits_out_the_truncation_of_a_vacuum_another_session_holds_up(
    database: Database, owner: Engine
) -> None:
    # #2982: another session reads the accounts, its transaction open, while a vacuum of
    # ``user_account`` tries to truncate them — a manual one truncates as an autovacuum does. The
    # vacuum keeps ``SHARE UPDATE EXCLUSIVE`` the five seconds it tries; the creation of a project,
    # which takes ``user_account`` without waiting, gives its locks back and tries again, about ten
    # seconds from the advisory lock: the vacuum gives the truncation up, and the creation ends.
    # #3109: the vacuum watched and timed is the test's, by its process. No autovacuum of the
    # accounts, which would truncate the pages first or be watched instead of it; and no other
    # session still sees the emptied accounts when it starts, or it would find nothing to truncate.
    # #4813: that it does is not hoped, it is made so before the vacuum: the deleted rows are
    # removed by a vacuum that truncates nothing, and the empty pages at the end counted on them.
    install(owner)
    complete_reference(database)
    with owner.begin() as connection:
        connection.execute(text("ALTER TABLE user_account SET (autovacuum_enabled = false)"))
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS pageinspect"))
    try:
        with owner.begin() as connection:
            for statement in EMPTIED_ACCOUNTS:
                connection.execute(statement)
        until(
            owner,
            lambda _: truncation_is_certain(owner),
            "the pages of the emptied accounts empty at the end of the table, with no other "
            "session still seeing the rows deleted",
        )
        viewer = Viewer(uuid4(), ("all_projects_read",))

        def create() -> UUID:
            with logging_context(correlation_id="vacuum"), database.transaction() as session:
                return create_project(session, ProjectDraft("Vacuum"), ACT, viewer).project_id

        with owner.connect() as connection:
            values = {"locked": locked_tables(connection), "key": PARTITIONS_LOCK}
        with owner.connect() as connection, ThreadPoolExecutor(2) as pool:
            vacuuming = connection.execution_options(isolation_level="AUTOCOMMIT")
            values["vacuum"] = vacuuming.execute(select(func.pg_backend_pid())).scalar_one()
            with database.engine.connect() as reading, reading.begin():
                reading.execute(text("SELECT count(*) FROM user_account")).one()
                vacuum = pool.submit(vacuumed_accounts, vacuuming)

                def truncating(watching: Connection) -> bool:
                    if vacuum.done():
                        pytest.fail(
                            f"the vacuum ended in {vacuum.result():.3f} s without trying to "
                            "truncate the accounts"
                        )
                    return watching.scalar(TRUNCATING_ACCOUNTS, values) == 1

                until(owner, truncating, "the vacuum trying to truncate the accounts")
                creation = pool.submit(create)

                def asleep_behind_the_vacuum(watching: Connection) -> bool:
                    if creation.done():
                        # Given up — ``lock_not_available`` raised here —, or never held by the
                        # vacuum.
                        creation.result()
                        pytest.fail(
                            "the creation ended before it was seen asleep behind the vacuum"
                        )
                    return (
                        bool(watching.scalars(ASLEEP, values).all())
                        and watching.scalar(TRUNCATING_ACCOUNTS, values) == 1
                    )

                until(
                    owner,
                    asleep_behind_the_vacuum,
                    "the creation asleep while the vacuum truncates",
                )
                project_id = creation.result(timeout=15)
            # The vacuum kept its lock the five seconds of its attempts (PostgreSQL's hard-coded
            # VACUUM_TRUNCATE_LOCK_TIMEOUT, which the lower bound relies on), and the creation
            # outlasted it.
            assert 4 < vacuum.result(timeout=15) < 10
    finally:
        with owner.begin() as connection:
            connection.execute(text("ALTER TABLE user_account RESET (autovacuum_enabled)"))
            connection.execute(text("DROP EXTENSION IF EXISTS pageinspect"))
    with database.engine.connect() as connection:
        assert partition_of(project_id) in partitions(connection)


# A statement that writes, as the cursor receives it.
WRITES = re.compile(r"^\s*(INSERT|UPDATE|DELETE|MERGE)\b", re.IGNORECASE)


def test_the_creation_of_a_project_creates_its_partitions_before_any_write(
    database: Database, owner: Engine
) -> None:
    # Before any write of its transaction (``docs/dev/sql.md``, "Verrous"): written first, a row
    # would hold a lock another creation, or a writer, waits for while this one waits for it.
    install(owner)
    complete_reference(database)
    statements: list[str] = []

    def heard(*arguments: Any) -> None:
        statements.append(arguments[2])

    event.listen(database.engine, "before_cursor_execute", heard)
    try:
        viewer = Viewer(uuid4(), ("all_projects_read",))
        with logging_context(correlation_id="ordre"), Session(database.engine) as session:
            create_project(session, ProjectDraft("Ordre"), ACT, viewer)
            session.rollback()
    finally:
        event.remove(database.engine, "before_cursor_execute", heard)
    called = next(rank for rank, sent in enumerate(statements) if "project_partitions" in sent)
    assert [statement for statement in statements[:called] if WRITES.match(statement)] == []
    assert any(WRITES.match(statement) for statement in statements[called:])
