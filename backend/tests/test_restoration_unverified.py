# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An archive that does not pass the verification fails the restoration by the contract's code.

``startRestore`` says it: an archive that does not pass the verification makes the task fail, its
problem ``STATE_FORBIDS_OPERATION`` and ``params.missing_condition`` ``backup_verified``, like an
unverified backup of the list, before the maintenance. The task is run here as the service of the
restoration runs it, on an archive put in the bucket of the tests: it fails before any database is
reached, so none is given to it. The refusal through the service, on a deposit whose date the
manifest denies, is in ``test_uploads.py``.
"""

import hashlib
import io
import json
import tarfile
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from installations import Provider

from waterfall import __version__
from waterfall.core.backups.interface import MANIFEST
from waterfall.migrations.runner import upgrade
from waterfall.platform.errors import ConflictError
from waterfall.platform.maintenance import Maintenance
from waterfall.platform.tasks import Task
from waterfall.platform.uploads import object_key_of
from waterfall.restore.task import RestoreTask
from waterfall.worker.backup import DATABASES

if TYPE_CHECKING:
    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.storage import Bucket

pytestmark = pytest.mark.story("US-5020")

TAKEN_AT = datetime(2026, 12, 1, 2, 0, tzinfo=UTC)
NOT_A_DUMP = b"not a dump"


def entry(name: str, sha256: str | None = None) -> dict[str, str]:
    """Name a dump in the manifest: its database, its file, the digest of ``NOT_A_DUMP``."""
    given = hashlib.sha256(NOT_A_DUMP).hexdigest() if sha256 is None else sha256
    return {"name": name, "file": f"{name}.dump", "sha256": given}


def archive(manifest: dict[str, Any], members: tuple[str, ...]) -> bytes:
    """Write an archive: its manifest, then a member ``NOT_A_DUMP`` for each name of ``members``."""
    written = io.BytesIO()
    with tarfile.open(fileobj=written, mode="w") as tar:
        for name, content in [
            (MANIFEST, json.dumps(manifest).encode()),
            *((f"{member}.dump", NOT_A_DUMP) for member in members),
        ]:
            member = tarfile.TarInfo(name)
            member.size = len(content)
            tar.addfile(member, io.BytesIO(content))
    return written.getvalue()


def manifest(databases: list[dict[str, str]], taken_at: datetime = TAKEN_AT) -> dict[str, Any]:
    """Say what an archive of this version holds, taken at ``taken_at``."""
    return {
        "application_version": __version__,
        "taken_at": taken_at.isoformat(),
        "databases": databases,
    }


WHOLE = [entry(name) for name in DATABASES]

ARCHIVES = {
    # The date the manifest says is not the one confirmed.
    "date": archive(manifest(WHOLE, datetime(2026, 12, 2, tzinfo=UTC)), DATABASES),
    # A database of the platform the manifest does not name.
    "database": archive(manifest([entry("waterfall")]), ("waterfall",)),
    # A dump unlike its digest.
    "digest": archive(
        manifest([entry("waterfall", "0" * 64), entry("identity_provider")]), DATABASES
    ),
    # A dump whose digest is right, which ``pg_restore --list`` does not list.
    "listing": archive(manifest(WHOLE), DATABASES),
    # A dump the archive lacks.
    "member": archive(manifest(WHOLE), ("waterfall",)),
    # No archive at all.
    "unreadable": b"not an archive",
}


@pytest.mark.parametrize("content", ARCHIVES.values(), ids=ARCHIVES.keys())
def test_an_archive_that_does_not_pass_the_verification_fails_by_the_condition_it_lacks(
    content: bytes, database: Database, queue: TaskQueue, backups_bucket: Bucket
) -> None:
    # Proper to US-5020 (#4470): the date of the manifest, a database lacking, a digest or a listing
    # that fails, an archive that does not read: the task fails by STATE_FORBIDS_OPERATION,
    # ``backup_verified`` missing, and no longer by FILE_FORMAT_UNREADABLE; the platform is not put
    # in maintenance.
    upload_id = uuid4()
    key = object_key_of(upload_id)
    backups_bucket.put(key, content)
    maintenance = Maintenance(database, queue.client, f"wf-test-{uuid4().hex}:*")
    restoring = RestoreTask({}, backups_bucket, maintenance, Provider([]), upgrade)
    payload = {
        "upload_id": str(upload_id),
        "filename": "sauvegarde.tar",
        "object_key": key,
        "backup_taken_at": TAKEN_AT.isoformat(),
    }
    task = Task(uuid4(), "restore", payload, None, "test-unverified", 1)
    with database.transaction() as session, pytest.raises(ConflictError) as raised:
        restoring(session, task)
    refused = raised.value
    assert (refused.status, refused.code, dict(refused.params)) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "backup_verified"},
    )
    assert maintenance.current() is None
