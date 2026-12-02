# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The indicators of a project and its lifecycle lose their permission to write: migration 0061.

The migration takes ``project_indicators.write`` and ``lifecycle.write`` out of the roles that
grant them, then out of the catalogue, the permissions after each moving up so that the positions
follow one another; no other grant changes, and the journal of audit keeps its inscriptions. The
descent puts the two back at their place and gives them to no role.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from sqlalchemy import insert, select

from waterfall.core.access_roles.tables import AccessRole, AccessRolePermission, Permission
from waterfall.migrations.runner import downgrade, upgrade
from waterfall.platform.audit import AuditEntry

if TYPE_CHECKING:
    from sqlalchemy import Engine

WITHDRAWN = ("project_indicators.write", "lifecycle.write")
MOMENT = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
# The roles of an installation before the migration: the project manager delivered, a role composed
# of one of the two, a deleted one, and one that holds neither.
HOLDING = {
    "Chef de projet": (
        "project_indicators.read",
        "project_indicators.write",
        "lifecycle.read",
        "lifecycle.write",
        "project_exit",
    ),
    "Pilotage": ("planning.read", "lifecycle.write"),
    "Supprimé": ("project_indicators.write",),
    "Manager": ("project_indicators.read", "lifecycle.read", "all_projects_read"),
}

type Catalogue = list[tuple[str, str, str | None, int]]
type Grants = set[tuple[str, str]]


def catalogue_and_grants(engine: Engine) -> tuple[Catalogue, Grants]:
    """Give the catalogue in its order, with each position, and each role's label with a code."""
    with engine.connect() as connection:
        catalogue = connection.execute(
            select(
                Permission.code, Permission.kind, Permission.fbs_code, Permission.position
            ).order_by(Permission.position)
        ).all()
        grants = connection.execute(
            select(AccessRole.label, Permission.code)
            .join(AccessRolePermission, AccessRolePermission.access_role_id == AccessRole.id)
            .join(Permission, Permission.id == AccessRolePermission.permission_id)
        ).all()
    rows = [(code, kind, fbs_code, position) for code, kind, fbs_code, position in catalogue]
    return rows, {(label, code) for label, code in grants}


def journal(engine: Engine) -> list[tuple[str, dict[str, object]]]:
    """Give the action and the parameters of each inscription of the journal."""
    with engine.connect() as connection:
        rows = connection.execute(
            select(AuditEntry.action, AuditEntry.params).order_by(AuditEntry.correlation_id)
        ).all()
    return [(action, params) for action, params in rows]


@pytest.mark.story("US-3530")
def test_the_two_permissions_to_write_leave_the_roles_and_the_catalogue_and_come_back_to_none(
    empty_engine: Engine,
) -> None:
    # « une migration retire les deux permissions du catalogue et des rôles qui les portent, rôle
    # « chef de projet » livré compris ; aucun autre droit d'aucun compte ne change, et le journal
    # d'audit garde ses inscriptions passées. »
    upgrade(empty_engine, "0060")
    with empty_engine.begin() as connection:
        ids = dict(connection.execute(select(Permission.code, Permission.id)).all())
        for index, (label, codes) in enumerate(HOLDING.items()):
            role_id = uuid4()
            connection.execute(
                insert(AccessRole).values(
                    id=role_id,
                    label=label,
                    is_predefined=label in {"Chef de projet", "Manager"},
                    deleted_at=MOMENT if label == "Supprimé" else None,
                    created_at=MOMENT,
                    updated_at=MOMENT,
                )
            )
            connection.execute(
                insert(AccessRolePermission),
                [{"access_role_id": role_id, "permission_id": ids[code]} for code in codes],
            )
            connection.execute(
                insert(AuditEntry).values(
                    id=uuid4(),
                    occurred_at=MOMENT,
                    actor_user_id=None,
                    actor_display_name=None,
                    action="access_role_create",
                    object_kind="access_role",
                    object_id=role_id,
                    object_label=label,
                    params={"permissions": list(codes)},
                    correlation_id=f"catalogue-{index}",
                )
            )
    before, granted = catalogue_and_grants(empty_engine)
    inscribed = journal(empty_engine)
    upgrade(empty_engine, "0061")
    catalogue, grants = catalogue_and_grants(empty_engine)
    # The others keep their order and their kind; each moves up as many places as were withdrawn
    # before it, so that the two gaps close.
    kept = [row for row in before if row[0] not in WITHDRAWN]
    assert [row[:3] for row in catalogue] == [row[:3] for row in kept]
    moved = {
        code: position - sum(1 for row in before if row[0] in WITHDRAWN and row[3] < position)
        for code, _, _, position in kept
    }
    assert {code: position for code, _, _, position in catalogue} == moved
    lifecycle = [code for code, _, fbs_code, _ in catalogue if fbs_code in {"FBS-4.8", "FBS-4.9"}]
    assert lifecycle == ["project_indicators.read", "lifecycle.read"]
    # The grants of the two go, every other one stays.
    assert grants == {grant for grant in granted if grant[1] not in WITHDRAWN}
    assert journal(empty_engine) == inscribed
    # The descent puts the catalogue back, positions included, and gives the two to no role.
    downgrade(empty_engine, "0060")
    assert catalogue_and_grants(empty_engine) == (before, grants)
    assert journal(empty_engine) == inscribed
    # And up again: the catalogue and the grants of the first rise.
    upgrade(empty_engine, "0061")
    assert catalogue_and_grants(empty_engine) == (catalogue, grants)
