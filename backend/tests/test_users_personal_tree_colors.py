# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The colours of the tasks gone from a project, withdrawn as its tree is written (US-5500, #6712).

``updateMyPreferences`` keeps, of the colours sent for the tree of a project, those of the lineages
a revision of the project holds, marked or current, and that of the node of the project; the two
hundred of ``TaskTreePreferences.colors`` are judged on what is kept. The project is written and
read through the service, by its manager; what a tree is refused for besides is in
``test_users_personal_task_trees.py``.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from nodes_support import Tree, mark, opened, refusal
from planning_support import node_row
from projects_support import Person, Scene, contribute, create, stripped_of
from projects_support import scene as make_scene
from sqlalchemy import insert, update
from sqlalchemy.orm import Session
from statements_support import heard, touching
from test_users_personal import ME, PREFERENCES, preferences_of

from waterfall.core.planning.interface import lineages_held
from waterfall.core.planning.tables import Node
from waterfall.core.users.tables import UserAccount

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

BLUE, RED = "#0000ff", "#ff0000"
# What the withdrawal reads: the nodes, and what says whether the caller may consult the project.
READ_TO_WITHDRAW = ("node", "project", "contributor")


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


def painted(tree: Tree, *lineages: str, color: str = BLUE) -> dict[str, Any]:
    """Give the change that colours lineages in the tree of the project of the stage."""
    colors = dict.fromkeys(lineages, color)
    return {"task_trees": {tree.stage.project["project_id"]: {"colors": colors}}}


def write(tree: Tree, sent: dict[str, Any], who: Person | None = None) -> Any:
    """Change the preferences of a person, the manager by default; give the answer."""
    headers = (who or tree.stage.manager).headers
    return tree.api.patch(PREFERENCES, headers=headers, json=sent)


def written(tree: Tree, sent: dict[str, Any], who: Person | None = None) -> dict[str, Any]:
    """Change preferences that must be; give what is answered, which is what the base keeps."""
    answer = write(tree, sent, who)
    assert answer.status_code == 200, answer.text
    kept = preferences_of(tree.stage.database, (who or tree.stage.manager).user_id)
    assert answer.json() == kept
    return kept


def hold(tree: Tree, preferences: dict[str, Any]) -> None:
    """Put preferences on the account of the manager, around the service."""
    with tree.stage.owner.begin() as connection:
        connection.execute(
            update(UserAccount)
            .where(UserAccount.id == tree.stage.manager.user_id)
            .values(display_preferences=preferences)
        )


def delete(tree: Tree, node: dict[str, Any]) -> None:
    """Delete a node at the counter the structure gives it now."""
    now = tree.node(node["node_id"])
    path = f"{tree.path}/nodes/{now['node_id']}?lock_version={now['lock_version']}"
    answer = tree.api.delete(path, headers=tree.stage.manager.headers)
    assert answer.status_code == 200, answer.text


def fill(tree: Tree, count: int) -> list[str]:
    """Write root nodes in the structure around the service; give their lineages."""
    place = (
        UUID(tree.stage.project["project_id"]),
        UUID(tree.revision["revision_id"]),
        UUID(tree.structure_id),
    )
    rows = [node_row(*place, rank=rank) for rank in range(1, count + 1)]
    with tree.stage.owner.begin() as connection:
        connection.execute(insert(Node), rows)
    return [str(row["lineage_id"]) for row in rows]


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-5500")
def test_a_colour_stays_while_any_revision_holds_its_task_and_goes_once_none_does(
    api: ContractClient, stage: Scene, tree: Tree
) -> None:
    # « La couleur donnée à une tâche de l'arborescence se retrouve d'une session à l'autre et dans
    # la révision suivante »: `both` is in the two revisions, `marked` in the marked one alone, its
    # copy deleted from the current one, `current` in the current one alone; `gone` was in the
    # current one, and is in none any more.
    both, marked = tree.made("Études"), tree.made("Chantier")
    mark(stage, tree.revision)
    following = Tree(api, stage, opened(api, stage))
    copies = {item["lineage_id"]: item for item in following.items()}
    assert set(copies) == {both["lineage_id"], marked["lineage_id"]}
    delete(following, copies[marked["lineage_id"]])
    current, gone = following.made("Essais"), following.made("Pose")
    lineages = [each["lineage_id"] for each in (both, marked, current, gone)]
    # All four are there: nothing is withdrawn.
    assert written(tree, painted(tree, *lineages)) == painted(tree, *lineages)

    delete(following, gone)
    kept = written(tree, painted(tree, "project", *lineages))
    assert kept == painted(tree, "project", *lineages[:3])
    # Found again at another session.
    again = api.get(ME, headers=stage.manager.headers).json()["display_preferences"]
    assert again == kept


@pytest.mark.story("US-5500")
def test_the_bound_is_judged_on_the_colours_left_once_those_of_the_tasks_gone_are_withdrawn(
    tree: Tree,
) -> None:
    present = fill(tree, 201)
    # Two hundred kept, one of them of a lineage gone: a new one is accepted.
    kept = [*present[:199], str(uuid4())]
    hold(tree, painted(tree, *kept))
    assert written(tree, painted(tree, *kept, present[199])) == painted(tree, *present[:200])
    # Two hundred and one of tasks all there are refused, nothing being written; so are two hundred
    # and the node of the project, which counts.
    for past in (present, [*present[:200], "project"]):
        answer = write(tree, painted(tree, *past, color=RED))
        assert refusal(answer)[:2] == (422, "VALIDATION_FAILED")
        assert answer.json()["fields"] == [
            {
                "pointer": f"/task_trees/{tree.stage.project['project_id']}/colors",
                "code": "VALUE_TOO_LONG",
                "params": {"max_length": 200},
            }
        ]
    assert preferences_of(tree.stage.database, tree.stage.manager.user_id) == painted(
        tree, *present[:200]
    )


@pytest.mark.story("US-5500")
def test_the_colour_of_the_project_and_no_key_that_is_no_lineage_is_kept(tree: Tree) -> None:
    held = tree.made("Études")["lineage_id"]
    keys = ("project", held, "n1", held.upper(), f"{{{held}}}")
    assert written(tree, painted(tree, *keys)) == painted(tree, "project", held)
    # A tree whose tasks are all gone keeps no colour but that of the project, if any.
    assert written(tree, painted(tree, str(uuid4()))) == painted(tree)


@pytest.mark.story("US-5500")
def test_the_colours_of_another_project_and_of_the_timelines_are_left_as_they_are(
    tree: Tree,
) -> None:
    # Every one of them is of a lineage no project holds: the write reads for its own tree alone.
    other = create(tree.api, tree.stage.manager)["project_id"]
    gone = str(uuid4())
    untouched = {"task_trees": {other: {"colors": {gone: RED}}}}
    timelines = {"timelines": {str(uuid4()): {"lanes": {gone: 1}, "colors": {gone: RED}}}}
    hold(tree, {**untouched, **timelines})
    project_id = tree.stage.project["project_id"]
    held = tree.made("Études")["lineage_id"]
    assert written(tree, painted(tree, held, gone)) == {
        "task_trees": {**untouched["task_trees"], project_id: {"colors": {held: BLUE}}},
        **timelines,
    }


@pytest.mark.story("US-5500")
def test_the_nodes_are_read_once_a_tree_sent_and_never_for_another_preference(tree: Tree) -> None:
    engine = tree.stage.database.engine
    project_id = tree.stage.project["project_id"]
    held = tree.made("Études")["lineage_id"]
    hold(tree, painted(tree, held, str(uuid4())))
    others: tuple[dict[str, Any], ...] = (
        {"theme": "dark"},
        {"timelines": {"t1": {"lanes": {held: 0}, "colors": {held: RED}}}},
        {"task_trees": {}},
        {"task_trees": {project_id: None}},
        {"task_trees": {project_id: {"colors": {"project": RED}}}},
    )
    for sent in others:
        with heard(engine) as statements:
            assert write(tree, sent).status_code == 200
        assert touching(statements, READ_TO_WITHDRAW) == [], sent
    # Two trees of two projects: one reading of the nodes each, whatever the number of colours.
    other = create(tree.api, tree.stage.manager)["project_id"]
    trees = {each: {"colors": {held: RED, str(uuid4()): RED}} for each in (project_id, other)}
    with heard(engine) as statements:
        answer = write(tree, {"task_trees": trees})
    assert answer.json()["task_trees"] == {
        project_id: {"colors": {held: RED}},
        other: {"colors": {}},
    }
    assert len(touching(statements, ("node",))) == 2


@pytest.mark.story("US-5500")
def test_a_project_the_caller_may_not_consult_is_answered_as_one_that_does_not_exist(
    tree: Tree,
) -> None:
    # What is withdrawn would tell which tasks a hidden project has: nothing is, nor is it read, and
    # the colours come back as they were sent, whether the project exists or not.
    stage = tree.stage
    colors = {tree.made("Études")["lineage_id"]: BLUE, str(uuid4()): BLUE}
    sent = {
        "task_trees": {
            stage.project["project_id"]: {"colors": colors},
            str(uuid4()): {"colors": colors},
            "not a project": {"colors": colors},
        }
    }
    # Contributor of the project, but without the permission to consult its planning.
    contribute(stage.database, stage.project["project_id"], stage.reader, "contributor")
    stripped_of(stage.database, stage.reader, "planning.read")
    for who in (stage.outsider, stage.reader):
        with heard(stage.database.engine) as statements:
            assert written(tree, sent, who) == sent
        assert touching(statements, ("node",)) == []


@pytest.mark.story("US-5500")
def test_more_lineages_than_a_statement_has_parameters_are_read_in_one(tree: Tree) -> None:
    # PostgreSQL binds 65,535 parameters at most: the lineages are one, and the schema bounds
    # their number no longer (#7348).
    held = {UUID(tree.made("Études")["lineage_id"])}
    asked = held | {uuid4() for _ in range(70_000)}
    engine = tree.stage.database.engine
    with heard(engine) as statements, Session(engine) as session:
        assert lineages_held(session, UUID(tree.stage.project["project_id"]), asked) == held
    assert len(touching(statements, ("node",))) == 1
