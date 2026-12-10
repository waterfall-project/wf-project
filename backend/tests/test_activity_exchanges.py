# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The imports and the exports counted as the worker runs them (US-4420).

``test_activity_metrics`` runs the handlers on runs it replaces; here the worker is the real one,
on the handlers ``waterfall.worker.main.handlers`` gives it with its metrics, and the import goes
through the real ``run_apply`` and the real judgments: what the import wrote is counted by its
format and its outcome, a refusal of the conditions judged again is ``refused`` and a failure of
the format ``failed``, and nothing is counted until the end of the task is committed.
"""

from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid4

import pytest
from estimate_import_support import analysed_import, as_exported, two_tasks, workbook
from estimate_support import costing
from fastapi.testclient import TestClient
from imports_trial import (
    AT_ONCE,
    TrialFormat,
    analysed,
    apply,
    read,
    run,
    stand_in,
    stored,
    withdraw,
)
from metrics_reading import Samples, samples, value
from nodes_support import Tree, opened
from projects_support import Scene
from projects_support import scene as make_scene
from psycopg.errors import DeadlockDetected
from sqlalchemy import event, select, update
from sqlalchemy.exc import OperationalError
from support import ContractClient

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.exchanges.interface import counted_import
from waterfall.core.exchanges.tables import ImportReport
from waterfall.platform.errors import UnavailableError
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.metrics import (
    EXPORTS,
    IMPORTED_ROWS,
    IMPORTS,
    MetricsRegistry,
    WorkerMetrics,
)
from waterfall.platform.settings import load_worker_settings
from waterfall.platform.tasks import PROJECT, BackgroundTask, RetriedError, Task, submit
from waterfall.worker import exchanges
from waterfall.worker.main import handlers
from waterfall.worker.runner import MAX_ATTEMPTS, Worker, after_end

if TYPE_CHECKING:
    from typing import Never

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session
    from support import Logs

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

pytestmark = pytest.mark.story("US-4420")

ACTIVITY = ("waterfall_imports", "waterfall_exports", "waterfall_imported_rows")
# The code of a component that does not answer, which a stall carries.
COMPONENT_UNAVAILABLE = "COMPONENT_UNAVAILABLE"


@pytest.fixture
def import_services(
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> Services:
    """Give the services of the API on the database, the queue and the bucket of the test."""
    administration = KeycloakAdmin(keycloak, realm_settings)
    return Services(database, keycloak, administration, queue, backups_bucket)


@pytest.fixture
def api(contract: OpenAPI, import_services: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    return ContractClient(
        TestClient(create_app(import_services), raise_server_exceptions=False), contract
    )


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform whose reference is complete, its sessions, and a project its manager made."""
    return make_scene(api, owner, database, realm)


class Counted:
    """The counters of the worker of a test, read in the registry of its own."""

    def __init__(self) -> None:
        self.registry = MetricsRegistry()
        self.metrics = WorkerMetrics(self.registry)

    def read(self) -> Samples:
        """Read what the activity counted."""
        every = samples(self.registry.expose().decode())
        return {key: each for key, each in every.items() if key[0].startswith(ACTIVITY)}

    def imports(self, kind: str, outcome: str) -> float:
        """Read the imports of a format ended with an outcome."""
        return value(self.read(), f"{IMPORTS}_total", kind=kind, outcome=outcome) or 0

    def rows(self, kind: str) -> float:
        """Read the rows imported of a format."""
        return value(self.read(), f"{IMPORTED_ROWS}_total", kind=kind) or 0


@pytest.fixture
def counted() -> Counted:
    """Give the counters of a worker."""
    return Counted()


@pytest.fixture
def bucket_of_runs(backups_bucket: Bucket, monkeypatch: pytest.MonkeyPatch) -> Bucket:
    """Make the runs of the exchanges read the bucket of the tests, which the API deposits in."""
    real_analysis, real_apply = exchanges.run_analysis, exchanges.run_apply

    def analysis(session: Session, task: Task, _files: Bucket) -> Any:
        return real_analysis(session, task, backups_bucket)

    def application(session: Session, task: Task, _files: Bucket, *judging: Any) -> Any:
        return real_apply(session, task, backups_bucket, *judging)

    monkeypatch.setattr(exchanges, "run_analysis", analysis)
    monkeypatch.setattr(exchanges, "run_apply", application)
    return backups_bucket


@pytest.fixture
def worker(
    database: Database,
    queue: TaskQueue,
    counted: Counted,
    platform_environment: dict[str, str],
    bucket_of_runs: Bucket,
) -> Worker:
    """Give a worker on the handlers of the platform, its metrics given as the worker gives them.

    The handlers are those of ``waterfall.worker.main``, built on the settings of the platform.
    """
    del platform_environment, bucket_of_runs
    queue.prepare()
    served = handlers(load_worker_settings(), counted.metrics)
    return Worker(database, queue, served, "worker", AT_ONCE)


def confirm(api: ContractClient, stage: Scene, worker: Worker, import_id: str) -> None:
    """Confirm the application of an analysed import, and run it."""
    assert apply(api, stage, import_id).status_code == 202
    run(worker)


@pytest.fixture
def trial(monkeypatch: pytest.MonkeyPatch) -> TrialFormat:
    """Make the format of the remaining to commit act as the format of the tests, for the test."""
    return stand_in(monkeypatch, "remaining", TrialFormat())


@pytest.mark.usefixtures("trial")
def test_an_import_applied_through_the_worker_counts_its_rows_by_format(
    api: ContractClient, stage: Scene, worker: Worker, counted: Counted
) -> None:
    # [US-4420] « les imports par format et par issue, les lignes importées »: through the handlers
    # of the worker, the real application, the report read: two rows read, one of them rejected.
    found = analysed(api, stage, worker)
    assert counted.read() == {}
    confirm(api, stage, worker, found["import_id"])
    assert read(api, stage, found["import_id"])["status"] == "applied"
    report = read(api, stage, found["import_id"])["report"]
    assert counted.imports("remaining", "applied") == 1
    assert counted.rows("remaining") == report["read_count"] - len(report["rejected"]) > 0
    assert counted.imports("remaining", "failed") == counted.imports("remaining", "refused") == 0


@pytest.fixture
def failing(trial: TrialFormat, request: pytest.FixtureRequest) -> TrialFormat:
    """Make the application of the format of the tests fail as ``request.param`` says."""
    trial.application = request.param
    return trial


@pytest.mark.parametrize("failing", ["refuse", "break"], indirect=True)
@pytest.mark.usefixtures("failing")
def test_a_failure_of_the_format_at_the_application_is_counted_failed_not_refused(
    api: ContractClient, stage: Scene, worker: Worker, counted: Counted
) -> None:
    # [US-4420] ``running.apply`` wraps in ``UndoneError`` the failures of ``form.apply`` — a
    # refusal of the format, a defect — and ends the import ``failed``: counted as such, though a
    # refusal of the format is a ``ServiceError``.
    found = analysed(api, stage, worker)
    confirm(api, stage, worker, found["import_id"])
    assert read(api, stage, found["import_id"])["status"] == "failed"
    assert counted.imports("remaining", "failed") == 1
    assert counted.imports("remaining", "refused") == 0
    assert counted.rows("remaining") == 0


@pytest.mark.usefixtures("trial")
def test_a_permission_withdrawn_before_the_task_runs_counts_the_import_refused(
    api: ContractClient, stage: Scene, worker: Worker, counted: Counted, database: Database
) -> None:
    # [US-4420] the conditions judged again that refuse the import (``refused``): « refused ».
    found = analysed(api, stage, worker)
    assert apply(api, stage, found["import_id"]).status_code == 202
    withdraw(database, stage.manager, "remaining.write")
    run(worker)
    assert read(api, stage, found["import_id"])["status"] == "refused"
    assert counted.imports("remaining", "refused") == 1
    assert counted.imports("remaining", "failed") == 0
    assert counted.rows("remaining") == 0


@pytest.mark.usefixtures("trial")
def test_an_application_whose_end_is_lost_counts_nothing_then_once_when_it_runs_again(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    counted: Counted,
    backups_bucket: Bucket,
) -> None:
    # [US-4420] counted once its end is committed (``runner.run_task``): a task whose end is lost
    # runs again, and an import counted before its commit would be counted twice.
    found = analysed(api, stage, worker)
    served = worker.handlers["import_apply"]

    def lose(session: Session) -> None:
        if not session.in_nested_transaction():
            message = "the end is lost"
            raise RuntimeError(message)

    def losing(session: Session, task: Task) -> Any:
        result = served(session, task)
        event.listen(session, "before_commit", lose)
        return result

    worker.handlers = {**worker.handlers, "import_apply": losing}
    assert apply(api, stage, found["import_id"]).status_code == 202
    with pytest.raises(RuntimeError, match="the end is lost"):
        run(worker)
    assert counted.read() == {}
    # #6121: the file of the import goes once the end of the task is committed, not at the release
    # of the savepoint of the handler: the task that runs again finds it where it was.
    key = stored(stage.database, found["import_id"]).object_key
    assert backups_bucket.size(key) is not None
    worker.handlers = {**worker.handlers, "import_apply": served}
    run(worker)
    assert read(api, stage, found["import_id"])["status"] == "applied"
    assert counted.imports("remaining", "applied") == 1


def test_an_estimate_imported_for_real_counts_the_rows_it_read(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    counted: Counted,
    database: Database,
) -> None:
    # [US-4420] « les lignes importées » by the real format of the estimate and its real analysis:
    # the workbook of two lines read, none rejected.
    tree = Tree(api, stage, opened(api, stage))
    held = two_tasks(tree, costing(database), stage)
    content = workbook(as_exported(held, {"Heures": 12, "Quantité": 3}), held["tasks"])
    import_id = analysed_import(api, stage, worker, content)
    confirm(api, stage, worker, import_id)
    assert read(api, stage, import_id)["status"] == "applied"
    assert counted.imports("estimate", "applied") == 1
    assert counted.rows("estimate") == 2


class Held:
    """A report on a row of the import, which the session of ``counted_import`` hands out."""

    def __init__(self, row: ImportReport) -> None:
        self.row = row

    def get(self, _model: object, _key: UUID) -> ImportReport:
        """Give the row of the import."""
        return self.row


@pytest.mark.parametrize("kind", ["estimate", "remaining", "ms_project_schedule", "actual_costs"])
def test_the_rows_of_an_import_are_those_its_report_read_less_those_it_rejects(kind: str) -> None:
    # [US-4420] ``counted_import`` on a real ``ImportReport`` of each format: the rows applied or
    # found unchanged, the rejected ones left out; none while the import has no report.
    row = ImportReport(
        id=uuid4(),
        kind=kind,
        status="applied",
        report={"read_count": 9, "rejected": [{"row": 2}, {"row": 5}]},
    )
    task = Task(uuid4(), "import_apply", {"import_id": str(row.id), PROJECT: "p"}, None, "c", 1)
    counted = counted_import(cast("Session", Held(row)), task)
    assert counted is not None
    assert (counted.kind, counted.applied, counted.rows) == (kind, True, 7)
    row.report, row.status = None, "analysing"
    counted = counted_import(cast("Session", Held(row)), task)
    assert counted is not None
    assert (counted.applied, counted.rows) == (False, 0)


def test_an_export_through_the_handlers_of_the_worker_is_counted_once_committed(
    database: Database,
    queue: TaskQueue,
    worker: Worker,
    counted: Counted,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-4420] « les exports par format et par issue »: the ``export`` handler of
    # ``waterfall.worker.main.handlers`` counts in the metrics it is given, after its commit.

    def written(*_args: object) -> dict[str, str]:
        return {"object_key": "exports/x"}

    monkeypatch.setattr(exchanges, "run_export", written)
    with logging_context(correlation_id="request-3f6a"), database.transaction() as session:
        task_id = submit(session, queue, "export", None, {"kind": "estimate"})
    run(worker)
    with database.transaction() as session:
        row = session.scalar(select(BackgroundTask).where(BackgroundTask.id == task_id))
        assert row is not None
        assert row.status == "succeeded"
    assert value(counted.read(), f"{EXPORTS}_total", kind="estimate", outcome="succeeded") == 1


def submitted_export(worker: Worker) -> UUID:
    """Submit an export of the estimate, as a request does, to a worker; give its task."""
    with logging_context(correlation_id="request-3f6a"), worker.database.transaction() as session:
        return submit(session, worker.queue, "export", None, {"kind": "estimate"})


def status_of(worker: Worker, task_id: UUID) -> str:
    """Read the status of a task, in the database of a worker."""
    with worker.database.transaction() as session:
        row = session.get(BackgroundTask, task_id)
        assert row is not None
        return row.status


def exported(counted: Counted, outcome: str) -> float:
    """Read the exports of the estimate ended with an outcome."""
    return value(counted.read(), f"{EXPORTS}_total", kind="estimate", outcome=outcome) or 0


def deadlocked() -> OperationalError:
    """Give the error a statement PostgreSQL aborted to resolve a deadlock raises."""
    return OperationalError("SELECT", {}, DeadlockDetected("deadlock detected"))


def passing(cause: str) -> Exception:
    """Give a failure that may pass: a stall of a component, or a deadlock."""
    if cause == "deadlock":
        return deadlocked()
    return RetriedError(UnavailableError(COMPONENT_UNAVAILABLE), untraced)


def untraced(_session: Session) -> None:
    """Leave no trace of a failure."""


def raising_deadlock(*_args: object) -> Never:
    """Abort a flush as PostgreSQL aborts a statement to resolve a deadlock."""
    raise deadlocked()


@pytest.mark.parametrize("cause", ["stall", "deadlock"])
def test_an_export_that_never_passes_is_counted_failed_once_on_its_last_attempt(
    worker: Worker,
    counted: Counted,
    monkeypatch: pytest.MonkeyPatch,
    cause: str,
) -> None:
    # [US-4420] #6122: through ``Worker.run_task``, an attempt the worker takes again (``retries``)
    # counts nothing; the last fails the task, and the export is counted ``failed`` once.
    def failing(*_args: object) -> Never:
        raise passing(cause)

    monkeypatch.setattr(exchanges, "run_export", failing)
    task_id = submitted_export(worker)
    for _ in range(MAX_ATTEMPTS - 1):
        assert not worker.run_task(task_id)
        assert counted.read() == {}
    assert worker.run_task(task_id)
    assert status_of(worker, task_id) == "failed"
    assert (exported(counted, "failed"), exported(counted, "succeeded")) == (1, 0)


@pytest.mark.parametrize("cause", ["stall", "deadlock"])
def test_an_export_taken_again_after_a_failure_that_passes_is_counted_once_it_succeeds(
    worker: Worker,
    counted: Counted,
    monkeypatch: pytest.MonkeyPatch,
    cause: str,
) -> None:
    # [US-4420] #6122: the attempt that failed and is taken again counts nothing; the one that
    # succeeds counts the export ``succeeded``, once.
    attempts: list[int] = []

    def once_failing(_session: Session, task: Task, _bucket: Bucket) -> dict[str, str]:
        attempts.append(task.attempt)
        if task.attempt == 1:
            raise passing(cause)
        return {"object_key": "exports/x"}

    monkeypatch.setattr(exchanges, "run_export", once_failing)
    task_id = submitted_export(worker)
    assert not worker.run_task(task_id)
    assert counted.read() == {}
    assert worker.run_task(task_id)
    assert attempts == [1, 2]
    assert status_of(worker, task_id) == "succeeded"
    assert (exported(counted, "succeeded"), exported(counted, "failed")) == (1, 0)


@pytest.mark.parametrize("attempt", [1, MAX_ATTEMPTS])
@pytest.mark.parametrize("cause", ["refused", "deadlock"])
def test_an_export_whose_savepoint_is_not_released_is_never_counted_succeeded(
    worker: Worker,
    counted: Counted,
    monkeypatch: pytest.MonkeyPatch,
    attempt: int,
    cause: str,
) -> None:
    # [US-4420] #6122: the handler returned and left its success to count, then the release of its
    # savepoint failed — a write PostgreSQL refuses at the flush, or a deadlock —: the task fails,
    # or is taken again, and the export is never counted ``succeeded`` — nor ``failed``: the
    # handler returned, and the counter of the tasks alone says the task failed (``attempted``).
    def unreleased(session: Session, *_args: object) -> dict[str, str]:
        if cause == "deadlock":
            event.listen(session, "before_flush", raising_deadlock, once=True)
        session.add(BackgroundTask(id=uuid4()))
        return {"object_key": "exports/x"}

    monkeypatch.setattr(exchanges, "run_export", unreleased)
    task_id = submitted_export(worker)
    with worker.database.transaction() as session:
        attempts = BackgroundTask.attempts
        session.execute(
            update(BackgroundTask)
            .where(BackgroundTask.id == task_id)
            .values({attempts: attempt - 1})
        )
    ended = worker.run_task(task_id)
    assert ended is (attempt == MAX_ATTEMPTS or cause == "refused")
    assert (exported(counted, "succeeded"), exported(counted, "failed")) == (0, 0)
    assert status_of(worker, task_id) == ("failed" if ended else "running")


def test_a_hook_that_fails_after_the_commit_is_logged_and_the_others_still_run(
    database: Database, queue: TaskQueue, logs: Logs
) -> None:
    # [US-4420] #6122: what a handler left for the end of its task (``after_end``) runs once the
    # end is committed; one that raises is logged under the task, alone, and stops neither the
    # worker nor the hooks after it.
    ran: list[str] = []

    def broken() -> None:
        message = "the counter is gone"
        raise RuntimeError(message)

    def handler(session: Session, _task: Task) -> dict[str, str]:
        after_end(session, broken)
        after_end(session, lambda: ran.append("after"))
        return {}

    hooked = Worker(database, queue, {"export": handler}, "worker")
    task_id = submitted_export(hooked)
    assert hooked.run_task(task_id)
    assert status_of(hooked, task_id) == "succeeded"
    assert ran == ["after"]
    [failed] = logs.named("task.hook_failed")
    assert (failed["task_id"], failed["level"]) == (str(task_id), "error")
    assert "the counter is gone" in failed["exception"]
