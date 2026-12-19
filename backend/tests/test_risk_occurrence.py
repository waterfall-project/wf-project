# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The occurrence of a risk applied, through the service and the worker (``declareRiskOccurrence``).

US-2620/L2. The confirmation of the report, handed to the worker as a task of the kind
``risk_occurrence``, one operation: the own estimate merged into the main structure of the current
revision — created first, a copy of the last marked one, if the project has none —, the provision
line removed, the cost at occurrence frozen, a review of the occurrence written, the own estimate
marked merged; nothing marked, the reference where it was, nothing in the history that can be
undone (WF-RIS-0060). Every answer is checked against the contract (``ContractClient``).
"""

from datetime import timedelta
from decimal import Decimal
from threading import Event, Thread
from time import monotonic
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from estimate_support import Costing, costing
from fastapi.testclient import TestClient
from nodes_support import entries, mark, refusal, signed_in
from occurrence_support import (
    DIAGNOSTIC,
    OWN_PLAN,
    REWORK,
    SEARCH,
    WIRES,
    Occurring,
    fill_own_estimate,
    follows,
    idle_diagnostic,
    occurring,
)
from projects_support import PROJECTS, Scene, contribute, person, put_in_state
from projects_support import scene as make_scene
from risks_support import MAKING, STUDY, Costed, costed, material
from sqlalchemy import func, select, update
from support import ContractClient, nowhere

import waterfall.core.risks.occurring as reporting
from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.projects.interface import Viewer
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.interface import open_revision_by_task
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.core.risks.interface import OccurrenceRequest, submit_occurrence
from waterfall.core.risks.tables import Risk, RiskEvaluation, RiskReview
from waterfall.platform.audit import Act, AuditEntry
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ForbiddenError
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import BackgroundTask, submit
from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

CONDITION = "STATE_FORBIDS_OPERATION"
STALE = "STALE_LOCK_VERSION"
TASKS = "/api/v1/tasks"
AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
# How long the copy of a revision is made to last, against the bound of the report.
SLOW_COPY = timedelta(seconds=4)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def api(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
) -> ContractClient:
    """Give a client of the application that deposits its tasks in the queue of the test."""
    administration = KeycloakAdmin(keycloak, realm_settings)
    _, bucket = nowhere()
    app = create_app(Services(database, keycloak, administration, queue, bucket))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the occurrences."""
    queue.prepare()
    return Worker(database, queue, {"risk_occurrence": occur}, "worker", AT_ONCE)


@pytest.fixture
def project(api: ContractClient, stage: Scene) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    costs: Costing = costing(stage.database)
    return costed(api, stage, costs)


@pytest.fixture
def ready(api: ContractClient, project: Costed) -> Occurring:
    """Give the risk identified in the second revision, its own estimate filled."""
    return occurring(api, project)


def confirm(ready: Occurring, **changes: Any) -> Any:
    """Confirm the occurrence as its report was read, but for the changes; give the answer."""
    report = ready.reported()
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report["main_structure_lock_version"],
        "risk_lock_version": report["risk_lock_version"],
        "creates_current_revision": report["creates_current_revision"],
        **changes,
    }
    return ready.api.post(f"{ready.path}/occurrence", headers=ready.risks.headers, json=sent)


def occurred(ready: Occurring, worker: Worker) -> dict[str, Any]:
    """Confirm the occurrence and have the worker run it; give the task as it ends."""
    answer = confirm(ready)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    task = ready.api.get(f"{TASKS}/{answer.json()['task_id']}", headers=ready.risks.headers)
    assert task.status_code == 200, task.text
    return task.json()


def labels(nodes: list[dict[str, Any]]) -> list[str]:
    """Give the labels of the tasks and of the lines of a structure, in the order of its plan."""
    return [
        each["task"]["label"] if each["kind"] == "task" else each["estimate_line"]["label"]
        for each in nodes
    ]


def counted(stage: Scene) -> tuple[Any, ...]:
    """Count what the occurrence must not write: marked revisions, the reference, the history."""
    with stage.database.transaction() as session:
        marked = session.scalar(
            select(func.count()).select_from(Revision).where(Revision.status == "marked")
        )
        reference = session.scalar(select(Project.reference_revision_id))
    return (marked, reference, len(entries(stage)))


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_occurrence_merges_the_own_estimate_removes_the_provision_and_marks_nothing(
    ready: Occurring, worker: Worker
) -> None:
    # 120 and 80 in the own estimate: after the occurrence they are in the main structure of the
    # current revision at a budgeted amount of nought and a reestimated amount of 120 and 80; the
    # provision line has gone; the reference and the revisions marked are as they were, nothing
    # entered the history that can be undone; the task ends ``succeeded``.
    stage = ready.project.stage
    before = counted(stage)
    provision = ready.read()["provision_node_id"]
    task = occurred(ready, worker)
    assert task["status"] == "succeeded", task
    main = ready.main()
    grafted = [each for each in main if each["kind"] == "estimate_line"]
    lines = {
        each["estimate_line"]["label"]: (
            each["estimate_line"]["budgeted_amount"],
            each["estimate_line"]["reestimated_amount"],
        )
        for each in grafted
        if each["estimate_line"]["label"] in ("Recherche des défauts", WIRES)
    }
    assert lines == {
        "Recherche des défauts": ("0.00", "120.00"),
        WIRES: ("0.00", "80.00"),
    }
    assert provision not in [each["node_id"] for each in main]
    assert counted(stage) == before
    # The tasks of the first level of the own estimate are merged where it holds them, at the first
    # level after those of the main structure, in their order, the whole plan following it: the
    # occurrence is the merge of the own estimate (EP-30, "La survenance").
    top = [each for each in main if labels([each])[0] in (DIAGNOSTIC, REWORK)]
    assert [(each["parent_id"], labels([each])[0]) for each in top] == [
        (None, DIAGNOSTIC),
        (None, REWORK),
    ]
    plan = [label for _, label in OWN_PLAN]
    held = labels(main)
    assert held[held.index(DIAGNOSTIC) :][: len(plan)] == plan


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_risk_keeps_its_cost_at_occurrence_and_its_last_review_is_the_occurrence(
    ready: Occurring, worker: Worker
) -> None:
    # The cost at occurrence is the total of the own estimate then, 200; the reestimated amount of
    # the lines that came from the risk is 200 too; the evaluation is occurred, the line named no
    # more, the commands of the risk gone; a review of the occurrence is written, at the severity.
    risk_id = UUID(ready.risk["risk_id"])
    before = ready.read()["lock_version"]
    assert occurred(ready, worker)["status"] == "succeeded"
    risk = ready.read()
    assert (risk["state"], risk["occurrence_cost"], risk["occurred_reestimated_amount"]) == (
        "occurred",
        "200.00",
        "200.00",
    )
    assert risk["provision_node_id"] is None
    assert risk["lock_version"] > before
    assert {each["command"]: each["is_available"] for each in risk["available_commands"]} == {
        "update": False,
        "update_provision": False,
        "review": False,
        "declare_occurrence": False,
        "delete": False,
    }
    with ready.project.stage.database.transaction() as session:
        review = session.scalars(
            select(RiskReview).where(RiskReview.risk_id == risk_id, RiskReview.state == "occurred")
        ).one()
        assert review.severity == Decimal("200.00")
        assert review.revision_id == UUID(ready.revision["revision_id"])
    reviews = ready.risks.reviews(ready.risk)
    assert (reviews[0]["state"], reviews[0]["severity"]) == ("occurred", "200.00")


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_own_estimate_is_merged_in_the_revision_it_occurred_in_and_the_next_does_not_take_it(
    ready: Occurring, worker: Worker
) -> None:
    # Read ``is_merged`` in the revision where the risk occurred; marked, the next revision opened
    # from it names the risk occurred, its cost kept, a structure of its own revision that holds
    # nothing — its content was consumed —, while the tasks merged are in the main structure.
    assert occurred(ready, worker)["status"] == "succeeded"
    stage = ready.project.stage
    base = f"{PROJECTS}/{ready.project.project_id}/revisions"
    listed = ready.api.get(
        f"{base}/{ready.revision['revision_id']}/structures", headers=ready.risks.headers
    )
    own = next(each for each in listed.json() if each["kind"] == "risk")
    assert own["is_merged"] is True
    mark(stage, ready.revision, "v2.0")
    following = ready.risks.revision()
    kept = ready.risks.risk(ready.risk, following["revision_id"])
    assert (kept["state"], kept["occurrence_cost"]) == ("occurred", "200.00")
    assert kept["structure_id"] != own["structure_id"]
    assert ready.own(following["revision_id"]) == []
    assert kept["occurred_reestimated_amount"] == "200.00"
    with stage.database.transaction() as session:
        shell = session.scalars(
            select(CostStructure).where(CostStructure.id == UUID(kept["structure_id"]))
        ).one()
        assert (shell.revision_id, shell.is_merged, shell.kind) == (
            UUID(following["revision_id"]),
            True,
            "risk",
        )
    assert STUDY in labels(ready.main(following["revision_id"]))


@pytest.mark.requirement("WF-RIS-0010-A")
def test_an_occurred_risk_of_an_own_estimate_of_200_has_a_severity_of_200_in_the_next_revision(
    ready: Occurring, worker: Worker
) -> None:
    # « Un risque survenu dont le devis propre totalisait 200 présente une gravité de 200 dans la
    # révision suivante, qui ne reprend pas ce devis. » (#4400): the severity of the risk occurred
    # is its cost at occurrence, in the revision where it occurred and in the next, at the register,
    # at its filter and its sort, and as a share of the base in the matrix.
    assert occurred(ready, worker)["status"] == "succeeded"
    # The column of the severity recorded is brought out of step with the cost at occurrence — the
    # own estimate consumed no longer explains it, as in the case #4400 reports —, so that a reading
    # of the column, not of the cost, fails here; the next revision copies it as it is.
    with ready.project.stage.owner.begin() as connection:
        connection.execute(
            update(RiskEvaluation)
            .where(
                RiskEvaluation.risk_id == UUID(ready.risk["risk_id"]),
                RiskEvaluation.revision_id == UUID(ready.revision["revision_id"]),
            )
            .values(severity=Decimal("0.00"))
        )
    where = ready.risks.risk(ready.risk)
    assert (where["state"], where["severity"], where["occurrence_cost"]) == (
        "occurred",
        "200.00",
        "200.00",
    )
    mark(ready.project.stage, ready.revision, "v2.0")
    following = ready.risks.revision()
    assert ready.own(following["revision_id"]) == []
    base = f"{PROJECTS}/{ready.project.project_id}/risks"
    revision = f"revision_id={following['revision_id']}"
    for query in ("", "&severity_min=200&severity_max=200", "&sort_by=severity&sort_order=desc"):
        listed = ready.api.get(f"{base}?{revision}{query}", headers=ready.risks.headers)
        assert listed.status_code == 200, listed.text
        risks = {each["risk_id"]: each for each in listed.json()["items"]}
        assert risks[ready.risk["risk_id"]]["severity"] == "200.00", query
    kept = ready.api.get(f"{base}?{revision}&severity_min=201", headers=ready.risks.headers)
    assert ready.risk["risk_id"] not in {each["risk_id"] for each in kept.json()["items"]}
    drawn = ready.api.get(f"{base}/matrix?{revision}", headers=ready.risks.headers)
    assert drawn.status_code == 200, drawn.text
    point = next(each for each in drawn.json()["points"] if each["risk_id"] == where["risk_id"])
    assert point["severity_amount"] == "200.00"
    assert point["severity_ratio"]["is_computable"] is True
    assert Decimal(point["severity_ratio"]["value"]) > 0


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_stale_report_is_refused_with_412_and_nothing_is_deposited(ready: Occurring) -> None:
    # One of the three values changed since the read: the counter of the main structure (a
    # provision line written), of the risk (an entry in its own estimate), or the revision created
    # that the report read as not to be.
    report = ready.reported()
    # A provision line written in the main structure moves its counter and leaves the own estimate
    # up to date, which a task added would not (``own_estimate_up_to_date``, WF-RIS-0070).
    ready.risks.declared(label="Autre risque")
    answer = ready.api.post(
        f"{ready.path}/occurrence",
        headers=ready.risks.headers,
        json={
            "confirmed": True,
            "main_structure_lock_version": report["main_structure_lock_version"],
            "risk_lock_version": report["risk_lock_version"],
            "creates_current_revision": False,
        },
    )
    assert refusal(answer)[:2] == (412, STALE)
    assert refusal(confirm(ready, creates_current_revision=True))[:2] == (412, STALE)
    assert ready.read()["state"] == "identified"


@pytest.mark.requirement("WF-RIS-0060-A")
def test_an_entry_in_the_own_estimate_after_the_report_has_the_confirmation_refused(
    ready: Occurring,
) -> None:
    report = ready.reported()
    ready.risks.costed_at(ready.risk, ready.revision["revision_id"], "10.00")
    answer = ready.api.post(
        f"{ready.path}/occurrence",
        headers=ready.risks.headers,
        json={
            "confirmed": True,
            "main_structure_lock_version": report["main_structure_lock_version"],
            "risk_lock_version": report["risk_lock_version"],
            "creates_current_revision": report["creates_current_revision"],
        },
    )
    assert refusal(answer)[:2] == (412, STALE)


@pytest.mark.requirement("WF-RIS-0060-A")
def test_without_a_current_revision_the_occurrence_creates_one_by_copy_and_merges_into_it(
    ready: Occurring, worker: Worker
) -> None:
    # The second revision marked: the occurrence opens the third, a copy of it, and applies there;
    # the revision marked is untouched, the task fails nothing.
    stage = ready.project.stage
    mark(stage, ready.revision, "v2.0")
    report = ready.reported()
    assert report["creates_current_revision"] is True
    answer = confirm(ready)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    task = ready.api.get(f"{TASKS}/{answer.json()['task_id']}", headers=ready.risks.headers).json()
    assert task["status"] == "succeeded", task
    with stage.database.transaction() as session:
        statuses = sorted(session.scalars(select(Revision.status)))
        current = session.scalar(select(Project.current_revision_id))
    assert statuses == ["draft", "marked", "marked"]
    assert current is not None
    risk = ready.risks.risk(ready.risk)
    assert risk["state"] == "occurred"
    with stage.database.transaction() as session:
        held = session.scalar(
            select(RiskEvaluation.state).where(
                RiskEvaluation.risk_id == UUID(ready.risk["risk_id"]),
                RiskEvaluation.revision_id == current,
            )
        )
    assert held == "occurred"
    assert ready.risks.risk(ready.risk, ready.revision["revision_id"])["state"] == "identified"
    assert [each for each in labels(ready.main(str(current))) if each == DIAGNOSTIC] == [DIAGNOSTIC]


def late_with_a_loop(ready: Occurring) -> None:
    """Leave the own estimate out of date in the revision marked, its update closing a loop.

    In the own estimate ``Étude`` follows ``Réalisation``; then, in the main structure,
    ``Réalisation`` follows ``Étude``: the own estimate waits for its update, which the loop
    refuses (``LINK_CYCLE``), and the marking leaves it whole and out of date (US-3070/L4).
    """
    stage, risks = ready.project.stage, ready.risks
    own = risks.own(ready.risk, ready.revision["revision_id"])
    held = {
        each["task"]["label"]: each
        for each in ready.api.get(own, headers=risks.headers).json()["items"]
        if each["task"]
    }
    follows(risks, own, held[STUDY], held[MAKING])
    main = f"{ready.main_path()}/nodes"
    tasks = {each["task"]["label"]: each for each in ready.main() if each["task"]}
    follows(risks, main, tasks[MAKING], tasks[STUDY])
    mark(stage, ready.revision, "v2.0")


@pytest.mark.requirement("WF-RIS-0060-A")
@pytest.mark.requirement("WF-RIS-0070-A")
def test_without_a_current_revision_an_update_refused_fails_the_whole_occurrence(
    ready: Occurring, worker: Worker
) -> None:
    # Without a current revision, the occurrence updates the own estimate in the revision it opens
    # before it merges (EP-30, "La survenance"): the report names the reason that refuses the
    # update; the task, confirmed, fails with it, and writes nothing, not even the revision.
    late_with_a_loop(ready)
    report = ready.reported()
    assert report["creates_current_revision"] is True
    assert [each["code"] for each in report["refusals"]] == ["LINK_CYCLE"]
    before = (ready.read(), counted(ready.project.stage))
    answer = confirm(ready)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    task = ready.api.get(f"{TASKS}/{answer.json()['task_id']}", headers=ready.risks.headers).json()
    assert task["status"] == "failed"
    assert task["problem"]["code"] == "LINK_CYCLE"
    assert (ready.read(), counted(ready.project.stage)) == before
    with ready.project.stage.database.transaction() as session:
        statuses = sorted(session.scalars(select(Revision.status)))
        current = session.scalar(select(Project.current_revision_id))
        written = list(
            session.scalars(select(RiskReview.state).where(RiskReview.state == "occurred"))
        )
    assert (statuses, current, written) == (["marked", "marked"], None, [])


@pytest.mark.requirement("WF-RIS-0070-A")
def test_without_a_current_revision_a_review_that_keeps_the_risk_identified_is_refused_whole(
    ready: Occurring,
) -> None:
    # The review that leaves the risk identified takes the same path (reviewRisk, EP-30): the
    # update refused in the revision it would open, it is refused by its reason (422), and nothing
    # is written, the revision included.
    late_with_a_loop(ready)
    before = (ready.read(), counted(ready.project.stage))
    answer = ready.risks.review(ready.read(), probability="0.5")
    assert answer.status_code == 422, answer.text
    assert answer.json()["code"] == "LINK_CYCLE"
    assert (ready.read(), counted(ready.project.stage)) == before
    with ready.project.stage.database.transaction() as session:
        assert session.scalar(select(Project.current_revision_id)) is None


def project_locked(project_id: object) -> Any:
    """Give the statement that locks the row of a project, as a writer of the project does."""
    return select(Project.id).where(Project.id == project_id).with_for_update()


@pytest.mark.requirement("WF-RIS-0060-A")
def test_without_a_current_revision_the_report_waits_a_bounded_time_for_the_lock_of_the_project(
    ready: Occurring, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The report that opens the revision takes the lock of the project, as the occurrence does: a
    # write that holds it refuses the report 503 once the wait is over, and the report answers
    # once the lock is released.
    stage = ready.project.stage
    mark(stage, ready.revision, "v2.0")
    monkeypatch.setattr(reporting, "REPORT_WAIT", timedelta(milliseconds=200))
    with stage.owner.begin() as connection:
        connection.execute(project_locked(ready.project.project_id))
        refused = ready.report()
    assert refusal(refused) == (503, "COMPONENT_UNAVAILABLE", {"component": "database"})
    assert ready.reported()["creates_current_revision"] is True


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_writer_of_the_project_waits_for_the_report_that_opens_the_revision_a_bounded_time(
    ready: Occurring, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The report holds the lock of the project for the copy of a revision, a read: the copy made
    # slow, the report is refused 503 at its bound, and a writer of the project that waited for it
    # gets the lock well before the copy would have ended.
    stage = ready.project.stage
    mark(stage, ready.revision, "v2.0")
    monkeypatch.setattr(reporting, "REPORT_HOLD", timedelta(milliseconds=300))
    holding = Event()
    opening = reporting.open_revision_by_task

    def slow_opening(session: Session, *args: Any) -> Any:
        holding.set()
        session.execute(select(func.pg_sleep(SLOW_COPY.total_seconds())))
        return opening(session, *args)

    monkeypatch.setattr(reporting, "open_revision_by_task", slow_opening)
    answers: list[Any] = []
    reader = Thread(target=lambda: answers.append(ready.report()))
    reader.start()
    try:
        assert holding.wait(timeout=30)
        with stage.owner.begin() as connection:
            started = monotonic()
            connection.execute(project_locked(ready.project.project_id))
            waited = monotonic() - started
    finally:
        reader.join(timeout=30)
    assert waited < SLOW_COPY.total_seconds() / 2
    assert refusal(answers[0]) == (503, "COMPONENT_UNAVAILABLE", {"component": "database"})


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_statement_started_after_the_hold_is_refused_though_none_outlasts_the_timeout(
    ready: Occurring, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Two 0.2 s statements under a 0.3 s hold: none reaches the timeout, but the first statement
    # of the opening, at about 0.4 s, is started after the hold and the listener refuses it.
    mark(ready.project.stage, ready.revision, "v2.0")
    monkeypatch.setattr(reporting, "REPORT_HOLD", timedelta(milliseconds=300))
    opening = reporting.open_revision_by_task

    def two_short_statements(session: Session, *args: Any) -> Any:
        session.execute(select(func.pg_sleep(0.2)))
        session.execute(select(func.pg_sleep(0.2)))
        return opening(session, *args)

    monkeypatch.setattr(reporting, "open_revision_by_task", two_short_statements)
    assert refusal(ready.report()) == (503, "COMPONENT_UNAVAILABLE", {"component": "database"})


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_project_whose_copy_outlasts_the_bound_is_reported_once_a_revision_is_opened(
    ready: Occurring, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Without a current revision, the copy that opens one outlasts the bound (#4693): the report is
    # refused 503. Once a revision is opened (here by the helper, with its pruned own estimate
    # recomposed), the report is a 200 judged in that revision, without any copy.
    mark(ready.project.stage, ready.revision, "v2.0")
    monkeypatch.setattr(reporting, "REPORT_HOLD", timedelta(milliseconds=300))
    opening = reporting.open_revision_by_task

    def slow_opening(session: Session, *args: Any) -> Any:
        session.execute(select(func.pg_sleep(SLOW_COPY.total_seconds())))
        return opening(session, *args)

    monkeypatch.setattr(reporting, "open_revision_by_task", slow_opening)
    assert refusal(ready.report()) == (503, "COMPONENT_UNAVAILABLE", {"component": "database"})
    opened = ready.risks.revision(whole=True)
    answer = ready.report()
    assert answer.status_code == 200, answer.text
    assert answer.json()["creates_current_revision"] is False
    with ready.project.stage.database.transaction() as session:
        assert session.scalar(select(Project.current_revision_id)) == UUID(opened["revision_id"])


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_revision_born_before_the_report_locks_the_project_has_the_report_judged_in_it(
    ready: Occurring, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A current revision opened between the read of the facts and the lock of the project: the
    # report reads them again under the lock, and is judged in that revision, as any report with a
    # current revision — its own estimate pruned by the marking, it names `own_estimate_whole`.
    stage = ready.project.stage
    mark(stage, ready.revision, "v2.0")
    locking = reporting.lock_project
    born: list[UUID] = []

    def opened_first(session: Session, project_id: UUID) -> Any:
        if not born:
            act = Act(stage.manager.user_id, utc_now())
            with stage.database.transaction() as other:
                born.append(open_revision_by_task(other, project_id, act, None))
        return locking(session, project_id)

    monkeypatch.setattr(reporting, "lock_project", opened_first)
    answer = ready.report()
    assert refusal(answer) == (409, CONDITION, {"missing_condition": "own_estimate_whole"})
    with stage.database.transaction() as session:
        assert session.scalar(select(Project.current_revision_id)) == born[0]


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_failing_occurrence_leaves_nothing(ready: Occurring, worker: Worker) -> None:
    # A task left without an hour by its roles refuses the whole occurrence when it is applied
    # (WF-PLA-0010): the task fails with the code, and the risk, its provision, its own estimate,
    # the main structure are as they were.
    idle_diagnostic(ready)
    before = (ready.main(), ready.own(), ready.read(), counted(ready.project.stage))
    answer = confirm(ready)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    task = ready.api.get(f"{TASKS}/{answer.json()['task_id']}", headers=ready.risks.headers).json()
    assert task["status"] == "failed"
    assert task["problem"]["code"] == "TASK_WITHOUT_WORKING_HOURS"
    assert (ready.main(), ready.own(), ready.read(), counted(ready.project.stage)) == before
    with ready.project.stage.database.transaction() as session:
        written = session.scalars(select(RiskReview.state).where(RiskReview.state == "occurred"))
        assert list(written) == []


@pytest.mark.requirement("WF-RIS-0060-A")
@pytest.mark.requirement("WF-SEC-0030-A")
def test_the_occurrence_is_inscribed_in_the_journal(ready: Occurring, worker: Worker) -> None:
    # « Chacune des actions énumérées produit une inscription datée et attribuée. » : the
    # occurrence is inscribed, dated, attributed to its author, naming its object.
    assert occurred(ready, worker)["status"] == "succeeded"
    with ready.project.stage.database.transaction() as session:
        inscribed = session.scalars(
            select(AuditEntry).where(AuditEntry.action == "risk_occurrence")
        ).all()
    assert [(each.object_kind, each.object_label) for each in inscribed] == [
        ("risk", ready.risk["label"])
    ]
    assert inscribed[0].actor_user_id == ready.risks.stage.manager.user_id
    assert inscribed[0].occurred_at is not None


@pytest.mark.requirement("WF-IHM-0110-A")
def test_no_undoing_takes_back_an_occurrence(
    ready: Occurring, worker: Worker, realm: TestRealm
) -> None:
    # « Aucune commande n'annule […] une déclaration de survenance » (US-2590/L2): a contributor
    # reviews the risk, an entry of their history, then declares its occurrence, which enters none.
    # Their undoing takes the review, the last entry of their history, which the occurrence wrote
    # over since: refused, the risk named, and the risk stays occurred.
    who = signed_in(ready.project.stage, realm, kind="project_manager")
    assert ready.risks.review(ready.read(), who).status_code == 201
    report = ready.reported()
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report["main_structure_lock_version"],
        "risk_lock_version": report["risk_lock_version"],
        "creates_current_revision": report["creates_current_revision"],
    }
    answer = ready.api.post(f"{ready.path}/occurrence", headers=who.headers, json=sent)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    assert ready.read()["state"] == "occurred"
    base = f"{PROJECTS}/{ready.project.project_id}/revisions/{ready.revision['revision_id']}"
    status, code, params = refusal(ready.api.post(f"{base}/undo", headers=who.headers))
    assert (status, code, params["conflicting_object_id"]) == (
        409,
        "UNDO_CONFLICT",
        ready.risk["risk_id"],
    )
    assert ready.read()["state"] == "occurred"


@pytest.mark.requirement("WF-RIS-0060-A")
def test_an_identified_risk_only_occurs_and_a_second_confirmation_is_refused(
    ready: Occurring, worker: Worker
) -> None:
    report = ready.reported()
    assert occurred(ready, worker)["status"] == "succeeded"
    answer = ready.api.post(
        f"{ready.path}/occurrence",
        headers=ready.risks.headers,
        json={
            "confirmed": True,
            "main_structure_lock_version": report["main_structure_lock_version"],
            "risk_lock_version": report["risk_lock_version"],
            "creates_current_revision": False,
        },
    )
    assert refusal(answer) == (409, CONDITION, {"missing_condition": "risk_identified"})


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_risk_dismissed_between_the_request_and_the_task_fails_it_by_409_and_writes_nothing(
    ready: Occurring, worker: Worker
) -> None:
    # The risk read identified by the request, dismissed before the worker runs: judged again under
    # the lock of the risk, the task fails with the condition (409), not by a stale counter (412).
    # The dismissal advances the counter of the risk, as a real one does (#4180): only the order of
    # the judgments, the state under the lock before the counters, then gives the 409; a task that
    # did not read the state again would fail by 412. Only the path with a current revision is
    # reachable: with none, the risk is read in a marked revision, whose evaluation no write can
    # change (the trigger refuses it), so that no dismissal comes between the request and the task.
    stage = ready.project.stage
    answer = confirm(ready)
    assert answer.status_code == 202, answer.text
    # The API refuses a review while the task is pending: the dismissal is written as it would be.
    with stage.owner.begin() as connection:
        connection.execute(
            update(RiskEvaluation)
            .where(
                RiskEvaluation.risk_id == UUID(ready.risk["risk_id"]),
                RiskEvaluation.revision_id == UUID(ready.revision["revision_id"]),
            )
            .values(state="dismissed", provision_node_id=None, occurrence_cost=None)
        )
        connection.execute(
            update(Risk)
            .where(Risk.id == UUID(ready.risk["risk_id"]))
            .values(lock_version=Risk.lock_version + 1)
        )
    before = (ready.main(), ready.own(), counted(stage))
    assert worker.step()
    task = ready.api.get(f"{TASKS}/{answer.json()['task_id']}", headers=ready.risks.headers).json()
    assert task["status"] == "failed"
    assert task["problem"]["code"] == CONDITION
    assert task["problem"]["params"] == {"missing_condition": "risk_identified"}
    assert (ready.main(), ready.own(), counted(stage)) == before


def origins(nodes: list[dict[str, Any]]) -> dict[str, str | None]:
    """Give the risk each task and each line of a structure comes from, by label."""
    return {label: each["origin_risk_id"] for label, each in zip(labels(nodes), nodes, strict=True)}


MERGED = (*(label for _, label in OWN_PLAN),)


@pytest.mark.requirement("WF-RIS-0060-A")
def test_each_task_and_line_merged_names_the_risk_and_a_creation_under_them_names_none(
    ready: Occurring, worker: Worker
) -> None:
    # #1762: the occurrence marks every task and every line it merges with its risk; a task or a
    # line created afterwards, even under a task issued from the risk, comes from none.
    assert occurred(ready, worker)["status"] == "succeeded"
    risk_id = ready.risk["risk_id"]
    held = origins(ready.main())
    assert {label: held[label] for label in MERGED} == dict.fromkeys(MERGED, risk_id)
    assert held[STUDY] is None
    rework = next(each for each in ready.main() if labels([each]) == [REWORK])
    task = ready.risks.made(
        f"{ready.main_path()}/nodes",
        {"kind": "task", "parent_id": rework["node_id"], "task": {"label": "Ajoutée"}},
    )
    line = ready.risks.made(
        f"{ready.main_path()}/nodes",
        {
            "kind": "estimate_line",
            "parent_id": task["node_id"],
            "estimate_line": material(ready.project.costs, "Ajoutée", "5.00"),
        },
    )
    assert (task["origin_risk_id"], line["origin_risk_id"]) == (None, None)


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_trace_of_the_risk_stays_in_the_next_revision_and_after_a_move(
    ready: Occurring, worker: Worker
) -> None:
    # The copy of a revision and the move of a task under another keep what the occurrence wrote.
    assert occurred(ready, worker)["status"] == "succeeded"
    risk_id = ready.risk["risk_id"]
    rework = next(each for each in ready.main() if labels([each]) == [REWORK])
    moved = ready.api.post(
        f"{ready.main_path()}/nodes/move",
        headers=ready.risks.headers,
        json={
            "node_ids": [rework["node_id"]],
            "parent_id": None,
            "lock_version": ready.main_structure()["lock_version"],
        },
    )
    assert moved.status_code == 200, moved.text
    held = origins(ready.main())
    assert {label: held[label] for label in MERGED} == dict.fromkeys(MERGED, risk_id)
    mark(ready.project.stage, ready.revision, "v2.0")
    following = ready.risks.revision()
    copied = origins(ready.main(following["revision_id"]))
    assert {label: copied[label] for label in MERGED} == dict.fromkeys(MERGED, risk_id)


def _asked(ready: Occurring, query: str, base: str | None = None) -> Any:
    """Read the main structure of the current revision, as the query filters it."""
    return ready.api.get(f"{base or ready.main_path()}/nodes{query}", headers=ready.risks.headers)


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_grids_filter_on_the_tasks_and_lines_issued_from_a_risk_or_from_a_given_one(
    ready: Occurring, worker: Worker
) -> None:
    # ``is_from_risk`` and ``origin_risk_ids`` retain the nodes the occurrence merged — with their
    # ancestors, as any filter does —, in ``listNodes`` and in ``compareRevisions``; the risk
    # asked, the node of another risk is left out; an identifier that is no occurred risk of the
    # project is refused with 422, ``UNKNOWN_RISK`` on its place in the list.
    assert occurred(ready, worker)["status"] == "succeeded"
    risk_id = ready.risk["risk_id"]
    merged = {label for _, label in OWN_PLAN}
    every = labels(ready.main())
    for query in ("?is_from_risk=true", f"?origin_risk_ids={risk_id}"):
        found = _asked(ready, query)
        assert found.status_code == 200, found.text
        kept = set(labels(found.json()["items"]))
        assert merged <= kept <= merged | {STUDY}
    others = _asked(ready, "?is_from_risk=false").json()["items"]
    assert not merged & set(labels(others))
    assert STUDY in labels(others)
    assert set(every) >= merged
    unknown = uuid4()
    for query in (f"?origin_risk_ids={unknown}", f"?origin_risk_ids={risk_id},{unknown}"):
        answer = _asked(ready, query)
        place = query.count(",")
        assert answer.status_code == 422, answer.text
        assert answer.json()["fields"] == [
            {"pointer": f"/query/origin_risk_ids/{place}", "code": "UNKNOWN_RISK"}
        ]
    base = f"{PROJECTS}/{ready.project.project_id}/revisions/comparison"
    revisions = (
        f"from_revision_id={ready.first['revision_id']}"
        f"&to_revision_id={ready.revision['revision_id']}"
    )
    compared = ready.api.get(
        f"{base}?{revisions}&is_from_risk=true&fields=kind,task.label,estimate_line.label",
        headers=ready.risks.headers,
    )
    assert compared.status_code == 200, compared.text
    assert merged <= set(labels(compared.json()["items"]))
    refused = ready.api.get(
        f"{base}?{revisions}&origin_risk_ids={unknown}", headers=ready.risks.headers
    )
    assert refused.status_code == 422, refused.text
    assert refused.json()["fields"][0]["code"] == "UNKNOWN_RISK"


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_risk_still_identified_is_no_origin_the_filters_know(ready: Occurring) -> None:
    # Before its occurrence nothing comes from the risk: the filter refuses it as an unknown one.
    answer = _asked(ready, f"?origin_risk_ids={ready.risk['risk_id']}")
    assert answer.status_code == 422, answer.text
    assert answer.json()["fields"][0]["code"] == "UNKNOWN_RISK"


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_line_merged_and_reestimated_shows_beside_a_cost_at_occurrence_that_stays(
    ready: Occurring, worker: Worker
) -> None:
    # The cost at occurrence is frozen at 200; a line merged reestimated from 120 to 200 makes the
    # reestimated amount of the risk 280, beside a cost that does not move (WF-RIS-0060; #1761).
    # The coverage that sums them is US-2610's.
    assert occurred(ready, worker)["status"] == "succeeded"
    line = next(
        each
        for each in ready.main()
        if each["kind"] == "estimate_line" and each["estimate_line"]["label"] == SEARCH
    )
    answer = ready.api.patch(
        f"{ready.main_path()}/nodes/{line['node_id']}/estimate-line",
        headers=ready.risks.headers,
        json={"lock_version": line["lock_version"], "unit_disbursement": "200.00"},
    )
    assert answer.status_code == 200, answer.text
    risk = ready.read()
    assert (risk["occurrence_cost"], risk["occurred_reestimated_amount"]) == ("200.00", "280.00")


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_confirmation_is_refused_by_the_conditions_of_the_project_and_of_the_revision(
    ready: Occurring, queue: TaskQueue
) -> None:
    # In the order of the 409 the report names: a project writing in a task — here a marking queued
    # around the service —, then a terminal project, both before the risk is read; a risk unknown
    # is not found.
    stage = ready.project.stage
    report = ready.reported()
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report["main_structure_lock_version"],
        "risk_lock_version": report["risk_lock_version"],
        "creates_current_revision": False,
    }
    path = f"{ready.path}/occurrence"
    unknown = f"{ready.risks.base}/risks/{uuid4()}/occurrence"
    assert ready.api.post(unknown, headers=ready.risks.headers, json=sent).status_code == 404
    payload = {"project_id": stage.project["project_id"]}
    with logging_context(correlation_id="queued-around"), stage.database.transaction() as session:
        submit(session, queue, "revision_mark", stage.manager.user_id, payload)
    answer = ready.api.post(path, headers=ready.risks.headers, json=sent)
    assert refusal(answer) == (409, CONDITION, {"missing_condition": "no_background_task_running"})
    put_in_state(stage.owner, stage.project["project_id"], "completed")
    answer = ready.api.post(path, headers=ready.risks.headers, json=sent)
    assert refusal(answer) == (409, CONDITION, {"missing_condition": "project_not_terminal"})


@pytest.mark.requirement("WF-RIS-0060-A")
def test_who_may_not_create_the_revision_is_refused_and_who_lacks_the_permission_is_forbidden(
    ready: Occurring, realm: TestRealm
) -> None:
    # Without a current revision the occurrence creates one: ``may_create_revision`` is missing for
    # who lacks ``revisions.write`` (409); who lacks ``risk_occurrence`` is forbidden (403).
    stage = ready.project.stage
    mark(stage, ready.revision, "v2.0")
    report = ready.reported()
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report["main_structure_lock_version"],
        "risk_lock_version": report["risk_lock_version"],
        "creates_current_revision": True,
    }
    path = f"{ready.path}/occurrence"
    keeper = person(stage.database, realm, "risks.read", "risk_occurrence", "planning.read")
    contribute(stage.database, stage.project["project_id"], keeper, "project_manager")
    answer = ready.api.post(path, headers=keeper.headers, json=sent)
    assert refusal(answer) == (409, CONDITION, {"missing_condition": "may_create_revision"})
    reader = person(stage.database, realm, "risks.read")
    contribute(stage.database, stage.project["project_id"], reader, "project_manager")
    assert ready.api.post(path, headers=reader.headers, json=sent).status_code == 403


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_a_participant_holding_the_permission_does_not_declare_the_occurrence_but_reads_its_report(
    ready: Occurring, realm: TestRealm
) -> None:
    # [US-3540] The occurrence is a structuring action of the project managers (WF-ADM-0100): a
    # participant who holds ``risk_occurrence`` is refused (403 ``NOT_PROJECT_MANAGER``), nothing is
    # deposited for the worker, and the risk lists it with ``is_project_manager`` missing; the
    # report stays a read open to him, and the manager's confirmation goes through.
    stage = ready.project.stage
    participant = person(stage.database, realm, "risks.read", "risk_occurrence", "revisions.write")
    contribute(stage.database, stage.project["project_id"], participant, "contributor")
    report = ready.api.get(f"{ready.path}/occurrence", headers=participant.headers)
    assert report.status_code == 200, report.text
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report.json()["main_structure_lock_version"],
        "risk_lock_version": report.json()["risk_lock_version"],
        "creates_current_revision": report.json()["creates_current_revision"],
    }
    before = counted(stage)
    answer = ready.api.post(f"{ready.path}/occurrence", headers=participant.headers, json=sent)
    assert refusal(answer) == (
        403,
        "NOT_PROJECT_MANAGER",
        {"missing_condition": "is_project_manager"},
    )
    with stage.database.transaction() as session:
        # The task that opened the revision apart (US-4910).
        assert (
            session.scalar(
                select(func.count())
                .select_from(BackgroundTask)
                .where(BackgroundTask.kind != "revision_open")
            )
            == 0
        )
    assert counted(stage) == before
    seen = ready.api.get(ready.path, headers=participant.headers).json()
    listed = {each["command"]: each["missing_conditions"] for each in seen["available_commands"]}
    assert listed["declare_occurrence"] == ["is_project_manager"]
    kept = ready.read()["available_commands"]
    held = {each["command"]: each["missing_conditions"] for each in kept}
    assert held["declare_occurrence"] == []
    assert confirm(ready).status_code == 202


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_the_service_refuses_a_participant_by_itself_and_deposits_nothing(
    ready: Occurring, queue: TaskQueue
) -> None:
    # [US-3540] The quality is judged under the lock, in the service: the dependence of the route
    # (``manager=True``) does not stand in for it. A participant reaching the submission directly
    # is refused (403 ``NOT_PROJECT_MANAGER``), no task deposited.
    stage = ready.project.stage
    viewer = Viewer(stage.participant.user_id, frozenset({"risk_occurrence", "risks.read"}))
    report = ready.reported()
    request = OccurrenceRequest(
        UUID(stage.project["project_id"]),
        UUID(ready.risk["risk_id"]),
        report["main_structure_lock_version"],
        report["risk_lock_version"],
        report["creates_current_revision"],
    )
    with stage.database.transaction() as session, pytest.raises(ForbiddenError) as refused:
        submit_occurrence(session, queue, request, Act(viewer.user_id, utc_now()), viewer)
    assert refused.value.code == "NOT_PROJECT_MANAGER"
    with stage.database.transaction() as session:
        # The task that opened the revision apart (US-4910).
        assert (
            session.scalar(
                select(func.count())
                .select_from(BackgroundTask)
                .where(BackgroundTask.kind != "revision_open")
            )
            == 0
        )
    assert ready.read()["state"] == "identified"


@pytest.mark.requirement("WF-RIS-0060-A")
def test_only_abandoning_the_current_revision_undoes_an_occurrence(
    ready: Occurring, worker: Worker
) -> None:
    # No command undoes it: the revision abandoned, the risk is identified again, as the revision
    # marked held it — its provision line, no cost at occurrence — and its tasks are gone.
    assert occurred(ready, worker)["status"] == "succeeded"
    assert ready.read()["state"] == "occurred"
    ready.risks.abandon(ready.revision)
    risk = ready.risks.risk(ready.risk)
    assert (risk["state"], risk["occurrence_cost"]) == ("identified", None)
    assert risk["provision_node_id"] is not None


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_risk_declared_and_occurred_in_the_revision_abandoned_goes_with_it(
    ready: Occurring, worker: Worker
) -> None:
    # The risk exists in that revision alone: the tasks it merged name it (``origin_risk_id``), and
    # the abandonment deletes them with the risk, which their key would otherwise refuse.
    second = ready.risks.declared(label="Défaut de livraison")
    fill_own_estimate(ready.risks, second, ready.revision["revision_id"])
    held = Occurring(ready.api, ready.project, ready.risks, second, ready.first, ready.revision)
    assert occurred(held, worker)["status"] == "succeeded"
    ready.risks.abandon(ready.revision)
    assert ready.risks.read(second).status_code == 404
    with ready.project.stage.database.transaction() as session:
        assert session.scalar(select(func.count()).select_from(RiskEvaluation)) == 1
