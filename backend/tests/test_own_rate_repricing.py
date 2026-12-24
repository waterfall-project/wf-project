# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The current revisions a rate of an activity, or the default one, prices again (US-4160).

The own rate of an activity, set, corrected or removed, prices the projects of the activity alone;
the default rate, those without an activity and those whose activity bears no own rate for the
category and the year (``rate_followers``). The revisions of the others are not even shared: the
activity of their project is judged in the query that shares them (#5806). The projects of an
activity are US-4170's: before it, the service showed only the part that asks for none.
"""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from estimate_support import YEAR, Costing, Lines, costing
from installed_reference import holding
from nodes_support import Tree, opened
from projects_support import Scene, create
from projects_support import scene as make_scene
from sqlalchemy import select

from waterfall.core.cost_settings.interface import (
    HourlyRateFilters,
    HourlyRateSort,
    Page,
    activities_rated,
    list_hourly_rates,
    read_hourly_rate_grid,
    resolved_rates,
)
from waterfall.core.projects.interface import rate_followers
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.interface import current_structures

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

RATES = "/api/v1/reference/cost-categories"
ACTIVITIES = "/api/v1/reference/activities"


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


def project_tree(api: ContractClient, stage: Scene, activity: str | None, costs: Costing) -> Tree:
    """Create a project of an activity, or of none, open its revision, write 1 x 10 hours in it."""
    body: dict[str, Any] = {"label": f"Projet {activity}"}
    if activity is not None:
        body["activity_id"] = activity
    held = replace(stage, project=create(api, stage.manager, **body))
    tree = Tree(api, held, opened(api, held))
    task = tree.made("Câblage")
    Lines(tree).made(task, quantity="1", hours="10", resource_role_id=str(costs.role))
    return tree


@pytest.mark.story("US-4160")
def test_an_own_rate_prices_the_projects_of_its_activity_and_the_default_the_others(
    api: ContractClient, realm: TestRealm, stage: Scene, costs: Costing
) -> None:
    # The default rate of the year at 65.00; three projects, of NUC, of FER and without an activity,
    # each a line of ten hours: 650.00. The own rate of NUC set at 80.00, then corrected to 85.00,
    # prices the project of NUC alone. The default rate corrected to 75.00 prices the project of
    # FER and the one without, not that of NUC, which bears an own rate. The own rate of NUC
    # removed, its project takes the default rate over.
    changing = holding(stage.database, realm, "cost_settings.read", "cost_settings.write")
    made = {
        code: api.post(ACTIVITIES, headers=changing, json={"code": code, "label": code})
        for code in ("NUC", "FER")
    }
    nuc, fer = (made[code].json()["activity_id"] for code in ("NUC", "FER"))
    trees = {
        name: project_tree(api, stage, activity, costs)
        for name, activity in (("nuc", nuc), ("fer", fer), ("none", None))
    }

    def amounts_now() -> dict[str, list[str]]:
        return {name: amounts(tree) for name, tree in trees.items()}

    url = f"{RATES}/{costs.labour}/hourly-rates/{YEAR}"
    own = f"{url}?activity_id={nuc}"
    assert amounts_now() == {"nuc": ["650.00"], "fer": ["650.00"], "none": ["650.00"]}
    assert api.put(own, headers=changing, json={"amount": "80.00"}).status_code == 200
    assert amounts_now() == {"nuc": ["800.00"], "fer": ["650.00"], "none": ["650.00"]}
    corrected = api.put(own, headers=changing, json={"amount": "85.00", "lock_version": 1})
    assert corrected.status_code == 200
    assert amounts_now() == {"nuc": ["850.00"], "fer": ["650.00"], "none": ["650.00"]}
    raised = api.put(url, headers=changing, json={"amount": "75.00", "lock_version": 1})
    assert raised.status_code == 200, raised.text
    assert amounts_now() == {"nuc": ["850.00"], "fer": ["750.00"], "none": ["750.00"]}
    assert api.delete(f"{own}&lock_version=2", headers=changing).status_code == 204
    assert amounts_now() == {"nuc": ["750.00"], "fer": ["750.00"], "none": ["750.00"]}


@pytest.mark.story("US-4160")
def test_the_revisions_shared_by_a_rate_written_are_those_of_the_projects_priced_at_it(
    api: ContractClient, realm: TestRealm, stage: Scene, costs: Costing
) -> None:
    # The query that shares the current revisions of the year keeps those the rate prices alone
    # (#5806): the own rate of NUC, the project of NUC; the default rate, with NUC rated, the
    # project of FER, the one without and the project of the stage; with no activity rated, all.
    changing = holding(stage.database, realm, "cost_settings.read", "cost_settings.write")
    made = {
        code: api.post(ACTIVITIES, headers=changing, json={"code": code, "label": code})
        for code in ("NUC", "FER")
    }
    nuc, fer = (UUID(made[code].json()["activity_id"]) for code in ("NUC", "FER"))
    trees = {
        name: project_tree(api, stage, None if activity is None else str(activity), costs)
        for name, activity in (("nuc", nuc), ("fer", fer), ("none", None))
    }
    projects = {UUID(tree.stage.project["project_id"]): name for name, tree in trees.items()}
    opened(api, stage)
    projects[UUID(stage.project["project_id"])] = "stage"

    def shared(written: UUID | None, rated: frozenset[UUID]) -> set[str]:
        with stage.database.transaction() as session:
            held = current_structures(
                session,
                lock=True,
                reference_year=YEAR,
                projects=rate_followers(written, rated),
            )
        return {projects[each.project_id] for each in held}

    assert shared(nuc, frozenset()) == {"nuc"}
    assert shared(fer, frozenset({nuc})) == {"fer"}
    assert shared(None, frozenset({nuc})) == {"fer", "none", "stage"}
    assert shared(None, frozenset()) == {"nuc", "fer", "none", "stage"}


@pytest.mark.requirement("WF-REF-0210-A")
@pytest.mark.story("US-4730")
def test_the_rate_resolved_in_python_is_the_one_the_grid_and_the_followers_resolve_in_sql(
    api: ContractClient, realm: TestRealm, stage: Scene, costs: Costing
) -> None:
    # The rule of the rate an activity resolves is in Python for the pricing (``resolve_rates``),
    # and in SQL for the grid — its cells, its bounds, the rates of a category — and for the
    # projects a rate reaches (``rate_followers``): the two say the same of NUC, which bears an own
    # rate each year, of FER, which bears one the next year alone, and of no activity. The next year
    # has no default rate, and no two rates are equal: an amount names the rate it comes from.
    changing = holding(stage.database, realm, "cost_settings.read", "cost_settings.write")
    made = {
        code: api.post(ACTIVITIES, headers=changing, json={"code": code, "label": code})
        for code in ("NUC", "FER")
    }
    nuc, fer = (UUID(made[code].json()["activity_id"]) for code in ("NUC", "FER"))
    for activity in (nuc, fer):
        create(api, stage.manager, label="Projet", activity_id=str(activity))
    written: dict[tuple[int, UUID | None], Decimal] = {
        (YEAR, None): Decimal("65.00"),
        (YEAR, nuc): Decimal("80.00"),
        (YEAR + 1, nuc): Decimal("85.00"),
        (YEAR + 1, fer): Decimal("90.00"),
    }
    for (year, activity), amount in written.items():
        if activity is not None:
            url = f"{RATES}/{costs.labour}/hourly-rates/{year}?activity_id={activity}"
            answer = api.put(url, headers=changing, json={"amount": str(amount)})
            assert answer.status_code == 200, answer.text
    with stage.database.transaction() as session:
        resolved = {
            (year, activity): resolved_rates(
                session, [costs.labour], year, activity_id=activity
            ).get(costs.labour)
            for year in (YEAR, YEAR + 1)
            for activity in (nuc, fer, None)
        }
        for activity in (nuc, fer, None):
            expected = {
                year: amount
                for year in (YEAR, YEAR + 1)
                if (amount := resolved[year, activity]) is not None
            }
            held = list_hourly_rates(session, costs.labour, activity_id=activity)
            assert {each.year: each.amount for each in held} == expected
            for year in (YEAR, YEAR + 1):
                amount = expected.get(year)
                # Bounded at the rate itself: the category is kept if the bounds resolve it too.
                bounds = HourlyRateFilters(
                    rate_year=year, rate_min=amount or Decimal(0), rate_max=amount
                )
                grid = read_hourly_rate_grid(
                    session, bounds, HourlyRateSort(), Page(500, 0), activity_id=activity
                )
                cells = {
                    row.cost_category_id: row.cells[grid.years.index(year)] for row in grid.rows
                }
                cell = cells.get(costs.labour)
                assert (None if cell is None else cell.amount) == amount
        projects = session.execute(select(Project.id, Project.activity_id)).all()
        assert {activity for _, activity in projects} == {nuc, fer, None}
        for (year, activity), amount in written.items():
            query = rate_followers(activity, activities_rated(session, costs.labour, year))
            assert query is not None
            assert set(session.scalars(query)) == {
                project for project, held in projects if resolved[year, held] == amount
            }
