# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The payment delay of a line and the lists of a write are bounded (US-4470/L1, CTB-04, CTB-06).

Each refusal is tried at the bound and just beyond, through the service (``ContractClient``):
``payment_delay_days`` at 3 650 days, ten years, on a creation, a change and a paste — beyond, a
422 and not the 500 of the database —, and each list a write sends at its ``maxItems``, 500 or 100
for the predecessors, refused with the list named when it is one longer. The database holds the
delay as the contract does (migration 0072). A list at its bound is judged element by element, and
refused, if it is, for what its elements are, never for its length.
"""

from typing import TYPE_CHECKING, Any
from uuid import uuid4

import paste_support
import pytest
from estimate_support import YEAR, Costing, Lines, costing, task_in
from nodes_support import Tree, faults, opened
from paste_support import block
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from waterfall.core.estimate.tables import MOST_PAYMENT_DELAY

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

LONG = "VALUE_TOO_LONG"
MOST_DELAY = 3650
MOST_ITEMS = 500
MOST_PREDECESSORS = 100


who = paste_support.who


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def lines(tree: Tree) -> Lines:
    """Give the lines of the main structure."""
    return Lines(tree)


def material(costs: Costing, **line: Any) -> dict[str, Any]:
    """Give a line of material: one at 350.00, unless said."""
    held = {"quantity": "1", "cost_category_id": str(costs.material), "unit_disbursement": "350.00"}
    return {**held, **line}


def delay_of(stage: Scene, node_id: str) -> int:
    """Read the payment delay a line is kept with."""
    with stage.database.transaction() as session:
        return session.execute(
            text("SELECT payment_delay_days FROM estimate_line WHERE node_id = :node"),
            {"node": node_id},
        ).scalar_one()


@pytest.mark.story("US-4470")
def test_the_most_a_payment_delay_may_be_is_the_one_the_contract_says() -> None:
    # [US-4470] CTB-04: ten years, 3 650 days, in the contract (``maximum``) and in the service.
    assert MOST_PAYMENT_DELAY == MOST_DELAY


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-IND-0100-A")
def test_a_payment_delay_at_ten_years_is_written_and_beyond_it_is_refused_by_422(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing
) -> None:
    # [US-4470] CTB-04: 3 650 days is kept, on a creation and on a change; 3 651 is refused at the
    # field with its maximum, and nothing is written.
    task = tree.made("Mise en service", task=task_in(YEAR))
    beyond = lines.create(task, **material(costs, payment_delay_days=MOST_DELAY + 1))
    assert faults(beyond) == [
        ("/estimate_line/payment_delay_days", "VALUE_OUT_OF_RANGE", {"maximum": MOST_DELAY})
    ]
    node = lines.made(task, **material(costs, payment_delay_days=MOST_DELAY))["nodes"][0]
    assert delay_of(stage, node["node_id"]) == MOST_DELAY
    changed = lines.made(task, **material(costs, payment_delay_days=0))["nodes"][0]
    too_late = lines.change(changed, payment_delay_days=MOST_DELAY + 1)
    assert faults(too_late) == [
        ("/payment_delay_days", "VALUE_OUT_OF_RANGE", {"maximum": MOST_DELAY})
    ]
    assert delay_of(stage, changed["node_id"]) == 0
    at_most = lines.changed(changed, payment_delay_days=MOST_DELAY)
    assert at_most["nodes"][0]["estimate_line"]["payment_delay_days"] == MOST_DELAY


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-IND-0100-A")
@pytest.mark.parametrize("cell", ["3650", "3651", "99999999"])
def test_a_payment_delay_pasted_beyond_ten_years_is_refused_with_its_row_and_not_written(
    tree: Tree, stage: Scene, who: Any, costs: Costing, cell: str
) -> None:
    # [US-4470] CTB-04: a block pasted is judged as a line written is (WF-INTF-0180): the row is
    # refused, the others kept, and the database is not asked to refuse it.
    task = tree.made("Étude", who=who)
    line = Lines(tree).made(task, who, **material(costs))["nodes"][0]
    cells = ["2", "", "350,00", "", cell]
    sent = block(tree, line["node_id"], "quantity", [cells])
    plan = tree.api.post(f"{tree.path}/nodes/paste-preview", headers=who.headers, json=sent)
    assert plan.status_code == 200, plan.text
    shown = plan.json()
    if int(cell) > MOST_DELAY:
        assert shown["accepted"] == 0
        assert [(each["row"], each["column"]) for each in shown["rejected"]] == [
            (0, "payment_delay_days")
        ]
        assert delay_of(stage, line["node_id"]) == 0
    else:
        assert (shown["accepted"], shown["rejected"]) == (1, [])


@pytest.mark.story("US-4470")
def test_the_database_refuses_a_payment_delay_beyond_ten_years(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing
) -> None:
    # [US-4470] CTB-04: the same rule in the table, for what is written around the service.
    task = tree.made("Mise en service", task=task_in(YEAR))
    node = lines.made(task, **material(costs))["nodes"][0]
    with (
        pytest.raises(IntegrityError, match="ck_estimate_line_payment_delay_days_at_most"),
        stage.owner.begin() as connection,
    ):
        connection.execute(
            text("UPDATE estimate_line SET payment_delay_days = 3651 WHERE node_id = :node"),
            {"node": node["node_id"]},
        )
    with stage.owner.begin() as connection:
        connection.execute(
            text("UPDATE estimate_line SET payment_delay_days = 3650 WHERE node_id = :node"),
            {"node": node["node_id"]},
        )
    assert delay_of(stage, node["node_id"]) == MOST_DELAY


def too_long(pointer: str, most: int) -> list[tuple[str, str, dict[str, Any]]]:
    """Give the refusal of a list one element too long: the list named, the bound said."""
    return [(pointer, LONG, {"max_length": most})]


def judged_not_refused_for_its_length(answer: Any) -> None:
    """Check that a list at its bound is judged element by element, and not refused for its size."""
    body = answer.json()
    assert not any(each["code"] == LONG for each in body.get("fields", [])), (
        f"refused for its length: {answer.text[:300]}"
    )


def work_breakdown(stage: Scene) -> str:
    """Give the path of the work breakdown of the project of the scene."""
    return f"{PROJECTS}/{stage.project['project_id']}/work-breakdown"


def write_breakdown(api: ContractClient, stage: Scene, packages: list[dict[str, Any]]) -> Any:
    """Write the whole work breakdown as the manager does, at the counter read."""
    path = work_breakdown(stage)
    read = api.get(path, headers=stage.manager.headers).json()
    body = {"work_packages": packages, "lock_version": read["lock_version"]}
    return api.put(path, headers=stage.manager.headers, json=body)


def deliverables(count: int) -> list[dict[str, str]]:
    """Give ``count`` deliverables to write."""
    return [{"label": f"Livrable {each}"} for each in range(count)]


def items(count: int, kept: int = 0) -> list[dict[str, Any]]:
    """Give ``count`` order items, each with ``kept`` deliverables."""
    return [{"label": f"Poste {each}", "deliverables": deliverables(kept)} for each in range(count)]


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-PRJ-0020-A")
@pytest.mark.parametrize("level", ["work_packages", "order_items", "deliverables"])
def test_the_lists_of_a_work_breakdown_are_kept_at_five_hundred_and_refused_beyond(
    api: ContractClient, stage: Scene, level: str
) -> None:
    # [US-4470] CTB-06: 500 work packages, 500 order items in one, 500 deliverables in one are
    # written; one more of each is refused, the list named, and nothing is written.
    def shaped(count: int) -> tuple[list[dict[str, Any]], str]:
        match level:
            case "work_packages":
                return [{"label": f"Lot {each}", "order_items": []} for each in range(count)], (
                    "/work_packages"
                )
            case "order_items":
                return [{"label": "Lot", "order_items": items(count)}], (
                    "/work_packages/0/order_items"
                )
            case _:
                return [{"label": "Lot", "order_items": items(1, count)}], (
                    "/work_packages/0/order_items/0/deliverables"
                )

    beyond, pointer = shaped(MOST_ITEMS + 1)
    before = api.get(work_breakdown(stage), headers=stage.manager.headers).json()
    refused = write_breakdown(api, stage, beyond)
    assert refused.status_code == 422
    assert faults(refused) == too_long(pointer, MOST_ITEMS)
    assert api.get(work_breakdown(stage), headers=stage.manager.headers).json() == before
    at_most, _ = shaped(MOST_ITEMS)
    written = write_breakdown(api, stage, at_most)
    assert written.status_code == 200, written.text[:300]


def unknown_nodes(count: int) -> list[str]:
    """Give ``count`` identifiers that name no node."""
    return [str(uuid4()) for _ in range(count)]


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-PLA-0030-A")
def test_the_predecessors_of_a_task_are_judged_at_one_hundred_and_refused_beyond(
    tree: Tree, stage: Scene
) -> None:
    # [US-4470] CTB-06: 100 predecessors are judged one by one (these name no task); 101 are
    # refused whole, ``/predecessors`` named, before any is judged.
    task = tree.made("Montage")

    def sent(count: int) -> Any:
        links = [
            {
                "predecessor_node_id": each,
                "link_type": "finish_to_start",
                "lag": {"value": "0", "unit": "d"},
            }
            for each in unknown_nodes(count)
        ]
        body = {"predecessors": links, "lock_version": task["lock_version"]}
        return tree.api.put(
            f"{tree.path}/nodes/{task['node_id']}/predecessors",
            headers=stage.manager.headers,
            json=body,
        )

    beyond = sent(MOST_PREDECESSORS + 1)
    assert beyond.status_code == 422
    assert faults(beyond) == too_long("/predecessors", MOST_PREDECESSORS)
    at_most = sent(MOST_PREDECESSORS)
    assert at_most.status_code == 422
    judged_not_refused_for_its_length(at_most)
    assert len(at_most.json()["fields"]) == MOST_PREDECESSORS


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-PLA-0040-A")
def test_the_nodes_of_a_move_are_judged_at_five_hundred_and_refused_beyond(
    tree: Tree, stage: Scene
) -> None:
    # [US-4470] CTB-06: 500 nodes are judged (these name none); 501 are refused, ``/node_ids``
    # named.
    def sent(count: int) -> Any:
        body = {"node_ids": unknown_nodes(count), "parent_id": None, "lock_version": 1}
        return tree.api.post(f"{tree.path}/nodes/move", headers=stage.manager.headers, json=body)

    beyond = sent(MOST_ITEMS + 1)
    assert beyond.status_code == 422
    assert faults(beyond) == too_long("/node_ids", MOST_ITEMS)
    judged_not_refused_for_its_length(sent(MOST_ITEMS))


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-PLA-0060-A")
def test_the_entries_of_a_tracking_are_judged_at_five_hundred_and_refused_beyond(
    tree: Tree, stage: Scene
) -> None:
    # [US-4470] CTB-06: 500 registrations are judged (these name no timeline); 501 are refused,
    # ``/entries`` named.
    task = tree.made("Montage")

    def sent(count: int) -> Any:
        entries = [{"kind": "timeline", "timeline_id": each} for each in unknown_nodes(count)]
        body = {"entries": entries, "lock_version": task["lock_version"]}
        return tree.api.put(
            f"{tree.path}/nodes/{task['node_id']}/tracking",
            headers=stage.manager.headers,
            json=body,
        )

    beyond = sent(MOST_ITEMS + 1)
    assert beyond.status_code == 422
    assert faults(beyond) == too_long("/entries", MOST_ITEMS)
    judged_not_refused_for_its_length(sent(MOST_ITEMS))


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-REV-0060-A")
def test_the_categories_of_a_rate_update_are_judged_at_five_hundred_and_refused_beyond(
    tree: Tree, stage: Scene
) -> None:
    # [US-4470] CTB-06: 500 categories are judged (these name none); 501 are refused,
    # ``/cost_category_ids`` named.
    path = (
        f"{PROJECTS}/{stage.project['project_id']}/revisions/{tree.revision['revision_id']}"
        "/rate-update"
    )

    def sent(count: int) -> Any:
        body = {"cost_category_ids": unknown_nodes(count), "lock_version": 1}
        return tree.api.post(path, headers=stage.manager.headers, json=body)

    beyond = sent(MOST_ITEMS + 1)
    assert beyond.status_code == 422
    assert faults(beyond) == too_long("/cost_category_ids", MOST_ITEMS)
    judged_not_refused_for_its_length(sent(MOST_ITEMS))
