# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The purge keeps the deposit a restoration accepted designates until the end of its task (#4471).

``startRestore`` says it: the deposit an accepted restoration designates is kept until the end of
its task, even beyond its day (WF-DAT-0120). The purge reads the restorations queued or running by
the interface of the tasks, and spares their deposits, row and object, the sweep of ``uploads/``
included; the task ended, the next pass deletes them. The purge runs here as the verb of the worker
runs it (``test_purge.py``), at an instant past the term of the deposit.
"""

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from access_rows import account
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import DBAPIError

from waterfall.core.exchanges.interface import purge, remove_purged, stored_before
from waterfall.platform.database import utc_now
from waterfall.platform.locks import RESTORE_LOCK
from waterfall.platform.tasks import BackgroundTask, uploads_restoring, uploads_restoring_locked
from waterfall.platform.uploads import (
    LIFETIME,
    SMALLEST_PART,
    Cut,
    FileUpload,
    Opened,
    complete_upload,
    object_key_of,
    record_upload,
)

if TYPE_CHECKING:
    from datetime import datetime

    from waterfall.platform.database import Database
    from waterfall.platform.storage import Bucket

pytestmark = pytest.mark.story("US-5020")

# A day and an hour on: the deposit of the tests is past its term.
LATER = timedelta(hours=25)


def purged_at(database: Database, bucket: Bucket, moment: datetime) -> None:
    """Run the purge as the verb of the worker does at ``moment``, the storage listed first."""
    with database.transaction() as session:
        swept = stored_before(bucket, moment, session)
    with database.transaction() as session:
        gone = purge(session, moment, swept)
    remove_purged(bucket, gone)


def deposited(database: Database, bucket: Bucket) -> tuple[UUID, str]:
    """Record a backup deposited and completed a day ago, its object on the storage."""
    upload_id = uuid4()
    key = object_key_of(upload_id)
    author = account(database, f"Martin-{upload_id.hex[:8]}", "Claire")
    opened_at = utc_now() - LIFETIME
    with database.transaction() as session:
        opened = Opened(
            "external_backup",
            "sauvegarde.tar",
            2,
            Cut(SMALLEST_PART, 1),
            key,
            "parts",
            author,
        )
        record_upload(session, upload_id, opened, opened_at)
        complete_upload(session, upload_id, opened_at, opened_at)
    bucket.put(key, b"WF")
    return upload_id, key


def restoration(database: Database, upload_id: UUID, status: str, kind: str = "restore") -> UUID:
    """Record a task ``restore`` of the deposit, queued or running, as ``startRestore`` writes it.

    Of another ``kind``, a task that names a deposit as well: the analysis of an import.
    """
    task_id = uuid4()
    now = utc_now()
    with database.transaction() as session:
        session.execute(
            insert(BackgroundTask).values(
                id=task_id,
                kind=kind,
                status=status,
                progress=0,
                payload={"upload_id": str(upload_id), "object_key": object_key_of(upload_id)},
                result=None,
                requested_by=None,
                correlation_id="test-purge-restoration",
                attempts=0 if status == "queued" else 1,
                submitted_at=now,
                started_at=None if status == "queued" else now,
                finished_at=None,
            )
        )
    return task_id


def ended(database: Database, task_id: UUID, status: str) -> None:
    """End a task, succeeded or failed."""
    problem = None if status == "succeeded" else {"code": "NOT_FOUND", "status": 404}
    with database.transaction() as session:
        session.execute(
            update(BackgroundTask)
            .where(BackgroundTask.id == task_id)
            .values(status=status, problem=problem, finished_at=utc_now(), progress=100)
        )


def kept(database: Database, bucket: Bucket, upload_id: UUID, key: str) -> bool:
    """Tell whether both the row and the object of the deposit are there."""
    with database.transaction() as session:
        row = session.scalar(select(FileUpload.id).where(FileUpload.id == upload_id))
    there = bucket.size(key) is not None
    assert (row is not None) == there, "the row and the object of the deposit go together"
    return there


@pytest.mark.parametrize(("status", "end"), [("queued", "succeeded"), ("running", "failed")])
def test_the_deposit_a_pending_restoration_names_is_spared_past_its_day_then_purged_after_it(
    status: str, end: str, database: Database, backups_bucket: Bucket
) -> None:
    # Proper to US-5020 (#4471): the deposit a task ``restore`` queued or running designates is not
    # purged, even beyond its day — neither its row nor its object, which the sweep of ``uploads/``
    # would otherwise take for a stray —; the task ended, whatever its end, the next pass removes
    # it.
    upload_id, key = deposited(database, backups_bucket)
    task_id = restoration(database, upload_id, status)
    purged_at(database, backups_bucket, utc_now() + LATER)
    assert kept(database, backups_bucket, upload_id, key)
    ended(database, task_id, end)
    purged_at(database, backups_bucket, utc_now() + LATER)
    assert not kept(database, backups_bucket, upload_id, key)


def test_a_deposit_no_pending_restoration_names_is_purged_at_its_term(
    database: Database, backups_bucket: Bucket
) -> None:
    # Proper to US-5020 (#4471): the guard spares the deposit of the restoration, not another one
    # past its term, row and object.
    spared, spared_key = deposited(database, backups_bucket)
    other, other_key = deposited(database, backups_bucket)
    restoration(database, spared, "queued")
    purged_at(database, backups_bucket, utc_now() + LATER)
    assert kept(database, backups_bucket, spared, spared_key)
    assert not kept(database, backups_bucket, other, other_key)


def test_the_tasks_name_the_deposits_of_the_restorations_queued_or_running_alone(
    database: Database, backups_bucket: Bucket
) -> None:
    # Proper to US-5020 (#4471): what the purge reads of the tasks — a restoration queued or
    # running, never one ended, nor a task of another kind.
    queued, _ = deposited(database, backups_bucket)
    running, _ = deposited(database, backups_bucket)
    done, _ = deposited(database, backups_bucket)
    imported, _ = deposited(database, backups_bucket)
    restoration(database, queued, "queued")
    restoration(database, running, "running")
    ended(database, restoration(database, done, "running"), "succeeded")
    restoration(database, imported, "queued", "import_analysis")
    with database.transaction() as session:
        assert uploads_restoring(session) == frozenset({queued, running})


def test_the_purge_reads_the_restorations_after_the_one_that_is_depositing_its_own(
    database: Database,
) -> None:
    # Proper to US-5020 (#4471): ``startRestore`` reads the deposit and deposits its task under
    # ``RESTORE_LOCK`` exclusive; the purge reads the restorations under it shared, so that it
    # waits for a request in course, then sees its task — or the request finds the deposit gone.
    with database.transaction() as requesting:
        requesting.execute(select(func.pg_advisory_xact_lock(RESTORE_LOCK)))
        with database.transaction() as purging:
            purging.execute(text("SET LOCAL lock_timeout = '300ms'"))
            with pytest.raises(DBAPIError, match="lock timeout"):
                uploads_restoring_locked(purging)
    with database.transaction() as purging:
        assert uploads_restoring_locked(purging) == frozenset()


def test_the_listing_of_the_storage_reads_the_restorations_without_holding_the_lock(
    database: Database, backups_bucket: Bucket
) -> None:
    # Proper to US-5020 (#4471): the listing the worker makes before the purge, long and paginated,
    # reads the restorations to filter its candidates and holds nothing: a ``startRestore`` takes
    # ``RESTORE_LOCK`` exclusive at once, and so does the one that waits behind it.
    upload_id, key = deposited(database, backups_bucket)
    restoration(database, upload_id, "queued")
    # Old enough to be listed, the deposit is among the keys the listing filters (#6752): left out
    # because a restoration names it, not because it is too young.
    assert key in stored_before(backups_bucket, utc_now() + LATER).uploads
    with database.transaction() as listing:
        assert key not in stored_before(backups_bucket, utc_now() + LATER, listing).uploads
        assert uploads_restoring(listing) == frozenset({upload_id})
        with database.transaction() as requesting:
            requesting.execute(text("SET LOCAL lock_timeout = '300ms'"))
            requesting.execute(select(func.pg_advisory_xact_lock(RESTORE_LOCK)))
