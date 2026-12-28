# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The demonstration set is the one its generator writes, and its tasks hang together."""

import json
from typing import Any

from wftools import demodata


def _replayed() -> list[dict[str, Any]]:
    """Give the tasks of the drone as each event of its file leaves them."""
    document = json.loads(demodata.projects()["projects/drone.json"])
    tasks: dict[str, Any] = {}
    states: list[dict[str, Any]] = []
    for event in document["value"]["events"]:
        for change in event.get("changes", ()):
            if change["op"] == "add":
                tasks[change["task"]["key"]] = dict(change["task"])
            elif change["op"] == "remove":
                del tasks[change["task"]]
                for task in tasks.values():
                    held = task.get("links", [])
                    task["links"] = [each for each in held if each["after"] != change["task"]]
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


def _labour(task: dict[str, Any]) -> bool:
    return any("role" in line for line in task.get("lines", ()))


def test_the_versioned_files_are_those_the_generator_writes() -> None:
    assert demodata.stale() == []


def test_the_inputs_of_each_task_are_what_its_predecessors_hand_over() -> None:
    for tasks in _replayed():
        for key, task in tasks.items():
            if task.get("milestone") or not _labour(task):
                continue
            described = task["description"]
            listed = described.split("\nEntrées : ")[1].split("\nSorties : ")[0]
            expected = _inputs(tasks, key)
            assert set(listed.removesuffix(".").split(" ; ")) == (expected or {"contrat"}), key


def test_the_drone_holds_two_to_two_hundred_and_fifty_tasks_and_milestones() -> None:
    tasks = _replayed()[-1]
    parents = {task.get("parent") for task in tasks.values()}
    leaves = [key for key in tasks if key not in parents]
    assert 200 <= len(leaves) <= 250, len(leaves)


def test_every_task_of_the_drone_bears_at_most_three_lines() -> None:
    assert all(len(task.get("lines", ())) <= 3 for task in _replayed()[-1].values())


def test_each_purchase_is_committed_by_its_order_milestone() -> None:
    tasks = _replayed()[-1]
    purchases = {key: task for key, task in tasks.items() if key.startswith("liv-")}
    assert purchases
    for key, task in purchases.items():
        order = key.replace("liv-", "cmd-", 1)
        assert tasks[order]["milestone"]
        assert [link["after"] for link in task["links"]] == [order], key
        assert [line["engaged_by"] for line in task["lines"]] == [order], key
