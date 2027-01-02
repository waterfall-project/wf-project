# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5310] [US-5320] The client and its reference in the journal and the tasks: 0088 to 0090.

The inscriptions and the tasks already there keep every value and receive neither, the code
before the migrations goes on writing on the schema, the step that takes the lock of a table is
refused rather than awaited, and the descent gives back the schema before.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING
from uuid import uuid4

import psycopg
import pytest
from sqlalchemy import func, literal_column, select, table, text
from sqlalchemy.exc import IntegrityError
from support import RefusalClock

from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from sqlalchemy import Engine

pytestmark = [pytest.mark.story("US-5310"), pytest.mark.story("US-5320")]

BEFORE, JOURNAL, TASKS, REFERENCES = "0087", "0088", "0089", "0090"
# As the code before the migrations writes them: without the columns they add.
INSCRIPTION = text(
    "INSERT INTO audit_entry (id, occurred_at, actor_user_id, actor_display_name, action, "
    "object_kind, object_id, object_label, params, correlation_id) VALUES (:id, now(), :actor, "
    "'Claire Martin', 'access_role_create', 'access_role', :id, 'Auditeur', '{}', 'req-1')"
)
TASK = text(
    "INSERT INTO background_task (id, kind, status, progress, payload, correlation_id, attempts, "
    "submitted_at) VALUES (:id, 'identity_sync', 'queued', 0, '{}', 'req-1', 0, now())"
)
SCHEMA = text(
    "SELECT conname, pg_get_constraintdef(oid), convalidated FROM pg_constraint "
    "WHERE conrelid IN ('audit_entry'::regclass, 'background_task'::regclass) "
    "UNION ALL SELECT indexname, indexdef, indisvalid FROM pg_indexes "
    "JOIN pg_index ON indexrelid = indexname::regclass "
    "WHERE tablename IN ('audit_entry', 'background_task') "
    "UNION ALL SELECT table_name || '.' || column_name, data_type, true "
    "FROM information_schema.columns WHERE table_name IN ('audit_entry', 'background_task') "
    "ORDER BY 1, 2"
)


def write(engine: Engine) -> None:
    """Write an inscription and a task as the code before the migrations does."""
    with engine.begin() as connection:
        connection.execute(INSCRIPTION, {"id": uuid4(), "actor": uuid4()})
        connection.execute(TASK, {"id": uuid4()})


def rows(engine: Engine, name: str) -> list[dict[str, object]]:
    """Read a table whole."""
    whole = select(func.to_jsonb(literal_column(name))).select_from(table(name))
    with engine.connect() as connection:
        return list(connection.scalars(whole))


def test_what_is_there_receives_no_client_and_the_descent_gives_back_the_schema_before(
    empty_engine: Engine,
) -> None:
    upgrade(empty_engine, BEFORE)
    write(empty_engine)
    journal, tasks = rows(empty_engine, "audit_entry"), rows(empty_engine, "background_task")
    with empty_engine.connect() as connection:
        schema = connection.execute(SCHEMA).all()
    upgrade(empty_engine, REFERENCES)
    without = {"client_id": None, "client_reference": None}
    assert rows(empty_engine, "audit_entry") == [{**row, **without} for row in journal]
    assert rows(empty_engine, "background_task") == [
        {**row, "requested_client": None, "requested_reference": None} for row in tasks
    ]
    with empty_engine.connect() as connection:
        assert all(valid for _, _, valid in connection.execute(SCHEMA))
    downgrade(empty_engine, BEFORE)
    assert rows(empty_engine, "audit_entry") == journal
    assert rows(empty_engine, "background_task") == tasks
    with empty_engine.connect() as connection:
        assert connection.execute(SCHEMA).all() == schema


@pytest.mark.requirement("WF-SEC-0030-A")
def test_an_inscription_made_before_the_client_is_never_given_one(empty_engine: Engine) -> None:
    # Whoever asks, the owner of the tables included: the trigger, written before the column,
    # compares the whole row.
    upgrade(empty_engine, BEFORE)
    write(empty_engine)
    upgrade(empty_engine, JOURNAL)
    before = rows(empty_engine, "audit_entry")
    for statement in ("UPDATE audit_entry SET client_id = 'front'", "DELETE FROM audit_entry"):
        with pytest.raises(IntegrityError) as raised, empty_engine.begin() as connection:
            connection.execute(text(statement))
        assert isinstance(raised.value.orig, psycopg.errors.RestrictViolation)
    assert rows(empty_engine, "audit_entry") == before


@pytest.mark.requirement("WF-DAT-0140-A")
def test_the_code_before_the_migrations_goes_on_writing_on_their_schema(
    empty_engine: Engine,
) -> None:
    upgrade(empty_engine, REFERENCES)
    write(empty_engine)
    [inscribed], [asked] = (rows(empty_engine, each) for each in ("audit_entry", "background_task"))
    assert (inscribed["client_id"], inscribed["client_reference"]) == (None, None)
    assert (asked["requested_client"], asked["requested_reference"]) == (None, None)


@pytest.mark.requirement("WF-DAT-0140-A")
@pytest.mark.parametrize(
    "migration",
    [
        (BEFORE, JOURNAL, "0088_audit_entry_client.py", "audit_entry"),
        (JOURNAL, TASKS, "0089_background_task_client.py", "background_task"),
        (TASKS, REFERENCES, "0090_background_task_reference.py", "background_task"),
    ],
    ids=["the journal", "the tasks", "the references of the tasks"],
)
def test_a_table_read_refuses_the_lock_and_the_step_is_tried_again(
    empty_engine: Engine,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    migration: tuple[str, str, str, str],
) -> None:
    before, after, file, name = migration
    clock = RefusalClock(monkeypatch, (file,), stop_after=3)
    upgrade(empty_engine, before)
    caplog.set_level("WARNING")
    with ThreadPoolExecutor(1) as pool, clock:
        with empty_engine.connect() as reading, reading.begin():
            reading.execute(select(func.count()).select_from(table(name))).all()
            migrating = pool.submit(upgrade, empty_engine, after)
            assert clock.reached.wait(60)
        clock.gate.set()
        migrating.result(timeout=60)
    (refused,) = [each for each in caplog.messages if "lock refused" in each]
    assert f"table {name}" in refused


@pytest.mark.parametrize(
    ("before", "after"), [(BEFORE, JOURNAL), (JOURNAL, TASKS), (TASKS, REFERENCES)]
)
def test_a_migration_stopped_before_its_end_is_run_again(
    empty_engine: Engine, before: str, after: str
) -> None:
    # The first step is committed by what follows it out of the transaction: stopped there, the
    # version is still the one before, and what was written is found by the run after.
    upgrade(empty_engine, after)
    with empty_engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = :to"), {"to": before})
    upgrade(empty_engine, after)
    with empty_engine.connect() as connection:
        assert all(valid for _, _, valid in connection.execute(SCHEMA))
