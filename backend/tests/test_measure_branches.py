# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The measure of the branches: what it relays, how it decomposes, and what it leaves (US-4870).

``make measure-core ONLY=branches`` marks, merges, opens, recomposes and updates, each run in a
transaction rolled back, then reads the plans of the openings as the owner of the tables. The tool
is no requirement's: its tests cite the story whose criteria it carries, and hold it, on the
database of the tests, to leaving nothing written and to counting what each operation wrote.
"""

from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import costing
from occurrence_support import occurring
from projects_support import scene as make_scene
from risks_support import Costed, costed
from sqlalchemy import func, select

from measure.__main__ import PARTS
from measure.branches import OWN_ESTIMATE, measure_project
from measure.explained import Explained, parse_notice
from measure.target import Target
from measure.written import table_rows, written_between
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import Place
from waterfall.core.planning.tables import Node, Task
from waterfall.core.projects.interface import Viewer
from waterfall.core.revisions.interface import MAIN, list_cost_structures
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Database
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from measure.report import Measure

pytestmark = pytest.mark.story("US-4870")

_COUNTED = (Node, Task, EstimateLine, CostStructure, Revision)


@pytest.fixture
def project(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give a project costed, its risk declared, its own estimate whole in its second revision."""
    stage = make_scene(api, owner, database, realm)
    made = costed(api, stage, costing(stage.database))
    occurring(api, made)
    return made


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


def test_the_branches_are_a_part_of_the_measure() -> None:
    assert "branches" in PARTS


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
        "update an own estimate [P]",
        "open the grid of a whole own estimate [P]",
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
    # The own estimate the merge put out of date is copied whole, with its base.
    assert int(merged.facts["rows_in_base_structures"]) > 0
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
