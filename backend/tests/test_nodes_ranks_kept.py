# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The writes that shift no sibling give back every node whose version they advanced (US-3910/L1).

``moveNodes`` and ``createNode`` give back the siblings whose rank they change (``NodesWritten``);
the deletion of a task that bears provisions and the paste that creates lines place what they
write after the others, and move no sibling (``docs/api/DECISIONS.md``, « Une écriture rend les
frères dont elle a déplacé le rang »). Each test compares the version of every node read again
with the one the answer gave, and with the one read before.
"""

from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import Costing, Lines, costing
from nodes_support import Tree, opened, signed_in
from paste_support import applied, planned
from projects_support import scene as make_scene
from risks_support import STUDY, Risks, costed, declared

if TYPE_CHECKING:
    from projects_support import Person, Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

MATERIAL = "Matériel électrique"


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


@pytest.fixture
def who(stage: Scene, realm: TestRealm) -> Person:
    """Give a contributor of the project whose token carries a session of sign-in."""
    return signed_in(stage, realm)


def versions(tree: Tree) -> dict[str, int]:
    """Read the version of each node of the structure."""
    return {each["node_id"]: each["lock_version"] for each in tree.items()}


def assert_each_advanced_node_given(
    read: dict[str, int], now: dict[str, int], body: dict[str, Any]
) -> None:
    """Assert that every node whose version advanced is given at it, and none given at another."""
    given = {each["node_id"]: each["lock_version"] for each in body["nodes"]}
    given.update({each["node_id"]: each["lock_version"] for each in body.get("ancestors", [])})
    for node_id, version in now.items():
        if node_id in read and version != read[node_id]:
            assert given.get(node_id) == version, node_id
    for node_id, version in given.items():
        assert now[node_id] == version, node_id


@pytest.mark.story("US-3910")
def test_the_deletion_of_a_task_that_bears_a_provision_moves_no_sibling_of_the_line_it_carries(
    api: ContractClient, stage: Scene, costs: Costing
) -> None:
    # The provision of « Étude » goes under « Réalisation », which bears a line already, after it:
    # that line keeps its rank and its version, and the provision is the only node given.
    project = costed(api, stage, costs)
    risk = declared(project)
    tree, making = project.tree, project.tasks["Réalisation"]
    read = versions(tree)
    bearer = next(each for each in tree.items() if each["node_id"] == str(risk.provision_node_id))
    siblings = [
        each["node_id"]
        for each in tree.items()
        if each["kind"] == "estimate_line" and each["parent_id"] == str(making)
    ]
    assert len(siblings) == 1
    study = tree.node(str(project.tasks[STUDY]))
    answer = Risks(api, project).delete(study)
    assert answer.status_code == 200, answer.text
    body = answer.json()
    now = versions(tree)
    assert [each["node_id"] for each in body["nodes"]] == [bearer["node_id"]]
    assert now[bearer["node_id"]] == body["nodes"][0]["lock_version"]
    assert_each_advanced_node_given(read, now, body)
    assert all(now[each] == read[each] for each in siblings)


@pytest.mark.story("US-3910")
def test_a_paste_that_creates_lines_after_those_of_a_task_moves_no_sibling(
    tree: Tree, costs: Costing, who: Person
) -> None:
    # The block starts on the last line, so its second row creates a line after it: the lines the
    # task already bears keep their rank, and each node whose version advanced is given at it.
    lines = Lines(tree)
    task = tree.made("Étude", who=who)
    held = {"quantity": "1", "cost_category_id": str(costs.material)}
    first = lines.made(task, who, label="Câble", **held)["nodes"][0]
    second = lines.made(task, who, label="Gaine", **held)["nodes"][0]
    read = versions(tree)
    block = [["Câble", MATERIAL, "", "1", "", "10"], ["Goulotte", MATERIAL, "", "2", "", "20"]]
    plan = planned(tree, second, "label", block, who)
    assert plan["created"] == 1
    body = applied(tree, plan, who)
    now = versions(tree)
    assert len(now) == len(read) + 1
    assert_each_advanced_node_given(read, now, body)
    assert now[first["node_id"]] == read[first["node_id"]]
    assert first["node_id"] not in {each["node_id"] for each in body["nodes"]}
