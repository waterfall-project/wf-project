# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activity of a project, chosen at its creation, and the rates it is priced at (US-4170).

The set apart of the examples, outside the witness, which declares no activity: written through the
interfaces of the core, never by the loader of the witness — two activities, ``NUC`` (A) and
``FER`` (B), a default rate of 100 for the category of labour of the scene and an own rate of 120
for A —, and its projects created through the service, one of A, one of B, one without activity.
A line of labour of quantity 1 and 10 hours, consumed in the year of reference, is worth 1 200 on
a project of A and 1 000 on one without (WF-PRJ-0100-A).
"""

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from amendments_support import node_labelled, on, opened_amendment
from estimate_support import YEAR, Costing, Lines, add_role, costing
from nodes_support import Tree, faults, mark, opened, refusal
from projects_support import PROJECTS, Scene, create
from projects_support import scene as make_scene
from risk_own_estimate_support import declared
from risks_support import STUDY, costed
from sqlalchemy import func, select

from waterfall.core.cost_settings.interface import (
    ActivityDraft,
    CostCategoryDraft,
    RateKey,
    create_activity,
    create_cost_category,
    set_activity_activation,
    set_hourly_rate,
)
from waterfall.core.cost_settings.tables import CostCategory
from waterfall.core.estimate.tables import RevisionRate
from waterfall.core.projects.tables import Project
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

UNKNOWN = "7d1e5b0a-3c94-4f2e-9a68-5b20c4e1f9d3"


@dataclass(frozen=True)
class SetApart:
    """The set apart: the scene, its costs, and the two activities, A and B."""

    stage: Scene
    costs: Costing
    a: UUID
    b: UUID


def activity(database: Database, code: str, label: str) -> UUID:
    """Create an activity through the interface of the cost settings; give its identifier."""
    with database.transaction() as session:
        made = create_activity(session, ActivityDraft(code, label), Act(None, utc_now()))
    return made.activity_id


def own_rate(database: Database, category: UUID, activity_id: UUID, amount: str) -> None:
    """Set the own rate of an activity for a category, for the year of the scene."""
    with database.transaction() as session:
        key = RateKey(category, YEAR, activity_id)
        set_hourly_rate(session, key, Decimal(amount), None, Act(None, utc_now()))


def deactivate(database: Database, activity_id: UUID) -> None:
    """Deactivate an activity, at its first version, through the interface of the cost settings."""
    with database.transaction() as session:
        act = Act(None, utc_now())
        set_activity_activation(session, activity_id, is_active=False, lock_version=0, act=act)


@pytest.fixture
def apart(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> SetApart:
    """Give the set apart: a default rate of 100, the activities A and B, A's own rate of 120."""
    stage = make_scene(api, owner, database, realm)
    costs = costing(database, "100.00")
    a = activity(database, "NUC", "Nucléaire")
    b = activity(database, "FER", "Ferroviaire")
    own_rate(database, costs.labour, a, "120.00")
    return SetApart(stage, costs, a, b)


def project_of(api: ContractClient, apart: SetApart, activity_id: UUID | None) -> Scene:
    """Create a project of an activity, or of none, as the manager does; give the scene of it."""
    body: dict[str, Any] = {"label": f"Projet {uuid4().hex[:8]}"}
    if activity_id is not None:
        body["activity_id"] = str(activity_id)
    return replace(apart.stage, project=create(api, apart.stage.manager, **body))


def labour_line(api: ContractClient, stage: Scene, costs: Costing) -> dict[str, Any]:
    """Open the current revision of a project and write a line of 1 x 10 hours; give the line."""
    tree = Tree(api, stage, opened(api, stage))
    task = tree.made("Câblage")
    made = Lines(tree).made(task, quantity="1", hours="10", resource_role_id=str(costs.role))
    return made["nodes"][0]["estimate_line"]


def projects_count(database: Database) -> int:
    """Count the projects of the installation."""
    with database.transaction() as session:
        return session.scalars(select(func.count()).select_from(Project)).one()


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_a_project_is_created_with_the_activity_a_with_the_activity_b_or_without(
    api: ContractClient, apart: SetApart
) -> None:
    # Created with A, with B or without; read back as it was created, by ``getProject`` and by
    # ``listProjects``: the activity named by its code and its label, omitted without one.
    of_a = project_of(api, apart, apart.a).project
    of_b = project_of(api, apart, apart.b).project
    without = project_of(api, apart, None).project
    assert of_a["activity"] == {
        "activity_id": str(apart.a),
        "code": "NUC",
        "label": "Nucléaire",
        "is_active": True,
    }
    assert of_b["activity"]["code"] == "FER"
    assert "activity" not in without
    headers = apart.stage.manager.headers
    for project in (of_a, of_b, without):
        read = api.get(f"{PROJECTS}/{project['project_id']}", headers=headers).json()
        assert read.get("activity") == project.get("activity")
    listed = api.get(f"{PROJECTS}?states=created&limit=500", headers=headers).json()["items"]
    activities = {each["project_id"]: each.get("activity") for each in listed}
    assert activities[of_a["project_id"]] == of_a["activity"]
    assert activities[of_b["project_id"]] == of_b["activity"]
    assert activities[without["project_id"]] is None


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_an_unknown_or_a_deactivated_activity_is_refused_at_its_field_and_nothing_is_written(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    deactivate(database, apart.b)
    before = projects_count(database)
    headers = apart.stage.manager.headers
    unknown = api.post(PROJECTS, headers=headers, json={"label": "X", "activity_id": UNKNOWN})
    assert faults(unknown) == [("/activity_id", "UNKNOWN_ACTIVITY", {})]
    sent = {"label": "X", "activity_id": str(apart.b)}
    deactivated = api.post(PROJECTS, headers=headers, json=sent)
    assert faults(deactivated) == [("/activity_id", "INACTIVE_REFERENCE_OBJECT", {})]
    assert projects_count(database) == before


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_a_line_of_ten_hours_is_worth_1200_on_a_project_of_a_and_1000_on_one_without(
    api: ContractClient, apart: SetApart
) -> None:
    # The base and the re-estimated amounts, the budgeted one confounded with it without a
    # reference (WF-DEV-0020); B, which bears no own rate, takes the default rate over.
    for activity_id, worth in ((apart.a, "1200.00"), (None, "1000.00"), (apart.b, "1000.00")):
        line = labour_line(api, project_of(api, apart, activity_id), apart.costs)
        assert (line["base_amount"], line["reestimated_amount"]) == (worth, worth)
        assert line["budgeted_amount"] == worth


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_the_own_estimate_of_a_risk_and_an_amendment_of_a_project_of_a_are_priced_at_120(
    api: ContractClient, apart: SetApart
) -> None:
    # A differential carries no activity: it is priced at its project's.
    project = costed(api, project_of(api, apart, apart.a), apart.costs)
    role = str(apart.costs.role)
    amendment = on(project.tree, opened_amendment(api, project))
    risk = declared(api, project, "Grue indisponible").own
    for tree in (amendment, risk):
        task = node_labelled(tree, STUDY)
        made = Lines(tree).made(task, quantity="1", hours="10", resource_role_id=role)
        assert made["nodes"][0]["estimate_line"]["base_amount"] == "1200.00"


@pytest.mark.requirement("WF-DEV-0010-A")
def test_an_own_rate_of_the_activity_of_the_project_stands_for_a_missing_default_rate(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # The tests, ``ESS``, a category of labour without a default rate for the year: rated 90 for
    # A, it prices a line of a project of A; a project without activity is refused and the
    # category named, with its year.
    with database.transaction() as session:
        nature = session.scalars(
            select(CostCategory.cost_type_id).where(CostCategory.id == apart.costs.labour)
        ).one()
        draft = CostCategoryDraft("ESS", "Essais", "641002", nature)
        tests = create_cost_category(session, draft, Act(None, utc_now())).cost_category_id
    own_rate(database, tests, apart.a, "90.00")
    role = str(add_role(database, "ESS", (8, 8, 8, 8, 8, 0, 0), tests))
    for activity_id, worth in ((apart.a, "900.00"), (None, None)):
        stage = project_of(api, apart, activity_id)
        tree = Tree(api, stage, opened(api, stage))
        task = tree.made("Essais de recette")
        answer = Lines(tree).create(task, quantity="1", hours="10", resource_role_id=role)
        if worth is not None:
            assert answer.status_code == 201, answer.text
            assert answer.json()["nodes"][0]["estimate_line"]["base_amount"] == worth
            continue
        named = {"cost_category_id": str(tests), "label": "Essais", "year": YEAR}
        assert refusal(answer) == (422, "HOURLY_RATE_MISSING", {"missing_rates": [named]})


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4170")
def test_a_project_keeps_its_activity_deactivated_since_and_is_still_priced_at_its_rates(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # Deactivated after the creation: the settings still show it, its rates still price a line
    # written since, and the marking keeps them (WF-REF-0200, WF-REV-0030).
    stage = project_of(api, apart, apart.a)
    deactivate(database, apart.a)
    project = api.get(f"{PROJECTS}/{stage.project['project_id']}", headers=stage.manager.headers)
    assert project.json()["activity"]["is_active"] is False
    revision = opened(api, stage)
    tree = Tree(api, stage, revision)
    task = tree.made("Câblage")
    made = Lines(tree).made(task, quantity="1", hours="10", resource_role_id=str(apart.costs.role))
    assert made["nodes"][0]["estimate_line"]["base_amount"] == "1200.00"
    mark(stage, revision)
    with database.transaction() as session:
        kept = session.scalars(
            select(RevisionRate.amount).where(
                RevisionRate.revision_id == UUID(revision["revision_id"]),
                RevisionRate.cost_category_id == apart.costs.labour,
            )
        ).one()
    assert kept == Decimal("120.00")
