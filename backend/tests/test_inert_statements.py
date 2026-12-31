# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An entry of an inert cell asks the database what it serves, and nothing more (EP-40, US-5770).

The criteria of US-5770, its own. They extend those of US-2250, which hold how many trees the short
path reads (``test_inert_writes.py``, ``test_inert_reading.py``), to every statement it sends:

- the statements of the write of each inert field of a task (``INERT_TASK_FIELDS``) and of a line
  (``LINE_INERT``) are counted, one by one, from the start of the write to the body of the answer,
  with the entry of the history: a statement that comes back fails the test. What the test reads to
  choose what to enter is read before it listens; the reads of the account and of its rights,
  before the route, are not the write's: neither is counted;
- the count is the same whatever the number of tasks and that of the revisions;
- what the short path no longer reads is what it held already: the time of the task as it stands,
  the rows the history keeps, the budgeted amounts the physical progress weighs, the default
  calendar. The answer whole is compared to that of the whole path by ``test_inert_writes.py``.
"""

from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from inert_support import COLUMNS, order_item_chosen, read_of, summary_package, work_package
from nodes_support import Tree, mark, opened
from projects_support import Scene
from projects_support import scene as make_scene
from sqlalchemy.orm import Session
from test_inert_writes import listened, stacked
from test_witness_projects import PRJ_001

from waterfall.api.nodes import written_in
from waterfall.core.estimate.interface.facet import LINE_INERT
from waterfall.core.planning.counted import CountedReading
from waterfall.core.planning.entries import INERT_TASK_FIELDS
from waterfall.core.planning.interface import Place, TaskEntry, Writer, update_task_facet
from waterfall.core.planning.interface.nodes import Ground, judge_cell, judge_inert_cell
from waterfall.core.planning.snapshotting import taken
from waterfall.core.planning.tallying import tallies_of
from waterfall.core.planning.tree import read_conflicts, read_inert, read_link_rows, read_rows
from waterfall.core.resource_settings.interface import (
    CalendarFilters,
    CalendarSort,
    CalendarWindow,
    list_calendars,
    read_calendar,
    read_default_calendar,
)
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Callable

    from inert_support import Read, Writing
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.core.planning.interface import NodesWritten
    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5770")

# The statements of the write of each inert field on the witness, with the entry of the history.
STATEMENTS = {
    # In each, one tells before any lock whether a background task writes in the project (US-5410).
    "task.label": 32,
    "task.description": 32,
    # The elements of the work breakdown are locked and read once, to judge the attachment and to
    # label it; the leaf attached bears a line with a role, whose calendar is read.
    "task.order_item_id": 38,
    "task.work_package_id": 31,
    # The inscriptions are judged and replaced under their own lock.
    "task.tracking": 35,
    # A line (``updateEstimateLine``) takes the short path too.
    "estimate_line.label": 62,
    "estimate_line.payment_delay_days": 62,
    "estimate_line.subproject_id": 58,
}


def sent_by(
    database: Database, place: Place, write: Callable[[Session], NodesWritten]
) -> list[str]:
    """Give the statements a route sends to write a cell and to give its answer; roll them back."""
    with Session(database.engine) as session:
        # The connection opened and warmed first: what it asks for itself is not the write's.
        session.connection()
        try:
            with listened() as sent:
                written_in(session, place, write(session))
        finally:
            session.rollback()
    return [each.text for each in sent]


def counted_on_the_witness(
    witness: Database,
    choose: Callable[[Session, Read], Writing],
    first: Writing | None = None,
) -> list[str]:
    """Give the statements of a write on the witness, its value chosen before.

    ``first`` is a write committed before, the counted one stands on.
    """
    read = read_of(witness)
    writer = stacked(witness, read)
    if first is not None:
        with witness.transaction() as session:
            first(session, read, writer)
    # A session of its own: what it holds would spare the write a reading.
    with witness.transaction() as session:
        write = choose(session, read)
    return sent_by(witness, read.place, lambda session: write(session, read, writer))


def known(write: Writing) -> Callable[[Session, Read], Writing]:
    """Choose a write whose value nothing has to be read from the base for."""

    def choose(_session: Session, _read: Read) -> Writing:
        return write

    return choose


@pytest.mark.parametrize("field", sorted(STATEMENTS))
def test_an_inert_entry_sends_the_statements_it_serves_and_no_other(
    witness: Database, field: str
) -> None:
    # An order item is read from the base to be chosen; the other values are in what was read.
    write, _ = COLUMNS[field]
    choose = order_item_chosen if field == "task.order_item_id" else known(write)
    sent = counted_on_the_witness(witness, choose)
    assert len(sent) == STATEMENTS[field], "\n".join(sent)


def test_a_work_package_posed_on_a_summary_sends_the_statements_it_serves(
    witness: Database,
) -> None:
    # ``task.work_package_id`` above withdraws a work package: posing one judges and reads it.
    sent = counted_on_the_witness(witness, known(summary_package), first=work_package)
    assert len(sent) == 35, "\n".join(sent)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def test_the_fields_counted_are_the_inert_ones() -> None:
    assert set(STATEMENTS) == INERT_TASK_FIELDS | set(LINE_INERT)


def test_the_statements_of_an_inert_entry_grow_neither_with_the_tasks_nor_with_the_revisions(
    api: ContractClient, stage: Scene
) -> None:
    def counted(tree: Tree, label: str) -> int:
        """Count the statements of a label entered on the task of this label."""
        node = next(each for each in tree.items() if each["task"]["label"] == label)
        project_id = UUID(stage.project["project_id"])
        place = Place(project_id, UUID(tree.revision["revision_id"]), UUID(tree.structure_id))
        entry = TaskEntry(
            label="Saisi", sent=frozenset({"label"}), lock_version=node["lock_version"]
        )
        writer = Writer(Act(stage.manager.user_id, utc_now()), "inert-statements")
        sent = sent_by(
            stage.database,
            place,
            lambda session: update_task_facet(session, place, UUID(node["node_id"]), entry, writer),
        )
        return len(sent)

    tree = Tree(api, stage, opened(api, stage))
    summary = tree.made("Lot")
    tree.made("Tâche", parent_id=summary["node_id"])
    few = counted(tree, "Tâche")
    for index in range(12):
        beside = tree.made(f"Récapitulative {index}")
        tree.made(f"Sœur {index}", parent_id=summary["node_id"])
        tree.made(f"Ailleurs {index}", parent_id=beside["node_id"])
    assert len(tree.items()) == 38
    assert counted(tree, "Tâche") == few
    for index in range(3):
        mark(stage, tree.revision, f"v{index}")
        tree = Tree(api, stage, opened(api, stage))
    assert len(tree.items()) == 38
    assert counted(tree, "Tâche") == few


def test_an_inert_entry_leaves_the_time_of_a_task_as_the_whole_judgement_does(
    witness: Database,
) -> None:
    # A leaf in automatic mode, one in manual mode, a milestone, a summary: the calendar and the
    # units ``judge_cell`` reads change nothing of what a label leaves of any of them.
    read = read_of(witness)
    tasks = [(each, each.task) for each in read.nodes if each.task is not None]
    states = {
        (task.is_summary, task.is_milestone, task.scheduling_mode): each for each, task in tasks
    }
    assert {summary for summary, _, _ in states} == {True, False}
    assert {milestone for _, milestone, _ in states} == {True, False}
    assert {mode for _, _, mode in states} == {"automatic", "manual"}
    place = read.place
    with witness.transaction() as session:
        tree = read_rows(session, place.project_id, place.structure_id)
        ground = Ground(session, place.project_id, tree, is_main=True)
        for node in states.values():
            entry = TaskEntry(label="Saisi", sent=frozenset({"label"}))
            whole = judge_cell(ground, node.node_id, entry)
            assert judge_inert_cell(ground, node.node_id, entry) == whole


def test_the_history_keeps_of_the_objects_a_write_holds_the_rows_as_stored(
    witness: Database,
) -> None:
    read = read_of(witness)
    place = read.place
    for node_id in {read.leaf().node_id, read.nodes[0].node_id}:
        with witness.transaction() as session:
            held = read_inert(session, place.project_id, place.structure_id, (node_id,))
            kept = taken(session, PRJ_001, (node_id,), (held.nodes, held.tasks))
            with listened() as sent:
                stored = taken(session, PRJ_001, (node_id,))
        assert kept == stored
        # The rows compared were read from the base, not from the objects again.
        assert len(sent) >= 4


def test_the_short_path_weighs_the_physical_progress_as_the_tallies_do(witness: Database) -> None:
    # The budgeted amounts summed from the lines the write read, the provisions left out, are those
    # the statement of the tallies sums: on a structure that bears provisions.
    read = read_of(witness)
    place = read.place
    with witness.transaction() as session:
        tree = read_rows(session, place.project_id, place.structure_id)
        assert tree.provisions
        links = read_link_rows(session, place.project_id, place.structure_id)
        conflicts = read_conflicts(session, place.project_id, place.structure_id)
        structure = (place, read.listed.scheduled_at, True)
        reading = CountedReading(session, structure, (tree, links, conflicts), {})
        summed = reading.earnable()
        tallied = {each: tally.earnable for each, tally in tallies_of(session, place).items()}
    assert {each: value for each, value in summed.items() if value} == {
        each: value for each, value in tallied.items() if value
    }
    assert any(summed.values())


def test_the_default_calendar_read_alone_is_the_first_of_the_list(witness: Database) -> None:
    with witness.transaction() as session:
        listed = list_calendars(
            session, CalendarFilters(), CalendarSort("is_default"), CalendarWindow(1, 0)
        ).calendars[0]
        with listened() as sent:
            alone = read_default_calendar(session)
        assert alone == read_calendar(session, listed.calendar_id)
    assert alone.is_default
    assert len(sent) == 1
