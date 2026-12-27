# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A tree of tasks 2 000 levels deep is planned, copied, undone and redone (US-4490, #4464).

Against the service: the chain of summaries is written around it, one row per level, as a file of
MS Project of that depth would be applied. Nothing stops its depth: the planning, the copy of the
revision when it is marked and another opened, the deletion of the chain, its undoing and its
redoing answer, and the dates are the engine's.
"""

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from history_support import delete, redone, undone
from nodes_support import FRIDAY, Tree, instant, mark, opened, signed_in
from planning_support import node_row, task_row
from projects_support import scene as make_scene
from sqlalchemy import func, insert, select

from waterfall.core.planning.tables import Node, Task

if TYPE_CHECKING:
    from projects_support import Person, Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-4490")

DEPTH = 2000


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def who(stage: Scene, realm: TestRealm) -> Person:
    """Give a contributor of the project whose token carries a session of sign-in."""
    return signed_in(stage, realm)


def chain(stage: Scene, tree: Tree, top: str) -> str:
    """Write ``DEPTH`` summaries one under the other below a task, the last a leaf; give it."""
    project_id = UUID(stage.project["project_id"])
    revision_id, structure_id = UUID(tree.revision["revision_id"]), UUID(tree.structure_id)
    nodes: list[dict[str, object]] = []
    ids: list[UUID] = []
    parent = UUID(top)
    for _ in range(DEPTH + 1):
        row = node_row(project_id, revision_id, structure_id, parent_id=parent)
        parent = uuid4()
        row["id"] = row["lineage_id"] = parent
        nodes.append(row)
        ids.append(parent)
    with stage.owner.begin() as connection:
        connection.execute(insert(Node), nodes)
        connection.execute(insert(Task), [task_row(project_id, each, structure_id) for each in ids])
    return str(ids[-1])


def count(stage: Scene, revision_id: str) -> int:
    """Count the nodes a revision holds."""
    with stage.database.transaction() as session:
        return (
            session.scalar(
                select(func.count()).select_from(Node).where(Node.revision_id == UUID(revision_id))
            )
            or 0
        )


@pytest.mark.heavy
def test_a_chain_of_two_thousand_levels_is_planned_copied_undone_and_redone(
    api: ContractClient, stage: Scene, who: Person
) -> None:
    # « un arbre de 2 000 niveaux se planifie, se copie, s'annule et se rétablit sans
    # RecursionError » : planned by the creation of a task, which plans the structure; copied by the
    # opening of a revision on a marked one; undone and redone by the history.
    tree = Tree(api, stage, opened(api, stage))
    top = tree.made("Chaîne", who=who)
    leaf = chain(stage, tree, top["node_id"])
    # The plan replayed on the whole chain: the leaf of five days dates every summary above it.
    tree.changed(tree.node(leaf), duration={"value": "5", "unit": "d"})
    levels = {each["node_id"]: each for each in tree.items()}
    assert len(levels) == DEPTH + 2
    assert levels[leaf]["task"]["finish"] == instant(FRIDAY, "8")
    assert levels[top["node_id"]]["task"]["finish"] == instant(FRIDAY, "8")
    tree.made("Après", who=who)

    mark(stage, tree.revision)
    copied = opened(api, stage)
    assert count(stage, copied["revision_id"]) == DEPTH + 3

    second = Tree(api, stage, copied)
    chained = next(each for each in second.items() if each["task"]["label"] == "Chaîne")
    deleted = delete(second, chained, who)
    assert deleted.status_code == 200, deleted.text
    assert count(stage, copied["revision_id"]) == 1
    undone(second, who)
    assert count(stage, copied["revision_id"]) == DEPTH + 3
    redone(second, who)
    assert count(stage, copied["revision_id"]) == 1
    # No duration assertion: it would measure the machine, not the code. A recursion fails with
    # RecursionError; a quadratic walk is bounded by the pytest timeout, set by ``timeout`` of
    # ``pyproject.toml``.
