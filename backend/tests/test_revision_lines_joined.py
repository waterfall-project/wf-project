# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The readings that question the lines of a revision join them in the database (US-3070/L3b).

The own estimate of a risk is whole in the current revision, with its base: each as large as the
project (EP-30, "Entier dans la révision en cours, élagué au marquage"). The readings that count or
question the lines of a revision — the stamp of the lines the key of the indicators reads, the
categories of labour a revision employs — or of every project — the categories a line employs —
join them in the database rather than list their nodes into the service and send them back (#4912):
what they count is unchanged, an own estimate's lines among them, a base's left out (US-3050).

So do, since US-5400, the roles a project employs, whether a marked revision bears a line, and the
guard of the calendars, which reads the roles of the structures a change replays, project by
project. The criteria of the lines of a revision, written once (#5747), are tried on each kind of
structure.
"""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from amendments_support import deleted, on, opened_amendment
from estimate_support import Costing, Lines, add_role, costing, give_a_line
from nodes_support import opened
from planning_support import insert_task
from project_rows import insert_revision, insert_structure
from projects_support import Scene, create
from projects_support import scene as make_scene
from risks_support import Costed, Risks, costed
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from statements_support import heard, touching
from test_amendments_base_counted import labour

from waterfall.core.estimate.interface import calendars as guard
from waterfall.core.estimate.interface import (
    category_is_employed,
    lines_stamp,
    marked_revision_has_lines,
    roles_employed,
)
from waterfall.core.estimate.keeping import labour_categories
from waterfall.core.planning.interface import (
    line_lineages,
    lines_of_revision,
    revision_line_nodes,
    revision_lines,
)
from waterfall.core.planning.tables import Node
from waterfall.core.resource_settings.interface import CalendarChange, IdleProject, role_calendars
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Collection

    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.engine import Connection
    from support import ContractClient

    from waterfall.platform.database import Database

WIRING, WIRED = "Câblage", "Câblage MO"


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name, the labour one rated 65.00 for the year."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed(api, stage, costs)


@pytest.mark.story("US-3070")
def test_a_line_only_an_own_estimate_adds_is_counted_and_employs_its_category_its_base_neither(
    api: ContractClient, project: Costed, costs: Costing
) -> None:
    # A labour line the own estimate of a risk adds employs its category and counts in the stamp of
    # the lines of the revision; its base, which holds a copy of every line of the main structure,
    # adds none to the count.
    risks = Risks(api, project)
    project_id, revision_id = project.project_id, project.revision_id
    with project.stage.database.transaction() as session:
        before = lines_stamp(session, project_id, revision_id).count
        assert category_is_employed(session, {costs.labour}) == frozenset()
    risk = risks.declared(label="Grue")
    with project.stage.database.transaction() as session:
        declared = lines_stamp(session, project_id, revision_id).count
    tree = on(project.tree, risk["structure_id"])
    Lines(tree).made(tree.made(WIRING), **labour(costs, WIRED))
    with project.stage.database.transaction() as session:
        after = lines_stamp(session, project_id, revision_id).count
        employed = category_is_employed(session, {costs.labour, costs.material})
        labour_employed = labour_categories(session, project_id, revision_id)
    # The main structure gains the provision line, the own estimate a copy of each line before it.
    assert declared == 2 * before + 1
    assert after == declared + 1
    assert employed == {costs.labour, costs.material}
    # The labour line of the own estimate is the one that employs the category of labour: its base
    # copies it, and adds nothing to what the revision employs.
    assert labour_employed == {costs.labour}


@pytest.mark.story("US-3070")
def test_the_statement_that_asks_the_categories_of_labour_does_not_grow_with_the_nodes(
    api: ContractClient, project: Costed, costs: Costing
) -> None:
    # The lines of the revision are joined in the database: one statement, whatever their number.
    risks = Risks(api, project)
    project_id, revision_id = project.project_id, project.revision_id

    def statements() -> int:
        with (
            project.stage.database.transaction() as session,
            heard(project.stage.database.engine) as sent,
        ):
            assert labour_categories(session, project_id, revision_id) is not None
        return len(sent)

    def own_estimate_with_lines(label: str) -> None:
        tree = on(project.tree, risks.declared(label=label)["structure_id"])
        Lines(tree).made(tree.made(WIRING), **labour(costs, WIRED))

    own_estimate_with_lines("Grue")
    few = statements()
    for n in range(3):
        own_estimate_with_lines(f"Grue {n}")
    assert (few, statements()) == (1, 1)


@pytest.mark.story("US-5400")
def test_each_reading_of_the_lines_of_a_revision_keeps_the_structures_it_names(
    api: ContractClient, project: Costed
) -> None:
    # The criteria written once (#5747) keep to each reading its set: the lines out of the bases are
    # not those of the main structure alone, the amendment and the own estimate of a risk hold
    # theirs too.
    Risks(api, project).declared(label="Grue")
    opened_amendment(api, project)
    project_id, revision_id = project.project_id, project.revision_id
    asked = (project_id, revision_id)
    with project.stage.database.transaction() as session:
        held: dict[str, dict[UUID, UUID]] = {}
        for kind, node_id, lineage_id in session.execute(
            select(CostStructure.kind, Node.id, Node.lineage_id)
            .join(CostStructure, CostStructure.id == Node.structure_id)
            .where(Node.revision_id == revision_id, Node.kind == "estimate_line")
        ):
            held.setdefault(kind, {})[node_id] = lineage_id
        assert held.keys() == {"main", "amendment", "risk", "base"}
        served = held["main"] | held["amendment"] | held["risk"]
        every = served | held["base"]
        assert lines_of_revision(session, *asked) == {
            lineage: node for node, lineage in held["main"].items()
        }
        joined = {
            name: dict(session.execute(select(line_lineages(*asked, name))).all())
            for name in ("main", "bases", "every")
        }
        assert joined == {"main": held["main"], "bases": held["base"], "every": every}
        assert revision_lines(session, *asked, bases=True) == every
        assert revision_lines(session, *asked, bases=False) == served
        nodes = session.scalars(select(revision_line_nodes(*asked).c.node_id)).all()
        assert sorted(nodes) == sorted(served)


@pytest.mark.story("US-5400")
def test_the_roles_a_project_employs_and_the_lines_of_its_marked_revision_leave_the_bases_out(
    api: ContractClient, project: Costed, costs: Costing
) -> None:
    # A line only the base of an amendment still holds employs no role, and is not one a marked
    # revision bears; each question is one statement on the lines, which joins their nodes.
    engine = project.stage.database.engine
    Lines(project.tree).made(project.tree.made(WIRING), **labour(costs, WIRED))
    amendment = on(project.tree, opened_amendment(api, project))

    def employed() -> frozenset[UUID]:
        with project.stage.database.transaction() as session, heard(engine) as sent:
            roles = roles_employed(session, project.project_id)
        assert len(touching(sent, ["estimate_line"])) == len(touching(sent, ["node"])) == 1
        return roles

    def marked_with_lines() -> bool:
        with project.stage.database.transaction() as session, heard(engine) as sent:
            session.execute(
                update(Revision)
                .where(Revision.id == project.revision_id)
                .values(status="marked", marked_at=utc_now(), version_name="V1")
            )
            found = marked_revision_has_lines(session, project.project_id)
            session.rollback()
        assert len(touching(sent, ["estimate_line"])) == len(touching(sent, ["node"])) == 1
        return found

    assert employed() == {costs.role}
    assert marked_with_lines()
    for tree in (project.tree, amendment):
        for node in [each for each in tree.items() if each["parent_id"] is None]:
            deleted(tree, node["task"]["label"], project.stage.manager)
    assert employed() == frozenset()
    assert not marked_with_lines()


def marked_revision(
    connection: Connection, project_id: UUID, revision_id: UUID, *, line: bool
) -> None:
    """Write a marked revision of one task, which bears a line or not, around the service."""
    structure_id = uuid4()
    connection.execute(insert_revision(project_id, id=revision_id))
    connection.execute(insert_structure(project_id, revision_id, id=structure_id))
    task = insert_task(connection, project_id, revision_id, structure_id)
    if line:
        give_a_line(connection, task)
    connection.execute(
        update(Revision)
        .where(Revision.id == revision_id)
        .values(status="marked", marked_at=utc_now(), version_name=revision_id.hex)
    )


@pytest.mark.story("US-5400")
@pytest.mark.parametrize("bearing", [0, 1], ids=["the first bears", "the second bears"])
def test_one_marked_revision_that_bears_a_line_is_enough_wherever_it_stands(
    stage: Scene, bearing: int
) -> None:
    # Two marked revisions, one alone with a line, first or second in the order they are read in.
    project_id = UUID(stage.project["project_id"])
    with stage.owner.begin() as connection:
        for place, revision_id in enumerate(sorted((uuid4(), uuid4()))):
            marked_revision(connection, project_id, revision_id, line=place == bearing)
    with stage.database.transaction() as session:
        assert marked_revision_has_lines(session, project_id)


@pytest.mark.story("US-5400")
def test_whether_a_marked_revision_bears_a_line_is_asked_of_them_all_at_once(stage: Scene) -> None:
    # The marked revisions, then one question for them all, however many bear no line.
    project_id = UUID(stage.project["project_id"])

    def asked(revisions: int) -> int:
        with stage.owner.begin() as connection:
            for _ in range(revisions):
                marked_revision(connection, project_id, uuid4(), line=False)
        with stage.database.transaction() as session, heard(stage.database.engine) as sent:
            assert not marked_revision_has_lines(session, project_id)
        return len(sent)

    assert (asked(1), asked(5)) == (2, 2)


@pytest.mark.story("US-5400")
def test_a_role_added_to_the_calendar_while_the_guard_reads_is_judged_on_the_new_hours(
    project: Costed, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The calendar moves to the week-end. A role of that calendar, given to the task once the lines
    # of the calendar are found, shares the week-end with the other one, not its old days.
    stage = project.stage
    welding = add_role(stage.database, "SOUD", (8, 8, 8, 8, 8, 0, 0))
    painting = add_role(stage.database, "PEIN", (8, 8, 8, 8, 8, 0, 0))
    with stage.owner.begin() as connection:
        calendar = role_calendars(Session(connection), {welding})[welding]
        connection.execute(
            update(ResourceRole).where(ResourceRole.id == painting).values(calendar_id=calendar)
        )
    task = project.tree.made("Soudage")
    Lines(project.tree).made(
        task, label="Soudure", quantity="1", resource_role_id=str(welding), hours="4"
    )
    read = guard.lines_of

    def added_first(
        session: Session, project_id: UUID, tasks: Collection[UUID]
    ) -> dict[UUID, tuple[UUID, ...]]:
        Lines(project.tree).made(
            task, label="Peinture", quantity="1", resource_role_id=str(painting), hours="4"
        )
        return read(session, project_id, tasks)

    monkeypatch.setattr(guard, "lines_of", added_first)
    days = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    weekend = CalendarChange(
        calendar, dict(zip(days, map(Decimal, (0, 0, 0, 0, 0, 8, 8)), strict=True)), default=False
    )
    with stage.database.transaction() as session:
        assert guard.idle_tasks_for_role_calendar(session, weekend) == ()


@pytest.mark.story("US-5400")
def test_the_guard_of_the_calendars_reads_the_roles_of_the_structures_replayed_project_by_project(
    api: ContractClient, project: Costed
) -> None:
    # A change of the hours of a calendar asks each project the roles its structures replayed
    # employ, once, and reads the lines and the tasks of the projects concerned alone: neither a
    # line of every project at once, nor the roles again for each project judged.
    stage = project.stage
    other = replace(stage, project=create(api, stage.manager, label="B"))
    opened(api, other)
    role = add_role(stage.database, "SOUD", (8, 8, 8, 8, 8, 0, 0))
    line = {"label": "Soudure", "quantity": "1", "resource_role_id": str(role), "hours": "4"}
    with stage.database.transaction() as session:
        calendar = role_calendars(session, {role})[role]
    emptied = CalendarChange(
        calendar,
        dict.fromkeys(
            ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"),
            Decimal(0),
        ),
        default=False,
    )

    def judged(change: CalendarChange) -> tuple[tuple[IdleProject, ...], int]:
        with stage.database.transaction() as session, heard(stage.database.engine) as sent:
            idle = guard.idle_tasks_for_role_calendar(session, change)
        asked = touching(sent, ["estimate_line"])
        assert all("estimate_line.project_id = " in each for each in asked), asked
        return idle, len(asked)

    # An own estimate left to its update employs the role: nothing replayed does.
    own = on(project.tree, Risks(api, project).declared(label="Grue")["structure_id"])
    Lines(own).made(own.made("Poste de soudure"), **line)
    assert judged(emptied) == ((), 2)
    # The main structure employs it: its roles asked of the two projects, then the lines of the
    # role and the roles of their tasks, of the project concerned.
    Lines(project.tree).made(project.tree.made("Soudage"), **line)
    idle = (IdleProject(str(stage.project["label"]), None, (role,)),)
    assert judged(emptied) == (idle, 4)
    # The role named, given that calendar: its lines asked of the two projects, no role read first.
    assert judged(replace(emptied, resource_role_id=role)) == (idle, 3)
