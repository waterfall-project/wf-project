# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The cells counted by the API, in each grid and for each kind of write (US-4420).

``test_activity_metrics`` holds the counters of the worker and the first cells; this module the
rest of the criterion « les cellules saisies »: a paste of several rows and columns, a paste of rows
copied from a grid, a paste on the estimate and on the remaining, the entry of the remaining, and
the commit that fails, which counts nothing.
"""

from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import Costing, Lines, costing
from metrics_reading import samples, value
from nodes_support import Tree, opened
from paste_support import applied, apply, planned
from projects_support import Scene
from projects_support import scene as make_scene
from remaining_support import Review, in_progress, line_named
from sqlalchemy import event
from test_paste_copying import NOTHING_DROPPED, confirmed, copied, source_of
from test_paste_remaining import BASIS, REMAINING

from waterfall.api import history
from waterfall.platform.metrics import GRID_CELLS_WRITTEN

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-4420")

CELLS = f"{GRID_CELLS_WRITTEN}_total"


def cells(api: ContractClient, grid: str) -> float:
    """Read the cells written in a grid so far, as Prometheus reads them from the API."""
    response = api.get("/api/v1/metrics")
    assert response.status_code == 200
    return value(samples(response.text), CELLS, grid=grid) or 0


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of a revision the manager opened."""
    return Tree(api, stage, opened(api, stage))


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def review(api: ContractClient, stage: Scene, costs: Costing) -> Review:
    """Give the project In progress, its tasks and two lines under the first."""

    def build(tree: Tree, lines: Lines) -> None:
        wiring = tree.made("Câblage")
        material = {"quantity": "1", "cost_category_id": str(costs.material)}
        lines.made(wiring, label="Fournitures", unit_disbursement="100", **material)
        labour = {"label": "Raccordement", "quantity": "1", "hours": "100"}
        lines.made(wiring, resource_role_id=str(costs.role), **labour)

    return in_progress(api, stage, build)


def test_a_paste_of_three_rows_and_two_columns_counts_six_cells(
    api: ContractClient, tree: Tree
) -> None:
    # [US-4420] « là où une écriture de cellule ou un collage aboutit »: the rows written times the
    # columns of the block, not one for the paste.
    first = tree.made("Étude")
    tree.made("Note")
    tree.made("Travaux")
    block = [["Études de détail", "Les calculs"], ["Note de calcul", ""], ["Travaux", "Le poste"]]
    plan = planned(tree, first, "label", block)
    assert plan["accepted"] == 3
    assert len([each for each in plan["columns"] if "column" in each]) == 2
    applied(tree, plan)
    assert cells(api, "planning") == 6
    assert cells(api, "estimate") == cells(api, "remaining") == 0


def test_rows_copied_from_a_grid_count_the_nodes_the_copy_creates(
    api: ContractClient, tree: Tree
) -> None:
    # [US-4420] a paste of rows copied counts the nodes it creates, one per row copied here.
    study = tree.made("Étude")
    works = tree.made("Travaux")
    reception = tree.made("Réception")
    plan = copied(tree, reception, source_of(tree, study, works))
    assert (plan["created"], plan["dropped"]) == (2, NOTHING_DROPPED)
    assert cells(api, "planning") == 0
    confirmed(tree, plan)
    assert cells(api, "planning") == 2


def test_a_paste_on_the_estimate_counts_its_cells_under_the_estimate(
    api: ContractClient, tree: Tree, costs: Costing
) -> None:
    # [US-4420] the grid of a paste names its counter: the estimate, not the planning.
    lines = Lines(tree)
    task = tree.made("Étude")
    material = {"quantity": "1", "cost_category_id": str(costs.material), "unit_disbursement": "5"}
    cable = lines.made(task, label="Câble", **material)["nodes"][0]
    lines.made(task, label="Gaine", **material)
    plan = planned(tree, cable, "quantity", [["2"], ["3"]])
    assert plan["accepted"] == 2
    applied(tree, plan)
    assert cells(api, "estimate") == 2
    assert cells(api, "planning") == cells(api, "remaining") == 0


def test_a_paste_on_the_remaining_counts_its_cells_under_the_remaining(
    api: ContractClient, review: Review
) -> None:
    # [US-4420] the same, in the grid of the remaining to commit.
    tree = review.tree
    plan = planned(tree, line_named(tree, "Fournitures"), "quantity", [["2"], ["3"]], **REMAINING)
    assert plan["accepted"] == 2
    applied(tree, plan)
    assert cells(api, "remaining") == 2
    assert cells(api, "planning") == cells(api, "estimate") == 0


def test_the_entry_of_the_remaining_of_a_line_counts_one_cell_of_the_remaining(
    api: ContractClient, review: Review
) -> None:
    # [US-4420] ``setLineRemaining``: one write, one cell of the grid of the remaining; a write
    # refused (a negative figure) counts none.
    tree = review.tree
    line = line_named(tree, "Fournitures")
    path = f"{tree.path}/nodes/{line['node_id']}/remaining"
    headers = tree.stage.manager.headers
    sent: dict[str, Any] = {"lock_version": line["lock_version"], BASIS: {"quantity": "-1"}}
    assert api.put(path, headers=headers, json=sent).status_code >= 400
    assert cells(api, "remaining") == 0
    sent[BASIS] = {"quantity": "2"}
    answer = api.put(path, headers=headers, json=sent)
    assert answer.status_code == 200, answer.text
    assert cells(api, "remaining") == 1
    assert cells(api, "estimate") == cells(api, "planning") == 0


def test_a_paste_whose_commit_fails_counts_no_cell(
    api: ContractClient, tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4420] the cells are counted once the transaction of the paste is committed: a commit that
    # fails is a 500 and counts nothing; the paste that follows is counted.
    task = tree.made("Étude")
    real = history.apply_paste

    def lose(session: Session) -> None:
        if not session.in_nested_transaction():
            message = "the commit is lost"
            raise RuntimeError(message)

    def apply_then_lose(session: Session, *given: Any) -> Any:
        written = real(session, *given)
        event.listen(session, "before_commit", lose)
        return written

    plan = planned(tree, task, "label", [["Étude amont"]])
    with monkeypatch.context() as patched:
        patched.setattr(history, "apply_paste", apply_then_lose)
        assert apply(tree, plan).status_code == 500
    assert cells(api, "planning") == 0
    again = planned(tree, task, "label", [["Étude aval"]])
    applied(tree, again)
    assert cells(api, "planning") == 1
