# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The two codes the catalogue no longer holds: ``project_indicators.write``, ``lifecycle.write``.

The specification 1.0.7 gives the indicators of a project (FBS-4.8) and its lifecycle (FBS-4.9) the
permission to consult alone (WF-ADM-0100): migration ``0061`` withdraws the two from the roles and
from the catalogue (#3975; EP-29, US-3530). A role is no longer composed with them, as with any code
unknown to the catalogue, and the journal of audit still serves the inscriptions written before,
which may cite them (``RetiredPermissionCode``). Every answer is checked against the contract.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from access_rows import role
from realm import KEY, TestRealm
from sqlalchemy import insert, select
from support import ContractClient, bearer, raw_account

from waterfall.api.contract.models import PermissionCode, RetiredPermissionCode
from waterfall.core.access_roles.predefined import CONSULTATION, MANAGER, PROJECT_MANAGER
from waterfall.core.access_roles.tables import AccessRole
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import AuditEntry

if TYPE_CHECKING:
    from waterfall.platform.database import Database

PERMISSIONS = "/api/v1/permissions"
ROLES = "/api/v1/access-roles"
EVENTS = "/api/v1/audit-events"
SUBJECT = "5b0c7e21-9d3f-4a6e-8c14-2f7a9b3d6e05"
CALLER = UUID("0192a1b2-0000-7000-8000-0000000035a0")
CALLER_ROLE = "Habilitations de l'appelant"
WITHDRAWN = ("project_indicators.write", "lifecycle.write")
# The moment of an inscription written before the withdrawal.
BEFORE = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


@pytest.fixture
def headers(database: Database, realm: TestRealm) -> dict[str, str]:
    """Write the caller, who consults and changes the roles and reads the journal; its header."""
    with database.transaction() as session:
        session.execute(
            insert(UserAccount).values(
                **raw_account(
                    id=CALLER, idp_subject=SUBJECT, first_name="Camille", email="c@example.org"
                )
            )
        )
    role(
        database,
        CALLER_ROLE,
        permissions=("access_roles.read", "access_roles.write", "audit_log.read"),
        holders=(CALLER,),
    )
    return bearer(realm.token(SUBJECT, KEY))


def refusal(response: Any) -> tuple[int, str, list[dict[str, Any]]]:
    """Give the status, the code and the fields of a refusal."""
    body = response.json()
    return response.status_code, body["code"], body.get("fields", [])


def inscriptions(database: Database) -> list[AuditEntry]:
    """Read the inscriptions of the journal of audit."""
    with database.transaction() as session:
        entries = session.scalars(select(AuditEntry)).all()
        session.expunge_all()
    return list(entries)


@pytest.mark.requirement("WF-ADM-0100-A")
def test_the_catalogue_gives_the_indicators_and_the_lifecycle_the_permission_to_consult_alone(
    api: ContractClient, headers: dict[str, str]
) -> None:
    # « … ou par la seule permission de consulter pour FBS-1.3, FBS-1.5, FBS-2.1 à FBS-2.7,
    # FBS-4.8 et FBS-4.9. » : ``lifecycle.write`` and ``project_indicators.write`` are no longer
    # codes of the catalogue, neither served nor in the contract's enumeration.
    response = api.get(PERMISSIONS, headers=headers)
    assert response.status_code == 200
    served: dict[str, list[str]] = {}
    for entry in response.json():
        if entry["fbs_code"] in {"FBS-4.8", "FBS-4.9"}:
            served.setdefault(entry["fbs_code"], []).append(entry["code"])
    assert served == {"FBS-4.8": ["project_indicators.read"], "FBS-4.9": ["lifecycle.read"]}
    assert not set(WITHDRAWN) & {entry["code"] for entry in response.json()}
    assert not set(WITHDRAWN) & set(PermissionCode)
    assert set(RetiredPermissionCode) == set(WITHDRAWN)


@pytest.mark.story("US-3530")
@pytest.mark.parametrize("withdrawn", WITHDRAWN)
def test_a_role_is_not_created_with_a_code_withdrawn_from_the_catalogue(
    api: ContractClient, database: Database, headers: dict[str, str], withdrawn: str
) -> None:
    # « createAccessRole et updateAccessRole refusent ces deux codes comme tout code inconnu du
    # catalogue. » : the field of the code is named, nothing is written nor inscribed.
    sent: dict[str, object] = {"label": "Pilotage", "permissions": ["planning.read", withdrawn]}
    assert refusal(api.post(ROLES, headers=headers, json=sent)) == (
        422,
        "VALIDATION_FAILED",
        [{"pointer": "/permissions/1", "code": "VALIDATION_FAILED"}],
    )
    with database.transaction() as session:
        assert session.scalars(select(AccessRole.label)).all() == [CALLER_ROLE]
    assert inscriptions(database) == []


@pytest.mark.story("US-3530")
@pytest.mark.parametrize("withdrawn", WITHDRAWN)
def test_a_role_is_not_changed_to_a_code_withdrawn_from_the_catalogue(
    api: ContractClient, database: Database, headers: dict[str, str], withdrawn: str
) -> None:
    changed = role(database, "Pilotage", permissions=("planning.read",))
    sent: dict[str, object] = {
        "label": "Pilotage",
        "permissions": [withdrawn, "planning.read"],
        "lock_version": 0,
    }
    assert refusal(api.patch(f"{ROLES}/{changed}", headers=headers, json=sent)) == (
        422,
        "VALIDATION_FAILED",
        [{"pointer": "/permissions/0", "code": "VALIDATION_FAILED"}],
    )
    body = api.get(f"{ROLES}/{changed}", headers=headers).json()
    assert (body["permissions"], body["lock_version"]) == (["planning.read"], 0)
    assert inscriptions(database) == []


@pytest.mark.story("US-3530")
def test_the_journal_serves_the_inscriptions_that_cite_a_code_withdrawn_since(
    api: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    # « le journal d'audit garde ses inscriptions passées » : a role created and changed before
    # the withdrawal is still read as it was inscribed, the two codes cited.
    created = {"permissions": ["planning.read", "project_indicators.write", "lifecycle.write"]}
    changed = {"permissions_granted": ["lifecycle.write"], "permissions_withdrawn": []}
    with database.transaction() as session:
        for minute, (action, params) in enumerate(
            [("access_role_create", created), ("access_role_update", changed)]
        ):
            session.execute(
                insert(AuditEntry).values(
                    id=uuid4(),
                    occurred_at=BEFORE.replace(minute=minute),
                    actor_user_id=CALLER,
                    actor_display_name="Camille Martin",
                    action=action,
                    object_kind="access_role",
                    object_id=uuid4(),
                    object_label="Pilotage",
                    params=params,
                    correlation_id=f"withdrawn-{minute}",
                )
            )
    response = api.get(
        EVENTS, headers=headers, params={"sort_by": "occurred_at", "sort_order": "asc"}
    )
    assert response.status_code == 200
    assert [event["params"] for event in response.json()["items"]] == [created, changed]


@pytest.mark.story("US-3530")
def test_the_predefined_roles_consult_the_indicators_and_lifecycle_and_declare_an_exit() -> None:
    # « une migration retire les deux permissions du catalogue et des rôles qui les portent, rôle
    # « chef de projet » livré compris » : a role the bootstrap writes holds neither; « la
    # déclaration d'une sortie reste sous project_exit, inchangée ».
    assert {"project_indicators.read", "lifecycle.read", "project_exit"} <= set(PROJECT_MANAGER)
    assert {"project_indicators.read", "lifecycle.read"} <= set(MANAGER)
    assert not set(WITHDRAWN) & (set(PROJECT_MANAGER) | set(MANAGER) | set(CONSULTATION))
