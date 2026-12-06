# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reference is no longer correctable once the project received an actual cost (US-4070).

``designateReferenceRevision`` on a project whose revisions are marked and whose actual costs are
imported through the service (``applyImport``): any line of cost imputed to the project or to one
of its subprojects, excluded from the scope tracked or not, closes the correction of the reference
(``reference_correctable``, WF-REV-0040-A). The project is In progress by the designation of its
first reference and the entering of its code, the actual costs being imported only then.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from actual_costs_import_support import CODE, SUBPROJECT, analysed, declare, extraction, line
from actual_costs_import_support import subproject as make_subproject
from fastapi.testclient import TestClient
from imports_trial import apply, import_worker, read, run
from projects_support import Scene
from projects_support import scene as make_scene
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from support import ContractClient, wait_for_a_lock
from test_reference_designation import (
    EARLY,
    STATE_FORBIDS,
    designate,
    entered,
    journal,
    marked,
    missing,
    project_path,
    project_row,
    references,
    refusal,
)
from test_reference_designation import read as read_revision

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.costs.tables import CostLine
from waterfall.core.projects.interface import lock_project, project_has_actual_costs
from waterfall.core.revisions.interface import reference_correctable
from waterfall.platform.keycloak_admin import KeycloakAdmin

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket
    from waterfall.worker.runner import Worker

CLOSED = ["reference_correctable"]
REFUSED = {"missing_condition": "reference_correctable"}


@pytest.fixture
def services(
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> Services:
    """Give the services of the API on the database, the queue and the bucket of the test."""
    return Services(
        database, keycloak, KeycloakAdmin(keycloak, realm_settings), queue, backups_bucket
    )


@pytest.fixture
def api(contract: OpenAPI, services: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    app = create_app(services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a project in pricing, its manager, and the mapping of the actual costs declared."""
    made = make_scene(api, owner, database, realm)
    declare(database)
    return made


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the imports."""
    return import_worker(database, queue, backups_bucket)


def offers(api: ContractClient, stage: Scene) -> tuple[dict[str, Any], dict[str, Any]]:
    """Mark the offers v2 then v3 of the project; give them, v2 designated by mistake, in progress.

    Both are marked before the designation, so that none is marked since it; the code is entered
    after, which puts the project In progress, where the actual costs may be imported.
    """
    v2 = marked(api, stage, "v2", EARLY)
    v3 = marked(api, stage, "v3", EARLY + timedelta(days=1))
    assert designate(api, stage, v2["revision_id"]).status_code == 200
    assert entered(api, stage, CODE).json()["state"] == "in_progress"
    return v2, v3


def receive(
    api: ContractClient, stage: Scene, worker: Worker, *rows: tuple[Any, ...]
) -> dict[str, Any]:
    """Import an extraction of these lines as the manager does, until it is applied; give it."""
    found = analysed(api, stage, worker, extraction(rows))
    applying = apply(api, stage, found["import_id"])
    assert applying.status_code == 202, applying.text
    run(worker)
    done = read(api, stage, found["import_id"])
    assert done["status"] == "applied", done
    return done


def listed(api: ContractClient, stage: Scene, revision_id: str) -> dict[str, Any]:
    """Read the revision among those ``listRevisions`` gives, as the manager does."""
    response = api.get(f"{project_path(stage)}/revisions", headers=stage.manager.headers)
    assert response.status_code == 200, response.text
    [found] = [each for each in response.json()["items"] if each["revision_id"] == revision_id]
    return found


def exclude_every_line(stage: Scene) -> None:
    """Exclude the lines of the project from the scope tracked, around the service."""
    with stage.owner.begin() as connection:
        connection.execute(
            update(CostLine)
            .where(CostLine.project_id == UUID(stage.project["project_id"]))
            .values(is_in_tracked_scope=False, excluded_reason="Hors contrat")
        )


@pytest.mark.requirement("WF-REV-0040-A")
def test_v3_is_accepted_after_v2_by_mistake_while_no_actual_cost_is_received(
    api: ContractClient, stage: Scene
) -> None:
    # « Un projet dont les offres v2 puis v3 sont marquées, et dont v2 a été désignée par erreur,
    # accepte la désignation de v3 tant qu'il n'a reçu aucun coût réel. »
    v2, v3 = offers(api, stage)
    assert missing(read_revision(api, stage, v3["revision_id"]))["designate_reference"] == []
    corrected = designate(api, stage, v3["revision_id"])
    assert corrected.status_code == 200, corrected.text
    assert references(stage) == ["v3"]
    assert read_revision(api, stage, v2["revision_id"])["is_reference"] is False


def counters(api: ContractClient, stage: Scene, *revisions: dict[str, Any]) -> list[int]:
    """Read the counter of each revision, as the base keeps it."""
    return [read_revision(api, stage, each["revision_id"])["lock_version"] for each in revisions]


@pytest.mark.requirement("WF-REV-0040-A")
def test_v3_is_refused_once_an_import_of_actual_costs_imputed_a_line(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « … et la refuse une fois appliqué un import de coûts réels qui lui impute une ligne. » :
    # 409 ``STATE_FORBIDS_OPERATION``, ``reference_correctable`` missing, the counters and the
    # reference unchanged.
    v2, v3 = offers(api, stage)
    receive(api, stage, worker, line(element=CODE, number="FA-1"))
    before = (project_row(stage), len(journal(stage)), counters(api, stage, v2, v3))
    answer = designate(api, stage, v3["revision_id"])
    assert refusal(answer) == (409, STATE_FORBIDS, REFUSED)
    assert (project_row(stage), len(journal(stage)), counters(api, stage, v2, v3)) == before
    assert references(stage) == ["v2"]


@pytest.mark.requirement("WF-REV-0040-A")
def test_the_command_of_the_marked_revisions_lacks_the_condition_once_a_cost_is_received(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « … la commande ``designate_reference`` de ses révisions marquées porte
    # ``reference_correctable`` manquante » : in ``getRevision`` and in ``listRevisions``.
    v2, v3 = offers(api, stage)
    assert missing(listed(api, stage, v3["revision_id"]))["designate_reference"] == []
    receive(api, stage, worker, line(element=CODE, number="FA-1"))
    for revision in (v2, v3):
        assert (
            missing(read_revision(api, stage, revision["revision_id"]))["designate_reference"]
            == CLOSED
        )
        assert missing(listed(api, stage, revision["revision_id"]))["designate_reference"] == CLOSED


@pytest.mark.requirement("WF-REV-0040-A")
def test_excluding_the_line_afterwards_does_not_reopen_the_designation(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « … exclue du périmètre suivi ou non » : the rule of ``Subproject.has_actual_costs``, a line
    # excluded still counts (decision of 2026-12-04).
    _, v3 = offers(api, stage)
    receive(api, stage, worker, line(element=CODE, number="FA-1"))
    exclude_every_line(stage)
    assert missing(read_revision(api, stage, v3["revision_id"]))["designate_reference"] == CLOSED
    answer = designate(api, stage, v3["revision_id"])
    assert refusal(answer) == (409, STATE_FORBIDS, REFUSED)
    assert references(stage) == ["v2"]
    with stage.database.transaction() as session:
        project_id = UUID(stage.project["project_id"])
        assert project_has_actual_costs(session, project_id) is True
        assert reference_correctable(session, project_id) is False


@pytest.mark.requirement("WF-REV-0040-A")
def test_a_line_imputed_to_a_subproject_closes_the_designation_too(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « … imputée au projet ou à l'un de ses sous-projets ».
    _, v3 = offers(api, stage)
    make_subproject(api, stage)
    receive(api, stage, worker, line(element=SUBPROJECT, number="FA-2"))
    answer = designate(api, stage, v3["revision_id"])
    assert refusal(answer) == (409, STATE_FORBIDS, REFUSED)
    assert references(stage) == ["v2"]


@pytest.mark.requirement("WF-REV-0040-A")
def test_a_project_without_a_line_of_cost_has_no_actual_cost(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # No line imputed: the question says no, and an import that rejects every line imputes none.
    offers(api, stage)
    project_id = UUID(stage.project["project_id"])
    with stage.database.transaction() as session:
        assert project_has_actual_costs(session, project_id) is False
        assert reference_correctable(session, project_id) is True
    done = receive(api, stage, worker, line(element="A.ABC.26002", number="FA-3"))
    assert [(each["code"], each["params"]) for each in done["report"]["rejected"]] == [
        ("WBS_ELEMENT_OUTSIDE_PROJECT", {"wbs_element": "A.ABC.26002"})
    ]
    with stage.database.transaction() as session:
        assert session.scalars(select(CostLine)).all() == []
        assert project_has_actual_costs(session, project_id) is False


@pytest.mark.requirement("WF-REV-0040-A")
def test_the_designation_waits_for_the_lock_of_the_project_the_import_takes(
    api: ContractClient, stage: Scene, database: Database
) -> None:
    # The import of the actual costs (``lock_project``, see the application under the lock of the
    # project in test_actual_costs_apply) and the designation lock the same row: a designation
    # waits for a transaction that holds it, so that it judges ``reference_correctable`` after it.
    v2 = marked(api, stage, "v2", EARLY)
    project_id = UUID(stage.project["project_id"])
    with ThreadPoolExecutor(1) as others, Session(database.engine) as holding:
        lock_project(holding, project_id)
        designation = others.submit(designate, api, stage, v2["revision_id"])
        wait_for_a_lock(database, 1)
        assert not designation.done()
        holding.commit()
        assert designation.result(timeout=20).status_code == 200
