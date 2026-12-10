# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the activity of a project share: the set apart, its projects, its labour.

The set apart of ``test_project_activity.py`` — two activities, ``NUC`` (A) and ``FER`` (B), a
default rate of 100 for the category of labour of the scene, an own rate of 120 for A — and what
builds on it: the projects of an activity, one In progress, and a category of labour the reference
of the scene does not employ. The fixture stays in the test files, as everywhere in the suite.
"""

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from estimate_support import YEAR, Costing, Lines, add_role
from projects_support import Scene, create
from remaining_support import Review, in_progress, line_named
from sqlalchemy import select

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
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from nodes_support import Tree
    from support import ContractClient

    from waterfall.platform.database import Database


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


def own_rate(
    database: Database, category: UUID, activity_id: UUID, amount: str, year: int = YEAR
) -> None:
    """Set the own rate of an activity for a category, for the year of the scene unless said."""
    with database.transaction() as session:
        key = RateKey(category, year, activity_id)
        set_hourly_rate(session, key, Decimal(amount), None, Act(None, utc_now()))


def deactivate(database: Database, activity_id: UUID) -> None:
    """Deactivate an activity, at its first version, through the interface of the cost settings."""
    with database.transaction() as session:
        act = Act(None, utc_now())
        set_activity_activation(session, activity_id, is_active=False, lock_version=0, act=act)


def project_of(api: ContractClient, apart: SetApart, activity_id: UUID | None) -> Scene:
    """Create a project of an activity, or of none, as the manager does; give the scene of it."""
    body: dict[str, Any] = {"label": f"Projet {uuid4().hex[:8]}"}
    if activity_id is not None:
        body["activity_id"] = str(activity_id)
    return replace(apart.stage, project=create(api, apart.stage.manager, **body))


def in_progress_of(api: ContractClient, apart: SetApart, activity_id: UUID | None) -> Review:
    """Give a project of an activity, or of none, In progress, its reference employing ``ING``."""
    stage = project_of(api, apart, activity_id)

    def build(tree: Tree, lines: Lines) -> None:
        wiring = tree.made("Câblage")
        lines.made(wiring, quantity="1", hours="5", resource_role_id=str(apart.costs.role))

    return in_progress(api, stage, build)


def supervision(database: Database, apart: SetApart) -> UUID:
    """Add a category of labour of 100, and of 120 for A, and a role of it; give the role.

    A revision keeps the rates of the categories its reference employs: this one is employed by
    none, so that a line of it is priced by the reference of the installation, at the activity.
    """
    act = Act(None, utc_now())
    with database.transaction() as session:
        nature = session.scalars(
            select(CostCategory.cost_type_id).where(CostCategory.id == apart.costs.labour)
        ).one()
        draft = CostCategoryDraft("SUP", "Supervision", "641003", nature)
        category = create_cost_category(session, draft, act).cost_category_id
        set_hourly_rate(session, RateKey(category, YEAR), Decimal("100.00"), None, act)
    own_rate(database, category, apart.a, "120.00")
    return add_role(database, "SUP", (8, 8, 8, 8, 8, 0, 0), category)


def supervised(review: Review, role: UUID, label: str) -> dict[str, Any]:
    """Write in the current revision a line of five hours of the role; give the line as read."""
    task = review.tree.made(f"Tâche {label}")
    review.lines.made(task, label=label, quantity="1", hours="5", resource_role_id=str(role))
    return line_named(review.tree, label)
