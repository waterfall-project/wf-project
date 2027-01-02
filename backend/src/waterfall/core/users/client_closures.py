# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The clients of the contract an account withdrew its agreement from (US-5280, WF-SEC-0020).

Where ``sessions_closed_at`` closes every session of an account at once, a closure closes those of
one client: the moment of the withdrawal, kept by account and by client. What it refuses, a token
issued before it, is judged by the API (``refusal_of``); the agreement itself is the identity
provider's.
"""

from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from waterfall.core.users.tables import UserClientClosure

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session


def read_client_closure(session: Session, user_id: UUID, client_id: str) -> datetime | None:
    """Read when an account last withdrew its agreement from a client, ``None`` if it never did.

    Read at every request, by the key of the table.
    """
    return session.scalar(
        select(UserClientClosure.closed_at).where(
            UserClientClosure.user_account_id == user_id, UserClientClosure.client_id == client_id
        )
    )


def note_client_closed(session: Session, user_id: UUID, client_id: str, at: datetime) -> None:
    """Note that an account withdrew its agreement from a client at ``at``, unless later already.

    Not a change of the account, whose version and audit columns do not move. Two withdrawals at
    once keep the later moment, whichever writes last.
    """
    noted = insert(UserClientClosure).values(
        user_account_id=user_id, client_id=client_id, closed_at=at
    )
    session.execute(
        noted.on_conflict_do_update(
            index_elements=[UserClientClosure.user_account_id, UserClientClosure.client_id],
            set_={
                "closed_at": func.greatest(UserClientClosure.closed_at, noted.excluded.closed_at)
            },
        )
    )
