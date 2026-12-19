# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The purge of what expired: imports, deposits, exports, history.

Laid by US-1380/L1, the socle of EP-06; US-1420/L2 writes its tests here ("Les tests du back").
The purge is tried on the database and the object storage of the tests, with the imports opened
and analysed through the service, at an instant named: the clock of the purge is an argument, so
that a day goes by without waiting for it. The verb of the worker, its lock and its settings are in
``test_worker_main.py``.
"""

import importlib
import threading
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from costs_support import load_import
from fastapi.testclient import TestClient
from imports_trial import (
    TrialFormat,
    analysed,
    apply,
    deposited,
    import_worker,
    opened,
    path,
    read,
    refusal,
    stand_in,
    stored,
)
from projects_support import Scene
from projects_support import scene as make_scene
from sqlalchemy import insert, select, text, update
from support import ContractClient, wait_for_a_lock

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.costs.tables import CostImport
from waterfall.core.exchanges.interface import (
    Purged,
    head_to_read,
    purge,
    remove_purged,
    stored_before,
)
from waterfall.core.exchanges.tables import ImportReport
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.identifiers import new_id
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.storage import Bucket, MissingObjectError
from waterfall.platform.tasks import BackgroundTask
from waterfall.platform.uploads import (
    LIFETIME,
    SMALLEST_PART,
    Cut,
    FileUpload,
    Opened,
    object_key_of,
    record_upload,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.worker.runner import Worker

# A day and an hour on: every deposit, every report and every export of the tests is past its term.
LATER = timedelta(hours=25)


@pytest.fixture
def services_on_storage(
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
def api(contract: OpenAPI, services_on_storage: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    app = create_app(services_on_storage)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform whose reference is complete, its sessions, and a project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def trial(monkeypatch: pytest.MonkeyPatch) -> TrialFormat:
    """Make the format of the remaining to commit act as the format of the tests, for the test."""
    return stand_in(monkeypatch, "remaining", TrialFormat())


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the imports and the markings."""
    return import_worker(database, queue, backups_bucket)


def purged_at(
    database: Database, bucket: Bucket, moment: datetime, *, removing: Bucket | None = None
) -> Purged:
    """Run the purge as the verb of the worker does at ``moment``, the storage listed first.

    The listing leaves out what a row names, read in a transaction of its own, as the worker does.
    The storage loses what it gave through ``removing`` when it is named: another door on it.
    """
    with database.transaction() as session:
        swept = stored_before(bucket, moment, session)
    with database.transaction() as session:
        gone = purge(session, moment, swept)
    remove_purged(removing or bucket, gone)
    return gone


def export_task(
    database: Database, key: str | None, finished: datetime, *, consumed: bool = False
) -> UUID:
    """Record a task ``export`` that succeeded at ``finished``, its file under ``key``."""
    task_id = new_id()
    result: dict[str, Any] | None = None
    if key is not None:
        result = {"object_key": key, "filename": "planning.xml", "media_type": "application/xml"}
        result |= {"consumed": True} if consumed else {}
    with database.transaction() as session:
        session.execute(
            insert(BackgroundTask).values(
                id=task_id,
                kind="export",
                status="succeeded",
                progress=100,
                payload={},
                result=result,
                requested_by=None,
                correlation_id="test-purge",
                attempts=1,
                submitted_at=finished,
                started_at=finished,
                finished_at=finished,
            )
        )
    return task_id


def result_of(database: Database, task_id: UUID) -> dict[str, Any] | None:
    """Read the result a task keeps."""
    with database.transaction() as session:
        return session.get_one(BackgroundTask, task_id).result


def deposit_row_exists(database: Database, key: str) -> bool:
    """Tell whether a deposit of the object under ``key`` is recorded."""
    with database.transaction() as session:
        return session.scalar(select(FileUpload.id).where(FileUpload.object_key == key)) is not None


def listed(api: ContractClient, stage: Scene) -> dict[str, Any]:
    """Read the list of the imports of the project as its manager does."""
    response = api.get(path(stage), headers=stage.manager.headers)
    assert response.status_code == 200, response.text
    return response.json()


def abandon(api: ContractClient, stage: Scene, import_id: str) -> Any:
    """Abandon an import as its manager does; give the answer."""
    return api.delete(path(stage, import_id), headers=stage.manager.headers)


def unknown_after_the_purge(api: ContractClient, stage: Scene, import_id: str) -> None:
    """Check that the three operations on an import answer 404, and the list says nothing of it."""
    headers = stage.manager.headers
    assert api.get(path(stage, import_id), headers=headers).status_code == 404
    assert apply(api, stage, import_id).status_code == 404
    assert abandon(api, stage, import_id).status_code == 404
    found = listed(api, stage)
    assert import_id not in [each["import_id"] for each in found["items"]]


@pytest.mark.requirement("WF-ARC-0100-A")
@pytest.mark.usefixtures("trial")
def test_an_expired_report_is_read_expired_until_the_purge_that_deletes_it_and_its_file(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    database: Database,
    backups_bucket: Bucket,
) -> None:
    # « Un compte rendu expiré ne peut plus être appliqué, et son fichier n'est plus sur le
    # stockage objet. » : the report is read expired at once, applied no more, abandoned with a 204
    # as before; the purge deletes its row, its report with it, and its file in the pass that finds
    # it expired, and the import is unknown (404) to the three operations, absent from the list.
    import_id = analysed(api, stage, worker)["import_id"]
    key = stored(database, import_id).object_key
    assert backups_bucket.size(key) is not None
    with database.transaction() as session:
        session.execute(
            update(ImportReport)
            .where(ImportReport.id == UUID(import_id))
            .values(expires_at=utc_now() - timedelta(minutes=1))
        )
    assert read(api, stage, import_id)["status"] == "expired"
    assert refusal(apply(api, stage, import_id))[:2] == (409, "STATE_FORBIDS_OPERATION")
    assert listed(api, stage)["meta"]["total"] == 1
    assert abandon(api, stage, import_id).status_code == 204
    # The state ``expired`` is read, never written: the row stays ``analysed`` until the purge.
    assert stored(database, import_id).status == "analysed"
    gone = purged_at(database, backups_bucket, utc_now())
    assert key in gone.objects
    with database.transaction() as session:
        assert session.get(ImportReport, UUID(import_id)) is None
    assert backups_bucket.size(key) is None
    unknown_after_the_purge(api, stage, import_id)
    assert listed(api, stage)["meta"]["total"] == 0


@pytest.mark.requirement("WF-ARC-0100-A")
@pytest.mark.usefixtures("trial")
def test_an_abandoned_import_stays_abandoned_until_the_purge_deletes_its_row(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    database: Database,
    backups_bucket: Bucket,
) -> None:
    # « Après l'abandon […], cet import ne peut plus être appliqué, et son fichier n'est plus sur le
    # stockage objet » : the abandon writes ``abandoned`` and deletes the file; abandoning again
    # answers 204 (#1789) until the next pass of the purge, which deletes the row; then 404.
    import_id = analysed(api, stage, worker)["import_id"]
    key = stored(database, import_id).object_key
    assert abandon(api, stage, import_id).status_code == 204
    assert backups_bucket.size(key) is None
    assert read(api, stage, import_id)["status"] == "abandoned"
    assert abandon(api, stage, import_id).status_code == 204
    purged_at(database, backups_bucket, utc_now())
    with database.transaction() as session:
        assert session.get(ImportReport, UUID(import_id)) is None
    unknown_after_the_purge(api, stage, import_id)


@pytest.mark.requirement("WF-DAT-0080-A")
@pytest.mark.requirement("WF-ARC-0100-A")
@pytest.mark.usefixtures("trial")
def test_the_purge_deletes_a_row_an_earlier_version_wrote_expired(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    database: Database,
    backups_bucket: Bucket,
) -> None:
    # No migration: a base purged by an earlier version keeps rows written ``expired``, which the
    # first pass deletes, its file given, the import then unknown (404) to the three operations.
    import_id = analysed(api, stage, worker)["import_id"]
    key = stored(database, import_id).object_key
    with database.transaction() as session:
        session.execute(
            update(ImportReport)
            .where(ImportReport.id == UUID(import_id))
            .values(status="expired", expires_at=utc_now() - timedelta(days=3))
        )
    gone = purged_at(database, backups_bucket, utc_now())
    assert key in gone.objects
    with database.transaction() as session:
        assert session.get(ImportReport, UUID(import_id)) is None
    assert backups_bucket.size(key) is None
    unknown_after_the_purge(api, stage, import_id)


@pytest.mark.requirement("WF-DAT-0080-A")
@pytest.mark.usefixtures("trial")
def test_the_purge_keeps_the_imports_applied_failed_and_refused_even_past_their_term(
    api: ContractClient,
    stage: Scene,
    database: Database,
    backups_bucket: Bucket,
) -> None:
    # « un compte rendu d'import […] expirés » go; an import applied, failed or refused stays, the
    # journal of the imports names it, and a line of costs may (#4425): the three survive a purge
    # a day and an hour on, each at its state, and are still listed.
    kept = {status: opened(api, stage)["import_id"] for status in ("applied", "failed", "refused")}
    term = utc_now() - timedelta(days=2)
    with database.transaction() as session:
        for status, import_id in kept.items():
            session.execute(
                update(ImportReport)
                .where(ImportReport.id == UUID(import_id))
                .values(status=status, expires_at=term if status == "applied" else None)
            )
    purged_at(database, backups_bucket, utc_now() + LATER)
    for status, import_id in kept.items():
        assert stored(database, import_id).status == status
        assert read(api, stage, import_id)["status"] == status
    assert listed(api, stage)["meta"]["total"] == 3


@pytest.mark.requirement("WF-DAT-0080-A")
def test_the_purge_keeps_an_applied_import_a_cost_import_names(
    stage: Scene, database: Database, backups_bucket: Bucket
) -> None:
    # The journal of the costs names the import that applied it, its key restricting the deletion:
    # an import applied is never a row the purge deletes, past its term or not.
    project_id = UUID(stage.project["project_id"])
    cost_import = load_import(stage, project_id, [])
    with database.transaction() as session:
        report_id = session.scalars(
            select(CostImport.import_report_id).where(CostImport.id == cost_import)
        ).one()
    purged_at(database, backups_bucket, utc_now() + LATER)
    assert stored(database, str(report_id)).status == "applied"
    with database.transaction() as session:
        assert session.get(CostImport, cost_import) is not None


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.usefixtures("trial")
def test_the_purge_leaves_a_report_that_is_not_expired_and_its_file(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    database: Database,
    backups_bucket: Bucket,
) -> None:
    # The term of a report is a day after its analysis: before it, nothing is passed or deleted.
    import_id = analysed(api, stage, worker)["import_id"]
    key = stored(database, import_id).object_key
    purged_at(database, backups_bucket, utc_now() + timedelta(hours=1))
    assert stored(database, import_id).status == "analysed"
    assert backups_bucket.size(key) is not None


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.usefixtures("trial")
def test_the_purge_ends_an_import_whose_task_failed_without_a_trace_and_deletes_its_file(
    api: ContractClient,
    stage: Scene,
    database: Database,
    backups_bucket: Bucket,
) -> None:
    # « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration » : an import
    # read ``failed`` — its attempts spent by a worker stopped each time — and never abandoned
    # keeps its file until the purge (#2479); an import abandoned goes with its row (US-3250).
    failing = opened(api, stage)["import_id"]
    abandoned = opened(api, stage)["import_id"]
    running = opened(api, stage)["import_id"]
    keys = {each: stored(database, each).object_key for each in (failing, abandoned, running)}
    with database.transaction() as session:
        session.execute(
            update(BackgroundTask)
            .where(BackgroundTask.id == stored(database, failing).task_id)
            .values(
                status="failed",
                problem={"code": "TASK_ABANDONED", "status": 500, "correlation_id": "purge-1"},
                finished_at=utc_now(),
            )
        )
        session.execute(
            update(ImportReport)
            .where(ImportReport.id == UUID(abandoned))
            .values(status="abandoned", expires_at=utc_now())
        )
    purged_at(database, backups_bucket, utc_now())
    ended = stored(database, failing)
    assert (ended.status, ended.expires_at) == ("failed", None)
    assert backups_bucket.size(keys[failing]) is None
    with database.transaction() as session:
        assert session.get(ImportReport, UUID(abandoned)) is None
    assert stored(database, running).status == "analysing"
    assert backups_bucket.size(keys[running]) is not None


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.usefixtures("trial")
def test_the_purge_deletes_the_deposit_expired_and_its_object_but_spares_what_an_import_keeps(
    api: ContractClient,
    stage: Scene,
    database: Database,
    backups_bucket: Bucket,
) -> None:
    # « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration » : the row
    # and the object of a deposit past its term go; the object of a deposit an import has taken up
    # is the import's while it keeps it (#2479), and goes with the import's end.
    import_id = opened(api, stage)["import_id"]
    taken = stored(database, import_id)
    idle = object_key_of(uuid4())
    with database.transaction() as session:
        record_upload(
            session,
            UUID(idle.removeprefix("uploads/")),
            Opened(
                "import",
                "oublie.wft",
                3,
                Cut(SMALLEST_PART, 1),
                idle,
                "unused",
                stage.manager.user_id,
            ),
            utc_now() - LIFETIME,
        )
    backups_bucket.put(idle, b"WF")
    purged_at(database, backups_bucket, utc_now() + LATER)
    assert not deposit_row_exists(database, idle)
    assert not deposit_row_exists(database, taken.object_key)
    assert backups_bucket.size(idle) is None
    assert backups_bucket.size(taken.object_key) is not None
    with database.transaction() as session:
        session.execute(
            update(ImportReport)
            .where(ImportReport.id == taken.id)
            .values(status="abandoned", expires_at=utc_now())
        )
    purged_at(database, backups_bucket, utc_now() + LATER)
    # The import over, nothing keeps the object: the sweep of its prefix deletes it.
    assert backups_bucket.size(taken.object_key) is None


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_purge_aborts_the_deposit_by_parts_left_unfinished(
    stage: Scene, database: Database, backups_bucket: Bucket
) -> None:
    # The deposits of EP-03, by parts, left unfinished: the parts received are freed.
    key = object_key_of(uuid4())
    deposit = backups_bucket.open_parts(key)
    backups_bucket.put_part(key, deposit, 1, b"x" * SMALLEST_PART)
    assert backups_bucket.parts(key, deposit)
    with database.transaction() as session:
        record_upload(
            session,
            UUID(key.removeprefix("uploads/")),
            Opened(
                "external_backup",
                "sauvegarde.tar",
                SMALLEST_PART,
                Cut(SMALLEST_PART, 1),
                key,
                deposit,
                stage.manager.user_id,
            ),
            utc_now() - LIFETIME,
        )
    gone = purged_at(database, backups_bucket, utc_now() + LATER)
    assert (key, deposit) in gone.deposits
    assert not deposit_row_exists(database, key)
    with pytest.raises(MissingObjectError):
        backups_bucket.parts(key, deposit)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_purge_sweeps_the_old_objects_of_uploads_that_no_row_names(
    stage: Scene, database: Database, backups_bucket: Bucket
) -> None:
    # An object written before its row, the process stopped between the two (#2479): past the life
    # of a deposit it is deleted; younger, it may be about to have its row, and is spared. One
    # listed as more than a day old cannot gain its row between the listing and the transaction:
    # the object is written under an identifier that is new, and the row follows within the
    # request. One a deposit names stays with its row.
    orphan = object_key_of(uuid4())
    named = object_key_of(uuid4())
    backups_bucket.put(orphan, b"orphan")
    backups_bucket.put(named, b"named")
    with database.transaction() as session:
        record_upload(
            session,
            UUID(named.removeprefix("uploads/")),
            Opened(
                "import",
                "nomme.wft",
                5,
                Cut(SMALLEST_PART, 1),
                named,
                "open",
                stage.manager.user_id,
            ),
            utc_now() + timedelta(hours=48),
        )
    purged_at(database, backups_bucket, utc_now())
    assert backups_bucket.size(orphan) is not None
    purged_at(database, backups_bucket, utc_now() + LATER)
    assert backups_bucket.size(orphan) is None
    assert backups_bucket.size(named) is not None


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_purge_marks_consumed_the_exports_of_more_than_a_day_and_deletes_their_file(
    database: Database, backups_bucket: Bucket
) -> None:
    # « Un export jamais téléchargé disparaît au terme de vingt-quatre heures. » : its file goes and
    # its result is marked consumed, so that the link is dead (404); a younger one, or one already
    # downloaded, is left as it is.
    now = utc_now()
    keys = {each: f"exports/{uuid4()}.xml" for each in ("old", "young", "downloaded")}
    for key in keys.values():
        backups_bucket.put(key, b"<Project/>")
    old = export_task(database, keys["old"], now - timedelta(hours=25))
    young = export_task(database, keys["young"], now - timedelta(hours=23))
    downloaded = export_task(database, keys["downloaded"], now - timedelta(hours=30), consumed=True)
    gone = purged_at(database, backups_bucket, now)
    assert keys["old"] in gone.objects
    assert backups_bucket.size(keys["old"]) is None
    old_result = result_of(database, old)
    assert old_result is not None
    assert old_result["consumed"] is True
    assert old_result["object_key"] == keys["old"]
    young_result = result_of(database, young)
    assert young_result is not None
    assert "consumed" not in young_result
    assert backups_bucket.size(keys["young"]) is not None
    assert result_of(database, downloaded) == {
        "object_key": keys["downloaded"],
        "filename": "planning.xml",
        "media_type": "application/xml",
        "consumed": True,
    }


@pytest.mark.story("US-3250")
def test_the_purge_neither_reads_nor_locks_an_export_already_consumed(
    database: Database, backups_bucket: Bucket
) -> None:
    # An export whose result is consumed is not a row of the pass: another transaction holding its
    # row does not make the purge wait, where one holding an export to mark would.
    now = utc_now()
    key = f"exports/{uuid4()}.xml"
    backups_bucket.put(key, b"<Project/>")
    consumed = export_task(database, key, now - timedelta(hours=30), consumed=True)
    with database.transaction() as holder:
        holder.scalars(
            select(BackgroundTask).where(BackgroundTask.id == consumed).with_for_update()
        ).all()
        with database.transaction() as session:
            session.execute(text("SET LOCAL lock_timeout = '1s'"))
            gone = purge(session, now)
    assert gone.objects == ()
    assert backups_bucket.size(key) is not None


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_purge_sweeps_the_old_objects_of_exports_that_no_task_names(
    database: Database, backups_bucket: Bucket
) -> None:
    # The object of an export the worker deposited, its transaction then failed (#2484): no task
    # names it, and it goes after a day. One a task whose result is not consumed names stays.
    now = utc_now()
    orphan = f"exports/{uuid4()}.xml"
    named = f"exports/{uuid4()}.xml"
    backups_bucket.put(orphan, b"<Project/>")
    backups_bucket.put(named, b"<Project/>")
    export_task(database, named, now + timedelta(hours=48))
    purged_at(database, backups_bucket, now)
    assert backups_bucket.size(orphan) is not None
    purged_at(database, backups_bucket, now + LATER)
    assert backups_bucket.size(orphan) is None
    assert backups_bucket.size(named) is not None


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_storage_out_of_reach_leaves_the_deletion_to_the_next_pass_and_ends_nothing(
    database: Database, backups_bucket: Bucket
) -> None:
    # The rows are purged and validated; the objects the storage could not lose are found again by
    # the sweep of their prefix once it answers.
    key = f"exports/{uuid4()}.xml"
    backups_bucket.put(key, b"<Project/>")
    task = export_task(database, key, utc_now() - timedelta(hours=25))
    out_of_reach = Bucket.connect("none", "http://127.0.0.1:9", "us-east-1", "key", "secret")
    purged_at(database, backups_bucket, utc_now(), removing=out_of_reach)
    assert backups_bucket.size(key) is not None
    result = result_of(database, task)
    assert result is not None
    assert result["consumed"] is True
    purged_at(database, backups_bucket, utc_now() + LATER)
    assert backups_bucket.size(key) is None


@pytest.mark.requirement("WF-DAT-0120-A")
def test_nothing_to_purge_gives_nothing_to_the_storage(database: Database) -> None:
    # Nothing expired, nothing is deleted: the purge never asks the storage for more than the rows
    # and the old objects it was given.
    with database.transaction() as session:
        assert purge(session, utc_now()) == Purged()


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_deposit_in_parts_whose_abort_failed_is_aborted_by_the_next_pass(
    stage: Scene, database: Database, backups_bucket: Bucket
) -> None:
    # « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration. » : the
    # storage out of reach at the abort, the row of the deposit is gone and the parts remain; an
    # unfinished deposit in parts is no object of the listing, so the next pass finds it by the
    # list of the deposits open, which no row names.
    key = object_key_of(uuid4())
    deposit = backups_bucket.open_parts(key)
    backups_bucket.put_part(key, deposit, 1, b"x" * SMALLEST_PART)
    with database.transaction() as session:
        record_upload(
            session,
            UUID(key.removeprefix("uploads/")),
            Opened(
                "external_backup",
                "sauvegarde.tar",
                SMALLEST_PART,
                Cut(SMALLEST_PART, 1),
                key,
                deposit,
                stage.manager.user_id,
            ),
            utc_now() - LIFETIME,
        )
    out_of_reach = Bucket.connect("none", "http://127.0.0.1:9", "us-east-1", "key", "secret")
    purged_at(database, backups_bucket, utc_now() + LATER, removing=out_of_reach)
    assert not deposit_row_exists(database, key)
    assert backups_bucket.parts(key, deposit)
    purged_at(database, backups_bucket, utc_now() + LATER)
    with pytest.raises(MissingObjectError):
        backups_bucket.parts(key, deposit)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_purge_spares_a_deposit_in_parts_a_row_names_and_one_younger_than_a_day(
    stage: Scene, database: Database, backups_bucket: Bucket
) -> None:
    # The sweep of the deposits open frees what no row names and is past the term of a deposit: the
    # deposit a row still names, and the one opened a minute ago, keep their parts.
    named_key = object_key_of(uuid4())
    named = backups_bucket.open_parts(named_key)
    backups_bucket.put_part(named_key, named, 1, b"x" * SMALLEST_PART)
    with database.transaction() as session:
        record_upload(
            session,
            UUID(named_key.removeprefix("uploads/")),
            Opened(
                "external_backup",
                "sauvegarde.tar",
                SMALLEST_PART,
                Cut(SMALLEST_PART, 1),
                named_key,
                named,
                stage.manager.user_id,
            ),
            utc_now() + timedelta(hours=48),
        )
    young_key = object_key_of(uuid4())
    young = backups_bucket.open_parts(young_key)
    backups_bucket.put_part(young_key, young, 1, b"x" * SMALLEST_PART)
    purged_at(database, backups_bucket, utc_now())
    assert backups_bucket.parts(young_key, young)
    purged_at(database, backups_bucket, utc_now() + LATER)
    assert backups_bucket.parts(named_key, named)
    with pytest.raises(MissingObjectError):
        backups_bucket.parts(young_key, young)
    backups_bucket.abort_parts(named_key, named)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_sweep_lists_no_more_than_its_limit_and_leaves_the_rest_to_the_next_pass(
    backups_bucket: Bucket,
) -> None:
    prefix = f"exports/{uuid4()}/"
    keys = {f"{prefix}{each}.xml" for each in range(3)}
    for key in keys:
        backups_bucket.put(key, b"<Project/>")
    later = utc_now() + LATER
    listed = backups_bucket.keys_before(prefix, later, 2)
    assert len(listed) == 2
    assert set(backups_bucket.keys_before(prefix, later)) == keys
    for key in keys:
        backups_bucket.remove(key)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_sweep_lists_no_more_deposits_in_parts_than_its_limit(backups_bucket: Bucket) -> None:
    # « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration. » : the
    # deposits in parts are listed under the same bound as the objects, the rest left to the next
    # pass, which lists them (#2533).
    prefix = f"uploads/{uuid4()}/"
    opened = {(key, backups_bucket.open_parts(key)) for key in (f"{prefix}a", f"{prefix}b")}
    later = utc_now() + LATER
    [listed] = backups_bucket.deposits_before(prefix, later, 1)
    assert listed in opened
    assert set(backups_bucket.deposits_before(prefix, later)) == opened
    for key, deposit in opened:
        backups_bucket.abort_parts(key, deposit)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_sweep_goes_past_the_keys_a_row_names_to_reach_its_limit(
    backups_bucket: Bucket,
) -> None:
    # « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration. » : old
    # objects a row still names — an import keeps its file past a day —, first in the order of the
    # keys and as many as the limit, do not hide the stray beyond them (#2533); nor do deposits in
    # parts a row names.
    prefix = f"uploads/{uuid4()}/"
    named, stray = [f"{prefix}a", f"{prefix}b"], f"{prefix}c"
    for key in [*named, stray]:
        backups_bucket.put(key, b"WF")
    later = utc_now() + LATER

    def kept(keys: Sequence[str]) -> set[str]:
        return {key for key in keys if key in named}

    assert backups_bucket.keys_before(prefix, later, 2) == named
    assert backups_bucket.keys_before(prefix, later, 1, kept) == [stray]
    opened = [(key, backups_bucket.open_parts(key)) for key in [*named, stray]]

    def kept_parts(parts: Sequence[tuple[str, str]]) -> set[tuple[str, str]]:
        return {each for each in parts if each[0] in named}

    assert backups_bucket.deposits_before(prefix, later, 1, kept_parts) == [opened[-1]]
    for key, deposit in opened:
        backups_bucket.abort_parts(key, deposit)
    for key in [*named, stray]:
        backups_bucket.remove(key)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_listing_of_the_purge_leaves_out_the_old_objects_a_row_names(
    stage: Scene, database: Database, backups_bucket: Bucket
) -> None:
    # « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration. » : listed
    # with a session, as the worker lists, an old object a deposit names is not among the
    # candidates, and spends nothing of the bound; the stray is (#2533).
    stray, named = object_key_of(uuid4()), object_key_of(uuid4())
    for key in (stray, named):
        backups_bucket.put(key, b"WF")
    with database.transaction() as session:
        record_upload(
            session,
            UUID(named.removeprefix("uploads/")),
            Opened(
                "import",
                "nomme.wft",
                2,
                Cut(SMALLEST_PART, 1),
                named,
                "open",
                stage.manager.user_id,
            ),
            utc_now() + timedelta(hours=48),
        )
    later = utc_now() + LATER
    assert {stray, named} <= set(stored_before(backups_bucket, later).uploads)
    with database.transaction() as session:
        listed = stored_before(backups_bucket, later, session).uploads
    assert stray in listed
    assert named not in listed
    backups_bucket.remove(stray)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_orphan_behind_more_named_objects_than_the_limit_is_listed_and_swept(
    stage: Scene,
    database: Database,
    backups_bucket: Bucket,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration. » : with
    # the limit at 2, three old objects a deposit names come first in the order of the keys and
    # would spend it; the orphan behind them is listed all the same, and the purge deletes it
    # (#2533).
    monkeypatch.setattr(importlib.import_module(stored_before.__module__), "SWEEP_LIMIT", 2)
    named = [object_key_of(UUID(int=each)) for each in (1, 2, 3)]
    orphan = object_key_of(UUID(int=4))
    for key in [*named, orphan]:
        backups_bucket.put(key, b"WF")
    with database.transaction() as session:
        for key in named:
            record_upload(
                session,
                UUID(key.removeprefix("uploads/")),
                Opened(
                    "import",
                    "nomme.wft",
                    2,
                    Cut(SMALLEST_PART, 1),
                    key,
                    "open",
                    stage.manager.user_id,
                ),
                utc_now() + timedelta(hours=48),
            )
    later = utc_now() + LATER
    with database.transaction() as session:
        listed = stored_before(backups_bucket, later, session).uploads
    # The bucket is shared: objects of other tests may be listed beside the orphan.
    assert orphan in listed
    assert not set(named) & set(listed)
    purged = purged_at(database, backups_bucket, later)
    assert orphan in purged.objects
    assert backups_bucket.size(orphan) is None
    for key in named:
        assert backups_bucket.size(key) is not None
        backups_bucket.remove(key)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_an_import_opened_on_a_deposit_at_its_term_waits_for_the_purge_that_deletes_it(
    api: ContractClient, stage: Scene, database: Database, backups_bucket: Bucket
) -> None:
    # « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration. » : the
    # opening reads the deposit under a lock, and the purge deletes it by a statement that locks
    # its row: the opening cannot take, an instant before its term, a deposit whose object the
    # purge is about to delete — it waits for the purge, and finds no deposit.
    upload_id = UUID(deposited(api, stage.manager, b"WF"))
    reading = Act(stage.manager.user_id, utc_now())
    outcome: list[object] = []
    failures: list[BaseException] = []

    def open_import() -> None:
        try:
            with database.transaction() as session:
                outcome.append(head_to_read(session, upload_id, "remaining", reading))
        except BaseException as error:
            failures.append(error)
            raise

    swept = stored_before(backups_bucket, utc_now() + LATER)
    with database.transaction() as session:
        gone = purge(session, utc_now() + LATER, swept)
        opening = threading.Thread(target=open_import)
        opening.start()
        # The opening waits for the lock of the purge, seen waiting by the database, not by a
        # thread still alive that may not have asked yet (#2533).
        wait_for_a_lock(database)
        assert opening.is_alive()
    opening.join(timeout=30)
    if failures:
        raise failures[0]
    assert outcome == [None]
    remove_purged(backups_bucket, gone)
