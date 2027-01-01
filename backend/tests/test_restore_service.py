# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The service of the restoration runs the restorations the API deposits, in their order (#985).

Each test makes an installation of its own (``installations``) and serves the API on it, the
maintenance in its database; the service of the restoration runs on the same queue, as the owner of
both databases. Keycloak is not here: what a restoration asks of it is kept by ``Provider``, in its
order; the tests of the platform try the requests themselves (``test_keycloak_restoration``).
"""

import json
import tarfile
import threading
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from access_rows import role
from fastapi.testclient import TestClient
from installations import (
    Installation,
    Provider,
    Take,
    inscribe,
    restorer_headers,
    written_task,
)
from metrics_reading import Samples, samples, value
from sqlalchemy import Engine, insert, select, text
from sqlalchemy.exc import OperationalError
from support import ContractClient, Logs, emptied, nowhere
from task_handlers import Runs, deposit, held_run

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.tables import AccessRole
from waterfall.core.backups.interface import keep_for_restoration
from waterfall.core.backups.tables import Backup
from waterfall.core.projects.interface import current_day
from waterfall.migrations.runner import upgrade
from waterfall.platform.audit import AuditEntry
from waterfall.platform.cache import is_warmed, keep_warmed
from waterfall.platform.database import Database, create_database_engine, utc_now
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.maintenance import DEADLINE, Maintenance, Restoring
from waterfall.platform.metrics import RESTORATION_ABANDONED
from waterfall.platform.restoration import kept_for
from waterfall.platform.tasks import BackgroundTask
from waterfall.restore import task as restoration
from waterfall.restore.provider import RealmNotAppliedError, RealmRequests
from waterfall.restore.runner import RECOURSE, Restorer
from waterfall.restore.task import GIVE_THE_REALM_BACK, RestoreTask, await_runs
from waterfall.worker.backup import MANIFEST
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from openapi_core import OpenAPI
    from realm import TestRealm

    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

RESTORES = "/api/v1/restores"
LIVENESS = "/api/v1/health"
METRICS = "/api/v1/metrics"
# What the probe says of a maintenance a restoration given up keeps (#1016).
ABANDONED = {"status": "maintenance", "restoration": "abandoned"}
# What the operator runs on the database, as deploy/compose/README.md says (« Restaurer »): restore
# again the restoration given up, or lift the maintenance once the databases are checked.
RESTORE_AGAIN = "UPDATE platform.restoration SET abandoned = false, attempts = 1, held_at = now()"
LIFT = "DELETE FROM platform.restoration; DELETE FROM platform.maintenance"


@dataclass
class Service:
    """The service of the restoration on an installation, what it asks Keycloak, and its API."""

    restorer: Restorer
    provider: Provider
    maintenance: Maintenance
    api: ContractClient
    headers: dict[str, str]
    sessions: str


@pytest.fixture
def service(
    installation: Installation,
    queue: TaskQueue,
    installation_api: ContractClient,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Service]:
    """Run the service of the restoration on an installation, its steps kept in their order."""
    yield from served(installation, queue, installation_api, realm, monkeypatch)


@pytest.fixture
def emptied_api(
    installation: Installation,
    emptied_queue: TaskQueue,
    contract: OpenAPI,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
) -> ContractClient:
    """Serve the API on an installation, its queue on a Redis a test may empty (``FLUSHDB``)."""
    services = Services(
        installation.database,
        keycloak,
        KeycloakAdmin(keycloak, realm_settings),
        emptied_queue,
        installation.bucket,
        Maintenance.of(installation.database, emptied_queue),
    )
    return ContractClient(TestClient(create_app(services), raise_server_exceptions=False), contract)


@pytest.fixture
def emptied_service(
    installation: Installation,
    emptied_queue: TaskQueue,
    emptied_api: ContractClient,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Service]:
    """Run the service of the restoration beside that API, on the same Redis."""
    yield from served(installation, emptied_queue, emptied_api, realm, monkeypatch)


def served(
    installation: Installation,
    queue: TaskQueue,
    api: ContractClient,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Service]:
    """Run the service of the restoration on an installation, beside its API, then stop it.

    Its steps are kept in their order. The sessions of the front it closes are those of a pattern
    of the test alone: other tests share the Redis.
    """
    steps: list[str] = []
    provider = Provider(steps)
    sessions = f"wf-test-{uuid4().hex}:"
    owner = Database(create_database_engine(installation.owner["waterfall"]))
    maintenance = Maintenance(owner, queue.client, f"{sessions}*")
    for name in ("keep_for_restoration", "replace", "write_back_after_restoration"):
        monkeypatch.setattr(restoration, name, kept_as(steps, name, getattr(restoration, name)))

    def migrate(engine: Engine) -> None:
        steps.append("migrate")
        upgrade(engine)

    task = RestoreTask(installation.owner, installation.bucket, maintenance, provider, migrate)
    restorer = Restorer(owner, queue, task, "restorer-test", Timing(0, 0.1))
    restorer.queue.prepare()
    headers = restorer_headers(installation, realm)
    yield Service(restorer, provider, maintenance, api, headers, sessions)
    owner.dispose()


def kept_as(steps: list[str], name: str, done: Any) -> Any:
    """Keep the step a function of the restoration makes, then make it."""

    def keeping(*arguments: Any) -> Any:
        steps.append(f"replace {arguments[0]}" if name == "replace" else name)
        return done(*arguments)

    return keeping


def taken(installation: Installation) -> dict[str, str]:
    """Give the identifier and the date of the latest backup, as the list says them."""
    with installation.database.transaction() as session:
        backup = session.scalars(
            select(Backup).order_by(Backup.taken_at.desc(), Backup.id.desc()).limit(1)
        ).one()
    return {"backup_id": str(backup.id), "taken_at": iso(backup)}


def iso(backup: Backup) -> str:
    """Write the date of a backup as the API does."""
    return backup.taken_at.isoformat().replace("+00:00", "Z")


def asked(backup: dict[str, str], taken_at: str | None = None) -> dict[str, object]:
    """Ask for the restoration of a backup, the date its confirmation states."""
    return {
        "backup_id": backup["backup_id"],
        "confirmed": True,
        "acknowledged_backup_taken_at": taken_at or backup["taken_at"],
    }


def operated(installation: Installation, statements: str) -> None:
    """Run what the operator runs on the database of Waterfall, as its owner."""
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        for statement in statements.split(";"):
            connection.execute(text(statement))
    owner.dispose()


def collected(service: Service) -> Samples:
    """Collect the metrics of the API beside the service, as Prometheus does, in maintenance."""
    response = service.api.get(METRICS)
    assert response.status_code == 200
    return samples(response.text)


def read_task(installation: Installation, task_id: str) -> BackgroundTask:
    """Read a task in the database of the installation."""
    with installation.database.transaction() as session:
        return session.get_one(BackgroundTask, UUID(task_id))


@pytest.mark.requirement("WF-ADM-0160-A")
def test_a_restoration_asked_of_the_api_is_run_by_its_service_alone_and_inscribed_last(
    installation: Installation, take: Take, service: Service, queue: TaskQueue, logs: Logs
) -> None:
    # « Une inscription faite après la sauvegarde est encore présente après la restauration, et la
    # dernière inscription est la restauration elle-même. » The task goes to the stream of the
    # restorations, never to the worker's, which runs nothing of it; the service runs it in the
    # order of #981 — sessions closed, kept, replaced, migrated, written back, the caches of
    # Keycloak cleared and its realm applied again, sessions closed again —, then lifts the
    # maintenance, the restoration inscribed last.
    take()
    backup = taken(installation)
    after = inscribe(installation.database, "Après la sauvegarde")
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert answer.status_code == 202
    task_id = answer.json()["task_id"]
    assert UUID(task_id) in queue.restores().waiting()
    assert UUID(task_id) not in queue.waiting()
    assert not Worker(installation.database, queue, {}, "worker-test", Timing(0, 0.1)).step()
    assert service.restorer.step()
    assert service.provider.steps == [
        "close_sessions",
        "keep_for_restoration",
        "prepare",
        "replace waterfall",
        "replace identity_provider",
        "migrate",
        "write_back_after_restoration",
        "clear_caches",
        "apply_realm",
        "remove",
        "close_sessions",
    ]
    assert service.maintenance.current() is None
    assert service.api.get("/api/v1/health").json() == {"status": "ok"}
    read = service.api.get(f"/api/v1/tasks/{task_id}", headers=service.headers)
    assert (read.status_code, read.json()["status"]) == (200, "succeeded")
    lifted = logs.named("restore.maintenance_lifted")
    correlation = read_task(installation, task_id).correlation_id
    assert [(r.get("correlation_id"), r.get("task_id")) for r in lifted] == [(correlation, task_id)]
    with installation.database.transaction() as session:
        latest = AuditEntry.occurred_at.desc(), AuditEntry.id.desc()
        last = session.scalars(select(AuditEntry).order_by(*latest).limit(1)).one()
        kept = session.scalar(select(AuditEntry.id).where(AuditEntry.id == after))
    assert (last.action, str(last.object_id)) == ("restore", backup["backup_id"])
    assert kept == after
    assert not queue.restores().waiting()


@pytest.mark.story("US-5390")
def test_a_restoration_beside_a_redis_still_warm_has_the_portfolio_warmed_again(
    installation: Installation, take: Take, service: Service, queue: TaskQueue
) -> None:
    # « la première ouverture d'une vue après […] une restauration » : the entries of the cache are
    # those of the projects replaced; the key that says the day warmed goes, in a Redis that the
    # restoration leaves in place, and the warming is due again (``test_portfolio_warming``).
    today = current_day(utc_now())
    keep_warmed(queue.client, today, 600)
    take()
    backup = taken(installation)
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert answer.status_code == 202
    assert service.restorer.step()
    assert read_task(installation, answer.json()["task_id"]).status == "succeeded"
    assert not is_warmed(queue.client, today)


@pytest.mark.requirement("WF-ADM-0160-A")
def test_no_partial_restoration_is_offered_both_databases_are_replaced_whole(
    contract: OpenAPI, installation: Installation, take: Take, service: Service
) -> None:
    # « Aucune restauration partielle n'est proposée. » The request names a backup and its date,
    # nothing that would choose a part of it; a role made after the backup is gone from the
    # database of Waterfall, and a realm made after it from the provider's.
    body = contract.spec / "paths" / "/restores" / "post" / "requestBody" / "content"
    schema = body / "application/json" / "schema"
    assert set((schema / "properties").keys()) == {
        "backup_id",
        "external_backup_upload_id",
        "acknowledged_backup_taken_at",
        "confirmed",
    }
    take()
    backup = taken(installation)
    later = role(installation.database, "Après la sauvegarde")
    provider = create_database_engine(installation.owner["identity_provider"])
    with provider.begin() as connection:
        connection.exec_driver_sql("INSERT INTO realm VALUES ('after-the-backup')")
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert answer.status_code == 202
    assert service.restorer.step()
    with provider.connect() as connection:
        realms = connection.exec_driver_sql("SELECT id FROM realm").scalars().all()
    provider.dispose()
    with installation.database.transaction() as session:
        assert session.get(AccessRole, later) is None
    assert realms == ["waterfall"]


@pytest.mark.requirement("WF-ADM-0160-A")
def test_the_confirmation_names_the_date_of_the_backup_another_date_is_refused(
    installation: Installation, take: Take, service: Service, queue: TaskQueue
) -> None:
    # « La confirmation nomme la date de la sauvegarde. » A date that is not the backup's is a
    # confirmation that does not name it: 400, and nothing is deposited.
    take()
    backup = taken(installation)
    answer = service.api.post(
        RESTORES, json=asked(backup, "2026-01-01T00:00:00Z"), headers=service.headers
    )
    assert answer.status_code == 400
    assert answer.json()["code"] == "CONFIRMATION_REQUIRED"
    assert not queue.restores().waiting()


@pytest.mark.requirement("WF-ADM-0160-A")
@pytest.mark.parametrize("confirmation", [{"confirmed": False}, {}])
def test_a_restoration_without_its_confirmation_is_refused_by_the_guard(
    installation: Installation,
    take: Take,
    service: Service,
    queue: TaskQueue,
    confirmation: dict[str, bool],
) -> None:
    # « n’est appliquée qu’après une confirmation » (WF-ADM-0160) : `confirmed` false or absent
    # is the 400 of the guard, not a 422 of the body — the schema leaves it to the guard
    # (US-0702/L3, #1664) —, and nothing is deposited.
    take()
    backup = taken(installation)
    sent = {key: value for key, value in asked(backup).items() if key != "confirmed"}
    answer = service.api.post(RESTORES, json={**sent, **confirmation}, headers=service.headers)
    assert answer.status_code == 400
    assert answer.json() == {
        "code": "CONFIRMATION_REQUIRED",
        "status": 400,
        "correlation_id": answer.json()["correlation_id"],
    }
    assert not queue.restores().waiting()


def test_an_unknown_backup_is_not_found_and_a_second_restoration_conflicts(
    installation: Installation, take: Take, service: Service
) -> None:
    # The refusals of startRestore: a backup unknown, 404; a restoration already queued, 409.
    take()
    backup = taken(installation)
    unknown = {**backup, "backup_id": str(uuid4())}
    missing = service.api.post(RESTORES, json=asked(unknown), headers=service.headers)
    assert missing.status_code == 404
    first = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    second = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert first.status_code == 202
    assert (second.status_code, second.json()["code"]) == (409, "STATE_FORBIDS_OPERATION")


@pytest.mark.requirement("WF-ADM-0110-A")
def test_a_restoration_asked_without_the_permission_to_read_the_backups_is_not_found(
    installation: Installation,
    take: Take,
    service: Service,
    realm: TestRealm,
    queue: TaskQueue,
) -> None:
    # « Une adresse d’objet inexistant et une adresse d’objet non consultable mènent au même
    # écran. » The permission to restore without that to read the backups: the backup named does
    # not exist for the caller, 404 as an unknown one, and nothing is deposited.
    take()
    backup = taken(installation)
    restoring_only = restorer_headers(installation, realm, ("platform_restore",), "Louise")
    hidden = service.api.post(RESTORES, json=asked(backup), headers=restoring_only)
    unknown = service.api.post(
        RESTORES, json=asked({**backup, "backup_id": str(uuid4())}), headers=service.headers
    )
    assert hidden.status_code == unknown.status_code == 404
    assert hidden.json()["code"] == unknown.json()["code"] == "NOT_FOUND"
    assert not queue.restores().waiting()


def test_in_maintenance_every_operation_but_the_probe_answers_503_and_the_probe_says_it(
    service: Service,
) -> None:
    # The maintenance of a restoration (#604): the probe of liveness says it, and its end; every
    # other operation answers 503 COMPONENT_UNAVAILABLE, the database being replaced.
    service.maintenance.hold(Restoring(uuid4(), {}, None, "request-3f6a", 1))
    refused = service.api.get("/api/v1/me", headers=service.headers)
    assert refused.status_code == 503
    assert (refused.json()["code"], refused.json()["params"]) == (
        "COMPONENT_UNAVAILABLE",
        {"component": "database"},
    )
    assert service.api.get("/api/v1/health").json() == {"status": "maintenance"}
    service.maintenance.lift()
    assert service.api.get("/api/v1/health").json() == {"status": "ok"}
    assert service.api.get("/api/v1/me", headers=service.headers).status_code == 200


def test_a_restoration_closes_the_sessions_of_the_front_before_it_keeps_and_once_done(
    installation: Installation, take: Take, service: Service, queue: TaskQueue
) -> None:
    # Proper to US-0440: during a restoration, the users are signed out — every session of the
    # provider closed, and the front's, which Redis keeps, deleted —, before anything is kept, and
    # again at the end: a session opened meanwhile does not outlive it.
    take()
    backup = taken(installation)
    queue.client.set(f"{service.sessions}session:before", "{}")
    seen: list[int] = []
    keep = restoration.keep_for_restoration

    def keeping(*arguments: Any) -> None:
        seen.append(int(queue.client.exists(f"{service.sessions}session:before")))
        queue.client.set(f"{service.sessions}session:meanwhile", "{}")
        keep(*arguments)

    restoration.keep_for_restoration = keeping
    try:
        service.api.post(RESTORES, json=asked(backup), headers=service.headers)
        assert service.restorer.step()
    finally:
        restoration.keep_for_restoration = keep
    assert seen == [0]
    assert not queue.client.exists(
        f"{service.sessions}session:before", f"{service.sessions}session:meanwhile"
    )
    assert service.provider.steps.count("close_sessions") == 2


def test_a_backup_of_a_newer_version_fails_its_restoration_before_the_maintenance(
    installation: Installation, service: Service, tmp_path: Path
) -> None:
    # Proper to US-0440: a backup of a version newer than the installation is refused, by the
    # task, before the maintenance: no session closed, nothing kept nor replaced.
    manifest = tmp_path / MANIFEST
    manifest.write_text(json.dumps({"application_version": "999.0.0", "databases": []}))
    archive = tmp_path / "newer.tar"
    with tarfile.open(archive, "w") as tar:
        tar.add(manifest, arcname=MANIFEST)
    installation.bucket.upload("newer.tar", archive)
    backup_id, at = newer_backup(installation)
    confirmed = {"backup_id": str(backup_id), "taken_at": at}
    answer = service.api.post(RESTORES, json=asked(confirmed), headers=service.headers)
    assert answer.status_code == 202
    assert service.restorer.step()
    failed = read_task(installation, answer.json()["task_id"])
    assert failed.status == "failed"
    assert failed.problem is not None
    assert (failed.problem["code"], failed.problem["params"]["backup_version"]) == (
        "BACKUP_FROM_NEWER_VERSION",
        "999.0.0",
    )
    assert service.provider.steps == []
    assert service.maintenance.current() is None


def newer_backup(installation: Installation) -> tuple[UUID, str]:
    """Record a backup of a newer version, whose archive is ``newer.tar``; give it and its date."""
    task_id = written_task(installation.database, "backup", "succeeded")
    backup_id, at = uuid4(), utc_now()
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        connection.execute(
            insert(Backup).values(
                id=backup_id,
                taken_at=at,
                size_bytes=1,
                verification="passed",
                origin="manual",
                is_retained=False,
                object_key="newer.tar",
                application_version="999.0.0",
                schema_revision="9999",
                task_id=task_id,
            )
        )
    owner.dispose()
    return backup_id, at.isoformat().replace("+00:00", "Z")


@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_interrupted_in_maintenance_starts_again_and_lifts_it_at_its_end(
    installation: Installation, take: Take, service: Service
) -> None:
    # A restoration interrupted once the maintenance is held — the realm not applied again —
    # leaves the maintenance and its entry: taken over, it starts again from the beginning, its
    # attempt counted in the maintenance, and lifts it once it has ended. The journal names the
    # restoration once.
    service.provider.failing = 1
    take()
    backup = taken(installation)
    service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert service.restorer.step()
    held = service.maintenance.current()
    assert held is not None
    assert held.attempts == 1
    assert service.api.get("/api/v1/health").json() == {"status": "maintenance"}
    assert service.restorer.step()
    assert service.maintenance.current() is None
    with installation.database.transaction() as session:
        restored = session.scalars(select(AuditEntry).where(AuditEntry.action == "restore")).all()
    assert len(restored) == 1
    assert service.provider.steps.count("keep_for_restoration") == 2


@pytest.mark.requirement("WF-ARC-0090-A")
def test_redis_emptied_during_a_restoration_lifts_no_maintenance_until_the_restoration_ends(
    installation: Installation, take: Take, emptied_service: Service, emptied_queue: TaskQueue
) -> None:
    # « Le vidage de Redis pendant une restauration ne lève pas la maintenance : l'API refuse toute
    # requête jusqu'à la fin de la restauration. » (#956) A restoration interrupted once the
    # maintenance is held, then Redis emptied whole (`FLUSHDB`), its streams with it: the API
    # still refuses every operation and its probe says the maintenance, read in the database. The
    # service makes its stream again, deposits the restoration the maintenance holds, runs it to
    # its end, and only then does the API serve again.
    service = emptied_service
    service.provider.failing = 1
    take()
    backup = taken(installation)
    asked_for = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert service.restorer.step()
    assert service.maintenance.current() is not None
    emptied(emptied_queue)
    refused = service.api.get("/api/v1/me", headers=service.headers)
    assert (refused.status_code, refused.json()["code"]) == (503, "COMPONENT_UNAVAILABLE")
    assert service.api.get("/api/v1/health").json() == {"status": "maintenance"}
    assert not service.restorer.step()
    assert service.api.get("/api/v1/me", headers=service.headers).status_code == 503
    assert service.restorer.step()
    assert service.maintenance.current() is None
    assert service.api.get("/api/v1/health").json() == {"status": "ok"}
    assert service.api.get("/api/v1/me", headers=service.headers).status_code == 200
    assert read_task(installation, asked_for.json()["task_id"]).status == "succeeded"
    assert service.provider.steps.count("keep_for_restoration") == 2


@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_interrupted_once_the_caches_are_cleared_gives_the_realm_back_first(
    installation: Installation, take: Take, service: Service
) -> None:
    # Interrupted once the caches of Keycloak are cleared, the realm not applied again: Keycloak
    # serves the realm of the backup, whose secrets refuse the service account and the client of
    # the bootstrap. Taken up, the restoration has the realm of the installation applied again
    # first, then starts again from the beginning, and lifts the maintenance at its end.
    service.provider.failing = 1
    take()
    backup = taken(installation)
    service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert service.restorer.step()
    assert service.maintenance.current() is not None
    assert service.provider.serving_backup
    del service.provider.steps[:]
    assert service.restorer.step()
    assert service.provider.steps[:3] == ["apply_realm", "close_sessions", "keep_for_restoration"]
    assert service.maintenance.current() is None
    assert service.api.get("/api/v1/health").json() == {"status": "ok"}


@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_whose_caches_were_cleared_their_answer_lost_gives_the_realm_back_first(
    installation: Installation, take: Take, service: Service
) -> None:
    # The caches of Keycloak cleared, their answer lost: Keycloak serves the realm of the backup,
    # and the restoration is interrupted. The mark that it asked for them is kept before it asks:
    # taken up, it has the realm of the installation applied again first, before anything that
    # the realm of the backup would refuse, and lifts the maintenance at its end.
    service.provider.answer_lost = True
    take()
    backup = taken(installation)
    service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert service.restorer.step()
    held = service.maintenance.current()
    assert held is not None
    assert held.caches_cleared
    assert service.provider.serving_backup
    del service.provider.steps[:]
    assert service.restorer.step()
    assert service.provider.steps[:3] == ["apply_realm", "close_sessions", "keep_for_restoration"]
    assert service.maintenance.current() is None


def test_a_restoration_ended_whose_maintenance_was_not_lifted_lifts_it_and_runs_no_more(
    installation: Installation,
    take: Take,
    service: Service,
    monkeypatch: pytest.MonkeyPatch,
    logs: Logs,
) -> None:
    # The task succeeded and the restoration inscribed, committed, then the maintenance not lifted
    # — the database out of reach, the process stopped —: the entry is left. Taken over, the
    # restoration lifts the maintenance and runs nothing again; the journal names it once. The
    # lifting is logged under the correlation of the restoration, and of its task.
    lift = service.restorer.maintenance.lift
    lifts: list[int] = []

    def lifting() -> None:
        lifts.append(1)
        if len(lifts) == 1:
            statement = "DELETE FROM platform.restoration"
            raise OperationalError(statement, None, ConnectionError("database out of reach"))
        lift()

    monkeypatch.setattr(service.restorer.maintenance, "lift", lifting)
    take()
    backup = taken(installation)
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert service.restorer.step()
    assert service.maintenance.current() is not None
    assert service.restorer.step()
    assert service.maintenance.current() is None
    assert len(lifts) == 2
    assert service.provider.steps.count("keep_for_restoration") == 1
    task = read_task(installation, answer.json()["task_id"])
    assert task.status == "succeeded"
    lifted = logs.named("restore.maintenance_lifted")
    assert [(r.get("correlation_id"), r.get("task_id")) for r in lifted] == [
        (task.correlation_id, str(task.id))
    ]
    with installation.database.transaction() as session:
        restored = session.scalars(select(AuditEntry).where(AuditEntry.action == "restore")).all()
    assert len(restored) == 1
    assert not service.restorer.queue.waiting()


@pytest.mark.story("US-2940")
@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_whose_attempts_are_spent_replacing_keeps_the_maintenance_for_the_operator(
    installation: Installation, take: Take, service: Service, logs: Logs
) -> None:
    # #1016, decision of the author of 2026-11-22: three attempts interrupted — the realm never
    # applied again, each attempt taken up says what the operator does, and goes on: refused —; the
    # next one taken over gives it up: its task fails and the entry is acknowledged. The databases
    # replaced, the maintenance is kept, which the probe says, and the log with what the operator
    # does: deposited no more, its failure is said once. The operator restores again, as the
    # README says: the restoration runs from the beginning, and lifts the maintenance at its end.
    service.provider.failing = 9
    take()
    backup = taken(installation)
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    for _ in range(4):
        assert service.restorer.step()
    assert service.provider.steps.count("clear_caches") == 1
    assert service.provider.steps.count("apply_realm") == 3
    told = [record["action"] for record in logs.named("restore.realm_not_given_back")]
    assert told == [GIVE_THE_REALM_BACK] * 2
    held = service.maintenance.current()
    assert held is not None
    assert (held.abandoned, held.caches_cleared, held.attempts) == (True, True, 3)
    assert service.api.get(LIVENESS).json() == ABANDONED
    assert service.api.get("/api/v1/me", headers=service.headers).status_code == 503
    task = read_task(installation, answer.json()["task_id"])
    assert (task.status, (task.problem or {}).get("code")) == ("failed", "INTERNAL_ERROR")
    (spent,) = [r for r in logs.named("task.failed") if r.get("reason") == "attempts_spent"]
    assert (spent["databases_changed"], spent["action"]) == (True, RECOURSE)
    service.restorer.redeposit()
    assert not service.restorer.queue.waiting()
    assert not service.restorer.step()
    assert len(logs.named("task.failed")) == 1
    assert service.maintenance.current() == held

    service.provider.failing = 0
    operated(installation, RESTORE_AGAIN)
    service.restorer.redeposit()
    assert service.restorer.step()
    assert service.maintenance.current() is None
    assert service.api.get(LIVENESS).json() == {"status": "ok"}
    again = read_task(installation, answer.json()["task_id"])
    # The problem ``fail_pending`` set when it was abandoned is gone once the task succeeds (#4768).
    assert (again.status, again.problem) == ("succeeded", None)


@pytest.mark.story("US-2940")
@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_maintenance_held_without_its_state_is_given_up_and_kept_for_the_operator(
    installation: Installation, service: Service, logs: Logs
) -> None:
    # #1016: a maintenance whose state is missing is given up at the start of the service, its task
    # failed; its databases may have changed, for all it says: the maintenance is kept, marked
    # abandoned (decision of the author of 2026-11-22), and its entry, taken over, acknowledged.
    task_id = written_task(installation.database, "restore", "running")
    service.maintenance.hold(Restoring(task_id, {}, None, "request-3f6a", 1))
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        connection.execute(text("DELETE FROM platform.restoration"))
    owner.dispose()
    service.restorer.queue.deposit(task_id)
    service.restorer.redeposit()
    held = service.maintenance.current()
    assert held is not None
    assert (held.task_id, held.abandoned, held.stateless) == (task_id, True, False)
    assert read_task(installation, str(task_id)).status == "failed"
    assert service.restorer.step()
    assert not service.restorer.queue.waiting()
    (failed,) = logs.named("task.failed")
    assert (failed["reason"], failed["databases_changed"]) == ("no_state", True)
    assert service.provider.steps == []


@pytest.mark.story("US-2940")
@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_maintenance_given_up_without_its_state_is_given_up_again_when_the_operator_restarts_it(
    installation: Installation, service: Service, logs: Logs
) -> None:
    # #4769: the recourse of the README restarts an abandoned restoration; one held without its
    # state has a payload of nothing, and nothing says what to restore. The service gives it up
    # again, cleanly — its maintenance kept, no attempt run, no step asked of Keycloak.
    task_id = written_task(installation.database, "restore", "running")
    service.maintenance.hold(Restoring(task_id, {}, None, "request-3f6a", 1))
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        connection.execute(text("DELETE FROM platform.restoration"))
    owner.dispose()
    service.restorer.queue.deposit(task_id)
    service.restorer.redeposit()
    held = service.maintenance.current()
    assert held is not None
    assert (held.abandoned, held.payload) == (True, {})
    operated(installation, RESTORE_AGAIN)
    service.restorer.redeposit()
    assert service.restorer.step()
    again = service.maintenance.current()
    assert again is not None
    assert (again.abandoned, again.attempts) == (True, 1)
    assert [record["reason"] for record in logs.named("task.failed")] == ["no_state", "no_payload"]
    assert service.provider.steps == []
    assert service.api.get(LIVENESS).json() == ABANDONED


@pytest.mark.story("US-2940")
@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_abandoned_already_is_left_to_the_operator_who_lifts_the_maintenance(
    installation: Installation, service: Service, logs: Logs
) -> None:
    # #1016: a restoration abandoned — by this service, or by a version that left it so — is left
    # to the operator: nothing takes it up, fails it again nor lifts it; the metrics say it, which
    # the alert reads. The operator lifts the maintenance, as the README says: the probe and the
    # gauge fall back.
    task_id = written_task(installation.database, "restore", "running")
    abandoned = Restoring(task_id, {}, None, "request-3f6a", 3, caches_cleared=True, abandoned=True)
    service.maintenance.hold(abandoned)
    service.restorer.queue.deposit(task_id)
    service.restorer.redeposit()
    assert service.restorer.step()
    assert service.maintenance.current() == abandoned
    assert read_task(installation, str(task_id)).status == "running"
    assert not logs.named("task.failed")
    assert service.provider.steps == []
    assert service.api.get(LIVENESS).json() == ABANDONED
    assert value(collected(service), RESTORATION_ABANDONED) == 1

    operated(installation, LIFT)
    assert service.maintenance.current() is None
    assert service.api.get(LIVENESS).json() == {"status": "ok"}
    assert value(collected(service), RESTORATION_ABANDONED) == 0


@pytest.mark.story("US-2940")
@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_held_beyond_its_deadline_is_given_up_the_installation_kept_as_it_was(
    installation: Installation, service: Service, logs: Logs
) -> None:
    # #1016: « un délai maximal borne une restauration qui n'avance plus ». Held for longer than its
    # deadline, its databases not changed yet, a restoration is given up, at the start of the
    # service or between two attempts: its task fails, what it kept is dropped — a restoration
    # asked later keeps the installation again —, and the maintenance is lifted.
    task_id = written_task(installation.database, "restore", "running")
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        keep_for_restoration(connection, task_id)
    past = utc_now() - DEADLINE - timedelta(minutes=1)
    service.maintenance.hold(Restoring(task_id, {}, None, "request-3f6a", 1, held_at=past))
    service.restorer.redeposit()
    assert service.maintenance.current() is None
    assert read_task(installation, str(task_id)).status == "failed"
    with owner.connect() as connection:
        assert kept_for(connection) is None
    owner.dispose()
    (late,) = logs.named("task.failed")
    assert (late["reason"], late["databases_changed"]) == ("deadline_passed", False)
    assert service.api.get(LIVENESS).json() == {"status": "ok"}
    assert value(collected(service), RESTORATION_ABANDONED) == 0


@pytest.mark.story("US-2940")
@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_given_up_once_its_databases_may_have_changed_leaves_what_it_kept(
    installation: Installation, service: Service
) -> None:
    # The databases may be those of the backup: what the restoration kept stays, which one taken
    # up again takes over, and the maintenance is kept, for the operator (decision of the author of
    # 2026-11-22, #1016).
    task_id = written_task(installation.database, "restore", "running")
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        keep_for_restoration(connection, task_id)
    past = utc_now() - DEADLINE - timedelta(minutes=1)
    held = Restoring(task_id, {}, None, "request-3f6a", 2, caches_cleared=True, held_at=past)
    service.maintenance.hold(held)
    service.restorer.queue.deposit(task_id)
    assert service.restorer.step()
    kept = service.maintenance.current()
    assert kept is not None
    assert kept.abandoned
    assert read_task(installation, str(task_id)).status == "failed"
    with owner.connect() as connection:
        assert kept_for(connection) == task_id
    owner.dispose()


@pytest.mark.story("US-2940")
@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_in_progress_within_its_deadline_is_taken_up_at_the_start_of_the_service(
    service: Service,
) -> None:
    # A restoration that goes on is not given up: at the start of the service, it is deposited
    # again, and the maintenance stays until it ends.
    held = service.maintenance.hold(Restoring(uuid4(), {}, None, "request-3f6a", 1))
    service.restorer.redeposit()
    assert service.restorer.queue.waiting() == {held.task_id}
    assert service.maintenance.current() == held


@pytest.mark.story("US-2940")
@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_restoration_stopped_after_a_replacement_keycloak_restarted_alone_gives_the_realm_back(
    installation: Installation, take: Take, service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    # #1017: the restoration stops after the database of Keycloak is replaced, before its caches
    # are cleared — the migrations fail —, and Keycloak restarts alone: it serves the realm of the
    # backup. The mark is held before the replacement: taken up, the restoration has the realm of
    # the installation applied again first, then ends, and lifts the maintenance.
    restoring = service.restorer.handlers["restore"]
    assert isinstance(restoring, RestoreTask)
    migrate = restoring.migrate
    failed: list[int] = []

    def migrating(engine: Engine) -> None:
        if not failed:
            failed.append(1)
            service.provider.serving_backup = True
            message = "the migrations stopped"
            raise RuntimeError(message)
        migrate(engine)

    monkeypatch.setattr(restoring, "migrate", migrating)
    take()
    backup = taken(installation)
    service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert service.restorer.step()
    held = service.maintenance.current()
    assert held is not None
    assert held.caches_cleared
    assert "clear_caches" not in service.provider.steps
    del service.provider.steps[:]
    assert service.restorer.step()
    assert service.provider.steps[:3] == ["apply_realm", "close_sessions", "keep_for_restoration"]
    assert service.maintenance.current() is None


def test_the_worker_runs_no_task_in_maintenance_and_runs_it_after(
    installation: Installation, queue: TaskQueue, service: Service
) -> None:
    # #953: while a restoration holds the maintenance, the worker runs nothing, and leaves the
    # entry; once it is lifted, it takes the entry over and runs the task.
    runs = Runs()
    worker = Worker(
        installation.database, queue, {"identity_sync": runs}, "worker-test", Timing(0, 0.1)
    )
    queue.prepare()
    task_id = deposit(installation.database, queue)
    service.maintenance.hold(Restoring(uuid4(), {}, None, "request-3f6a", 1))
    assert worker.step()
    assert not worker.run_task(task_id)
    assert runs == []
    service.maintenance.lift()
    assert worker.step()
    assert runs == [task_id]


def test_each_consumer_deposits_again_only_its_own_kind(
    installation: Installation, queue: TaskQueue, service: Service
) -> None:
    # #953: a restoration left queued is deposited again by its service alone, in its stream; in
    # maintenance, the service deposits again the restoration that holds it, which the database
    # may no longer hold, and the worker deposits nothing.
    restoring = written_task(installation.database, "restore", "queued")
    syncing = written_task(installation.database, "identity_sync", "queued")
    worker = Worker(installation.database, queue, {}, "worker-test", Timing(0, 0.1))
    worker.redeposit()
    service.restorer.redeposit()
    assert queue.waiting() == {syncing}
    assert service.restorer.queue.waiting() == {restoring}
    queue.client.delete(queue.stream, service.restorer.queue.stream)
    held = uuid4()
    service.maintenance.hold(Restoring(held, {}, None, "request-3f6a", 1))
    worker.redeposit()
    service.restorer.redeposit()
    assert not queue.client.exists(queue.stream)
    assert service.restorer.queue.waiting() == {held}


def test_a_restoration_waits_for_the_run_of_a_task_the_worker_started_before(
    installation: Installation,
) -> None:
    # The worker runs nothing once it reads the maintenance, but a task it started before goes on:
    # the restoration waits for the lock of its run before it keeps anything.
    running = written_task(installation.database, "identity_sync", "running")
    owner = create_database_engine(installation.owner["waterfall"])
    released: list[float] = []

    def run_for_a_while() -> None:
        with held_run(installation.database, running):
            started.set()
            time.sleep(0.5)
            released.append(time.monotonic())

    started = threading.Event()
    worker = threading.Thread(target=run_for_a_while)
    worker.start()
    started.wait()
    await_runs(owner, uuid4(), timedelta(minutes=1))
    waited = time.monotonic()
    worker.join()
    owner.dispose()
    assert released
    assert waited >= released[0]


def test_the_realm_applied_again_is_asked_in_a_folder_and_its_answer_read(tmp_path: Path) -> None:
    # #955: a request written whole, then renamed; the answer of keycloak-realm read and removed;
    # a failure, or no answer in time, fails the restoration.
    def answer(outcome: str) -> None:
        while not (tmp_path / "asked.request").exists():
            time.sleep(0.01)
        (tmp_path / "asked.request").unlink()
        (tmp_path / f"asked.{outcome}").write_text("")

    (tmp_path / "asked.failed").write_text("")
    requests = RealmRequests(tmp_path, patience=5, pause=0.01)
    answering = threading.Thread(target=answer, args=("done",))
    answering.start()
    requests.apply("asked")
    answering.join()
    assert not list(tmp_path.iterdir())
    answering = threading.Thread(target=answer, args=("failed",))
    answering.start()
    with pytest.raises(RealmNotAppliedError):
        requests.apply("asked")
    answering.join()
    ticks = iter([0.0, 0.0, 10.0])
    late = RealmRequests(tmp_path, patience=5, clock=lambda: next(ticks), sleep=lambda _: None)
    with pytest.raises(RealmNotAppliedError, match="did not answer"):
        late.apply("never")


@pytest.mark.requirement("WF-ARC-0080-A")
def test_an_answer_an_earlier_request_left_in_the_pod_is_not_the_answer_of_this_one(
    tmp_path: Path,
) -> None:
    # The folder is the emptyDir of the pod, which passes from one request to the next: a ``.done``
    # of an earlier request, left there, must not end this one, nor a ``.failed`` fail it.
    (tmp_path / "again.done").write_text("")
    (tmp_path / "again.failed").write_text("")
    ticks = iter([0.0, 0.0, 10.0])
    requests = RealmRequests(tmp_path, patience=5, clock=lambda: next(ticks), sleep=lambda _: None)
    with pytest.raises(RealmNotAppliedError, match="did not answer"):
        requests.apply("again")
    assert not (tmp_path / "again.done").exists()
    assert not (tmp_path / "again.failed").exists()
    assert (tmp_path / "again.request").exists()


@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_worker_whose_redis_is_out_of_reach_reads_the_maintenance_in_the_database(
    installation: Installation, service: Service
) -> None:
    # #956: the maintenance read once the lock of a run is taken is the database's, which a Redis
    # out of reach does not hide: the task is left while it is held, and runs once it is lifted.
    runs = Runs()
    unreached, _ = nowhere()
    task_id = written_task(installation.database, "identity_sync", "queued")
    worker = Worker(installation.database, unreached, {"identity_sync": runs}, "worker-test")
    service.maintenance.hold(Restoring(uuid4(), {}, None, "request-3f6a", 1))
    try:
        assert not worker.run_task(task_id)
        service.maintenance.lift()
        assert worker.run_task(task_id)
    finally:
        unreached.close()
    assert runs == [task_id]
