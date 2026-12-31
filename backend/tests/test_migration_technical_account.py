# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5290] The technical account in the table of the accounts: migration 0086 (WF-ADM-0210).

The accounts already there keep every value, the schema admits a technical one, the code before the
migration goes on writing on it, the step that takes the lock of the table is refused rather than
awaited, and the descent gives back the schema before — unless a technical account is attached.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, insert, select, text
from sqlalchemy.exc import IntegrityError
from support import RefusalClock, raw_account

from waterfall.core.users.tables import UserAccount
from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from sqlalchemy import Connection, Engine

pytestmark = pytest.mark.story("US-5290")

ROWS = text("SELECT * FROM user_account ORDER BY id")
SCHEMA = text(
    "SELECT conname, pg_get_constraintdef(oid), convalidated FROM pg_constraint "
    "WHERE conrelid = 'user_account'::regclass "
    "UNION ALL SELECT indexname, indexdef, true FROM pg_indexes WHERE tablename = 'user_account' "
    "UNION ALL SELECT column_name, data_type, true FROM information_schema.columns "
    "WHERE table_name = 'user_account' ORDER BY 1, 2"
)
NOBODY = {"last_name": None, "first_name": None, "email": None}
FORGOTTEN = {**NOBODY, "state": "deactivated", "anonymized_at": func.now()}


def an_account(connection: Connection, **columns: object) -> UUID:
    """Write an account by hand, without the label unless it is given; give its identifier."""
    row = raw_account(**{"email": f"{uuid4().hex}@example.org", **columns})
    connection.execute(insert(UserAccount).values(**row))
    return UUID(str(row["id"]))


def test_the_accounts_there_keep_every_value_and_the_descent_gives_back_the_schema_before(
    empty_engine: Engine,
) -> None:
    upgrade(empty_engine, "0085")
    with empty_engine.begin() as connection:
        an_account(connection, lock_version=3)
        an_account(connection, origin="directory", avatar=b"x", avatar_media_type="image/png")
        an_account(connection, origin="identity_provider", state="deactivated")
        an_account(connection, **FORGOTTEN)
    with empty_engine.connect() as connection:
        before = [dict(row) for row in connection.execute(ROWS).mappings()]
        schema = connection.execute(SCHEMA).all()
    upgrade(empty_engine, "0086")
    with empty_engine.connect() as connection:
        after = [dict(row) for row in connection.execute(ROWS).mappings()]
        assert all(validated for _, _, validated in connection.execute(SCHEMA))
    assert after == [{**row, "label": None} for row in before]
    downgrade(empty_engine, "0085")
    with empty_engine.connect() as connection:
        assert [dict(row) for row in connection.execute(ROWS).mappings()] == before
        assert connection.execute(SCHEMA).all() == schema


def test_the_descent_is_refused_while_a_technical_account_is_attached(
    empty_engine: Engine,
) -> None:
    upgrade(empty_engine, "0086")
    with empty_engine.begin() as connection:
        an_account(connection, **NOBODY, origin="technical", label="Import")
    with pytest.raises(IntegrityError, match="ck_user_account_origin_known"):
        downgrade(empty_engine, "0085")
    with empty_engine.connect() as connection:
        assert connection.scalars(select(UserAccount.label)).all() == ["Import"]


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_table_read_refuses_the_lock_and_the_step_is_tried_again(
    empty_engine: Engine, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = RefusalClock(monkeypatch, ("0086_technical_account.py",), stop_after=3)
    upgrade(empty_engine, "0085")
    caplog.set_level("WARNING")
    with ThreadPoolExecutor(1) as pool, clock:
        with empty_engine.connect() as reading, reading.begin():
            reading.execute(select(UserAccount.id)).all()
            migrating = pool.submit(upgrade, empty_engine, "0086")
            assert clock.reached.wait(60)
        clock.gate.set()
        migrating.result(timeout=60)
    (refused,) = [each for each in caplog.messages if "lock refused" in each]
    assert "table user_account" in refused
    with empty_engine.connect() as connection:
        assert connection.execute(select(UserAccount.label)).all() == []


def test_a_migration_stopped_before_its_validation_is_run_again(empty_engine: Engine) -> None:
    # The first step is committed by the validation that follows it: stopped there, the version is
    # still the one before, and what the step wrote is found by the run after.
    upgrade(empty_engine, "0086")
    with empty_engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = '0085'"))
    upgrade(empty_engine, "0086")
    with empty_engine.connect() as connection:
        assert all(validated for _, _, validated in connection.execute(SCHEMA))
