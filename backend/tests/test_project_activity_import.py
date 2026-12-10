# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The remaining to commit imported on a project of an activity (US-4170).

The set apart of ``test_project_activity.py`` (``project_activity_support``): a project of A, one
without activity, In progress, a workbook « Reste à engager » that brings a line of five hours of
a category the reference does not employ to ten, through the service and its worker. The scale of
the file is the basis of the revision, at the activity of its project (WF-PRJ-0100).
"""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from estimate_import_support import entry_of
from estimate_support import costing
from fastapi.testclient import TestClient
from imports_trial import import_worker
from project_activity_support import (
    SetApart,
    activity,
    in_progress_of,
    own_rate,
    supervised,
    supervision,
)
from projects_support import scene as make_scene
from remaining_import_support import analysed, applied, row_of, workbook
from remaining_support import task_named
from support import ContractClient

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.platform.keycloak_admin import KeycloakAdmin

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket
    from waterfall.worker.runner import Worker
OUTSIDE = "Hors sous-projet"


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
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the imports."""
    return import_worker(database, queue, backups_bucket)


@pytest.fixture
def apart(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> SetApart:
    """Give the set apart: a default rate of 100, the activities A and B, A's own rate of 120."""
    stage: Scene = make_scene(api, owner, database, realm)
    costs = costing(database, "100.00")
    a = activity(database, "NUC", "Nucléaire")
    b = activity(database, "FER", "Ferroviaire")
    own_rate(database, costs.labour, a, "120.00")
    return SetApart(stage, costs, a, b)


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.requirement("WF-INTF-0120-A")
@pytest.mark.parametrize(("of_a", "worth"), [(True, "1200.00"), (False, "1000.00")])
def test_a_remaining_imported_on_a_project_of_a_is_priced_at_its_rate_not_at_the_default_one(
    api: ContractClient, apart: SetApart, worker: Worker, *, of_a: bool, worth: str
) -> None:
    # A line of five hours of a category the reference does not employ, so that the revision
    # keeps no rate of it, brought to ten hours — 1.25 day at eight hours a day — by the file:
    # worth 1 200 on a project of A, 1 000 on one without activity.
    role = supervision(apart.stage.database, apart)
    review = in_progress_of(api, apart, apart.a if of_a else None)
    stage = review.tree.stage
    line = supervised(review, role, "Supervision")
    task = task_named(review.tree, "Tâche Supervision")
    entry = entry_of(stage.database, ResourceRole, role)
    rows = [["1 Tâche Supervision", entry, "Supervision", 1.25, None, line["lineage_id"]]]
    content = workbook({OUTSIDE: rows}, {"1 Tâche Supervision": task["lineage_id"]})
    import_id = analysed(api, stage, worker, content)
    applied(api, stage, worker, import_id)
    written = row_of(stage, line["node_id"])
    assert written.hours == Decimal(10)
    assert written.reestimated_amount == Decimal(worth)
