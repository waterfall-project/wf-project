# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The moment an account first signed in, and the accounts there before it: migration 0059.

The migration adds ``user_account.first_signed_in_at`` and fills it for the accounts that left a
trace — the author of an inscription of the journal, at its earliest one; an account of origin
``identity_provider``, at its creation; the earlier of the two —, moving neither their version nor
their date of change. The others, and an account whose sessions were closed alone, stay null. The
descent drops the column.
"""

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from sqlalchemy import insert, text
from support import raw_account

from waterfall.core.users.tables import UserAccount
from waterfall.migrations.runner import downgrade, upgrade
from waterfall.platform.audit import AuditEntry

if TYPE_CHECKING:
    from sqlalchemy import Connection, Engine

CREATED = datetime(2026, 10, 1, tzinfo=UTC)
CHANGED = datetime(2026, 10, 5, tzinfo=UTC)
FIRST = datetime(2026, 10, 2, 9, 0, tzinfo=UTC)
COLUMN = text(
    "SELECT count(*) FROM information_schema.columns"
    " WHERE table_name = 'user_account' AND column_name = 'first_signed_in_at'"
)
READ = text("SELECT first_signed_in_at, lock_version, updated_at FROM user_account WHERE id = :id")


def an_account(connection: Connection, **columns: object) -> UUID:
    """Write an account as the schema before the migration holds it; give its identifier."""
    row = raw_account(
        email=f"{uuid4().hex}@example.org", lock_version=3, updated_at=CHANGED, **columns
    )
    connection.execute(insert(UserAccount).values(**row))
    return UUID(str(row["id"]))


def an_entry(connection: Connection, actor: UUID | None, at: datetime) -> None:
    """Inscribe a change of an account in the journal, by ``actor`` (the platform if ``None``)."""
    connection.execute(
        insert(AuditEntry).values(
            id=uuid4(),
            occurred_at=at,
            actor_user_id=actor,
            actor_display_name=None if actor is None else "Claire Martin",
            action="user_update",
            object_kind="user",
            object_id=uuid4(),
            object_label="Inès Roux",
            params={},
            correlation_id="first-sign-in",
        )
    )


@pytest.mark.story("US-3550")
def test_the_accounts_that_left_a_trace_are_taken_as_signed_in_and_no_other(
    empty_engine: Engine,
) -> None:
    # « sur une installation existante, les comptes qui se sont déjà connectés avant la migration
    # sont tenus pour tels, de sorte qu'aucune installation ne se retrouve sans administrateur
    # compté » : an author of the journal, at its earliest inscription; a person relayed by an
    # external provider, at her account's creation, born of a sign-in; the earlier of the two.
    upgrade(empty_engine, "0058")
    with empty_engine.begin() as connection:
        author = an_account(connection)
        relayed = an_account(connection, origin="identity_provider")
        relayed_author = an_account(connection, origin="identity_provider")
        directory = an_account(connection, origin="directory")
        # Signed out, or deactivated: the closing of the sessions is no trace of a sign-in.
        closed = an_account(connection, sessions_closed_at=FIRST)
        for actor, at in (
            (author, FIRST + timedelta(days=3)),
            (author, FIRST),
            (author, FIRST + timedelta(days=1)),
            (relayed_author, CREATED - timedelta(days=1)),
            (None, FIRST - timedelta(days=9)),
        ):
            an_entry(connection, actor, at)
    upgrade(empty_engine, "0059")
    with empty_engine.connect() as connection:
        found = {
            user_id: tuple(connection.execute(READ, {"id": user_id}).one())
            for user_id in (author, relayed, relayed_author, directory, closed)
        }
    assert found == {
        author: (FIRST, 3, CHANGED),
        relayed: (CREATED, 3, CHANGED),
        relayed_author: (CREATED - timedelta(days=1), 3, CHANGED),
        directory: (None, 3, CHANGED),
        closed: (None, 3, CHANGED),
    }


@pytest.mark.story("US-3550")
def test_the_descent_drops_the_moment_of_the_first_sign_in(empty_engine: Engine) -> None:
    upgrade(empty_engine, "0059")
    with empty_engine.connect() as connection:
        assert connection.scalar(COLUMN) == 1
    downgrade(empty_engine, "0058")
    with empty_engine.connect() as connection:
        assert connection.scalar(COLUMN) == 0
    upgrade(empty_engine, "0059")
    with empty_engine.connect() as connection:
        assert connection.scalar(COLUMN) == 1
