# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The audit columns of a task changed through the service (``updateTaskFacet``; US-3360, EP-36).

The row of a task — its node, which holds the audit columns — changed by an account other than the
one that created it bears the account of the change and the instant of the change (WF-DAT-0070-A).
Every answer is checked against the contract (``ContractClient``).
"""

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from nodes_support import Tree, opened
from projects_support import Scene
from projects_support import scene as make_scene
from sqlalchemy import select

from waterfall.core.planning.tables import Node, Task
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


@pytest.mark.requirement("WF-DAT-0070-A")
def test_a_task_changed_by_another_account_bears_that_account_and_the_instant_of_the_change(
    tree: Tree, stage: Scene
) -> None:
    # « Après modification d'une tâche par un utilisateur, la ligne porte son compte et
    # l'horodatage de la modification. » The manager creates the task, the participant changes it.
    made = tree.made("Câblage")
    node_id = UUID(made["node_id"])
    asked = utc_now()
    answer = tree.change(made, stage.participant, label="Câblage du pupitre")
    assert answer.status_code == 200, answer.text
    # The database stamps with its own clock, which may trail the service's by a hair.
    with stage.database.transaction() as session:
        node = session.scalar(select(Node).where(Node.id == node_id))
        task = session.scalar(select(Task).where(Task.node_id == node_id))
        assert node is not None
        assert task is not None
        assert task.label == "Câblage du pupitre"
        assert node.created_by == stage.manager.user_id
        assert node.updated_by == stage.participant.user_id
        assert node.updated_at >= asked - timedelta(seconds=1)
        assert node.updated_at > node.created_at
