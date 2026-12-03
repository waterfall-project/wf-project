# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reads of the reference are shared between two functions, none reads the other's (US-3500).

A role that holds ``resource_settings.read`` alone reads the nodes, the roles of resources, the
calendars and the units of duration, and is refused the natures and the categories of cost as for
a list that does not exist; a role of ``cost_settings.read`` alone is the converse.
"""

from typing import TYPE_CHECKING, Any

import pytest
from installed_reference import holding, install

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

BASE = "/api/v1/reference/"
RESOURCE_READS = ("org-nodes", "resource-roles", "calendars", "duration-units")
COST_READS = ("cost-types", "cost-categories")


def without_correlation(body: dict[str, Any]) -> dict[str, Any]:
    """Give a body of refusal without its correlation identifier, which differs by request."""
    return {key: value for key, value in body.items() if key != "correlation_id"}


@pytest.mark.requirement("WF-ADM-0020-A")
@pytest.mark.parametrize(
    "case",
    [
        ("resource_settings.read", RESOURCE_READS, COST_READS),
        ("cost_settings.read", COST_READS, RESOURCE_READS),
    ],
)
def test_a_role_that_consults_one_function_of_the_reference_is_refused_the_other_as_not_found(
    api: ContractClient,
    owner: Engine,
    database: Database,
    realm: TestRealm,
    case: tuple[str, tuple[str, ...], tuple[str, ...]],
) -> None:
    # « un rôle qui porte `resource_settings.read` seule lit les nœuds, les rôles de ressources,
    # les calendriers et les unités de durée, et reçoit 404 sur les natures et les catégories »,
    # and conversely: the refusal is the one of a list that does not exist.
    permission, readable, refused = case
    install(owner)
    session = holding(database, realm, permission)
    nothing = holding(database, realm)
    for path in readable:
        response = api.get(BASE + path, headers=session)
        assert response.status_code == 200, (path, response.text)
    for path in refused:
        response = api.get(BASE + path, headers=session)
        assert response.status_code == 404, (path, response.text)
        unknown = api.get(BASE + path, headers=nothing)
        assert unknown.status_code == 404
        assert without_correlation(response.json()) == without_correlation(unknown.json())
