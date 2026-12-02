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

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import YEAR, Costing, Lines, costing
from installed_reference import holding
from projects_support import Scene
from projects_support import scene as make_scene
from risk_own_estimate_support import declared, figures, rebased, state
from risks_support import Costed, costed

if TYPE_CHECKING:
    from realm import TestRealm
    from risk_own_estimate_support import Declared
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

UNITS = "/api/v1/reference/duration-units"
RATES = "/api/v1/reference/cost-categories"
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
    changing = holding(project.stage.database, realm, "resource_settings.write")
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
