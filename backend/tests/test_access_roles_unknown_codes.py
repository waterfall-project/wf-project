# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A code of the catalogue the contract of the instance does not know is left out, and journaled.

During an update, the instances of the version in place serve on the schema the next version has
migrated: its catalogue may hold a code a migration of that version added, which the contract of
the instance does not know (#5142). The catalogue is still served, without it. A code withdrawn from
the catalogue (``RetiredPermissionCode``) is another matter, tried by
``test_access_roles_withdrawn_codes``. Every answer is checked against the contract.
"""

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from access_rows import role
from realm import KEY, TestRealm
from sqlalchemy import delete, func, insert, select
from support import ContractClient, Logs, bearer, raw_account

from waterfall.api.contract.models import PermissionCode
from waterfall.core.access_roles.tables import Permission
from waterfall.core.users.tables import UserAccount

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
