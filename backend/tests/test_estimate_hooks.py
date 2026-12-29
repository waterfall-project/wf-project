# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The facet estimate line in the planning: creation, history, paste and redating (US-1490/L3).

What the planning asks of the facet the estimate registers (``FacetHooks``): the calendar of a task
intersected from the roles of its lines and the line refused that would leave it without an hour
(``calendar_of``), its lines priced again once the task is redated (``reinflate``), their snapshot
and their restoration by the history (``snapshot``, ``restore``), the question of the designation
(``revisions_with_lines``). Every answer is checked against the contract; US-1560 writes here those
of the paste.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from estimate_support import YEAR, Costing, Lines, add_role, costing, task_in
from history_support import delete, redone, undo, undone
from nodes_support import Tree, entries, faults, opened, refusal, signed_in
from projects_support import PROJECTS, Person, Scene
from projects_support import scene as make_scene
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from waterfall.core.estimate import writing
from waterfall.core.estimate.entries import LineEntry
from waterfall.core.estimate.reading import totals_of
from waterfall.core.estimate.recalling import remembering
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import BearingTask, FacetWrite, WorkInstant, facets
from waterfall.core.planning.tables import Task
from waterfall.core.revisions.interface import mark_revision
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def stage(
    api: ContractClient,
    owner: Engine,
    database: Database,
    realm: TestRealm,
) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


@pytest.fixture
def lines(tree: Tree) -> Lines:
    """Give the lines of the main structure."""
    return Lines(tree)


@pytest.fixture
def who(stage: Scene, realm: TestRealm) -> Person:
    """Give a contributor of the project whose token carries a session of sign-in."""
    return signed_in(stage, realm)


def worked(role: UUID, **line: Any) -> dict[str, Any]:
    """Give a labour line of a role: one person for ten hours, unless said."""
    return {"quantity": "1", "resource_role_id": str(role), "hours": "10", **line}


def marked(stage: Scene, revision: dict[str, Any], name: str) -> None:
    """Mark a revision under a name by the transaction of the worker (US-0970)."""
    with (
        logging_context(correlation_id="marking"),
        Session(stage.owner) as session,
        session.begin(),
    ):
        mark_revision(session, UUID(revision["revision_id"]), name, None, Act(None, utc_now()))


def stored(stage: Scene) -> int:
    """Count the lines the base keeps."""
    with stage.database.transaction() as session:
        return session.scalar(select(func.count()).select_from(EstimateLine)) or 0


def test_the_estimate_registers_the_facet_of_its_lines_in_the_planning() -> None:
    # How EP-07 extends the planning (``register_facet``), a detail of the realization which
    # reprises no Vérif: the hooks of the kind ``estimate_line``, registered at the import of the
    # interface of the estimate; no other module registers a facet.
    assert list(facets()) == ["estimate_line"]


# --- The calendar of a task --------------------------------------------------------------------


@pytest.mark.requirement("WF-PLA-0010-A")
def test_a_task_is_planned_on_the_fewest_hours_its_roles_work_each_day(
    stage: Scene, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # « Une tâche dont les deux rôles travaillent huit et six heures le lundi est planifiée sur six
    # heures ce jour-là. » The task is redated at the creation of the second line.
    task = tree.made("Câblage")
    short = add_role(stage.database, "MONT", (6, 8, 8, 8, 8, 0, 0))
    first = lines.made(task, **worked(costs.role))
    [above] = first["ancestors"]
    assert above["task"]["calendar_hours"]["monday"] == "8"
    second = lines.made(task, **worked(short))
    [bearer] = second["ancestors"]
    assert bearer["task"]["calendar_hours"]["monday"] == "6"
    assert bearer["task"]["calendar_id"] is None
    assert bearer["task"]["finish"] == {"date": "2026-11-03", "hours": "2"}
    assert [each["node_id"] for each in second["rescheduled"]] == [task["node_id"]]


@pytest.mark.requirement("WF-PLA-0010-A")
def test_a_role_that_would_leave_its_task_without_an_hour_is_refused_naming_the_roles(
    stage: Scene, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # « L'ajout, à une tâche dont un rôle travaille du lundi au vendredi, d'une ligne d'un rôle qui
    # ne travaille que le week-end est refusé en nommant les deux rôles, et la tâche reste
    # inchangée. » At the creation and at the role changed.
    task = tree.made("Câblage")
    weekend = add_role(stage.database, "WE", (0, 0, 0, 0, 0, 8, 8))
    node = lines.made(task, **worked(costs.role))["nodes"][0]
    before = tree.node(task["node_id"])
    idle = (
        422,
        "TASK_WITHOUT_WORKING_HOURS",
        {
            "resource_roles": [
                {"resource_role_id": str(costs.role), "code": "ING", "label": "Ingénieur"},
                {"resource_role_id": str(weekend), "code": "WE", "label": "Rôle WE"},
            ],
            "tasks": [
                {
                    "project_id": stage.project["project_id"],
                    "node_id": task["node_id"],
                    "label": "Câblage",
                }
            ],
        },
    )
    created = {"kind": "estimate_line", "parent_id": task["node_id"]}
    sent = {**created, "estimate_line": worked(weekend)}
    headers = tree.stage.manager.headers
    assert refusal(tree.api.post(f"{tree.path}/nodes", headers=headers, json=sent)) == idle
    second = lines.made(task, **worked(costs.role, label="Second"))["nodes"][0]
    path = f"{tree.path}/nodes/{second['node_id']}/estimate-line"
    changed = {"lock_version": second["lock_version"], "resource_role_id": str(weekend)}
    assert refusal(tree.api.patch(path, headers=headers, json=changed)) == idle
    after = tree.node(task["node_id"])
    kept = ("start", "finish", "calendar_id", "calendar_hours")
    assert [after["task"][name] for name in kept] == [before["task"][name] for name in kept]
    assert after["lock_version"] == before["lock_version"]
    assert tree.node(node["node_id"])["estimate_line"]["resource_role_id"] == str(costs.role)


@pytest.mark.requirement("WF-PLA-0010-A")
def test_the_hours_of_a_task_are_judged_when_the_role_of_its_line_changes_only(
    stage: Scene, tree: Tree, lines: Lines, costs: Costing, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A modification that keeps the role of its line does not judge the hours of the task again: a
    # calendar changed since cannot make the judgment refuse it. Counted where the line is written.
    task = tree.made("Câblage")
    node = lines.made(task, **worked(costs.role))["nodes"][0]
    short = add_role(stage.database, "MONT", (4, 4, 4, 4, 4, 0, 0))
    judged: list[UUID] = []
    real = writing.judge_working_hours

    def counting(session: Session, held: Any, role_id: UUID, earlier: Any = None) -> None:
        judged.append(role_id)
        real(session, held, role_id, earlier)

    monkeypatch.setattr(writing, "judge_working_hours", counting)
    kept = lines.changed(node, quantity="2")
    assert judged == []
    lines.changed(kept["nodes"][0], resource_role_id=str(short))
    assert judged == [short]


@pytest.mark.requirement("WF-PLA-0010-A")
@pytest.mark.usefixtures("costs")
def test_a_task_whose_last_labour_line_goes_is_back_on_the_default_calendar(
    stage: Scene, tree: Tree, lines: Lines
) -> None:
    # « Une tâche sans ligne de main-d'œuvre est planifiée sur le calendrier par défaut. »
    task = tree.made("Câblage")
    default = tree.node(task["node_id"])["task"]["calendar_id"]
    short = add_role(stage.database, "MONT", (4, 4, 4, 4, 4, 0, 0))
    node = lines.made(task, **worked(short))["nodes"][0]
    assert tree.node(task["node_id"])["task"]["calendar_id"] != default
    gone = tree.api.delete(
        f"{tree.path}/nodes/{node['node_id']}?lock_version={node['lock_version']}",
        headers=stage.manager.headers,
    )
    assert gone.status_code == 200, gone.text
    assert tree.node(task["node_id"])["task"]["calendar_id"] == default
    assert stored(stage) == 0


# --- The redating ------------------------------------------------------------------------------


@pytest.mark.requirement("WF-DEV-0040-A")
def test_the_lines_of_a_task_redated_are_priced_again_and_given_back(
    api: ContractClient, stage: Scene, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # A task moved from one year to the next takes its lines with it: their re-estimated amount
    # and their year of consumption follow, given back in ``reinflated`` with the task that bears
    # them, which is not written.
    path = f"{PROJECTS}/{stage.project['project_id']}"
    counter = api.get(path, headers=stage.manager.headers).json()["lock_version"]
    changed = api.patch(
        path,
        headers=stage.manager.headers,
        json={"inflation_rate": "0.03", "lock_version": counter},
    )
    assert changed.status_code == 200, changed.text
    first = tree.made("Études")
    second = tree.made(
        "Exploitation",
        task=task_in(YEAR),
    )
    line = lines.made(second, **worked(costs.role))["nodes"][0]
    assert line["estimate_line"]["consumption_year"] == YEAR
    next_year = task_in(YEAR + 1)
    moved = tree.changed(
        tree.node(second["node_id"]), start=next_year["start"], finish=next_year["finish"]
    )
    assert [each["node_id"] for each in moved["nodes"]] == [second["node_id"]]
    assert moved["reinflated"] == [
        {
            "node_id": line["node_id"],
            "budgeted_amount": "669.50",
            "reestimated_amount": "669.50",
            "consumption_year": YEAR + 1,
        }
    ]
    assert moved["nodes"][0]["task"]["reestimated_amount"] == "669.50"
    assert first["node_id"] not in {each["node_id"] for each in moved["reinflated"]}
    assert tree.node(line["node_id"])["estimate_line"]["reestimated_amount"] == "669.50"


# --- The history -------------------------------------------------------------------------------


@pytest.mark.requirement("WF-IHM-0110-A")
def test_the_deletion_of_a_task_then_its_undoing_give_back_the_task_and_its_lines(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing, who: Person
) -> None:
    # « La suppression d'une tâche puis son annulation restituent la tâche, ses lignes et ses
    # liaisons. » The lines, by the snapshot of their facet; the links are EP-06's.
    task = tree.made("Câblage", who=who)
    labour = lines.made(task, who, **worked(costs.role))["nodes"][0]
    before = tree.node(labour["node_id"])
    deleted = delete(tree, tree.node(task["node_id"]), who)
    assert deleted.status_code == 200, deleted.text
    assert (tree.items(), stored(stage)) == ([], 0)
    body = undone(tree, who)
    assert body["undone"]["kind"] == "node_delete"
    back = tree.node(labour["node_id"])
    assert back["estimate_line"] == before["estimate_line"]
    assert back["lock_version"] == before["lock_version"] + 1
    assert tree.node(task["node_id"])["task"]["base_amount"] == "650.00"
    assert redone(tree, who)["undone"]["kind"] == "node_delete"
    assert stored(stage) == 0


@pytest.mark.requirement("WF-IHM-0110-A")
def test_a_line_changed_is_kept_by_the_history_and_brought_back_by_the_undoing(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing, who: Person
) -> None:
    task = tree.made("Câblage", who=who)
    node = lines.made(task, who, **worked(costs.role))["nodes"][0]
    assert lines.change(node, who, hours="20").status_code == 200
    *_, cell = entries(stage)
    assert (cell.kind, cell.node_ids) == ("cell", [UUID(node["node_id"])])
    assert cell.before[0]["label"] == "Câblage — Ingénieur"
    assert cell.before[0]["rows"]["facet"]["hours"] == "10.00"
    assert cell.after[0]["rows"]["facet"]["hours"] == "20.00"
    body = undone(tree, who)
    assert body["undone"] == {"kind": "cell", "node_ids": [node["node_id"]], "risk_ids": []}
    back = tree.node(node["node_id"])["estimate_line"]
    assert (back["hours"], back["base_amount"]) == ("10", "650.00")
    assert redone(tree, who)["written"]["nodes"][0]["estimate_line"]["hours"] == "20"


@pytest.mark.requirement("WF-IHM-0110-A")
def test_an_undoing_of_a_line_another_contributor_took_up_since_names_it_by_its_label(
    tree: Tree, lines: Lines, costs: Costing, who: Person
) -> None:
    # « L'annulation d'une modification qu'un autre contributeur a depuis reprise est refusée en
    # nommant l'objet en conflit. » Here a line, named by its label.
    task = tree.made("Câblage", who=who)
    node = lines.made(task, who, **worked(costs.role))["nodes"][0]
    assert lines.change(tree.node(node["node_id"]), who, hours="20").status_code == 200
    taken = lines.changed(tree.node(node["node_id"]), label="Câblage repris")
    assert taken["nodes"][0]["estimate_line"]["label"] == "Câblage repris"
    assert refusal(undo(tree, who)) == (
        409,
        "UNDO_CONFLICT",
        {"conflicting_object_id": node["node_id"], "conflicting_object_label": "Câblage repris"},
    )


# --- The designation ---------------------------------------------------------------------------


@pytest.mark.requirement("WF-CYC-0030-A")
def test_a_revision_is_designated_the_reference_once_it_bears_a_line(
    api: ContractClient, stage: Scene, tree: Tree, costs: Costing
) -> None:
    # The estimate answers the question of the lines (``revisions_with_lines``): tasks alone do not
    # make a revision designable.
    path = f"{PROJECTS}/{stage.project['project_id']}"

    def designated(revision: dict[str, Any]) -> Any:
        counter = api.get(path, headers=stage.manager.headers).json()["lock_version"]
        sent = {"revision_id": revision["revision_id"], "confirmed": True, "lock_version": counter}
        return api.put(f"{path}/reference-revision", headers=stage.manager.headers, json=sent)

    tree.made("Câblage")
    marked(stage, tree.revision, "v1.0")
    assert refusal(designated(tree.revision)) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "revision_has_tasks_and_lines"},
    )
    current = Tree(api, stage, opened(api, stage))
    task = next(item for item in current.items() if item["kind"] == "task")
    Lines(current).made(task, **worked(costs.role))
    marked(stage, current.revision, "v2.0")
    assert designated(current.revision).status_code == 200


@pytest.mark.requirement("WF-IHM-0110-A")
def test_a_write_of_a_line_refused_keeps_no_entry_of_the_history(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing, who: Person
) -> None:
    task = tree.made("Câblage", who=who)
    lines.made(task, who, **worked(costs.role))
    held = len(entries(stage))
    assert faults(lines.create(task, who, quantity="1")) == [
        ("/estimate_line/cost_category_id", "VALUE_REQUIRED", {})
    ]
    assert len(entries(stage)) == held


def test_the_figures_of_no_line_are_read_without_a_statement(stage: Scene) -> None:
    # A detail of the realization which reprises no Vérif (#3048): ``totals_of`` sends nothing to
    # the database for an empty collection, as ``rows_of`` does.
    sent: list[str] = []

    def count(*arguments: Any) -> None:
        sent.append(str(arguments[2]))

    engine = stage.owner
    event.listen(engine, "before_cursor_execute", count)
    try:
        with Session(engine) as session:
            assert totals_of(session, uuid4(), []) == {}
            assert totals_of(session, uuid4(), set()) == {}
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert sent == []


# --- A line changed under a load of lines ------------------------------------------------------


@dataclass
class Changing:
    """The lines of a task, and how a change of one is written, the statements it sends counted."""

    stage: Scene
    nodes: list[dict[str, Any]]
    revision_id: UUID
    task: dict[str, Any]
    basis_reads: list[UUID] = field(default_factory=list[UUID])
    flushes: list[int] = field(default_factory=list[int])

    def write(self, session: Session, node_id: str) -> FacetWrite:
        """Give the write of the facet of a line of the task, as the planning asks for it."""
        day = WorkInstant(date(2026, 11, 2), Decimal(0))
        bearer = BearingTask(
            UUID(self.task["node_id"]),
            self.revision_id,
            "Câblage",
            day,
            day,
            (Decimal(8),) * 5 + (Decimal(0),) * 2,
            "not_started",
            is_main=True,
        )
        return FacetWrite(
            session,
            UUID(self.stage.project["project_id"]),
            self.revision_id,
            UUID(node_id),
            bearer,
            Act(None, utc_now()),
        )

    def change(self, session: Session, node_id: str, quantity: str) -> None:
        """Change the quantity of a line, as the load of lines does."""
        entry = LineEntry(quantity=Decimal(quantity), sent=frozenset({"quantity"}))
        writing.change_line(self.write(session, node_id), entry)


@pytest.fixture
def changing(
    stage: Scene,
    tree: Tree,
    lines: Lines,
    costs: Costing,
    monkeypatch: pytest.MonkeyPatch,
) -> Changing:
    """Give three lines of a task, the reads of the basis of their revision counted."""
    task = tree.made("Câblage")
    nodes = [lines.made(task, **worked(costs.role, label=f"Ligne {n}"))["nodes"][0] for n in "123"]
    changing = Changing(stage, nodes, UUID(tree.revision["revision_id"]), task)
    real = writing.basis_of

    def counting(session: Session, project_id: UUID, revision_id: UUID) -> Any:
        changing.basis_reads.append(revision_id)
        return real(session, project_id, revision_id)

    monkeypatch.setattr(writing, "basis_of", counting)
    return changing


def flushed(changing: Changing, session: Session) -> None:
    """Count the flushes the session sends from now on, in ``changing``."""
    event.listen(session, "before_flush", lambda *_: changing.flushes.append(1))


def line_held(session: Session, node_id: str) -> tuple[Decimal, int]:
    """Read a line as the database holds it: its quantity and its counter."""
    row = session.execute(
        select(EstimateLine.quantity, EstimateLine.lock_version)
        .where(EstimateLine.node_id == UUID(node_id))
        .execution_options(populate_existing=True)
    ).one()
    return row.quantity, row.lock_version


@pytest.mark.requirement("WF-QUA-0040-A")
def test_lines_changed_under_a_load_read_their_basis_once_and_are_not_flushed_one_by_one(
    changing: Changing,
) -> None:
    # The change of a line under a load of lines (``remembering``) reads the basis of its revision
    # once for all, and writes nothing until the load asks for the set of its lines (#2716).
    with changing.stage.database.transaction() as session, remembering(session):
        flushed(changing, session)
        for number, node in enumerate(changing.nodes, start=2):
            changing.change(session, node["node_id"], str(number))
        assert changing.basis_reads == [changing.revision_id]
        assert changing.flushes == []
        session.flush()
        assert changing.flushes == [1]
    with changing.stage.database.transaction() as session:
        assert [line_held(session, node["node_id"]) for node in changing.nodes] == [
            (Decimal(2), 2),
            (Decimal(3), 2),
            (Decimal(4), 2),
        ]


@pytest.mark.requirement("WF-QUA-0040-A")
def test_a_line_changed_twice_under_a_load_keeps_both_of_its_changes(changing: Changing) -> None:
    # The lines of a load are not flushed one by one: a line changed twice must read, the second
    # time, what the first wrote and not yet flushed (#4403).
    node_id = changing.nodes[0]["node_id"]
    with changing.stage.database.transaction() as session, remembering(session):
        changing.change(session, node_id, "2")
        changing.change(session, node_id, "3")
    with changing.stage.database.transaction() as session:
        assert line_held(session, node_id) == (Decimal(3), 3)


@pytest.mark.requirement("WF-PLA-0010-A")
def test_the_hours_of_a_task_are_judged_on_the_roles_a_load_gave_its_other_lines(
    changing: Changing,
) -> None:
    # Under a load of lines, the roles the load gave the other lines of the task and did not flush
    # yet are those the hours are judged on (#4403): two lines moved to a role that works every day
    # leave the third free to take one that works the week-end only.
    database = changing.stage.database
    every_day = add_role(database, "ALL", (8, 8, 8, 8, 8, 8, 8))
    weekend = add_role(database, "WE", (0, 0, 0, 0, 0, 8, 8))
    roles = (every_day, every_day, weekend)
    with database.transaction() as session, remembering(session):
        for node, role in zip(changing.nodes, roles, strict=True):
            entry = LineEntry(resource_role_id=role, sent=frozenset({"resource_role_id"}))
            writing.change_line(changing.write(session, node["node_id"]), entry)
    with database.transaction() as session:
        held = session.scalars(
            select(EstimateLine.resource_role_id).where(
                EstimateLine.node_id.in_([UUID(node["node_id"]) for node in changing.nodes])
            )
        ).all()
    assert sorted(map(str, held)) == sorted(map(str, roles))


@pytest.mark.story("US-4780")
def test_a_role_judged_under_a_load_with_no_line_pending_does_not_flush_the_session(
    changing: Changing,
) -> None:
    # Under a load of lines, the session is flushed before the hours of a task are judged only if
    # a line is pending in it (#4403, #4677): a load that judges a role with none keeps its single
    # flush, whatever else the session holds. A line changed first is the counter-example: the same
    # judgment then flushes once.
    database = changing.stage.database
    every_day = add_role(database, "ALL", (8, 8, 8, 8, 8, 8, 8))
    project_id = UUID(changing.stage.project["project_id"])
    entry = LineEntry(resource_role_id=every_day, sent=frozenset({"resource_role_id"}))
    with database.transaction() as session, remembering(session):
        flushed(changing, session)
        # As the load reads: no autoflush, the flush before the judgment is the load's own choice.
        session.autoflush = False
        bearer = changing.write(session, changing.nodes[0]["node_id"]).bearer
        line = session.scalars(
            select(EstimateLine).where(EstimateLine.node_id == UUID(changing.nodes[1]["node_id"]))
        ).one()
        # Something else is pending, which a flush would write: only a line makes it flush.
        task_id = UUID(changing.task["node_id"])
        task = session.scalars(select(Task).where(Task.node_id == task_id)).one()
        task.label = "Câblage revu"
        writing.judged_priced(session, (project_id, bearer), entry, line)
        assert changing.flushes == []
        changing.change(session, changing.nodes[0]["node_id"], "2")
        writing.judged_priced(session, (project_id, bearer), entry, line)
        assert changing.flushes == [1]
        session.rollback()


@pytest.mark.requirement("WF-QUA-0040-A")
def test_lines_changed_outside_a_load_are_flushed_one_by_one_and_read_their_basis_each_time(
    changing: Changing,
) -> None:
    # The API writes a line at a time: each change is written when it is made, as it was before.
    with changing.stage.database.transaction() as session:
        flushed(changing, session)
        for node in changing.nodes:
            changing.change(session, node["node_id"], "2")
        assert changing.flushes == [1, 1, 1]
        assert changing.basis_reads == [changing.revision_id] * 3
