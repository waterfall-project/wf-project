# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Every entry of a risk refused on a project whose revisions are all marked (US-5440/L2).

No entry of a risk opens the revision: the seven operations of a risk name the condition that lacks,
``current_revision_exists`` (409), before any other of the risk, whatever the permissions of the
caller, without waiting for a lock nor creating a revision; each goes through once the revision is
opened by its own command. The text of ``WF-RIS-0020-A`` and ``WF-RIS-0060-A`` this module covers is
the one the author validated in #7611, until the specification is revised. Every answer is checked
against the contract (``ContractClient``).
"""

import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from estimate_support import Costing, costing
from fastapi.testclient import TestClient
from nodes_support import mark, refusal
from occurrence_support import Occurring, occurring
from opening_support import OTHER_TASKS
from projects_support import Person, Scene, contribute, person, put_in_state
from projects_support import scene as make_scene
from risks_support import Costed, Risks, concurrently, costed, waiting_for_a_lock
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from statements_support import heard
from support import ContractClient, nowhere

import waterfall.core.risks
import waterfall.core.risks.occurring as occurring_module
from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.predefined import PROJECT_MANAGER
from waterfall.core.cost_settings.records import NATURES_LOCK
from waterfall.core.projects.interface import Viewer
from waterfall.core.projects.tables import Project
from waterfall.core.resource_settings.interface.readiness import REFERENCE_LOCK
from waterfall.core.revisions.interface import (
    RevisionToAbandon,
    abandon_revision,
    create_revision,
    mark_revision,
    open_revision_by_task,
    request_revision,
)
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.core.risks.tables import Risk, RiskEvaluation, RiskReview
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from collections.abc import Callable

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Connection, Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

CURRENT = "current_revision_exists"
REFUSED = (409, "STATE_FORBIDS_OPERATION", {"missing_condition": CURRENT})
FIXTURES = Path(__file__).parents[2] / "fixtures" / "api"
# The clauses and the functions by which a statement asks for a lock.
LOCKING = ("for update", "for share", "for no key update", "for key share", "pg_advisory")
# What opens a revision: in the request, by queueing a task, within a task.
OPENINGS = (create_revision, request_revision, open_revision_by_task)


@dataclass(frozen=True)
class Asked:
    """An operation of a risk asked by someone, the risk as it was read."""

    risks: Risks
    risk: dict[str, Any]
    who: Person

    @property
    def path(self) -> str:
        """Give the path of the risk."""
        return f"{self.risks.base}/risks/{self.risk['risk_id']}"

    def declare(self) -> Any:
        """Ask for the declaration of another risk."""
        sent = {"label": "Grève", "probability": "0.2"}
        path = f"{self.risks.base}/risks"
        return self.risks.api.post(path, headers=self.who.headers, json=sent)

    def update(self) -> Any:
        """Ask for the change of the identity of the risk."""
        return self.risks.update(self.risk, self.who, description="Grue louée.")

    def provision(self) -> Any:
        """Ask for the provision of the risk under the first task."""
        return self.risks.provision(self.risk, self.who, provision_task_id=None)

    def review(self) -> Any:
        """Ask for a review of the risk at another probability."""
        return self.risks.review(self.risk, self.who, probability="0.5")

    def remove(self) -> Any:
        """Ask for the deletion of the risk."""
        return self.risks.remove(self.risk, self.who)

    def report(self) -> Any:
        """Ask for the report of the occurrence of the risk."""
        return self.risks.api.get(f"{self.path}/occurrence", headers=self.who.headers)

    def occur(self, main_structure_lock_version: int = 1) -> Any:
        """Confirm the occurrence of the risk."""
        sent = {
            "confirmed": True,
            "main_structure_lock_version": main_structure_lock_version,
            "risk_lock_version": self.risk["lock_version"],
        }
        path = f"{self.path}/occurrence"
        return self.risks.api.post(path, headers=self.who.headers, json=sent)


OPERATIONS: dict[str, Callable[[Asked], Any]] = {
    "createRisk": Asked.declare,
    "updateRisk": Asked.update,
    "updateRiskProvision": Asked.provision,
    "reviewRisk": Asked.review,
    "deleteRisk": Asked.remove,
    "getRiskOccurrenceReport": Asked.report,
    "declareRiskOccurrence": Asked.occur,
}
each_operation = pytest.mark.parametrize("operation", OPERATIONS.values(), ids=OPERATIONS)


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
    timing = Timing(claim_after=0, block=0.01, redeposit_every=0)
    return Worker(database, queue, {"risk_occurrence": occur}, "worker", timing)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def ready(api: ContractClient, stage: Scene) -> Occurring:
    """Give a risk identified in the current revision, the second, its own estimate filled."""
    costs: Costing = costing(stage.database)
    project: Costed = costed(api, stage, costs)
    return occurring(api, project)


@pytest.fixture
def marked(ready: Occurring) -> Occurring:
    """Give the same risk, every revision of its project marked."""
    mark(ready.project.stage, ready.revision, "v2.0")
    return ready


def asked(ready: Occurring, who: Person | None = None) -> Asked:
    """Give the risk as it reads now, asked by the manager by default."""
    return Asked(ready.risks, ready.read(), who or ready.project.stage.manager)


def written(ready: Occurring) -> tuple[Any, ...]:
    """Read what an entry of a risk writes: the revisions, the risks, the reviews and the tasks."""
    counted = (Risk, RiskEvaluation, RiskReview, CostStructure)
    with ready.project.stage.database.transaction() as session:
        return (
            sorted(session.scalars(select(Revision.status))),
            session.scalar(select(Project.current_revision_id)),
            [session.scalar(select(func.count()).select_from(each)) for each in counted],
            list(session.scalars(OTHER_TASKS)),
            ready.read(),
        )


@pytest.mark.requirement("WF-RIS-0010-A")
@pytest.mark.requirement("WF-RIS-0020-A")
@pytest.mark.requirement("WF-RIS-0060-A")
@pytest.mark.story("US-5440")
@each_operation
def test_an_entry_of_a_risk_without_a_current_revision_is_refused_and_creates_none(
    marked: Occurring, realm: TestRealm, operation: Callable[[Asked], Any]
) -> None:
    # « Sur un projet dont toutes les révisions sont marquées, le réexamen, la modification, la
    # suppression et la déclaration de survenance d'un risque sont refusés et nomment la condition
    # manquante, sans créer de révision » (#7611). To who may create a revision as to who may not;
    # and before the risk is read, unknown (404), or its counter judged (412).
    stage = marked.project.stage
    keeper = person(
        stage.database, realm, *(each for each in PROJECT_MANAGER if each != "revisions.write")
    )
    contribute(stage.database, stage.project["project_id"], keeper, "project_manager")
    before = written(marked)
    held = asked(marked)
    for each in (
        held,
        replace(held, who=keeper),
        replace(held, risk={**held.risk, "lock_version": 99}),
        replace(held, risk={**held.risk, "risk_id": str(uuid4())}),
    ):
        assert refusal(operation(each)) == REFUSED
    assert written(marked) == before
    assert before[:2] == (["marked", "marked"], None)


@pytest.mark.requirement("WF-RIS-0020-A")
@pytest.mark.requirement("WF-RIS-0060-A")
@pytest.mark.story("US-5440")
def test_each_entry_of_a_risk_goes_through_once_the_revision_is_opened(
    marked: Occurring, worker: Worker
) -> None:
    # « … chacun aboutit une fois la révision ouverte. » (#7611) The own estimate pruned by the
    # marking is recomposed first, as the screen does. The deletion is that of a risk no marked
    # revision cites: the risk of the marked revisions, it, is dismissed and never deleted
    # (WF-RIS-0020), and the deletion then names that reason, no longer the revision.
    risks = marked.risks
    risks.revision(whole=True)
    assert asked(marked).update().status_code == 200
    assert asked(marked).review().status_code == 201
    assert asked(marked).provision().status_code == 200
    declared = asked(marked).declare()
    assert declared.status_code == 201, declared.text
    assert replace(asked(marked), risk=declared.json()).remove().status_code == 204
    assert refusal(asked(marked).remove())[2] == {"missing_condition": "risk_not_cited"}
    report = asked(marked).report()
    assert report.status_code == 200, report.text
    answer = asked(marked).occur(report.json()["main_structure_lock_version"])
    assert answer.status_code == 202, answer.text
    assert worker.step()
    assert marked.read()["state"] == "occurred"
    with marked.project.stage.database.transaction() as session:
        assert sorted(session.scalars(select(Revision.status))) == ["draft", "marked", "marked"]


def hold_everything(holder: Connection) -> None:
    """Hold every lock an entry of a risk, or an opening, could ask for, in one transaction."""
    for key in (NATURES_LOCK, REFERENCE_LOCK):
        holder.execute(select(func.pg_advisory_xact_lock(key)))
    for table in (Revision, Project, CostStructure, Risk):
        holder.execute(select(table.id).with_for_update())


@pytest.mark.requirement("WF-RIS-0060-A")
@pytest.mark.story("US-5440")
@each_operation
def test_the_refusal_without_a_current_revision_asks_for_no_lock(
    marked: Occurring, operation: Callable[[Asked], Any]
) -> None:
    # #5666: the report waited for the lock of the project, then held it for the copy of the
    # revision. Every lock an entry takes held by another, the refusal is answered all the same,
    # and none of its statements asks for one.
    stage = marked.project.stage
    held = asked(marked)
    with (
        concurrently() as start,
        stage.owner.connect() as holder,
        heard(stage.database.engine) as statements,
    ):
        hold_everything(holder)
        assert refusal(start(lambda: operation(held)).result(timeout=30)) == REFUSED
    sent = [each.lower() for each in statements]
    assert sent
    assert [each for each in sent if any(lock in each for lock in LOCKING)] == []


@pytest.mark.requirement("WF-RIS-0020-A")
@pytest.mark.story("US-5440")
@pytest.mark.parametrize(
    "operation",
    [Asked.declare, Asked.update, Asked.review, Asked.occur],
    ids=["createRisk", "updateRisk", "reviewRisk", "declareRiskOccurrence"],
)
@pytest.mark.parametrize("abandoned", [False, True], ids=["marked", "abandoned"])
def test_a_revision_closed_while_the_entry_waits_has_it_refused_by_the_same_condition(
    ready: Occurring, operation: Callable[[Asked], Any], *, abandoned: bool
) -> None:
    # The state read before the locks is judged again under them: the current revision marked,
    # or abandoned, by the transaction the entry waits for, the entry names the revision the
    # project lacks since.
    stage = ready.project.stage
    held = asked(ready)
    with concurrently() as start, stage.owner.connect() as holder:
        holder.execute(select(Revision.id).with_for_update())
        holder.execute(select(Project.id).with_for_update())
        asking = start(lambda: operation(held))
        waiting_for_a_lock(stage, holder)
        with Session(bind=holder) as session:
            close(session, ready, abandoned=abandoned)
            session.commit()
        holder.commit()
    assert refusal(asking.result(timeout=30)) == REFUSED
    assert statuses(ready) == (["marked"] if abandoned else ["marked", "marked"])


def close(session: Session, ready: Occurring, *, abandoned: bool) -> None:
    """Abandon or mark the current revision, in the transaction of ``session``."""
    stage = ready.project.stage
    revision_id = UUID(ready.revision["revision_id"])
    with logging_context(correlation_id="closing"):
        if abandoned:
            counter = session.get_one(Revision, revision_id).lock_version
            abandon_revision(
                session,
                ready.project.project_id,
                RevisionToAbandon(revision_id, counter),
                Act(stage.manager.user_id, utc_now()),
                Viewer(stage.manager.user_id, PROJECT_MANAGER),
            )
        else:
            mark_revision(session, revision_id, "v2.0", None, Act(None, utc_now()))


def statuses(ready: Occurring) -> list[str]:
    """Read the status of every revision of the project."""
    with ready.project.stage.database.transaction() as session:
        return list(session.scalars(select(Revision.status)))


@pytest.mark.requirement("WF-RIS-0060-A")
@pytest.mark.story("US-5440")
@pytest.mark.parametrize("abandoned", [False, True], ids=["marked", "abandoned"])
@pytest.mark.parametrize("step", ["read_found", "judge_occurrence"])
def test_a_revision_closed_while_the_report_is_read_has_it_refused_by_the_same_condition(
    ready: Occurring, monkeypatch: pytest.MonkeyPatch, step: str, *, abandoned: bool
) -> None:
    # The report takes no lock: the revision marked or abandoned between the judgement of the
    # project and the read of the risk, or once the merge is computed, the report names the
    # revision the project lacks since, never a report of a marked revision.
    original = getattr(occurring_module, step)

    def interposed(*args: Any) -> Any:
        # Closed before the risk is read; after the merge, which reads the rows of the revision.
        result = None if step == "read_found" else original(*args)
        with ready.project.stage.database.transaction() as session:
            close(session, ready, abandoned=abandoned)
        return original(*args) if step == "read_found" else result

    held = asked(ready)
    monkeypatch.setattr(occurring_module, step, interposed)
    assert refusal(held.report()) == REFUSED
    assert statuses(ready) == (["marked"] if abandoned else ["marked", "marked"])


@pytest.mark.requirement("WF-RIS-0020-A")
@pytest.mark.story("US-5440")
def test_the_terminal_state_of_the_project_is_named_before_the_revision_it_lacks(
    marked: Occurring,
) -> None:
    stage = marked.project.stage
    put_in_state(stage.owner, stage.project["project_id"], "completed")
    held = asked(marked)
    for name, operation in OPERATIONS.items():
        named = refusal(operation(held))[2]
        assert named == {"missing_condition": "project_not_terminal"}, name


@pytest.mark.requirement("WF-RIS-0020-A")
@pytest.mark.story("US-5440")
def test_the_commands_of_a_risk_say_it_beforehand_as_the_example_of_the_contract_does(
    marked: Occurring, realm: TestRealm
) -> None:
    # WF-IHM-0090: the five commands unavailable, ``current_revision_exists`` missing first, then
    # what each lacks of the risk; read alone or in the register. The quality of the reader is named
    # before it for the occurrence, reserved to the project managers. Once the revision is opened,
    # it lacks no more.
    example = json.loads((FIXTURES / "risk_without_current_revision.json").read_text("utf-8"))
    expected = example["value"]["available_commands"]
    assert marked.read()["available_commands"] == expected
    register = marked.api.get(f"{marked.risks.base}/risks", headers=marked.risks.headers).json()
    (listed,) = register["items"]
    assert listed["available_commands"] == expected
    stage = marked.project.stage
    participant = person(stage.database, realm, "risks.read", "risk_occurrence")
    contribute(stage.database, stage.project["project_id"], participant, "contributor")
    read = marked.api.get(marked.path, headers=participant.headers).json()
    assert [each["missing_conditions"] for each in read["available_commands"]] == [
        ["is_project_manager", CURRENT]
    ]
    marked.risks.revision(whole=True)
    lacking = {
        each["command"]: each["missing_conditions"] for each in marked.read()["available_commands"]
    }
    assert lacking == {
        "update": [],
        "update_provision": [],
        "review": [],
        "declare_occurrence": [],
        "delete": ["risk_not_cited"],
    }


@pytest.mark.story("US-5440")
def test_no_module_of_the_risks_calls_the_creation_of_a_revision() -> None:
    # « Aucune opération d'un risque n'appelle plus la création d'une révision dans la requête »:
    # neither ``create_revision``, nor what queues the opening of one, nor what opens one within a
    # task is named by the module.
    (root,) = waterfall.core.risks.__path__
    sources = sorted(Path(root).rglob("*.py"))
    assert sources
    naming = [
        path.name
        for path in sources
        for name in (each.__name__ for each in OPENINGS)
        if name in path.read_text(encoding="utf-8")
    ]
    assert naming == []
