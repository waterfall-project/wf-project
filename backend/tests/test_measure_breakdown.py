# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The long operations broken down by ``make measure-core`` (US-5780).

The merge, the occurrence, the opening and the marking: their statements, the part of PostgreSQL
and that of Python, their steps, each trigger and each foreign key. The tool is no requirement's:
its tests cite the story whose criteria it carries, on the database of the tests.
"""

from contextlib import nullcontext
from itertools import pairwise
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from estimate_support import costing
from occurrence_support import occurring
from projects_support import scene as make_scene
from risk_own_estimate_support import designating, reestimated
from risks_support import Costed, costed
from sqlalchemy import event, func, select, text

import measure.__main__
from measure.__main__ import main
from measure.breakdown import (
    EXPLAINED_RUNS,
    Operation,
    clocking,
    measured,
    partition_sets,
    tracing,
    widen,
)
from measure.document import measure_marking_task
from measure.explained import Explained, Key
from measure.risks import measure_merge, measure_occurrence
from measure.target import Target
from measure.writing import entered_leaf, entry, measure_opening
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import (
    NodeFilters,
    Place,
    Writer,
    list_nodes,
    update_task_facet,
)
from waterfall.core.planning.rescheduling import replayed
from waterfall.core.planning.tables import Node, Task
from waterfall.core.projects.interface import Viewer
from waterfall.core.revisions.interface import MAIN, list_cost_structures
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Database, utc_now
from waterfall.platform.errors import STATE_FORBIDS_OPERATION, ConflictError, NotFoundError
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session
    from support import ContractClient

    from measure.report import Measure

pytestmark = pytest.mark.story("US-5780")

_COUNTED = (Node, Task, EstimateLine, CostStructure, Revision)


def _not_held(_: object) -> nullcontext[Callable[[], None]]:
    """Stand for the warming held off, no Redis asked: nothing written again between two parts."""

    def written() -> None:
        return None

    return nullcontext(written)


@pytest.fixture
def project(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give a project costed, its risk identified, its own estimate whole and up to date."""
    stage = make_scene(api, owner, database, realm)
    made = costed(api, stage, costing(stage.database))
    occurring(api, made)
    return made


@pytest.fixture(autouse=True)
def _logged() -> Iterator[None]:
    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        yield


def _target(project: Costed) -> Target:
    manager = project.stage.manager.user_id
    with project.stage.database.transaction() as session:
        revision = session.scalars(
            select(Revision).where(
                Revision.project_id == project.project_id, Revision.status == "draft"
            )
        ).one()
        revision_id, counter = revision.id, revision.lock_version
        structures = list_cost_structures(
            session, project.project_id, revision_id, Viewer(manager, ())
        )
    structure = next(each.structure_id for each in structures if each.kind == MAIN)
    return Target(Place(project.project_id, revision_id, structure), counter, manager)


def _out_of_date(project: Costed, target: Target) -> None:
    """Enter a duration in the main structure: the own estimate is to update before a marking."""
    with project.stage.database.transaction() as session:
        nodes = list_nodes(session, target.place, NodeFilters(kinds=("task",))).items
        leaf = entered_leaf(nodes)
        writer = Writer(Act(target.manager_id, utc_now()), None)
        update_task_facet(session, target.place, leaf.node_id, entry(leaf, "duration"), writer)


def _state(database: Database) -> dict[str, Any]:
    with database.transaction() as session:
        counts = {
            table.__tablename__: session.scalar(select(func.count()).select_from(table))
            for table in _COUNTED
        }
        revisions = sorted(session.execute(select(Revision.id, Revision.status)).all())
    return {"counts": counts, "revisions": revisions}


def _steps(measure: Measure) -> dict[tuple[object, object], int]:
    return {(row["step"], row["structure"]): int(row["calls"]) for row in measure.rows}


def _holds(measure: Measure, decomposed: Measure) -> None:
    """Hold what every operation gives: its parts cross, its statements and keys are told."""
    assert measure.summary is not None
    facts = measure.facts
    assert float(facts["statements"]) > 0
    assert float(facts["partition_sets"]) >= 1
    assert float(facts["postgres_median_ms"]) > 0
    assert float(facts["python_median_ms"]) > 0
    parts = float(facts["postgres_median_ms"]) + float(facts["python_median_ms"])
    assert parts == pytest.approx(measure.summary.median * 1000, rel=0.5)
    assert any("trigger" in row for row in decomposed.rows)
    assert any("statement" in row for row in decomposed.rows)
    assert any(name.startswith("keys_to_partitioned_") for name in decomposed.facts)


def test_a_merge_tells_its_copies_and_its_deletions_by_the_step_that_asks_them(
    project: Costed, owner: Engine
) -> None:
    database = project.stage.database
    target = _target(project)
    _out_of_date(project, target)
    before = _state(database)

    measure, decomposed = measure_merge(database, target, 2, Database(owner))

    assert _state(database) == before
    _holds(measure, decomposed)
    # The differential the measure opens, and its base: copied before the merge, outside it.
    assert measure.facts["copies_prepared"] == 2
    steps = _steps(measure)
    update = "before the marking > update an own estimate"
    # The differential opened first bore the base of the main structure as it is: the own estimate
    # updated names it, nothing copied, and the base it leaves goes with its last branch.
    assert steps[(f"{update} > delete the nodes", "base, deleted before its end")] == 1
    assert not [step for step, _ in steps if str(step).endswith("copy the nodes")]
    assert steps[(f"{update} > replay the engine", "risk")] == 1
    assert steps[("merge the parts > replay the engine", "main")] == 1
    assert ("mark > prune the own estimates > delete the nodes but those kept", "risk") in steps
    assert "update cost_structure" in {row.get("statement") for row in decomposed.rows}
    # On the plans of the server, not on ones written by hand: the deletions follow their keys.
    assert float(decomposed.facts["keys_to_partitioned_followed_calls"]) > 0


def test_an_occurrence_an_opening_and_a_marking_are_broken_down_and_leave_nothing_written(
    project: Costed, owner: Engine
) -> None:
    database, tables = project.stage.database, Database(owner)
    target = _target(project)
    before = _state(database)

    occurrence = measure_occurrence(database, target, 1, tables)
    opening = measure_opening(database, target, 1, tables)
    marking = measure_marking_task(database, target, 1, tables)

    assert _state(database) == before
    for found in (occurrence, opening, marking):
        _holds(*found)
    assert ("merge the parts > replay the engine", "main") in _steps(occurrence[0])
    assert float(opening[1].facts["keys_to_partitioned_checked_calls"]) > 0
    assert float(opening[1].facts["keys_to_plain_checked_calls"]) > 0
    # Two structures: the main one, and the own estimate the marked revision pruned.
    assert _steps(opening[0])[("copy the nodes", "2 structures")] == 1
    assert ("mark > prune the own estimates", "") in _steps(marking[0])


def test_an_occurrence_is_measured_on_an_own_estimate_first_brought_up_to_date(
    project: Costed,
) -> None:
    database, target = project.stage.database, _target(project)
    _out_of_date(project, target)
    before = _state(database)

    (occurrence,) = measure_occurrence(database, target, 1)

    assert _state(database) == before
    # The update is made before what is timed: the occurrence alone is told.
    assert not [step for step, _ in _steps(occurrence) if "update an own estimate" in str(step)]
    assert ("merge the parts > replay the engine", "main") in _steps(occurrence)


def test_an_operation_the_state_refuses_is_said_unmeasured_with_its_reason(
    api: ContractClient, owner: Engine, database: Database, realm: TestRealm
) -> None:
    # A risk keeps a value against the project: the task of the marking, and the merge, which
    # marks, are refused. The report goes on.
    stage = make_scene(api, owner, database, realm)
    project = costed(api, stage, costing(stage.database))
    kept = designating(api, project)
    reestimated(project)
    target = _target(project)
    before = _state(database)

    marking = measure_marking_task(database, target, 1, Database(owner))
    merge = measure_merge(database, target, 1, Database(owner))

    assert _state(database) == before
    for found in (marking, merge):
        (unmeasured,) = found
        assert unmeasured.summary is None
        assert unmeasured.notes[0].startswith("not measured: OWN_ESTIMATES_OUT_OF_DATE")
        assert str(kept.risk["risk_id"]) in unmeasured.notes[0]


def test_a_refusal_other_than_own_estimates_out_of_date_is_raised(database: Database) -> None:
    def ready(_session: Session) -> Any:
        raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": "any"})

    with pytest.raises(ConflictError) as refused:
        measured(database, Operation("refused", uuid4(), ready), 1, owner=None)

    assert refused.value.code == STATE_FORBIDS_OPERATION


def test_the_runs_timed_ask_no_plan_and_those_decomposed_are_bounded(
    project: Costed, owner: Engine
) -> None:
    sent: list[str] = []
    asked: list[str] = []

    def hear(_connection: object, _cursor: object, statement: str, *_rest: object) -> None:
        sent.append(statement)

    def ready(session: Session) -> Any:
        return lambda: session.execute(text("SELECT count(*) FROM node"))

    def hear_owner(_connection: object, _cursor: object, statement: str, *_rest: object) -> None:
        asked.append(statement)

    database = project.stage.database
    runs = EXPLAINED_RUNS + 2
    event.listen(database.engine, "before_cursor_execute", hear)
    event.listen(owner, "before_cursor_execute", hear_owner)
    try:
        (measure, _) = measured(
            database, Operation("count", project.project_id, ready), runs, Database(owner)
        )
    finally:
        event.remove(database.engine, "before_cursor_execute", hear)
        event.remove(owner, "before_cursor_execute", hear_owner)

    assert measure.facts["statements"] == 1
    assert not [each for each in sent if "auto_explain" in each]
    # One more run than those timed: the one that warms.
    assert sum("count(*) FROM node" in each for each in sent) == runs + 1
    assert sum("count(*) FROM node" in each for each in asked) == EXPLAINED_RUNS
    # What the passes decomposed rolled back is cleaned after them, before what is measured next.
    assert asked[-1] == "VACUUM (ANALYZE)"


def test_an_operation_is_not_decomposed_without_the_owner_of_the_tables(project: Costed) -> None:
    def ready(session: Session) -> Any:
        return lambda: session.execute(text("SELECT 1"))

    found = measured(
        project.stage.database, Operation("one", project.project_id, ready), 1, owner=None
    )

    assert [each.name for each in found] == ["one"]


def test_the_part_of_postgresql_is_what_the_client_waits_for(database: Database) -> None:
    with database.transaction() as session:
        with clocking(session) as clocked:
            session.execute(text("SELECT pg_sleep(0.05)"))
        session.execute(text("SELECT 1"))

    assert clocked.statements == 1
    assert clocked.seconds >= 0.05


def test_a_step_an_exception_leaves_does_not_hold_those_after_it(database: Database) -> None:
    with database.transaction() as session, tracing() as calls:
        for _ in range(2):
            with pytest.raises(NotFoundError):
                replayed(session, uuid4(), uuid4(), utc_now())
        session.rollback()

    assert [each.path for each in calls] == [("replay the engine",)] * 2
    assert all(each.seconds > 0 for each in calls)


def test_a_key_is_told_by_what_it_references_and_by_what_the_server_did_of_it() -> None:
    keys = {
        "fk_a": Key("fk_a", "node", partitioned=True),
        "fk_a_3": Key("fk_a", "node", partitioned=True),
        "fk_b": Key("fk_b", "user_account", partitioned=False),
    }
    inserted = {
        "Plan": {"Operation": "Insert", "Relation Name": "task", "Actual Total Time": 5.0},
        "Triggers": [
            {"Constraint Name": "fk_a", "Relation": "task_p1", "Time": 4.0, "Calls": 2},
            {"Constraint Name": "fk_a_3", "Relation": "task_p1", "Time": 2.0, "Calls": 2},
            {"Constraint Name": "fk_b", "Relation": "task_p1", "Time": 0.5, "Calls": 2},
        ],
    }
    deleted = {
        "Plan": {"Operation": "Delete", "Relation Name": "node", "Actual Total Time": 1.0},
        "Triggers": [
            {"Constraint Name": "fk_a", "Relation": "node_p1", "Time": 9.0, "Calls": 3},
        ],
    }
    explained = Explained(keys=keys)
    roots = {"task_p1": "task", "node_p1": "node"}

    explained.add_plan(inserted, roots)
    explained.add_plan(deleted, roots)

    # A key a partition bears under a name of its own is counted under the key of the table.
    assert explained.triggers[("fk fk_a", "task")].milliseconds == pytest.approx(6.0)
    checked, followed = explained.referenced[(True, False)], explained.referenced[(True, True)]
    assert (checked.milliseconds, checked.calls) == (pytest.approx(6.0), 4)
    assert (followed.milliseconds, followed.calls) == (pytest.approx(9.0), 3)
    assert explained.referenced[(False, False)].calls == 2


def test_the_database_is_brought_to_the_sets_of_partitions_asked(project: Costed) -> None:
    database = project.stage.database
    with database.transaction() as session:
        held = partition_sets(session)

    assert widen(database, held + 2) == 2
    assert widen(database, held) == 0

    with database.transaction() as session:
        assert partition_sets(session) == held + 2


def test_the_sets_asked_are_made_before_the_parts_are_played(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    played: list[str] = []

    def nothing(*_positional: object) -> None:
        return None

    def widened(_database: object, sets: int) -> int:
        played.append(f"widen {sets}")
        return 1

    def merged(*_positional: object) -> tuple[Measure, ...]:
        played.append("merge")
        return ()

    def located(*_positional: object) -> SimpleNamespace:
        return SimpleNamespace(place=None, manager_id=None)

    monkeypatch.setattr(measure.__main__, "address_from_environment", lambda: "")
    monkeypatch.setattr(measure.__main__, "owner_address_from_environment", lambda: "")
    monkeypatch.setattr(measure.__main__, "database_of", nothing)
    monkeypatch.setattr(measure.__main__, "locate", located)
    monkeypatch.setattr(measure.__main__, "stored_in", nothing)
    monkeypatch.setattr(measure.__main__, "TIME_ZONE", SimpleNamespace(read_from=nothing))
    monkeypatch.setattr(measure.__main__, "enter_rates_of_the_run", nothing)
    monkeypatch.setattr(measure.__main__, "widen", widened)
    monkeypatch.setattr(measure.__main__, "measure_merge", merged)
    monkeypatch.setattr(measure.__main__, "_warming_held", _not_held)
    out = ["--only", "merge", "--json", str(tmp_path / "report.json")]

    assert main([*out, "--partitions", "300"]) == 0
    assert main(out) == 0

    assert list(pairwise(played)) == [("widen 300", "merge"), ("merge", "merge")]
