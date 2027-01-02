# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The two long writes measured (``ONLY=role-move``, ``ONLY=remaining-apply``; US-5420).

The tool is no requirement's: its tests cite the story whose criteria it carries.
"""

from contextlib import nullcontext
from decimal import Decimal
from types import SimpleNamespace
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from estimate_support import Lines, costing
from nodes_support import Tree, opened
from projects_support import scene as make_scene
from remaining_import_support import labour, material
from remaining_support import in_progress
from sqlalchemy import func, select, text

import measure.__main__
import measure.role_move
from measure.__main__ import DEFAULT_PARTS, PARTS, main
from measure.remaining_apply import measure_remaining_apply
from measure.role_move import choose, measure_role_move, move_once
from measure.target import MeasureError, Target
from measure.watched import counting, takes_lock, watching
from waterfall.core.cost_settings.interface import (
    CostCategoryDraft,
    RateKey,
    create_cost_category,
    set_hourly_rate,
)
from waterfall.core.cost_settings.tables import CostCategory
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.exchanges.tables import ImportReport
from waterfall.core.planning.interface import Place
from waterfall.core.planning.tables import Task
from waterfall.core.projects.interface import Viewer
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.core.revisions.interface import MAIN, list_cost_structures
from waterfall.platform.audit import Act
from waterfall.platform.cache import IndicatorsCache
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import utc_now
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from estimate_support import Costing
    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session
    from support import ContractClient

    from measure.report import Measure
    from waterfall.api.authentication import CallingAccount
    from waterfall.api.contract.models import ResourceRoleUpdate
    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

pytestmark = pytest.mark.story("US-5420")


def _not_held(_: object) -> nullcontext[Callable[[], None]]:
    """Stand for the warming held off, no Redis asked: nothing written again between two parts."""

    def written() -> None:
        return None

    return nullcontext(written)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, rated for the year of the tests."""
    return costing(stage.database)


@pytest.fixture
def cache(queue: TaskQueue) -> Iterator[IndicatorsCache]:
    opened_cache = IndicatorsCache.of(queue, 86_400)
    yield opened_cache
    opened_cache.close()


def _target(stage: Scene, tree: Tree) -> Target:
    project_id = UUID(stage.project["project_id"])
    revision_id = UUID(tree.revision["revision_id"])
    manager = stage.manager.user_id
    with stage.database.transaction() as session:
        structures = list_cost_structures(session, project_id, revision_id, Viewer(manager, ()))
    structure = next(each for each in structures if each.kind == MAIN)
    place = Place(project_id, revision_id, structure.structure_id)
    return Target(place, tree.revision["lock_version"], manager, "PRJ-001")


def _second_labour_category(database: Database, costs: Costing) -> UUID:
    """Rate another category of the nature of the role's, for this year."""
    act = Act(None, utc_now())
    with database.transaction() as session:
        nature = session.scalars(
            select(CostCategory.cost_type_id).where(CostCategory.id == costs.labour)
        ).one()
        draft = CostCategoryDraft("ING-002", "Ingénierie senior", "641002", nature)
        category = create_cost_category(session, draft, act).cost_category_id
        set_hourly_rate(session, RateKey(category, utc_now().year), Decimal("91.00"), None, act)
    return category


def _role(database: Database, role_id: UUID) -> tuple[UUID, int]:
    with database.transaction() as session:
        found = session.get_one(ResourceRole, role_id)
        return found.cost_category_id, found.lock_version


def test_the_move_of_a_role_is_measured_and_leaves_the_role_as_it_was(
    api: ContractClient, stage: Scene, costs: Costing, database: Database
) -> None:
    tree = Tree(api, stage, opened(api, stage))
    task = tree.made("Câblage")
    lines = Lines(tree)
    lines.made(task, **labour(costs, "Raccordement", "2", "10"))
    lines.made(task, **labour(costs, "Repérage", "1", "5"))
    second = _second_labour_category(database, costs)
    before = _role(database, costs.role)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        (measured,) = measure_role_move(database, _target(stage, tree), 2)

    assert measured.facts == {
        "lines_of_the_role_in_the_project": 2,
        "current_revisions": 1,
        "current_structures": 1,
        "structures_replayed": 1,
    }
    assert measured.summary is not None
    assert measured.summary.runs == 2
    for row in measured.rows:
        total, longest = float(row["total_ms"]), float(row["longest_statement_ms"])
        assert float(row["statements"]) > 0
        assert 0 < longest <= total
        assert 0 < float(row["locked_ms"]) <= total
        assert float(row["rows_ms"]) <= float(row["locked_ms"])
    # Rolled back: the role keeps its category and its counter, and the same move is chosen again.
    assert _role(database, costs.role) == before
    assert choose(database, _target(stage, tree), utc_now().year).category_id == second


def _amounts(session: Session) -> list[Decimal]:
    return list(session.scalars(select(EstimateLine.base_amount)))


def test_a_move_reprices_the_line_inside_its_transaction_and_not_beyond(
    api: ContractClient,
    stage: Scene,
    costs: Costing,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tree = Tree(api, stage, opened(api, stage))
    lines = Lines(tree)
    lines.made(tree.made("Câblage"), **labour(costs, "Raccordement", "2", "10"))
    _second_labour_category(database, costs)
    target = _target(stage, tree)
    move = choose(database, target, utc_now().year)
    with database.transaction() as session:
        before = _amounts(session)
    inside: list[Decimal] = []
    patch = measure.role_move.patch_resource_role

    def patched(
        role_id: UUID, body: ResourceRoleUpdate, account: CallingAccount, session: Session
    ) -> object:
        answered = patch(role_id, body, account, session)
        inside.extend(_amounts(session))
        return answered

    monkeypatch.setattr(measure.role_move, "patch_resource_role", patched)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        watched, replayed = move_once(database, move, target.manager_id)

    assert replayed == 1
    assert watched.longest_statement
    # Two times ten hours at 65.00, priced again at the 91.00 of the other category, then undone.
    assert before == [Decimal("1300.00")]
    assert inside == [Decimal("1820.00")]
    with database.transaction() as session:
        assert _amounts(session) == before


def test_a_structure_without_a_labour_line_is_said_to_have_no_role_to_move(
    api: ContractClient, stage: Scene, costs: Costing, database: Database
) -> None:
    tree = Tree(api, stage, opened(api, stage))
    Lines(tree).made(tree.made("Essais"), **material(costs, "Banc", "1", "50"))

    with pytest.raises(MeasureError, match="names a resource role"):
        choose(database, _target(stage, tree), utc_now().year)


def _states(database: Database) -> tuple[int, int]:
    with database.transaction() as session:
        completed = session.scalar(
            select(func.count()).select_from(Task).where(Task.progress == "completed")
        )
        imports = session.scalar(select(func.count()).select_from(ImportReport))
    return completed or 0, imports or 0


def test_the_application_counts_the_tasks_it_completes_and_leaves_none_completed(
    api: ContractClient,
    stage: Scene,
    costs: Costing,
    database: Database,
    cache: IndicatorsCache,
) -> None:
    def build(tree: Tree, lines: Lines) -> None:
        wiring = tree.made("Câblage")
        lines.made(wiring, **labour(costs, "Raccordement", "2", "10"))
        lines.made(wiring, **material(costs, "Fournitures", "1", "100"))
        lines.made(tree.made("Essais"), **material(costs, "Banc", "1", "50"))
        tree.made("Clôture")

    review = in_progress(api, stage, build)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        (measured,) = measure_remaining_apply(database, _target(stage, review.tree), cache, 1)

    facts = measured.facts
    assert (facts["rows_read"], facts["rows_rejected"], facts["tasks_completed"]) == (3, 0, 2)
    # One write and one replay, for the other line of the task of two and the two tasks completed.
    assert (facts["set_lines_remaining_calls"], facts["engine_replays"]) == (1, 1)
    (row,) = measured.rows
    total = float(row["total_ms"])
    under = [float(row[name]) for name in ("in_reading_ms", "in_analysis_ms", "in_write_ms")]
    assert min(under) > 0
    assert sum(under) <= float(row["locked_ms"])
    inside = float(row["in_write_entry_ms"]) + float(row["in_write_replay_ms"])
    assert 0 < inside <= float(row["in_write_ms"])
    assert 0 < float(row["rows_ms"]) <= float(row["locked_ms"]) <= total
    assert _states(database) == (0, 0)


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT id FROM revision WHERE id = %(id)s FOR SHARE",
        "SELECT pg_advisory_xact_lock(%(key)s)",
        "UPDATE task SET start_on = %(start)s",
        "INSERT INTO estimate_line (label) VALUES (%(label)s)",
        "SELECT id FROM resource_role FOR NO KEY UPDATE",
    ],
)
def test_a_statement_that_locks_opens_the_window_of_the_locks(statement: str) -> None:
    assert takes_lock(statement)


def test_a_reading_takes_no_lock() -> None:
    assert not takes_lock("SELECT updated_at, updated_by FROM task WHERE id = %(id)s")


def _doubled(value: int) -> int:
    return value * 2


def test_the_calls_of_a_function_are_counted_during_the_block_alone() -> None:
    _doubled(1)
    with counting(_doubled) as (calls,):
        assert _doubled(2) == 4
        _doubled(3)
    _doubled(4)

    assert calls.count == 2
    assert calls.seconds > 0


def test_a_watched_block_times_its_longest_statement(database: Database) -> None:
    with database.transaction() as session:
        with watching(session) as watched:
            session.execute(text("SELECT 1"))
            session.execute(text("SELECT pg_sleep(0.05)"))
        session.rollback()

    assert watched.statements >= 2
    assert watched.longest_statement == "SELECT pg_sleep(0.05)"
    assert 0.05 <= watched.longest <= watched.seconds
    assert watched.locked == 0


def test_the_two_parts_are_played_when_asked_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    played: list[str] = []

    def part(name: str) -> object:
        def measured(*_positional: object) -> tuple[Measure, ...]:
            played.append(name)
            return ()

        return measured

    def nothing(*_positional: object) -> None:
        return None

    target = SimpleNamespace(place=None, manager_id=None)
    cache = SimpleNamespace(close=lambda: None)
    assert {"role-move", "remaining-apply"} <= set(PARTS) - set(DEFAULT_PARTS)
    # The passage itself is played: what it reads of the platform before its parts is replaced.
    monkeypatch.setattr(measure.__main__, "address_from_environment", lambda: "postgresql://x@h/d")
    monkeypatch.setattr(measure.__main__, "database_of", nothing)

    def located(*_positional: object) -> SimpleNamespace:
        return target

    def cached() -> SimpleNamespace:
        return cache

    monkeypatch.setattr(measure.__main__, "locate", located)
    monkeypatch.setattr(measure.__main__, "stored_in", nothing)
    monkeypatch.setattr(measure.__main__, "TIME_ZONE", SimpleNamespace(read_from=nothing))
    monkeypatch.setattr(measure.__main__, "enter_rates_of_the_run", nothing)
    monkeypatch.setattr(measure.__main__, "cache_from_environment", cached)
    monkeypatch.setattr(measure.__main__, "_warming_held", _not_held)
    monkeypatch.setattr(measure.__main__, "measure_role_move", part("role-move"))
    monkeypatch.setattr(measure.__main__, "measure_remaining_apply", part("remaining-apply"))
    out = str(tmp_path / "report.json")

    assert main(["--only", "role-move", "--json", out]) == 0
    assert played == ["role-move"]
    assert main(["--only", "remaining-apply", "--json", out]) == 0
    assert played == ["role-move", "remaining-apply"]
