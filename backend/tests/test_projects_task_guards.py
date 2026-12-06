# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The refusals of ``updateProject`` that a state or a background task commands (US-4110).

The code of a project In progress is replaced, never cleared (WF-PRJ-0010), and the rate of
inflation is not changed while a marking is queued on the project (WF-PRJ-0040, WF-ARC-0100).
"""

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from estimate_support import YEAR, Lines, costing
from fastapi.testclient import TestClient
from nodes_support import Tree, opened
from projects_support import PROJECTS, Scene, put_in_state
from projects_support import scene as make_scene
from sqlalchemy import select
from support import ContractClient, nowhere

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.estimate.tables import EstimateLine
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.worker.marking import mark
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

# Every entry pending is taken at once.
AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
MISSING = "no_background_task_running"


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
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform whose reference is complete, its sessions, and a project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the markings."""
    queue.prepare()
    return Worker(database, queue, {"revision_mark": mark}, "worker", AT_ONCE)


def refusal(response: Any) -> tuple[int, str, dict[str, Any]]:
    """Give the status, the code and the parameters of a refusal."""
    body = response.json()
    return response.status_code, body["code"], body.get("params", {})


def read(api: ContractClient, stage: Scene) -> dict[str, Any]:
    """Read the project of the stage, as its manager does."""
    answer = api.get(f"{PROJECTS}/{stage.project['project_id']}", headers=stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def priced(stage: Scene) -> list[tuple[str, str]]:
    """Read the amounts of every line of the project, in every revision, as the owner."""
    with stage.owner.begin() as connection:
        rows = connection.execute(
            select(EstimateLine.base_amount, EstimateLine.reestimated_amount)
            .where(EstimateLine.project_id == UUID(stage.project["project_id"]))
            .order_by(EstimateLine.node_id)
        ).all()
    return [(str(base), str(reestimated)) for base, reestimated in rows]


def change(api: ContractClient, stage: Scene, **body: Any) -> Any:
    """Change the project of the stage at the counter read, as its manager does."""
    held = read(api, stage)["lock_version"]
    return api.patch(
        f"{PROJECTS}/{stage.project['project_id']}",
        headers=stage.manager.headers,
        json={**body, "lock_version": held},
    )


@pytest.mark.requirement("WF-PRJ-0010-A")
def test_the_code_of_a_project_in_progress_is_replaced_never_cleared(
    api: ContractClient, stage: Scene
) -> None:
    # « L'effacement du code d'un projet En cours est refusé. » [US-4110]
    assert change(api, stage, code="PRJ-110").status_code == 200
    put_in_state(stage.owner, stage.project["project_id"], "in_progress")
    before = read(api, stage)
    cleared = change(api, stage, code=None)
    assert refusal(cleared) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "project_before_in_progress"},
    )
    assert read(api, stage) == before
    replaced = change(api, stage, code="PRJ-111")
    assert (replaced.status_code, replaced.json()["code"]) == (200, "PRJ-111")


@pytest.mark.requirement("WF-PRJ-0010-A")
@pytest.mark.parametrize("state", ["created", "pricing"])
def test_the_code_of_a_project_before_in_progress_is_still_cleared(
    api: ContractClient, stage: Scene, state: str
) -> None:
    # The refusal is the In progress one only: a null code stays accepted in Creation and Pricing.
    assert change(api, stage, code="PRJ-110").status_code == 200
    put_in_state(stage.owner, stage.project["project_id"], state)
    cleared = change(api, stage, code=None)
    assert (cleared.status_code, cleared.json()["code"]) == (200, None)
    assert read(api, stage)["code"] is None


@pytest.mark.requirement("WF-PRJ-0010-A")
def test_a_null_code_on_a_terminal_project_says_it_is_terminal_before_it_says_in_progress(
    api: ContractClient, stage: Scene
) -> None:
    # The order of the refusals: the terminal state is judged before the code [US-4110].
    assert change(api, stage, code="PRJ-110").status_code == 200
    put_in_state(stage.owner, stage.project["project_id"], "completed")
    cleared = change(api, stage, code=None)
    assert refusal(cleared) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "project_not_terminal"},
    )
    assert read(api, stage)["code"] == "PRJ-110"


@pytest.mark.requirement("WF-PRJ-0040-A")
def test_while_a_marking_is_queued_the_rate_of_inflation_waits_and_the_other_fields_do_not(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « tant qu'une tâche de fond vise le projet, [...] 409 [...] no_background_task_running » :
    # the rate waits for the end of the marking, the other fields do not [US-4110].
    # The test stays sequential, on one session: the refusal is read in ``update_project``, after
    # ``lock_project`` has locked the project row, so a marking asked for in another session waits
    # for that lock; a test with two sessions would hold the lock open from a thread and prove
    # the database more than the service.
    path = f"{PROJECTS}/{stage.project['project_id']}"
    headers = stage.manager.headers
    revision = opened(api, stage)
    tree = Tree(api, stage, revision)
    # A line consumed two years after the reference year, whose amount follows the inflation.
    start = date(YEAR + 2, 3, 1)
    start += timedelta(days=-start.weekday() % 7)
    task = tree.made(
        "Exploitation",
        task={
            "scheduling_mode": "manual",
            "start": {"date": start.isoformat()},
            "finish": {"date": (start + timedelta(days=1)).isoformat()},
        },
    )
    held = {"cost_category_id": str(costing(stage.database).material), "unit_disbursement": "1000"}
    Lines(tree).made(task, quantity="1", **held)
    current = api.get(f"{path}/revisions/{revision['revision_id']}", headers=headers).json()
    asked = api.post(
        f"{path}/revisions/{revision['revision_id']}/mark",
        headers=headers,
        json={"version_name": "v1.0", "lock_version": current["lock_version"]},
    )
    assert asked.status_code == 202, asked.text
    before = read(api, stage)
    amounts = priced(stage)
    assert len(amounts) == 1
    refused = change(api, stage, inflation_rate="0.07")
    assert refusal(refused) == (409, "STATE_FORBIDS_OPERATION", {"missing_condition": MISSING})
    assert read(api, stage) == before
    assert priced(stage) == amounts
    # The rate sent unchanged is not a change, and the other fields stay open.
    same = change(api, stage, inflation_rate=before["inflation_rate"], client="Acme")
    assert (same.status_code, same.json()["client"]) == (200, "Acme")
    assert priced(stage) == amounts
    assert worker.step()
    # The marked revision keeps the rate of its marking: the revision opened after it is priced.
    opened(api, stage)
    reopened = priced(stage)
    assert len(reopened) == 2
    allowed = change(api, stage, inflation_rate="0.07")
    assert (allowed.status_code, allowed.json()["inflation_rate"]) == (200, "0.07")
    repriced = priced(stage)
    assert sorted(repriced) != sorted(reopened)
    assert amounts[0] in repriced
    assert ("1000.00", "1144.90") in repriced
