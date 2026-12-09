# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The current revisions a rate of an activity, or the default one, prices again (US-4160).

``follows_rate`` tells, without a base, which projects a rate written prices; the service shows
the part that asks for no activity of a project — no project bears one before US-4170: the own
rate of an activity, set, corrected or removed, prices none of them, and the default rate prices
them all, as before.
"""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from estimate_support import YEAR, Costing, Lines, costing
from installed_reference import holding
from nodes_support import Tree, opened
from projects_support import Scene
from projects_support import scene as make_scene

from waterfall.core.estimate.repricing import follows_rate

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

RATES = "/api/v1/reference/cost-categories"
ACTIVITIES = "/api/v1/reference/activities"
NUC, FER = uuid4(), uuid4()


@pytest.mark.story("US-4160")
def test_an_own_rate_prices_the_projects_of_its_activity_alone() -> None:
    # The own rate of NUC written, or removed: a project of NUC follows it, whatever the others
    # bear; neither a project of FER nor a project without an activity does.
    assert follows_rate(NUC, NUC, ())
    assert follows_rate(NUC, NUC, (NUC, FER))
    assert not follows_rate(NUC, FER, ())
    assert not follows_rate(NUC, None, (NUC,))


@pytest.mark.story("US-4160")
def test_the_default_rate_prices_the_projects_its_activity_does_not_override() -> None:
    # The default rate written: a project without an activity follows it, and a project whose
    # activity bears no own rate for the category and the year; a project of NUC, which bears one,
    # does not.
    assert follows_rate(None, None, (NUC,))
    assert follows_rate(None, FER, (NUC,))
    assert follows_rate(None, FER, ())
    assert not follows_rate(None, NUC, (NUC, FER))


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated 65.00 for the year."""
    return costing(stage.database)


def amounts(tree: Tree) -> list[str]:
    """Give the base amount of each line of the main structure."""
    return [each["estimate_line"]["base_amount"] for each in tree.items("?kinds=estimate_line")]


@pytest.mark.story("US-4160")
def test_an_own_rate_written_or_removed_prices_no_project_without_activity_and_the_default_does(
    api: ContractClient, realm: TestRealm, tree: Tree, costs: Costing
) -> None:
    # Ten hours of labour at the default rate of the year, 65.00: 650.00. The own rate of an
    # activity entered at 80.00, corrected to 85.00, then removed, leaves the line of the project,
    # which bears no activity, at 650.00; a line written meanwhile is priced at the default rate.
    # The default rate corrected to 75.00 prices it again: 750.00, and 75.00 the hour added.
    task = tree.made("Câblage")
    lines = Lines(tree)
    lines.made(task, quantity="1", hours="10", resource_role_id=str(costs.role))
    changing = holding(tree.stage.database, realm, "cost_settings.read", "cost_settings.write")
    made = api.post(ACTIVITIES, headers=changing, json={"code": "NUC", "label": "Nucléaire"})
    activity = made.json()["activity_id"]
    url = f"{RATES}/{costs.labour}/hourly-rates/{YEAR}"
    own = f"{url}?activity_id={activity}"
    assert api.put(own, headers=changing, json={"amount": "80.00"}).status_code == 200
    assert amounts(tree) == ["650.00"]
    lines.made(task, quantity="1", hours="1", resource_role_id=str(costs.role))
    assert sorted(amounts(tree)) == ["65.00", "650.00"]
    corrected = api.put(own, headers=changing, json={"amount": "85.00", "lock_version": 1})
    assert corrected.status_code == 200
    assert sorted(amounts(tree)) == ["65.00", "650.00"]
    removed = api.delete(f"{own}&lock_version=2", headers=changing)
    assert removed.status_code == 204
    assert sorted(amounts(tree)) == ["65.00", "650.00"]
    raised = api.put(url, headers=changing, json={"amount": "75.00", "lock_version": 1})
    assert raised.status_code == 200, raised.text
    assert sorted(amounts(tree)) == ["75.00", "750.00"]
