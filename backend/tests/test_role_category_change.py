# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A role given another category prices its lines again, and a code held is refused (US-4100/L2).

``updateResourceRole`` giving a role another category of labour changes its hourly rate: the lines
of the role in the current revisions are priced at the rate of the new category in the
transaction, without another write, and a marked revision keeps its amounts (WF-REF-0090-A, #4788).
A category without a rate for the year changes nothing of the amount of a line, which joins the
rates the estimate lacks. A role given the code of another, deactivated or not, with another
calendar, is refused (409 ``ALREADY_EXISTS`` at ``/code``) before the redating, and after it when
a second transaction took the code meanwhile: nothing is redated in either case (#4789). The role
R works on a calendar of its own of eight hours from Monday to Friday, in the category of labour
of the scene, rated 65.00 the hour; a line of it is one person for ten hours.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from estimate_support import Costing, Lines, add_role, costing
from installed_reference import holding
from nodes_support import Tree, mark, opened, refusal
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from sqlalchemy import select, update
from support import wait_for_a_lock

from waterfall.core.cost_settings.interface import (
    CostCategoryDraft,
    RateKey,
    create_cost_category,
    set_hourly_rate,
)
from waterfall.core.cost_settings.tables import CostCategory
from waterfall.core.resource_settings.interface import CategoryAdmission, RoleChange, update_role
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ConflictError

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

CALENDARS = "/api/v1/reference/calendars"
ROLES = "/api/v1/reference/resource-roles"
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
EIGHT_HOURS = (8, 8, 8, 8, 8, 0, 0)
FOUR_HOURS = ("4", "4", "4", "4", "4", "0", "0")
SIXTEEN_HOURS = {"duration": {"value": "16", "unit": "h"}}
ALREADY_EXISTS = "ALREADY_EXISTS"


@dataclass(frozen=True)
class Setting:
    """The main structure of the current revision, its lines, the role R, and who changes it."""

    tree: Tree
    lines: Lines
    role: UUID
    changing: dict[str, str]

    @property
    def api(self) -> ContractClient:
        """Give the client of the service."""
        return self.tree.api

    @property
    def stage(self) -> Scene:
        """Give the stage of the tree."""
        return self.tree.stage


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def setting(api: ContractClient, stage: Scene, realm: TestRealm, costs: Costing) -> Setting:
    """Give the revision the manager opened, the role R, and who changes the resource settings."""
    tree = Tree(api, stage, opened(api, stage))
    changing = holding(stage.database, realm, "resource_settings.read", "resource_settings.write")
    assert costs.labour
    return Setting(tree, Lines(tree), add_role(stage.database, "R", EIGHT_HOURS), changing)


def reference_year(setting: Setting) -> int:
    """Read the year of reference of the revision."""
    with setting.stage.owner.connect() as connection:
        year = connection.scalar(
            select(Revision.reference_year).where(
                Revision.id == UUID(setting.tree.revision["revision_id"])
            )
        )
    assert year is not None
    return int(year)


def labour_category(setting: Setting, code: str, rate: str | None) -> UUID:
    """Create a category of labour, rated for the year of the revision unless ``rate`` is none."""
    act = Act(None, utc_now())
    year = reference_year(setting)
    with setting.stage.database.transaction() as session:
        held = select(ResourceRole.cost_category_id).where(ResourceRole.id == setting.role)
        nature = session.scalar(
            select(CostCategory.cost_type_id).where(CostCategory.id.in_(held.scalar_subquery()))
        )
        assert nature is not None
        draft = CostCategoryDraft(code, f"Catégorie {code}", f"641{code[-3:]}", nature)
        created = create_cost_category(session, draft, act).cost_category_id
        if rate is not None:
            set_hourly_rate(session, RateKey(created, year), Decimal(rate), None, act)
    return created


def worked(role: UUID) -> dict[str, Any]:
    """Give a labour line of a role: one person for ten hours."""
    return {"quantity": "1", "resource_role_id": str(role), "hours": "10"}


def read_role(setting: Setting) -> dict[str, Any]:
    """Read R as the list gives it."""
    answer = setting.api.get(f"{ROLES}?include_inactive=true", headers=setting.changing)
    role = str(setting.role)
    return next(each for each in answer.json()["items"] if each["resource_role_id"] == role)


def change_role(setting: Setting, **changed: str) -> Any:
    """Change R as read, with what is given; give the answer."""
    read = read_role(setting)
    kept = ("code", "label", "cost_category_id", "calendar_id")
    sent = {
        **{name: read[name] for name in kept},
        "capacity": {"headcount": read["capacity"]["headcount"]},
        "lock_version": read["lock_version"],
        **changed,
    }
    return setting.api.patch(f"{ROLES}/{setting.role}", headers=setting.changing, json=sent)


def new_calendar(setting: Setting, label: str, *hours: str) -> str:
    """Create a calendar of these hours; give its identifier."""
    sent = {"label": label, "weekly_hours": dict(zip(DAYS, hours, strict=True))}
    created = setting.api.post(CALENDARS, headers=setting.changing, json=sent)
    assert created.status_code == 201, created.text
    return str(created.json()["calendar_id"])


def line_amounts(tree: Tree) -> list[tuple[str, str]]:
    """Read the base and re-estimated amounts of each line of a structure."""
    return [
        (each["estimate_line"]["base_amount"], each["estimate_line"]["reestimated_amount"])
        for each in tree.items("?kinds=estimate_line")
    ]


def dates_and_amounts(tree: Tree) -> list[tuple[Any, ...]]:
    """Read the dates and amounts of each task and the amounts of each line of a structure."""
    read: list[tuple[Any, ...]] = []
    for item in tree.items():
        facet = item["task"] if item["kind"] == "task" else item["estimate_line"]
        read.append((item["node_id"], *(facet[name] for name in sorted(facet) if "amount" in name)))
        if item["kind"] == "task":
            read.append((facet["start"], facet["finish"]))
    return read


def missing_rates(setting: Setting) -> list[dict[str, Any]]:
    """Read the rates the estimate lacks, as the manager does."""
    path = f"{PROJECTS}/{setting.stage.project['project_id']}/estimate-indicators/missing-rates"
    answer = setting.api.get(path, headers=setting.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return list(answer.json())


# --- The amounts follow the category of the role -----------------------------------------------


@pytest.mark.requirement("WF-REF-0090-A")
def test_a_role_given_another_category_prices_its_lines_at_the_new_rate(setting: Setting) -> None:
    # « La modification du nœud d'un rôle existant est refusée ; celle de sa catégorie, vers une
    # catégorie de main-d'œuvre active, est acceptée. » (#4788) After the change, the line of R in
    # the current revision is worth the rate of the new category, without another write: ten hours
    # at 65.00 become ten hours at 70.00, as the next reading gives them.
    electric = labour_category(setting, "MO-002", "70.00")
    task = setting.tree.made("Câblage")
    setting.lines.made(task, **worked(setting.role))
    assert line_amounts(setting.tree) == [("650.00", "650.00")]
    changed = change_role(setting, cost_category_id=str(electric))
    assert changed.status_code == 200, changed.text
    assert line_amounts(setting.tree) == [("700.00", "700.00")]
    [item] = setting.tree.items("?kinds=task")
    assert item["task"]["reestimated_amount"] == "700.00"


@pytest.mark.requirement("WF-REF-0090-A")
def test_a_change_of_category_bumps_the_counter_of_no_node(setting: Setting) -> None:
    # The lines are priced again in the transaction, "without another write": the counter of each
    # node, lines and tasks, read before and after, stays as it was. (That of the structure moves
    # with the recalculation, as for a change of calendar; it is not asserted.)
    electric = labour_category(setting, "MO-002", "70.00")
    setting.lines.made(setting.tree.made("Câblage"), **worked(setting.role))
    counters = [(each["node_id"], each["lock_version"]) for each in setting.tree.items()]
    assert change_role(setting, cost_category_id=str(electric)).status_code == 200
    assert [(each["node_id"], each["lock_version"]) for each in setting.tree.items()] == counters


@pytest.mark.requirement("WF-REF-0090-A")
def test_a_marked_revision_keeps_its_amounts_when_its_role_changes_category(
    setting: Setting,
) -> None:
    # « […] une révision marquée garde ses montants » (US-4100, critère de WF-REF-0090-A): the
    # marked revision keeps its 650.00, its dates and its amounts as read before the change; the
    # current one opened from it follows the new category.
    electric = labour_category(setting, "MO-002", "70.00")
    marked = setting.tree
    setting.lines.made(marked.made("Câblage"), **worked(setting.role))
    mark(setting.stage, marked.revision)
    current = Tree(setting.api, setting.stage, opened(setting.api, setting.stage))
    kept = dates_and_amounts(marked)
    assert change_role(setting, cost_category_id=str(electric)).status_code == 200
    assert dates_and_amounts(marked) == kept
    assert line_amounts(current) == [("700.00", "700.00")]


@pytest.mark.requirement("WF-REF-0090-A")
def test_a_role_given_a_category_without_a_rate_keeps_the_amount_of_its_lines(
    setting: Setting,
) -> None:
    # « La modification du nœud d'un rôle existant est refusée ; celle de sa catégorie, vers une
    # catégorie de main-d'œuvre active, est acceptée. » No new rule for a category without a rate
    # for the year (#4788): the change is accepted, the line keeps its amount, and the category
    # joins the rates the estimate lacks (WF-DEV-0010), as any line without a rate does.
    bare = labour_category(setting, "MO-003", None)
    setting.lines.made(setting.tree.made("Câblage"), **worked(setting.role))
    assert missing_rates(setting) == []
    changed = change_role(setting, cost_category_id=str(bare))
    assert changed.status_code == 200, changed.text
    assert line_amounts(setting.tree) == [("650.00", "650.00")]
    assert [each["cost_category_id"] for each in missing_rates(setting)] == [str(bare)]


# --- The code another role holds ----------------------------------------------------------------


def role_state(setting: Setting) -> tuple[Any, ...]:
    """Read the calendar, the code and the counter of R, and the dates and amounts of the tasks."""
    read = read_role(setting)
    return (
        read["calendar_id"],
        read["code"],
        read["lock_version"],
        dates_and_amounts(setting.tree),
    )


def counter(setting: Setting) -> tuple[Any, int]:
    """Read the instant the dates of the structure were computed, and its counter."""
    with setting.stage.owner.connect() as connection:
        row = connection.execute(
            select(CostStructure.scheduled_at, CostStructure.lock_version).where(
                CostStructure.id == UUID(setting.tree.structure_id)
            )
        ).one()
    return row.scheduled_at, row.lock_version


@pytest.mark.requirement("WF-REF-0090-A")
@pytest.mark.parametrize("deactivated", [False, True], ids=["active", "deactivated"])
def test_a_role_given_the_code_of_another_and_a_calendar_is_refused_and_redates_nothing(
    setting: Setting, deactivated: bool
) -> None:
    # « La création d'un rôle dont le code existe déjà est refusée. » The part a change adds
    # (#4789): R given the code of another role, deactivated or not, with a new calendar, is
    # refused 409 ``ALREADY_EXISTS`` at ``/code`` naming that role; its calendar, its code, its
    # version, the dates of the tasks and the structure stay as they were.
    other = add_role(setting.stage.database, "OTHER", EIGHT_HOURS)
    if deactivated:
        with setting.stage.owner.begin() as connection:
            connection.execute(
                update(ResourceRole).where(ResourceRole.id == other).values(is_active=False)
            )
    made = setting.tree.made("Études", task=SIXTEEN_HOURS)
    setting.lines.made(made, **worked(setting.role))
    half = new_calendar(setting, "Mi-temps", *FOUR_HOURS)
    before = (role_state(setting), counter(setting))
    answer = change_role(setting, code="OTHER", calendar_id=half)
    assert refusal(answer)[:2] == (409, ALREADY_EXISTS)
    [field] = answer.json()["fields"]
    assert (field["pointer"], field["code"]) == ("/code", ALREADY_EXISTS)
    assert field["params"]["conflicting_object_id"] == str(other)
    assert (role_state(setting), counter(setting)) == before


def taking_the_code(database: Database, role: UUID, calendar: UUID, code: str) -> None:
    """Give a role another calendar and a code, by the module, in a transaction."""
    with database.transaction() as session:
        held = session.get_one(ResourceRole, role)
        change = RoleChange(
            code,
            held.label,
            None,
            held.cost_category_id,
            CategoryAdmission(is_labour=True, is_active=True),
            calendar,
            held.headcount,
        )
        update_role(session, role, change, held.lock_version, Act(None, utc_now()))


@pytest.mark.requirement("WF-REF-0090-A")
def test_a_code_taken_between_the_judgement_and_the_write_is_refused_at_the_last_write(
    setting: Setting,
) -> None:
    # The same part, in a race (#4789): the code is free when the change judges it; it waits for a
    # structure, and meanwhile a second transaction gives that code to another role. The unique
    # index refuses the last write: 409 ``ALREADY_EXISTS``, and the redating done before is undone
    # with the transaction — calendar, code, counter, dates and amounts.
    made = setting.tree.made("Études", task=SIXTEEN_HOURS)
    setting.lines.made(made, **worked(setting.role))
    half = UUID(new_calendar(setting, "Mi-temps", *FOUR_HOURS))
    other = add_role(setting.stage.database, "OTHER", EIGHT_HOURS)
    before = (role_state(setting), counter(setting))
    owner, database = setting.stage.owner, setting.stage.database
    structure = CostStructure.id == UUID(setting.tree.structure_id)
    with owner.connect() as holder, ThreadPoolExecutor(max_workers=1) as pool:
        holder.execute(select(CostStructure.id).where(structure).with_for_update())
        changed = pool.submit(taking_the_code, database, setting.role, half, "TAKEN")
        wait_for_a_lock(database)
        holder.execute(update(ResourceRole).where(ResourceRole.id == other).values(code="TAKEN"))
        holder.commit()
        with pytest.raises(ConflictError) as raised:
            changed.result(timeout=10)
    assert raised.value.code == ALREADY_EXISTS
    assert (role_state(setting), counter(setting)) == before


@pytest.mark.requirement("WF-REF-0090-A")
def test_the_change_of_the_race_redates_when_the_code_is_free(setting: Setting) -> None:
    # The control of the race above: the same change with a code nobody takes moves the dates, so
    # that the redating undone there was one that had begun.
    made = setting.tree.made("Études", task=SIXTEEN_HOURS)
    setting.lines.made(made, **worked(setting.role))
    half = UUID(new_calendar(setting, "Mi-temps", *FOUR_HOURS))
    before = dates_and_amounts(setting.tree)
    taking_the_code(setting.stage.database, setting.role, half, "FREE")
    assert dates_and_amounts(setting.tree) != before


@pytest.mark.requirement("WF-REF-0090-A")
def test_a_category_that_prices_a_line_past_its_column_is_refused_at_the_field(
    setting: Setting,
) -> None:
    # « […] la catégorie, vers une catégorie de main-d'œuvre active, est acceptée » — unless a
    # line of the role would be priced past its column (#3401): refused 422 at
    # ``/cost_category_id``, nothing written. Nine billion hours cost 585 000 000 000.00 at 65.00
    # and more than the column holds at 200.00.
    dear = labour_category(setting, "MO-009", "200.00")
    line = {"quantity": "1", "resource_role_id": str(setting.role), "hours": "9000000000"}
    setting.lines.made(setting.tree.made("Câblage"), **line)
    before = (role_state(setting), counter(setting), line_amounts(setting.tree))
    refused = change_role(setting, cost_category_id=str(dear))
    assert refused.status_code == 422, refused.text
    assert [each["pointer"] for each in refused.json()["fields"]] == ["/cost_category_id"]
    assert (role_state(setting), counter(setting), line_amounts(setting.tree)) == before


@pytest.mark.requirement("WF-REF-0090-A")
def test_a_revision_opened_after_a_marking_and_a_change_of_category_follows_the_new_category(
    setting: Setting,
) -> None:
    # Mark, change the category of the role, then open a revision: the marked one keeps 650.00,
    # the copy is priced at the rate of the new category.
    electric = labour_category(setting, "MO-002", "70.00")
    marked = setting.tree
    setting.lines.made(marked.made("Câblage"), **worked(setting.role))
    mark(setting.stage, marked.revision)
    assert change_role(setting, cost_category_id=str(electric)).status_code == 200
    copy = Tree(setting.api, setting.stage, opened(setting.api, setting.stage))
    assert line_amounts(marked) == [("650.00", "650.00")]
    assert line_amounts(copy) == [("700.00", "700.00")]
