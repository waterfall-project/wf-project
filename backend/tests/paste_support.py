# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the paste in the planning share: their fixtures and their steps (#3625).

The fixtures of the platform, the structure and the contributor, and the preview and the
confirmation of a block, which ``test_paste`` and ``test_paste_horizon`` read alike, declared once
so that the two files do not drift. A test file takes a fixture by naming it at its top
(``tree = paste_support.tree``): pytest reads it from there.
"""

from typing import TYPE_CHECKING, Any

import pytest
from history_support import counter
from nodes_support import Tree, opened, signed_in
from projects_support import scene as make_scene

from waterfall.core.planning.paste_columns import COLUMNS_OF

if TYPE_CHECKING:
    from projects_support import Person, Scene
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


@pytest.fixture
def who(stage: Scene, realm: TestRealm) -> Person:
    """Give a contributor of the project whose token carries a session of sign-in."""
    return signed_in(stage, realm)


SHOWN = {"mode": "replace", "grid": "planning", "language": "fr"}
"""What a grid shows, sent with every block (US-3950/L1), besides its columns and its rows."""


def _listed(tree: Tree) -> list[dict[str, Any]]:
    """Read the nodes of the structure, in the order of the plan."""
    answer = tree.api.get(f"{tree.path}/nodes", headers=tree.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()["items"]


def _grid_in(items: list[dict[str, Any]], node_id: str) -> str:
    """Give the grid that pastes on a node of the nodes read: see ``grid_of``."""
    kind = next((item["kind"] for item in items if item["node_id"] == node_id), "task")
    return "planning" if kind == "task" else "estimate"


def grid_of(tree: Tree, node_id: str) -> str:
    """Give the grid that pastes on a node: the estimate on a line, the planning on a task.

    A node the structure does not hold is taken for a task: the planning.
    """
    return _grid_in(_listed(tree), node_id)


def shown_rows(tree: Tree, node_id: str, height: int, grid: str | None = None) -> list[str]:
    """Give the nodes a grid that shows the whole structure shows from a node, for a block's rows.

    Every node, in the order of the plan, from the node on, until ``height`` of them can be
    written: a node a differential removes is shown read-only, and the block skips it (#1278). The
    planning shows the tasks only (a line of the estimate is not sent, as the grid does not, #5633),
    the estimate every node; ``grid`` defaults to the one that pastes on the node (``grid_of``).
    A node the structure does not hold is shown alone.
    """
    items = _listed(tree)
    grid = grid or _grid_in(items, node_id)
    start = next((at for at, item in enumerate(items) if item["node_id"] == node_id), None)
    if start is None:
        return [node_id]
    shown: list[str] = []
    written = 0
    for item in items[start:]:
        if grid == "planning" and item["kind"] != "task":
            continue
        if written == height:
            break
        shown.append(item["node_id"])
        written += item.get("difference") != "removed"
    return shown


def facet_columns(tree: Tree, node_id: str) -> list[dict[str, str]]:
    """Give the columns a grid that shows those of a node's facet shows, in their order."""
    kind = next((item["kind"] for item in _listed(tree) if item["node_id"] == node_id), "task")
    return [{"column": column, "header": column} for column in COLUMNS_OF[kind]]


def block(
    tree: Tree, node_id: str, column: str, rows: list[list[str]], **shown: Any
) -> dict[str, Any]:
    """Give the request of a block pasted on a cell, with what its grid shows (``PastePreview``).

    Unless said, the grid shows the columns of the facet of the node, in the order of
    ``NodeColumn``, and every node of the structure from it, in the order of the plan, unsorted
    and unfiltered: the block is judged as before the grid said what it shows (US-3950/L2).
    """
    grid = shown.get("grid") or grid_of(tree, node_id)
    told = {
        "shown_columns": facet_columns(tree, node_id),
        "target_rows": shown_rows(tree, node_id, len(rows), grid),
        **SHOWN,
        "grid": grid,
        **shown,
    }
    return {**told, "target_node_id": node_id, "target_column": column, "rows": rows}


def preview(
    tree: Tree,
    target: dict[str, Any],
    column: str,
    rows: list[list[str]],
    who: Person | None = None,
    **shown: Any,
) -> Any:
    """Preview a block pasted on a cell of a task; give the answer."""
    sent = block(tree, target["node_id"], column, rows, **shown)
    headers = (who or tree.stage.manager).headers
    return tree.api.post(f"{tree.path}/nodes/paste-preview", headers=headers, json=sent)


def planned(
    tree: Tree,
    target: dict[str, Any],
    column: str,
    rows: list[list[str]],
    who: Person | None = None,
    **shown: Any,
) -> dict[str, Any]:
    """Preview a block that must be previewed; give the plan."""
    answer = preview(tree, target, column, rows, who, **shown)
    assert answer.status_code == 200, answer.text
    return answer.json()


def apply(
    tree: Tree, plan: dict[str, Any], who: Person | None = None, lock_version: int | None = None
) -> Any:
    """Confirm a plan at the counter of the structure unless one is sent; give the answer."""
    sent = {
        "paste_id": plan["paste_id"],
        "confirmed": True,
        "lock_version": counter(tree) if lock_version is None else lock_version,
    }
    headers = (who or tree.stage.manager).headers
    return tree.api.post(f"{tree.path}/nodes/paste", headers=headers, json=sent)


def applied(tree: Tree, plan: dict[str, Any], who: Person | None = None) -> dict[str, Any]:
    """Confirm a plan that must be confirmed; give what is answered."""
    answer = apply(tree, plan, who)
    assert answer.status_code == 200, answer.text
    return answer.json()
