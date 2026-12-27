# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A directory that gives the provider nobody stops the reading of the accounts (US-5710, #7541).

The provider answers 200 and counts nobody of a directory it cannot reach, or that refuses its bind,
as of one that is empty, and lists its persons disabled: the reading, which would deactivate all
their accounts, stops before any write while Waterfall holds active accounts of a directory. The
task fails, its message in the logs under its correlation, and the entries the directories failed
are counted all the same (#917). Without such an account, nothing is to be lost: the reading goes
on. What Keycloak answers in truth is tried against the platform
(``test_keycloak_identity_sync.py``).
"""

from typing import TYPE_CHECKING, Any

import pytest
import test_users_directory_disabled
import test_users_provider_reading
from metrics_reading import samples, value
from sqlalchemy import select
from task_handlers import REQUEST, deposit, task
from test_users_directory_disabled import listed, read, stored, written
from test_users_provider_reading import journal

from waterfall.core.users.interface import latest_report
from waterfall.platform.keycloak_admin import KeycloakAdmin, Synchronization
from waterfall.platform.metrics import DIRECTORY_SYNC_FAILURES, MetricsRegistry, WorkerMetrics
from waterfall.platform.tasks import BackgroundTask
from waterfall.worker.identity_sync import IdentitySync
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from uuid import UUID

    from realm import TestRealm
    from support import Logs
    from test_users_under_load import Provider

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-5710")

correlation = test_users_provider_reading.correlation
provider = test_users_directory_disabled.provider


@pytest.fixture
def admin(keycloak: Keycloak, realm_settings: ServiceSettings) -> KeycloakAdmin:
    """Give the administration client, on the realm of the test and its one directory."""
    return KeycloakAdmin(keycloak, realm_settings)


def stopped(
    database: Database, queue: TaskQueue, provider: Provider, metrics: WorkerMetrics | None = None
) -> UUID:
    """Have a worker run a reading that stops: its one attempt fails, and leaves no report."""
    task_id = deposit(database, queue)
    reading = IdentitySync(provider, metrics=metrics)
    assert Worker(database, queue, {"identity_sync": reading}, "worker").run_task(task_id)
    ended = task(database, task_id)
    # An internal error, whose reference leads to the logs; not one the worker takes again.
    assert (ended.status, ended.attempts) == ("failed", 1)
    assert ended.problem == {"code": "INTERNAL_ERROR", "status": 500, "correlation_id": REQUEST}
    with database.transaction() as session:
        assert latest_report(session) is None
    return task_id


def test_a_directory_that_gives_nobody_stops_the_reading_and_deactivates_no_account(
    database: Database, queue: TaskQueue, provider: Provider, logs: Logs
) -> None:
    # As Keycloak lists them once its bind is refused: every person disabled. A person of another
    # directory, new, is not created either: the reading writes nothing.
    rows = [written(database, email=f"person-{index}@example.org") for index in range(2)]
    provider.directory = {row["idp_subject"]: listed(row, is_enabled=False) for row in rows}
    provider.synchronized = Synchronization(failed=0, empty=("annuaire", "filiale"))
    stopped(database, queue, provider)
    assert [stored(database, row).state for row in rows] == ["active", "active"]
    assert [stored(database, row).lock_version for row in rows] == [1, 1]
    with database.transaction() as session:
        assert journal(session) == []
    # Nothing is asked of the provider after its synchronisation.
    assert provider.held == []
    # The message names the directories, and says what to do of one really emptied.
    (said,) = logs.named("task.failed")
    assert (said["level"], said["correlation_id"]) == ("error", REQUEST)
    assert "'annuaire', 'filiale'" in said["exception"]
    assert "no account is deactivated" in said["exception"]
    assert "suspend it or remove it from Keycloak" in said["exception"]
    # The directory read again, the next reading goes on, and finds every account as it was.
    provider.synchronized = Synchronization(failed=0)
    provider.directory = {row["idp_subject"]: listed(row, is_enabled=True) for row in rows}
    assert read(database, queue, provider, None).deactivated == 0


def test_the_entries_failed_are_counted_though_a_directory_that_gives_nobody_stops_the_reading(
    database: Database, queue: TaskQueue, provider: Provider
) -> None:
    # Two directories: one failed three entries, the other gave nobody (#917).
    written(database)
    provider.synchronized = Synchronization(failed=3, empty=("filiale",))
    registry = MetricsRegistry()
    stopped(database, queue, provider, WorkerMetrics(registry))
    read_metrics = samples(registry.expose().decode())
    assert value(read_metrics, f"{DIRECTORY_SYNC_FAILURES}_total") == 3


@pytest.mark.parametrize(
    "account",
    [
        None,
        {"origin": "directory", "state": "deactivated"},
        {"origin": "local"},
        {"origin": "identity_provider"},
    ],
    ids=["none", "deactivated", "local", "relayed"],
)
def test_a_directory_that_gives_nobody_is_read_while_no_account_of_a_directory_is_active(
    database: Database, queue: TaskQueue, provider: Provider, account: dict[str, Any] | None
) -> None:
    # The first reading of a directory still empty passes, as one that follows a suspension.
    if account is not None:
        row = written(database, **account)
        is_federated = account["origin"] == "directory"
        provider.directory = {
            row["idp_subject"]: listed(row, is_enabled=True, is_federated=is_federated)
        }
    provider.synchronized = Synchronization(failed=0, empty=("annuaire",))
    report = read(database, queue, provider, None)
    assert (report.created, report.updated, report.deactivated) == (0, 0, 0)
    with database.transaction() as session:
        assert session.scalars(select(BackgroundTask.status)).all() == ["succeeded"]


@pytest.mark.parametrize(
    ("answer", "empty"),
    [
        (b'{"ignored": false, "added": 0, "updated": 0, "removed": 0, "failed": 0}', True),
        # Another synchronisation of the directory under way: nothing was read either.
        (b'{"ignored": true, "added": 0, "updated": 0, "removed": 0, "failed": 0}', True),
        (b"not a document", True),
        (b'{"added": 1, "updated": 0, "failed": 0}', False),
        # A directory that changed nothing counts its persons updated.
        (b'{"added": 0, "updated": 1, "failed": 0}', False),
        (b'{"added": 0, "updated": 0, "failed": 1}', False),
    ],
    ids=["nobody", "ignored", "unreadable", "added", "updated", "failed"],
)
def test_a_directory_gives_nobody_when_the_realm_counts_none_added_updated_nor_failed(
    answer: bytes, *, empty: bool, admin: KeycloakAdmin, realm: TestRealm, logs: Logs
) -> None:
    realm.synchronization = answer
    said = admin.synchronize_directories()
    assert said.empty == (("annuaire",) if empty else ())
    (record,) = logs.named("identity_provider.directory_synchronised")
    assert record["directory"] == "annuaire"


def test_a_directory_suspended_is_not_synchronised_and_does_not_stop_the_reading(
    admin: KeycloakAdmin, realm: TestRealm
) -> None:
    realm.synchronization = b'{"added": 0, "updated": 0, "failed": 0}'
    realm.directory["config"] = {"enabled": ["false"]}
    assert admin.synchronize_directories() == Synchronization(failed=0)
