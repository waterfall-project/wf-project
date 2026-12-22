# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The recomposition of an own estimate pruned, and its route (US-3070/L5).

A marking prunes the own estimate of a risk whole and up to date to what it designates, and the next
revision takes it up so (US-3070/L4). ``recomposeCostStructure`` makes it whole again in the current
revision (EP-30, "La recomposition, la mise à jour et l'élagage"): its base and its structure copied
from the main structure of the marked revision it names, priced and dated again, what it designates
laid on it by the lineage, the engine replayed once; up to date if the main structure of the current
revision has not changed since, out of date otherwise; neither in the undoable history nor in the
journal. Refused by the first condition its command ``recompose`` lacks.

On the project costed at 1 000 (``risks_support.costed``) given a line of labour of 100 hours under
``Étude``, whose own estimate adds ``Renfort``, carries the line to 130 hours and abandons
``Réalisation`` through the service. Every answer is checked against the contract
(``ContractClient``).
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import commands_of, contributor_with, listed, on, opened_amendment
from estimate_support import Costing, costing
from history_support import counter, link
from nodes_support import Tree, entries, mark, refusal
from own_estimates_support import held_tasks
from projects_support import Scene
from projects_support import scene as make_scene
from risks_support import MAKING, STUDY, Costed, Risks, costed, recompose, recomposed
from sqlalchemy import func, select
from test_own_estimates_whole import ADDED, HOURS, WIRING, designated, labelled, outside_provisions

from waterfall.core.planning.tables import Node
from waterfall.core.revisions.interface import branch_base, own_estimate_state
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.audit import AuditEntry

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.core.revisions.interface import OwnEstimateState
    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-3070")

# The line of ``Réalisation``, which goes with the task the own estimate abandons.
MAKING_LINE = "Fabrication"
# What the own estimate of the fabric presents, pruned or whole: what it designates, and the rest of
# the project unchanged once whole.
FORBIDDEN = "STATE_FORBIDS_OPERATION"
DESIGNATED = {ADDED: "added", WIRING: "modified", MAKING: "removed", MAKING_LINE: "removed"}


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
    """Give the project costed at 1 000, and a line of labour of 100 hours under ``Étude``."""
    made = costed(api, stage, costs)
    labour = {"label": WIRING, "quantity": "1", "resource_role_id": str(costs.role), "hours": HOURS}
    made.lines.made(str(made.tasks[STUDY]), **labour)
    return made


def _state(project: Costed, structure_id: object) -> OwnEstimateState:
    """Read the state of an own estimate through the interface of the revisions."""
    with project.stage.database.transaction() as session:
        return own_estimate_state(session, project.project_id, UUID(str(structure_id)))


def _base(project: Costed, structure_id: object) -> UUID | None:
    """Read the base of an own estimate, none while pruned."""
    with project.stage.database.transaction() as session:
        return branch_base(session, project.project_id, UUID(str(structure_id)))


def _journal(project: Costed) -> int:
    """Count the inscriptions of the journal."""
    with project.stage.database.transaction() as session:
        return session.scalar(select(func.count()).select_from(AuditEntry)) or 0


def _next(api: ContractClient, project: Costed, structure_id: str) -> tuple[Tree, str]:
    """Mark the current revision, open the next; give its main structure and the own estimate."""
    mark(project.stage, {"revision_id": str(project.revision_id)})
    opened = Risks(api, project).revision()
    with project.stage.database.transaction() as session:
        lineage = session.scalar(
            select(CostStructure.lineage_id).where(CostStructure.id == UUID(structure_id))
        )
        copied = session.scalar(
            select(CostStructure.id).where(
                CostStructure.revision_id == UUID(opened["revision_id"]),
                CostStructure.lineage_id == lineage,
            )
        )
    assert copied is not None
    return Tree(api, project.stage, opened), str(copied)


def _read(main: Tree, structure_id: str) -> dict[str, Any]:
    """Read the nodes of a structure of the revision of a main structure, by label."""
    return labelled(on(main, structure_id).items())


def _differences(read: dict[str, Any]) -> dict[str, str]:
    """Give the mark of each node read, by label."""
    return {label: each["difference"] for label, each in read.items()}


def _prepared(api: ContractClient, project: Costed) -> str:
    """Declare a risk whose own estimate adds, modifies and abandons; give its own estimate."""
    risk = Risks(api, project).declared("0.5")
    designated(project, on(project.tree, risk["structure_id"]))
    return risk["structure_id"]


def _listed(main: Tree, structure_id: str) -> Any:
    """Read a structure of the revision of a main structure as the list gives it."""
    answer = main.api.get(main.path.rsplit("/", 1)[0], headers=main.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return next(each for each in answer.json() if each["structure_id"] == structure_id)


@pytest.mark.requirement("WF-RIS-0030-A")
def test_the_recomposition_makes_an_own_estimate_pruned_whole_without_changing_what_it_designates(
    api: ContractClient, project: Costed
) -> None:
    # « la recomposition d'un devis propre élagué le rend entier sans rien changer de ce qu'il
    # désigne : après elle, sa grille présente ajouté, modifié et retiré ce que la révision marquée
    # présentait ; elle n'entre ni à l'historique annulable ni au journal ».
    own = _prepared(api, project)
    presented = _differences(labelled(on(project.tree, own).items()))
    main, copy = _next(api, project, own)
    revision = main.revision["revision_id"]
    pruned = _read(main, copy)
    assert {label: each["difference"] for label, each in pruned.items() if label in DESIGNATED} == (
        DESIGNATED
    )
    listed_before = _listed(main, copy)
    assert commands_of(listed_before)["recompose"] == (True, [])
    before = (len(entries(project.stage)), _journal(project))
    answer = recomposed(api, project, (revision, copy))
    assert (answer["is_pruned"], answer["is_up_to_date"]) == (False, True)
    assert answer["lock_version"] == listed_before["lock_version"] + 1
    assert "recompose" not in commands_of(answer)
    assert commands_of(answer)["edit_planning"] == (True, [])
    state = _state(project, copy)
    assert (state.whole, state.up_to_date) == (True, True)
    assert _base(project, copy) is not None
    whole = _read(main, copy)
    assert {label: whole[label]["difference"] for label in DESIGNATED} == DESIGNATED
    assert whole[WIRING]["estimate_line"]["hours"] == "130"
    assert _differences(whole) == presented
    # In the order of the plan the own estimate had before the marking.
    assert list(whole) == list(presented)
    assert set(outside_provisions(main)) | {ADDED} == {
        label for label in whole if not label.startswith("Provision")
    }
    assert (len(entries(project.stage)), _journal(project)) == before


@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_recomposition_leaves_the_own_estimate_out_of_date_when_the_main_structure_moved(
    api: ContractClient, project: Costed
) -> None:
    # « elle laisse le devis propre en retard si la structure principale de la révision en cours a
    # changé depuis » : its base is the main structure of the marked revision, the task the main
    # structure received since not in it; its update follows.
    own = _prepared(api, project)
    main, copy = _next(api, project, own)
    revision = main.revision["revision_id"]
    main.made("Recette")
    answer = recomposed(api, project, (revision, copy))
    assert (answer["is_pruned"], answer["is_up_to_date"]) == (False, False)
    assert commands_of(answer)["rebase"] == (True, [])
    assert commands_of(answer)["edit_estimate"] == (False, ["own_estimate_up_to_date"])
    assert "Recette" not in held_tasks(project, UUID(copy))
    whole = _read(main, copy)
    assert {label: whole[label]["difference"] for label in DESIGNATED} == DESIGNATED


@pytest.mark.requirement("WF-RIS-0030-A")
def test_a_link_the_own_estimate_adds_is_laid_on_the_copy(
    api: ContractClient, project: Costed
) -> None:
    # The own estimate links the task it adds after ``Étude``: kept with its two ends at the
    # marking, laid again by the recomposition, presented added on ``Renfort``.
    risk = Risks(api, project).declared("0.5")
    tree = on(project.tree, risk["structure_id"])
    added = tree.made(ADDED)
    study = labelled(tree.items())[STUDY]
    answer = link(tree, added, project.stage.manager, study)
    assert answer.status_code == 200, answer.text
    main, copy = _next(api, project, risk["structure_id"])
    recomposed(api, project, (main.revision["revision_id"], copy))
    whole = _read(main, copy)
    assert whole[ADDED]["difference"] == "added"
    assert [each["predecessor_node_id"] for each in whole[ADDED]["predecessors"]] == [
        whole[STUDY]["node_id"]
    ]
    assert whole[STUDY]["difference"] == "unchanged"


def test_the_recomposition_is_refused_by_the_condition_its_command_lacks(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # 409 ``STATE_FORBIDS_OPERATION``, the first condition: ``revision_draft`` on a marked revision,
    # which keeps the own estimate pruned; ``own_estimate_pruned`` on the main structure, a whole
    # own estimate, and on one already recomposed; 403 without the entry of the risks.
    own = _prepared(api, project)
    whole = recompose(api, project, (project.revision_id, own))
    assert refusal(whole) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "own_estimate_pruned"},
    )
    main_tree, copy = _next(api, project, own)
    revision = main_tree.revision["revision_id"]
    marked = recompose(api, project, (project.revision_id, own))
    assert refusal(marked) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "revision_draft"},
    )
    main = recompose(api, project, (revision, main_tree.structure_id))
    assert refusal(main)[2] == {"missing_condition": "own_estimate_pruned"}
    reader = contributor_with(project, realm, "risks.read")
    assert recompose(api, project, (revision, copy), reader).status_code == 403
    assert _state(project, copy).pruned
    recomposed(api, project, (revision, copy))
    again = recompose(api, project, (revision, copy))
    assert refusal(again)[2] == {"missing_condition": "own_estimate_pruned"}
    unknown = recompose(api, project, (revision, "01926f3a-7c00-7000-8000-000000000999"))
    assert unknown.status_code == 404


def test_the_listed_structures_offer_the_recomposition_on_an_own_estimate_pruned_alone(
    api: ContractClient, project: Costed
) -> None:
    # ``recompose`` listed on the own estimate pruned, not consumed, and on no other structure.
    own = _prepared(api, project)
    assert all("recompose" not in commands_of(each) for each in listed(api, project))
    main, copy = _next(api, project, own)
    listed_after = _listed(main, copy)
    assert commands_of(listed_after)["recompose"] == (True, [])
    assert commands_of(listed_after)["rebase"][1][0] == "own_estimate_whole"
    assert "recompose" not in commands_of(_listed(main, main.structure_id))


@pytest.mark.requirement("WF-RIS-0030-A")
def test_tasks_the_own_estimate_adds_between_two_of_the_project_keep_their_place(
    api: ContractClient, project: Costed
) -> None:
    # Two tasks added after ``Étude``, before ``Réalisation``: pruned, the own estimate keeps them
    # alone at the first level; recomposed, they come back between the two, in their order.
    risk = Risks(api, project).declared("0.5")
    own = on(project.tree, risk["structure_id"])
    added = [own.made(ADDED), own.made("Renfort bis")]
    study = labelled(own.items())[STUDY]
    sent = {
        "node_ids": [each["node_id"] for each in added],
        "parent_id": None,
        "after_node_id": study["node_id"],
        "lock_version": counter(own),
    }
    moved = api.post(f"{own.path}/nodes/move", headers=project.stage.manager.headers, json=sent)
    assert moved.status_code == 200, moved.text
    before = list(_differences(labelled(own.items())))
    assert before.index(ADDED) < before.index("Renfort bis") < before.index(MAKING)
    main, copy = _next(api, project, risk["structure_id"])
    recomposed(api, project, (main.revision["revision_id"], copy))
    assert list(_differences(_read(main, copy))) == before


@pytest.mark.requirement("WF-RIS-0030-A")
def test_the_recomposition_rebuilds_the_order_of_the_siblings_on_the_ranks_of_the_main_structure(
    api: ContractClient, project: Costed
) -> None:
    # The pruning does not keep the rank of the siblings it removes: the recomposition places them
    # on the ranks of the main structure, each addition after what preceded it (EP-30, "La
    # recomposition", choice of US-3070/L5 accepted by the author on 2026-12-03). The own estimate
    # adds ``Renfort`` last and moves ``Réalisation`` before ``Étude``: recomposed, ``Étude`` and
    # ``Réalisation`` take back the order of the main structure, ``Renfort`` after them.
    risk = Risks(api, project).declared("0.5")
    own = on(project.tree, risk["structure_id"])
    own.made(ADDED)
    making = labelled(own.items())[MAKING]
    sent = {
        "node_ids": [making["node_id"]],
        "parent_id": None,
        "after_node_id": None,
        "lock_version": counter(own),
    }
    moved = api.post(f"{own.path}/nodes/move", headers=project.stage.manager.headers, json=sent)
    assert moved.status_code == 200, moved.text
    assert _tasks(labelled(own.items())) == [MAKING, STUDY, ADDED]
    main, copy = _next(api, project, risk["structure_id"])
    recomposed(api, project, (main.revision["revision_id"], copy))
    assert _tasks(_read(main, copy)) == [STUDY, MAKING, ADDED]


def _tasks(read: dict[str, Any]) -> list[str]:
    """Give the labels of the tasks read, in their order."""
    return [label for label, each in read.items() if each["task"]]


@pytest.mark.story("US-4880")
@pytest.mark.requirement("WF-RIS-0030-A")
def test_a_recomposition_names_the_base_the_revision_holds_of_its_state_and_copies_none(
    api: ContractClient, project: Costed
) -> None:
    # [US-4880] The recomposition names the base of the state of the main structure the revision
    # holds, or creates it (``base_born``): a differential taken up with the own estimate holds one
    # of the same state, which the recomposition finds, its nodes left as they are and no base
    # written for the own estimate.
    own = _prepared(api, project)
    amendment = opened_amendment(api, project)
    main, copy = _next(api, project, own)
    revision = UUID(main.revision["revision_id"])
    with project.stage.database.transaction() as session:
        taken = session.scalar(
            select(CostStructure.id).where(
                CostStructure.revision_id == revision, CostStructure.kind == "amendment"
            )
        )
        assert taken is not None
        base = branch_base(session, project.project_id, taken)
        held = sorted(
            session.execute(
                select(Node.lineage_id, Node.kind).where(Node.structure_id == base)
            ).all()
        )
        bases = list(
            session.scalars(
                select(CostStructure.id).where(
                    CostStructure.revision_id == revision, CostStructure.kind == "base"
                )
            )
        )
    assert amendment
    assert base is not None
    assert bases == [base]
    assert _base(project, copy) is None
    recomposed(api, project, (main.revision["revision_id"], copy))
    assert _base(project, copy) == base
    with project.stage.database.transaction() as session:
        assert list(
            session.scalars(
                select(CostStructure.id).where(
                    CostStructure.revision_id == revision, CostStructure.kind == "base"
                )
            )
        ) == [base]
        assert (
            sorted(
                session.execute(
                    select(Node.lineage_id, Node.kind).where(Node.structure_id == base)
                ).all()
            )
            == held
        )
