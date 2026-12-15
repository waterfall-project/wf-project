# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4600] The version of the avatar of an account: migration 0075 (#6255, #4322).

The column is born at 0 for an account without an avatar and at 1 for one that holds an avatar, so
that a version is never taken twice for two images; the filling moves neither the counter of the
account nor its date of change. The check refuses a negative version, an account the code before
the migration writes lands at 0, and the descent drops the column and the check.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from sqlalchemy import insert, text, update
from sqlalchemy.exc import IntegrityError
from support import raw_account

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
