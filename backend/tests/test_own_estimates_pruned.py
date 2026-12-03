# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The own estimate of a risk pruned at the marking, its reading, its copy (US-3070/L4).

A marked revision keeps of the own estimate of a risk only what it designates (decision of the
author of 2026-11-19): the marking reduces each own estimate whole and up to date to the nodes it
designates against its base, their ancestors and the ends of its links, what it abandons kept apart,
its base deleted, and it names the revision marked (EP-30, "L'élagage"). Its grid presents what it
designated, under its parent tasks, against the main structure of that revision; ``createRevision``
takes it up pruned, ``abandonRevision`` brings back that of the last marked revision; one out of
date at the marking — after the merge of an amendment, every one — stays whole, with its base.

On the project costed at 1 000 (``risks_support.costed``) given a line of labour of 100 hours under
``Étude``, whose own estimate adds ``Renfort``, carries the line to 130 hours and abandons
``Réalisation`` through the service; and on a project of a thousand tasks and five thousand lines,
written around the service. Every answer is checked against the contract (``ContractClient``).
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from amendments_support import listed, on, opened_amendment
from estimate_support import Costing, Lines, costing
from history_support import delete, link
from merges_support import AT_ONCE, client, merged
from nodes_support import Tree, mark
from own_estimates_support import held_lines, held_tasks
from projects_support import Scene
from projects_support import scene as make_scene
from risks_support import MAKING, STUDY, Costed, Risks, costed
from sqlalchemy import func, insert, select
from test_own_estimates_whole import ADDED, HOURS, WIRING, designated, labelled

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node, Task
from waterfall.core.revisions.interface import (
    Abandonment,
    abandonments_of,
    differential_base,
    own_estimate_state,
)
from waterfall.core.revisions.tables import CostStructure
from waterfall.worker.marking import mark as mark_task
from waterfall.worker.merge import merge
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.engine import Connection
    from support import ContractClient

    from waterfall.core.revisions.interface import OwnEstimateState
    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-3070")

# The line of ``Réalisation``, which goes with the task the own estimate abandons.
MAKING_LINE = "Fabrication"
# The project of a thousand tasks and five thousand lines: two summary tasks of 498 subtasks, each
# bearing five lines, and 17 own lines of the first summary, beside the two tasks and three lines
# of the project costed.
SUMMARIES, SUBTASKS, LINES_PER_TASK, OWN_LINES = 2, 498, 5, 17
TASKS, LINES = 1000, 5000


@pytest.fixture
def api(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
) -> ContractClient:
    """Give a client of the application that deposits its tasks in the queue of the test."""
    return client(contract, database, keycloak, realm_settings, queue)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the markings and the merges."""
    queue.prepare()
    tasks = {"structure_merge": merge, "revision_mark": mark_task}
    return Worker(database, queue, tasks, "worker", AT_ONCE)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name, the labour at 65.00 an hour."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000, and a line of labour of 100 hours under ``Étude``."""
    made = costed(api, stage, costs)
    labour = {"label": WIRING, "quantity": "1", "resource_role_id": str(costs.role), "hours": HOURS}
    made.lines.made(str(made.tasks[STUDY]), **labour)
    return made


def _state(project: Costed, structure_id: UUID | str) -> OwnEstimateState:
    """Read the state of an own estimate through the interface of the revisions."""
    with project.stage.database.transaction() as session:
        return own_estimate_state(session, project.project_id, UUID(str(structure_id)))


def _base(project: Costed, structure_id: UUID | str) -> UUID | None:
    """Read the base of an own estimate, none once pruned."""
    with project.stage.database.transaction() as session:
        return differential_base(session, project.project_id, UUID(str(structure_id)))


def _abandoned(project: Costed, structure_id: UUID | str) -> tuple[Abandonment, ...]:
    """Read what an own estimate pruned abandons."""
    with project.stage.database.transaction() as session:
        return abandonments_of(session, project.project_id, UUID(str(structure_id)))


def _lineage(project: Costed, node_id: UUID) -> UUID:
    """Read the lineage of a node."""
    with project.stage.database.transaction() as session:
        found = session.scalar(select(Node.lineage_id).where(Node.id == node_id))
    assert found is not None
    return found


def _prepared(api: ContractClient, project: Costed) -> str:
    """Declare a risk whose own estimate adds, modifies and abandons; give its own estimate."""
    risk = Risks(api, project).declared("0.5")
    designated(project, on(project.tree, risk["structure_id"]))
    return risk["structure_id"]


def _opened(api: ContractClient, project: Costed, structure_id: str) -> tuple[dict[str, Any], Tree]:
    """Open the next revision; give it, and the copy the own estimate has there."""
    opened = Risks(api, project).revision()
    tree = Tree(api, project.stage, opened)
    with project.stage.database.transaction() as session:
        lineage = session.scalar(
            select(CostStructure.lineage_id).where(CostStructure.id == UUID(structure_id))
        )
        copied = session.scalar(
            select(CostStructure.id).where(
                CostStructure.revision_id == UUID(opened["revision_id"]),
                CostStructure.lineage_id == lineage,
            )
        )
    assert copied is not None
    return opened, on(tree, str(copied))


def _marks(own: Tree) -> dict[str, str]:
    """Read the mark of each node an own estimate presents, by its label."""
    return {label: each["difference"] for label, each in labelled(own.items()).items()}


# What the own estimate of the fabric presents once pruned: what it designates, ``Étude`` its
# ancestor unchanged, ``Réalisation`` abandoned with its line — and nothing else of the project.
PRESENTED = {
    STUDY: "unchanged",
    WIRING: "modified",
    ADDED: "added",
    MAKING: "removed",
    MAKING_LINE: "removed",
}


@pytest.mark.requirement("WF-RIS-0030-A")
def test_a_marked_revision_keeps_of_an_own_estimate_only_what_it_designates(
    api: ContractClient, project: Costed
) -> None:
    # « une révision marquée ne conserve d'un devis propre que ce qu'il désigne — les tâches, les
    # liaisons et les lignes qu'il ajoute, les valeurs qu'il modifie, ce qu'il abandonne » : the
    # task it adds, the line it modifies under its task, ``Réalisation`` kept apart; no base; it
    # names the revision marked, and ``createRevision`` takes up no more of it.
    own = _prepared(api, project)
    assert _base(project, own) is not None
    mark(project.stage, {"revision_id": str(project.revision_id)})
    state = _state(project, own)
    assert (state.pruned, state.pruned_revision_id) == (True, project.revision_id)
    assert _base(project, own) is None
    assert held_tasks(project, UUID(own)) == {STUDY, ADDED}
    assert set(held_lines(project, UUID(own))) == {WIRING}
    abandoned = _abandoned(project, own)
    assert abandoned == (Abandonment(_lineage(project, project.tasks[MAKING])),)
    _, copy = _opened(api, project, own)
    copied = _state(project, copy.structure_id)
    assert (copied.pruned_revision_id, copied.up_to_date) == (project.revision_id, True)
    assert _base(project, copy.structure_id) is None
    assert held_tasks(project, UUID(copy.structure_id)) == {STUDY, ADDED}
    assert set(held_lines(project, UUID(copy.structure_id))) == {WIRING}
    assert _abandoned(project, copy.structure_id) == abandoned


@pytest.mark.requirement("WF-RIS-0030-A")
def test_the_grid_of_a_marked_revision_presents_what_the_own_estimate_designated(
    api: ContractClient, project: Costed
) -> None:
    # « dans une révision marquée, sa grille présente ce qu'il désignait — les tâches et les lignes
    # ajoutées, modifiées avec la valeur du projet en regard, abandonnées, sous leurs tâches
    # parentes — et non le projet entier ; ``createRevision`` le reprend élagué ». Its provision
    # line, moved under the task it abandons, leaves it up to date and is never presented (#4035).
    risks = Risks(api, project)
    risk = risks.declared("0.5")
    own_id = risk["structure_id"]
    designated(project, on(project.tree, own_id))
    risks.provisioned(risks.risk(risk), provision_task_id=str(project.tasks[MAKING]))
    assert _state(project, own_id).up_to_date
    mark(project.stage, {"revision_id": str(project.revision_id)})
    own = on(project.tree, own_id)
    read = labelled(own.items())
    assert _marks(own) == PRESENTED
    assert "reestimated_amount" in read[WIRING]["changes"]
    assert read[WIRING]["estimate_line"]["hours"] == "130"
    assert read[WIRING]["parent_id"] == read[STUDY]["node_id"]
    assert read[MAKING_LINE]["parent_id"] == read[MAKING]["node_id"]
    assert read[MAKING]["editable_fields"] == []
    assert (read[STUDY]["changes"], read[ADDED]["changes"]) == ([], [])
    rows = [each["row_number"] for each in own.items()]
    assert rows == list(range(1, len(PRESENTED) + 1))
    # What ``difference`` keeps comes under its parent tasks, presented unchanged.
    kept = labelled(own.items("?difference=added,modified,removed"))
    assert {label: each["difference"] for label, each in kept.items()} == PRESENTED
    assert _marks(on(project.tree, own_id)) == PRESENTED
    held = next(each for each in listed(api, project) if each["structure_id"] == own_id)
    assert held["is_pruned"] is True
    # The revision opened takes it up pruned: its grid presents the same, the main structure of the
    # revision marked in regard.
    _, copy = _opened(api, project, own_id)
    assert _marks(copy) == PRESENTED
    assert labelled(copy.items())[WIRING]["estimate_line"]["hours"] == "130"


def test_abandon_revision_brings_back_the_own_estimate_of_the_last_marked_revision(
    api: ContractClient, project: Costed
) -> None:
    # « ``abandonRevision`` ramène celui de la dernière révision marquée » (WF-RIS-0020,
    # WF-REV-0100): the revision opened goes with its own estimates and their abandonments; the one
    # of the marked revision is as it was, and a revision opened again takes it up pruned again.
    own_id = _prepared(api, project)
    mark(project.stage, {"revision_id": str(project.revision_id)})
    own = on(project.tree, own_id)
    before = own.items()
    opened, copy = _opened(api, project, own_id)
    Risks(api, project).abandon(opened)
    with project.stage.database.transaction() as session:
        left = session.scalar(
            select(func.count())
            .select_from(CostStructure)
            .where(CostStructure.id == UUID(copy.structure_id))
        )
    assert left == 0
    assert own.items() == before
    assert _state(project, own_id).pruned_revision_id == project.revision_id
    _, again = _opened(api, project, own_id)
    assert _marks(again) == PRESENTED
    assert _abandoned(project, again.structure_id) == _abandoned(project, own_id)


def test_a_revision_an_amendment_marks_keeps_the_own_estimate_whole_and_out_of_date(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « une révision qu'un avenant a marquée le garde entier, en retard » : the merge writes the
    # main structure and marks in the same operation, the own estimate out of date there; the next
    # revision takes it up whole, with its base, out of date, read against its base.
    own_id = _prepared(api, project)
    amendment = opened_amendment(api, project)
    on(project.tree, amendment).made("Recette")
    task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task
    state = _state(project, own_id)
    assert (state.whole, state.up_to_date) == (True, False)
    assert _base(project, own_id) is not None
    assert "Recette" not in held_tasks(project, UUID(own_id))
    assert "Plans" in held_lines(project, UUID(own_id))
    _, copy = _opened(api, project, own_id)
    copied = _state(project, copy.structure_id)
    assert (copied.whole, copied.up_to_date) == (True, False)
    assert _base(project, copy.structure_id) is not None
    marks = _marks(copy)
    assert (marks[ADDED], marks[WIRING], marks[MAKING]) == ("added", "modified", "removed")
    assert marks["Plans"] == "unchanged"


# --- A thousand tasks and five thousand lines ----------------------------------------------------


def _row(connection: Connection, table: Any, key: Any, node_id: UUID) -> dict[str, Any]:
    """Read a row of a table by its node, as a mapping to copy."""
    found = connection.execute(select(table.__table__).where(key == node_id)).mappings().one()
    return dict(found)


def _grown(project: Costed) -> dict[str, UUID]:
    """Grow the main structure to a thousand tasks and five thousand lines, around the service.

    Copies of ``Étude`` and of its line ``Plans``, under lineages of their own: ``Lot n`` summary
    tasks of ``Tâche n.m``, each bearing ``Ligne n.m.k``, and own lines of ``Lot 1``. Give the node
    of each task and line made, by its label.
    """
    plans = _plans(project)
    with project.stage.owner.begin() as connection:
        templates = (
            _row(connection, Node, Node.id, project.tasks[STUDY]),
            _row(connection, Task, Task.node_id, project.tasks[STUDY]),
            _row(connection, Node, Node.id, plans),
            _row(connection, EstimateLine, EstimateLine.node_id, plans),
        )
        top = connection.scalar(
            select(func.max(Node.rank)).where(
                Node.structure_id == project.structure_id, Node.parent_id.is_(None)
            )
        )
        assert top is not None
        made: dict[str, UUID] = {}
        rows: tuple[list[dict[str, Any]], ...] = ([], [], [])
        for summary in range(1, SUMMARIES + 1):
            lot = _task(rows, templates, (None, top + summary), f"Lot {summary}")
            made[f"Lot {summary}"] = lot
            for each in range(1, SUBTASKS + 1):
                label = f"Tâche {summary}.{each}"
                task = _task(rows, templates, (lot, each), label)
                made[label] = task
                for line in range(1, LINES_PER_TASK + 1):
                    named = f"Ligne {summary}.{each}.{line}"
                    made[named] = _line(rows, templates, (task, line), named)
        for line in range(1, OWN_LINES + 1):
            _line(rows, templates, (made["Lot 1"], line), f"Ligne 1.{line}")
        nodes, tasks, lines = rows
        connection.execute(insert(Node), nodes)
        connection.execute(insert(Task), tasks)
        connection.execute(insert(EstimateLine), lines)
    return made


def _plans(project: Costed) -> UUID:
    """Give the node of the line ``Plans`` of the main structure."""
    with project.stage.database.transaction() as session:
        found = session.scalar(
            select(EstimateLine.node_id)
            .join(Node, Node.id == EstimateLine.node_id)
            .where(Node.structure_id == project.structure_id, EstimateLine.label == "Plans")
        )
    assert found is not None
    return found


def _task(
    rows: tuple[list[dict[str, Any]], ...],
    templates: tuple[dict[str, Any], ...],
    place: tuple[UUID | None, int],
    label: str,
) -> UUID:
    """Add the rows of a task copied from its template, at its place; give its node."""
    parent, rank = place
    node_id = uuid4()
    rows[0].append({**templates[0], "id": node_id, "lineage_id": node_id, "parent_id": parent})
    rows[0][-1]["rank"] = rank
    rows[1].append({**templates[1], "node_id": node_id, "label": label})
    return node_id


def _line(
    rows: tuple[list[dict[str, Any]], ...],
    templates: tuple[dict[str, Any], ...],
    place: tuple[UUID, int],
    label: str,
) -> UUID:
    """Add the rows of a line copied from its template, under its task; give its node."""
    parent, rank = place
    node_id = uuid4()
    node = {**templates[2], "id": node_id, "lineage_id": node_id, "parent_id": parent}
    node["rank"] = rank
    rows[0].append(node)
    rows[2].append({**templates[3], "node_id": node_id, "label": label})
    return node_id


def _held(project: Costed, structure_id: UUID, lineage: UUID) -> dict[str, Any]:
    """Read the node of a lineage in a structure as a write names it: its node and its counter."""
    with project.stage.database.transaction() as session:
        row = session.execute(
            select(Node.id, Node.lock_version).where(
                Node.structure_id == structure_id, Node.lineage_id == lineage
            )
        ).one()
    return {"node_id": str(row[0]), "lock_version": row[1]}


def _counted(project: Costed, structure_id: UUID) -> tuple[int, int]:
    """Count the tasks and the lines a structure holds."""
    with project.stage.database.transaction() as session:
        rows = session.execute(
            select(Node.kind, func.count())
            .where(Node.structure_id == structure_id)
            .group_by(Node.kind)
        ).all()
    held = {str(kind): int(count) for kind, count in rows}
    return held.get("task", 0), held.get("estimate_line", 0)


@pytest.mark.requirement("WF-RIS-0030-A")
def test_a_thousand_tasks_and_five_thousand_lines_leave_only_what_a_risk_designates(
    api: ContractClient, project: Costed
) -> None:
    # « Sur un projet de mille tâches et cinq mille lignes, le marquage d'une révision dont un
    # risque ajoute deux tâches et modifie une ligne n'y laisse, pour son devis propre, que ces
    # nœuds, leurs ancêtres et les extrémités de leurs liaisons, et ``createRevision`` n'en reprend
    # pas davantage » : the second task added follows ``Tâche 2.7``, the line ``Ligne 1.5.3``
    # modified; what stays is the two tasks, ``Tâche 2.7`` and its summary ``Lot 2``, the line,
    # its task ``Tâche 1.5`` and its summary ``Lot 1`` — six tasks and a line.
    made = _grown(project)
    total = (TASKS, LINES)
    assert _counted(project, project.structure_id)[0] == total[0]
    risk = Risks(api, project).declared("0.5")
    own_id = UUID(risk["structure_id"])
    own = on(project.tree, risk["structure_id"])
    own.made("Renfort A")
    second = own.made("Renfort B")
    end = _held(project, own_id, made["Tâche 2.7"])
    answer = link(own, second, project.stage.manager, end)
    assert answer.status_code == 200, answer.text
    line = _held(project, own_id, made["Ligne 1.5.3"])
    Lines(own).changed(line, unit_disbursement="650.00")
    assert _counted(project, own_id)[1] == total[1]
    mark(project.stage, {"revision_id": str(project.revision_id)})
    assert held_tasks(project, own_id) == {
        "Renfort A",
        "Renfort B",
        "Tâche 2.7",
        "Lot 2",
        "Tâche 1.5",
        "Lot 1",
    }
    assert set(held_lines(project, own_id)) == {"Ligne 1.5.3"}
    assert _base(project, own_id) is None
    _, copy = _opened(api, project, str(own_id))
    assert _counted(project, UUID(copy.structure_id)) == (6, 1)
    marks = _marks(copy)
    assert (marks["Renfort A"], marks["Renfort B"]) == ("added", "added")
    assert marks["Ligne 1.5.3"] == "modified"
    assert {marks[each] for each in ("Tâche 2.7", "Lot 2", "Tâche 1.5", "Lot 1")} == {"unchanged"}


@pytest.mark.requirement("WF-RIS-0030-A")
def test_an_own_estimate_that_designates_nothing_keeps_nothing_once_pruned(
    api: ContractClient, project: Costed
) -> None:
    # Two risks prepared each alone, both up to date at the marking: each pruned to what it
    # designates, the second, which designates nothing, to no node, its grid empty.
    risks = Risks(api, project)
    first = risks.declared("0.5", "Premier")
    designated(project, on(project.tree, first["structure_id"]))
    second = risks.declared("0.2", "Second")
    mark(project.stage, {"revision_id": str(project.revision_id)})
    assert [_state(project, each["structure_id"]).pruned for each in (first, second)] == [
        True,
        True,
    ]
    assert held_tasks(project, UUID(first["structure_id"])) == {STUDY, ADDED}
    assert held_tasks(project, UUID(second["structure_id"])) == set()
    assert _abandoned(project, second["structure_id"]) == ()
    assert on(project.tree, second["structure_id"]).items() == []


@pytest.mark.requirement("WF-RIS-0030-A")
def test_a_summary_kept_as_the_end_of_a_link_is_presented_unchanged_once_pruned(
    api: ContractClient, project: Costed
) -> None:
    # #5523: in the main structure, the summary ``Lot`` spans ``Pose``, of two days, and
    # ``Reprise``, of five; the own estimate abandons ``Reprise`` and links the task it adds after
    # ``Lot``. Pruned, it keeps ``Lot`` — the end of its link, the parent of what it abandons —
    # without ``Pose``, which it does not designate: a leaf there, its duration that of ``Pose``
    # alone, which the own estimate computed. ``Lot`` is presented
    # unchanged, its derived fields — duration, dates — not compared with those the main structure
    # computed, in the marked revision and in its copy.
    tree, who = project.tree, project.stage.manager
    lot = tree.made("Lot")
    for label, days in (("Pose", "2"), ("Reprise", "5")):
        duration = {"value": days, "unit": "d"}
        tree.made(label, parent_id=lot["node_id"], task={"duration": duration})
    risk = Risks(api, project).declared("0.5")
    own_id = risk["structure_id"]
    own = on(project.tree, own_id)
    added = own.made(ADDED)
    answer = link(own, added, who, labelled(own.items())["Lot"])
    assert answer.status_code == 200, answer.text
    gone = delete(own, labelled(own.items())["Reprise"], who)
    assert gone.status_code == 200, gone.text
    mark(project.stage, {"revision_id": str(project.revision_id)})
    assert held_tasks(project, UUID(own_id)) == {"Lot", ADDED}
    read = labelled(on(project.tree, own_id).items())
    assert (read["Lot"]["difference"], read["Lot"]["changes"]) == ("unchanged", [])
    assert (read[ADDED]["difference"], read["Reprise"]["difference"]) == ("added", "removed")
    _, copy = _opened(api, project, own_id)
    copied = labelled(copy.items())
    assert (copied["Lot"]["difference"], copied["Lot"]["changes"]) == ("unchanged", [])
