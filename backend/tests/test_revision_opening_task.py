# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The opening of a revision in the background (EP-45, US-4910/L2), through the service.

``createRevision`` judges the opening in the request and answers 202 with its task,
``revision_open``; the worker of the test runs it by the handler of the platform
(``waterfall.worker.opening``), named, as the worker of the platform runs it (``opening_support``).
The copy is one transaction: a worker stopped during it leaves nothing, and the task is taken up
again. Its progress moves one step for each table copied, written beside the task's transaction;
while it is queued or runs, the project names ``no_background_task_running``.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from opening_support import OPENING, opening_worker, request_opening, run_opening
from projects_support import PROJECTS, Scene, put_in_state
from projects_support import scene as make_scene
from sqlalchemy import func, select

from waterfall.core.projects.tables import Project
from waterfall.core.revisions.interface import mark_revision, open_revision_by_task
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import BackgroundTask, report_progress, submit
from waterfall.worker.opening import open_revision

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.tasks import Task


class StoppedError(Exception):
    """The stop of a worker during a task: its transaction is rolled back."""


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform whose reference is complete, its sessions, and a project its manager made."""
    return make_scene(api, owner, database, realm)


def revisions_of(stage: Scene) -> str:
    """Give the path of the revisions of the project of the stage."""
    return f"{PROJECTS}/{stage.project['project_id']}/revisions"


def project_of(api: ContractClient, stage: Scene) -> dict[str, Any]:
    """Read the project of the stage, as its manager does."""
    answer = api.get(f"{PROJECTS}/{stage.project['project_id']}", headers=stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def create_revision_lacks(api: ContractClient, stage: Scene) -> list[str]:
    """Give the conditions the command of the project that opens a revision lacks."""
    commands = project_of(api, stage)["available_commands"]
    return next(each for each in commands if each["command"] == "create_revision")[
        "missing_conditions"
    ]


def held(database: Database) -> tuple[int, int, int]:
    """Count the revisions, the structures and the tasks of an opening the database holds."""
    with database.transaction() as session:
        revisions = session.scalar(select(func.count()).select_from(Revision))
        structures = session.scalar(select(func.count()).select_from(CostStructure))
        openings = session.scalar(
            select(func.count()).select_from(BackgroundTask).where(BackgroundTask.kind == OPENING)
        )
    return revisions or 0, structures or 0, openings or 0


def marked_first(api: ContractClient, stage: Scene) -> str:
    """Open the first revision of the project through its task, then mark it as the worker does."""
    task = request_opening(api, revisions_of(stage), stage.manager.headers)
    ended = run_opening(api, task["task_id"], stage.manager.headers)
    revision_id = ended["result_url"].rsplit("/", 1)[1]
    with logging_context(correlation_id="marking"), stage.database.transaction() as session:
        mark_revision(session, UUID(revision_id), "v1.0", None, Act(None, utc_now()))
    return revision_id


def stopped(database: Database, attempt: Task, opened: int) -> None:
    """Run an attempt of an opening as the worker does, then stop once its copy is done."""
    with database.transaction() as session:
        open_revision(session, attempt)
        assert session.scalar(select(func.count()).select_from(Revision)) == opened
        raise StoppedError


def problem_of(ended: dict[str, Any]) -> tuple[str, int, dict[str, Any]]:
    """Give the code, the status and the parameters of the failure of a task."""
    problem = ended["problem"]
    return problem["code"], problem["status"], problem.get("params", {})


@pytest.mark.requirement("WF-ARC-0090-A")
def test_the_opening_answers_its_task_at_once_and_the_first_revision_opens_by_it(
    api: ContractClient, stage: Scene
) -> None:
    # « L'ouverture d'une révision d'un projet de mille tâches portant trois devis propres
    # n'immobilise aucune requête au-delà de la création de la tâche, et l'utilisateur en voit
    # l'aboutissement. » : the request writes the task alone; the worker opens the first revision,
    # which copies nothing, and the task designates it.
    task = request_opening(api, revisions_of(stage), stage.manager.headers)
    assert (task["finished_at"], task["problem"], task["result_url"]) == (None, None, None)
    assert held(stage.database) == (0, 0, 1)
    assert project_of(api, stage)["current_revision_id"] is None
    ended = run_opening(api, task["task_id"], stage.manager.headers)
    assert (ended["status"], ended["progress"], ended["problem"]) == ("succeeded", 100, None)
    project = project_of(api, stage)
    revision_id = project["current_revision_id"]
    assert ended["result_url"] == f"{revisions_of(stage)}/{revision_id}"
    revision = api.get(ended["result_url"], headers=stage.manager.headers)
    assert revision.status_code == 200, revision.text
    assert (revision.json()["status"], revision.json()["source_revision_id"]) == ("draft", None)
    # The first revision moves the project to Pricing, born with its main structure alone.
    assert project["state"] == "pricing"
    assert held(stage.database) == (1, 1, 1)


@pytest.mark.requirement("WF-ARC-0090-A")
def test_the_opening_after_a_marked_revision_copies_nothing_before_the_worker_runs(
    api: ContractClient, stage: Scene
) -> None:
    # The same criterion on a revision that copies: the request writes the task alone, no
    # structure of the marked revision is copied before the worker runs; the worker then copies.
    marked = marked_first(api, stage)
    before = held(stage.database)
    assert before[:2] == (1, 1)
    task = request_opening(api, revisions_of(stage), stage.manager.headers)
    assert (task["finished_at"], task["problem"], task["result_url"]) == (None, None, None)
    assert held(stage.database) == (before[0], before[1], before[2] + 1)
    assert project_of(api, stage)["current_revision_id"] is None
    ended = run_opening(api, task["task_id"], stage.manager.headers)
    assert ended["status"] == "succeeded"
    assert held(stage.database) == (before[0] + 1, before[1] + 1, before[2] + 1)
    revision = api.get(ended["result_url"], headers=stage.manager.headers).json()
    assert (revision["status"], revision["source_revision_id"]) == ("draft", marked)


@pytest.mark.requirement("WF-REV-0010-A")
def test_a_second_opening_and_the_writes_of_the_project_are_refused_while_the_task_runs(
    api: ContractClient, stage: Scene
) -> None:
    # « La création d'une seconde révision en cours est refusée tant que la première n'est pas
    # marquée. » : it is refused too while the task of the opening runs, naming the condition, as
    # the command of the project says beforehand; so is a write of the project.
    path, headers = revisions_of(stage), stage.manager.headers
    task = request_opening(api, path, headers)
    running = {"missing_condition": "no_background_task_running"}
    assert create_revision_lacks(api, stage) == ["no_background_task_running"]
    second = api.post(path, headers=headers, json={})
    assert (second.status_code, second.json()["code"], second.json()["params"]) == (
        409,
        "STATE_FORBIDS_OPERATION",
        running,
    )
    # The rate the copy prices the revision at is not changed under it (WF-PRJ-0040).
    counter = project_of(api, stage)["lock_version"]
    sent = {"inflation_rate": "0.07", "lock_version": counter}
    written = api.patch(f"{PROJECTS}/{stage.project['project_id']}", headers=headers, json=sent)
    assert (written.status_code, written.json()["params"]) == (409, running)
    assert held(stage.database) == (0, 0, 1)
    assert run_opening(api, task["task_id"], headers)["status"] == "succeeded"
    assert create_revision_lacks(api, stage) == ["no_current_revision"]


@pytest.mark.story("US-4910")
def test_the_description_and_the_acceptance_of_the_rates_travel_with_the_task(
    api: ContractClient, stage: Scene
) -> None:
    # [US-4910] What the request asks is what the worker opens: the description kept on the
    # revision, the acceptance of the new rates told to the copy of the rates (WF-REV-0060).
    sent = {"description": "Révision de printemps", "apply_rate_update": True}
    task = request_opening(api, revisions_of(stage), stage.manager.headers, sent)
    with stage.database.transaction() as session:
        payload = session.get_one(BackgroundTask, UUID(task["task_id"])).payload
    assert payload == {
        "project_id": stage.project["project_id"],
        "description": "Révision de printemps",
        "apply_rate_update": True,
    }
    ended = run_opening(api, task["task_id"], stage.manager.headers)
    revision = api.get(ended["result_url"], headers=stage.manager.headers).json()
    assert revision["description"] == "Révision de printemps"


@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_worker_stopped_during_the_opening_leaves_nothing_and_the_task_is_taken_up_again(
    api: ContractClient, stage: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « L'arrêt du worker pendant une tâche laisse la base inchangée, et la tâche est reprise après
    # redémarrage. » : the copy of a marked revision, stopped once its tables are copied, is rolled
    # back whole; another run opens the revision once.
    marked_first(api, stage)
    before = held(stage.database)
    task = request_opening(api, revisions_of(stage), stage.manager.headers)
    worker = opening_worker(api)
    started = worker.start(UUID(task["task_id"]))
    assert not isinstance(started, str)
    assert started is not None
    attempt: Task = started
    with pytest.raises(StoppedError):
        stopped(stage.database, attempt, before[0] + 1)
    assert held(stage.database) == (before[0], before[1], before[2] + 1)
    assert project_of(api, stage)["current_revision_id"] is None
    # What the stopped attempt reported stays, beside its transaction; the one that takes up the
    # task starts its progress over (``report_progress``).
    path = f"/api/v1/tasks/{task['task_id']}"
    left = api.get(path, headers=stage.manager.headers).json()["progress"]
    assert 0 < left < 100
    resumed: list[int] = []

    def reported(session: Any, task_id: UUID, progress: int) -> None:
        report_progress(session, task_id, progress)
        resumed.append(api.get(path, headers=stage.manager.headers).json()["progress"])

    monkeypatch.setattr("waterfall.core.revisions.interface.revisions.report_progress", reported)
    assert worker.run_task(UUID(task["task_id"]))
    assert resumed[0] == 0
    with stage.database.transaction() as session:
        row = session.get_one(BackgroundTask, UUID(task["task_id"]))
        assert (row.status, row.attempts) == ("succeeded", 2)
        drafts = session.scalars(select(Revision.id).where(Revision.status == "draft")).all()
    assert [str(each) for each in drafts] == [project_of(api, stage)["current_revision_id"]]


@pytest.mark.story("US-4910")
def test_the_progress_moves_one_step_for_each_table_copied_and_is_read_while_it_runs(
    api: ContractClient, stage: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4910] The copy tells each table it copied; its progress is written beside the task's
    # transaction, read by its requester while it runs, below 100 until the task ends.
    marked_first(api, stage)
    told: list[int] = []
    read: list[int] = []

    def reported(session: Any, task_id: UUID, progress: int) -> None:
        report_progress(session, task_id, progress)
        told.append(progress)
        answer = api.get(f"/api/v1/tasks/{task_id}", headers=stage.manager.headers)
        read.append(answer.json()["progress"])

    monkeypatch.setattr("waterfall.core.revisions.interface.revisions.report_progress", reported)
    task = request_opening(api, revisions_of(stage), stage.manager.headers)
    ended = run_opening(api, task["task_id"], stage.manager.headers)
    assert ended["status"] == "succeeded"
    # The attempt starts its progress over, then moves one step for each table.
    assert told[0] == 0
    steps = told[1:]
    assert len(steps) > 2
    assert steps == sorted(set(steps))
    assert all(0 < each < 100 for each in steps)
    assert read == told
    assert ended["progress"] == 100


@pytest.mark.story("US-4910")
def test_an_opening_the_worker_refuses_fails_its_task_creates_nothing_and_may_be_asked_again(
    api: ContractClient, stage: Scene
) -> None:
    # [US-4910] The worker judges again what the request judged: the project ended meanwhile, the
    # task fails with the code, nothing is created; the project back, the opening is asked again.
    task = request_opening(api, revisions_of(stage), stage.manager.headers)
    project = stage.project["project_id"]
    put_in_state(stage.owner, project, "abandoned")
    ended = run_opening(api, task["task_id"], stage.manager.headers)
    assert ended["status"] == "failed"
    assert problem_of(ended) == (
        "STATE_FORBIDS_OPERATION",
        409,
        {"missing_condition": "project_not_terminal"},
    )
    assert ended["result_url"] is None
    assert held(stage.database) == (0, 0, 1)
    put_in_state(stage.owner, project, "created")
    again = request_opening(api, revisions_of(stage), stage.manager.headers)
    assert run_opening(api, again["task_id"], stage.manager.headers)["status"] == "succeeded"


@pytest.mark.story("US-4910")
def test_what_opens_a_revision_within_its_own_task_queues_no_second_task(
    api: ContractClient, stage: Scene
) -> None:
    # [US-4910] The application of an import, an occurrence, a merge open the current revision in
    # their own task (``open_revision_by_task``): no task of an opening is queued beside.
    project_id = UUID(stage.project["project_id"])
    queue = opening_worker(api).queue
    with logging_context(correlation_id="import"), stage.database.transaction() as session:
        running = submit(session, queue, "import_apply", None, {"project_id": str(project_id)})
        opened = open_revision_by_task(session, project_id, Act(None, utc_now()), running)
    with stage.database.transaction() as session:
        kinds = session.scalars(select(BackgroundTask.kind)).all()
        current = session.scalar(
            select(Project.current_revision_id).where(Project.id == project_id)
        )
    assert kinds == ["import_apply"]
    assert current == opened
