# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An entry asked while a revision of its project is marked is refused at once (US-5410/L1, #6753).

The marking runs for real in a transaction of its own, left open once it has written: it holds
every lock it takes, its task committed as the request left it. The entries go through the service,
whose sessions give a lock one millisecond: one that waited for the marking would be refused by the
delay (503, ``lock_not_obtained``), so that a 409 naming ``no_background_task_running`` proves it
asked for none of them, without a clock.

What the refusal must not change is held beside: the order of the conditions the contract gives,
and the judgement under the lock, for a task submitted once the entry has read there was none.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from threading import Event
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from actual_costs_import_support import analysed, declare, extraction, in_progress, line, subproject
from estimate_support import Lines, costing
from fastapi.testclient import TestClient
from history_support import counter, link, undo
from imports_trial import apply, deposited, import_worker, open_import
from nodes_support import Tree, refusal, signed_in
from occurrence_support import Occurring, occurring
from paste_support import apply as confirm_paste
from paste_support import block
from projects_support import PROJECTS, Scene, put_in_state
from projects_support import scene as make_scene
from risks_support import concurrently, costed, material
from sqlalchemy import delete, event, func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from support import ContractClient
from test_revision_mark import ask_marking

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.cost_settings.records import NATURES_LOCK
from waterfall.core.projects.interface import refuse_while_task_runs
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.interface import run_marking
from waterfall.core.revisions.tables import Revision
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ConflictError
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import PROJECT, BackgroundTask, submit

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket
    from waterfall.worker.runner import Worker

pytestmark = pytest.mark.story("US-5410")

type Entry = Callable[[], Any]

PACKAGE: dict[str, Any] = {"label": "Lot", "order_items": []}
RUNNING = "no_background_task_running"
# What the reading of the background tasks of a project asks of their payload, and no other does.
TASK_READ = "background_task.payload ->>"
# The clauses and the functions by which a statement asks for a lock.
LOCKING = ("FOR UPDATE", "FOR SHARE", "FOR NO KEY UPDATE", "FOR KEY SHARE", "pg_advisory")
# The sessions that hold the lock of the natures alone, or ask for it: a share waits behind both.
NATURES_TAKEN = text(
    "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND mode = 'ExclusiveLock' "
    "AND database = (SELECT oid FROM pg_database WHERE datname = current_database()) "
    "AND (classid::bigint << 32) | objid::bigint = :key"
)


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
    app = create_app(import_services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the analysis of an import."""
    return import_worker(database, queue, backups_bucket)


@pytest.fixture
def ready(api: ContractClient, stage: Scene) -> Occurring:
    """Give a project In progress, its reference, its current revision and a risk identified."""
    ready = occurring(api, costed(api, stage, costing(stage.database)))
    in_progress(stage)
    subproject(api, stage)
    declare(stage.database)
    return ready


@dataclass(frozen=True)
class Asked:
    """The entries of a project, each prepared on what was read before a marking runs."""

    ready: Occurring
    tree: Tree
    entries: Mapping[str, Entry]


def current(ready: Occurring) -> Tree:
    """Give the main structure of the current revision of the project."""
    return Tree(ready.api, ready.project.stage, ready.revision)


def risk_entries(ready: Occurring) -> dict[str, Entry]:
    """Prepare the entries of the risk of the project."""
    risks, risk = ready.risks, ready.read()
    return {
        "declare a risk": lambda: risks.declare(label="Grève"),
        "provision a risk": lambda: risks.provision(risk, provision_task_id=None),
        "review a risk": lambda: risks.review(risk, probability="0.5"),
        "delete a risk": lambda: risks.remove(risk),
        "confirm an occurrence": lambda: ready.api.post(
            f"{ready.path}/occurrence",
            headers=risks.headers,
            json={"confirmed": True, "main_structure_lock_version": 1, "risk_lock_version": 1},
        ),
    }


def cost_entries(ready: Occurring, worker: Worker) -> dict[str, Entry]:
    """Prepare the opening of an import of the actual costs, and the application of another."""
    api, stage = ready.api, ready.project.stage
    applied = analysed(api, stage, worker, extraction([line()]))["import_id"]
    upload = deposited(api, stage.manager, extraction([line(number="5100009999")]))
    project_id = stage.project["project_id"]
    return {
        "open an import of actual costs": lambda: open_import(
            api, stage.manager, project_id, upload, kind="actual_costs"
        ),
        "apply an import of actual costs": lambda: apply(api, stage, applied),
    }


def revision_entries(ready: Occurring) -> dict[str, Entry]:
    """Prepare the entries of the structures of the revision, and of the project beside it."""
    api, stage = ready.api, ready.project.stage
    headers = stage.manager.headers
    base = f"{PROJECTS}/{stage.project['project_id']}"
    structures = f"{base}/revisions/{ready.revision['revision_id']}/structures"
    opened = api.post(structures, headers=headers, json={"kind": "amendment", "label": "Un"})
    assert opened.status_code == 201, opened.text
    amendment = f"{structures}/{opened.json()['structure_id']}"
    main = ready.main_path()
    broken = api.get(f"{base}/work-breakdown", headers=headers).json()
    counters = {"main_structure_lock_version": 1, "structure_lock_version": 1}
    return {
        "open an amendment": lambda: api.post(
            structures, headers=headers, json={"kind": "amendment", "label": "Deux"}
        ),
        "abandon an amendment": lambda: api.delete(f"{amendment}?lock_version=1", headers=headers),
        "update an amendment": lambda: api.post(
            f"{amendment}/rebase", headers=headers, json={"confirmed": True, **counters}
        ),
        "label a structure": lambda: api.patch(
            main, headers=headers, json={"label": "Devis", "lock_version": 1}
        ),
        "write the work breakdown": lambda: api.put(
            f"{base}/work-breakdown",
            headers=headers,
            json={"work_packages": [PACKAGE], "lock_version": broken["lock_version"]},
        ),
    }


def tree_entries(ready: Occurring, realm: TestRealm) -> tuple[Tree, dict[str, Entry]]:
    """Prepare the entries of the tasks and of the lines of the main structure."""
    api, stage = ready.api, ready.project.stage
    tree, who = current(ready), signed_in(stage, realm)
    lines = Lines(tree)
    # The change to undo is that of an account in a session, which keeps a history.
    assert tree.create("À défaire", who).status_code == 201
    study, work = (
        next(each for each in tree.items("?kinds=task") if each["task"]["label"] == label)
        for label in ("Étude", "Réalisation")
    )
    priced = next(each for each in tree.items() if each["parent_id"] == study["node_id"])
    plan = api.post(
        f"{tree.path}/nodes/paste-preview",
        headers=stage.manager.headers,
        json=block(tree, study["node_id"], "label", [["Études"]]),
    )
    assert plan.status_code == 200, plan.text
    version = counter(tree)
    headers = stage.manager.headers

    def put(node: dict[str, Any], what: str, **body: Any) -> Any:
        sent = {"lock_version": node["lock_version"], **body}
        return api.put(f"{tree.path}/nodes/{node['node_id']}/{what}", headers=headers, json=sent)

    return tree, {
        "create a task": lambda: tree.create("Revue"),
        "enter an inert cell": lambda: tree.change(study, label="Études"),
        "enter a duration": lambda: tree.change(study, duration={"value": "9", "unit": "d"}),
        "link two tasks": lambda: link(tree, work, stage.manager, study),
        "move a task": lambda: api.post(
            f"{tree.path}/nodes/move",
            headers=headers,
            json={"node_ids": [work["node_id"]], "parent_id": None, "lock_version": version},
        ),
        "delete a task": lambda: api.delete(
            f"{tree.path}/nodes/{work['node_id']}?lock_version={work['lock_version']}",
            headers=headers,
        ),
        "inscribe a task": lambda: put(study, "tracking", entries=[]),
        "start a task": lambda: put(study, "progress", progress="started"),
        "paste": lambda: confirm_paste(tree, plan.json(), lock_version=version),
        "undo": lambda: undo(tree, who),
        "create a line": lambda: lines.create(
            study, **material(ready.project.costs, "Bornes", "10.00")
        ),
        "enter a line": lambda: lines.change(priced, quantity="2"),
        "re-estimate a line": lambda: put(
            priced, "remaining", reestimated_amount_basis={"quantity": "3"}
        ),
    }


@pytest.fixture
def asked(ready: Occurring, realm: TestRealm, worker: Worker) -> Asked:
    """Prepare the entries of every family, before any marking runs."""
    beside = {**revision_entries(ready), **risk_entries(ready), **cost_entries(ready, worker)}
    tree, written = tree_entries(ready, realm)
    return Asked(ready, tree, {**written, **beside})


@contextmanager
def impatient(engine: Engine) -> Generator[None]:
    """Have every transaction of the service give up a lock it does not get in a millisecond."""

    def bound(connection: Any) -> None:
        connection.exec_driver_sql("SET LOCAL lock_timeout = '1ms'")

    event.listen(engine, "begin", bound)
    try:
        yield
    finally:
        event.remove(engine, "begin", bound)


def current_revision(ready: Occurring) -> dict[str, Any]:
    """Read the current revision of the project, at the counter it has now."""
    stage = ready.project.stage
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions/{ready.revision['revision_id']}"
    answer = ready.api.get(path, headers=stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


@contextmanager
def marking(ready: Occurring) -> Generator[None]:
    """Hold the current revision being marked: the marking has run, and does not commit.

    A change of a nature of cost waits behind it, or holds the natures if the marking does not
    share them: either way a share of them, the first lock an entry asks for, would wait too.
    """
    stage = ready.project.stage
    answer = ask_marking(ready.api, stage, current_revision(ready), version_name="v2.0")
    assert answer.status_code == 202, answer.text
    released = Event()

    def change_a_nature() -> None:
        with stage.owner.begin() as connection:
            connection.execute(select(func.pg_advisory_xact_lock(NATURES_LOCK)))
            released.wait(60)

    with (
        concurrently() as started,
        logging_context(correlation_id="marking-held"),
        Session(stage.owner) as session,
    ):
        task = session.get_one(BackgroundTask, UUID(answer.json()["task_id"]))
        run_marking(session, task.payload, Act(stage.manager.user_id, utc_now()), task.id)
        changing = started(change_a_nature)
        try:
            with stage.owner.connect() as watching:
                while not watching.scalar(NATURES_TAKEN, {"key": NATURES_LOCK}):
                    assert not changing.done()
                    watching.rollback()
            yield
        finally:
            released.set()
            session.rollback()


def held(ready: Occurring) -> list[str]:
    """Name what a transaction holds against a share of it: the revision, its project."""
    found: list[str] = []
    for table, key in (
        (Revision, ready.revision["revision_id"]),
        (Project, str(ready.project.project_id)),
    ):
        row = select(table.id).where(table.id == UUID(key)).with_for_update(read=True, nowait=True)
        with ready.project.stage.owner.connect() as connection:
            try:
                connection.execute(row)
            except OperationalError:
                found.append(table.__tablename__)
    return found


def missing(answer: Any) -> str:
    """Name what an answer refuses: the condition of a 409, the status and the code otherwise."""
    if answer.status_code < 400:
        return str(answer.status_code)
    status, code, params = refusal(answer)
    return params.get("missing_condition") or f"{status} {code}"


@pytest.mark.requirement("WF-IHM-0090-A")
def test_every_entry_asked_while_a_revision_is_marked_is_refused_at_once_naming_the_task(
    asked: Asked,
) -> None:
    # « une saisie concurrente du marquage, sur le même projet, est refusée aussitôt en nommant le
    # traitement en cours […], sans attendre le verrou que le marquage tient, et jamais par un 503 »
    engine = asked.ready.project.stage.database.engine
    with marking(asked.ready):
        assert held(asked.ready) == ["revision", "project"]
        with impatient(engine):
            answers = {name: missing(entry()) for name, entry in asked.entries.items()}
    assert answers == dict.fromkeys(asked.entries, RUNNING)


def test_an_entry_that_judges_no_background_task_does_wait_for_the_marking(asked: Asked) -> None:
    # The proof of the test above: the identity of a risk, which the contract does not refuse for a
    # background task (#7609), asks for a lock the marking holds, and is refused by the delay.
    ready = asked.ready
    with marking(ready), impatient(ready.project.stage.database.engine):
        answer = ready.risks.update(ready.risk, description="Grue louée.")
    assert answer.status_code == 503, answer.text


def test_an_import_refused_while_a_revision_is_marked_is_applied_once_it_is_not(
    asked: Asked,
) -> None:
    # The refusal passes with the task: it does not spoil the import, which keeps its file.
    entry = asked.entries["apply an import of actual costs"]
    with marking(asked.ready), impatient(asked.ready.project.stage.database.engine):
        assert missing(entry()) == RUNNING
    withdrawn(asked.ready)
    assert entry().status_code == 202


def withdrawn(ready: Occurring) -> None:
    """Withdraw every task that names the project, as if none had been asked."""
    named = BackgroundTask.payload[PROJECT].astext == str(ready.project.project_id)
    with ready.project.stage.owner.begin() as connection:
        connection.execute(delete(BackgroundTask).where(named))


def submitted(ready: Occurring, queue: TaskQueue) -> UUID:
    """Submit a marking of the project, committed, without any judgement nor lock; give its task."""
    stage = ready.project.stage
    payload = {PROJECT: str(ready.project.project_id)}
    with logging_context(correlation_id="marking-raced"), stage.database.transaction() as session:
        return submit(session, queue, "revision_mark", stage.manager.user_id, payload)


@contextmanager
def task_after_the_first_reading(ready: Occurring, queue: TaskQueue) -> Generator[list[str]]:
    """Submit a marking right after a request has read that none runs; give what it sends then."""
    engine = ready.project.stage.database.engine
    sent: list[str] = []
    submitting = False
    raced = False

    def hear(*arguments: Any) -> None:
        nonlocal submitting, raced
        statement = str(arguments[2])
        if submitting:
            return
        if raced:
            sent.append(statement)
        elif TASK_READ in statement:
            submitting = raced = True
            submitted(ready, queue)
            submitting = False

    event.listen(engine, "after_cursor_execute", hear)
    try:
        yield sent
    finally:
        event.remove(engine, "after_cursor_execute", hear)


@pytest.mark.requirement("WF-IHM-0090-A")
def test_a_task_submitted_between_the_reading_and_the_lock_is_judged_under_the_lock(
    asked: Asked, queue: TaskQueue
) -> None:
    # The race the reading leaves: the entry has read that no task runs, one is submitted, and the
    # entry, its locks taken, reads it there and is refused as before.
    ready = asked.ready
    families = (
        "create a task",
        "enter an inert cell",
        "paste",
        "undo",
        "open an amendment",
        "create a line",
        "re-estimate a line",
        "review a risk",
        "open an import of actual costs",
        "apply an import of actual costs",
        "write the work breakdown",
    )
    for name in families:
        with task_after_the_first_reading(ready, queue) as sent:
            assert missing(asked.entries[name]()) == RUNNING, name
        read = next(i for i, each in enumerate(sent) if TASK_READ in each)
        locked = [each for each in sent[:read] if any(clause in each for clause in LOCKING)]
        assert locked, name
        withdrawn(ready)


@contextmanager
def rows_locked(ready: Occurring) -> Generator[None]:
    """Hold the revisions of the project, then the project, as a marking does."""
    project_id = ready.project.project_id
    with ready.project.stage.owner.connect() as connection:
        of_project = select(Revision.id).where(Revision.project_id == project_id)
        connection.execute(of_project.with_for_update())
        connection.execute(select(Project.id).where(Project.id == project_id).with_for_update())
        yield


def test_the_conditions_named_before_the_task_are_still_named_first_and_without_waiting(
    asked: Asked, queue: TaskQueue
) -> None:
    ready, tree = asked.ready, asked.tree
    api, stage = ready.api, ready.project.stage
    project_id = str(ready.project.project_id)
    base, headers = f"{PROJECTS}/{project_id}", stage.manager.headers
    marked = f"{base}/revisions/{ready.first['revision_id']}"
    listed = api.get(f"{marked}/structures", headers=headers).json()
    kept = next(each["structure_id"] for each in listed if each["kind"] == "main")
    counted = api.get(marked, headers=headers).json()["lock_version"]
    task = {"kind": "task", "parent_id": None, "task": {"label": "Revue"}}
    rates = {"cost_category_ids": [str(ready.project.costs.labour)], "lock_version": 99}
    broken: dict[str, Any] = {"work_packages": [PACKAGE], "lock_version": 1}

    def create(revision: str, structure: object) -> Any:
        path = f"{revision}/structures/{structure}/nodes"
        return api.post(path, headers=headers, json=task)

    def rate(lock_version: int) -> Any:
        sent = {**rates, "lock_version": lock_version}
        return api.post(f"{marked}/rate-update", headers=headers, json=sent)

    def refused() -> dict[str, str]:
        current_path = f"{base}/revisions/{ready.revision['revision_id']}"
        return {
            "a marked revision": missing(create(marked, kept)),
            "an unknown structure": missing(create(current_path, uuid4())),
            "a structure with tasks": missing(
                api.post(f"{current_path}/skeleton", headers=headers)
            ),
            "rates at another counter": missing(rate(99)),
            "rates of a marked revision": missing(rate(counted)),
            "a contributor who writes the work breakdown": missing(
                api.put(f"{base}/work-breakdown", headers=stage.participant.headers, json=broken)
            ),
            "a deposit unknown": missing(
                open_import(api, stage.manager, project_id, str(uuid4()), kind="actual_costs")
            ),
            "an import of actual costs": missing(asked.entries["open an import of actual costs"]()),
            "a risk": missing(asked.entries["review a risk"]()),
            "the work breakdown": missing(asked.entries["write the work breakdown"]()),
        }

    submitted(ready, queue)
    engine = stage.database.engine
    with rows_locked(ready), impatient(engine):
        in_progress_now = refused()
    before = {
        "a marked revision": "revision_draft",
        "an unknown structure": "404 NOT_FOUND",
        "a structure with tasks": "main_structure_without_tasks",
        "rates at another counter": "412 STALE_LOCK_VERSION",
        "rates of a marked revision": "revision_draft",
        "a contributor who writes the work breakdown": "is_project_manager",
        "a deposit unknown": "404 NOT_FOUND",
    }
    assert in_progress_now == {
        **before,
        "an import of actual costs": RUNNING,
        "a risk": RUNNING,
        "the work breakdown": RUNNING,
    }
    put_in_state(stage.owner, project_id, "pricing")
    with rows_locked(ready), impatient(engine):
        assert refused()["an import of actual costs"] == "project_in_progress"
    put_in_state(stage.owner, project_id, "completed")
    with rows_locked(ready), impatient(engine):
        terminal = refused()
    assert {name for name, lacking in terminal.items() if lacking == "project_not_terminal"} == {
        "a marked revision",
        "a deposit unknown",
        "an import of actual costs",
        "a risk",
        "the work breakdown",
    }
    assert tree.items()


def test_the_task_that_writes_itself_is_not_refused_before_its_locks(
    ready: Occurring, queue: TaskQueue
) -> None:
    # The application of an import writes under its own task, which does not suspend its writes.
    task_id = submitted(ready, queue)
    project_id = ready.project.project_id
    with ready.project.stage.database.transaction() as session:
        refuse_while_task_runs(session, project_id, task_id)
        with pytest.raises(ConflictError) as refused:
            refuse_while_task_runs(session, project_id)
    assert refused.value.params == {"missing_condition": RUNNING}
