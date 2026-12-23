# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The read of a branch: the values of its base, and every change it makes said (US-4920/L1).

``listNodes`` of a branch — a differential, the own estimate of a risk — is the comparison that
serves two revisions, its base standing for the base revision (EP-45, "Ce qu'une branche donne à
lire"): each node modified carries what its base carried of what differs (``Node.base``, of the
shape of ``ComparedNodeBase``), and ``changes`` names all that changes of it, ``other`` included —
a label, the hours of a line, a predecessor (#6407, #6457; revisits EP-27, #5794). The differences
of the comparison (``deltas``) are not served on a branch; « Écarts seulement » stays a filter of
the server, on ``difference``. The own estimate pruned is read so against what it is exact against
(``test_own_estimates_pruned``, ``test_own_estimates_pruned_against_base``).

On the project costed at 1 000 (``risks_support.costed``), ``Réalisation`` lasting five days, given
a line of labour of 100 hours under ``Étude``. The example of the specification is a fixture
(``fixtures/estimate/branch_base_values.json``). Every answer is checked against the contract
(``ContractClient``).
"""

import json
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from amendments_support import on, opened_amendment
from estimate_support import Costing, Lines, costing
from history_support import delete, link
from projects_support import Scene
from projects_support import scene as make_scene
from risks_support import MAKING, STUDY, Costed, Risks, costed
from test_own_estimates_whole import HOURS, WIRING, labelled

if TYPE_CHECKING:
    from nodes_support import Tree
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

FIXTURE = json.loads(
    (
        Path(__file__).resolve().parents[2] / "fixtures" / "estimate" / "branch_base_values.json"
    ).read_text()
)
# The duration of ``Réalisation`` in the project, and in the branch, which pushes its finish five
# working days later; the hours of the line of labour carried from 100 to 130.
PROJECT_DURATION, BRANCH_DURATION = FIXTURE["task"]["project"], FIXTURE["task"]["branch"]
CARRIED = FIXTURE["line"]["branch"]
# A line of the project no branch here touches.
UNTOUCHED = "Fabrication"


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
    """Give the project costed at 1 000, ``Réalisation`` of five days, a line of 100 hours."""
    made = costed(api, stage, costs)
    labour = {"label": WIRING, "quantity": "1", "resource_role_id": str(costs.role), "hours": HOURS}
    made.lines.made(str(made.tasks[STUDY]), **labour)
    made.tree.changed(labelled(made.tree.items())[MAKING], duration=PROJECT_DURATION)
    return made


def _pushed_and_carried(tree: Tree) -> dict[str, dict[str, Any]]:
    """Push the finish of ``Réalisation`` five days, the line to 130 hours; read the branch."""
    tree.changed(labelled(tree.items())[MAKING], duration=BRANCH_DURATION)
    Lines(tree).changed(labelled(tree.items())[WIRING], hours=CARRIED)
    return labelled(tree.items())


def _base_values(project: Costed, read: dict[str, dict[str, Any]]) -> None:
    """Check that the branch read gives the project's finish and hours, and says every change."""
    main = labelled(project.tree.items())
    pushed, carried = read[MAKING], read[WIRING]
    assert pushed["difference"] == "modified"
    assert {"dates", "duration"} <= set(pushed["changes"])
    assert pushed["task"]["finish"] != main[MAKING]["task"]["finish"]
    assert pushed["base"]["task"]["finish"] == main[MAKING]["task"]["finish"]
    assert pushed["base"]["task"]["duration"] == main[MAKING]["task"]["duration"]
    assert "start" not in pushed["base"]["task"]
    assert carried["difference"] == "modified"
    # The hours are no change ``NodeChange`` names: ``other``, which a branch now says.
    assert {"reestimated_amount", "other"} <= set(carried["changes"])
    assert carried["estimate_line"]["hours"] == CARRIED
    assert carried["base"]["estimate_line"]["hours"] == FIXTURE["line"]["project"] == HOURS
    reestimated = main[WIRING]["estimate_line"]["reestimated_amount"]
    assert carried["base"]["estimate_line"]["reestimated_amount"] == reestimated
    assert "label" not in carried["base"]["estimate_line"]
    # The task that bears the line differs by its amounts alone, those of the project in its base:
    # no date, duration nor progress, the values the grid of the planning marks.
    study = read[STUDY]
    assert (study["difference"], study["changes"]) == ("modified", ["other"])
    # What the branch holds of the project: the lines entered of the task, not the provision line
    # the main structure computes under it for a risk, which an own estimate does not bear.
    borne = [
        line
        for each in main.values()
        if each["parent_id"] == main[STUDY]["node_id"]
        and (line := each["estimate_line"])
        and not line["is_computed"]
    ]
    amounts = ("base_amount", "budgeted_amount", "reestimated_amount")
    assert study["base"] == {
        "task": {name: f"{sum(Decimal(line[name]) for line in borne):.2f}" for name in amounts}
    }
    # A node unchanged carries no base, and no node the differences of a comparison.
    assert (read[UNTOUCHED]["difference"], read[UNTOUCHED]["base"]) == ("unchanged", None)
    assert all("deltas" not in each for each in read.values())


@pytest.mark.requirement("WF-RIS-0030-A")
@pytest.mark.story("US-4920")
def test_an_own_estimate_gives_the_finish_and_the_hours_of_the_main_structure(
    api: ContractClient, project: Costed
) -> None:
    # « Dans le devis propre d'un risque, une tâche dont la fin est repoussée de cinq jours est
    # présentée modifiée dans la grille de planning, avec la date de fin de la structure principale
    # […] ; une ligne portée de 100 à 130 heures est présentée modifiée dans la grille de devis,
    # avec les 100 heures de la structure principale » (WF-RIS-0030-A#16c960903e70): the read gives
    # the values the grids show, which grid marks what being the front's (US-4920/L3).
    risk = Risks(api, project).declared("0.5")
    _base_values(project, _pushed_and_carried(on(project.tree, risk["structure_id"])))


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_an_amendment_gives_the_finish_and_the_hours_of_its_base(
    api: ContractClient, project: Costed
) -> None:
    # « Dans un différentiel, une tâche dont la fin est repoussée de cinq jours est présentée
    # modifiée dans la grille de planning, avec la date de fin de sa base […] ; une ligne portée de
    # 100 à 130 heures est présentée modifiée dans la grille de devis, avec les 100 heures de sa
    # base. Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée
    # modifiée » : on the read that follows, the answer of the write being US-4920/L2's.
    tree = on(project.tree, opened_amendment(api, project))
    _base_values(project, _pushed_and_carried(tree))
    Lines(tree).changed(labelled(tree.items())[WIRING], label="Câblage des armoires")
    read = labelled(tree.items())
    renamed = read["Câblage des armoires"]
    assert renamed["difference"] == "modified"
    assert renamed["base"]["estimate_line"]["hours"] == HOURS
    assert renamed["base"]["estimate_line"]["label"] == WIRING


@pytest.mark.requirement("WF-RIS-0030-A")
@pytest.mark.story("US-4920")
def test_a_risk_just_declared_presents_no_base_on_any_node(
    api: ContractClient, project: Costed
) -> None:
    # « La grille d'un devis propre qui vient d'être créé présente les tâches et les lignes de la
    # structure principale, aucune n'étant présentée ajoutée, modifiée ou retirée » : and no cell
    # carries a mark, no node a base.
    risk = Risks(api, project).declared("0.5")
    read = on(project.tree, risk["structure_id"]).items()
    assert {(each["difference"], each["base"]) for each in read} == {("unchanged", None)}
    assert all(each["changes"] == [] for each in read)


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_predecessor_added_is_other_and_its_base_has_none(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] « dit tout ce qui change, prédécesseurs […] compris » : the task linked says
    # ``other``, the base its predecessors of before, none; its start moved, its dates.
    tree = on(project.tree, opened_amendment(api, project))
    read = labelled(tree.items())
    answer = link(tree, read[MAKING], project.stage.manager, read[STUDY])
    assert answer.status_code == 200, answer.text
    linked = labelled(tree.items())[MAKING]
    assert linked["difference"] == "modified"
    assert {"dates", "other"} <= set(linked["changes"])
    assert linked["base"]["predecessors"] == []
    assert [each["predecessor_node_id"] for each in linked["predecessors"]] == [
        read[STUDY]["node_id"]
    ]


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_the_base_of_a_branch_is_reduced_to_the_fields_read_and_kept_by_the_filter(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] The base carries only what the read returns (``fields``), as a comparison does, and
    # « Écarts seulement » keeps what the branch designates, each node with its base.
    tree = on(project.tree, opened_amendment(api, project))
    _pushed_and_carried(tree)
    narrowed = {
        (each.get("task") or each["estimate_line"])["label"]: each
        for each in tree.items("?fields=task.label,task.finish,estimate_line.label")
    }
    assert narrowed[MAKING]["base"] == {"task": {"finish": _finish(project)}}
    assert narrowed[WIRING]["base"] == {}
    kept = labelled(tree.items("?difference=modified"))
    assert {MAKING, WIRING} <= set(kept)
    assert UNTOUCHED not in kept
    assert kept[WIRING]["base"]["estimate_line"]["hours"] == HOURS


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_the_filter_keeps_a_line_only_its_label_changes_and_its_ancestor(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] « Écarts seulement » keeps every line the branch designates, those it does not
    # mark included: a line whose label alone changes is ``other``, modified all the same, kept
    # with its base and the summary above it. Whether the grid shows a mark on it is the front's
    # rule (US-4920/L3), not the read's.
    tree = on(project.tree, opened_amendment(api, project))
    Lines(tree).changed(labelled(tree.items())[WIRING], label="Câblage des armoires")
    kept = labelled(tree.items("?difference=modified"))
    renamed = kept["Câblage des armoires"]
    assert (renamed["difference"], renamed["changes"]) == ("modified", ["other"])
    assert renamed["base"]["estimate_line"]["label"] == WIRING
    assert kept[STUDY]["difference"] == "modified"
    assert UNTOUCHED not in kept


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-4920")
def test_a_node_added_or_removed_by_an_amendment_has_no_base(
    api: ContractClient, project: Costed
) -> None:
    # [US-4920] The base values are those of a node the branch and its base both hold: a node
    # added has none, and a node removed, read from its base, is itself the base.
    tree = on(project.tree, opened_amendment(api, project))
    tree.made("Essais")
    answer = delete(tree, labelled(tree.items())[UNTOUCHED], project.stage.manager)
    assert answer.status_code == 200, answer.text
    read = labelled(tree.items())
    assert (read["Essais"]["difference"], read["Essais"]["base"]) == ("added", None)
    assert (read[UNTOUCHED]["difference"], read[UNTOUCHED]["base"]) == ("removed", None)


def _finish(project: Costed) -> str:
    """Read the finish of ``Réalisation`` in the main structure."""
    return labelled(project.tree.items())[MAKING]["task"]["finish"]
