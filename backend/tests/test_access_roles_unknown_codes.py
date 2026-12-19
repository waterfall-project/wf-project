# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A code of the catalogue the contract of the instance does not know is left out, and journaled.

During an update, the instances of the version in place serve on the schema the next version has
migrated: its catalogue may hold a code a migration of that version added, which the contract of
the instance does not know (#5142). The catalogue is still served, without it. A code withdrawn from
the catalogue (``RetiredPermissionCode``) is another matter, tried by
``test_access_roles_withdrawn_codes``. The roles served, and ``GET /me`` for the holder of a role
that grants such a code (#6786), leave it out and name it in the same way. Every answer is checked
against the contract.
"""

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from access_rows import role
from realm import KEY, TestRealm
from sqlalchemy import delete, func, insert, select
from support import ContractClient, Logs, bearer, raw_account

from waterfall.api.contract.models import PermissionCode
from waterfall.core.access_roles.interface import effective_permissions
from waterfall.core.access_roles.roles import RoleWrite, update_role
from waterfall.core.access_roles.tables import AccessRolePermission, Permission, UserAccessRole
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import Act, AuditEntry
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Iterator

    from sqlalchemy import Engine

    from waterfall.platform.database import Database

PERMISSIONS = "/api/v1/permissions"
SUBJECT = "7c41d2e8-3b5a-4f09-9e62-1d8a4b7c5010"
CALLER = UUID("0192a1b2-0000-7000-8000-000000005010")
# Codes a migration of a later version adds to the catalogue, which this contract does not know.
LATER = ("forecasts.read", "forecasts.write")
UNKNOWN_PERMISSIONS = "access.permissions_unknown"


@pytest.fixture
def headers(database: Database, realm: TestRealm) -> dict[str, str]:
    """Write a caller, who holds no permission: the catalogue asks for none; its header."""
    with database.transaction() as session:
        session.execute(
            insert(UserAccount).values(
                **raw_account(
                    id=CALLER, idp_subject=SUBJECT, first_name="Dominique", email="d@example.org"
                )
            )
        )
    role(database, "Lecture", permissions=("planning.read",), holders=(CALLER,))
    return bearer(realm.token(SUBJECT, KEY))


@pytest.fixture
def later_codes(owner: Engine) -> Iterator[tuple[str, ...]]:
    """Add to the catalogue the codes of a later version, as its migration does; then take them out.

    The migrations fill the catalogue and the tests do not empty it: the rows added here are
    deleted after the test.
    """
    with owner.begin() as connection:
        last = connection.scalar(select(func.max(Permission.position)))
        assert last is not None
        connection.execute(
            insert(Permission),
            [
                {
                    "id": uuid4(),
                    "code": code,
                    "kind": "function_read" if code.endswith(".read") else "function_write",
                    "fbs_code": "FBS-9.1",
                    "position": last + 1 + rank,
                }
                for rank, code in enumerate(LATER)
            ],
        )
    yield LATER
    with owner.begin() as connection:
        later = select(Permission.id).where(Permission.code.in_(LATER))
        connection.execute(
            delete(AccessRolePermission).where(AccessRolePermission.permission_id.in_(later))
        )
        connection.execute(delete(Permission).where(Permission.code.in_(LATER)))


@pytest.mark.story("US-5010")
def test_the_catalogue_is_served_without_the_codes_its_contract_does_not_know_and_names_them(
    api: ContractClient,
    headers: dict[str, str],
    later_codes: tuple[str, ...],
    logs: Logs,
) -> None:
    # « listPermissions répond 200 quand le catalogue de la base porte un code que le contrat de
    # l'instance ne connaît pas ; le code inconnu n'est pas rendu, et un avertissement le nomme au
    # journal (#5142). »
    assert not set(later_codes) & set(PermissionCode)
    response = api.get(PERMISSIONS, headers=headers)
    assert response.status_code == 200
    served = [entry["code"] for entry in response.json()]
    assert set(served) == {code.value for code in PermissionCode}
    assert len(served) == len(set(served))
    (warned,) = logs.named(UNKNOWN_PERMISSIONS)
    assert warned["codes"] == list(later_codes)
    assert warned["level"] == "warning"


@pytest.mark.story("US-5010")
def test_each_reading_of_the_catalogue_names_the_unknown_codes_once(
    api: ContractClient,
    headers: dict[str, str],
    later_codes: tuple[str, ...],
    logs: Logs,
) -> None:
    # One warning per reading, which names every unknown code; none when the catalogue holds only
    # codes the contract knows.
    for _ in range(2):
        assert api.get(PERMISSIONS, headers=headers).status_code == 200
    assert [each["codes"] for each in logs.named(UNKNOWN_PERMISSIONS)] == [list(later_codes)] * 2


@pytest.mark.story("US-5010")
def test_a_catalogue_of_known_codes_is_read_without_a_warning(
    api: ContractClient, headers: dict[str, str], logs: Logs
) -> None:
    assert api.get(PERMISSIONS, headers=headers).status_code == 200
    assert logs.named(UNKNOWN_PERMISSIONS) == []


ROLES = "/api/v1/access-roles"
MANAGER = UUID("0192a1b2-0000-7000-8000-000000005011")
MANAGER_SUBJECT = "7c41d2e8-3b5a-4f09-9e62-1d8a4b7c5011"


@pytest.fixture
def managed(
    database: Database, realm: TestRealm, later_codes: tuple[str, ...]
) -> tuple[dict[str, str], UUID]:
    """Write a caller who changes the roles, and a role that grants a later code; give both."""
    with database.transaction() as session:
        session.execute(
            insert(UserAccount).values(
                **raw_account(
                    id=MANAGER,
                    idp_subject=MANAGER_SUBJECT,
                    first_name="Camille",
                    email="c@example.org",
                )
            )
        )
    role(
        database,
        "Gestion",
        permissions=("access_roles.read", "access_roles.write"),
        holders=(MANAGER,),
    )
    granting = role(database, "Prévision", permissions=("planning.read", *later_codes))
    return bearer(realm.token(MANAGER_SUBJECT, KEY)), granting


def granted(database: Database, role_id: UUID) -> set[str]:
    """Read the codes a role grants in the database, the unknown ones too."""
    with database.transaction() as session:
        return set(
            session.scalars(
                select(Permission.code)
                .join(AccessRolePermission, AccessRolePermission.permission_id == Permission.id)
                .where(AccessRolePermission.access_role_id == role_id)
            )
        )


@pytest.mark.story("US-5010")
def test_a_role_that_grants_a_code_the_contract_does_not_know_is_read_without_it(
    api: ContractClient,
    managed: tuple[dict[str, str], UUID],
    later_codes: tuple[str, ...],
    logs: Logs,
) -> None:
    # Decision of 2026-12-18 (#6735): the unknown code is left out of the reading and named in
    # the journal; no 500, from the list or the detail.
    headers, role_id = managed
    listed = api.get(ROLES, headers=headers)
    assert listed.status_code == 200
    (found,) = [each for each in listed.json() if each["access_role_id"] == str(role_id)]
    assert found["permissions"] == ["planning.read"]
    one = api.get(f"{ROLES}/{role_id}", headers=headers)
    assert one.status_code == 200
    assert one.json()["permissions"] == ["planning.read"]
    assert {tuple(each["codes"]) for each in logs.named(UNKNOWN_PERMISSIONS)} == {later_codes}


@pytest.mark.story("US-5010")
def test_each_role_that_grants_an_unknown_code_is_named_by_its_own_warning(
    api: ContractClient,
    database: Database,
    managed: tuple[dict[str, str], UUID],
    later_codes: tuple[str, ...],
    logs: Logs,
) -> None:
    headers, first = managed
    second = role(database, "Autre", permissions=("risks.read", later_codes[0]))
    clean = role(database, "Propre", permissions=("risks.read",))
    logs.clear()
    assert api.get(ROLES, headers=headers).status_code == 200
    warned = {each["access_role_id"]: each["codes"] for each in logs.named(UNKNOWN_PERMISSIONS)}
    assert warned == {str(first): list(later_codes), str(second): [later_codes[0]]}
    assert str(clean) not in warned
    logs.clear()
    assert api.get(f"{ROLES}/{clean}", headers=headers).status_code == 200
    assert logs.named(UNKNOWN_PERMISSIONS) == []


@pytest.mark.story("US-5010")
def test_a_role_changed_by_the_instance_keeps_the_codes_it_does_not_know(
    api: ContractClient,
    database: Database,
    managed: tuple[dict[str, str], UUID],
    later_codes: tuple[str, ...],
) -> None:
    headers, role_id = managed
    version = api.get(f"{ROLES}/{role_id}", headers=headers).json()["lock_version"]
    response = api.patch(
        f"{ROLES}/{role_id}",
        headers=headers,
        json={"label": "Prévision 2", "permissions": ["risks.read"], "lock_version": version},
    )
    assert response.status_code == 200
    assert response.json()["permissions"] == ["risks.read"]
    assert granted(database, role_id) == {"risks.read", *later_codes}
    with database.transaction() as session:
        (entry,) = session.scalars(
            select(AuditEntry).where(AuditEntry.action == "access_role_update")
        ).all()
    # The kept codes are neither granted nor withdrawn: the change did not touch them.
    assert entry.params["permissions_granted"] == ["risks.read"]
    assert entry.params["permissions_withdrawn"] == ["planning.read"]


@pytest.mark.story("US-5010")
def test_a_change_that_does_not_name_the_codes_its_writer_knows_is_refused(
    database: Database, managed: tuple[dict[str, str], UUID]
) -> None:
    # A writer that forgot `known` would erase the codes it cannot send (#6735): refused.
    _, role_id = managed
    change = RoleWrite("Prévision", ["risks.read"])
    with pytest.raises(ValueError, match="known"), database.transaction() as session:
        update_role(session, role_id, change, 1, Act(None, utc_now()))
    assert "forecasts.read" in granted(database, role_id)


@pytest.mark.story("US-5010")
def test_the_holder_of_a_role_that_grants_an_unknown_code_reads_its_account_without_it(
    api: ContractClient,
    database: Database,
    managed: tuple[dict[str, str], UUID],
    later_codes: tuple[str, ...],
    logs: Logs,
) -> None:
    # [US-5010c] (#6786) `getMe` answers 200 to the holder of a role that grants a code the
    # contract does not know: the code is left out, and named in the journal with the account.
    headers, role_id = managed
    with database.transaction() as session:
        session.execute(
            insert(UserAccessRole).values(user_account_id=MANAGER, access_role_id=role_id)
        )
    logs.clear()
    response = api.get("/api/v1/me", headers=headers)
    assert response.status_code == 200
    served = response.json()["permissions"]
    assert not set(later_codes) & set(served)
    assert {"planning.read", "access_roles.read"} <= set(served)
    (warned,) = logs.named(UNKNOWN_PERMISSIONS)
    assert warned["codes"] == list(later_codes)
    assert warned["user_id"] == str(MANAGER)
    # The evaluation still reads the codes as strings and does not raise.
    with database.transaction() as session:
        assert set(later_codes) <= set(effective_permissions(session, MANAGER))
