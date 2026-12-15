# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The place of a node of the organisation among its siblings (US-4590, WF-REF-0070), served.

A node is created or moved after the sibling ``after_org_node_id`` names, at the head of its
siblings when it is null, after the last when it is absent; a node that keeps its parent and names
no place keeps its own. The tree is read in the order of the ranks, by every account. A node named
that is not a sibling under the parent sent is refused on its field, after the parent. Every answer
is checked against the contract (``ContractClient``); the placing itself is tried without a
database.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest

from waterfall.core.resource_settings.interface import (
    NodeFilters,
    NodeWrite,
    create_node,
    list_nodes,
)
from waterfall.core.resource_settings.org_tree import Branch, ranks_placed
from waterfall.platform.audit import Act
from waterfall.witness.reference_draw import DrawnNode
from waterfall.witness.reference_load import placed_by_label

if TYPE_CHECKING:
    from support import ContractClient, PartSessions, ReferenceSessions

    from waterfall.platform.database import Database

NODES = "/api/v1/reference/org-nodes"
UNKNOWN = "0192a1b2-0000-7000-8000-0000000000ff"
DAY = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
ABSENT = object()


@pytest.fixture
def sessions(reference_sessions: ReferenceSessions) -> PartSessions:
    """Give the three sessions of the resource settings: without, reading, and changing."""
    return reference_sessions("resource_settings")


def created(
    api: ContractClient,
    headers: dict[str, str],
    code: str,
    parent: dict[str, Any] | None = None,
    after: object = ABSENT,
) -> Any:
    """Create a node by the API under a parent, after a sibling, or as asked; give the answer."""
    sent: dict[str, object] = {"code": code, "label": f"Nœud {code}"}
    if parent is not None:
        sent["parent_id"] = parent["org_node_id"]
    if after is not ABSENT:
        sent["after_org_node_id"] = after
    return api.post(NODES, headers=headers, json=sent)


def make(api: ContractClient, headers: dict[str, str], code: str, *args: Any) -> dict[str, Any]:
    """Create a node as ``created`` does, and give it as the service answers."""
    response = created(api, headers, code, *args)
    assert response.status_code == 201, response.text
    return response.json()


def changed(
    api: ContractClient,
    headers: dict[str, str],
    node: dict[str, Any],
    parent: dict[str, Any] | None,
    after: object = ABSENT,
) -> Any:
    """Change a node at the version read: under a parent, at the place asked or none."""
    sent: dict[str, object] = {
        "code": node["code"],
        "label": node["label"],
        "parent_id": None if parent is None else parent["org_node_id"],
        "lock_version": node["lock_version"],
    }
    if after is not ABSENT:
        sent["after_org_node_id"] = after
    return api.patch(f"{NODES}/{node['org_node_id']}", headers=headers, json=sent)


def codes(api: ContractClient, headers: dict[str, str]) -> list[str]:
    """Read the whole tree, deactivated nodes included, and give its codes in the order read."""
    response = api.get(f"{NODES}?include_inactive=true", headers=headers)
    assert response.status_code == 200, response.text
    return [each["code"] for each in response.json()]


def versions(api: ContractClient, headers: dict[str, str]) -> dict[str, int]:
    """Give the counter of every node, by code."""
    response = api.get(f"{NODES}?include_inactive=true", headers=headers)
    return {each["code"]: each["lock_version"] for each in response.json()}


def refusal(response: Any) -> tuple[int, str, list[tuple[str, str]]]:
    """Give the status, the code and the fields (pointer, code) of a refusal."""
    body = response.json()
    return (
        response.status_code,
        body["code"],
        [(each["pointer"], each["code"]) for each in body.get("fields", [])],
    )


NOT_SIBLING = (422, "VALIDATION_FAILED", [("/after_org_node_id", "NODE_NOT_SIBLING")])


# The placing, without a database.


@pytest.mark.requirement("WF-REF-0070-A")
def test_a_node_placed_takes_the_rank_after_its_sibling_and_shifts_only_those_it_comes_before() -> (
    None
):
    # « Un nœud placé avant un frère se lit avant lui » : at the head, in the middle, at the end;
    # a sibling after a gap keeps its rank, and no rank is written that need not be.
    parent = uuid4()
    first, second, third = (Branch(uuid4(), parent, rank) for rank in (1, 2, 5))
    siblings = [first, second, third]
    placed = uuid4()
    assert ranks_placed(siblings, placed, 0) == {placed: 1, first.node_id: 2, second.node_id: 3}
    assert ranks_placed(siblings, placed, 1) == {placed: 2, second.node_id: 3}
    assert ranks_placed(siblings, placed, 2) == {placed: 3}
    assert ranks_placed(siblings, placed, 3) == {placed: 6}
    assert ranks_placed([], placed, 0) == {placed: 1}


# The place, through the API.


@pytest.mark.requirement("WF-REF-0070-A")
def test_a_node_placed_before_a_sibling_is_read_before_it_by_another_account_too(
    api: ContractClient, sessions: PartSessions
) -> None:
    # « Un nœud placé avant un frère se lit avant lui, à la réouverture comme pour un autre
    # utilisateur ; un nœud créé sans rang prend le dernier parmi ses frères. » : null at the head,
    # a sibling named before the next, absent at the end; the roots among themselves alike.
    root = make(api, sessions.changing, "R")
    a = make(api, sessions.changing, "A", root)
    b = make(api, sessions.changing, "B", root)
    make(api, sessions.changing, "C", root)
    make(api, sessions.changing, "HEAD", root, None)
    make(api, sessions.changing, "AFTER-A", root, a["org_node_id"])
    make(api, sessions.changing, "AFTER-B", root, b["org_node_id"])
    make(api, sessions.changing, "S", None, None)
    make(api, sessions.changing, "T")
    order = ["S", "R", "HEAD", "A", "AFTER-A", "B", "AFTER-B", "C", "T"]
    assert codes(api, sessions.changing) == order
    reader = api.get(NODES, headers=sessions.reading)
    assert [each["code"] for each in reader.json()] == order


@pytest.mark.requirement("WF-REF-0070-A")
def test_a_node_moved_takes_the_place_named_keeps_its_own_unasked_and_alone_advances_its_counter(
    api: ContractClient, sessions: PartSessions
) -> None:
    # « un déplacement qui ne nomme aucune place met le nœud à la fin, comme aujourd'hui » ; a
    # change that keeps the parent and names none keeps the place; one place among the siblings
    # of the same parent, or of a new one, and only the node moved has its counter advanced.
    root, other = make(api, sessions.changing, "R"), make(api, sessions.changing, "O")
    a, b = make(api, sessions.changing, "A", root), make(api, sessions.changing, "B", root)
    c = make(api, sessions.changing, "C", root)
    child = make(api, sessions.changing, "C1", c)
    make(api, sessions.changing, "X", other)
    before = versions(api, sessions.changing)
    at_head = changed(api, sessions.changing, c, root, None)
    assert at_head.status_code == 200, at_head.text
    assert codes(api, sessions.changing) == ["R", "C", "C1", "A", "B", "O", "X"]
    after = versions(api, sessions.changing)
    assert after == {**before, "C": before["C"] + 1}
    renamed = changed(api, sessions.changing, {**at_head.json(), "label": "Renommé"}, root)
    assert renamed.status_code == 200, renamed.text
    assert codes(api, sessions.changing) == ["R", "C", "C1", "A", "B", "O", "X"]
    after_a = changed(api, sessions.changing, renamed.json(), root, a["org_node_id"])
    assert after_a.status_code == 200, after_a.text
    assert codes(api, sessions.changing) == ["R", "A", "C", "C1", "B", "O", "X"]
    to_the_end = changed(api, sessions.changing, after_a.json(), other)
    assert to_the_end.status_code == 200, to_the_end.text
    assert codes(api, sessions.changing) == ["R", "A", "B", "O", "X", "C", "C1"]
    between = changed(api, sessions.changing, b, root, None)
    assert between.status_code == 200, between.text
    moved_back = changed(api, sessions.changing, to_the_end.json(), root, b["org_node_id"])
    assert moved_back.status_code == 200, moved_back.text
    assert (moved_back.json()["level"], moved_back.json()["parent_id"]) == (2, root["org_node_id"])
    assert codes(api, sessions.changing) == ["R", "B", "C", "C1", "A", "O", "X"]
    assert versions(api, sessions.changing)["C1"] == child["lock_version"]


@pytest.mark.story("US-4590")
def test_a_node_named_that_is_no_sibling_under_the_parent_sent_is_refused_on_its_field(
    api: ContractClient, sessions: PartSessions
) -> None:
    # « un frère nommé qui n'est pas sous le parent visé est refusé par 422, le champ nommé » : a
    # node of another parent, the node itself, one the tree does not have, at the creation as at
    # the change, nothing written; the node of the parent sent, not of the parent held, decides.
    root, other = make(api, sessions.changing, "R"), make(api, sessions.changing, "O")
    a = make(api, sessions.changing, "A", root)
    elsewhere = make(api, sessions.changing, "X", other)
    before = (codes(api, sessions.changing), versions(api, sessions.changing))
    for after in (elsewhere["org_node_id"], root["org_node_id"], UNKNOWN):
        assert refusal(created(api, sessions.changing, "N", root, after)) == NOT_SIBLING
    for parent, after in (
        (root, elsewhere["org_node_id"]),
        (root, a["org_node_id"]),
        (root, UNKNOWN),
        (other, root["org_node_id"]),
        (None, a["org_node_id"]),
    ):
        assert refusal(changed(api, sessions.changing, a, parent, after)) == NOT_SIBLING
    assert (codes(api, sessions.changing), versions(api, sessions.changing)) == before
    moved = changed(api, sessions.changing, a, other, elsewhere["org_node_id"])
    assert moved.status_code == 200, moved.text
    assert codes(api, sessions.changing) == ["R", "O", "X", "A"]


@pytest.mark.requirement("WF-REF-0070-A")
def test_a_move_under_a_deactivated_node_with_a_place_named_is_refused_on_its_parent_first(
    api: ContractClient, sessions: PartSessions
) -> None:
    # « Le déplacement sous un nœud désactivé est refusé. » : with a place named among the
    # children of that node; the parent is judged first, a place none under it then unsaid; an
    # unknown parent too.
    root, closed = make(api, sessions.changing, "R"), make(api, sessions.changing, "F")
    inside = make(api, sessions.changing, "F1", closed)
    node = make(api, sessions.changing, "A", root)
    off = api.put(
        f"{NODES}/{closed['org_node_id']}/activation",
        headers=sessions.changing,
        json={"is_active": False, "lock_version": closed["lock_version"]},
    )
    assert off.status_code == 200, off.text
    inactive = (422, "VALIDATION_FAILED", [("/parent_id", "INACTIVE_REFERENCE_OBJECT")])
    for after in (inside["org_node_id"], None, UNKNOWN):
        assert refusal(changed(api, sessions.changing, node, closed, after)) == inactive
        assert refusal(created(api, sessions.changing, "N", closed, after)) == inactive
    unknown = {"org_node_id": UNKNOWN}
    assert refusal(changed(api, sessions.changing, node, unknown, inside["org_node_id"])) == (
        422,
        "VALIDATION_FAILED",
        [("/parent_id", "UNKNOWN_ORG_NODE")],
    )
    assert codes(api, sessions.changing) == ["R", "A", "F", "F1"]


@pytest.mark.story("US-4590")
def test_the_nodes_the_reference_set_draws_are_placed_among_the_witness_s_by_label(
    database: Database,
) -> None:
    # [US-4590] « aucun arbre ne change d'aspect » : the reference set, loaded after the witness,
    # places each node it draws after the sibling its label follows in the order of the code
    # points, at the head when none does, so that the tree reads as it read before the rank.
    act = Act(None, DAY)
    with database.transaction() as session:
        direction = create_node(session, NodeWrite("DT", "Direction technique"), act).node_id
        create_node(session, NodeWrite("BE", "Bureau", direction), act)
        drawn = [
            DrawnNode(uuid4(), "DR-Z", "Direction zinc", None),
            DrawnNode(uuid4(), "DR-N", "Direction Nord", None),
            DrawnNode(uuid4(), "S-Z", "Zone", direction),
            DrawnNode(uuid4(), "S-A", "Atelier", direction),
        ]
        for each, write in zip(drawn, placed_by_label(session, drawn), strict=True):
            create_node(session, write, act, each.node_id)
        read = list_nodes(session, NodeFilters(), may_change=False)
    assert [view.label for view in read] == [
        "Direction Nord",
        "Direction technique",
        "Atelier",
        "Bureau",
        "Zone",
        "Direction zinc",
    ]


@pytest.mark.story("US-4590")
def test_the_reference_set_is_placed_by_label_among_nodes_already_reordered(
    database: Database,
) -> None:
    # [US-4590] the nodes the platform holds read by rank, here against the order of their
    # labels: the place of a node drawn follows the order of the labels, not that of the ranks.
    act = Act(None, DAY)
    with database.transaction() as session:
        last = create_node(session, NodeWrite("Z", "Zeta"), act).node_id
        create_node(session, NodeWrite("A", "Alpha", None, last, after_given=True), act)
        drawn = [DrawnNode(uuid4(), "ZZ", "Zetb", None)]
        writes = placed_by_label(session, drawn)
    assert writes[0].after_node_id == last
