# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The measure of the branches: what it relays, how it decomposes, and what it leaves (US-4870).

``make measure-core ONLY=branches`` marks, merges, opens, recomposes and updates, each run in a
transaction rolled back, then reads the plans of the openings as the owner of the tables. The tool
is no requirement's: its tests cite the story whose criteria it carries, and hold it, on the
database of the tests, to leaving nothing written and to counting what each operation wrote.
"""

import importlib
import inspect
import itertools
from annotationlib import Format
from collections import Counter
from contextlib import contextmanager
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid4

import pytest
from estimate_support import costing
from occurrence_support import occurring
from projects_support import scene as make_scene
from psycopg import errors
from risks_support import Costed, costed
from sqlalchemy import event, func, select, text, update
from sqlalchemy.exc import DataError
from sqlalchemy.orm import Session

from measure.__main__ import PARTS
from measure.branches import OWN_ESTIMATE, Step, Steps, after_marking, measure_project, measures_of
from measure.branches import update as updated
from measure.explained import Explained, as_service, explaining, parse_notice
from measure.target import Target
from measure.written import (
    Rows,
    apart,
    replayed_structure,
    rows_written,
    table_rows,
    tables_written,
    timing_replays,
    written_between,
)
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import Place, redate_copy
from waterfall.core.planning.tables import Node, Task
from waterfall.core.projects.interface import Viewer
from waterfall.core.revisions.interface import MAIN, list_cost_structures
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Database
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator

    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from measure.report import Measure
    from waterfall.core.revisions.interface import RevisionCopy

pytestmark = pytest.mark.story("US-4870")

_COUNTED = (Node, Task, EstimateLine, CostStructure, Revision)


@pytest.fixture
def project(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give a project costed, its risk declared, its own estimate whole in its second revision."""
    stage = make_scene(api, owner, database, realm)
    made = costed(api, stage, costing(stage.database))
    occurring(api, made)
    return made


@pytest.fixture
def unrisked(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give a project costed, with no risk: no own estimate in any revision."""
    stage = make_scene(api, owner, database, realm)
    return costed(api, stage, costing(stage.database))


def _target(project: Costed) -> Target:
    database = project.stage.database
    manager = project.stage.manager.user_id
    with database.transaction() as session:
        revision_id = session.scalars(
            select(Revision.id).where(
                Revision.project_id == project.project_id, Revision.status == "draft"
            )
        ).one()
        structures = list_cost_structures(
            session, project.project_id, revision_id, Viewer(manager, ())
        )
    main = next(each.structure_id for each in structures if each.kind == MAIN)
    return Target(Place(project.project_id, revision_id, main), 0, manager)


def _state(database: Database) -> dict[str, Any]:
    with database.transaction() as session:
        counts = {
            table.__tablename__: session.scalar(select(func.count()).select_from(table))
            for table in _COUNTED
        }
        revisions = sorted(session.execute(select(Revision.id, Revision.status)).all())
    return {"counts": counts, "revisions": revisions}


def _named(measures: tuple[Measure, ...]) -> dict[str, Measure]:
    return {each.name: each for each in measures}


def _own_estimates(project: Costed, target: Target) -> int:
    with project.stage.database.transaction() as session:
        structures = list_cost_structures(
            session, project.project_id, target.place.revision_id, Viewer(target.manager_id, ())
        )
    return sum(1 for each in structures if each.kind == OWN_ESTIMATE)


def _role(database: Database) -> str:
    with database.transaction() as session:
        return str(session.execute(select(func.current_user())).scalar_one())


@pytest.fixture
def as_owner(owner: Engine) -> Iterator[Session]:
    """Give a session of the owner of the tables, rolled back whole at the end."""
    with Session(owner) as session:
        try:
            yield session
        finally:
            session.rollback()


def test_the_branches_are_a_part_of_the_measure() -> None:
    assert "branches" in PARTS


@pytest.mark.story("US-4890")
def test_the_branches_measured_are_relayed_decomposed_and_leave_nothing_written(
    project: Costed, owner: Engine
) -> None:
    database = project.stage.database
    target = _target(project)
    before = _state(database)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        measures = _named(measure_project(database, Database(owner), target, "P", 2))

    assert _state(database) == before
    for name in (
        "mark the current revision [P]",
        "open a revision after a marking [P]",
        "recompose an own estimate [P]",
        "open a revision after the merge of an amendment [P]",
        "recompose an own estimate pruned against its base [P]",
        "update an own estimate [P]",
        "open the grid of a whole own estimate against its base [P]",
    ):
        summary = measures[name].summary
        assert summary is not None, name
        assert summary.runs == 2, name
    opening = measures["open a revision after a marking [P]"]
    tables = {row["table"]: row for row in opening.rows if "table" in row}
    assert int(tables["node"]["inserted"]) > 0
    assert tables["revision"]["inserted"] == 1
    kinds = {row["kind"] for row in opening.rows if "kind" in row}
    assert {MAIN, OWN_ESTIMATE} <= kinds
    assert int(opening.facts["rows_in_risk_structures"]) > 0
    assert float(opening.facts["replay_main_median_ms"]) > 0
    merged = measures["open a revision after the merge of an amendment [P]"]
    # The own estimates the merge put out of date are pruned against their base, which the copy
    # takes up (US-4890): none is copied whole.
    assert int(merged.facts["rows_in_base_structures"]) > 0
    assert int(merged.facts["own_estimates_whole"]) == 0
    assert int(merged.facts["own_estimates_pruned"]) > 0
    assert not any("whole, not pruned" in note for note in merged.notes)
    # [US-4890] The wait of the first opening of its grid, relayed: the recomposition of an own
    # estimate pruned against its base, in the revision opened after the merge, copied from it.
    against_base = measures["recompose an own estimate pruned against its base [P]"]
    assert not against_base.notes
    assert int(against_base.facts["rows_written"]) > 0
    counted = _own_estimates(project, target)
    for name in (
        "mark the current revision [P]",
        "open a revision after a marking [P]",
        "open a revision after the merge of an amendment [P]",
    ):
        facts = measures[name].facts
        states = ("pruned", "whole", "consumed")
        assert sum(int(facts[f"own_estimates_{each}"]) for each in states) == counted, name
        # Every row written and left is under a structure, or outside every one.
        assert int(facts["rows_written"]) == int(facts["rows_written_in_structures"]) + int(
            facts["rows_written_outside_structures"]
        )
    assert int(opening.facts["own_estimates_pruned"]) == counted
    assert not opening.notes
    decomposed = measures["open a revision after a marking, decomposed [P]"]
    assert decomposed.summary is not None
    assert decomposed.summary.runs == 2
    triggers = {str(row["trigger"]) for row in decomposed.rows if "trigger" in row}
    assert any(name.startswith("fk ") for name in triggers)
    assert float(decomposed.facts["foreign_keys_on_node_median_ms"]) > 0
    statements = {row["statement"] for row in decomposed.rows if "statement" in row}
    assert "insert node" in statements


def test_what_is_written_is_told_by_table_the_most_written_first() -> None:
    before = {"node": (10, 0, 0), "task": (2, 1, 0)}
    after = {"node": (30, 0, 0), "task": (2, 1, 0), "estimate_line": (5, 6, 1)}

    moved = written_between(before, after)

    assert moved == {"node": (20, 0, 0), "estimate_line": (5, 6, 1)}
    assert [row["table"] for row in table_rows(moved)] == ["node", "estimate_line"]


def test_a_plan_is_counted_by_what_it_writes_and_by_the_triggers_it_fired() -> None:
    notice = (
        'duration: 12.5 ms  plan:\n{"Query Text": "INSERT", "Plan": {"Node Type": "ModifyTable", '
        '"Operation": "Insert", "Relation Name": "node", "Actual Total Time": 11.0}, '
        '"Triggers": [{"Trigger Name": "RI_ConstraintTrigger_c_1", "Constraint Name": "fk_a", '
        '"Relation": "node_p1", "Time": 4.0, "Calls": 3}, {"Trigger Name": "refuse_marked", '
        '"Relation": "node_p1", "Time": 1.5, "Calls": 3}]}'
    )
    plan = parse_notice(notice)
    assert plan is not None
    explained = Explained()

    explained.add_plan(plan, {"node_p1": "node"})
    explained.add_plan(plan, {"node_p1": "node"})

    assert explained.statements["insert node"].milliseconds == pytest.approx(22.0)
    assert explained.statements["insert node"].calls == 2
    assert explained.triggers[("fk fk_a", "node")].calls == 6
    assert explained.triggers[("refuse_marked", "node")].milliseconds == pytest.approx(3.0)


def test_a_notice_that_is_no_plan_is_left_aside() -> None:
    assert parse_notice("relation x does not exist, skipping") is None


def test_a_project_without_own_estimate_says_what_it_could_not_measure(
    unrisked: Costed, owner: Engine
) -> None:
    database = unrisked.stage.database
    target = _target(unrisked)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        measures = _named(measure_project(database, Database(owner), target, "P", 1))

    assert measures["recompose an own estimate [P]"].notes == (
        "no own estimate is pruned in the revision opened: nothing to recompose",
    )
    assert measures["update an own estimate [P]"].notes == (
        "the project has no own estimate to update",
    )
    assert measures["open the grid of a whole own estimate against its base [P]"].notes == (
        "no own estimate of the current revision is whole",
    )
    opening = measures["open a revision after a marking [P]"].facts
    assert (
        opening["own_estimates_pruned"],
        opening["own_estimates_whole"],
        opening["own_estimates_consumed"],
    ) == (0, 0, 0)


def test_a_row_an_earlier_step_wrote_counts_under_its_structure_when_written_again(
    project: Costed,
) -> None:
    target = _target(project)
    place = target.place
    database = project.stage.database
    touched = (
        update(Node)
        .where(Node.project_id == place.project_id, Node.structure_id == place.structure_id)
        .values(lock_version=Node.lock_version)
    )
    with Session(database.engine) as session:
        try:
            with apart(session):
                session.execute(touched)
            with apart(session) as since:
                before = tables_written(session)
                session.execute(touched)
                rows = rows_written(session, place.project_id, since)
                moved = written_between(before, tables_written(session))
        finally:
            session.rollback()

    nodes = moved["node"][1]
    assert nodes > 0
    assert moved["node"] == (0, nodes, 0)
    # By table and by structure, the rows written again are counted alike.
    assert dict(rows.structures) == {place.structure_id: nodes}
    assert sum(rows.structures.values()) == sum(ins + upd for ins, upd, _ in moved.values())
    assert rows.tables["node"] == nodes
    assert rows.outside == 0


def test_the_plans_of_an_opening_decomposed_are_its_own_and_the_role_is_the_services_after(
    project: Costed, as_owner: Session
) -> None:
    role = _role(project.stage.database)
    as_service(as_owner, role)
    steps = Steps(explain_as=role)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        after_marking(as_owner, _target(project), steps, opening="open")

    assert len(steps.explained) == 1
    plans = steps.explained[0]
    assert "insert node" in plans.statements
    probes = ("pg_stat_xact_user_tables", "pg_class", "pg_attribute", "measure_step", "xmin")
    assert not [text for text in plans.selected if any(each in text for each in probes)]
    assert as_owner.execute(select(func.current_user())).scalar_one() == role


@contextmanager
def _heard(engine: Engine) -> Generator[list[str]]:
    """Give the statements the engine sends while the block runs."""
    sent: list[str] = []

    def hear(_connection: object, _cursor: object, statement: str, *_rest: object) -> None:
        sent.append(statement)

    event.listen(engine, "before_cursor_execute", hear)
    try:
        yield sent
    finally:
        event.remove(engine, "before_cursor_execute", hear)


def _played(engine: Engine, target: Target, steps: Steps) -> list[str]:
    """Mark, open and recompose, then update, each in a session rolled back; give what was sent."""

    def marked(session: Session) -> None:
        after_marking(session, target, steps, opening="open")

    def brought_up_to_date(session: Session) -> None:
        updated(session, target, steps)

    with _heard(engine) as sent:
        for chain in (marked, brought_up_to_date):
            with Session(engine) as session:
                try:
                    chain(session)
                finally:
                    session.rollback()
    return sent


def _savepoints(sent: list[str], *, measure: bool = True) -> list[str]:
    """Give the savepoints the measure made, or those the service made itself (``begin_nested``)."""
    return [
        each for each in sent if "SAVEPOINT" in each.upper() and ("measure_step" in each) == measure
    ]


def test_the_passes_timed_and_decomposed_make_no_savepoint_and_the_counting_one_writes_the_same(
    project: Costed, owner: Engine, as_owner: Session
) -> None:
    database = project.stage.database
    target = _target(project)
    role = _role(database)
    timed, counting = Steps(), Steps(counting=True)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        timed_sent = _played(database.engine, target, timed)
        counting_sent = _played(database.engine, target, counting)
        with _heard(owner) as explained_sent:
            as_service(as_owner, role)
            after_marking(as_owner, target, Steps(explain_as=role), opening="open")

    # The timed and the decomposed take the path of the service: no savepoint of the measure about
    # them, those the service makes itself sent as it sends them.
    assert not _savepoints(timed_sent)
    assert not _savepoints(explained_sent)
    assert _savepoints(counting_sent)
    assert _savepoints(timed_sent, measure=False) == _savepoints(counting_sent, measure=False)
    names = ("mark", "open", "recompose", "update")
    assert set(timed.steps) == set(counting.steps) == set(names)
    for name in names:
        once, counted = timed.steps[name][0], counting.steps[name][0]
        # The counting pass writes what the timed one writes, table by table.
        assert counted.tables == once.tables, name
        assert not once.rows.tables, name
        assert counted.rows.tables, name
        for table, rows in counted.rows.tables.items():
            inserted, changed, _ = counted.tables[table]
            assert 0 < rows <= inserted + changed, (name, table)
        assert sum(counted.rows.structures.values()) + counted.rows.outside == sum(
            counted.rows.tables.values()
        )


def test_an_error_in_a_block_explained_is_raised_as_it_is(
    database: Database, as_owner: Session
) -> None:
    role = _role(database)
    as_service(as_owner, role)

    with pytest.raises(DataError) as raised, explaining(as_owner, role):
        as_owner.execute(text("SELECT 1 / 0"))

    assert isinstance(raised.value.orig, errors.DivisionByZero)


class _Session:
    """What the redating of a copy reads of a session: the structures of the revision copied."""

    def __init__(self, structures: list[UUID]) -> None:
        self.structures = structures

    def scalars(self, _statement: object) -> SimpleNamespace:
        return SimpleNamespace(all=lambda: self.structures)


def _copy(structures: list[UUID]) -> RevisionCopy:
    copy = SimpleNamespace(
        session=_Session(structures), project_id=uuid4(), target=uuid4(), at=None
    )
    return cast("RevisionCopy", copy)


def test_the_replays_of_a_copy_are_timed_by_structure_then_the_probe_lifted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = importlib.import_module(redate_copy.__module__)
    called: list[UUID] = []

    def replay(_session: object, _project: object, structure_id: UUID, *_rest: object) -> None:
        called.append(structure_id)

    monkeypatch.setattr(module, "reschedule", replay)
    first, second = uuid4(), uuid4()

    with timing_replays() as replays:
        redate_copy(_copy([first, second]))
        # A call from elsewhere in the module, a change of the reference, is not timed.
        module.reschedule(None, None, uuid4(), None)

    assert called[:2] == [first, second]
    assert set(replays.seconds) == {first, second}
    assert module.reschedule is replay


def test_the_probe_of_the_replays_is_lifted_when_the_block_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = importlib.import_module(redate_copy.__module__)

    def refused(_session: object, _project: object, structure_id: UUID, *_rest: object) -> None:
        raise LookupError(structure_id)

    monkeypatch.setattr(module, "reschedule", refused)

    with pytest.raises(LookupError), timing_replays() as replays:
        redate_copy(_copy([uuid4()]))

    assert module.reschedule is refused
    # The replay that raised is timed all the same.
    assert len(replays.seconds) == 1


def test_the_structure_replayed_is_read_by_its_name_however_it_is_passed() -> None:
    module = importlib.import_module(redate_copy.__module__)
    signature = inspect.signature(module.reschedule, annotation_format=Format.FORWARDREF)
    structure_id = uuid4()

    by_name = replayed_structure(
        signature, (None,), {"project_id": None, "structure_id": structure_id, "at": None}
    )
    by_place = replayed_structure(signature, (None, None, structure_id, None), {})

    assert by_name == by_place == structure_id


def _fabricated_step(seconds: float) -> Step:
    return Step(seconds=seconds, tables={"node": (2, 0, 0)}, rows=Rows({}, Counter()), kinds={})


def test_a_step_timed_and_not_counted_is_reported_with_its_durations_and_a_note() -> None:
    """[US-4870] The pass that counts may lack a step the timed runs gave: no KeyError, a note."""
    steps = Steps()
    steps.add("mark", _fabricated_step(0.5))
    steps.add("mark", _fabricated_step(1.5))
    steps.add("update", _fabricated_step(2.0))
    steps.counted = {"mark": _fabricated_step(0.0)}

    measures = _named(tuple(measures_of("P", steps, {})))

    counted = measures["mark the current revision [P]"]
    assert counted.summary is not None
    assert counted.summary.runs == 2
    assert counted.facts["rows_inserted"] == 2
    assert not counted.notes
    missing = measures["update an own estimate [P]"]
    assert missing.summary is not None
    assert missing.summary.runs == 1
    assert "rows_inserted" not in missing.facts
    assert missing.rows == ()
    assert any("did not play this step" in note for note in missing.notes)
    assert "recompose an own estimate [P]" not in measures


def test_the_database_is_vacuumed_between_the_chains_and_each_says_its_state(
    project: Costed, owner: Engine
) -> None:
    """[US-4870] Each chain's state is told: dead tuples, last autovacuum, last analyse."""
    database = project.stage.database
    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        measures = _named(measure_project(database, Database(owner), _target(project), "P", 1))

    facts = measures["state of the tables copied [P]"].facts
    passes = ("marking", "merge", "update", "marking_decomposed", "merge_decomposed", "grid")
    assert "loaded_dead_tuples" not in facts
    dates: list[str] = []
    for name in passes:
        assert isinstance(facts[f"{name}_dead_tuples"], int)
        assert isinstance(facts[f"{name}_dead_tuples_before"], int)
        assert f"{name}_last_autovacuum" in facts
        analysed = str(facts[f"{name}_last_analyze"])
        assert analysed != "never"
        dates.append(analysed)
    # Each pass is vacuumed anew: the last analyse grows from one to the next (ISO, comparable).
    assert all(earlier < later for earlier, later in itertools.pairwise(dates))
