# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The communication station is built by the rules of the demonstration set."""

import json
from typing import Any

from wftools import demodata, demostation


def _document() -> dict[str, Any]:
    return json.loads(demodata.projects()["projects/station.json"])["value"]


def _replayed() -> list[dict[str, Any]]:
    """Give the tasks of the station as each event of its file leaves them."""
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


def test_the_inputs_of_each_task_are_what_its_predecessors_hand_over() -> None:
    for tasks in _replayed():
        for key, task in tasks.items():
            lines = task.get("lines", ())
            if task.get("milestone") or not any("role" in line for line in lines):
                continue
            listed = task["description"].split("\nEntrées : ")[1].split("\nSorties : ")[0]
            expected = _inputs(tasks, key)
            assert set(listed.removesuffix(".").split(" ; ")) == (expected or {"contrat"}), key


def test_the_station_holds_its_tasks_and_lines_on_the_leaves_alone() -> None:
    tasks = _replayed()[-1]
    parents = {task.get("parent") for task in tasks.values()}
    assert 280 <= len(tasks) <= 360, len(tasks)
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
    assert recaps
    for key in recaps:
        assert len(children[key]) in (3, 4), key


def test_each_order_item_is_borne_by_one_task() -> None:
    for tasks in _replayed():
        borne = [task["order_item"] for task in tasks.values() if "order_item" in task]
        assert len(borne) == len(set(borne))


def test_each_purchase_is_committed_by_its_order_after_the_confirmed_time() -> None:
    tasks = _replayed()[-1]
    deliveries = {key: task for key, task in tasks.items() if key.startswith("liv-")}
    purchases = {key: task for key, task in deliveries.items() if task.get("lines")}
    assert purchases
    for key, task in purchases.items():
        order = key.replace("liv-", "cmd-", 1)
        [link] = task["links"]
        assert link["after"] == order, key
        assert int(link["lag"].removesuffix("d")) % 5 == 0
        assert "AR reçu le {fin}" in tasks[order]["description"]
        assert [line["engaged_by"] for line in task["lines"]] == [order], key


def test_each_subcontract_is_paid_by_its_four_milestones() -> None:
    tasks = _replayed()[-1]
    for key in ("st-rf", "st-q"):
        amounts = [
            int(tasks[f"{key}-{stage}"]["lines"][0]["unit_disbursement"])
            for stage in ("sig", "pdr", "cdr", "rec")
        ]
        total = sum(amounts)
        assert [amount * 100 // total for amount in amounts] == [20, 25, 25, 30], key


def test_the_support_is_priced_from_its_parameters() -> None:
    predicted = demostation.support(demostation.MTBF_PREDICTED)
    measured = demostation.support(demostation.MTBF_MEASURED)
    assert (predicted.failures, predicted.repair_hours, predicted.stock) == (15, 90, 5)
    assert (round(measured.failures, 1), measured.repair_hours, measured.stock) == (21.8, 131, 7)
    assert predicted.figures() in _document()["project"]["description"]


def test_the_review_of_the_measure_estimates_the_support_again() -> None:
    reviews = [each for each in _document()["events"] if each["type"] == "review"]
    priced = [
        (rank, change)
        for rank, review in enumerate(reviews, start=1)
        for change in review["changes"]
        if change["op"] == "estimate" and change["task"].startswith(("mco-", "liv-rmco"))
    ]
    assert {rank for rank, _ in priced} == {15}
    assert "MTBF de 5500" in reviews[14]["description"]


def test_the_costs_of_the_station_change_from_offer_to_offer() -> None:
    offers = [each for each in _document()["events"] if each["type"] == "offer"]
    assert [each["name"] for each in offers] == ["Offre v1", "Offre v2", "Offre v3"]
    assert offers[1]["description"].startswith("Optimisation budgétaire")
    assert offers[2]["description"].startswith("Optimisation de délai")
