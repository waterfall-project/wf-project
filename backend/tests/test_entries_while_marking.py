# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An entry asked while a revision of its project is marked is refused at once (US-5410/L1, #6753).

The marking runs for real in a transaction of its own, left open once it has written: it holds
every lock it takes, its task committed as the request left it. The entries go through the service,
whose sessions give a lock one millisecond: one that waited for the marking would be refused by the
delay (503, ``lock_not_obtained``), so that a 409 naming ``no_background_task_running`` proves it
asked for none of them, without a clock.

The commands of the revisions and the exits of the project, which are no entries, are refused the
same way: their contract names the task too (US-5410/L2, #7833).

What the refusal must not change is held beside: the order of the conditions the contract gives,
and the judgement under the lock, for a task submitted once the entry has read there was none.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
from threading import Event
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from actual_costs_import_support import analysed, declare, extraction, in_progress, line, subproject
from estimate_import_support import opening as open_estimate
from estimate_import_support import workbook as estimate_workbook
from estimate_support import Lines, costing
from fastapi.testclient import TestClient
from history_support import counter, link, redo, undo, undone
from imports_trial import apply, deposited, import_worker, open_import, run
from nodes_support import Tree, opened, refusal, signed_in
from occurrence_support import Occurring, occurring
from paste_support import apply as confirm_paste
from paste_support import block
from project_activity_support import activity, own_rate
from projects_support import PROJECTS, Scene, put_in_state
from projects_support import scene as make_scene
from remaining_import_support import opening as open_remaining
from remaining_import_support import workbook as remaining_workbook
from risks_support import concurrently, costed, material, recompose
from sqlalchemy import delete, event, func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from support import ContractClient
from test_msproject_import import opening as open_planning
from test_msproject_import import planning, task
from test_revision_mark import ask_marking

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.cost_settings.records import NATURES_LOCK
from waterfall.core.projects.interface import refuse_while_task_runs
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.interface import run_marking, run_opening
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
# The SQLSTATE of a lock not obtained within ``lock_timeout``.
LOCK_NOT_AVAILABLE = "55P03"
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
    revision = f"{base}/revisions/{ready.revision['revision_id']}"
    structures = f"{revision}/structures"
    made = api.post(structures, headers=headers, json={"kind": "amendment", "label": "Un"})
    assert made.status_code == 201, made.text
    amendment = f"{structures}/{made.json()['structure_id']}"
    other = activity(stage.database, "ACT", "Essais en usine")
    # The project takes an activity rated apart: the revision keeps the rates it was priced at, and
    # its proposal presents them, to be applied.
    taken = activity(stage.database, "MES", "Mise en service")
    year = current_revision(ready)["reference_year"]
    own_rate(stage.database, ready.project.costs.labour, taken, "91.00", year)
    tree = current(ready)
    Lines(tree).made(
        tree.made("Pose"), quantity="1", resource_role_id=str(ready.project.costs.role), hours="1"
    )
    before = api.get(base, headers=headers).json()["lock_version"]
    changed = api.patch(
        base, headers=headers, json={"activity_id": str(taken), "lock_version": before}
    )
    assert changed.status_code == 200, changed.text
    settings = api.get(base, headers=headers).json()["lock_version"]
    read = current_revision(ready)["lock_version"]
    rates = {"cost_category_ids": [str(ready.project.costs.labour)], "lock_version": read}
    merge = {"confirmed": True, "version_name": "v3.0", "amendment_lock_version": 1}
    own = (ready.revision["revision_id"], ready.read()["structure_id"])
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
        "merge an amendment": lambda: api.post(
            f"{amendment}/merge",
            headers=headers,
            json={**merge, "main_structure_lock_version": 1},
        ),
        "apply a rate update": lambda: api.post(
            f"{revision}/rate-update", headers=headers, json=rates
        ),
        "recompose an own estimate": lambda: recompose(api, ready.project, own),
        "change the inflation rate": lambda: api.patch(
            base, headers=headers, json={"inflation_rate": "0.03", "lock_version": settings}
        ),
        "change the activity": lambda: api.patch(
            base, headers=headers, json={"activity_id": str(other), "lock_version": settings}
        ),
    }


def command_entries(ready: Occurring) -> dict[str, Entry]:
    """Prepare the commands of the revisions and the exits of the project, which are no entries.

    Their contract names the background task, and they ask for the locks a marking holds (#7833).
    """
    api, stage = ready.api, ready.project.stage
    headers = stage.manager.headers
    base = f"{PROJECTS}/{stage.project['project_id']}"
    revision = current_revision(ready)
    path = f"{base}/revisions/{revision['revision_id']}"
    settings = api.get(base, headers=headers).json()["lock_version"]

    def leave(**fate: Any) -> Any:
        sent = {"to_state": "completed", "confirmed": True, "lock_version": settings, **fate}
        return api.post(f"{base}/exit", headers=headers, json=sent)

    return {
        "mark the revision": lambda: ask_marking(api, stage, revision, version_name="v3.0"),
        "abandon the revision": lambda: api.delete(
            f"{path}?lock_version={revision['lock_version']}", headers=headers
        ),
        "designate the reference": lambda: api.put(
            f"{base}/reference-revision",
            headers=headers,
            json={
                "revision_id": ready.first["revision_id"],
                "confirmed": True,
                "lock_version": settings,
            },
        ),
        "exit the project": leave,
        "exit and abandon": lambda: leave(current_revision={"action": "abandon"}),
        "exit and mark": lambda: leave(current_revision={"action": "mark", "version_name": "v3.0"}),
    }


def structure_import_entries(ready: Occurring, worker: Worker) -> dict[str, Entry]:
    """Prepare the openings and the applications of the imports of a structure, of each kind.

    After every write of the structures: an application is refused for a structure written since
    its analysis. The estimate aims at the amendment, the main structure of a project In progress
    taking none.
    """
    api, stage = ready.api, ready.project.stage
    headers = stage.manager.headers
    project_id = stage.project["project_id"]
    revision = f"{PROJECTS}/{project_id}/revisions/{ready.revision['revision_id']}"
    listed = api.get(f"{revision}/structures", headers=headers).json()
    amendment = next(each["structure_id"] for each in listed if each["kind"] == "amendment")
    contents: dict[str, tuple[str, bytes, Callable[..., Any], str | None]] = {
        "an estimate": ("estimate", estimate_workbook([]), open_estimate, amendment),
        "a remaining to commit": ("remaining", remaining_workbook({}), open_remaining, None),
        "a planning of MS Project": (
            "ms_project_schedule",
            planning(task(1, "Étude")),
            open_planning,
            None,
        ),
    }
    entries: dict[str, Entry] = {}
    for name, (kind, content, opening, aimed_at) in contents.items():
        upload = deposited(api, stage.manager, content)
        body: dict[str, Any] = {"kind": kind}
        if aimed_at is not None:
            body["structure_id"] = aimed_at
        answer = open_import(api, stage.manager, project_id, upload, **body)
        assert answer.status_code == 202, answer.text
        import_id = answer.json()["import_id"]
        run(worker)
        entries[f"apply {name}"] = partial(apply, api, stage, import_id)
        entries[f"open {name}"] = partial(opening, api, stage, content)
    return entries


def tree_entries(ready: Occurring, realm: TestRealm) -> tuple[Tree, dict[str, Entry]]:
    """Prepare the entries of the tasks and of the lines of the main structure."""
    api, stage = ready.api, ready.project.stage
    tree, who = current(ready), signed_in(stage, realm)
    lines = Lines(tree)
    # The changes to undo and to redo are those of an account in a session, which keeps a history.
    for label in ("À défaire", "À rétablir"):
        assert tree.create(label, who).status_code == 201
    undone(tree, who)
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
        "redo": lambda: redo(tree, who),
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
    imported = structure_import_entries(ready, worker)
    commands = command_entries(ready)
    return Asked(ready, tree, {**written, **beside, **imported, **commands})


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
def marking(api: ContractClient, stage: Scene, revision_id: str) -> Generator[None]:
    """Hold the current revision being marked: the marking has run, and does not commit.

    A change of a nature of cost waits behind it, or holds the natures if the marking does not
    share them: either way a share of them, the first lock an entry asks for, would wait too.
    """
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions/{revision_id}"
    read = api.get(path, headers=stage.manager.headers)
    assert read.status_code == 200, read.text
    answer = ask_marking(api, stage, read.json(), version_name="v2.0")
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


def held(stage: Scene, revision_id: str) -> list[str]:
    """Name what a transaction holds against a share of it: the revision, its project."""
    found: list[str] = []
    for table, key in (
        (Revision, revision_id),
        (Project, stage.project["project_id"]),
    ):
        row = select(table.id).where(table.id == UUID(key)).with_for_update(read=True, nowait=True)
        with stage.owner.connect() as connection:
            try:
                connection.execute(row)
            except OperationalError:
                found.append(table.__tablename__)
    return found


@contextmanager
def marked(ready: Occurring) -> Generator[None]:
    """Hold the current revision of the project made ready being marked."""
    with marking(ready.api, ready.project.stage, ready.revision["revision_id"]):
        yield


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
    with marked(asked.ready):
        assert held(asked.ready.project.stage, asked.ready.revision["revision_id"]) == [
            "revision",
            "project",
        ]
        with impatient(engine):
            answers = {name: missing(entry()) for name, entry in asked.entries.items()}
    assert answers == dict.fromkeys(asked.entries, RUNNING)


def test_a_lock_the_marking_holds_is_given_up_at_once_by_a_session_of_the_service(
    asked: Asked,
) -> None:
    # The proof of the test above: a transaction of the engine of the service waits one millisecond,
    # and the row of the project, held by the marking, is refused to it for that delay.
    ready = asked.ready
    engine = ready.project.stage.database.engine
    row = select(Project.id).where(Project.id == ready.project.project_id).with_for_update()
    with marked(ready), impatient(engine), engine.begin() as connection:
        assert connection.scalar(text("SHOW lock_timeout")) == "1ms"
        with pytest.raises(OperationalError) as given_up:
            connection.execute(row)
    assert getattr(given_up.value.orig, "sqlstate", None) == LOCK_NOT_AVAILABLE


@pytest.mark.requirement("WF-IHM-0090-A")
def test_the_skeleton_asked_while_a_revision_without_task_is_marked_is_refused_at_once(
    api: ContractClient, stage: Scene
) -> None:
    revision_id = opened(api, stage)["revision_id"]
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions/{revision_id}/skeleton"
    with marking(api, stage, revision_id), impatient(stage.database.engine):
        answer = api.post(path, headers=stage.manager.headers)
    assert missing(answer) == RUNNING


@contextmanager
def opening_held(api: ContractClient, stage: Scene) -> Generator[None]:
    """Hold the first revision of the project being opened: its task has run, uncommitted."""
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions"
    answer = api.post(path, headers=stage.manager.headers, json={})
    assert answer.status_code == 202, answer.text
    with logging_context(correlation_id="opening-held"), Session(stage.owner) as session:
        task = session.get_one(BackgroundTask, UUID(answer.json()["task_id"]))
        run_opening(session, task.payload, Act(stage.manager.user_id, utc_now()), task.id)
        try:
            yield
        finally:
            session.rollback()


@pytest.mark.requirement("WF-IHM-0090-A")
def test_an_opening_asked_while_a_revision_is_opened_or_marked_is_refused_at_once(
    api: ContractClient, stage: Scene
) -> None:
    # The opening under way holds the project, as the marking does. During a marking, the project
    # bears a current revision, which the contract names before the task.
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions"

    def ask() -> str:
        return missing(api.post(path, headers=stage.manager.headers, json={}))

    with opening_held(api, stage), impatient(stage.database.engine):
        assert ask() == RUNNING
    with stage.owner.begin() as connection:
        connection.execute(delete(BackgroundTask))
    revision_id = opened(api, stage)["revision_id"]
    with marking(api, stage, revision_id), impatient(stage.database.engine):
        assert ask() == "no_current_revision"


def test_an_import_refused_while_a_revision_is_marked_is_applied_once_it_is_not(
    asked: Asked,
) -> None:
    # The refusal passes with the task: it does not spoil the import, which keeps its file.
    entry = asked.entries["apply an import of actual costs"]
    with marked(asked.ready), impatient(asked.ready.project.stage.database.engine):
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
        "change the inflation rate",
        "change the activity",
        "mark the revision",
        "abandon the revision",
        "designate the reference",
        "exit the project",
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
    settings = api.get(base, headers=headers).json()["lock_version"]
    draft = current_revision(ready)

    def merge() -> Any:
        sent = {
            "confirmed": True,
            "version_name": "v3.0",
            "main_structure_lock_version": 1,
            "amendment_lock_version": 1,
        }
        return api.post(f"{marked}/structures/{kept}/merge", headers=headers, json=sent)

    def mark(revision: dict[str, Any], **sent: Any) -> Any:
        return ask_marking(api, stage, revision, version_name="v3.0", **sent)

    def abandon(revision_id: str, lock_version: int) -> Any:
        path = f"{base}/revisions/{revision_id}?lock_version={lock_version}"
        return api.delete(path, headers=headers)

    def designate(revision_id: str, lock_version: int = settings) -> Any:
        sent = {"revision_id": revision_id, "confirmed": True, "lock_version": lock_version}
        return api.put(f"{base}/reference-revision", headers=headers, json=sent)

    def leave(to_state: str, lock_version: int = settings) -> Any:
        sent = {"to_state": to_state, "confirmed": True, "lock_version": lock_version}
        return api.post(f"{base}/exit", headers=headers, json=sent)

    def create(revision: str, structure: object) -> Any:
        path = f"{revision}/structures/{structure}/nodes"
        return api.post(path, headers=headers, json=task)

    def rate(lock_version: int) -> Any:
        sent = {**rates, "lock_version": lock_version}
        return api.post(f"{marked}/rate-update", headers=headers, json=sent)

    def change(who: Any = stage.manager, **sent: Any) -> Any:
        body = {"inflation_rate": "0.03", "lock_version": settings, **sent}
        return api.patch(base, headers=who.headers, json=body)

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
            "a participant who changes the rate": missing(change(stage.participant)),
            "the rate at another counter": missing(change(lock_version=settings + 1)),
            "the rate and the probability": missing(change(win_probability="0.5")),
            "the rate and no code": missing(change(code=None)),
            "an unknown activity": missing(change(activity_id=str(uuid4()))),
            "the rate": missing(change()),
            "a merge on a marked revision": missing(merge()),
            "marking a marked revision": missing(mark({**ready.first, "lock_version": counted})),
            "marking at another counter": missing(mark(draft, lock_version=99)),
            "marking an unknown revision": missing(mark({**draft, "revision_id": str(uuid4())})),
            "marking": missing(mark(draft)),
            "abandoning a marked revision": missing(abandon(ready.first["revision_id"], counted)),
            "abandoning at another counter": missing(abandon(draft["revision_id"], 99)),
            "abandoning": missing(abandon(draft["revision_id"], draft["lock_version"])),
            "designating the current revision": missing(designate(draft["revision_id"])),
            "designating at another counter": missing(designate(ready.first["revision_id"], 99)),
            "designating an unknown revision": missing(designate(str(uuid4()))),
            "designating": missing(designate(ready.first["revision_id"])),
            "losing in progress": missing(leave("lost")),
            "leaving at another counter": missing(leave("completed", 99)),
            "leaving": missing(leave("completed")),
            "opening beside a current revision": missing(
                api.post(f"{base}/revisions", headers=headers, json={})
            ),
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
        "a participant who changes the rate": "is_project_manager",
        "the rate at another counter": "412 STALE_LOCK_VERSION",
        "the rate and the probability": "project_before_in_progress",
        "the rate and no code": "project_before_in_progress",
        "an unknown activity": "422 VALIDATION_FAILED",
        "a merge on a marked revision": "revision_draft",
        "marking a marked revision": "revision_draft",
        "marking at another counter": "412 STALE_LOCK_VERSION",
        "marking an unknown revision": "404 NOT_FOUND",
        "abandoning a marked revision": "revision_draft",
        "abandoning at another counter": "412 STALE_LOCK_VERSION",
        "designating the current revision": "revision_marked",
        "designating at another counter": "412 STALE_LOCK_VERSION",
        "designating an unknown revision": "404 NOT_FOUND",
        "losing in progress": "project_in_pricing",
        "leaving at another counter": "412 STALE_LOCK_VERSION",
        "opening beside a current revision": "no_current_revision",
    }
    assert in_progress_now == {
        **before,
        "an import of actual costs": RUNNING,
        "a risk": RUNNING,
        "the work breakdown": RUNNING,
        "the rate": RUNNING,
        "marking": RUNNING,
        "abandoning": RUNNING,
        "designating": RUNNING,
        "leaving": RUNNING,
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
        "the rate",
        "the rate and no code",
        "an unknown activity",
        "a merge on a marked revision",
        "designating the current revision",
        "designating",
        "losing in progress",
        "leaving",
        "opening beside a current revision",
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
