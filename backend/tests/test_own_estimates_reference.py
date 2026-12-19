# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A change of the reference puts the own estimates out of date, not replaying them (US-3090/L4).

A write of the reference that redates or prices the current revision again — the units of duration,
a calendar, a rate, the rate of inflation of the project — replays its main structure and its
differentials, and leaves the own estimates of the risks and their bases as they are: each is put
out of date, as a re-estimate of the main structure puts it (WF-RIS-0070), its severity and its
provision unchanged, and its update redates and prices it (WF-PRJ-0040, #5083). The own estimate
of a risk whose line alone a rate prices, the main structure not written, is put out of date all
the same. Every answer is checked against the contract (``ContractClient``).
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import on, opened_amendment
from estimate_support import YEAR, Costing, Lines, add_role, costing
from installed_reference import holding
from nodes_support import mark
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from rebases_support import rebase_path
from risk_own_estimate_support import (
    consumed,
    declared,
    figures,
    rebased,
    refusal,
    state,
)
from risks_support import Costed, costed, recomposed_all
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from waterfall.core.cost_settings.interface import (
    CostCategoryDraft,
    RateKey,
    create_cost_category,
    set_hourly_rate,
)
from waterfall.core.cost_settings.tables import CostCategory
from waterfall.core.estimate.keeping import reprice_revision
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node, Task
from waterfall.core.revisions.interface.shared import NEVER_BORNE
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from realm import TestRealm
    from risk_own_estimate_support import Declared
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

UNITS = "/api/v1/reference/duration-units"
RATES = "/api/v1/reference/cost-categories"
CALENDARS = "/api/v1/reference/calendars"
ROLES = "/api/v1/reference/resource-roles"
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
TWO_DAYS = {"duration": {"value": "2", "unit": "d"}}


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name: labour at 65.00 for the year, material."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision, of material alone."""
    return costed(api, stage, costs)


def units(api: ContractClient, headers: dict[str, str], per_day: str) -> None:
    """Set the hours of a day, those of a week at five days of them; they must be set."""
    read = api.get(UNITS, headers=headers).json()
    sent = {
        "hours_per_day": per_day,
        "hours_per_week": str(Decimal(per_day) * 5),
        "days_per_month": "20",
        "lock_version": read["lock_version"],
    }
    answer = api.put(UNITS, headers=headers, json=sent)
    assert answer.status_code == 200, answer.text


def own_state(api: ContractClient, project: Costed, risk: Declared) -> tuple[int, bool]:
    """Read the counter of an own estimate and whether it is up to date."""
    read = state(api, project, risk.structure_id)
    return read["lock_version"], read["is_up_to_date"]


def node_of(risk: Declared, label: str) -> dict[str, Any]:
    """Read a node of the own estimate of a risk, by its label."""
    for each in risk.own.items():
        facet: dict[str, Any] = each.get("task") or each.get("estimate_line") or {}
        if facet.get("label") == label:
            return each
    message = f"no node {label} in the own estimate"
    raise AssertionError(message)


def material_of(project: Costed, amount: str) -> dict[str, str]:
    """Give the figures of one unit of material at an amount, as the service receives them."""
    return {
        "quantity": "1",
        "cost_category_id": str(project.costs.material),
        "unit_disbursement": amount,
    }


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_change_of_the_units_of_duration_puts_the_own_estimate_out_of_date_its_update_redates_it(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # A task of two days the own estimate adds, at eight hours a day, then four: the change redates
    # the main structure, and leaves the own estimate as it was, its counter, its dates, its
    # severity and its provision, out of date; its update moves the task onto one day.
    risk = declared(api, project, "Grue indisponible")
    crane = risk.own.made("Grue", task=TWO_DAYS)
    Lines(risk.own).made(crane, label="Location", **material_of(project, "200.00"))
    before = node_of(risk, "Grue")["task"]
    assert before["start"] != before["finish"]
    counter, up_to_date = own_state(api, project, risk)
    assert up_to_date is True
    assert figures(risk) == ("200.00", "60.00")
    changing = holding(
        project.stage.database, realm, "resource_settings.read", "resource_settings.write"
    )
    units(api, changing, "4")
    assert own_state(api, project, risk) == (counter, False)
    assert node_of(risk, "Grue")["task"] == before
    assert figures(risk) == ("200.00", "60.00")
    answer = rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    after = node_of(risk, "Grue")["task"]
    assert after["start"] == before["start"]
    assert after["finish"]["date"] == before["start"]["date"] != before["finish"]["date"]
    assert own_state(api, project, risk)[1] is True


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_rate_only_the_own_estimate_employs_puts_it_out_of_date_and_its_update_prices_it(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # Ten hours of labour the own estimate alone employs, at 65.00: a severity of 650, 195 at 30 %.
    # The rate of the year raised to 75.00 writes nothing of the main structure, which employs no
    # labour; the own estimate is out of date all the same, its line, its severity and its
    # provision unchanged, and its update prices it: 750, 225.
    risk = declared(api, project, "Renfort")
    task = risk.own.made("Renfort")
    labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
    Lines(risk.own).made(task, **labour, hours="10")
    assert figures(risk) == ("650.00", "195.00")
    main = state(api, project, project.tree.structure_id)["lock_version"]
    counter, _ = own_state(api, project, risk)
    changing = holding(project.stage.database, realm, "cost_settings.read", "cost_settings.write")
    url = f"{RATES}/{costs.labour}/hourly-rates/{YEAR}"
    raised = api.put(url, headers=changing, json={"amount": "75.00", "lock_version": 1})
    assert raised.status_code == 200, raised.text
    assert state(api, project, project.tree.structure_id)["lock_version"] == main
    assert own_state(api, project, risk) == (counter, False)
    assert node_of(risk, "Monteurs")["estimate_line"]["reestimated_amount"] == "650.00"
    assert figures(risk) == ("650.00", "195.00")
    answer = rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    assert node_of(risk, "Monteurs")["estimate_line"]["reestimated_amount"] == "750.00"
    assert figures(risk) == ("750.00", "225.00")


@pytest.mark.requirement("WF-PRJ-0040-A")
def test_a_rate_neither_structure_employs_leaves_the_own_estimate_up_to_date(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # The project and the own estimate of material alone: the rate of labour raised prices nothing,
    # and the own estimate stays up to date.
    risk = declared(api, project, "Grue indisponible")
    risk.risks.costed_in(risk.risk, "200.00")
    changing = holding(project.stage.database, realm, "cost_settings.read", "cost_settings.write")
    url = f"{RATES}/{costs.labour}/hourly-rates/{YEAR}"
    raised = api.put(url, headers=changing, json={"amount": "75.00", "lock_version": 1})
    assert raised.status_code == 200, raised.text
    assert own_state(api, project, risk)[1] is True
    assert figures(risk) == ("200.00", "60.00")


def calendar_of(api: ContractClient, headers: dict[str, str], *, role: UUID | None) -> str:
    """Give the identifier of the default calendar, or of the calendar of a role."""
    if role is not None:
        roles = api.get(f"{ROLES}?include_inactive=true", headers=headers).json()["items"]
        held = next(each for each in roles if each["resource_role_id"] == str(role))
        return str(held["calendar_id"])
    found = api.get(f"{CALENDARS}?include_inactive=true", headers=headers).json()["items"]
    return str(next(each for each in found if each["is_default"])["calendar_id"])


def halved(api: ContractClient, headers: dict[str, str], calendar: str) -> None:
    """Set the hours of a calendar to four a day, from Monday to Friday."""
    found = api.get(f"{CALENDARS}?include_inactive=true", headers=headers).json()["items"]
    read = next(each for each in found if each["calendar_id"] == calendar)
    hours = dict(zip(DAYS, ("4", "4", "4", "4", "4", "0", "0"), strict=True))
    sent = {"label": read["label"], "weekly_hours": hours, "lock_version": read["lock_version"]}
    answer = api.patch(f"{CALENDARS}/{calendar}", headers=headers, json=sent)
    assert answer.status_code == 200, answer.text


def settings_writer(project: Costed, realm: TestRealm) -> dict[str, str]:
    """Give the header of a session that writes the resource settings."""
    return holding(
        project.stage.database, realm, "resource_settings.read", "resource_settings.write"
    )


def dated_at(project: Costed, structure_id: str | UUID) -> tuple[datetime | None, int]:
    """Read the instant the dates of a structure were computed, and its counter."""
    with project.stage.owner.connect() as connection:
        row = connection.execute(
            select(CostStructure.scheduled_at, CostStructure.lock_version).where(
                CostStructure.id == UUID(str(structure_id))
            )
        ).one()
    return row.scheduled_at, row.lock_version


def base_of(project: Costed, structure_id: str) -> UUID:
    """Give the identifier of the base of a differential, an own estimate or an amendment."""
    with project.stage.owner.connect() as connection:
        found = connection.execute(
            select(CostStructure.base_id).where(CostStructure.id == UUID(structure_id))
        ).scalar_one()
    assert found is not None
    return found


def set_inflation(api: ContractClient, project: Costed, rate: str) -> None:
    """Give the project an inflation rate, as its manager does."""
    path = f"{PROJECTS}/{project.project_id}"
    headers = project.stage.manager.headers
    counter = api.get(path, headers=headers).json()["lock_version"]
    sent = {"inflation_rate": rate, "lock_version": counter}
    answer = api.patch(path, headers=headers, json=sent)
    assert answer.status_code == 200, answer.text


def dates(risk: Declared, label: str) -> tuple[Any, Any]:
    """Read the start and the finish of a task of the own estimate of a risk, by its label."""
    task = node_of(risk, label)["task"]
    return task["start"], task["finish"]


def amount_of(risk: Declared, label: str) -> str:
    """Read the re-estimated amount of a line of the own estimate of a risk, by its label."""
    return str(node_of(risk, label)["estimate_line"]["reestimated_amount"])


# --- The calendars -------------------------------------------------------------------------------


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_default_calendar_changed_puts_the_own_estimate_out_of_date_its_update_redates_it(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # The own estimate adds a task of two days, on the default calendar: halved, the hours of its
    # days redate the main structure, and leave the own estimate as it was, out of date, its
    # provision unchanged; its update moves the finish of the task.
    risk = declared(api, project, "Grue indisponible")
    crane = risk.own.made("Grue", task=TWO_DAYS)
    Lines(risk.own).made(crane, label="Location", **material_of(project, "200.00"))
    before = dates(risk, "Grue")
    study = str(project.tasks["Étude"])
    main_before = project.tree.node(study)["task"]
    counter, _ = own_state(api, project, risk)
    changing = settings_writer(project, realm)
    halved(api, changing, calendar_of(api, changing, role=None))
    assert project.tree.node(study)["task"] != main_before
    assert own_state(api, project, risk) == (counter, False)
    assert dates(risk, "Grue") == before
    assert figures(risk) == ("200.00", "60.00")
    answer = rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    assert dates(risk, "Grue")[1] != before[1]
    assert (own_state(api, project, risk)[1], figures(risk)) == (True, ("200.00", "60.00"))


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_calendar_of_a_role_changed_puts_the_own_estimate_out_of_date_its_update_redates_it(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # A task of sixteen hours bearing ten hours of labour of the role, whose calendar of eight hours
    # a day is halved: the own estimate is not redated, it is out of date, its severity and its
    # provision unchanged (650, 195); its update moves the finish of the task.
    risk = declared(api, project, "Renfort")
    task = risk.own.made("Renfort", task={"duration": {"value": "16", "unit": "h"}})
    labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
    Lines(risk.own).made(task, **labour, hours="10")
    before = dates(risk, "Renfort")
    counter, _ = own_state(api, project, risk)
    changing = settings_writer(project, realm)
    halved(api, changing, calendar_of(api, changing, role=costs.role))
    assert own_state(api, project, risk) == (counter, False)
    assert dates(risk, "Renfort") == before
    assert figures(risk) == ("650.00", "195.00")
    answer = rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    assert dates(risk, "Renfort")[1] != before[1]
    assert (own_state(api, project, risk)[1], figures(risk)) == (True, ("650.00", "195.00"))


# --- What is replayed all the same ---------------------------------------------------------------


def two_risks(api: ContractClient, project: Costed, costs: Costing) -> tuple[Declared, Declared]:
    """Declare two risks of the same own estimate, the second consumed, as its occurrence does.

    A task placed in the second year after the revision, which the inflation of the project
    prices, bearing ten hours of labour at 65.00 and a line of material of 200.00.
    """
    pair: list[Declared] = []
    for label in ("Renfort", "Renfort consommé"):
        risk = declared(api, project, label)
        task = risk.own.made(
            "Pose",
            task={
                "scheduling_mode": "manual",
                "start": {"date": f"{YEAR + 2}-11-06"},
                "finish": {"date": f"{YEAR + 2}-11-07"},
            },
        )
        lines = Lines(risk.own)
        labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
        lines.made(task, **labour, hours="10")
        lines.made(task, label="Location", **material_of(project, "200.00"))
        pair.append(risk)
    consumed(project, pair[1])
    return pair[0], pair[1]


@pytest.mark.requirement("WF-PRJ-0040-A")
def test_a_consumed_own_estimate_is_redated_with_the_main_structure_by_the_units_of_duration(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # Two own estimates alike, the second consumed: the units of duration moved redate the consumed
    # one with the main structure, the other is left as it was.
    left, taken = two_risks(api, project, costs)
    changing = settings_writer(project, realm)
    at_left, at_taken = dated_at(project, left.structure_id), dated_at(project, taken.structure_id)
    units(api, changing, "4")
    assert dated_at(project, left.structure_id) == at_left
    moved = dated_at(project, taken.structure_id)
    assert moved[0] != at_taken[0]
    assert moved[0] == dated_at(project, project.structure_id)[0]


@pytest.mark.requirement("WF-PRJ-0040-A")
def test_a_consumed_own_estimate_is_redated_with_the_main_structure_by_a_calendar(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # The same two, the calendar of the role halved: the consumed one is redated, the other not.
    left, taken = two_risks(api, project, costs)
    changing = settings_writer(project, realm)
    at_left, at_taken = dated_at(project, left.structure_id), dated_at(project, taken.structure_id)
    halved(api, changing, calendar_of(api, changing, role=costs.role))
    assert dated_at(project, left.structure_id) == at_left
    assert dated_at(project, taken.structure_id)[0] != at_taken[0]


@pytest.mark.requirement("WF-PRJ-0040-A")
def test_a_consumed_own_estimate_is_priced_again_by_a_rate_the_other_waits_for_its_update(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # Ten hours at 65.00: the rate of the year raised to 75.00 prices the consumed one again, 750;
    # the other keeps 650 and is out of date.
    left, taken = two_risks(api, project, costs)
    assert (amount_of(left, "Monteurs"), amount_of(taken, "Monteurs")) == ("650.00", "650.00")
    changing = holding(project.stage.database, realm, "cost_settings.read", "cost_settings.write")
    url = f"{RATES}/{costs.labour}/hourly-rates/{YEAR}"
    raised = api.put(url, headers=changing, json={"amount": "75.00", "lock_version": 1})
    assert raised.status_code == 200, raised.text
    assert (amount_of(left, "Monteurs"), amount_of(taken, "Monteurs")) == ("650.00", "750.00")
    assert own_state(api, project, left)[1] is False


@pytest.mark.requirement("WF-PRJ-0040-A")
def test_a_consumed_own_estimate_is_priced_again_by_the_inflation_the_other_waits_for_its_update(
    api: ContractClient, project: Costed, costs: Costing
) -> None:
    # A line of 200.00 two years after the revision: the inflation of the project at 3 % prices the
    # consumed one again, the other keeps 200.00 and is out of date.
    left, taken = two_risks(api, project, costs)
    set_inflation(api, project, "0.03")
    assert amount_of(left, "Location") == "200.00"
    assert Decimal(amount_of(taken, "Location")) > Decimal("200.00")
    assert own_state(api, project, left)[1] is False


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-4880")
def test_the_base_of_an_own_estimate_is_not_replayed_the_base_of_an_amendment_is(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # [US-4880] The units of duration moved replay the main structure, an amendment and its base,
    # and leave an own estimate and its base as they were: the instant of their dates and their
    # counter. Born of one state, the two share a base, which the change splits (#6737): the own
    # estimate keeps it, at a counter the main structure never bears, and the amendment names a
    # copy, replayed with it.
    risk = declared(api, project, "Grue indisponible")
    risk.risks.costed_in(risk.risk, "200.00")
    amendment = opened_amendment(api, project)
    shared = base_of(project, risk.structure_id)
    assert base_of(project, amendment) == shared
    held = {
        "own": risk.structure_id,
        "own base": str(shared),
        "amendment": amendment,
        "main": str(project.structure_id),
    }
    before = {name: dated_at(project, each) for name, each in held.items()}
    changing = settings_writer(project, realm)
    units(api, changing, "4")
    after = {name: dated_at(project, each) for name, each in held.items()}
    assert {name for name in held if after[name] == before[name]} == {"own", "own base"}
    assert base_of(project, risk.structure_id) == shared
    assert counter_of(project, shared) == NEVER_BORNE
    copy = base_of(project, amendment)
    assert copy != shared
    replayed = {after[name][0] for name in ("main", "amendment")}
    assert replayed == {after["main"][0]} == {dated_at(project, copy)[0]}


def counter_of(project: Costed, structure_id: UUID) -> int | None:
    """Read the counter of the main structure a structure retains, or bears for a base."""
    with project.stage.owner.connect() as connection:
        return connection.execute(
            select(CostStructure.main_lock_version).where(CostStructure.id == structure_id)
        ).scalar_one()


def base_amounts(project: Costed, base: UUID) -> dict[str, str]:
    """Read the re-estimated amounts of the lines of a base, by their label."""
    with project.stage.owner.connect() as connection:
        rows = connection.execute(
            select(EstimateLine.label, EstimateLine.reestimated_amount)
            .join(
                Node,
                (Node.project_id == EstimateLine.project_id) & (Node.id == EstimateLine.node_id),
            )
            .where(Node.structure_id == base)
        ).all()
    return {label: str(amount) for label, amount in rows}


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.story("US-4880")
def test_a_base_an_amendment_and_an_own_estimate_share_is_split_by_a_rate_and_the_units(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # [US-4880] An amendment and the own estimate of a risk born of one state share a base, which
    # bears ten hours of labour at 65.00. The rate of the year raised to 75.00 prices the main
    # structure, the amendment and its base again: the grid of the amendment presents nothing
    # modified, its line at 750.00 as its base's; the own estimate keeps its copy, at 650.00, out
    # of date (#6737, #5083). The units of duration moved after it redate the amendment with the
    # copy it names, and leave the own estimate's base as it was.
    task = project.tree.made("Montage")
    labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
    Lines(project.tree).made(task, **labour, hours="10")
    risk = declared(api, project, "Renfort")
    amendment = opened_amendment(api, project)
    shared = base_of(project, risk.structure_id)
    assert base_of(project, amendment) == shared
    assert base_amounts(project, shared)["Monteurs"] == "650.00"
    changing = holding(project.stage.database, realm, "cost_settings.read", "cost_settings.write")
    url = f"{RATES}/{costs.labour}/hourly-rates/{YEAR}"
    raised = api.put(url, headers=changing, json={"amount": "75.00", "lock_version": 1})
    assert raised.status_code == 200, raised.text
    copy = base_of(project, amendment)
    assert copy != shared
    assert base_of(project, risk.structure_id) == shared
    assert counter_of(project, shared) == NEVER_BORNE
    assert counter_of(project, copy) != NEVER_BORNE
    assert base_amounts(project, shared)["Monteurs"] == "650.00"
    assert base_amounts(project, copy)["Monteurs"] == "750.00"
    assert amount_of(risk, "Monteurs") == "650.00"
    assert own_state(api, project, risk)[1] is False
    grid = on(project.tree, amendment).items()
    assert {each["difference"] for each in grid} == {"unchanged"}
    amounts = {
        each["estimate_line"]["label"]: each["estimate_line"]["reestimated_amount"]
        for each in grid
        if each["kind"] == "estimate_line"
    }
    assert amounts["Monteurs"] == "750.00"
    kept = dated_at(project, shared)
    units(api, settings_writer(project, realm), "4")
    assert base_of(project, amendment) == copy
    assert dated_at(project, shared) == kept
    assert dated_at(project, copy)[0] == dated_at(project, amendment)[0]
    assert {each["difference"] for each in on(project.tree, amendment).items()} == {"unchanged"}


def finishes(project: Costed, structure_id: str | UUID) -> dict[str, tuple[Any, Any]]:
    """Read the finish of each task of a structure, by its label, around the service."""
    with project.stage.owner.connect() as connection:
        rows = connection.execute(
            select(Task.label, Task.finish_date, Task.finish_hours)
            .join(Node, (Node.project_id == Task.project_id) & (Node.id == Task.node_id))
            .where(Node.structure_id == UUID(str(structure_id)))
        ).all()
    return {row.label: (row.finish_date, row.finish_hours) for row in rows}


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.story("US-4880")
def test_a_named_calendar_changed_redates_the_copy_of_a_shared_base_and_not_the_base_kept(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # [US-4880] (#6769) An amendment and the own estimate of a risk born of one state share a base,
    # which bears a task of sixteen hours with ten hours of labour of the role. The calendar of the
    # role halved redates the main structure: the base is split before it is replayed, the copy
    # the amendment names redated with it — the finish of the task moved, its instant the
    # amendment's —; the base the own estimate keeps holds its dates and its instant (#5083).
    task = project.tree.made("Montage", task={"duration": {"value": "16", "unit": "h"}})
    labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
    Lines(project.tree).made(task, **labour, hours="10")
    risk = declared(api, project, "Renfort")
    amendment = opened_amendment(api, project)
    shared = base_of(project, risk.structure_id)
    assert base_of(project, amendment) == shared
    before = finishes(project, shared)
    kept = dated_at(project, shared)
    changing = settings_writer(project, realm)
    halved(api, changing, calendar_of(api, changing, role=costs.role))
    copy = base_of(project, amendment)
    assert copy != shared
    assert base_of(project, risk.structure_id) == shared
    assert counter_of(project, shared) == NEVER_BORNE
    assert finishes(project, shared) == before
    assert dated_at(project, shared) == kept
    redated = finishes(project, copy)
    assert redated["Montage"] != before["Montage"]
    assert redated["Montage"] == finishes(project, amendment)["Montage"]
    assert dated_at(project, copy)[0] == dated_at(project, amendment)[0]
    assert {each["difference"] for each in on(project.tree, amendment).items()} == {"unchanged"}


def other_labour(project: Costed, costs: Costing) -> tuple[UUID, UUID]:
    """Give a role of a second category of labour, of the nature of the first, rated 70.00; it."""
    act = Act(None, utc_now())
    with project.stage.database.transaction() as session:
        nature = session.scalars(
            select(CostCategory.cost_type_id).where(CostCategory.id == costs.labour)
        ).one()
        draft = CostCategoryDraft("TEC-001", "Techniciens", "641002", nature)
        category = create_cost_category(session, draft, act).cost_category_id
        set_hourly_rate(session, RateKey(category, YEAR), Decimal("70.00"), None, act)
    return add_role(project.stage.database, "TEC", (8, 8, 8, 8, 8, 0, 0), category), category


def amendment_amounts(project: Costed, amendment: str) -> dict[str, str]:
    """Read the re-estimated amounts of the lines of an amendment, by their label."""
    return {
        each["estimate_line"]["label"]: each["estimate_line"]["reestimated_amount"]
        for each in on(project.tree, amendment).items()
        if each["kind"] == "estimate_line"
    }


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.story("US-4880")
def test_a_rate_no_line_of_a_shared_base_employs_leaves_the_base_shared(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # [US-4880] The base an amendment and an own estimate share bears ten hours of the first
    # category of labour; the amendment adds ten hours of a second, at 70.00. Its rate raised to
    # 80.00 prices the line of the amendment, and leaves the base as it is: nothing of it is
    # priced, so it is not split, the amendment and the own estimate naming it still, and the own
    # estimate stays up to date (#6737).
    task = project.tree.made("Montage")
    labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
    Lines(project.tree).made(task, **labour, hours="10")
    risk = declared(api, project, "Renfort")
    amendment = opened_amendment(api, project)
    shared = base_of(project, risk.structure_id)
    assert base_of(project, amendment) == shared
    role, category = other_labour(project, costs)
    branch = on(project.tree, amendment)
    wiring = {"label": "Techniciens", "quantity": "1", "resource_role_id": str(role)}
    Lines(branch).made(branch.made("Câblage"), **wiring, hours="10")
    assert amendment_amounts(project, amendment)["Techniciens"] == "700.00"
    counter, amounts = counter_of(project, shared), base_amounts(project, shared)
    changing = holding(project.stage.database, realm, "cost_settings.read", "cost_settings.write")
    url = f"{RATES}/{category}/hourly-rates/{YEAR}"
    raised = api.put(url, headers=changing, json={"amount": "80.00", "lock_version": 1})
    assert raised.status_code == 200, raised.text
    assert amendment_amounts(project, amendment)["Techniciens"] == "800.00"
    assert base_of(project, amendment) == shared
    assert base_of(project, risk.structure_id) == shared
    assert counter_of(project, shared) == counter
    assert base_amounts(project, shared) == amounts
    assert own_state(api, project, risk)[1] is True


# --- The guard of the tasks left without an hour -------------------------------------------------


def emptied(api: ContractClient, headers: dict[str, str], calendar: str) -> Any:
    """Empty a calendar of its hours, every day at zero; give the answer."""
    found = api.get(f"{CALENDARS}?include_inactive=true", headers=headers).json()["items"]
    read = next(each for each in found if each["calendar_id"] == calendar)
    sent = {
        "label": read["label"],
        "weekly_hours": dict.fromkeys(DAYS, "0"),
        "lock_version": read["lock_version"],
    }
    return api.patch(f"{CALENDARS}/{calendar}", headers=headers, json=sent)


def main_off_the_default(project: Costed) -> None:
    """Give every task of the main structure a line of a role of its own calendar.

    The default calendar emptied then leaves no task of the main structure on it, which refuses.
    """
    role = add_role(project.stage.database, "MAIN", (8, 8, 8, 8, 8, 0, 0))
    for task in project.tasks.values():
        line = {"label": "Main", "quantity": "1", "resource_role_id": str(role), "hours": "4"}
        Lines(project.tree).made(str(task), **line)


def welding(project: Costed, risk: Declared | None) -> UUID:
    """Give a role a calendar of its own, and a line of it to a task: of an own estimate, or main.

    Under a task the own estimate of ``risk`` adds, or, without a risk, under the study of the main
    structure. The role is the only one of its task: its calendar emptied leaves the task idle.
    """
    role = add_role(project.stage.database, "SOUD", (8, 8, 8, 8, 8, 0, 0))
    line = {"label": "Soudure", "quantity": "1", "resource_role_id": str(role), "hours": "4"}
    if risk is None:
        Lines(project.tree).made(str(project.tasks["Étude"]), **line)
    else:
        Lines(risk.own).made(risk.own.made("Poste de soudure", task=TWO_DAYS), **line)
    return role


@pytest.mark.requirement("WF-PLA-0010-A")
@pytest.mark.requirement("WF-PRJ-0040-A")
def test_the_guard_leaves_an_own_estimate_to_its_update_which_refuses_its_task_left_idle(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # The calendar of a role emptied leaves without an hour a task of an own estimate not consumed,
    # which the change does not replay: the guard does not judge it, and the change goes through;
    # the own estimate, out of date, refuses its update, the task named (#5083, US-3090/L4).
    risk = declared(api, project, "Soudure à reprendre")
    role = welding(project, risk)
    changing = settings_writer(project, realm)
    answer = emptied(api, changing, calendar_of(api, changing, role=role))
    assert answer.status_code == 200, answer.text
    assert own_state(api, project, risk)[1] is False
    status, code, params = refusal(rebased(api, project, risk.structure_id))
    assert (status, code) == (422, "TASK_WITHOUT_WORKING_HOURS")
    assert [each["label"] for each in params["tasks"]] == ["Poste de soudure"]
    assert [each["resource_role_id"] for each in params["resource_roles"]] == [str(role)]


@pytest.mark.requirement("WF-PLA-0010-A")
@pytest.mark.requirement("WF-PRJ-0040-A")
def test_the_guard_leaves_an_own_estimate_to_its_update_when_the_default_calendar_is_emptied(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # The default calendar emptied leaves without an hour a task of an own estimate not consumed,
    # on it for want of a line of labour: the guard does not judge it (``tasks_left_idle``), the
    # change goes through; the own estimate, out of date, refuses its update, the task named.
    main_off_the_default(project)
    risk = declared(api, project, "Poste sans main-d'œuvre")
    risk.own.made("Poste sans main-d'œuvre", task=TWO_DAYS)
    changing = settings_writer(project, realm)
    answer = emptied(api, changing, calendar_of(api, changing, role=None))
    assert answer.status_code == 200, answer.text
    assert own_state(api, project, risk)[1] is False
    # The report is a reading: it answers, and names the refusal of the update, the task named;
    # the update itself is refused (422), nothing written.
    headers = project.stage.manager.headers
    asked = api.get(rebase_path(project, risk.structure_id), headers=headers)
    assert asked.status_code == 200, asked.text
    refusals = asked.json()["refusals"]
    assert [each["code"] for each in refusals] == ["TASK_WITHOUT_WORKING_HOURS"]
    assert [each["params"]["tasks"][0]["label"] for each in refusals] == ["Poste sans main-d'œuvre"]
    status, code, params = refusal(rebased(api, project, risk.structure_id))
    assert (status, code) == (422, "TASK_WITHOUT_WORKING_HOURS")
    assert [each["label"] for each in params["tasks"]] == ["Poste sans main-d'œuvre"]
    assert own_state(api, project, risk)[1] is False


@pytest.mark.parametrize("held", ["main", "consumed"])
@pytest.mark.requirement("WF-PLA-0010-A")
@pytest.mark.requirement("WF-PRJ-0040-A")
def test_the_guard_still_refuses_a_task_left_on_the_default_calendar_of_main_or_consumed(
    api: ContractClient, project: Costed, realm: TestRealm, held: str
) -> None:
    # The default calendar emptied, a task on it for want of a line of labour, in the main structure
    # or in an own estimate consumed, which the change replays: refused, the project named.
    if held == "consumed":
        risk = declared(api, project, "Poste sans main-d'œuvre")
        risk.own.made("Poste sans main-d'œuvre", task=TWO_DAYS)
        consumed(project, risk)
    changing = settings_writer(project, realm)
    status, code, params = refusal(emptied(api, changing, calendar_of(api, changing, role=None)))
    assert (status, code) == (422, "TASK_WITHOUT_WORKING_HOURS")
    named = project.stage.project
    assert params["projects"] == [
        {"project_label": named["label"], "project_code": named.get("code")}
    ]


@pytest.mark.parametrize("held", ["main", "consumed"])
@pytest.mark.requirement("WF-PLA-0010-A")
@pytest.mark.requirement("WF-PRJ-0040-A")
def test_the_guard_still_refuses_a_task_of_the_main_structure_or_of_a_consumed_own_estimate(
    api: ContractClient, project: Costed, realm: TestRealm, held: str
) -> None:
    # The same calendar emptied, the task idle in the main structure, or in an own estimate
    # consumed, which the change replays: refused, the project named (WF-ADM-0110).
    risk = None if held == "main" else declared(api, project, "Soudure à reprendre")
    role = welding(project, risk)
    if risk is not None:
        consumed(project, risk)
    changing = settings_writer(project, realm)
    status, code, params = refusal(emptied(api, changing, calendar_of(api, changing, role=role)))
    assert (status, code) == (422, "TASK_WITHOUT_WORKING_HOURS")
    named = project.stage.project
    assert params["projects"] == [
        {"project_label": named["label"], "project_code": named.get("code")}
    ]


# --- What this story leaves as it is -------------------------------------------------------------


@pytest.mark.requirement("WF-PRJ-0040-A")
def test_the_acceptance_of_a_rate_proposal_prices_the_own_estimate_again_at_once(
    api: ContractClient,
    project: Costed,
    costs: Costing,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The behaviour kept while the author decides (a finding of US-3090/L4): ``applyRateUpdate``
    # is the acceptance, by the project manager, of a proposal on his own revision, not a write of
    # the reference; it does not put the own estimate out of date, it prices it again at once —
    # its line, its severity and its provision follow (``reprice_revision`` with the own
    # estimates). Extending the rule to it asks for the marking of US-3090/L3 and the examples of
    # the witness taken up again; this test keeps what is until then.
    risk = declared(api, project, "Renfort")
    task = risk.own.made("Renfort")
    labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
    Lines(risk.own).made(task, **labour, hours="10")
    assert figures(risk) == ("650.00", "195.00")
    mark(project.stage, {"revision_id": str(project.revision_id)})
    later = datetime(YEAR + 1, 1, 12, 10, tzinfo=UTC)
    monkeypatch.setattr("waterfall.api.revisions.utc_now", lambda: later)
    monkeypatch.setattr("waterfall.api.rate_update.utc_now", lambda: later)
    with project.stage.database.transaction() as session:
        set_hourly_rate(
            session, RateKey(costs.labour, YEAR + 1), Decimal("75.00"), None, Act(None, utc_now())
        )
    base = f"{PROJECTS}/{project.project_id}/revisions"
    headers = project.stage.manager.headers
    opened = api.post(base, headers=headers, json={"apply_rate_update": False})
    assert opened.status_code == 201, opened.text
    revision = opened.json()
    # The own estimate the marking pruned has no base to read a severity against: recomposed, as
    # the screen does when it opens its grid, it is whole again, and the acceptance prices it.
    recomposed_all(api, project, revision["revision_id"])
    current = risk.risks.risk(risk.risk, revision["revision_id"])
    assert (current["severity"], current["provision_amount"]) == ("650.00", "195.00")
    sent = {"cost_category_ids": [str(costs.labour)], "lock_version": revision["lock_version"]}
    accepted = api.post(f"{base}/{revision['revision_id']}/rate-update", headers=headers, json=sent)
    assert accepted.status_code == 200, accepted.text
    current = risk.risks.risk(risk.risk, revision["revision_id"])
    assert (current["severity"], current["provision_amount"]) == ("750.00", "225.00")


def lines_of(project: Costed, structure_id: UUID) -> dict[str, tuple[Decimal, Decimal]]:
    """Read the disbursement and the re-estimated amount of each line of a structure, by label."""
    with project.stage.owner.connect() as connection:
        rows = connection.execute(
            select(
                EstimateLine.label, EstimateLine.unit_disbursement, EstimateLine.reestimated_amount
            )
            .join(
                Node,
                (Node.project_id == EstimateLine.project_id) & (Node.id == EstimateLine.node_id),
            )
            .where(Node.structure_id == structure_id)
        ).all()
    return {row.label: (row.unit_disbursement, row.reestimated_amount) for row in rows}


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.requirement("WF-REV-0080-A")
def test_the_recomposition_of_a_pruned_own_estimate_projects_its_disbursements_a_year_on(
    api: ContractClient, project: Costed, monkeypatch: pytest.MonkeyPatch
) -> None:
    # US-4060: the own estimate pruned at the marking is recomposed, in the revision of the year
    # after, from the revision marked; that copy, out of a revision (not within one), projects the
    # disbursements a year at 3 %: the line entered at 200 reads 206.00, and so does its base.
    set_inflation(api, project, "0.03")
    risk = declared(api, project, "Renfort")
    task = risk.own.made("Renfort")
    Lines(risk.own).made(task, **material_of(project, "200.00"), label="Location")
    assert figures(risk) == ("200.00", "60.00")
    mark(project.stage, {"revision_id": str(project.revision_id)})
    later = datetime(YEAR + 1, 1, 12, 10, tzinfo=UTC)
    monkeypatch.setattr("waterfall.api.revisions.utc_now", lambda: later)
    base = f"{PROJECTS}/{project.project_id}/revisions"
    opened = api.post(base, headers=project.stage.manager.headers, json={})
    assert opened.status_code == 201, opened.text
    revision = opened.json()["revision_id"]
    sent: list[str] = []

    def heard(*arguments: Any) -> None:
        if "projected_disbursement" in arguments[2]:
            sent.append(arguments[2])

    engine = project.stage.database.engine
    event.listen(engine, "before_cursor_execute", heard)
    try:
        recomposed_all(api, project, revision)
    finally:
        event.remove(engine, "before_cursor_execute", heard)
    # The disbursements distinct travel as two arrays, unnested: two parameters by disbursement
    # would meet the 65 535 of PostgreSQL past 32 767 of them.
    assert sent
    assert all("unnest(" in each and "VALUES" not in each for each in sent)
    with project.stage.owner.connect() as connection:
        own = connection.execute(
            select(CostStructure.id).where(
                CostStructure.revision_id == UUID(revision), CostStructure.kind == "risk"
            )
        ).scalar_one()
    base_lines = lines_of(project, base_of(project, str(own)))
    held = {"own": lines_of(project, own), "base": base_lines}
    # The line entered at 200, in the own estimate, and the lines its base copies of the main
    # structure (600, 400), each projected a year at 3 %, rounded to the cent.
    assert held["own"]["Location"] == (Decimal("206.00"), Decimal("206.00"))
    assert held["base"] == {
        "Plans": (Decimal("618.00"), Decimal("618.00")),
        "Fabrication": (Decimal("412.00"), Decimal("412.00")),
    }
    # Its severity and its provision follow the line projected; priced again, nothing moves.
    assert (risk.risks.risk(risk.risk, revision)["severity"]) == "206.00"
    assert risk.risks.risk(risk.risk, revision)["provision_amount"] == "61.80"
    with project.stage.owner.begin() as connection:
        session = Session(bind=connection)
        reprice_revision(session, (project.project_id, UUID(revision)), later)
        session.flush()
    again = {"own": lines_of(project, own), "base": lines_of(project, base_of(project, str(own)))}
    assert again == held
    current = risk.risks.risk(risk.risk, revision)
    assert (current["severity"], current["provision_amount"]) == ("206.00", "61.80")
