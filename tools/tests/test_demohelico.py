# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The helicopter health monitoring system is built by the rules of the demonstration set.

It is an offer in progress: what the loader would refuse is computed here, on the file alone — the
years of the grid of the rates, events that are past, the keys the reference knows.
"""

import json
from datetime import date, timedelta
from itertools import pairwise
from typing import Any

from wftools import demodata, demodrone, demohelico, demohelicostory, demoreference
from wftools.demodrone import RATE_YEAR
from wftools.demojson import Writer

WRITER = Writer(RATE_YEAR)
OFFERS = 4
SOFTWARE = "LOG"


def _document() -> dict[str, Any]:
    return json.loads(demodata.projects()["projects/helico.json"])["value"]


def _replayed() -> list[dict[str, Any]]:
    """Give the tasks of the project as each event of its file leaves them."""
    tasks: dict[str, Any] = {}
    states: list[dict[str, Any]] = []
    for event in _document()["events"]:
        for change in event.get("changes", ()):
            if change["op"] == "add":
                tasks[change["task"]["key"]] = dict(change["task"])
            elif change["op"] == "remove":
                gone = {change["task"]}
                for key, task in tasks.items():
                    if task.get("parent") in gone:
                        gone.add(key)
                for key in gone:
                    del tasks[key]
                for task in tasks.values():
                    held = task.get("links", [])
                    task["links"] = [each for each in held if each["after"] not in gone]
            elif change["op"] in ("set", "lines"):
                task = tasks[change["task"]]
                task.update({k: v for k, v in change.items() if k not in ("op", "task")})
        states.append({key: dict(value) for key, value in tasks.items()})
    return states


def _produced(tasks: dict[str, Any], key: str) -> set[str]:
    found = set(tasks[key].get("produces", ()))
    for name, task in tasks.items():
        if task.get("parent") == key:
            found |= _produced(tasks, name)
    return found


def _inputs(tasks: dict[str, Any], key: str) -> set[str]:
    found: set[str] = set()
    current: str | None = key
    while current is not None:
        for link in tasks[current].get("links", ()):
            found |= _produced(tasks, link["after"])
        current = tasks[current].get("parent")
    return found


def _lines(tasks: dict[str, Any]) -> list[dict[str, Any]]:
    return [line for task in tasks.values() for line in task.get("lines", ())]


def _amount(line: dict[str, Any]) -> float:
    if "role" in line:
        return float(line["hours"]) * WRITER.rate(line["role"])
    return float(line["unit_disbursement"]) * float(line["quantity"])


def _total(tasks: dict[str, Any]) -> float:
    return sum(_amount(line) for line in _lines(tasks))


def _on(when: dict[str, Any], year: int, month: int) -> date:
    """Give the day of a relative date for an anchor, as the loader counts it."""
    count = year * 12 + month - 1 + when["month"]
    first = date(count // 12, count % 12 + 1, 1)
    if when["day"] == "first_monday":
        return first + timedelta(days=(7 - first.weekday()) % 7)
    return first.replace(day=when["day"])


def _covered(events: list[dict[str, Any]]) -> list[float]:
    """Give what the risks cover after each event: the sum of severity times probability."""
    severity: dict[str, float] = {}
    probability: dict[str, float] = {}
    found: list[float] = []
    for event in events:
        for change in event["risks"]:
            if change["op"] == "declare":
                severity[change["key"]] = _total({each["key"]: each for each in change["tasks"]})
            probability[change["key"]] = float(change["probability"])
        found.append(sum(severity[key] * probability[key] for key in severity))
    return found


def test_the_inputs_of_each_task_are_what_its_predecessors_hand_over() -> None:
    for tasks in _replayed():
        for key, task in tasks.items():
            lines = task.get("lines", ())
            if task.get("milestone") or not any("role" in line for line in lines):
                continue
            listed = task["description"].split("\nEntrées : ")[1].split("\nSorties : ")[0]
            expected = _inputs(tasks, key)
            assert set(listed.removesuffix(".").split(" ; ")) == (expected or {"contrat"}), key


def test_every_round_holds_two_to_three_hundred_tasks_and_lines_on_the_leaves_alone() -> None:
    for tasks in _replayed():
        parents = {task.get("parent") for task in tasks.values()}
        assert 200 <= len(tasks) <= 300, len(tasks)
        assert all(not task.get("lines") for key, task in tasks.items() if key in parents)
        assert all(len(task.get("lines", ())) <= 3 for task in tasks.values())


def test_a_broken_down_task_holds_three_or_four_subtasks() -> None:
    tasks = _replayed()[-1]
    children: dict[str | None, list[str]] = {}
    for key, task in tasks.items():
        children.setdefault(task.get("parent"), []).append(key)
    recaps = [
        key
        for key, held in children.items()
        if key is not None
        and all(each.startswith(f"{key}-") for each in held)
        and all(int(tasks[each].get("duration", "99d").removesuffix("d")) <= 10 for each in held)
    ]
    assert len(recaps) >= 10
    for key in recaps:
        assert len(children[key]) in (3, 4), key


def test_each_order_item_is_borne_by_one_task() -> None:
    for tasks in _replayed():
        borne = [task["order_item"] for task in tasks.values() if "order_item" in task]
        assert len(borne) == len(set(borne))


def test_each_purchase_is_committed_by_its_order_after_the_time_its_supplier_announced() -> None:
    for tasks in _replayed():
        deliveries = {key: task for key, task in tasks.items() if key.startswith("liv-")}
        purchases = {key: task for key, task in deliveries.items() if task.get("lines")}
        assert purchases
        for key, task in purchases.items():
            order = key.replace("liv-", "cmd-", 1)
            [link] = task["links"]
            assert link["after"] == order, key
            weeks, odd = divmod(int(link["lag"].removesuffix("d")), 5)
            assert not odd
            assert tasks[order]["milestone"]
            assert tasks[order]["description"].endswith(f" : {weeks} semaines."), key
            assert [line["engaged_by"] for line in task["lines"]] == [order], key


def test_each_subcontract_is_paid_by_its_four_milestones() -> None:
    tasks = _replayed()[-1]
    for key in ("st-q", "st-inst", "st-capt"):
        amounts = [
            int(tasks[f"{key}-{stage}"]["lines"][0]["unit_disbursement"])
            for stage in ("sig", "pdr", "cdr", "rec")
        ]
        total = sum(amounts)
        assert [amount * 100 // total for amount in amounts] == [20, 25, 25, 30], key


def test_the_support_is_priced_from_its_parameters() -> None:
    first = demohelico.support(demohelico.FIRST.fleet)
    fourth = demohelico.support(demohelico.FOURTH.fleet)
    assert (first.failures, first.repair_hours, first.stock) == (3.5, 28, 2)
    assert (round(fourth.failures, 1), fourth.repair_hours, fourth.stock) == (2.9, 23, 2)
    document = _document()
    assert fourth.figures() in document["project"]["description"]
    assert first.figures() in document["events"][0]["description"]
    states = _replayed()
    for tasks, year, years in ((states[0], first, 5), (states[-1], fourth, 3)):
        held = [task for key, task in tasks.items() if key.startswith("mco-an")]
        assert len(held) == years
        for task in held:
            assert year.figures() in task["description"]
            steering, repair, parts = task["lines"]
            assert steering["hours"] == str(demohelico.STEERING_HOURS)
            assert repair["hours"] == str(year.repair_hours)
            assert parts["quantity"] == str(round(year.failures))
        assert tasks["liv-rmco"]["lines"][0]["quantity"] == str(year.stock)


def test_the_optional_tranches_are_the_series_and_the_support_never_the_first_article() -> None:
    plan = demohelicostory.plans()[OFFERS]
    firm = demohelico.firm(plan)
    optional = {key for key in plan.items if key not in firm.items}
    assert {"opt-serie", "lot1-mont", "liv-flotte", "opt-mco", "mco-an1"} <= optional
    assert {"fai-fab", "fai-ctl", "prr", "recette"} <= set(firm.items)
    assert all(plan.items[key].package in demohelico.OPTIONS for key in ("opt-serie", "opt-mco"))


def test_the_project_is_an_offer_in_progress_without_a_code_nor_a_reference() -> None:
    document = _document()
    kinds = [each["type"] for each in document["events"]]
    assert kinds == ["offer"] * OFFERS + ["draft"]
    names = [each["name"] for each in document["events"][:OFFERS]]
    assert names == [f"Offre v{number}" for number in range(1, OFFERS + 1)]
    # The code is entered with the order, and no order comes: the project bears none.
    assert document["project"]["code_at"] == "order"
    assert all(each["description"] for each in document["events"][:OFFERS])


def test_the_first_offer_is_the_dearest_and_each_round_spares_money_or_time() -> None:
    plans = demohelicostory.plans()
    states = _replayed()
    amounts = [_total(tasks) for tasks in states[:OFFERS]]
    months = [demohelico.months(plans[number]) for number in range(1, OFFERS + 1)]
    for number in range(1, OFFERS + 1):
        assert round(amounts[number - 1]) == round(WRITER.budget(plans[number])), number
    assert amounts[0] == max(amounts)
    assert all(later < earlier for earlier, later in pairwise(amounts))
    # Second and fourth rounds for the budget, third for the time.
    assert amounts[1] < 0.97 * amounts[0]
    assert months[1] == months[0]
    assert months[2] <= months[1] - 4
    assert amounts[3] < 0.96 * amounts[2]
    assert 48 <= months[3] < months[0] <= 60


def test_the_risks_cover_about_fifteen_percent_of_the_first_offer() -> None:
    document = _document()
    events = document["events"]
    declared = [each for each in events[0]["risks"] if each["op"] == "declare"]
    assert len(declared) == 10
    states = _replayed()
    covered = _covered(events)
    shares = [cover / _total(tasks) for cover, tasks in zip(covered, states, strict=True)]
    assert 0.14 <= shares[0] <= 0.16, shares
    assert all(0.10 <= share <= 0.18 for share in shares[:OFFERS]), shares
    # Each round after the first adds, dismisses or lowers a risk.
    assert all(each["risks"] for each in events[1:])
    ops = {change["op"] for each in events[1:] for change in each["risks"]}
    states_named = {change.get("state") for each in events[1:] for change in each["risks"]}
    assert ops == {"declare", "review"}
    assert {"dismissed", "identified"} <= states_named


def test_a_risk_names_what_the_project_holds_and_no_role_of_the_software() -> None:
    document = _document()
    states = _replayed()
    known: set[str] = set()
    for event, tasks in zip(document["events"], states, strict=True):
        for change in event["risks"]:
            if change["op"] != "declare":
                assert change["key"] in known
                continue
            known.add(change["key"])
            assert change["provision_task"] in tasks
            for task in change["tasks"]:
                assert all(link["after"] in tasks for link in task["links"])
                for line in task["lines"]:
                    assert line["subproject"] != SOFTWARE, change["key"]
    # What an own estimate follows stays in the plan to the last round.
    anchors = {
        link["after"]
        for event in document["events"]
        for change in event["risks"]
        if change["op"] == "declare"
        for task in change["tasks"]
        for link in task["links"]
    }
    assert all(anchors <= set(tasks) for tasks in states)


def test_the_round_in_progress_empties_the_lines_of_the_software_and_no_other() -> None:
    states = _replayed()
    marked, current = states[OFFERS - 1], states[-1]
    software = {code for code, _label, node, *_ in demoreference.ROLES if node == SOFTWARE}
    assert all(float(line["hours"]) > 0 for line in _lines(marked) if "role" in line)
    emptied = [line for line in _lines(current) if line.get("subproject") == SOFTWARE]
    assert len(emptied) > 40
    for line in emptied:
        # The line stays, with its role and its label: its hours alone are nought.
        assert line["role"] in software
        assert line["label"]
        assert float(line["hours"]) == 0
    others = [line for line in _lines(current) if line.get("subproject") != SOFTWARE]
    assert all(line.get("role") not in software for line in others)
    assert all(float(line["hours"]) > 0 for line in others if "role" in line)
    assert all(float(line["quantity"]) > 0 for line in others if "role" not in line)
    # The tasks of the software are all there, the one the round adds too.
    assert set(marked) < set(current)
    assert [line["hours"] for line in current["dev-tele"]["lines"]] == ["0"]


def test_the_dates_hold_in_the_grid_of_the_rates_and_the_events_are_past() -> None:
    document = _document()
    events = [document["created"], *(each["at"] for each in document["events"])]
    dated = [*events, document["planning_start"]]
    years = set(demoreference.YEARS)
    # From the anchor of today to the last one the grid of the rates allows.
    for year, month in ((2026, 12), (2027, 6), (2029, 9)):
        assert {_on(when, year, month).year for when in dated} <= years, (year, month)
        # The anchor is a month whose first Monday is past: so is what comes before that Monday.
        monday = _on({"month": 0, "day": "first_monday"}, year, month)
        days = [_on(when, year, month) for when in events]
        assert all(day < monday for day in days)
        assert days == sorted(set(days))
        # The order is expected, not received: the planning starts after the anchor.
        assert _on(document["planning_start"], year, month) > monday


def test_what_the_file_names_is_known_to_the_reference() -> None:
    document = _document()
    accounts = json.loads(demodata.files()["accounts.json"])["value"]["accounts"]
    assert {each["email"] for each in document["contributors"]} <= {
        each["email"] for each in accounts
    }
    assert document["project"]["activity"] == "DA"
    roles = {code for code, *_ in demoreference.ROLES}
    categories = {code for code, *_ in demoreference.CATEGORIES}
    subprojects = {each["key"] for each in document["subprojects"]}
    assert subprojects == {key for key, _label in demodrone.SUBPROJECTS}
    packages = {each["key"] for each in document["work_packages"]}
    items = {item["key"] for each in document["work_packages"] for item in each["order_items"]}
    timelines = {each["key"] for each in document["timelines"]}
    for tasks in _replayed():
        for key, task in tasks.items():
            assert task.get("parent") is None or task["parent"] in tasks, key
            assert all(link["after"] in tasks for link in task.get("links", ())), key
            assert task.get("work_package") is None or task["work_package"] in packages, key
            assert task.get("order_item") is None or task["order_item"] in items, key
            named = {each.get("timeline") for each in task.get("inscriptions", ())} - {None}
            assert named <= timelines, key
            for line in task.get("lines", ()):
                assert line.get("role") is None or line["role"] in roles, key
                assert line.get("category") is None or line["category"] in categories, key
                assert line.get("subproject") is None or line["subproject"] in subprojects, key
                assert line.get("engaged_by") is None or line["engaged_by"] in tasks, key
