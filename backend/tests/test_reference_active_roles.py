# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A category, a nature or a calendar an active role carries is not deactivated (US-4100, #5734).

The service is loaded with the witness, whose roles are attached to the categories of labour and to
the calendars: two of the five are deactivated (``AUTOM`` and ``PROG-AUTO``), which carry nothing.
The refusals are compared with the examples the contract gives, the commands of the lists with the
conditions the refusal gives, and each refusal is followed by the deactivation that succeeds once
the roles are deactivated or attached elsewhere (WF-REF-0010-A).
"""

from typing import TYPE_CHECKING, Any

import pytest
from cost_settings_examples import CATEGORIES, LABOUR, TYPES, commands, example, new_category
from cost_settings_examples import new_type as create_type

if TYPE_CHECKING:
    from support import ContractClient, PartSessions, ReferenceSessions

    from waterfall.platform.database import Database

ROLES = "/api/v1/reference/resource-roles"
CALENDARS = "/api/v1/reference/calendars"
STANDARD = "01926f3a-7c00-7000-8000-000000000481"
FOUR_DAYS = "01926f3a-7c00-7000-8000-000000000482"
ELECTRICAL_OFFICE = "01926f3a-7c00-7000-8000-000000000471"
ENGINEERING = "01926f3a-7c00-7000-8000-000000000402"
MO_003 = "01926f3a-7c00-7000-8000-000400000000"
# The key that names each kind of object in its list.
KEYS = {
    CATEGORIES: "cost_category_id",
    TYPES: "cost_type_id",
    ROLES: "resource_role_id",
    CALENDARS: "calendar_id",
}


@pytest.fixture
def costs(witness: Database, reference_sessions: ReferenceSessions) -> PartSessions:
    """Give the three sessions of the cost settings on a service loaded with the witness."""
    del witness
    return reference_sessions("cost_settings")


@pytest.fixture
def resources(costs: PartSessions, reference_sessions: ReferenceSessions) -> PartSessions:
    """Give the three sessions of the resource settings, the witness loaded."""
    del costs
    return reference_sessions("resource_settings")


def without_correlation(response: Any) -> dict[str, Any]:
    """Give a refusal without its identifier of correlation, which no example can tell."""
    return {key: value for key, value in response.json().items() if key != "correlation_id"}


def listed(api: ContractClient, headers: dict[str, str], url: str, query: str) -> list[Any]:
    """Read a list, deactivated objects included, and expect it."""
    response = api.get(f"{url}?include_inactive=true&limit=500&{query}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def one(api: ContractClient, headers: dict[str, str], url: str, key: str, value: str) -> Any:
    """Read the one object of a list, deactivated ones included, that bears a value of a field."""
    found = [each for each in listed(api, headers, url, "") if each[key] == value]
    assert len(found) == 1
    return found[0]


def role(api: ContractClient, headers: dict[str, str], code: str) -> dict[str, Any]:
    """Read a role by its code, deactivated ones included."""
    return one(api, headers, ROLES, "code", code)


def written(items: list[dict[str, Any]]) -> list[tuple[str, bool, int]]:
    """Give what a write of a category changes: its state and its counter."""
    return [(each["cost_category_id"], each["is_active"], each["lock_version"]) for each in items]


def state_of(item: dict[str, Any], command: str) -> tuple[bool, list[str]]:
    """Give whether a command of an object is available, and the conditions it lacks."""
    (found,) = [each for each in commands(item) if each[0] == command]
    return found[1], found[2]


def switch(api: ContractClient, headers: dict[str, str], url: str, item: Any, *, on: bool) -> Any:
    """Deactivate or reactivate an object at the version it was read at."""
    identifier = item[KEYS[url]]
    sent = {"is_active": on, "lock_version": item["lock_version"]}
    return api.put(f"{url}/{identifier}/activation", headers=headers, json=sent)


def retire(api: ContractClient, headers: dict[str, str], code: str) -> None:
    """Deactivate a role of the witness by its code."""
    response = switch(api, headers, ROLES, role(api, headers, code), on=False)
    assert response.status_code == 200, response.text


def attach(api: ContractClient, headers: dict[str, str], code: str, **changes: object) -> None:
    """Give a role of the witness another category or calendar, the rest unchanged."""
    read = role(api, headers, code)
    sent = {
        "code": read["code"],
        "label": read["label"],
        "cost_category_id": read["cost_category_id"],
        "calendar_id": read["calendar_id"],
        "capacity": {"headcount": read["capacity"]["headcount"]},
        "lock_version": read["lock_version"],
        **changes,
    }
    response = api.patch(f"{ROLES}/{read['resource_role_id']}", headers=headers, json=sent)
    assert response.status_code == 200, response.text


@pytest.mark.requirement("WF-REF-0010-A")
@pytest.mark.story("US-4100")
def test_a_category_an_active_role_carries_is_not_deactivated_until_each_is_deactivated_or_moved(
    api: ContractClient, costs: PartSessions, resources: PartSessions
) -> None:
    # « La désactivation d'une catégorie que porte un rôle de ressource actif est refusée et nomme
    # ce rôle ; elle aboutit une fois le rôle désactivé ou passé à une autre catégorie. » The
    # engineering category carries two active roles, and two deactivated that count for nothing.
    headers = costs.changing
    category = one(api, headers, CATEGORIES, "cost_category_id", ENGINEERING)
    assert state_of(category, "deactivate") == (False, ["cost_category_without_active_role"])
    refused = switch(api, headers, CATEGORIES, category, on=False)
    assert refused.status_code == 409
    assert without_correlation(refused) == {
        key: value
        for key, value in example("cost_category_deactivation_active_roles").items()
        if key != "correlation_id"
    }
    # Nothing is written: the category is read as it was, active, at its version.
    unchanged = one(api, headers, CATEGORIES, "cost_category_id", ENGINEERING)
    assert (unchanged["is_active"], unchanged["lock_version"]) == (True, category["lock_version"])
    # One role deactivated, the other still carries it, and alone it is named.
    retire(api, resources.changing, "MONT-CAB")
    again = switch(api, headers, CATEGORIES, category, on=False)
    assert [each["code"] for each in again.json()["params"]["resource_roles"]] == ["ING-ELEC"]
    # The last one passed to another category of labour: the deactivation succeeds.
    attach(api, resources.changing, "ING-ELEC", cost_category_id=MO_003)
    freed = one(api, headers, CATEGORIES, "cost_category_id", ENGINEERING)
    assert state_of(freed, "deactivate") == (True, [])
    off = switch(api, headers, CATEGORIES, freed, on=False)
    assert (off.status_code, off.json()["is_active"]) == (200, False)


@pytest.mark.requirement("WF-REF-0010-A")
@pytest.mark.story("US-4100")
def test_a_nature_whose_category_an_active_role_carries_deactivates_none_until_each_is_released(
    api: ContractClient, costs: PartSessions, resources: PartSessions
) -> None:
    # « La désactivation d'une nature désactive ses catégories. » : quand aucune de ses catégories
    # n'est portée par un rôle actif ; sinon elle est refusée et nomme ces rôles, et aucune
    # catégorie n'est désactivée.
    headers = costs.changing
    nature = one(api, headers, TYPES, "cost_type_id", str(LABOUR))
    assert state_of(nature, "deactivate") == (False, ["cost_type_without_active_role"])
    refused = switch(api, headers, TYPES, nature, on=False)
    assert refused.status_code == 409
    assert without_correlation(refused) == {
        key: value
        for key, value in example("cost_type_deactivation_active_roles").items()
        if key != "correlation_id"
    }
    before = listed(api, headers, CATEGORIES, f"cost_type_id={LABOUR}")
    assert before
    assert all(each["is_active"] for each in before)
    for code in ("ING-ELEC", "MONT-CAB"):
        retire(api, resources.changing, code)
    # The roles of one category are released, those of another are not: still refused, named.
    partial = switch(api, headers, TYPES, nature, on=False)
    assert [each["code"] for each in partial.json()["params"]["resource_roles"]] == ["TECH-MES"]
    # The refusal writes nothing: the commands change with the roles, states and counters do not.
    kept = listed(api, headers, CATEGORIES, f"cost_type_id={LABOUR}")
    assert written(kept) == written(before)
    other = create_type(api, headers, "LAB-Y")
    elsewhere = new_category(api, headers, "CAT-Y", other["cost_type_id"])
    attach(api, resources.changing, "TECH-MES", cost_category_id=elsewhere["cost_category_id"])
    released = one(api, headers, TYPES, "cost_type_id", str(LABOUR))
    assert state_of(released, "deactivate") == (True, [])
    off = switch(api, headers, TYPES, released, on=False)
    assert (off.status_code, off.json()["is_active"]) == (200, False)
    after = listed(api, headers, CATEGORIES, f"cost_type_id={LABOUR}")
    assert len(after) == len(before)
    assert not any(each["is_active"] for each in after)


@pytest.mark.requirement("WF-REF-0010-A")
@pytest.mark.story("US-4100")
def test_a_role_on_a_category_deactivated_already_does_not_keep_its_nature_active(
    api: ContractClient, costs: PartSessions, resources: PartSessions
) -> None:
    # The rule judges the deactivation, not the state: a role reactivated on a category deactivated
    # since (its category may stay deactivated) is not a reason to refuse the nature, whose active
    # categories alone it deactivates.
    headers = costs.changing
    nature = create_type(api, headers, "LAB-X")
    closed = new_category(api, headers, "CAT-X1", nature["cost_type_id"])
    new_category(api, headers, "CAT-X2", nature["cost_type_id"])
    sent = {
        "code": "ROLE-X",
        "label": "Rôle X",
        "org_node_id": ELECTRICAL_OFFICE,
        "cost_category_id": closed["cost_category_id"],
        "calendar_id": STANDARD,
        "capacity": {"headcount": "1"},
    }
    created = api.post(ROLES, headers=resources.changing, json=sent)
    assert created.status_code == 201, created.text
    retire(api, resources.changing, "ROLE-X")
    assert switch(api, headers, CATEGORIES, closed, on=False).status_code == 200
    held = role(api, resources.changing, "ROLE-X")
    reopened = switch(api, resources.changing, ROLES, held, on=True)
    assert reopened.status_code == 200, reopened.text
    fresh = one(api, headers, TYPES, "cost_type_id", nature["cost_type_id"])
    assert state_of(fresh, "deactivate") == (True, [])
    assert switch(api, headers, TYPES, fresh, on=False).status_code == 200


@pytest.mark.requirement("WF-REF-0010-A")
@pytest.mark.story("US-4100")
def test_a_calendar_an_active_role_works_to_is_not_deactivated_until_each_is_released(
    api: ContractClient, resources: PartSessions
) -> None:
    # « La désactivation d'un calendrier que porte un rôle actif est refusée […] elle aboutit une
    # fois le rôle désactivé ou passé à un autre calendrier. » The week of four days is worked to
    # by one active role.
    headers = resources.changing
    calendar = one(api, headers, CALENDARS, "calendar_id", FOUR_DAYS)
    assert state_of(calendar, "deactivate") == (False, ["calendar_without_active_role"])
    refused = switch(api, headers, CALENDARS, calendar, on=False)
    assert refused.status_code == 409
    assert without_correlation(refused) == {
        key: value
        for key, value in example("calendar_deactivation_active_roles").items()
        if key != "correlation_id"
    }
    unchanged = one(api, headers, CALENDARS, "calendar_id", FOUR_DAYS)
    assert (unchanged["is_active"], unchanged["lock_version"]) == (True, calendar["lock_version"])
    # Passed to another calendar: the deactivation succeeds, and the role keeps its attachment.
    attach(api, headers, "MONT-CAB", calendar_id=STANDARD)
    freed = one(api, headers, CALENDARS, "calendar_id", FOUR_DAYS)
    assert state_of(freed, "deactivate") == (True, [])
    off = switch(api, headers, CALENDARS, freed, on=False)
    assert (off.status_code, off.json()["is_active"]) == (200, False)


@pytest.mark.requirement("WF-REF-0010-A")
@pytest.mark.story("US-4100")
def test_a_calendar_whose_last_active_role_is_deactivated_is_deactivated(
    api: ContractClient, resources: PartSessions
) -> None:
    headers = resources.changing
    retire(api, headers, "MONT-CAB")
    calendar = one(api, headers, CALENDARS, "calendar_id", FOUR_DAYS)
    assert state_of(calendar, "deactivate") == (True, [])
    assert switch(api, headers, CALENDARS, calendar, on=False).status_code == 200


@pytest.mark.requirement("WF-REF-0010-A")
@pytest.mark.story("US-4100")
def test_the_default_calendar_is_refused_for_being_the_default_before_its_roles(
    api: ContractClient, resources: PartSessions
) -> None:
    # The two conditions lack, in the order of the contract: the refusal names the first alone.
    headers = resources.changing
    default = one(api, headers, CALENDARS, "calendar_id", STANDARD)
    assert state_of(default, "deactivate") == (
        False,
        ["calendar_not_default", "calendar_without_active_role"],
    )
    refused = switch(api, headers, CALENDARS, default, on=False)
    assert refused.status_code == 409
    assert refused.json()["code"] == "STATE_FORBIDS_OPERATION"
    assert refused.json()["params"] == {"missing_condition": "calendar_not_default"}
