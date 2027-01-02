# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the restoration share: installations of their own, backed up and restored.

Each makes an installation on the PostgreSQL of the tests — a database of Waterfall, migrated, and
one that stands for the identity provider's —, backs it up as the worker does into a bucket of the
object storage of the tests, and restores it by the functions a restoration runs. The databases
are reached as their owner, the superuser of the tests standing for it; the API and the worker
reach them as the role of the service. ``conftest`` gives ``installed`` and ``taker`` as the
fixtures ``installation`` and ``take``.
"""

import hashlib
from collections.abc import Callable, Generator, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from access_rows import account, role
from backup_support import stand_in_realm
from realm import KEY, TestRealm
from sqlalchemy import ColumnElement, func, insert, select, text, update
from support import as_backup, bearer
from task_handlers import REQUEST, deposit

from waterfall.core.backups.interface import keep_for_restoration, write_back_after_restoration
from waterfall.migrations.runner import upgrade
from waterfall.platform.audit import AuditActor, AuditEntry, AuditObject, Inscription, record
from waterfall.platform.database import Database, create_database_engine, engine_url, utc_now
from waterfall.platform.keycloak import unavailable
from waterfall.platform.logs import CLIENT, logging_context
from waterfall.platform.tasks import BackgroundTask
from waterfall.restore.provider import RealmNotAppliedError
from waterfall.worker import backup as backup_module
from waterfall.worker.backup import DATABASES, BackupTask
from waterfall.worker.restore import extracted, replace
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.storage import Bucket

# An account the inscriptions of these tests name, without a foreign key.
NAMED = UUID("01926f3a-7c00-7000-8000-0000000004c1")


@dataclass(frozen=True, slots=True)
class Installation:
    """An installation of the tests: its databases as their owner and as the role of the backup.

    ``database`` is the database of Waterfall as the role of the service reaches it, which the API
    and the worker use; ``bucket``, the bucket of its backups.
    """

    owner: dict[str, str]
    backup: dict[str, str]
    database: Database
    bucket: Bucket


def created(server_address: str, name: str) -> str:
    """Create a database of the server, and give its address as the superuser reaches it."""
    server = create_database_engine(server_address).execution_options(isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    server.dispose()
    return engine_url(server_address).set(database=name).render_as_string(hide_password=False)


def installed(
    database_url: str, backup_role: tuple[str, str], backups_bucket: Bucket
) -> Iterator[Installation]:
    """Make an installation of its own: Waterfall's database migrated, the provider's with a realm.

    The role of the service of that database is the one its migrations create; a role that signs
    in, member of it alone, stands for the API and the worker.
    """
    suffix = uuid4().hex
    waterfall = created(database_url, f"waterfall_test_restore_{suffix}")
    provider = created(database_url, f"waterfall_test_restore_idp_{suffix}")
    owner = create_database_engine(waterfall)
    upgrade(owner)
    owner.dispose()
    identity = create_database_engine(provider)
    with identity.begin() as connection:
        stand_in_realm(connection)
    identity.dispose()
    service = f"waterfall_test_restore_{suffix}_service"
    signing, password = f"waterfall_test_signing_{suffix}", uuid4().hex
    server = create_database_engine(database_url).execution_options(isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(
            text(f'CREATE ROLE "{signing}" LOGIN PASSWORD \'{password}\' IN ROLE "{service}"')
        )
    signed = engine_url(waterfall).set(username=signing, password=password)
    database = Database(create_database_engine(signed.render_as_string(hide_password=False)))
    owners: dict[str, str] = dict(zip(DATABASES, (waterfall, provider), strict=True))
    yield Installation(
        owners,
        {name: as_backup(address, backup_role) for name, address in owners.items()},
        database,
        backups_bucket,
    )
    database.dispose()
    with server.connect() as connection:
        for address in owners.values():
            name = engine_url(address).database
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        connection.execute(text(f'DROP ROLE "{signing}"'))
        connection.execute(text(f'DROP ROLE "{service}"'))
    server.dispose()


def dropped(server_address: str, *addresses: str) -> None:
    """Drop databases of the server, the connections left to them closed."""
    server = create_database_engine(server_address).execution_options(isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        for address in addresses:
            name = engine_url(address).database
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    server.dispose()


type Take = Callable[[], UUID]


def no_rotation(_taking: BackupTask, _session: Session) -> None:
    """Turn nothing: the schema of an installation brought back lacks the schedule (0051)."""


def no_copy(_session: Session, _backup_id: UUID) -> None:
    """Deposit no copy: the schema brought back lacks the schedule and the columns of the copy."""


@contextmanager
def before_the_schedule_of_the_backups() -> Generator[None]:
    """Take backups of an installation whose schema is older than the schedule of the backups.

    A verified backup turns the list under the retention of that schedule (US-2910/L2), then
    deposits its copy as the schedule sets it (US-2910/L3); in a schema brought back before it, the
    table is not there to be read, and the rotation and the copy, which are not what such a test
    tries, are left out.
    """
    # Only these are left out: each must exist, or the patch would leave nothing out.
    assert callable(getattr(BackupTask, "_rotate", None)), "BackupTask no longer rotates by _rotate"
    assert callable(getattr(backup_module, "deposit_copy", None)), "no deposit_copy to leave out"
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(BackupTask, "_rotate", no_rotation)
        patched.setattr(backup_module, "deposit_copy", no_copy)
        yield


def admit_the_client(owner: Engine) -> None:
    """Give a schema brought back before 0088 to 0090 the columns the code of today writes.

    A task is deposited and inscribed by the code of today, which names the client of the contract
    and the reference of its call (US-5310, US-5320); the migrations find these columns there, and
    leave them be.
    """
    with owner.begin() as connection:
        connection.execute(
            text(
                'ALTER TABLE audit_entry ADD COLUMN client_id text COLLATE "C", '
                "ADD COLUMN client_reference text"
            )
        )
        connection.execute(
            text(
                "ALTER TABLE background_task ADD COLUMN requested_client text, "
                "ADD COLUMN requested_reference text"
            )
        )


def taker(installation: Installation, queue: TaskQueue, taking: BackupTask | None = None) -> Take:
    """Give a taker of backups: a backup deposited as a request does, then run by a worker.

    ``taking`` is the task the worker runs, the installation's own if none is given.
    """
    worker = Worker(
        installation.database,
        queue,
        {"backup": taking or BackupTask(installation.backup, installation.bucket)},
        "worker-restoration",
        Timing(0, 0.1),
    )
    queue.prepare()

    def backup_taken() -> UUID:
        task_id = deposit(installation.database, queue, "backup")
        assert worker.step()
        return task_id

    return backup_taken


def restore(
    installation: Installation, backup_task: UUID, folder: Path, removed: list[str] | None = None
) -> UUID:
    """Restore the backup a task took, as a restoration does whoever runs it; give its task.

    The restoration is a task the API deposits (``startRestore``): its row is in the database it
    replaces, which keeps it, and spares it when the tasks restored pending fail; what runs the
    restoration then ends it. ``removed``, if given, receives the subjects of the local accounts
    anonymised again, which what runs the restoration removes from the provider.
    """
    restoration = new_restoration(installation)
    archive = folder / "restored.tar"
    installation.bucket.download(f"backup-{backup_task}.tar", archive)
    dumps = extracted(archive, folder)
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        keep_for_restoration(connection, restoration)
    for name in DATABASES:
        replace(name, dumps[name], installation.owner[name], folder)
    upgrade(owner)
    with owner.begin() as connection:
        subjects = write_back_after_restoration(connection, restoration, utc_now())
        spared = select(BackgroundTask.status).where(BackgroundTask.id == restoration)
        assert connection.scalar(spared) == "running"
        ended = {"status": "succeeded", "progress": 100, "finished_at": utc_now()}
        connection.execute(
            update(BackgroundTask).where(BackgroundTask.id == restoration).values(**ended)
        )
    owner.dispose()
    if removed is not None:
        removed.extend(subjects)
    return restoration


def new_restoration(installation: Installation) -> UUID:
    """Write the task of a restoration, as ``startRestore`` does, without depositing it."""
    return written_task(installation.database, "restore", "running")


def written_task(database: Database, kind: str, status: str) -> UUID:
    """Write a task queued, running or succeeded, around the queue, and give its identifier."""
    task_id = uuid4()
    with database.transaction() as session:
        session.execute(
            insert(BackgroundTask).values(
                id=task_id,
                kind=kind,
                status=status,
                progress=0,
                payload={},
                correlation_id=REQUEST,
                attempts=1 if status == "running" else 0,
                submitted_at=utc_now(),
                started_at=utc_now() if status == "running" else None,
                finished_at=utc_now() if status == "succeeded" else None,
            )
        )
    return task_id


def inscribe(database: Database, label: str, client: str | None = None) -> UUID:
    """Inscribe the update of an account, committed; give the inscription.

    By the platform, or by an account acting through ``client`` if one is given.
    """
    audited = AuditObject("user", NAMED, label)
    actor = None if client is None else AuditActor(NAMED, label)
    context = {"correlation_id": REQUEST} | ({} if client is None else {CLIENT: client})
    with logging_context(**context), database.transaction() as session:
        return record(session, Inscription("user_update", actor, audited, utc_now()))


def count(database: Database, *where: ColumnElement[bool]) -> int:
    """Count the inscriptions of the journal that match."""
    with database.transaction() as session:
        return session.scalar(select(func.count()).select_from(AuditEntry).where(*where)) or 0


def sha256(bucket: Bucket, key: str) -> str:
    """Give the digest of an object of the bucket."""
    content = bucket.client.get_object(Bucket=bucket.name, Key=key)["Body"].read()
    return hashlib.sha256(content).hexdigest()


class RefusedError(RuntimeError):
    """Keycloak refuses a client: it serves the realm of the backup, whose secrets are others."""


class AnswerLostError(RuntimeError):
    """Keycloak has done what it was asked, and its answer is lost on the way."""


@dataclass
class Provider:
    """Stands for Keycloak: keeps what the restoration asks of it, in its order, in ``steps``.

    ``failing`` realms applied again fail before one succeeds, as ``keycloak-realm`` does. Once its
    caches are cleared, Keycloak serves the realm of the backup: its service account and the
    client of the bootstrap are refused until the realm of the installation is applied again.
    ``answer_lost``, the caches are cleared once and their answer lost: the realm of the backup is
    served, and the restoration is told it failed. ``unreachable`` closings of every session fail
    first, as they do while Keycloak does not answer: with ``unreachable_error``, if one is given.
    """

    steps: list[str]
    failing: int = 0
    unreachable: int = 0
    unreachable_error: Exception | None = None
    removed: list[str] = field(default_factory=list[str])
    serving_backup: bool = False
    answer_lost: bool = False

    def close_sessions(self) -> None:
        """Keep the closing of every session, or fail ``unreachable`` times."""
        self.steps.append("close_sessions")
        if self.unreachable:
            self.unreachable -= 1
            raise self.unreachable_error or unavailable()
        self.refuse()

    def prepare(self) -> None:
        """Keep the token taken before the replacement."""
        self.steps.append("prepare")
        self.refuse()

    def clear_caches(self) -> None:
        """Keep the caches cleared: from then on, the realm of the backup is served."""
        self.steps.append("clear_caches")
        self.serving_backup = True
        if self.answer_lost:
            self.answer_lost = False
            message = "the answer of Keycloak is lost"
            raise AnswerLostError(message)

    def apply_realm(self, name: str) -> None:
        """Keep the realm applied again, or fail ``failing`` times."""
        self.steps.append("apply_realm")
        if self.failing:
            self.failing -= 1
            message = f"not applied again ({name})"
            raise RealmNotAppliedError(message)
        self.serving_backup = False

    def refuse(self) -> None:
        """Refuse the clients of the installation while the realm of the backup is served."""
        if self.serving_backup:
            message = "the realm of the backup holds other secrets"
            raise RefusedError(message)

    def remove(self, subjects: Iterable[str]) -> None:
        """Keep the accounts removed from the realm."""
        self.removed.extend(subjects)
        self.steps.append("remove")


def restorer_headers(
    installation: Installation,
    realm: TestRealm,
    permissions: tuple[str, ...] = ("backups.read", "backups.write", "platform_restore"),
    first_name: str = "Claire",
) -> dict[str, str]:
    """Write an account that may back up and restore the installation; give its bearer.

    Or one, of another ``first_name``, that holds ``permissions`` alone.
    """
    subject = f"subject-{uuid4()}"
    held = role(installation.database, f"Restauration {first_name}", permissions=permissions)
    account(installation.database, "Martin", first_name, roles=(held,), idp_subject=subject)
    return bearer(realm.token(subject, KEY))
