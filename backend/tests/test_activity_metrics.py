# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The counters of the activity: imports, exports, rows imported, cells written (US-4420).

The worker counts the end of an import and of an export in the registry of its own, on the port it
serves (``WorkerMetrics``); the API counts the cells a write of a grid or a paste wrote, in the
registry of its processes, served on ``getMetrics`` (``ApiMetrics``). The tasks of the exchanges
run here with the runs of the core replaced by what the test says they do: what they write is the
tests of the exchanges'.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

import pytest
from estimate_support import Costing, Lines, costing
from metrics_reading import Samples, samples, value
from nodes_support import Tree, opened
from paste_support import applied, planned
from projects_support import Scene
from projects_support import scene as make_scene
from sqlalchemy.orm import Session

from waterfall.core.exchanges.interface import ImportCounted, RefusedError
from waterfall.platform.errors import UnprocessableError
from waterfall.platform.metrics import (
    EXPORTS,
    GRID_CELLS_WRITTEN,
    IMPORTED_ROWS,
    IMPORTS,
    MetricsRegistry,
    WorkerMetrics,
)
from waterfall.platform.tasks import RetriedError, Task, UndoneError
from waterfall.worker import exchanges
from waterfall.worker.exchanges import ExportTask, ImportTasks
from waterfall.worker.runner import MAX_ATTEMPTS, settle

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Never

    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.storage import Bucket

pytestmark = pytest.mark.story("US-4420")

METRICS = "/api/v1/metrics"
CELLS = f"{GRID_CELLS_WRITTEN}_total"
LABEL_NAMES = {"kind", "outcome", "grid"}
ACTIVITY = ("waterfall_imports", "waterfall_exports", "waterfall_imported_rows")


# The tasks run here on the runs the tests replace: they read neither the bucket nor the database.
# The session carries what a task leaves to do once its end is committed; ``ended`` is that commit.
NO_BUCKET = cast("Bucket", None)


def ended(call: Callable[[Session], object]) -> None:
    """Run a handler on a session of its own, then settle it as the worker does once committed."""
    session = Session()
    try:
        call(session)
    finally:
        settle(session)


def task_of(kind: str, payload: dict[str, Any] | None = None, attempt: int = 1) -> Task:
    """Give a task as the worker hands it to its handler."""
    return Task(uuid4(), kind, payload or {}, uuid4(), "request-3f6a", attempt)


@dataclass
class Counted:
    """The counters of a worker read, and the labels they carry."""

    registry: MetricsRegistry
    metrics: WorkerMetrics

    def read(self) -> Samples:
        """Read what the activity counted: the other counters of the worker are not its own."""
        every = samples(self.registry.expose().decode())
        return {key: each for key, each in every.items() if key[0].startswith(ACTIVITY)}


@pytest.fixture
def counted() -> Counted:
    """Give the counters of a worker, in a registry of their own."""
    registry = MetricsRegistry()
    return Counted(registry, WorkerMetrics(registry))


def nothing(*_args: object) -> None:
    """Do what a run of the core does when it has nothing to write."""


def written(*_args: object) -> dict[str, str]:
    """Give where an export wrote its file."""
    return {"object_key": "exports/x"}


def requester(*_args: object) -> type[Requester]:
    """Give the account that confirmed the import."""
    return Requester


class Requester:
    """The account that confirmed an import, as the worker reads it."""

    user_id = uuid4()
    permissions: tuple[str, ...] = ()


def refusal(*_args: object) -> Never:
    """Refuse as the rules of the trade do."""
    code = "VALIDATION_FAILED"
    raise UnprocessableError(code)


def broken(*_args: object) -> Never:
    """Fail as a defect does."""
    message = "broken"
    raise RuntimeError(message)


def undone_by_a_refusal(*_args: object) -> Never:
    """Fail, trace left, on a refusal of the rules of the format: not one of the conditions."""
    raise UndoneError(UnprocessableError("VALIDATION_FAILED"), lambda _session: None)


def stalled(*_args: object) -> Never:
    """Stall as a component that does not answer does."""
    raise RetriedError(RuntimeError("down"), lambda _session: None)


def undone(*_args: object) -> Never:
    """Fail with a trace of the failure, as an import does."""
    raise UndoneError(RuntimeError("unreadable"), lambda _session: None)


def counting_imports(
    patch: pytest.MonkeyPatch, counted: Counted, after: ImportCounted, before: ImportCounted
) -> ImportTasks:
    """Give the tasks of an import that read ``before`` the run and ``after`` it."""
    seen = iter((before, after))

    def reading(*_args: object) -> ImportCounted:
        return next(seen, after)

    patch.setattr(exchanges, "counted_import", reading)
    return ImportTasks(NO_BUCKET, counted.metrics)


def run_apply_with(
    patch: pytest.MonkeyPatch,
    counted: Counted,
    ran: Callable[..., Any],
    after: ImportCounted,
    *,
    attempt: int = 1,
) -> None:
    """Apply an import whose application is ``ran``, then read as ``after``; let it raise."""
    tasks = counting_imports(
        patch, counted, after, ImportCounted(after.kind, applied=False, rows=0)
    )
    patch.setattr(exchanges, "actor_of", requester)
    patch.setattr(exchanges, "run_apply", ran)
    ended(lambda session: tasks.apply(session, task_of("import_apply", attempt=attempt)))


def test_an_import_applied_is_counted_by_format_with_the_rows_it_applied(
    counted: Counted, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4420] « les imports par format et par issue, les lignes importées ».
    run_apply_with(monkeypatch, counted, nothing, ImportCounted("estimate", applied=True, rows=12))
    read = counted.read()
    assert value(read, f"{IMPORTS}_total", kind="estimate", outcome="applied") == 1
    assert value(read, f"{IMPORTED_ROWS}_total", kind="estimate") == 12


def test_an_application_that_found_the_import_gone_on_is_not_counted(
    counted: Counted, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4420] a task that finds its import abandoned meanwhile writes nothing and counts nothing.
    run_apply_with(monkeypatch, counted, nothing, ImportCounted("estimate", applied=False, rows=12))
    assert counted.read() == {}


@pytest.mark.parametrize(
    ("fails", "outcome"),
    [
        (refusal, "failed"),
        (broken, "failed"),
        (undone_by_a_refusal, "failed"),
    ],
)
def test_an_application_that_fails_is_counted_failed_without_rows(
    counted: Counted,
    monkeypatch: pytest.MonkeyPatch,
    fails: Callable[..., Any],
    outcome: str,
) -> None:
    # [US-4420] « par issue »: the failure of an import is counted by its format, no row with it.
    with pytest.raises((UnprocessableError, RuntimeError, UndoneError)):
        run_apply_with(
            monkeypatch, counted, fails, ImportCounted("remaining", applied=False, rows=5)
        )
    read = counted.read()
    assert value(read, f"{IMPORTS}_total", kind="remaining", outcome=outcome) == 1
    assert value(read, f"{IMPORTED_ROWS}_total", kind="remaining") is None


def test_an_import_the_conditions_judged_again_refuse_is_counted_refused(
    counted: Counted, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4420] the application judges its requester again: a refusal ends the import ``refused``.
    def refused(*_args: object) -> Never:
        raise RefusedError(UnprocessableError("VALIDATION_FAILED"), lambda _session: None)

    with pytest.raises(RefusedError):
        run_apply_with(
            monkeypatch, counted, refused, ImportCounted("estimate", applied=False, rows=0)
        )
    assert value(counted.read(), f"{IMPORTS}_total", kind="estimate", outcome="refused") == 1


def test_a_task_that_will_be_taken_again_is_counted_on_its_last_attempt_only(
    counted: Counted, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4420] a stall that passes is not an import that ended; on its last attempt it is.
    with pytest.raises(RetriedError):
        run_apply_with(
            monkeypatch, counted, stalled, ImportCounted("estimate", applied=False, rows=0)
        )
    assert counted.read() == {}
    with pytest.raises(RetriedError):
        run_apply_with(
            monkeypatch,
            counted,
            stalled,
            ImportCounted("estimate", applied=False, rows=0),
            attempt=MAX_ATTEMPTS,
        )
    assert value(counted.read(), f"{IMPORTS}_total", kind="estimate", outcome="failed") == 1


def test_an_analysis_counts_only_when_it_fails(
    counted: Counted, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4420] the end of an import is its application; an analysis that fails ends it ``failed``.
    seen = ImportCounted("actual_costs", applied=False, rows=0)
    tasks = counting_imports(monkeypatch, counted, seen, seen)
    monkeypatch.setattr(exchanges, "run_analysis", nothing)
    ended(lambda session: tasks.analyse(session, task_of("import_analysis")))
    assert counted.read() == {}
    monkeypatch.setattr(exchanges, "run_analysis", undone)
    with pytest.raises(UndoneError):
        ended(lambda session: tasks.analyse(session, task_of("import_analysis")))
    read = counted.read()
    assert value(read, f"{IMPORTS}_total", kind="actual_costs", outcome="failed") == 1


def test_an_export_is_counted_by_format_and_outcome(
    counted: Counted, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4420] « les exports par format et par issue ».
    export = ExportTask(NO_BUCKET, counted.metrics)
    payload = {"kind": "task_tree_image"}
    monkeypatch.setattr(exchanges, "run_export", written)
    ended(lambda session: export(session, task_of("export", payload)))
    monkeypatch.setattr(exchanges, "run_export", broken)
    for _ in range(2):
        with pytest.raises(RuntimeError):
            ended(lambda session: export(session, task_of("export", {"kind": "estimate"})))
    read = counted.read()
    assert value(read, f"{EXPORTS}_total", kind="task_tree_image", outcome="succeeded") == 1
    assert value(read, f"{EXPORTS}_total", kind="estimate", outcome="failed") == 2


def test_no_label_of_the_activity_names_an_identifier_a_project_an_account_or_a_file(
    counted: Counted,
) -> None:
    # [US-4420] « aucune étiquette ne porte un identifiant ni un nom de projet, de compte ou de
    # fichier » : the labels are the format, the outcome and the grid, names of an enumeration.
    counted.metrics.import_ended("estimate", "applied", 3)
    counted.metrics.export_ended("remaining", "succeeded")
    exposition = counted.registry.expose().decode()
    names = {name for family in samples(exposition) for name in dict(family[1])}
    assert names <= LABEL_NAMES


class Placed:
    """The platform of a test, its metrics read through the API as Prometheus does."""

    def __init__(self, api: ContractClient, tree: Tree, stage: Scene) -> None:
        self.api, self.tree, self.stage = api, tree, stage

    def cells(self, grid: str) -> float:
        """Read the cells written in a grid so far."""
        response = self.api.get(METRICS)
        assert response.status_code == 200
        return value(samples(response.text), CELLS, grid=grid) or 0


@pytest.fixture
def placed(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Placed:
    """Give the main structure of a revision the manager opened, and the metrics of its API."""
    stage = make_scene(api, owner, database, realm)
    return Placed(api, Tree(api, stage, opened(api, stage)), stage)


@pytest.fixture
def costs(placed: Placed) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(placed.stage.database)


def test_a_cell_written_in_each_grid_is_counted_under_its_grid(
    placed: Placed, costs: Costing
) -> None:
    # [US-4420] « les cellules saisies » : one write of a cell of the planning, of the estimate.
    tree, lines = placed.tree, Lines(placed.tree)
    task = tree.made("Câblage")
    assert placed.cells("planning") == 0
    answer = tree.change(task, label="Câblage de la salle")
    assert answer.status_code == 200, answer.text
    assert placed.cells("planning") == 1
    line = lines.made(task, quantity="1", resource_role_id=str(costs.role), hours="10")["nodes"][0]
    lines.changed(line, quantity="2")
    assert placed.cells("estimate") == 1
    assert placed.cells("planning") == 1


def test_a_write_refused_counts_no_cell(placed: Placed) -> None:
    # [US-4420] the counter says what the grids hold: a refused write is not counted.
    tree = placed.tree
    task = tree.made("Câblage")
    stale = {**task, "lock_version": task["lock_version"] + 99}
    assert tree.change(stale, label="Autre").status_code >= 400
    assert placed.cells("planning") == 0


def test_a_paste_counts_the_cells_it_wrote_in_its_grid(placed: Placed) -> None:
    # [US-4420] « là où une écriture de cellule ou un collage aboutit ».
    tree = placed.tree
    task = tree.made("Étude")
    plan = planned(tree, task, "label", [["Étude amont"]])
    cells = plan["accepted"] * len([each for each in plan["columns"] if "column" in each])
    assert cells == 1
    applied(tree, plan)
    assert placed.cells("planning") == cells
    assert placed.cells("estimate") == 0
