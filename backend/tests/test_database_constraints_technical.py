# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the database itself holds of a technical account, whoever writes it (US-5290, WF-ADM-0210).

A label names it, and it alone, unique whatever its case; it has nothing of a person, and is never
anonymised. The other constraints of the accounts are in ``test_database_constraints.py``.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from test_database_constraints import insert_account, refusal, write_account

if TYPE_CHECKING:
    from waterfall.platform.database import Database

pytestmark = [
    pytest.mark.requirement("WF-ADM-0210-A"),
    pytest.mark.requirement("WF-DAT-0090-A"),
]

TECHNICAL: dict[str, object] = {
    "origin": "technical",
    "label": "Échanges Compta",
    "last_name": None,
    "first_name": None,
    "email": None,
}


def test_two_technical_accounts_with_the_same_label_are_rejected_by_the_database(
    database: Database,
) -> None:
    insert_account(database, **TECHNICAL)
    statement = write_account(**{**TECHNICAL, "label": "ÉCHANGES compta"})
    assert refusal(database, statement) == "uq_user_account_label_lower"


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"label": None}, "label_of_a_technical"),
        (
            {"origin": "local", **dict.fromkeys(("last_name", "first_name", "email"), "x")},
            "label_of_a_technical",
        ),
        ({"label": ""}, "label_length"),
        ({"label": "x" * 101}, "label_length"),
        ({"label": " \t"}, "label_not_blank"),
        ({"last_name": "Martin"}, "identity_unless_anonymized"),
        ({"first_name": "Claire"}, "identity_unless_anonymized"),
        ({"email": "a@example.org"}, "identity_unless_anonymized"),
        (
            {"state": "deactivated", "anonymized_at": datetime(2026, 10, 2, tzinfo=UTC)},
            "technical_not_anonymized",
        ),
        ({"avatar": b"x", "avatar_media_type": "image/png"}, "technical_without_avatar"),
        ({"org_node_id": uuid4()}, "technical_without_org_node"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_the_database_refuses_a_technical_account_that_breaks_a_check(
    database: Database, overrides: dict[str, object], constraint: str
) -> None:
    statement = write_account(**{**TECHNICAL, **overrides})
    assert refusal(database, statement) == f"ck_user_account_{constraint}"
