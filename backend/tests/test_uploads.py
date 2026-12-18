# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The deposit by parts of a backup copied out of a platform, and its restoration (#350).

The deposits are made through the API of an installation of the tests (``installations``), on the
object storage of the tests; a backup taken on one installation, copied out, deposited on another
and restored there by the service of the restoration makes it a copy of the first.

And the bounds of a deposit for an import (``uploadFile``, US-3240, #4423): twenty pending deposits
by account at most, a name without NUL and of 255 characters at most, nothing written for a refusal.
The permission it asks is tried with the imports (``test_imports.py``).
"""

import hashlib
import io
import json
import tarfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Thread
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from access_rows import account, role
from fastapi.testclient import TestClient
from imports_trial import (
    ROWS,
    STATE,
    UPLOADS,
    TrialFormat,
    open_import,
    refusal,
    stand_in,
    trial_file,
    upload,
)
from imports_trial import deposited as deposited_whole
from installations import (
    Installation,
    Provider,
    Take,
    installed,
    restorer_headers,
    written_task,
)
from projects_support import Person, Scene
from projects_support import scene as make_scene
from realm import KEY, TestRealm
from sqlalchemy import func, insert, select, update
from support import ContractClient, bearer

from waterfall import __version__
from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.tables import AccessRole
from waterfall.core.backups.interface import MANIFEST, archive_taken_at
from waterfall.core.backups.tables import Backup
from waterfall.core.exchanges.interface import purge, remove_purged
from waterfall.core.users.tables import UserAccount
from waterfall.migrations.runner import upgrade
from waterfall.platform.audit import AuditEntry
from waterfall.platform.database import Database, create_database_engine, utc_now
from waterfall.platform.installation import THE_ROW
from waterfall.platform.installation import Installation as InstallationRow
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.locks import RESTORE_LOCK
from waterfall.platform.maintenance import Maintenance
from waterfall.platform.queue import RESTORES as RESTORES_SUFFIX
from waterfall.platform.queue import TaskQueue
from waterfall.platform.storage import Bucket, unavailable
from waterfall.platform.tasks import BackgroundTask
from waterfall.platform.uploads import (
    LARGEST_PART,
    MOST_PARTS,
    MOST_PENDING,
    SMALLEST_PART,
    FileUpload,
    cut,
)
from waterfall.restore.runner import Restorer
from waterfall.restore.task import RestoreTask
from waterfall.worker.runner import Timing

if TYPE_CHECKING:
    from collections.abc import Iterator

    from httpx2 import Response
    from openapi_core import OpenAPI
    from sqlalchemy import Engine

    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

DEPOSITS = "/api/v1/chunked-uploads"
RESTORES = "/api/v1/restores"
GIBIBYTE = 1024**3
TAKEN_AT = datetime(2026, 6, 2, 1, tzinfo=UTC)


def settled(installation: Installation, language: str = "fr", bound: int = 20 * GIBIBYTE) -> None:
    """Write the row of the installation, as its bootstrap does, as the owner of the tables."""
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        connection.execute(
            insert(InstallationRow).values(
                id=THE_ROW,
                default_language=language,
                time_zone="UTC",
                avatar_max_bytes=2 * 1024**2,
                external_backup_max_bytes=bound,
                installed_at=utc_now(),
            )
        )
    owner.dispose()


def iso(at: datetime) -> str:
    """Write an instant as the API does."""
    return at.isoformat().replace("+00:00", "Z")


def recorded(installation: Installation, purpose: str, taken_at: datetime | None = None) -> UUID:
    """Write a deposit completed, as its owner, by the oldest account; give its identifier."""
    with installation.database.transaction() as session:
        held_by = session.scalars(
            select(UserAccount.id).order_by(UserAccount.created_at, UserAccount.id)
        ).first()
    upload_id = uuid4()
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        connection.execute(
            insert(FileUpload).values(
                id=upload_id,
                purpose=purpose,
                filename="planning.xml",
                size_bytes=1,
                part_size_bytes=SMALLEST_PART,
                part_count=1,
                object_key=f"uploads/{upload_id}",
                backup_taken_at=taken_at,
                uploaded_by=held_by,
                created_at=utc_now(),
                expires_at=utc_now() + timedelta(hours=1),
                completed_at=utc_now(),
            )
        )
    owner.dispose()
    return upload_id


def manifest_of(taken_at: str, **more: object) -> dict[str, object]:
    """Write the manifest of a backup of this version taken at ``taken_at``, saying ``more``."""
    return {"application_version": __version__, "taken_at": taken_at, "databases": [], **more}


def backup_archive(manifest: dict[str, object], *, first: bool = True) -> bytes:
    """Write an archive whose manifest says ``manifest``: its first member, or its second."""
    members = [(MANIFEST, json.dumps(manifest).encode()), ("waterfall.dump", b"not a dump")]
    written = io.BytesIO()
    with tarfile.open(fileobj=written, mode="w") as tar:
        for name, content in members if first else reversed(members):
            member = tarfile.TarInfo(name)
            member.size = len(content)
            tar.addfile(member, io.BytesIO(content))
    return written.getvalue()


def redated(archive: bytes, taken_at: str) -> bytes:
    """Write an archive again, each member as it was but the manifest, which says ``taken_at``."""
    written = io.BytesIO()
    with (
        tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as read,
        tarfile.open(fileobj=written, mode="w") as tar,
    ):
        for member in read.getmembers():
            content = read.extractfile(member)
            assert content is not None
            said = content.read()
            if member.name == MANIFEST:
                said = json.dumps({**json.loads(said), "taken_at": taken_at}).encode()
                member.size = len(said)
            tar.addfile(member, io.BytesIO(said))
    return written.getvalue()


def completion(
    api: ContractClient, headers: dict[str, str], content: bytes
) -> tuple[str, Response]:
    """Deposit a file by parts, as the front does, and ask for its completion; give its answer."""
    opened = api.post(
        DEPOSITS, json={"filename": "copie.tar", "size_bytes": len(content)}, headers=headers
    )
    assert opened.status_code == 201
    deposit = opened.json()
    size = deposit["part_size_bytes"]
    for number in range(1, deposit["part_count"] + 1):
        part = content[(number - 1) * size : number * size]
        sent = api.request(
            "PUT",
            f"{DEPOSITS}/{deposit['chunked_upload_id']}/parts/{number}",
            content=part,
            headers={**headers, "Content-Type": "application/octet-stream"},
        )
        assert sent.status_code == 200
    upload_id = deposit["chunked_upload_id"]
    return upload_id, api.post(f"{DEPOSITS}/{upload_id}/completion", headers=headers)


def deposited(api: ContractClient, headers: dict[str, str], content: bytes) -> dict[str, object]:
    """Deposit a file by parts, as the front does, and complete it; give the deposit completed."""
    _, completed = completion(api, headers, content)
    assert completed.status_code == 201
    return completed.json()


def test_a_file_is_cut_into_the_fewest_parts_the_bounds_let() -> None:
    # 5 MiB at least but the last, 10 MiB at most, 10 000 parts at most.
    one = cut(1)
    assert one is not None
    assert (one.part_size_bytes, one.part_count) == (SMALLEST_PART, 1)
    held = cut(MOST_PARTS * SMALLEST_PART + 1)
    assert held is not None
    assert held.part_size_bytes > SMALLEST_PART
    assert held.part_count <= MOST_PARTS
    assert cut(MOST_PARTS * LARGEST_PART) is not None
    assert cut(MOST_PARTS * LARGEST_PART + 1) is None


def test_a_deposit_beyond_the_bound_of_the_installation_is_refused_before_any_part(
    installation: Installation, installation_api: ContractClient, realm: TestRealm
) -> None:
    settled(installation, bound=GIBIBYTE)
    headers = restorer_headers(installation, realm)
    for size in (GIBIBYTE + 1, MOST_PARTS * LARGEST_PART + 1):
        refused = installation_api.post(
            DEPOSITS, json={"filename": "copie.tar", "size_bytes": size}, headers=headers
        )
        assert (refused.status_code, refused.json()["code"]) == (413, "FILE_TOO_LARGE")
    with installation.database.transaction() as session:
        assert session.scalars(select(FileUpload)).all() == []


def test_parts_received_in_any_order_are_assembled_into_the_file_deposited(
    installation: Installation, installation_api: ContractClient, realm: TestRealm
) -> None:
    # Two parts, the last first; a part of the wrong size is refused, naming the size expected,
    # and a number the deposit does not count is not found; a part sent again replaces it. A part
    # lacking refuses the completion, naming it; completed, the deposit receives nothing more.
    settled(installation)
    headers = restorer_headers(installation, realm)
    head = backup_archive(manifest_of(iso(TAKEN_AT)))
    content = head + bytes(range(256)) * ((SMALLEST_PART - len(head)) // 256) + b"the rest"
    opened = installation_api.post(
        DEPOSITS, json={"filename": "copie.tar", "size_bytes": len(content)}, headers=headers
    ).json()
    assert (opened["part_size_bytes"], opened["part_count"], opened["received_parts"]) == (
        SMALLEST_PART,
        2,
        [],
    )
    deposit = f"{DEPOSITS}/{opened['chunked_upload_id']}"
    octets = {**headers, "Content-Type": "application/octet-stream"}
    wrong = installation_api.request("PUT", f"{deposit}/parts/2", content=b"short", headers=octets)
    assert wrong.status_code == 422
    assert wrong.json()["fields"][0]["params"] == {"minimum": 8, "maximum": 8}
    beyond = installation_api.request(
        "PUT", f"{deposit}/parts/3", content=b"the rest", headers=octets
    )
    assert beyond.status_code == 404
    last = installation_api.request(
        "PUT", f"{deposit}/parts/2", content=b"the rest", headers=octets
    )
    assert last.json()["received_parts"] == [2]
    lacking = installation_api.post(f"{deposit}/completion", headers=headers)
    assert (lacking.status_code, lacking.json()["params"]) == (409, {"missing_parts": [1]})
    for _ in range(2):
        first = installation_api.request(
            "PUT", f"{deposit}/parts/1", content=content[:SMALLEST_PART], headers=octets
        )
        assert first.json()["received_parts"] == [1, 2]
    completed = installation_api.post(f"{deposit}/completion", headers=headers)
    assert completed.status_code == 201
    assert completed.json()["purpose"] == "external_backup"
    # The date the manifest says, at the head of the archive (#1006).
    assert completed.json()["backup_taken_at"] == iso(TAKEN_AT)
    assert installation_api.post(f"{deposit}/completion", headers=headers).status_code == 404
    gone = installation_api.request(
        "PUT", f"{deposit}/parts/1", content=b"the rest", headers=octets
    )
    assert gone.status_code == 404
    with installation.database.transaction() as session:
        key = session.get_one(FileUpload, UUID(opened["chunked_upload_id"])).object_key
    stored = installation.bucket.client.get_object(Bucket=installation.bucket.name, Key=key)
    assert hashlib.sha256(stored["Body"].read()).digest() == hashlib.sha256(content).digest()


@pytest.mark.requirement("WF-ADM-0160-A")
@pytest.mark.parametrize(
    "content",
    [
        backup_archive(manifest_of(iso(TAKEN_AT)), first=False),
        backup_archive(manifest_of("2026-06-02T01:00:00")),
        backup_archive(manifest_of(iso(TAKEN_AT), padding="x" * (64 * 1024))),
    ],
    ids=["second", "without-time-zone", "beyond-the-head"],
)
def test_a_deposit_whose_date_does_not_read_is_refused_and_never_restored(
    content: bytes, installation: Installation, installation_api: ContractClient, realm: TestRealm
) -> None:
    # « La confirmation nomme la date de la sauvegarde. » of WF-ADM-0160-A: an archive whose
    # manifest is not its first member, whose head does not hold it whole, or whose date says no
    # time zone has no date a confirmation could name. Its completion is refused (422), the deposit
    # left uncompleted, which no restoration names: nothing is queued.
    settled(installation)
    headers = restorer_headers(installation, realm)
    upload_id, refused = completion(installation_api, headers, content)
    assert (refused.status_code, refused.json()["code"]) == (422, "FILE_FORMAT_UNREADABLE")
    asked = {
        "external_backup_upload_id": upload_id,
        "confirmed": True,
        "acknowledged_backup_taken_at": iso(TAKEN_AT),
    }
    assert installation_api.post(RESTORES, json=asked, headers=headers).status_code == 404
    with installation.database.transaction() as session:
        assert session.get_one(FileUpload, UUID(upload_id)).completed_at is None
        assert (
            session.scalars(select(BackgroundTask).where(BackgroundTask.kind == "restore")).all()
            == []
        )


class Faltering(Bucket):
    """A bucket whose first read of the head of an object finds the storage out of reach."""

    def __init__(self, bucket: Bucket) -> None:
        super().__init__(bucket.client, bucket.name)
        self.faltered = False

    def head(self, key: str, length: int) -> bytes:
        """Refuse as a storage out of reach the first time (503), then read the head."""
        if not self.faltered:
            self.faltered = True
            raise unavailable()
        return super().head(key, length)


@pytest.fixture
def faltering_api(
    installation: Installation,
    queue: TaskQueue,
    contract: OpenAPI,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
) -> ContractClient:
    """Serve the API on an installation whose storage falters at the first head of an object."""
    services = Services(
        installation.database,
        keycloak,
        KeycloakAdmin(keycloak, realm_settings),
        queue,
        Faltering(installation.bucket),
        Maintenance.of(installation.database, queue),
    )
    return ContractClient(TestClient(create_app(services), raise_server_exceptions=False), contract)


def test_a_completion_cut_short_once_the_parts_are_assembled_is_taken_up(
    installation: Installation, faltering_api: ContractClient, realm: TestRealm
) -> None:
    # The storage out of reach once the parts are assembled: the completion is unavailable (503),
    # as the contract says, and asked again, completes the deposit, its parts gone from the
    # storage: the object they made is there, whole, and its head is read then.
    settled(installation)
    api = faltering_api
    headers = restorer_headers(installation, realm)
    upload_id, cut_short = completion(api, headers, backup_archive(manifest_of(iso(TAKEN_AT))))
    assert (cut_short.status_code, cut_short.json()["code"]) == (503, "COMPONENT_UNAVAILABLE")
    taken_up = api.post(f"{DEPOSITS}/{upload_id}/completion", headers=headers)
    assert (taken_up.status_code, taken_up.json()["backup_taken_at"]) == (201, iso(TAKEN_AT))
    assert api.post(f"{DEPOSITS}/{upload_id}/completion", headers=headers).status_code == 404


@dataclass(frozen=True, slots=True)
class Target:
    """Another installation, its API, and the queue its API and its restorations share."""

    installation: Installation
    api: ContractClient
    queue: TaskQueue

    def restorer(self) -> Restorer:
        """Give the service of the restoration of this installation; Keycloak stands aside."""
        owner = Database(create_database_engine(self.installation.owner["waterfall"]))
        maintenance = Maintenance.of(owner, self.queue)
        task = RestoreTask(
            self.installation.owner, self.installation.bucket, maintenance, Provider([]), upgrade
        )
        restorer = Restorer(owner, self.queue, task, "restorer-target", Timing(0, 0.1))
        restorer.queue.prepare()
        return restorer


@pytest.fixture
def target_installation(
    database_url: str, backup_role: tuple[str, str], installation: Installation
) -> Iterator[Installation]:
    """Give another installation, on the same server and the same bucket."""
    yield from installed(database_url, backup_role, installation.bucket)


@pytest.fixture
def target(
    target_installation: Installation,
    queue: TaskQueue,
    contract: OpenAPI,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
) -> Iterator[Target]:
    """Serve the API on another installation, on a queue of its own, deleted after."""
    own = TaskQueue(queue.client, f"{queue.stream}:target")
    services = Services(
        target_installation.database,
        keycloak,
        KeycloakAdmin(keycloak, realm_settings),
        own,
        target_installation.bucket,
        Maintenance.of(target_installation.database, own),
    )
    client = TestClient(create_app(services), raise_server_exceptions=False)
    yield Target(target_installation, ContractClient(client, contract), own)
    own.client.delete(own.stream, own.stream + RESTORES_SUFFIX)


@pytest.mark.requirement("WF-ADM-0160-A")
def test_a_backup_copied_deposited_and_restored_on_another_installation_makes_it_a_copy(
    installation: Installation,
    target: Target,
    take: Take,
    realm: TestRealm,
    installation_api: ContractClient,
) -> None:
    # Proper to US-0440: « une sauvegarde prise sur une installation, téléchargée, puis déposée
    # sur une autre installation de même version ou plus récente et restaurée, y rend les
    # comptes, les rôles et les réglages de la première, et l'administrateur de la première s'y
    # connecte ». « La confirmation nomme la date de la sauvegarde. » of WF-ADM-0160-A: the
    # deposit completed gives the date its manifest says (#1006), the one the confirmation names.
    # The restorer of the target may not read the backups: a deposit is none of the list.
    settled(installation, language="en")
    source = f"subject-{uuid4()}"
    administration = role(installation.database, "Administration de la source")
    account(installation.database, "Source", "Alix", roles=(administration,), idp_subject=source)
    deposit_of_the_source = recorded(installation, "external_backup", utc_now())
    take()
    with installation.database.transaction() as session:
        backup = session.scalars(select(Backup)).one()
    copied = installation_api.get(
        f"/api/v1/backups/{backup.id}/content", headers=restorer_headers(installation, realm)
    )
    assert copied.status_code == 200
    settled(target.installation)
    headers = restorer_headers(target.installation, realm, ("platform_restore",), "Dominique")
    completed = deposited(target.api, headers, copied.content)
    assert completed["backup_taken_at"] == iso(backup.taken_at)
    upload_id = str(completed["upload_id"])
    asked = {"external_backup_upload_id": upload_id, "confirmed": True}
    late = {**asked, "acknowledged_backup_taken_at": iso(backup.taken_at + timedelta(seconds=1))}
    refused = target.api.post(RESTORES, json=late, headers=headers)
    assert (refused.status_code, refused.json()["code"]) == (400, "CONFIRMATION_REQUIRED")
    confirmed = {**asked, "acknowledged_backup_taken_at": iso(backup.taken_at)}
    assert target.api.post(RESTORES, json=confirmed, headers=headers).status_code == 202
    restorer = target.restorer()
    try:
        assert restorer.step()
    finally:
        restorer.database.dispose()
    with target.installation.database.transaction() as session:
        accounts = set(session.scalars(select(UserAccount.idp_subject)))
        roles = set(session.scalars(select(AccessRole.label)))
        language = session.get_one(InstallationRow, THE_ROW).default_language
        deposits = {row.id: row.uploaded_by for row in session.scalars(select(FileUpload))}
        last = session.scalars(
            select(AuditEntry).order_by(AuditEntry.occurred_at.desc(), AuditEntry.id.desc())
        ).first()
    assert source in accounts
    assert "Administration de la source" in roles
    assert language == "en"
    # The deposits are those of the installation, not those of the source, the one restored among
    # them, which the purge finds; its account, unknown to the source, is no longer named.
    assert deposit_of_the_source not in deposits
    assert deposits == {UUID(upload_id): None}
    assert last is not None
    assert (last.action, last.object_kind, str(last.object_id)) == (
        "restore",
        "external_backup_upload",
        upload_id,
    )
    signed_in = target.api.get("/api/v1/me", headers=bearer(realm.token(source, KEY)))
    assert signed_in.status_code == 200


@pytest.mark.requirement("WF-ADM-0160-A")
@pytest.mark.story("US-5020")
def test_a_restoration_whose_whole_manifest_says_another_date_fails_before_the_maintenance(
    installation: Installation,
    target: Target,
    take: Take,
    realm: TestRealm,
    installation_api: ContractClient,
) -> None:
    # « La confirmation nomme la date de la sauvegarde. » of WF-ADM-0160-A: the task reads the
    # manifest whole, and refuses an archive whose date is not the one confirmed — replaced on the
    # storage since its completion — before the maintenance, nothing replaced. [US-5020] (#4470):
    # the task fails as the contract says, by the condition the archive lacks, ``backup_verified``.
    settled(installation)
    source = f"subject-{uuid4()}"
    account(installation.database, "Source", "Alix", idp_subject=source)
    take()
    with installation.database.transaction() as session:
        backup = session.scalars(select(Backup)).one()
    copied = installation_api.get(
        f"/api/v1/backups/{backup.id}/content", headers=restorer_headers(installation, realm)
    ).content
    settled(target.installation)
    headers = restorer_headers(target.installation, realm, ("platform_restore",), "Dominique")
    upload_id = str(deposited(target.api, headers, copied)["upload_id"])
    with target.installation.database.transaction() as session:
        key = session.get_one(FileUpload, UUID(upload_id)).object_key
    later = redated(copied, iso(backup.taken_at + timedelta(seconds=1)))
    bucket = target.installation.bucket
    bucket.client.put_object(Bucket=bucket.name, Key=key, Body=later)
    asked = {
        "external_backup_upload_id": upload_id,
        "confirmed": True,
        "acknowledged_backup_taken_at": iso(backup.taken_at),
    }
    assert target.api.post(RESTORES, json=asked, headers=headers).status_code == 202
    restorer = target.restorer()
    try:
        assert restorer.step()
    finally:
        restorer.database.dispose()
    with target.installation.database.transaction() as session:
        task = session.scalars(select(BackgroundTask).where(BackgroundTask.kind == "restore")).one()
        accounts = set(session.scalars(select(UserAccount.idp_subject)))
    problem = task.problem or {}
    assert (task.status, problem.get("status"), problem.get("code")) == (
        "failed",
        409,
        "STATE_FORBIDS_OPERATION",
    )
    assert problem.get("params") == {"missing_condition": "backup_verified"}
    assert source not in accounts
    assert Maintenance.of(target.installation.database, target.queue).current() is None


def test_a_restoration_refuses_a_deposit_unknown_without_date_or_made_for_an_import(
    installation: Installation, installation_api: ContractClient, realm: TestRealm
) -> None:
    # A deposit unknown, or not completed, is not found (404); one made for an import is refused
    # (422, UPLOAD_PURPOSE_MISMATCH), the field that names it in fault. A deposit completed whose
    # date is not known — which its completion refuses — is one no confirmation names (400).
    headers = restorer_headers(installation, realm)
    imported = recorded(installation, "import")
    undated = recorded(installation, "external_backup")
    asked = {"confirmed": True, "acknowledged_backup_taken_at": iso(utc_now())}
    unknown = {**asked, "external_backup_upload_id": str(uuid4())}
    assert installation_api.post(RESTORES, json=unknown, headers=headers).status_code == 404
    mismatch = {**asked, "external_backup_upload_id": str(imported)}
    refused = installation_api.post(RESTORES, json=mismatch, headers=headers)
    assert refused.status_code == 422
    assert refused.json()["fields"] == [
        {"pointer": "/external_backup_upload_id", "code": "UPLOAD_PURPOSE_MISMATCH"}
    ]
    without = {**asked, "external_backup_upload_id": str(undated)}
    unnamed = installation_api.post(RESTORES, json=without, headers=headers)
    assert (unnamed.status_code, unnamed.json()["code"]) == (400, "CONFIRMATION_REQUIRED")


@pytest.mark.story("US-2910")
@pytest.mark.requirement("WF-ADM-0160-A")
@pytest.mark.parametrize(
    ("running", "condition"),
    [
        (("backup",), "no_backup_running"),
        (("restore",), "no_restore_running"),
        (("backup", "restore"), "no_backup_running"),
    ],
)
def test_a_restoration_of_a_deposit_is_refused_while_a_backup_or_a_restoration_runs(
    installation: Installation,
    installation_api: ContractClient,
    realm: TestRealm,
    running: tuple[str, ...],
    condition: str,
) -> None:
    # [US-2910] startRestore of a deposit refused during a backup (#4365): 409
    # STATE_FORBIDS_OPERATION, ``no_backup_running`` first, then ``no_restore_running``, as the
    # contract says; nothing is queued.
    taken_at = utc_now()
    deposit = recorded(installation, "external_backup", taken_at)
    for kind in running:
        written_task(installation.database, kind, "running")
    asked = {
        "confirmed": True,
        "acknowledged_backup_taken_at": iso(taken_at),
        "external_backup_upload_id": str(deposit),
    }
    headers = restorer_headers(installation, realm)
    refused = installation_api.post(RESTORES, json=asked, headers=headers)
    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] == "STATE_FORBIDS_OPERATION"
    assert refused.json()["params"] == {"missing_condition": condition}
    with installation.database.transaction() as session:
        queued = session.scalars(select(BackgroundTask.id).where(BackgroundTask.kind == "restore"))
        assert len(queued.all()) == ("restore" in running)


@pytest.mark.story("US-5020")
def test_the_restoration_of_a_deposit_waits_for_the_purge_that_reads_the_restorations(
    installation: Installation, installation_api: ContractClient, realm: TestRealm
) -> None:
    # [US-5020] (#4471) startRestore of a deposit takes ``RESTORE_LOCK`` exclusive before it reads
    # the deposit: while a purge holds it shared, the request waits, and goes on once it is
    # released. Without the lock, the request would be answered at once, the deposit read before
    # the purge that deletes it has said whether a restoration names it.
    taken_at = utc_now()
    deposit = recorded(installation, "external_backup", taken_at)
    written_task(installation.database, "backup", "running")
    asked = {
        "confirmed": True,
        "acknowledged_backup_taken_at": iso(taken_at),
        "external_backup_upload_id": str(deposit),
    }
    headers = restorer_headers(installation, realm)
    answers: list[int] = []
    # A daemon, joined within a delay whatever happens: a request that hangs does not hold up the
    # end of the tests (#6752).
    asking = Thread(
        target=lambda: answers.append(
            installation_api.post(RESTORES, json=asked, headers=headers).status_code
        ),
        daemon=True,
    )
    try:
        with installation.database.transaction() as purging:
            purging.execute(select(func.pg_advisory_xact_lock_shared(RESTORE_LOCK)))
            asking.start()
            asking.join(timeout=1.5)
            assert asking.is_alive(), "the request goes on while the purge holds the lock shared"
            assert not answers
    finally:
        if asking.ident is not None:
            asking.join(timeout=30)
    assert not asking.is_alive()
    assert answers == [409]


def test_the_head_of_a_file_that_is_no_archive_says_no_date() -> None:
    # The date a deposit is confirmed by is read from its manifest; a file without one says none,
    # and its completion is refused.
    assert archive_taken_at(b"not an archive") is None
    assert archive_taken_at(b"") is None


def test_the_head_of_an_archive_whose_manifest_nests_too_deep_says_no_date() -> None:
    # A manifest of 60 000 opening brackets is no manifest: no date, its completion refused.
    member = tarfile.TarInfo(MANIFEST)
    nested = b"[" * 60_000
    member.size = len(nested)
    written = io.BytesIO()
    with tarfile.open(fileobj=written, mode="w") as tar:
        tar.addfile(member, io.BytesIO(nested))
    assert archive_taken_at(written.getvalue()) is None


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
def imports_api(contract: OpenAPI, import_services: Services) -> ContractClient:
    """Serve the API on the database, the queue and the bucket of the test, for a deposit."""
    client = TestClient(create_app(import_services), raise_server_exceptions=False)
    return ContractClient(client, contract)


@pytest.fixture
def stage(
    imports_api: ContractClient, owner: Engine, database: Database, realm: TestRealm
) -> Scene:
    """Give a platform whose reference is complete, its sessions, and a project its manager made."""
    return make_scene(imports_api, owner, database, realm)


@pytest.fixture
def written(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Give the keys written to the storage from now on, each write let through.

    The patch lives in the process of the test and is undone with it: under ``pytest -n`` each
    worker is a process and runs its tests one after the other, so only the writes of this test
    are counted, whatever the other workers write to the shared bucket.
    """
    keys: list[str] = []
    put = Bucket.put

    def counted(bucket: Bucket, key: str, content: bytes, media_type: str | None = None) -> None:
        keys.append(key)
        put(bucket, key, content, media_type)

    monkeypatch.setattr(Bucket, "put", counted)
    return keys


def pending(database: Database, who: Person) -> int:
    """Count the deposits for an import ``who`` made."""
    with database.transaction() as session:
        mine = select(func.count()).where(
            FileUpload.uploaded_by == who.user_id, FileUpload.purpose == "import"
        )
        return session.scalar(mine) or 0


def filled(api: ContractClient, who: Person, count: int) -> list[str]:
    """Deposit ``count`` files for an import as ``who`` does; give their deposits."""
    return [deposited_whole(api, who, trial_file(*ROWS)) for _ in range(count)]


FULL = (409, STATE, {"missing_condition": "pending_uploads_below_limit", "maximum": MOST_PENDING})


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_twenty_first_pending_deposit_is_refused_and_nothing_is_written(
    imports_api: ContractClient, stage: Scene, written: list[str]
) -> None:
    # Vérif : « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration. »,
    # in its form for the bound: an account keeps twenty deposits for an import that no import
    # used; the twenty-first is refused by the condition the contract names, nothing written to the
    # storage (#4423). A backup deposited by parts is not counted; another account is not bound by
    # this one's deposits.
    api, manager = imports_api, stage.manager
    with stage.database.transaction() as session:
        session.execute(
            insert(FileUpload).values(
                id=uuid4(),
                purpose="external_backup",
                filename="copie.tar",
                size_bytes=1,
                part_size_bytes=SMALLEST_PART,
                part_count=1,
                object_key=f"uploads/{uuid4()}",
                uploaded_by=manager.user_id,
                created_at=utc_now(),
                expires_at=utc_now() + timedelta(hours=1),
                completed_at=utc_now(),
            )
        )
    filled(api, manager, MOST_PENDING)
    written.clear()
    assert refusal(upload(api, manager, trial_file(*ROWS))) == FULL
    assert written == []
    assert pending(stage.database, manager) == MOST_PENDING
    # The request is judged before the state: an empty file is refused as such (422), not 409.
    empty = upload(api, manager, b"")
    assert (empty.status_code, empty.json()["fields"][0]["code"]) == (422, "VALUE_REQUIRED")
    other = upload(api, stage.outsider, trial_file(*ROWS))
    assert other.status_code == 201, other.text


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_deposit_used_by_an_import_or_purged_at_its_term_frees_a_place(
    imports_api: ContractClient,
    stage: Scene,
    backups_bucket: Bucket,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Vérif : « Un fichier déposé et jamais confirmé disparaît au terme du délai d'expiration. » As
    # soon as an import uses one of the twenty deposits, or the purge deletes one at its term, a new
    # deposit passes (#4423).
    stand_in(monkeypatch, "remaining", TrialFormat())
    api, manager = imports_api, stage.manager
    first, second, *_ = filled(api, manager, MOST_PENDING)
    assert refusal(upload(api, manager, trial_file(*ROWS))) == FULL
    opening = open_import(api, manager, stage.project["project_id"], first)
    assert opening.status_code == 202, opening.text
    assert upload(api, manager, trial_file(*ROWS)).status_code == 201
    assert refusal(upload(api, manager, trial_file(*ROWS))) == FULL
    with stage.database.transaction() as session:
        session.execute(
            update(FileUpload)
            .where(FileUpload.id == UUID(second))
            .values(expires_at=utc_now() - timedelta(minutes=1))
        )
    with stage.database.transaction() as session:
        purged = purge(session, utc_now())
    remove_purged(backups_bucket, purged)
    with stage.database.transaction() as session:
        assert session.get(FileUpload, UUID(second)) is None
    assert upload(api, manager, trial_file(*ROWS)).status_code == 201


def raw_upload(api: ContractClient, who: Person, filename: bytes) -> Response:
    """Deposit a trial file under a name sent as it is, which a client would escape; the answer."""
    boundary = "wf-boundary"
    purpose = 'Content-Disposition: form-data; name="purpose"\r\n\r\nimport\r\n'
    body = b"".join(
        (
            f"--{boundary}\r\n{purpose}".encode(),
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="'.encode(),
            filename,
            b'"\r\nContent-Type: application/octet-stream\r\n\r\n',
            trial_file(*ROWS),
            f"\r\n--{boundary}--\r\n".encode(),
        )
    )
    headers = {**who.headers, "Content-Type": f"multipart/form-data; boundary={boundary}"}
    return api.post(UPLOADS, headers=headers, content=body)


@pytest.mark.story("US-3240")
def test_a_name_that_holds_the_nul_character_is_refused_and_nothing_is_written(
    imports_api: ContractClient, stage: Scene, written: list[str]
) -> None:
    # BEX-08 of #4426: a name that holds NUL is refused on the file, as every text that holds it,
    # nothing written to the storage nor to the database.
    refused = raw_upload(imports_api, stage.manager, b"plan\x00ning.wft")
    assert refused.status_code == 422, refused.text
    assert refused.json()["fields"] == [{"pointer": "/file", "code": "VALIDATION_FAILED"}]
    assert written == []
    assert pending(stage.database, stage.manager) == 0


@pytest.mark.story("US-3240")
def test_a_name_longer_than_a_deposit_keeps_is_refused_with_its_max_length(
    imports_api: ContractClient, stage: Scene, written: list[str]
) -> None:
    # #4732: the bound of a name is said ``max_length``, as every VALUE_TOO_LONG; 255 characters
    # pass.
    name = "x" * 252 + ".wft"
    refused = upload(imports_api, stage.manager, trial_file(*ROWS), filename=name)
    assert refused.status_code == 422, refused.text
    assert refused.json()["fields"] == [
        {"pointer": "/file", "code": "VALUE_TOO_LONG", "params": {"max_length": 255}}
    ]
    assert written == []
    assert pending(stage.database, stage.manager) == 0
    kept = upload(imports_api, stage.manager, trial_file(*ROWS), filename=name[1:])
    assert kept.status_code == 201, kept.text
