# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The modification of the description of the current revision (US-4610, ``updateRevision``).

On a project its manager created (``projects_support``), every answer checked against the contract:
the description alone is written, under the counter of the revision, refused once the revision is
marked; the marking that follows proposes it, and replaces it when it receives another.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from projects_support import PROJECTS, Scene, put_in_state
from projects_support import scene as make_scene
from sqlalchemy import select
from sqlalchemy.orm import Session
from support import ContractClient, nowhere

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.revisions.tables import Revision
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

pytestmark = pytest.mark.story("US-4610")

AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
MARKDOWN = "# Hypothèses\n\n- charge de l'équipe\n- [lien](https://example.org)"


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


def revisions_of(stage: Scene) -> str:
    """Give the path of the revisions of the project of the stage."""
    return f"{PROJECTS}/{stage.project['project_id']}/revisions"


def open_revision(api: ContractClient, stage: Scene, **body: Any) -> dict[str, Any]:
    """Open the current revision of the project of the stage, as its manager does."""
    response = api.post(revisions_of(stage), headers=stage.manager.headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def read(api: ContractClient, stage: Scene, revision_id: str) -> dict[str, Any]:
    """Read a revision of the project of the stage, as its manager does."""
    response = api.get(f"{revisions_of(stage)}/{revision_id}", headers=stage.manager.headers)
    assert response.status_code == 200, response.text
    return response.json()


def update(
    api: ContractClient,
    stage: Scene,
    revision: dict[str, Any],
    headers: dict[str, str] | None = None,
    **body: Any,
) -> Any:
    """Ask for the modification of a revision at the counter read, as the manager does."""
    sent = {"lock_version": revision["lock_version"], **body}
    return api.patch(
        f"{revisions_of(stage)}/{revision['revision_id']}",
        headers=stage.manager.headers if headers is None else headers,
        json=sent,
    )


def refusal(response: Any) -> tuple[int, str, dict[str, Any]]:
    """Give the status, the code and the parameters of a refusal."""
    body = response.json()
    return response.status_code, body["code"], body.get("params", {})


def mark_it(
    api: ContractClient, stage: Scene, worker: Worker, revision: dict[str, Any], **body: Any
) -> None:
    """Mark a revision through the service and the worker."""
    sent = {"version_name": "v1.0", "lock_version": revision["lock_version"], **body}
    asked = api.post(
        f"{revisions_of(stage)}/{revision['revision_id']}/mark",
        headers=stage.manager.headers,
        json=sent,
    )
    assert asked.status_code == 202, asked.text
    assert worker.step()


@pytest.mark.requirement("WF-REV-0090-A")
def test_the_description_written_is_read_back_by_the_revision_and_the_history(
    api: ContractClient, stage: Scene
) -> None:
    # « La description modifiée avant le marquage » : the revision, answered as ``getRevision``
    # reads it, bears it, its counter advanced; the history says the same; nothing else moves.
    revision = open_revision(api, stage, description="Première version")
    answer = update(api, stage, revision, description=MARKDOWN)
    assert answer.status_code == 200, answer.text
    written = answer.json()
    assert written["description"] == MARKDOWN
    assert written["lock_version"] == revision["lock_version"] + 1
    assert "snapshot" not in written
    unchanged = {"version_name", "status", "reference_year", "inflation_rate", "win_probability"}
    assert {key: written[key] for key in unchanged} == {key: revision[key] for key in unchanged}
    assert read(api, stage, revision["revision_id"])["description"] == MARKDOWN
    listed = api.get(revisions_of(stage), headers=stage.manager.headers).json()["items"]
    assert [item["description"] for item in listed] == [MARKDOWN]


@pytest.mark.requirement("WF-REV-0090-A")
def test_a_null_description_clears_it(api: ContractClient, stage: Scene) -> None:
    revision = open_revision(api, stage, description="À effacer")
    answer = update(api, stage, revision, description=None)
    assert answer.status_code == 200, answer.text
    assert read(api, stage, revision["revision_id"])["description"] is None


@pytest.mark.requirement("WF-REV-0090-A")
@pytest.mark.parametrize(
    ("sent", "expected"),
    [
        pytest.param({}, "Écrite avant", id="absent-keeps-the-one-written"),
        pytest.param({"description": "Saisie au marquage"}, "Saisie au marquage", id="replaces"),
    ],
)
def test_the_marking_proposes_the_description_written_and_the_one_it_receives_replaces_it(
    api: ContractClient, stage: Scene, worker: Worker, sent: dict[str, Any], expected: str
) -> None:
    # « Le nom de version et la description sont ceux saisis au marquage »: the description
    # modified before is the one a marking without one keeps, and a given one replaces it.
    revision = open_revision(api, stage, description="Ouverture")
    written = update(api, stage, revision, description="Écrite avant").json()
    mark_it(api, stage, worker, written, **sent)
    after = read(api, stage, revision["revision_id"])
    assert after["status"] == "marked"
    assert after["description"] == expected


@pytest.mark.requirement("WF-REV-0090-A")
def test_a_marked_revision_is_not_modified(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « updateRevision est refusée sur une révision marquée (WF-REV-0020) »: 409 revision_draft,
    # the description of its marking unchanged.
    revision = open_revision(api, stage, description="Ouverture")
    mark_it(api, stage, worker, revision)
    marked = read(api, stage, revision["revision_id"])
    answer = update(api, stage, marked, description="Trop tard")
    assert refusal(answer) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "revision_draft"},
    )
    assert read(api, stage, revision["revision_id"]) == marked


@pytest.mark.requirement("WF-IHM-0110-A")
def test_a_modification_at_a_stale_counter_is_refused_and_writes_nothing(
    api: ContractClient, stage: Scene
) -> None:
    revision = open_revision(api, stage, description="Ouverture")
    first = update(api, stage, revision, description="Première")
    assert first.status_code == 200
    # The same counter again, now stale.
    answer = update(api, stage, revision, description="Seconde")
    assert refusal(answer) == (
        412,
        "STALE_LOCK_VERSION",
        {"expected_lock_version": revision["lock_version"] + 1},
    )
    assert read(api, stage, revision["revision_id"])["description"] == "Première"


@pytest.mark.requirement("WF-CYC-0100-A")
def test_a_terminal_project_modifies_no_revision(
    api: ContractClient, stage: Scene, owner: Engine, worker: Worker
) -> None:
    # A terminal project holds only marked revisions: the refusal of the state comes before that
    # of the marking, whatever the counter sent.
    revision = open_revision(api, stage, description="Ouverture")
    mark_it(api, stage, worker, revision)
    put_in_state(owner, stage.project["project_id"], "lost")
    answer = update(api, stage, revision, description="Trop tard")
    assert refusal(answer) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "project_not_terminal"},
    )


@pytest.mark.requirement("WF-REV-0090-A")
@pytest.mark.requirement("WF-IHM-0110-A")
def test_a_marked_revision_at_a_stale_counter_is_refused_as_stale_first(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # The counter is judged before the marking: the revision read before it was marked is stale.
    revision = open_revision(api, stage, description="Ouverture")
    mark_it(api, stage, worker, revision)
    marked = read(api, stage, revision["revision_id"])
    answer = update(api, stage, revision, description="Trop tard")
    assert refusal(answer) == (
        412,
        "STALE_LOCK_VERSION",
        {"expected_lock_version": marked["lock_version"]},
    )


@pytest.mark.requirement("WF-REV-0090-A")
def test_a_marked_revision_takes_no_row_lock_to_be_refused(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # US-4120: the designation of a reference locks the project, then the marked revisions; a
    # refusal that locked the revision first would wait for it and deadlock. Another session holds
    # the marked revision ``FOR UPDATE``: the refusal comes at once, without waiting for it.
    revision = open_revision(api, stage, description="Ouverture")
    mark_it(api, stage, worker, revision)
    marked = read(api, stage, revision["revision_id"])
    with ThreadPoolExecutor(1) as others, Session(stage.database.engine) as holding:
        holding.execute(
            select(Revision.id)
            .where(Revision.id == UUID(revision["revision_id"]))
            .with_for_update()
        )
        asked = others.submit(update, api, stage, marked, description="Trop tard")
        answer = asked.result(timeout=10)
        holding.rollback()
    assert refusal(answer) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "revision_draft"},
    )


@pytest.mark.requirement("WF-ADM-0110-A")
def test_an_unknown_revision_or_one_of_another_project_is_not_found(
    api: ContractClient, stage: Scene
) -> None:
    # The revision of another project, addressed through this one, is absent as an unknown one is.
    revision = open_revision(api, stage)
    other = api.post(PROJECTS, headers=stage.manager.headers, json={"label": "Autre"}).json()
    elsewhere = f"{PROJECTS}/{other['project_id']}/revisions/{revision['revision_id']}"
    unknown = f"{revisions_of(stage)}/{uuid4()}"
    for path in (elsewhere, unknown):
        answer = api.patch(
            path,
            headers=stage.manager.headers,
            json={"description": "x", "lock_version": revision["lock_version"]},
        )
        assert refusal(answer) == (404, "NOT_FOUND", {})


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_a_contributor_writes_the_description_and_an_outsider_does_not(
    api: ContractClient, stage: Scene
) -> None:
    # The quality of a write of the revision (WF-PRJ-0060): its contributor, not the one who holds
    # the permission without contributing. Nothing is written for the second.
    revision = open_revision(api, stage)
    done = update(api, stage, revision, stage.participant.headers, description="Participant")
    assert done.status_code == 200, done.text
    refused = update(api, stage, done.json(), stage.outsider.headers, description="Étranger")
    assert refused.status_code in (403, 404)
    assert read(api, stage, revision["revision_id"])["description"] == "Participant"


@pytest.mark.requirement("WF-REV-0090-A")
def test_an_absent_description_is_refused_and_a_too_long_one_too(
    api: ContractClient, stage: Scene
) -> None:
    revision = open_revision(api, stage, description="Ouverture")
    absent = update(api, stage, revision)
    assert absent.status_code == 422
    assert "VALUE_REQUIRED" in absent.text
    long = update(api, stage, revision, description="x" * 10001)
    assert long.status_code == 422
    assert "VALUE_TOO_LONG" in long.text
    assert read(api, stage, revision["revision_id"])["description"] == "Ouverture"
