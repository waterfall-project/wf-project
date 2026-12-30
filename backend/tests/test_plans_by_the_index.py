# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A question put by an equality is answered by its index, whatever was sampled (US-5520, US-5400).

The planner estimates the rows of a value it does not know by the average over the values the
analysis sampled: it may read whole a partition that holds none (#7344; sql.md, « Une égalité
paramétrée sur toutes les partitions »), the partition of every project when the statement names
none, that of its project otherwise. Each question is asked here of a partition analysed before the
value was written, so that its sample misses it: the generic plan of the statement the service
sends, explained on the connection and under the settings it is sent with, reads the partition by
an index, on the value, and the answer is the right one.

The questions of the planning, and whether a marked revision bears a line (US-5400), name their
project and are held to no setting of the planner (``planned_with``): the plan is read here without
any. ``category_is_employed``, which names none, is held to its index by settings, and tried in
``test_category_employment`` (#7341).
"""

import json
import re
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from estimate_support import give_a_line
from nodes_support import mark, opened
from planning_support import insert_task, main_structure, node_row, task_row
from project_rows import STAMP, amendment_rows, insert_revision, insert_structure
from projects_support import scene as make_scene
from sqlalchemy import event, func, insert, select, text, true, update
from statements_support import heard
from test_revision_reads_in_partition import statements_of

from waterfall.core.estimate.interface import marked_revision_has_lines
from waterfall.core.planning.interface import generate_skeleton, work_breakdown_item_cited
from waterfall.core.planning.tables import Node, Task
from waterfall.core.planning.writing import Place, Writer
from waterfall.core.projects.tables import OrderItem, WorkPackage
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act
from waterfall.platform.database import BY_THE_INDEX, planned_with, utc_now
from waterfall.platform.errors import ConflictError

if TYPE_CHECKING:
    from collections.abc import Generator

    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.engine import Connection
    from sqlalchemy.orm import Session
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5520")

# The settings of the planner a question held to its indexes by them changes, whichever it is.
SETTINGS = ("jit", "enable_seqscan", "enable_bitmapscan", "enable_hashjoin", "enable_mergejoin")
# The tasks of the partition analysed: enough for its statistics to count its values, and for its
# index to be worth more than its few pages read whole, which a smaller one is, rightly.
SAMPLED = 3000
# A flat structure: its root tasks and the lines of each, and the pages the first task takes.
ROOTS, LINES_A_TASK, FEW_PAGES = 200, 100, 20
# The tasks of the partition analysed that bear a line, in the base of an amendment.
LINED = 1000


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def scans(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Give the nodes of a plan that read a relation, in its whole tree."""
    found = [plan] if "Relation Name" in plan else []
    return found + [each for child in plan.get("Plans", ()) for each in scans(child)]


@contextmanager
def generic_plans(engine: Engine, naming: str) -> Generator[list[list[dict[str, Any]]]]:
    """Collect how the generic plan of each statement that names a text reads its relations.

    Explained on the connection that sends the statement, just before it, so under its settings:
    the plan PostgreSQL keeps of a statement a connection repeats, which knows none of its values.
    """
    plans: list[list[dict[str, Any]]] = []

    def hear(_connection: Any, cursor: Any, statement: str, *_: Any) -> None:
        if naming not in statement:
            return
        numbers: dict[str, int] = {}
        asked = re.sub(
            r"%\((\w+)\)s",
            lambda named: f"${numbers.setdefault(named[1], len(numbers) + 1)}",
            statement,
        )
        explained = cursor.connection.execute(f"EXPLAIN (GENERIC_PLAN, FORMAT JSON) {asked}")
        held = explained.fetchone()[0]
        plans.append(scans((json.loads(held) if isinstance(held, str) else held)[0]["Plan"]))

    event.listen(engine, "before_cursor_execute", hear)
    try:
        yield plans
    finally:
        event.remove(engine, "before_cursor_execute", hear)


def set_on(session: Session) -> None:
    """Set every setting of ``SETTINGS`` on, in the transaction of the session."""
    for name in SETTINGS:
        session.execute(select(func.set_config(name, "on", true())))


def reads(plan: list[dict[str, Any]], partition: str) -> list[tuple[str, str]]:
    """Give how a plan reads a partition: the kind of each scan, and the condition of its index."""
    return [
        (scan["Node Type"], scan.get("Index Cond", scan.get("Recheck Cond", "")))
        for scan in plan
        if scan["Relation Name"] == partition
    ]


def analyse(connection: Connection, *partitions: str) -> None:
    """Sample partitions: what is written after is a value their statistics do not know."""
    for partition in partitions:
        connection.execute(text(f"ANALYZE {partition}"))


def fill(connection: Connection, place: Place, items: list[UUID | None]) -> None:
    """Write as many root tasks in a structure, each bearing its order item, if any."""
    held = [(uuid4(), rank, item) for rank, item in enumerate(items, 1)]
    project_id, revision_id, structure_id = place.project_id, place.revision_id, place.structure_id
    nodes = [
        node_row(project_id, revision_id, structure_id, id=node_id, rank=rank)
        for node_id, rank, _ in held
    ]
    tasks = [
        task_row(project_id, node_id, structure_id, order_item_id=item) for node_id, _, item in held
    ]
    connection.execute(insert(Node), nodes)
    connection.execute(insert(Task), tasks)


def place_of(place: Place) -> tuple[UUID, UUID, UUID]:
    """Give the project, the revision and the structure of a place."""
    return place.project_id, place.revision_id, place.structure_id


def mark_around(connection: Connection, revision_id: UUID, version: str) -> None:
    """Mark a revision around the service."""
    connection.execute(
        update(Revision)
        .where(Revision.id == revision_id)
        .values(status="marked", marked_at=utc_now(), version_name=version)
    )


@pytest.mark.story("US-5400")
def test_the_skeleton_asks_whether_a_structure_has_a_task_by_the_index_of_the_structures(
    api: ContractClient, stage: Scene
) -> None:
    # #7344: the main structure, whose task is written after the analysis, is a value the sample of
    # the partition misses, which holds one structure alone: the plan expects of any other as many
    # tasks, and an ``EXISTS`` would read them all, by the scan of the partition or by an index of
    # the project.
    revision_id = UUID(opened(api, stage)["revision_id"])
    with stage.owner.begin() as connection:
        project_id, main = main_structure(connection, revision_id)
        base, amendment = amendment_rows(project_id, revision_id, "Avenant")
        connection.execute(insert(CostStructure).values(**base))
        connection.execute(insert(CostStructure).values(**amendment))
        sampled = amendment["id"]
        assert isinstance(sampled, UUID)
        fill(connection, Place(project_id, revision_id, sampled), [None] * SAMPLED)
        partition = f"node_p_{project_id.hex}"
        analyse(connection, partition)
        insert_task(connection, project_id, revision_id, main)
    writer = Writer(Act(stage.manager.user_id, utc_now()), None)
    with stage.database.transaction() as session:
        set_on(session)
        with (
            generic_plans(stage.database.engine, "FROM node") as plans,
            heard(stage.database.engine) as sent,
            pytest.raises(ConflictError) as refused,
        ):
            generate_skeleton(session, Place(project_id, revision_id, main), writer)
    assert refused.value.params == {"missing_condition": "main_structure_without_tasks"}
    assert not [each for each in sent if "set_config" in each]
    assert len(plans) == 1
    read = reads(plans[0], partition)
    assert read, plans
    assert all(kind in {"Index Scan", "Index Only Scan"} for kind, _ in read), read
    assert all("structure_id = $" in condition for _, condition in read), read


@pytest.mark.story("US-5400")
def test_the_skeleton_reaches_the_first_root_task_of_a_flat_structure_without_walking_its_lines(
    api: ContractClient, stage: Scene
) -> None:
    # The roots have no parent, which the index of the structures sorts after every parent: read
    # forwards, it went through every line of the structure before the first root task.
    revision_id = UUID(opened(api, stage)["revision_id"])
    with stage.owner.begin() as connection:
        project_id, main = main_structure(connection, revision_id)
        place = Place(project_id, revision_id, main)
        fill(connection, place, [None] * ROOTS)
        tasks = connection.scalars(select(Node.id).where(Node.project_id == project_id)).all()
        connection.execute(
            insert(Node),
            [
                node_row(*place_of(place), kind="estimate_line", parent_id=task, rank=rank)
                for task in tasks
                for rank in range(1, LINES_A_TASK + 1)
            ],
        )
        partition = f"node_p_{project_id.hex}"
        analyse(connection, partition)
    writer = Writer(Act(stage.manager.user_id, utc_now()), None)
    with (
        stage.database.transaction() as session,
        generic_plans(stage.database.engine, "FROM node") as plans,
        statements_of(stage.database.engine) as sent,
        pytest.raises(ConflictError),
    ):
        generate_skeleton(session, place, writer)
    (read,) = plans
    assert [kind for kind, _ in reads(read, partition)] in (["Index Scan"], ["Index Only Scan"])
    ((statement, parameters),) = [each for each in sent if "FROM node" in each[0]]
    with stage.owner.connect() as connection:
        explained = connection.exec_driver_sql(
            f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {statement}", parameters
        )
        plan = explained.scalar_one()[0]["Plan"]
    assert plan["Shared Hit Blocks"] + plan["Shared Read Blocks"] < FEW_PAGES, plan


@pytest.mark.story("US-5400")
def test_whether_a_marked_revision_bears_a_line_is_asked_by_the_index_of_the_revisions(
    api: ContractClient, stage: Scene
) -> None:
    # The lines of the partition analysed are those of the base of an amendment, which no revision
    # marked bears: the plan expects of any revision to meet a line at once, and an ``EXISTS`` read
    # the partition whole. The second marked revision, of tasks alone, is written after.
    revision_id = UUID(opened(api, stage)["revision_id"])
    later = uuid4()
    with stage.owner.begin() as connection:
        project_id, main = main_structure(connection, revision_id)
        base, amendment = amendment_rows(project_id, revision_id, "Avenant")
        connection.execute(insert(CostStructure).values(**base))
        connection.execute(insert(CostStructure).values(**amendment))
        held = base["id"]
        assert isinstance(held, UUID)
        for _ in range(LINED):
            task = insert_task(connection, project_id, revision_id, held, rank=_ + 1)
            give_a_line(connection, task)
        insert_task(connection, project_id, revision_id, main)
        nodes, lines = f"node_p_{project_id.hex}", f"estimate_line_p_{project_id.hex}"
        analyse(connection, nodes, lines, f"cost_structure_p_{project_id.hex}")
        mark_around(connection, revision_id, "V1")
        structure_id = uuid4()
        connection.execute(insert_revision(project_id, id=later))
        connection.execute(insert_structure(project_id, later, id=structure_id))
        insert_task(connection, project_id, later, structure_id)
        mark_around(connection, later, "V2")
    with stage.database.transaction() as session:
        set_on(session)
        with (
            generic_plans(stage.database.engine, "FROM node") as plans,
            heard(stage.database.engine) as sent,
        ):
            assert not marked_revision_has_lines(session, project_id)
    assert not [each for each in sent if "set_config" in each]
    (read,) = plans
    of_nodes, of_lines = reads(read, nodes), reads(read, lines)
    assert of_nodes, read
    assert of_lines, read
    assert all(kind in {"Index Scan", "Index Only Scan"} for kind, _ in of_nodes), of_nodes
    assert all("revision_id = ANY" in condition for _, condition in of_nodes), of_nodes
    assert all(kind in {"Index Scan", "Index Only Scan"} for kind, _ in of_lines), of_lines


def new_items(connection: Connection, project_id: UUID, number: int) -> list[UUID]:
    """Write a work package of so many order items in a project; give the order items."""
    package, items = uuid4(), [uuid4() for _ in range(number)]
    element = {"project_id": project_id, **STAMP}
    connection.execute(insert(WorkPackage).values(id=package, label="Lot", position=1, **element))
    for position, item in enumerate(items):
        connection.execute(
            insert(OrderItem).values(
                id=item,
                work_package_id=package,
                label=f"Poste {position}",
                position=position,
                **element,
            )
        )
    return items


@pytest.mark.story("US-5400")
def test_the_tasks_that_bear_an_element_are_read_by_its_index_under_no_setting(
    api: ContractClient, stage: Scene
) -> None:
    # The project named, one partition is asked, and an element has one task of a structure at most:
    # the average the planner expects of an element it does not know is a few tasks, never the
    # partition. The order item ``missed`` is borne by a task written after the analysis; the tasks
    # are read by the index of the order items, their nodes by their key, the settings of the
    # planner as the session has them.
    revision = opened(api, stage)
    revision_id = UUID(revision["revision_id"])
    with stage.owner.begin() as connection:
        project_id, main = main_structure(connection, revision_id)
        *held, missed, free = new_items(connection, project_id, 5)
        fill(connection, Place(project_id, revision_id, main), [*held, *[None] * SAMPLED])
        tasks, nodes = f"task_p_{project_id.hex}", f"node_p_{project_id.hex}"
        analyse(connection, tasks, nodes)
        rank = len(held) + SAMPLED + 1
        insert_task(connection, project_id, revision_id, main, rank=rank, order_item_id=missed)
    mark(stage, revision)
    with stage.database.transaction() as session:
        set_on(session)
        with (
            generic_plans(stage.database.engine, "JOIN task ON") as plans,
            heard(stage.database.engine) as sent,
        ):
            cited = [
                work_breakdown_item_cited(session, project_id, each)
                for each in (held[0], missed, free)
            ]
    assert cited == [True, True, False]
    assert not [each for each in sent if "set_config" in each]
    assert len(plans) == len(cited)
    for plan in plans:
        of_tasks, of_nodes = reads(plan, tasks), reads(plan, nodes)
        assert of_tasks, plan
        assert of_nodes, plan
        assert all(kind == "Bitmap Heap Scan" for kind, _ in of_tasks), of_tasks
        assert all("order_item_id = $" in condition for _, condition in of_tasks), of_tasks
        assert all(kind in {"Index Scan", "Index Only Scan"} for kind, _ in of_nodes), of_nodes
        assert all("id = task" in condition for _, condition in of_nodes), of_nodes


def test_what_the_session_left_to_write_is_not_written_under_the_settings_of_the_block(
    stage: Scene,
) -> None:
    # Flushed by the statement of the block, it would be written under them, and the keys its write
    # checks would keep, for the life of the connection, a plan made under them: the reading of the
    # settings flushes it first.
    project_id = UUID(stage.project["project_id"])
    with stage.owner.begin() as connection:
        (item,) = new_items(connection, project_id, 1)
    seen: list[str] = []

    def hear(_connection: Any, cursor: Any, statement: str, *_: Any) -> None:
        if statement.startswith("UPDATE order_item"):
            seen.append(cursor.connection.execute("SHOW enable_seqscan").fetchone()[0])

    with stage.database.transaction() as session:
        set_on(session)
        row = session.scalars(select(OrderItem).where(OrderItem.id == item)).one()
        row.label = "Poste renommé"
        event.listen(stage.database.engine, "before_cursor_execute", hear)
        try:
            with planned_with(session, BY_THE_INDEX):
                read = session.scalar(select(OrderItem.label).where(OrderItem.id == item))
        finally:
            event.remove(stage.database.engine, "before_cursor_execute", hear)
    assert (read, seen) == ("Poste renommé", ["on"])
