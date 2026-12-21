# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The answer of a write of a branch: the difference and the base of each node (US-4920/L2).

On a branch — a differential, the own estimate of a risk —, each node of ``nodes`` and of
``ancestors`` a write gives back (``NodesWritten``) carries its difference and the values of its
base, judged as the read of the branch judges them, but on the presence of the node in the base and
on its own values alone: a summary carries the mark of its amounts and of its dates; one modified by
its content alone is ``unchanged`` there, the next read judging it (EP-45, "Ce qu'une branche donne
à lire", #6458). A node of the project a write removes is given back at its place, ``removed`` and
read-only; one the branch had added is not, gone. A cell, a creation, a deletion, a move, a link, a
paste, an undoing and a redoing; off a branch, nothing changes.

On the project costed at 1 000 (``risks_support.costed``), ``Réalisation`` lasting five days under
the summary ``Lot``, and a line of labour of 100 hours under ``Étude``. Every answer is checked
against the contract (``ContractClient``).
"""

from typing import TYPE_CHECKING, Any

import pytest
from amendments_support import on, opened_amendment
from estimate_support import Costing, Lines, costing
from history_support import counter, delete, link, redone, undone
from nodes_support import signed_in
from paste_support import applied, planned
from projects_support import Scene
from projects_support import scene as make_scene
from rebases_support import moved_under
from risks_support import MAKING, STUDY, Costed, Risks, costed, material
from test_branch_reading import BRANCH_DURATION, CARRIED, PROJECT_DURATION
from test_own_estimates_whole import HOURS, WIRING, labelled

from waterfall.api import numbering

if TYPE_CHECKING:
    from nodes_support import Tree
    from projects_support import Person
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

# The summary ``Réalisation`` is moved under, in the project; the line of ``Réalisation``.
SUMMARY, MADE = "Lot", "Fabrication"
RENAMED = "Câblage des armoires"
# What a node given back by a write shares with the read that follows: its place and its mark.
PLACED = (
    "row_number",
    "level",
    "position",
    "difference",
    "changes",
    "base",
    "editable_fields",
    "predecessors",
)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name, the labour at 65.00 an hour."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000, ``Réalisation`` of five days under ``Lot``, 100 hours."""
    made = costed(api, stage, costs)
    labour = {"label": WIRING, "quantity": "1", "resource_role_id": str(costs.role), "hours": HOURS}
    made.lines.made(str(made.tasks[STUDY]), **labour)
    made.tree.changed(labelled(made.tree.items())[MAKING], duration=PROJECT_DURATION)
    made.tree.made(SUMMARY)
    moved_under(made.tree, MAKING, SUMMARY)
    return made


def _amendment(api: ContractClient, project: Costed) -> Tree:
    """Open a differential of the project; give its tree."""
    return on(project.tree, opened_amendment(api, project))


def _main(project: Costed) -> dict[str, dict[str, Any]]:
    """Read the main structure, by label."""
    return labelled(project.tree.items())


def _given(answer: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Give the nodes and the ancestors a write gives back, by label."""
    return labelled([*answer["nodes"], *answer["ancestors"]])


def _marks(node: dict[str, Any]) -> tuple[str, Any]:
    """Give the difference of a node and its base."""
    return node["difference"], node["base"]


def _carried_then_renamed(project: Costed, tree: Tree) -> None:
    """Carry the line to 130 hours, then rename it: both answers keep it modified, with its base."""
    main = _main(project)
    carried = _given(Lines(tree).changed(labelled(tree.items())[WIRING], hours=CARRIED))
    line, study = carried[WIRING], carried[STUDY]
    assert line["difference"] == "modified"
    assert {"reestimated_amount", "other"} <= set(line["changes"])
    assert line["base"]["estimate_line"]["hours"] == HOURS
    # The task bearing it is returned with it, its amounts its own values.
    assert study["difference"] == "modified"
    reestimated = main[STUDY]["task"]["reestimated_amount"]
    assert study["base"]["task"]["reestimated_amount"] == reestimated
    assert study["task"]["reestimated_amount"] != reestimated
    renamed = _given(Lines(tree).changed(labelled(tree.items())[WIRING], label=RENAMED))
    again = renamed[RENAMED]
    assert again["difference"] == "modified"
    assert again["base"]["estimate_line"]["hours"] == HOURS
    assert again["base"]["estimate_line"]["label"] == WIRING
    assert renamed[STUDY]["difference"] == "modified"
    # The answer says what the read that follows says.
    read = labelled(tree.items())[RENAMED]
    assert (read["difference"], read["changes"], read["base"]) == (
        again["difference"],
        again["changes"],
        again["base"],
    )


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_an_amendment_line_entered_twice_stays_modified_in_each_answer(
    api: ContractClient, project: Costed
) -> None:
    # « une ligne portée de 100 à 130 heures est présentée modifiée dans la grille de devis, avec
    # les 100 heures de sa base. Après la saisie d'une autre cellule de la même ligne, elle est
    # toujours présentée modifiée » : by the answer of each write, without a read.
    _carried_then_renamed(project, _amendment(api, project))


@pytest.mark.requirement("WF-RIS-0030-A")
@pytest.mark.story("US-4920")
def test_an_own_estimate_line_entered_twice_stays_modified_in_each_answer(
    api: ContractClient, project: Costed
) -> None:
    # « Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée
    # modifiée » : in the own estimate of a risk, by the answer of each write.
    risk = Risks(api, project).declared("0.5")
    _carried_then_renamed(project, on(project.tree, risk["structure_id"]))


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_task_pushed_and_its_summary_carry_their_dates_and_those_of_the_base(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] « les récapitulatives et les tâches redatées que l'écriture renvoie portent la
    # leur » : the summary above the task pushed five days is returned with its finish moved, the
    # one of the base in regard.
    main = _main(project)
    tree = _amendment(api, project)
    given = _given(tree.changed(labelled(tree.items())[MAKING], duration=BRANCH_DURATION))
    pushed, summary = given[MAKING], given[SUMMARY]
    assert pushed["difference"] == "modified"
    assert {"dates", "duration"} <= set(pushed["changes"])
    assert pushed["base"]["task"]["finish"] == main[MAKING]["task"]["finish"]
    assert summary["difference"] == "modified"
    assert "dates" in summary["changes"]
    assert summary["base"]["task"]["finish"] == main[SUMMARY]["task"]["finish"]
    assert summary["task"]["finish"] != main[SUMMARY]["task"]["finish"]


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_value_brought_back_to_the_base_loses_its_mark_and_its_row_with_it(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] « une valeur ramenée à celle de la base perd sa marque, et sa ligne, si plus rien
    # n'y diffère, la sienne » : the line and the task bearing it, the task and its summary.
    tree = _amendment(api, project)
    Lines(tree).changed(labelled(tree.items())[WIRING], hours=CARRIED)
    tree.changed(labelled(tree.items())[MAKING], duration=BRANCH_DURATION)
    back = _given(Lines(tree).changed(labelled(tree.items())[WIRING], hours=HOURS))
    assert _marks(back[WIRING]) == ("unchanged", None)
    assert back[WIRING]["changes"] == []
    assert _marks(back[STUDY]) == ("unchanged", None)
    again = _given(tree.changed(labelled(tree.items())[MAKING], duration=PROJECT_DURATION))
    assert _marks(again[MAKING]) == ("unchanged", None)
    assert _marks(again[SUMMARY]) == ("unchanged", None)


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_summary_modified_by_its_content_alone_is_unchanged_in_the_answer_of_a_write(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] The mark of a task modified by its content alone is not judged in the answer of a
    # write (#6458): the summary above a task renamed is returned unchanged, without base; the read
    # that follows marks it, for the filter.
    tree = _amendment(api, project)
    given = _given(tree.changed(labelled(tree.items())[MAKING], label="Réalisation des armoires"))
    renamed = given["Réalisation des armoires"]
    assert (renamed["difference"], renamed["changes"]) == ("modified", ["other"])
    assert renamed["base"] == {"task": {"label": MAKING}}
    assert _marks(given[SUMMARY]) == ("unchanged", None)
    assert given[SUMMARY]["changes"] == []
    read = labelled(tree.items())[SUMMARY]
    assert (read["difference"], read["base"]) == ("modified", {})


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_node_created_is_added_and_the_task_bearing_it_modified(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] « une ligne créée porte son ``+`` », and the task above it its amounts.
    main = _main(project)
    tree = _amendment(api, project)
    task = labelled(tree.items())[STUDY]
    given = _given(Lines(tree).made(task, **material(project.costs, "Banc d'essai", "50.00")))
    assert _marks(given["Banc d'essai"]) == ("added", None)
    assert given["Banc d'essai"]["changes"] == []
    assert given[STUDY]["difference"] == "modified"
    assert given[STUDY]["base"]["task"]["budgeted_amount"] == main[STUDY]["task"]["budgeted_amount"]
    assert _marks(tree.made("Essais")) == ("added", None)


def _as_read(tree: Tree, given: list[dict[str, Any]]) -> None:
    """Check that the nodes given back are those the read that follows gives, place and mark."""
    read = {each["node_id"]: each for each in tree.items()}
    for node in given:
        held = read[node["node_id"]]
        assert {key: node[key] for key in PLACED} == {key: held[key] for key in PLACED}


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_task_of_the_project_deleted_is_given_back_removed_at_its_place_with_its_line(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] « une ligne du projet supprimée sur la branche reste lue à sa place, marquée
    # retirée, en lecture seule » : the task, and the line under it, from the answer of the
    # deletion, as the read that follows gives them.
    tree = _amendment(api, project)
    answer = delete(tree, labelled(tree.items())[MAKING], project.stage.manager)
    assert answer.status_code == 200, answer.text
    given = answer.json()
    labels = [(each["task"] or each["estimate_line"])["label"] for each in given["nodes"]]
    assert labels == [MAKING, MADE]
    assert all(_marks(each) == ("removed", None) for each in given["nodes"])
    assert all(each["editable_fields"] == [] for each in given["nodes"])
    _as_read(tree, given["nodes"])
    # The summary it leaves is returned among the ancestors.
    assert SUMMARY in labelled(given["ancestors"])


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_summary_deleted_gives_back_a_subtree_mixing_all_its_nodes_in_the_order_of_the_read(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] The summary deleted holds a task of the project, its line removed earlier, and a
    # task the branch added: the first two are given back removed at their place, with their links
    # (``predecessors``) as the read gives them; the third, which the base does not carry, is gone.
    tree = _amendment(api, project)
    read = labelled(tree.items())
    manager = project.stage.manager
    assert link(tree, read[MAKING], manager, read[STUDY]).status_code == 200
    _deleted_line = delete(tree, labelled(tree.items())[MADE], manager)
    assert _deleted_line.status_code == 200, _deleted_line.text
    tree.made("Essais")
    moved_under(tree, "Essais", SUMMARY)
    answer = delete(tree, labelled(tree.items())[SUMMARY], manager)
    assert answer.status_code == 200, answer.text
    given = answer.json()["nodes"]
    labels = [(each["task"] or each["estimate_line"])["label"] for each in given]
    assert labels == [SUMMARY, MAKING, MADE]
    assert all(_marks(each) == ("removed", None) for each in given)
    _as_read(tree, given)


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_an_update_of_a_branch_reads_the_union_once_for_its_numbers_and_its_marks(
    api: ContractClient, project: Costed, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-4920] « sans lecture supplémentaire » : the marks come from the one read of the whole
    # branch that numbers the answer of a write.
    tree = _amendment(api, project)
    line = labelled(tree.items())[WIRING]
    calls: list[object] = []
    reader = numbering.read_differential

    def counted(*args: Any, **kwargs: Any) -> Any:
        calls.append(args)
        return reader(*args, **kwargs)

    monkeypatch.setattr(numbering, "read_differential", counted)
    given = _given(Lines(tree).changed(line, hours=CARRIED))
    assert given[WIRING]["difference"] == "modified"
    assert len(calls) == 1


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_node_the_branch_had_added_and_deletes_is_not_given_back(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] « une ligne que la branche avait ajoutée disparaît » : its base does not carry it.
    tree = _amendment(api, project)
    tests = tree.made("Essais")
    answer = delete(tree, tests, project.stage.manager)
    assert answer.status_code == 200, answer.text
    assert answer.json()["nodes"] == []
    assert "Essais" not in labelled(tree.items())


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_line_moved_carries_its_former_parent_and_its_tasks_their_amounts(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] A move: the line under another task changes by its parent, the base naming the
    # former; the task it leaves and the one it reaches carry their amounts.
    main = _main(project)
    tree = _amendment(api, project)
    read = labelled(tree.items())
    sent = {
        "node_ids": [read[MADE]["node_id"]],
        "parent_id": read[STUDY]["node_id"],
        "lock_version": counter(tree),
    }
    answer = api.post(f"{tree.path}/nodes/move", headers=project.stage.manager.headers, json=sent)
    assert answer.status_code == 200, answer.text
    given = _given(answer.json())
    moved = given[MADE]
    assert moved["difference"] == "modified"
    assert "parent" in moved["changes"]
    assert moved["base"]["parent_id"] == read[MAKING]["node_id"]
    for task in (MAKING, STUDY):
        assert given[task]["difference"] == "modified"
        amount = main[task]["task"]["reestimated_amount"]
        assert given[task]["base"]["task"]["reestimated_amount"] == amount
    _as_read(tree, [moved, given[STUDY]])


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_task_linked_carries_the_predecessors_of_its_base(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] ``setPredecessors``: the task linked says ``other`` and its dates, the base its
    # predecessors of before, none.
    tree = _amendment(api, project)
    read = labelled(tree.items())
    answer = link(tree, read[MAKING], project.stage.manager, read[STUDY])
    assert answer.status_code == 200, answer.text
    linked = _given(answer.json())[MAKING]
    assert linked["difference"] == "modified"
    assert {"dates", "other"} <= set(linked["changes"])
    assert linked["base"]["predecessors"] == []


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_paste_gives_back_the_rows_it_writes_marked(api: ContractClient, project: Costed) -> None:
    # [US-4920] ``applyPaste``: the task pasted on is returned modified, its label of the base in
    # regard.
    tree = _amendment(api, project)
    plan = planned(tree, labelled(tree.items())[MAKING], "label", [["Réalisation des armoires"]])
    given = _given(applied(tree, plan))
    pasted = given["Réalisation des armoires"]
    assert (pasted["difference"], pasted["base"]) == ("modified", {"task": {"label": MAKING}})


def _redated(answer: dict[str, Any], task: dict[str, Any]) -> dict[str, Any]:
    """Give the schedule of a task a write gives back re-dated, not among its ancestors."""
    assert task["node_id"] not in {each["node_id"] for each in answer["ancestors"]}
    [schedule] = [each for each in answer["rescheduled"] if each["node_id"] == task["node_id"]]
    return schedule


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_task_redated_alone_in_rescheduled_carries_its_mark_and_the_dates_of_its_base(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] « les tâches redatées que l'écriture renvoie portent la leur » (#6985): a task the
    # write re-dates without returning it whole, ``Réalisation`` after ``Étude``, is marked in
    # ``rescheduled`` as the read that follows marks it, the dates of its base alone in regard;
    # brought back to the dates of its base, it loses its mark.
    manager = project.stage.manager
    read = _main(project)
    assert link(project.tree, read[MAKING], manager, read[STUDY]).status_code == 200
    main = _main(project)
    tree = _amendment(api, project)
    making = labelled(tree.items())[MAKING]
    pushed = _redated(tree.changed(labelled(tree.items())[STUDY], duration=BRANCH_DURATION), making)
    assert pushed["difference"] == "modified"
    assert pushed["start"] != main[MAKING]["task"]["start"]
    dates = {key: main[MAKING]["task"][key] for key in ("start", "finish")}
    assert pushed["base"] == {"task": dates}
    after = labelled(tree.items())[MAKING]
    assert after["difference"] == pushed["difference"]
    assert {key: after["base"]["task"][key] for key in ("start", "finish")} == dates
    back = tree.changed(labelled(tree.items())[STUDY], duration=main[STUDY]["task"]["duration"])
    assert _marks(_redated(back, making)) == ("unchanged", None)


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_task_redated_back_to_its_dates_but_otherwise_modified_keeps_its_mark_without_dates(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] A task re-dated is judged on all its own values (#6985): renamed on the branch, then
    # pushed and brought back to the dates of its base, it stays modified, its base naming no date.
    manager = project.stage.manager
    read = _main(project)
    assert link(project.tree, read[MAKING], manager, read[STUDY]).status_code == 200
    main = _main(project)
    tree = _amendment(api, project)
    tree.changed(labelled(tree.items())[MAKING], label=RENAMED)
    making = labelled(tree.items())[RENAMED]
    tree.changed(labelled(tree.items())[STUDY], duration=BRANCH_DURATION)
    back = tree.changed(labelled(tree.items())[STUDY], duration=main[STUDY]["task"]["duration"])
    assert _marks(_redated(back, making)) == ("modified", {})


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_task_redated_on_the_main_structure_carries_no_mark(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] Off a branch, ``rescheduled`` is a projection of the schedule alone.
    manager = project.stage.manager
    read = _main(project)
    assert link(project.tree, read[MAKING], manager, read[STUDY]).status_code == 200
    _amendment(api, project)
    answer = project.tree.changed(_main(project)[STUDY], duration=BRANCH_DURATION)
    pushed = _redated(answer, read[MAKING])
    assert (pushed.get("difference"), pushed.get("base")) == (None, None)


def _hours(answer: dict[str, Any]) -> dict[str, Any]:
    """Give the line of labour an undoing or a redoing writes."""
    return labelled(answer["written"]["nodes"])[WIRING]


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_an_undoing_and_a_redoing_give_back_the_marks_of_what_they_write(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # [US-4920] The undoing brings the hours back to the base: the line loses its mark; the redoing
    # carries them again: it takes it back, with the 100 hours of its base.
    tree = _amendment(api, project)
    who = signed_in(project.stage, realm)
    changed = Lines(tree).change(labelled(tree.items())[WIRING], who, hours=CARRIED)
    assert changed.status_code == 200, changed.text
    assert _marks(_hours(undone(tree, who))) == ("unchanged", None)
    again = _hours(redone(tree, who))
    assert again["difference"] == "modified"
    assert again["base"]["estimate_line"]["hours"] == HOURS


def _deleted_by(tree: Tree, who: Person) -> dict[str, Any]:
    """Delete ``Réalisation`` from a branch, as an account signed in; give the task removed."""
    answer = delete(tree, labelled(tree.items())[MAKING], who)
    assert answer.status_code == 200, answer.text
    return labelled(answer.json()["nodes"])[MAKING]


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_deletion_undone_gives_back_the_task_and_redone_gives_it_back_removed(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # [US-4920] The undoing of the deletion brings the task of the project back, unchanged, under
    # its identifier in the branch, not that of the node of the base the deletion gave back
    # removed: the grid finds that row by its lineage (#6986, #6987). Its redoing removes it
    # again: it is given back at its place, removed, as the read gives it.
    tree = _amendment(api, project)
    who = signed_in(project.stage, realm)
    branch_id = labelled(tree.items())[MAKING]["node_id"]
    gone = _deleted_by(tree, who)
    back = labelled(undone(tree, who)["written"]["nodes"])
    assert _marks(back[MAKING]) == ("unchanged", None)
    assert back[MAKING]["node_id"] == branch_id != gone["node_id"]
    assert back[MAKING]["lineage_id"] == gone["lineage_id"]
    # The redoing writes the summary it leaves bare again, then gives back what it removes.
    written = redone(tree, who)["written"]["nodes"]
    labels = [(each["task"] or each["estimate_line"])["label"] for each in written]
    assert labels == [SUMMARY, MAKING, MADE]
    gone = [each for each in written if each["difference"] == "removed"]
    assert [each["node_id"] for each in gone] == [each["node_id"] for each in written[1:]]
    assert all(each["base"] is None for each in gone)
    _as_read(tree, written)


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_the_undoing_of_the_deletion_of_a_node_the_branch_had_added_gives_it_back_added(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # [US-4920] The contract says the undoing gives `added` back for a node the branch had added.
    tree = _amendment(api, project)
    who = signed_in(project.stage, realm)
    tests = tree.made("Essais")
    answer = delete(tree, tests, who)
    assert answer.status_code == 200, answer.text
    assert answer.json()["nodes"] == []
    back = labelled(undone(tree, who)["written"]["nodes"])
    assert _marks(back["Essais"]) == ("added", None)
    assert labelled(tree.items())["Essais"]["difference"] == "added"


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_write_of_the_main_structure_carries_no_mark(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] Off a branch nothing changes: the main structure is read relative to nothing.
    _amendment(api, project)
    given = project.tree.changed(_main(project)[MAKING], duration=BRANCH_DURATION)
    for node in [*given["nodes"], *given["ancestors"]]:
        assert (node.get("difference"), node.get("changes"), node.get("base")) == (
            None,
            None,
            None,
        )
