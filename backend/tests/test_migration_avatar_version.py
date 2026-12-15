# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4600] The version of the avatar of an account: migration 0075 (#6255, #4322).

The column is born at 0 for an account without an avatar and at 1 for one that holds an avatar, so
that a version is never taken twice for two images; the filling moves neither the counter of the
account nor its date of change. The check refuses a negative version, an account the code before
the migration writes lands at 0, and the descent drops the column and the check.
"""

import importlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from sqlalchemy import insert, select, text, update
from sqlalchemy.exc import IntegrityError
from support import RefusalClock, raw_account

from waterfall.core.users.tables import UserAccount
from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from sqlalchemy import Connection, Engine

CHANGED = datetime(2026, 10, 5, tzinfo=UTC)
CHECK = "ck_user_account_avatar_version_not_negative"
COLUMN = text(
    "SELECT count(*) FROM information_schema.columns "
    "WHERE table_name = 'user_account' AND column_name = 'avatar_version'"
)
CONSTRAINT = text(
    "SELECT convalidated FROM pg_constraint WHERE conrelid = 'user_account'::regclass "
    "AND conname = :name"
)
READ = text("SELECT avatar_version, lock_version, updated_at FROM user_account WHERE id = :id")


def an_account(connection: Connection, **columns: object) -> UUID:
    """Write an account as the schema before the migration holds it; give its identifier."""
    row = raw_account(
        email=f"{uuid4().hex}@example.org", lock_version=3, updated_at=CHANGED, **columns
    )
    connection.execute(insert(UserAccount).values(**row))
    return UUID(str(row["id"]))


@pytest.mark.story("US-4600")
def test_an_avatar_held_is_born_at_version_1_no_other_account_moves_and_the_descent_drops_it(
    empty_engine: Engine,
) -> None:
    # [US-4600] « avatar_version, entier, 0 par défaut » : an account that holds an avatar takes 1,
    # the version the code before answered for one held, the others 0, and the counter and the
    # date of change of each stay; the check is validated; the descent drops the column.
    upgrade(empty_engine, "0074")
    with empty_engine.begin() as connection:
        held = an_account(connection, avatar=b"x", avatar_media_type="image/png")
        without = an_account(connection)
    upgrade(empty_engine, "0075")
    with empty_engine.connect() as connection:
        found = {
            name: tuple(connection.execute(READ, {"id": user_id}).one())
            for name, user_id in (("held", held), ("without", without))
        }
        assert connection.execute(CONSTRAINT, {"name": CHECK}).scalar_one() is True
    assert found == {"held": (1, 3, CHANGED), "without": (0, 3, CHANGED)}
    downgrade(empty_engine, "0074")
    with empty_engine.connect() as connection:
        assert connection.execute(COLUMN).scalar_one() == 0
        assert connection.execute(CONSTRAINT, {"name": CHECK}).all() == []


@pytest.mark.story("US-4600")
def test_a_negative_version_is_refused_and_an_account_written_without_one_lands_at_0(
    empty_engine: Engine,
) -> None:
    # [US-4600] « 0 par défaut » : the code before the version inserts without it; the base writes
    # 0, and refuses a version below it, naming the check.
    upgrade(empty_engine)
    with empty_engine.begin() as connection:
        user_id = an_account(connection)
        assert connection.execute(READ, {"id": user_id}).one().avatar_version == 0
    with pytest.raises(IntegrityError, match=CHECK), empty_engine.begin() as connection:
        connection.execute(
            update(UserAccount).where(UserAccount.id == user_id).values(avatar_version=-1)
        )


@pytest.mark.story("US-4600")
def test_the_filling_never_brings_back_to_1_a_version_the_code_after_it_already_advanced(
    empty_engine: Engine,
) -> None:
    # [US-4600] « avancé à chaque écriture » : the filling takes the accounts at version 0 only; a
    # held avatar already at 5 stays at 5, one at 0 takes 1.
    filling = importlib.import_module("waterfall.migrations.versions.0075_avatar_version").FILL
    upgrade(empty_engine)
    with empty_engine.begin() as connection:
        advanced = an_account(connection, avatar=b"x", avatar_media_type="image/png")
        unfilled = an_account(connection, avatar=b"x", avatar_media_type="image/png")
        connection.execute(
            update(UserAccount).where(UserAccount.id == advanced).values(avatar_version=5)
        )
        connection.execute(text(filling))
        found = dict(
            connection.execute(select(UserAccount.id, UserAccount.avatar_version)).all()
        )
    assert found == {advanced: 5, unfilled: 1}


@pytest.mark.story("US-4600")
@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_table_read_while_the_column_is_added_refuses_the_lock_and_the_step_is_tried_again(
    empty_engine: Engine, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4600] No lock that stops the writes is awaited: a reader that holds the table makes the
    # step refuse its exclusive lock, which is written to the log and tried again until it goes.
    clock = RefusalClock(monkeypatch, ("0075_avatar_version.py",), stop_after=3)
    upgrade(empty_engine, "0074")
    caplog.set_level("WARNING")
    with ThreadPoolExecutor(1) as pool:
        with empty_engine.connect() as reading, reading.begin():
            reading.execute(select(UserAccount.id)).all()
            migrating = pool.submit(upgrade, empty_engine, "0075")
            assert clock.reached.wait(60)
        clock.gate.set()
        migrating.result(timeout=60)
    refused = [each for each in caplog.messages if "lock refused" in each]
    assert len(refused) == 1
    assert "user_account" in refused[0]
    assert "refused 1 time(s)" in refused[0]
    with empty_engine.connect() as connection:
        assert connection.execute(COLUMN).scalar_one() == 1
