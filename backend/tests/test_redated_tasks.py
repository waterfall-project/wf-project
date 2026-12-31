# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tasks a replay redates are written by one statement (EP-40, US-5760).

``kept`` (``core/planning/dating.py``) gathers what the engine changes of the facets and writes it
by one statement, whatever the number of tasks, where the flush of the objects sent one by task.
Held here: the count of the statements; the rows, those the flush would have left, on the witness
and on each kind of write that replays the engine; the objects of the session, which hold what is
stored, are not written again, and are expired with a savepoint rolled back; the guard of a marked
revision, which refuses the statement; its plan, which reaches the partition of the project alone,
generic or not.
"""

from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from inert_support import duration, read_of
from nodes_support import Tree, opened
from planning_support import node_row, task_row
from projects_support import Scene
from projects_support import scene as make_scene
from sqlalchemy import delete, inspect, select
from sqlalchemy.dialects.postgresql.psycopg import dialect as psycopg_dialect
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError
from test_comparison import follow
from test_inert_statements import sent_by
from test_inert_writes import WHOLE, listened, replays, stacked, write_counted
from test_revision_reads_in_partition import relations
from test_subproject_guard_plans import explained
from test_witness_projects import PRJ_001, REVISION_102
from test_witness_tasks import structure_of

from waterfall.core.planning import dating
from waterfall.core.planning.dating import Replay, dated, kept, replay_of, writing_of
from waterfall.core.planning.interface import (
    ENTRIES,
    Duration,
    Place,
    TaskEntry,
    Writer,
    redo_last_undo,
    undo_last_change,
    update_task_facet,
)
from waterfall.core.planning.interface.facets import calendars_of
from waterfall.core.planning.tables import Node, Task
from waterfall.core.planning.tree import Tree as Read
from waterfall.core.planning.tree import read_tree
from waterfall.core.revisions.interface import structure_facts
from waterfall.core.revisions.tables import Revision
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from inert_support import Read as WitnessRead
    from inert_support import Writing
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.core.planning.interface import NodesWritten
    from waterfall.core.planning.scheduling import Schedule
    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5760")

REFUSED = "a row of a marked revision is never written: UPDATE refused"
COLUMNS = [each.key for each in Task.__table__.columns]


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def test_the_tasks_a_duration_redates_are_written_by_one_statement_whatever_their_number(
    api: ContractClient, stage: Scene
) -> None:
    # « les tâches qu'une saisie redate s'écrivent en un nombre d'instructions qui ne croît pas
    # avec leur nombre » : a chain of tasks under a summary, its first made longer.
    tree = Tree(api, stage, opened(api, stage))
    summary = tree.made("Lot")
    first = tree.made("Tâche 0", parent_id=summary["node_id"])

    def entered() -> tuple[int, list[str]]:
        """Give how many other tasks a duration entered on the first redates, and what it sends."""
        node = tree.node(first["node_id"])
        place = Place(
            UUID(stage.project["project_id"]),
            UUID(tree.revision["revision_id"]),
            UUID(tree.structure_id),
        )
        longer = Duration(Decimal(5), "d")
        entry = TaskEntry(
            duration=longer, sent=frozenset({"duration"}), lock_version=node["lock_version"]
        )
        writer = Writer(Act(stage.manager.user_id, utc_now()), "redated-tasks")
        answers: list[NodesWritten] = []

        def write(session: Session) -> NodesWritten:
            answers.append(update_task_facet(session, place, UUID(node["node_id"]), entry, writer))
            return answers[-1]

        sent = sent_by(stage.database, place, write)
        return len(answers[0].rescheduled), sent

    def chained(last: dict[str, Any], numbers: range) -> dict[str, Any]:
        for number in numbers:
            after = tree.made(f"Tâche {number}", parent_id=summary["node_id"])
            follow(tree, after, last)
            last = after
        return last

    last = chained(first, range(1, 3))
    few, sent_for_few = entered()
    chained(last, range(3, 30))
    many, sent_for_many = entered()
    assert (few, many) == (2, 29)
    writing = [each for each in sent_for_many if each.startswith("UPDATE task ")]
    # The duration entered, by the flush of its object, then every task it redates.
    assert [replays(each) for each in writing] == [False, True]
    assert len(sent_for_many) == len(sent_for_few)


def by_objects(
    session: Session,
    _project_id: UUID,
    tasks: Mapping[UUID, Task],
    changed: Mapping[UUID, Mapping[str, object]],
) -> None:
    """Write what a replay changes by the objects, one statement by task, as before US-5760."""
    for task_id, values in changed.items():
        for name, value in values.items():
            setattr(tasks[task_id], name, value)
    session.flush()


def digits(stored: Iterable[Mapping[UUID, tuple[Any, ...]]]) -> list[str]:
    """Give rows as text, in the order of their keys: a decimal by its digits, 8 is not 8.0."""
    return [repr(sorted(each.items())) for each in stored]


def _turned(session: Session, read: WitnessRead, writer: Writer, turn: Any) -> NodesWritten:
    place = read.place
    return turn(session, place.project_id, place.revision_id, writer, ENTRIES).written


def undo_duration(session: Session, read: WitnessRead, writer: Writer) -> NodesWritten:
    # The duration entered taken back: the tasks it redated are redated again.
    duration(session, read, writer)
    return _turned(session, read, writer, undo_last_change)


def redo_duration(session: Session, read: WitnessRead, writer: Writer) -> NodesWritten:
    undo_duration(session, read, writer)
    return _turned(session, read, writer, redo_last_undo)


TURNED: dict[str, Writing] = {
    "undoLastChange duration": undo_duration,
    "redoLastUndo duration": redo_duration,
}

# Writes of the whole path that write tasks, with how many times each sends the statement of the
# replay on the witness, none where the engine changes no task: a cell, a node created, deleted,
# moved, the structure itself, an undoing, a redoing. An undoing and a redoing send their own
# after that of each write they follow.
REPLAYED = {
    "task.duration": 1,
    "createNode task": 1,
    "deleteNode": 0,
    "moveNodes": 0,
    "updateCostStructure": 1,
    "undoLastChange deletion": 0,
    "redoLastUndo deletion": 0,
    "undoLastChange duration": 2,
    "redoLastUndo duration": 3,
    "moveNodes between two parents": 1,
    "deleteNode giving a leaf back": 2,
}


@pytest.mark.parametrize("name", REPLAYED)
def test_the_rows_and_the_answer_are_those_the_objects_wrote_one_by_one(
    witness: Database, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    # « les réponses sont inchangées », and every column of every row of the structure with them, to
    # the digits of its decimals, which an equality alone would not tell.
    write = TURNED[name] if name in TURNED else WHOLE[name][0]
    writer = stacked(witness, read_of(witness))
    _, together = write_counted(witness, monkeypatch, write, writer)
    monkeypatch.setattr(dating, "_write", by_objects)
    _, one_by_one = write_counted(witness, monkeypatch, write, writer)
    assert together.written == one_by_one.written
    assert digits(together.stored) == digits(one_by_one.stored)
    assert sum(replays(each.text) for each in together.statements) == REPLAYED[name]
    assert not any(replays(each.text) for each in one_by_one.statements)


def replayed_later(
    session: Session, structure: tuple[UUID, UUID], tree: Read | None = None
) -> tuple[Replay, Schedule]:
    """Compute a structure started a week later: nearly every task moves, nothing written yet."""
    project_id, structure_id = structure
    facts = structure_facts(session, project_id, structure_id, lock=False)
    tree = tree or read_tree(session, project_id, structure_id)
    start = facts.planning_start_on + timedelta(days=7)
    calendars = calendars_of(session, project_id, tree.tasks)
    replay = replay_of(session, (project_id, structure_id, start), tree, calendars)
    return replay, dated(session, replay)


def rows_of(session: Session, structure: tuple[UUID, UUID]) -> dict[UUID, tuple[Any, ...]]:
    """Give the rows of the tasks of a structure as stored, past the objects of the session."""
    project_id, structure_id = structure
    found = session.execute(
        select(Task.__table__).where(
            Task.project_id == project_id, Task.structure_id == structure_id
        )
    )
    return {each.node_id: tuple(each) for each in found}


def held_of(tasks: Mapping[UUID, Task]) -> dict[UUID, tuple[Any, ...]]:
    """Give what the objects of tasks hold, in the order of the columns of their rows."""
    return {
        task_id: tuple(getattr(each, name) for name in COLUMNS) for task_id, each in tasks.items()
    }


def main_of(session: Session, revision: UUID) -> tuple[UUID, UUID]:
    """Give the project of the witness and the main structure of one of its revisions."""
    return PRJ_001, structure_of(session, revision)


def test_the_objects_hold_what_is_stored_and_are_not_written_again(witness: Database) -> None:
    # An object with another field entered and not flushed yet, and one whose own duration is
    # entered, among those the replay writes: both fields are stored, and nothing is left to write.
    with Session(witness.engine) as session:
        structure = main_of(session, REVISION_102)
        replay, computed = replayed_later(session, structure)
        tasks = replay.tree.tasks
        before = held_of(tasks)
        labelled, described = list(tasks.values())[:2]
        with session.no_autoflush:
            labelled.label = "Saisi"
            described.description = "Noté"
            moved = kept(session, replay, computed)
        assert len(moved) > 100
        with listened() as sent:
            assert not any(isinstance(each, Task) for each in session.dirty)
            assert not any(inspect(each).expired_attributes for each in tasks.values())
            stored = rows_of(session, structure)
        assert not [each.text for each in sent if each.text.startswith("UPDATE task ")]
        assert digits([held_of(tasks)]) == digits([stored])
        assert (labelled.label, described.description) == ("Saisi", "Noté")
        assert stored != before
        session.rollback()


def test_a_task_not_inserted_yet_is_inserted_then_redated(witness: Database) -> None:
    with Session(witness.engine) as session:
        structure = main_of(session, REVISION_102)
        project_id, structure_id = structure
        tree = read_tree(session, project_id, structure_id)
        columns = node_row(project_id, REVISION_102, structure_id, rank=10_000)
        node_id = columns["id"]
        assert isinstance(node_id, UUID)
        with session.no_autoflush:
            node = Node(**columns)
            task = Task(**task_row(project_id, node_id, structure_id, revision_id=REVISION_102))
            # The node goes first, as every creation writes it.
            session.add(node)
            session.flush()
            session.add(task)
            whole = Read({**tree.nodes, node_id: node}, {**tree.tasks, node_id: task})
            replay, computed = replayed_later(session, structure, whole)
            assert task in session.new
            moved = kept(session, replay, computed)
        assert node_id in moved
        assert not inspect(task).modified
        assert repr(held_of({node_id: task})[node_id]) == repr(rows_of(session, structure)[node_id])
        assert task.start_date == computed.tasks[node_id].start.day
        session.rollback()


def test_a_savepoint_rolled_back_gives_the_objects_their_dates_back(witness: Database) -> None:
    # As it did when the flush wrote them: the session expires what the savepoint wrote.
    with Session(witness.engine) as session:
        structure = main_of(session, REVISION_102)
        replay, computed = replayed_later(session, structure)
        before = held_of(replay.tree.tasks)
        savepoint = session.begin_nested()
        assert kept(session, replay, computed)
        assert held_of(replay.tree.tasks) != before
        savepoint.rollback()
        assert held_of(replay.tree.tasks) == before
        session.rollback()


def test_a_task_whose_row_is_gone_fails_the_replay(witness: Database) -> None:
    with Session(witness.engine) as session:
        structure = main_of(session, REVISION_102)
        replay, computed = replayed_later(session, structure)
        gone = next(iter(computed.tasks))
        session.execute(
            delete(Task).where(Task.project_id == PRJ_001, Task.node_id == gone),
            execution_options={"synchronize_session": False},
        )
        with pytest.raises(StaleDataError, match="matched"):
            kept(session, replay, computed)
        session.rollback()


def test_a_replay_that_changes_nothing_writes_no_task(witness: Database) -> None:
    with Session(witness.engine) as session:
        structure = main_of(session, REVISION_102)
        replay, computed = replayed_later(session, structure)
        kept(session, replay, computed)
        with listened() as sent:
            assert kept(session, replay, computed) == set()
        assert not [each.text for each in sent if each.text.startswith("UPDATE")]
        session.rollback()


def test_the_tasks_of_a_marked_revision_are_refused_by_the_database(witness: Database) -> None:
    # « Elle refuse toujours l'écriture d'une révision marquée, par toute voie ».
    with Session(witness.engine) as session:
        marked = session.scalars(
            select(Revision.id)
            .where(Revision.project_id == PRJ_001, Revision.id != REVISION_102)
            .limit(1)
        ).one()
        structure = main_of(session, marked)
        before = rows_of(session, structure)
        replay, computed = replayed_later(session, structure)
        with pytest.raises(DBAPIError, match=REFUSED):
            kept(session, replay, computed)
        session.rollback()
        assert rows_of(session, structure) == before


@pytest.mark.parametrize("mode", ["force_custom_plan", "force_generic_plan"])
def test_its_plan_reaches_the_partition_of_the_project_alone(
    witness: Database, owner: Engine, mode: str
) -> None:
    # The witness holds a dozen projects, each with its partitions. The generic plan is the one a
    # connection keeps of a statement repeated: it knows neither the project nor the tasks.
    with Session(witness.engine) as session:
        tasks = read_tree(session, *main_of(session, REVISION_102)).tasks
        rows = {
            node_id: {name: getattr(task, name) for name in dating.REPLAYED}
            for node_id, task in tasks.items()
        }
    compiled = writing_of(PRJ_001, rows).compile(dialect=psycopg_dialect())
    with owner.connect() as connection:
        cursor: Any = connection.connection.cursor()
        plan = explained(cursor, str(compiled), compiled.params, mode)
        connection.rollback()
    # The table itself is the one the statement names, at the head of the plan.
    assert relations(plan) == {"task", f"task_p_{PRJ_001.hex}"}
