# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The avatar of the account an ``ActorRef`` names (US-5490, contract 1.11.0, #6575).

The author of a row, by the columns of audit of the accounts and of the roles — the two paths of
``Author``, by the page and one by one —, and the author of an inscription of the journal, which
is named without it. Every answer is checked against the contract.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import pytest
from access_rows import account, anonymized_account, role
from avatar_images import PNG
from realm import KEY
from support import bearer
from test_audit_consultation import CLAIRE, Written, write

from waterfall.platform.audit import AuditActor

if TYPE_CHECKING:
    from uuid import UUID

    from realm import TestRealm
    from support import ContractClient

    from waterfall.platform.database import Database

USERS = "/api/v1/users"
ROLES = "/api/v1/access-roles"
EVENTS = "/api/v1/audit-events"
SUBJECT = "subject-actor-avatar"
READS = ("users.read", "access_roles.read", "audit_log.read")
PLATFORM = {"kind": "platform"}


@pytest.fixture
def reader(database: Database, realm: TestRealm) -> dict[str, str]:
    """Write an account that reads the accounts, the roles and the journal; give its header."""
    held = role(database, "Lecture", permissions=READS)
    account(database, "Roux", "Inès", roles=(held,), idp_subject=SUBJECT)
    return bearer(realm.token(SUBJECT, KEY))


@pytest.fixture
def authors(database: Database) -> dict[str, UUID]:
    """Write three accounts: one with an avatar replaced since, one without, one anonymised."""
    held = {"avatar": PNG, "avatar_media_type": "image/png", "avatar_version": 3}
    return {
        "held": account(database, "Moreau", "Alix", **held),
        "none": account(database, "Petit", "Lucas"),
        "anonymised": anonymized_account(database, avatar_version=2),
    }


def named(authors: dict[str, UUID]) -> dict[str, dict[str, Any]]:
    """Give each author as the contract names it."""
    said: dict[str, tuple[str | None, bool, int]] = {
        "held": ("Alix Moreau", True, 3),
        "none": ("Lucas Petit", False, 0),
        "anonymised": (None, False, 2),
    }
    return {
        key: {
            "kind": "user",
            "user_id": str(authors[key]),
            "display_name": name,
            "has_avatar": has_avatar,
            "avatar_version": version,
        }
        for key, (name, has_avatar, version) in said.items()
    }


def items(api: ContractClient, headers: dict[str, str], path: str) -> list[dict[str, Any]]:
    """Read a list whole, under ``items`` or bare."""
    response = api.get(path, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    return body["items"] if isinstance(body, dict) else body


@pytest.mark.story("US-5490")
def test_the_author_of_a_row_carries_its_avatar_and_the_platform_none(
    api: ContractClient, database: Database, reader: dict[str, str], authors: dict[str, UUID]
) -> None:
    # [US-5490] « `ActorRef` porte `has_avatar` et `avatar_version` pour un compte, comme
    # `UserAccount` et `Contributor` ; la plateforme, qui n'est pas un compte, n'en porte pas. »
    # An anonymised account has no avatar, and the version of its avatar stays (#7348).
    for key, author in authors.items():
        account(database, key, "Écrit", email=f"{key}@example.org", created_by=author)
        role(database, key, author=author)
    expected = named(authors)
    users = {row["last_name"]: row for row in items(api, reader, USERS)}
    roles = {row["label"]: row for row in items(api, reader, ROLES)}
    for key in authors:
        assert users[key]["audit"]["created_by"] == expected[key]
        assert users[key]["audit"]["updated_by"] == PLATFORM
        assert roles[key]["audit"]["created_by"] == expected[key]
        assert roles[key]["audit"]["updated_by"] == expected[key]
    # The same avatar as the reading of the account itself.
    own = users["Moreau"]
    assert (own["has_avatar"], own["avatar_version"]) == (True, 3)


@pytest.mark.story("US-5490")
def test_the_author_of_an_inscription_carries_the_avatar_of_its_account_today(
    api: ContractClient, database: Database, reader: dict[str, str], authors: dict[str, UUID]
) -> None:
    # [US-5490] The same criterion, in the journal, whose inscription keeps the name alone: the
    # avatar is the one of the account today. An account the service no longer holds, as after a
    # restoration (Claire Martin, never written here), has none.
    actors = {
        "held": AuditActor(authors["held"], "Alix Moreau"),
        "none": AuditActor(authors["none"], "Lucas Petit"),
        "anonymised": AuditActor(authors["anonymised"], None),
        "gone": CLAIRE,
        "platform": None,
    }
    at = datetime(2026, 10, 1, 9, tzinfo=UTC)
    params = {"permissions": ["audit_log.read"]}
    write(
        database,
        tuple(
            Written(at, actor, "access_role_create", "access_role", key, "req-a", params=params)
            for key, actor in actors.items()
        ),
    )
    found = {event["object"]["label"]: event["actor"] for event in items(api, reader, EVENTS)}
    gone = {
        "kind": "user",
        "user_id": str(CLAIRE.user_id),
        "display_name": "Claire Martin",
        "has_avatar": False,
        "avatar_version": 0,
    }
    assert found == {**named(authors), "gone": gone, "platform": PLATFORM}
