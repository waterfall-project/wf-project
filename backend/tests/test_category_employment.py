# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""« Cette catégorie est-elle employée ? » en une requête (US-2990/L5, #4486).

``category_is_employed`` answers for every category asked at once: an ``EXISTS`` by category on the
lines that name it and that no base of a differential holds. A line of any revision employs, the
marked ones included; a line of a base alone employs nothing (US-3050). The number of statements it
sends does not depend on the number of projects whose lines employ the categories.
"""

import re
from itertools import count
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from estimate_support import Bearer, LineReference, insert_line
from nodes_support import mark
from opening_support import opened_revision
from planning_support import insert_task, main_structure
from project_rows import base_row, structure_row
from projects_support import PROJECTS, Scene
from projects_support import create as create_project
from projects_support import scene as make_scene
from sqlalchemy import Text, event, func, insert, literal, literal_column, select, text, true
from sqlalchemy.exc import DataError
from statements_support import heard

from waterfall.core.cost_settings.interface import (
    CostCategoryDraft,
    category_is_employed,
    create_cost_category,
)
from waterfall.core.cost_settings.tables import CostType
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.audit import Act
from waterfall.platform.database import planned_with, utc_now

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

# A rank of its own for each task, which a structure holds one by rank.
RANKS = count(1)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def new_revision(api: ContractClient, stage: Scene, project_id: str) -> dict[str, str]:
    """Open the current revision of a project, as its manager does."""
    return opened_revision(api, f"{PROJECTS}/{project_id}/revisions", stage.manager.headers)


def new_category(stage: Scene, code: str) -> UUID:
    """Add a category of labour to the reference."""
    with stage.database.transaction() as session:
        nature = session.scalars(select(CostType.id).where(CostType.code == "MO")).one()
        draft = CostCategoryDraft(code, code, f"64{code[-4:]}", nature)
        return create_cost_category(session, draft, Act(None, utc_now())).cost_category_id


def employ(stage: Scene, revision_id: UUID, category: UUID, *, in_base: bool = False) -> None:
    """Write a line that names the category, in the main structure of a revision or in a base."""
    with stage.owner.begin() as connection:
        role = connection.scalars(select(ResourceRole.id).where(ResourceRole.code == "ING")).one()
        project_id, structure_id = main_structure(connection, revision_id)
        if in_base:
            base = base_row(project_id, revision_id)
            differential = structure_row(
                project_id, revision_id, kind="amendment", label="Avenant", base_id=base["id"]
            )
            connection.execute(insert(CostStructure).values(**base))
            connection.execute(insert(CostStructure).values(**differential))
            structure_id = base["id"]
        assert isinstance(structure_id, UUID)
        task = insert_task(connection, project_id, revision_id, structure_id, rank=next(RANKS))
        reference = LineReference(uuid4(), category, uuid4(), uuid4(), role)
        insert_line(connection, Bearer(project_id, revision_id, structure_id, task), reference)


def employed(stage: Scene, asked: list[UUID]) -> frozenset[UUID]:
    """Ask which of the categories a line employs, as the cost settings do."""
    with stage.database.transaction() as session:
        return category_is_employed(session, asked)


@pytest.mark.requirement("WF-REF-0040-A")
def test_a_line_of_a_marked_revision_employs_and_a_line_of_a_base_alone_employs_nothing(
    api: ContractClient, stage: Scene
) -> None:
    # « Le rattachement d'une catégorie employée à une nature d'un autre type est refusé » : a line
    # of any revision employs, the marked ones included; a line of the base of a differential, which
    # no operation serves, employs nothing (US-3050, US-2990/L5).
    project_id = stage.project["project_id"]
    in_marked, in_current, in_base, free = (new_category(stage, f"MO-10{n}") for n in range(4))
    marked = new_revision(api, stage, project_id)
    employ(stage, UUID(marked["revision_id"]), in_marked)
    mark(stage, marked)
    current = UUID(new_revision(api, stage, project_id)["revision_id"])
    employ(stage, current, in_current)
    employ(stage, current, in_base, in_base=True)
    asked = [in_marked, in_current, in_base, free]
    assert employed(stage, asked) == {in_marked, in_current}
    assert employed(stage, [in_base, free]) == frozenset()
    assert employed(stage, []) == frozenset()


@pytest.mark.requirement("WF-REF-0040-A")
def test_a_category_a_base_and_a_main_structure_both_hold_is_employed(
    api: ContractClient, stage: Scene
) -> None:
    # « Le rattachement d'une catégorie employée […] est refusé » : the line of the base does not
    # hide the line of the main structure that names the same category (US-3050, US-2990/L5).
    revision = UUID(new_revision(api, stage, stage.project["project_id"])["revision_id"])
    both = new_category(stage, "MO-110")
    employ(stage, revision, both, in_base=True)
    assert employed(stage, [both]) == frozenset()
    employ(stage, revision, both)
    assert employed(stage, [both]) == {both}


@pytest.mark.requirement("WF-REF-0040-A")
def test_the_statements_that_ask_which_categories_are_employed_do_not_grow_with_the_projects(
    api: ContractClient, stage: Scene
) -> None:
    # A criterion of US-2990/L5 (#4486): where the answer read every line and asked the bases of
    # each project, the statements grew with the projects that employ the categories; now they are
    # the same — one — whatever their number.
    categories = [new_category(stage, f"MO-12{n}") for n in range(3)]

    def statements() -> int:
        with heard(stage.database.engine) as sent:
            assert employed(stage, categories) == set(categories)
        # Those that read the lines: the settings of the planner around them are not (#7339).
        return len([statement for statement in sent if "estimate_line" in statement])

    def employing_project() -> None:
        project = create_project(api, stage.manager, label="Employeur")
        revision = UUID(new_revision(api, stage, project["project_id"])["revision_id"])
        for category in categories:
            employ(stage, revision, category)
            employ(stage, revision, category, in_base=True)

    employing_project()
    few = statements()
    for _ in range(3):
        employing_project()
    assert (few, statements()) == (1, 1)


@pytest.mark.requirement("WF-REF-0040-A")
def test_the_question_keeps_the_fence_that_stops_the_planner_from_joining_every_line(
    stage: Scene,
) -> None:
    # US-2990/L5 (#4486): without ``OFFSET 0`` behind the lines of the category the planner folds
    # the subquery into a hash join of all the lines, which fills the disk; the fence is in the SQL.
    asked = new_category(stage, "MO-130")
    sent: list[tuple[str, Any]] = []

    def hear(_connection: Any, _cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        sent.append((statement, parameters))

    event.listen(stage.database.engine, "before_cursor_execute", hear)
    try:
        employed(stage, [asked])
    finally:
        event.remove(stage.database.engine, "before_cursor_execute", hear)
    # The driver sends the offset as a parameter: find the one the statement names, and its value.
    offsets = [
        parameters[named.group(1)]
        for statement, parameters in sent
        for named in re.finditer(r"\bOFFSET %\((\w+)\)s", statement)
    ]
    assert offsets == [0], sent


@pytest.mark.requirement("WF-REF-0040-A")
def test_the_lines_of_one_project_do_not_hide_the_main_structure_of_another(
    api: ContractClient, stage: Scene
) -> None:
    # « Le rattachement d'une catégorie employée […] est refusé » : the bases are excluded by
    # project; the base of A holding a category does not hide the main structure of B (US-3050).
    only_a_base, shared = new_category(stage, "MO-140"), new_category(stage, "MO-141")
    project_a = create_project(api, stage.manager, label="Projet A")
    project_b = create_project(api, stage.manager, label="Projet B")
    revision_a = UUID(new_revision(api, stage, project_a["project_id"])["revision_id"])
    revision_b = UUID(new_revision(api, stage, project_b["project_id"])["revision_id"])
    employ(stage, revision_a, only_a_base, in_base=True)
    employ(stage, revision_a, shared, in_base=True)
    employ(stage, revision_b, shared)
    assert employed(stage, [only_a_base, shared]) == {shared}


@pytest.mark.requirement("WF-REF-0040-A")
def test_the_question_is_planned_by_the_index_without_compilation_and_gives_the_settings_back(
    api: ContractClient, stage: Scene
) -> None:
    # #7339: the plan of the question holds every partition of the lines and of the nodes; compiled,
    # or reading a whole partition where the index of the category answers at once, it took seconds
    # on the reference set where the statement runs in a fraction of one, until the statement
    # timeout cut it.
    asked = new_category(stage, "MO-150")
    revision = UUID(new_revision(api, stage, stage.project["project_id"])["revision_id"])
    employ(stage, revision, asked)
    names = ("jit", "enable_seqscan", "enable_bitmapscan")
    planned: list[tuple[str, ...]] = []

    def hear(_connection: Any, cursor: Any, statement: str, *_: Any) -> None:
        if "estimate_line" in statement:
            shown = (cursor.connection.execute(f"SHOW {name}").fetchone()[0] for name in names)
            planned.append(tuple(shown))

    with stage.database.transaction() as session:
        for name in names:
            session.execute(select(func.set_config(name, "on", true())))
        event.listen(stage.database.engine, "before_cursor_execute", hear)
        try:
            assert category_is_employed(session, [asked]) == {asked}
        finally:
            event.remove(stage.database.engine, "before_cursor_execute", hear)
        after = tuple(session.scalar(select(func.current_setting(name))) for name in names)
    assert (planned, after) == ([("off", "off", "off")], ("on", "on", "on"))


@pytest.mark.story("US-5520")
@pytest.mark.requirement("WF-REF-0040-A")
def test_the_question_reads_an_analysed_partition_of_the_lines_by_the_index_of_the_category(
    api: ContractClient, stage: Scene
) -> None:
    # #7339: the planner estimates the lines of a category in a partition by the average over the
    # categories the partition holds. Analysed, a partition whose lines name few categories is read
    # whole for each category asked — on the reference set, 3.6 million lines read for each of the
    # 50 categories of a page, past the statement timeout —; the index of the category answers at
    # once, and stops at the first line. ``missed`` is employed after the analysis: its sample does
    # not know it, as it missed a category of 182 lines there (#7344).
    project = create_project(api, stage.manager, label="Analysé")
    revision = UUID(new_revision(api, stage, project["project_id"])["revision_id"])
    held, missed, other = (new_category(stage, f"MO-16{n}") for n in range(3))
    for _ in range(12):
        employ(stage, revision, held)
    with stage.owner.begin() as connection:
        partition = connection.scalar(
            select(literal_column("tableoid::regclass::text", Text()))
            .select_from(EstimateLine)
            .where(EstimateLine.project_id == UUID(project["project_id"]))
            .limit(1)
        )
        connection.execute(text(f"ANALYZE {partition}"))
    employ(stage, revision, missed)
    plans: list[str] = []

    def hear(_connection: Any, cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        if "estimate_line" in statement:
            explained = cursor.connection.execute(f"EXPLAIN {statement}", parameters)
            plans.extend(row[0] for row in explained.fetchall())

    event.listen(stage.database.engine, "before_cursor_execute", hear)
    try:
        assert employed(stage, [held, missed, other]) == {held, missed}
    finally:
        event.remove(stage.database.engine, "before_cursor_execute", hear)
    read = [line for line in plans if f" on {partition} " in f"{line} "]
    assert read, plans
    assert all("Index Scan" in line for line in read), read


@pytest.mark.requirement("WF-REF-0040-A")
def test_a_block_planned_with_settings_that_raises_leaves_them_to_the_rollback(
    stage: Scene,
) -> None:
    # #7339: the block that fails is not followed by a statement that would hide its error in a
    # transaction already aborted; the rollback of a savepoint undoes the setting with the rest.
    with stage.database.transaction() as session:
        session.execute(select(func.set_config("jit", "on", true())))
        held = session.begin_nested()
        within: list[str | None] = []

        def failing() -> None:
            with planned_with(session, {"jit": "off"}):
                within.append(session.scalar(select(func.current_setting("jit"))))
                session.execute(select(literal(1) / literal(0)))

        with pytest.raises(DataError):
            failing()
        held.rollback()
        assert (within, session.scalar(select(func.current_setting("jit")))) == (["off"], "on")
