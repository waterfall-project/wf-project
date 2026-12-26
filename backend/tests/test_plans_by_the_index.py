# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A question put to every partition is answered by its indexes, whatever was sampled (US-5520).

A statement that names no project puts its equality to the partition of each, and the planner
estimates the rows of a value it does not know by the average over the values the analysis sampled:
it may read whole a partition that holds none (#7344; sql.md, « Une égalité paramétrée sur toutes
les partitions »). Each question held to its indexes (``planned_with``) is asked here of a partition
analysed before the value was written, so that its sample misses it: the generic plan of the
statement the service sends, explained on the connection and under the settings it is sent with,
reads the partition by an index, on the value; the settings are given back after it, and the answer
is the right one. The third such question, ``category_is_employed``, is tried the same way in
``test_category_employment`` (#7341).
"""

import json
import re
from contextlib import contextmanager
from itertools import count
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from nodes_support import mark, opened
from planning_support import insert_task, main_structure
from project_rows import STAMP, amendment_rows
from projects_support import scene as make_scene
from sqlalchemy import event, func, insert, select, text, true

from waterfall.core.planning.interface import generate_skeleton, work_breakdown_item_cited
from waterfall.core.planning.writing import Place, Writer
from waterfall.core.projects.tables import OrderItem, WorkPackage
from waterfall.core.revisions.tables import CostStructure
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

# The settings of the planner a question held to its indexes changes, whichever it is.
SETTINGS = ("jit", "enable_seqscan", "enable_bitmapscan", "enable_hashjoin", "enable_mergejoin")
# The tasks of the partition analysed: enough for its statistics to count its values.
SAMPLED = 40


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


def settings_of(session: Session) -> set[str | None]:
    """Give the values of the settings of ``SETTINGS`` in the transaction of the session."""
    return {session.scalar(select(func.current_setting(name))) for name in SETTINGS}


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


def test_the_skeleton_asks_whether_a_structure_has_a_task_by_the_index_of_the_structures(
    api: ContractClient, stage: Scene
) -> None:
    # A criterion of US-5520 (#7344): the main structure, whose task is written after the analysis,
    # is a value the sample of the partition misses.
    revision_id = UUID(opened(api, stage)["revision_id"])
    with stage.owner.begin() as connection:
        project_id, main = main_structure(connection, revision_id)
        base, amendment = amendment_rows(project_id, revision_id, "Avenant")
        connection.execute(insert(CostStructure).values(**base))
        connection.execute(insert(CostStructure).values(**amendment))
        sampled = amendment["id"]
        assert isinstance(sampled, UUID)
        for rank in range(1, SAMPLED + 1):
            insert_task(connection, project_id, revision_id, sampled, rank=rank)
        partition = f"node_p_{project_id.hex}"
        analyse(connection, partition)
        insert_task(connection, project_id, revision_id, main)
    writer = Writer(Act(stage.manager.user_id, utc_now()), None)
    with stage.database.transaction() as session:
        set_on(session)
        with (
            generic_plans(stage.database.engine, "SELECT EXISTS (SELECT * \nFROM node") as plans,
            pytest.raises(ConflictError) as refused,
        ):
            generate_skeleton(session, Place(project_id, revision_id, main), writer)
        assert settings_of(session) == {"on"}
    assert refused.value.params == {"missing_condition": "main_structure_without_tasks"}
    assert len(plans) == 1
    read = reads(plans[0], partition)
    assert read, plans
    assert all(kind in {"Index Scan", "Index Only Scan"} for kind, _ in read), read
    assert all("structure_id = $1" in condition for _, condition in read), read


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


def test_the_tasks_that_bear_an_element_are_asked_by_its_index_and_their_nodes_by_their_key(
    api: ContractClient, stage: Scene
) -> None:
    # A criterion of US-5520 (#7344): the order item ``missed`` is borne by a task written after
    # the analysis; the nodes, joined to the tasks found, are reached one by one, never read whole.
    ranks = count(1)
    revision = opened(api, stage)
    revision_id = UUID(revision["revision_id"])
    with stage.owner.begin() as connection:
        project_id, main = main_structure(connection, revision_id)
        *held, missed, free = new_items(connection, project_id, 5)

        def bear(item: UUID | None) -> None:
            rank = next(ranks)
            insert_task(connection, project_id, revision_id, main, rank=rank, order_item_id=item)

        for item in [*held, *[None] * SAMPLED]:
            bear(item)
        tasks, nodes = f"task_p_{project_id.hex}", f"node_p_{project_id.hex}"
        analyse(connection, tasks, nodes)
        bear(missed)
    mark(stage, revision)
    # The settings the question is sent under, each held by name: the plan of a partition as small
    # as this one does not change when the hash or the merge join is left to the planner.
    names = ("jit", "enable_seqscan", "enable_hashjoin", "enable_mergejoin")
    sent_under: list[tuple[str, ...]] = []

    def hear(_connection: Any, cursor: Any, statement: str, *_: Any) -> None:
        if "JOIN task ON" in statement:
            shown = (cursor.connection.execute(f"SHOW {name}").fetchone()[0] for name in names)
            sent_under.append(tuple(shown))

    with stage.database.transaction() as session:
        set_on(session)
        event.listen(stage.database.engine, "before_cursor_execute", hear)
        try:
            with generic_plans(stage.database.engine, "JOIN task ON") as plans:
                cited = [
                    work_breakdown_item_cited(session, each) for each in (held[0], missed, free)
                ]
        finally:
            event.remove(stage.database.engine, "before_cursor_execute", hear)
        assert settings_of(session) == {"on"}
    assert cited == [True, True, False]
    assert sent_under == [("off", "off", "off", "off")] * len(cited)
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
