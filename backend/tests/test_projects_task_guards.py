# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The refusals of ``updateProject`` that a state or a background task commands (US-4110).

The code of a project In progress is replaced, never cleared (WF-PRJ-0010), and the rate of
inflation is not changed while a marking is queued on the project (WF-PRJ-0040, WF-ARC-0100).
"""

from typing import TYPE_CHECKING, Any

import pytest
from fastapi.testclient import TestClient
from projects_support import PROJECTS, Scene, put_in_state
from projects_support import scene as make_scene
from support import ContractClient, nowhere

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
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


@pytest.mark.requirement("WF-PRJ-0040-A")
def test_while_a_marking_is_queued_the_rate_of_inflation_waits_and_the_other_fields_do_not(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « tant qu'une tâche de fond vise le projet, [...] 409 [...] no_background_task_running » :
    # the rate waits for the end of the marking, the other fields do not [US-4110].
    path = f"{PROJECTS}/{stage.project['project_id']}"
    headers = stage.manager.headers
    created = api.post(f"{path}/revisions", headers=headers, json={})
    assert created.status_code == 201, created.text
    opened = created.json()
    asked = api.post(
        f"{path}/revisions/{opened['revision_id']}/mark",
        headers=headers,
        json={"version_name": "v1.0", "lock_version": opened["lock_version"]},
    )
    assert asked.status_code == 202, asked.text
    before = read(api, stage)
    refused = change(api, stage, inflation_rate="0.07")
    assert refusal(refused) == (409, "STATE_FORBIDS_OPERATION", {"missing_condition": MISSING})
    assert read(api, stage) == before
    # The rate sent unchanged is not a change, and the other fields stay open.
    same = change(api, stage, inflation_rate=before["inflation_rate"], client="Acme")
    assert (same.status_code, same.json()["client"]) == (200, "Acme")
    assert worker.step()
    allowed = change(api, stage, inflation_rate="0.07")
    assert (allowed.status_code, allowed.json()["inflation_rate"]) == (200, "0.07")
