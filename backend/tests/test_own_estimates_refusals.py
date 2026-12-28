# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What an own estimate out of date or pruned refuses, and what its risk says (US-3090/L2).

The own estimate of a risk is a differential of the main structure: out of date once a write of the
main structure moved on, it waits for its update before an entry — a write of its tree —, a review
that leaves or makes its risk identified, and the report and the declaration of the occurrence;
pruned by a marking, it waits first for its recomposition (``own_estimate_whole``, then
``own_estimate_up_to_date``). The review that dismisses the risk is not refused. Each refusal is a
409 ``STATE_FORBIDS_OPERATION`` naming its condition, nothing is written, and the commands of the
structure and of the risk say the same condition. Every answer is checked against the contract
(``ContractClient``). The own estimate pruned is set around the service, as the pruning of
US-3070 will write it.
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from amendments_support import commands_of, node_labelled, on
from estimate_support import Costing, costing
from history_support import link, redo, undo
from nodes_support import SESSION, refusal, signed_in
from occurrence_support import Occurring, occurring
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from rebases_support import confirmation, links_of
from risk_own_estimate_support import (
    Declared,
    designating,
    held,
    pruned,
    reestimated,
    state,
)
from risk_own_estimate_support import rebased as updated
from risks_support import Costed, costed, material
from sqlalchemy import select

from waterfall.core.planning import writing
from waterfall.core.planning.interface import Writer, redo_last_undo, snapshots, undo_last_change
from waterfall.core.planning.tables import Node
from waterfall.core.risks.commands import PROJECT_MANAGER, RiskStanding, risk_conditions
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ForbiddenError

if TYPE_CHECKING:
    from collections.abc import Callable

    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

CONDITION = "STATE_FORBIDS_OPERATION"
LATE, WHOLE = "own_estimate_up_to_date", "own_estimate_whole"
CURRENT = "current_revision_exists"


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name, the provision's among them."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision: Plans 600, Fabrication 400."""
    return costed(api, stage, costs)


def refused_by(answer: Any, condition: str) -> None:
    """Assert a refusal by 409, the condition named, and nothing else."""
    assert refusal(answer) == (409, CONDITION, {"missing_condition": condition})


def late(api: ContractClient, project: Costed) -> Declared:
    """Declare a risk whose own estimate designates a line, then leave it out of date."""
    risk = designating(api, project)
    reestimated(project)
    assert state(api, project, risk.structure_id)["is_up_to_date"] is False
    return risk


def risks_of(api: ContractClient, project: Costed) -> list[dict[str, Any]]:
    """List the risks of the project, as the manager does."""
    answer = api.get(
        f"{PROJECTS}/{project.project_id}/risks", headers=project.stage.manager.headers
    )
    assert answer.status_code == 200, answer.text
    return answer.json()["items"]


def asked(read: dict[str, Any], command: str) -> tuple[bool, list[str]]:
    """Give whether a command of a risk is available, and what it lacks."""
    return commands_of(read)[command]


# --- The entries of the tree ----------------------------------------------------------------------


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_an_entry_on_an_own_estimate_out_of_date_is_refused_until_it_is_updated(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « Sur un devis propre en retard, une saisie … n'aboutit[t] qu'une fois le devis
    # propre mis à jour » : a creation, a cell, a line are refused by 409
    # ``own_estimate_up_to_date``, nothing written; once updated they succeed.
    risk = late(api, project)
    before = held(api, project, risk)
    plans = next(each for each in risk.own.items() if each["task"])
    created = risk.own.create("Reprise")
    refused_by(created, LATE)
    refused_by(risk.own.change(plans, label="Plans bis"), LATE)
    line = material(project.costs, "Renfort", "5.00")
    sent = {"kind": "estimate_line", "parent_id": plans["node_id"], "estimate_line": line}
    headers = project.stage.manager.headers
    refused_by(api.post(f"{risk.own.path}/nodes", headers=headers, json=sent), LATE)
    assert held(api, project, risk) == before
    assert updated(api, project, risk.structure_id).status_code == 200
    assert risk.own.create("Reprise").status_code == 201


def deleted(risk: Declared, node: dict[str, Any], manager: Any) -> Any:
    """Delete a node of the own estimate of a risk at its counter read; give the answer."""
    return risk.own.api.delete(
        f"{risk.own.path}/nodes/{node['node_id']}",
        headers=manager.headers,
        params={"lock_version": node["lock_version"]},
    )


def linked_then_late(api: ContractClient, project: Costed) -> Declared:
    """Give a risk whose own estimate links Suite after Reprise and Contrôle, then out of date."""
    risk = designating(api, project)
    for label in ("Reprise", "Contrôle", "Suite", "Autre"):
        risk.own.made(label)
    manager = project.stage.manager
    made = link(
        risk.own,
        node_labelled(risk.own, "Suite"),
        manager,
        node_labelled(risk.own, "Reprise"),
        node_labelled(risk.own, "Contrôle"),
    )
    assert made.status_code == 200, made.text
    reestimated(project)
    assert state(api, project, risk.structure_id)["is_up_to_date"] is False
    return risk


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_on_an_own_estimate_out_of_date_the_writes_that_take_away_go_through_the_others_not(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090, #4595] la sortie du chef de projet quand la mise à jour est refusée : sur un devis
    # propre en retard, un ``setPredecessors`` qui ne fait que retirer des liaisons et un
    # ``deleteNode`` aboutissent; un qui ajoute ou remplace une liaison reste refusé 409
    # ``own_estimate_up_to_date``, rien n'est écrit.
    risk = linked_then_late(api, project)
    manager = project.stage.manager
    before = held(api, project, risk)

    def following(*labels: str) -> Any:
        found = (node_labelled(risk.own, each) for each in labels)
        return link(risk.own, node_labelled(risk.own, "Suite"), manager, *found)

    for sent in (("Autre",), ("Reprise", "Autre"), ("Reprise", "Contrôle", "Autre")):
        refused_by(following(*sent), LATE)
    assert held(api, project, risk) == before
    assert following("Reprise").status_code == 200
    assert following().status_code == 200
    assert deleted(risk, node_labelled(risk.own, "Autre"), manager).status_code == 200
    assert deleted(risk, node_labelled(risk.own, "Reprise"), manager).status_code == 200
    assert updated(api, project, risk.structure_id).status_code == 200


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_on_an_own_estimate_pruned_the_writes_that_take_away_are_refused_as_the_others(
    api: ContractClient, project: Costed
) -> None:
    # La sortie ne vaut que sur un devis propre en retard : élagué, ``own_estimate_whole``.
    risk = linked_then_late(api, project)
    pruned(project, risk)
    manager = project.stage.manager
    before = held(api, project, risk)
    refused_by(link(risk.own, node_labelled(risk.own, "Suite"), manager), WHOLE)
    refused_by(deleted(risk, node_labelled(risk.own, "Autre"), manager), WHOLE)
    assert held(api, project, risk) == before


def put(risk: Declared, node: dict[str, Any], sent: list[dict[str, Any]], version: int) -> Any:
    """Replace the predecessors of a task of the own estimate at a counter; give the answer."""
    body = {"predecessors": sent, "lock_version": version}
    return risk.own.api.put(
        f"{risk.own.path}/nodes/{node['node_id']}/predecessors",
        headers=risk.own.stage.manager.headers,
        json=body,
    )


def edge(
    risk: Declared,
    label: str,
    kind: str = "finish_to_start",
    lag: tuple[str, str] = ("0", "d"),
) -> dict[str, Any]:
    """Give a link sent from a task of the own estimate, of a type and a lag."""
    return {
        "predecessor_node_id": node_labelled(risk.own, label)["node_id"],
        "link_type": kind,
        "lag": {"value": lag[0], "unit": lag[1]},
    }


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_on_an_own_estimate_out_of_date_a_link_changed_in_type_or_lag_is_refused_the_same_set_goes(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090, #4595] seul un retrait aboutit : le même prédécesseur d'un autre type ou d'un autre
    # décalage (valeur, puis unité) est une saisie, refusée 409 ``own_estimate_up_to_date``, rien
    # n'est écrit; le même ensemble à l'identique ne retire ni n'ajoute rien, il aboutit.
    risk = linked_then_late(api, project)
    before = held(api, project, risk)
    suite = node_labelled(risk.own, "Suite")
    version = suite["lock_version"]
    contract = edge(risk, "Contrôle")
    for changed in (
        edge(risk, "Reprise", "start_to_start"),
        edge(risk, "Reprise", lag=("1", "d")),
        edge(risk, "Reprise", lag=("0", "h")),
    ):
        refused_by(put(risk, suite, [changed, contract], version), LATE)
    assert held(api, project, risk) == before
    assert put(risk, suite, [edge(risk, "Reprise"), contract], version).status_code == 200


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_on_an_own_estimate_out_of_date_the_refusals_of_a_replacement_come_in_their_order(
    api: ContractClient, project: Costed
) -> None:
    # Un nœud inconnu est 404, non 409; un ajout à un compteur périmé est refusé 409 avant que le
    # compteur soit jugé, un retrait à un compteur périmé 412.
    risk = linked_then_late(api, project)
    suite = node_labelled(risk.own, "Suite")
    version = suite["lock_version"]
    unknown = {"node_id": str(uuid4()), "lock_version": 1}
    assert put(risk, unknown, [], 1).status_code == 404
    refused_by(put(risk, suite, [edge(risk, "Autre")], version + 7), LATE)
    assert put(risk, suite, [edge(risk, "Reprise")], version + 7).status_code == 412


def pruned_once[T](project: Costed, risk: Declared, step: Callable[..., T]) -> Callable[..., T]:
    """Give ``step`` that prunes the own estimate once, at its first call, after it.

    Pruned for good from then on: a second call, or a write after, would find it pruned at its
    first judgment, and no longer prove the second.
    """
    done: list[bool] = []

    def pruning(*args: Any, **kwargs: Any) -> T:
        given = step(*args, **kwargs)
        if not done:
            done.append(True)
            pruned(project, risk)
        return given

    return pruning


def before_lock_pruned(monkeypatch: pytest.MonkeyPatch, project: Costed, risk: Declared) -> None:
    """Prune the own estimate between the judgment before the lock of a write and its lock.

    Where the write reads it: ``writing`` judges by its own name (``_judged``).
    """
    judged = pruned_once(project, risk, writing.judge_own_estimate_write)
    monkeypatch.setattr(writing, "judge_own_estimate_write", judged)


def written_of(project: Costed, risk: Declared) -> tuple[set[UUID], dict[Any, str]]:
    """Read the nodes and the links of an own estimate, around the service."""
    with project.stage.database.transaction() as session:
        nodes = set(
            session.scalars(select(Node.id).where(Node.structure_id == UUID(risk.structure_id)))
        )
    return nodes, links_of(project, risk.structure_id)


def _deleting(risk: Declared) -> Any:
    return deleted(risk, node_labelled(risk.own, "Autre"), risk.own.stage.manager)


def _replacing(*sent: tuple[str, str]) -> Callable[[Declared], Any]:
    """Give the replacement of the predecessors of Suite by the links sent, each a task, a type."""

    def replacing(risk: Declared) -> Any:
        suite = node_labelled(risk.own, "Suite")
        links = [edge(risk, label, kind) for label, kind in sent]
        return put(risk, suite, links, suite["lock_version"])

    return replacing


FS, SS = "finish_to_start", "start_to_start"
# Every write the judgment of the own estimate lets through on one out of date before its lock, or
# refuses under it: ``deleteNode``; ``setPredecessors`` that only takes away, that sends the same
# set, that adds a link, that changes the type of one (#5557, #5622). The ordinary entries of a
# line or a task are not raced: ``_judged`` judges the revision (``judge_revision``) before the
# own estimate (``judge_own_estimate_write``), and the marking locks the revision. An entry that
# passed the first sees a pruning at once wait for the lock of the revision, or the revision
# marked refuse it: the window between the two judgments is out of reach
# (planning/writing.py:199-208).
RACED: dict[str, Callable[[Declared], Any]] = {
    "deleteNode": _deleting,
    "setPredecessors taking away": _replacing(("Reprise", FS)),
    "setPredecessors the same set": _replacing(("Reprise", FS), ("Contrôle", FS)),
    "setPredecessors adding": _replacing(("Reprise", FS), ("Contrôle", FS), ("Autre", FS)),
    "setPredecessors changing a type": _replacing(("Reprise", SS), ("Contrôle", FS)),
}


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
@pytest.mark.parametrize("write", list(RACED))
def test_an_own_estimate_pruned_between_the_judgment_and_the_lock_refuses_every_write(
    api: ContractClient, project: Costed, monkeypatch: pytest.MonkeyPatch, write: str
) -> None:
    # Une écriture jugée avant le verrou relit le devis sous le verrou : élagué entre-temps, elle
    # est refusée 409 ``own_estimate_whole``, un retrait comme un ajout, rien n'est écrit. Each on
    # a risk of its own, pruned once its first judgment let the write through (#5622).
    risk = linked_then_late(api, project)
    before = written_of(project, risk)
    before_lock_pruned(monkeypatch, project, risk)
    refused_by(RACED[write](risk), WHOLE)
    assert written_of(project, risk) == before


def undone_then_late(api: ContractClient, project: Costed, who: Any) -> Declared:
    """Give a risk whose own estimate lost a task, undone while it was up to date, then late."""
    risk = designating(api, project)
    risk.own.made("Reprise")
    assert deleted(risk, risk.own.made("Autre"), who).status_code == 200
    assert undo(risk.own, who).status_code == 200
    reestimated(project)
    return risk


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
@pytest.mark.parametrize("undoing", [True, False])
def test_an_own_estimate_pruned_before_the_lock_of_an_undoing_or_a_redoing_refuses_it(
    api: ContractClient,
    project: Costed,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
    undoing: bool,
) -> None:
    # L'annulation et le rétablissement jugent le devis propre sous le verrou de sa structure, sans
    # jugement avant : élagué avant ce verrou, ils sont refusés 409 ``own_estimate_whole`` — non
    # ``own_estimate_up_to_date``, qu'ils diraient du devis lu avant —, rien n'est restauré
    # (#5622). ``snapshots`` lit ``facts_of`` par son propre nom : c'est là qu'il est remplacé.
    who = signed_in(project.stage, realm)
    risk = settled_then_late(api, project, who) if undoing else undone_then_late(api, project, who)
    before = written_of(project, risk)
    monkeypatch.setattr(snapshots, "facts_of", pruned_first(project, risk, snapshots.facts_of))
    refused_by((undo if undoing else redo)(risk.own, who), WHOLE)
    assert written_of(project, risk) == before


def pruned_first[T](project: Costed, risk: Declared, step: Callable[..., T]) -> Callable[..., T]:
    """Give ``step`` that prunes the own estimate once, before its first call: before a lock."""
    done: list[bool] = []

    def pruning(*args: Any, **kwargs: Any) -> T:
        if not done:
            done.append(True)
            pruned(project, risk)
        return step(*args, **kwargs)

    return pruning


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
@pytest.mark.parametrize("undoing", [True, False])
def test_an_undoing_or_a_redoing_on_an_own_estimate_late_is_refused_403_before_409(
    api: ContractClient, project: Costed, realm: TestRealm, undoing: bool
) -> None:
    # « le 403 vient avant le 409 » (``docs/api/DECISIONS.md``, #5624) : whoever no longer holds
    # the permission of the entry is refused 403 ``PERMISSION_MISSING``, though the own estimate
    # waits for its update; nothing is restored.
    who = signed_in(project.stage, realm)
    risk = settled_then_late(api, project, who) if undoing else undone_then_late(api, project, who)
    before = written_of(project, risk)
    turned = undo_last_change if undoing else redo_last_undo
    act = Act(who.user_id, utc_now())
    with (
        pytest.raises(ForbiddenError) as refused,
        project.stage.database.transaction() as session,
    ):
        turned(session, project.project_id, project.revision_id, Writer(act, SESSION), ())
    assert refused.value.code == "PERMISSION_MISSING"
    assert written_of(project, risk) == before


def settled_then_late(api: ContractClient, project: Costed, who: Any) -> Declared:
    """Give a risk whose own estimate loses a task, by a writer with a session, then is late."""
    risk = designating(api, project)
    risk.own.made("Reprise")
    assert deleted(risk, risk.own.made("Autre"), who).status_code == 200
    reestimated(project)
    assert state(api, project, risk.structure_id)["is_up_to_date"] is False
    return risk


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_undoing_of_a_deletion_is_refused_once_the_own_estimate_is_out_of_date(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # Une annulation n'est pas un retrait : le devis propre est jugé comme pour une saisie, la tâche
    # supprimée à jour ne revient pas sur un devis en retard (409 ``own_estimate_up_to_date``).
    manager = signed_in(project.stage, realm)
    risk = settled_then_late(api, project, manager)
    before = held(api, project, risk)
    refused_by(undo(risk.own, manager), LATE)
    assert held(api, project, risk) == before
    assert updated(api, project, risk.structure_id).status_code == 200
    assert undo(risk.own, manager).status_code == 200


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_redoing_of_a_deletion_is_refused_once_the_own_estimate_is_out_of_date(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # Idem le rétablissement d'une suppression annulée quand le devis était à jour.
    risk = designating(api, project)
    risk.own.made("Reprise")
    manager = signed_in(project.stage, realm)
    assert deleted(risk, risk.own.made("Autre"), manager).status_code == 200
    assert undo(risk.own, manager).status_code == 200
    reestimated(project)
    before = held(api, project, risk)
    refused_by(redo(risk.own, manager), LATE)
    assert held(api, project, risk) == before


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_undoing_on_an_own_estimate_pruned_names_its_recomposition(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # Élagué, l'annulation est refusée ``own_estimate_whole``, rien n'est restauré.
    who = signed_in(project.stage, realm)
    risk = settled_then_late(api, project, who)
    pruned(project, risk)
    before = held(api, project, risk)
    refused_by(undo(risk.own, who), WHOLE)
    assert held(api, project, risk) == before


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_redoing_on_an_own_estimate_pruned_names_its_recomposition(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    who = signed_in(project.stage, realm)
    risk = designating(api, project)
    risk.own.made("Reprise")
    assert deleted(risk, risk.own.made("Autre"), who).status_code == 200
    assert undo(risk.own, who).status_code == 200
    pruned(project, risk)
    before = held(api, project, risk)
    refused_by(redo(risk.own, who), WHOLE)
    assert held(api, project, risk) == before


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_an_entry_on_an_own_estimate_pruned_names_its_recomposition_first(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] la condition nommée : ``own_estimate_whole`` d'abord, un devis propre élagué n'ayant
    # pas de base, avant ``own_estimate_up_to_date``; rien n'est écrit.
    risk = late(api, project)
    pruned(project, risk)
    before = held(api, project, risk)
    refused_by(risk.own.create("Reprise"), WHOLE)
    assert held(api, project, risk) == before


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_main_structure_and_an_own_estimate_up_to_date_are_written_as_before(
    api: ContractClient, project: Costed
) -> None:
    # The refusal reads the own estimate alone: the main structure, and an own estimate up to date,
    # keep their entries.
    risk = designating(api, project)
    assert risk.own.create("Reprise").status_code == 201
    assert project.tree.create("Recette").status_code == 201
    assert state(api, project, risk.structure_id)["is_up_to_date"] is False


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_commands_of_an_own_estimate_say_what_its_entries_lack(
    api: ContractClient, project: Costed
) -> None:
    # The structure says it as its 409 does (``StructureCommand``): ``edit_planning`` and
    # ``edit_estimate`` unavailable, the condition named, and its update (``rebase``) available;
    # pruned, the recomposition comes first; updated, both are available.
    risk = late(api, project)
    commands = commands_of(state(api, project, risk.structure_id))
    assert commands["edit_planning"] == (False, [LATE])
    assert commands["edit_estimate"] == (False, [LATE])
    assert commands["rebase"] == (True, [])
    assert updated(api, project, risk.structure_id).status_code == 200
    commands = commands_of(state(api, project, risk.structure_id))
    assert commands["edit_planning"] == (True, [])
    assert commands["edit_estimate"] == (True, [])
    other = late(api, project)
    pruned(project, other)
    commands = commands_of(state(api, project, other.structure_id))
    assert commands["edit_planning"] == (False, [WHOLE, LATE])
    assert commands["edit_estimate"] == (False, [WHOLE, LATE])
    assert commands["rebase"] == (False, [WHOLE])


# --- The review ----------------------------------------------------------------------------------


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_a_review_that_leaves_the_risk_identified_waits_for_its_own_estimate(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « La confirmation du risque n'aboutit qu'une fois le devis propre mis à jour » :
    # the confirmation, with a new probability or without, is refused, nothing written — no review,
    # no counter, no provision —, then it succeeds once the own estimate is updated.
    risk = late(api, project)
    risks = risk.risks
    read = risk.read()
    before = held(api, project, risk)
    refused_by(risks.review(read), LATE)
    refused_by(risks.review(read, probability="0.5"), LATE)
    assert held(api, project, risk) == before
    assert len(risks.reviews(read)) == 1
    assert updated(api, project, risk.structure_id).status_code == 200
    again = risks.reviewed(risk.read(), probability="0.5")
    assert (again["probability"], again["state"]) == ("0.5", "identified")


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_a_risk_whose_own_estimate_is_out_of_date_is_dismissed_without_update_and_returns_with_it(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « Un risque dont le devis propre est en retard est écarté sans mise à jour ; son
    # retour à l'état identifié l'exige. » : dismissed, written; the return, refused while the own
    # estimate is out of date, then pruned (``own_estimate_whole`` first), then accepted.
    risk = late(api, project)
    risks = risk.risks
    dismissed = risks.reviewed(risk.read(), state="dismissed")
    assert dismissed["state"] == "dismissed"
    confirmed = risks.review(dismissed)
    assert confirmed.status_code == 201, confirmed.text
    again = risks.risk(dismissed)
    before = held(api, project, risk)
    refused_by(risks.review(again, state="identified"), LATE)
    assert held(api, project, risk) == before
    pruned(project, risk)
    before = held(api, project, risk)
    refused_by(risks.review(risks.risk(dismissed), state="identified"), WHOLE)
    assert held(api, project, risk) == before


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_return_to_identified_succeeds_once_the_own_estimate_is_updated(
    api: ContractClient, project: Costed
) -> None:
    risk = late(api, project)
    risks = risk.risks
    dismissed = risks.reviewed(risk.read(), state="dismissed")
    refused_by(risks.review(dismissed, state="identified"), LATE)
    assert updated(api, project, risk.structure_id).status_code == 200
    back = risks.reviewed(risks.risk(dismissed), state="identified")
    assert back["state"] == "identified"
    assert back["provision_node_id"] is not None


# --- The commands of the risk --------------------------------------------------------------------


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_a_risk_whose_own_estimate_is_out_of_date_says_it_by_its_commands(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « un risque dont le devis propre est en retard le dit par ses commandes » : the
    # review and the declaration of its occurrence unavailable, the condition named, on ``getRisk``
    # and on ``listRisks`` alike; its update, on its structure, available; the others as before.
    risk = late(api, project)
    for read in (risk.read(), risks_of(api, project)[0]):
        assert asked(read, "review") == (False, [LATE])
        assert asked(read, "declare_occurrence") == (False, [LATE])
        assert asked(read, "update") == (True, [])
        assert asked(read, "delete") == (True, [])
    own = commands_of(state(api, project, risk.structure_id))
    assert own["rebase"] == (True, [])
    assert updated(api, project, risk.structure_id).status_code == 200
    read = risk.read()
    assert asked(read, "review") == (True, [])
    assert asked(read, "declare_occurrence") == (True, [])


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_a_risk_whose_own_estimate_is_pruned_names_its_recomposition_before_its_update(
    api: ContractClient, project: Costed
) -> None:
    risk = late(api, project)
    pruned(project, risk)
    read = risk.read()
    assert asked(read, "review") == (False, [WHOLE, LATE])
    assert asked(read, "declare_occurrence") == (False, [WHOLE, LATE])


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_a_risk_dismissed_or_whose_own_estimate_is_up_to_date_names_no_such_condition(
    api: ContractClient, project: Costed
) -> None:
    # The review of a dismissed risk does not name them: confirming it dismissed requires neither.
    risk = late(api, project)
    dismissed = risk.risks.reviewed(risk.read(), state="dismissed")
    assert asked(dismissed, "review") == (True, [])
    # Declared after the main structure moved, an own estimate is born up to date.
    fresh = designating(api, project)
    assert asked(fresh.read(), "review") == (True, [])


# --- The occurrence ------------------------------------------------------------------------------


def update_own(ready: Occurring) -> Any:
    """Read the report of the update of the own estimate of the current revision, and confirm it."""
    base = f"{PROJECTS}/{ready.project.project_id}/revisions/{ready.revision['revision_id']}"
    path = f"{base}/structures/{ready.read()['structure_id']}/rebase"
    headers = ready.risks.headers
    read = ready.api.get(path, headers=headers)
    assert read.status_code == 200, read.text
    return ready.api.post(path, headers=headers, json=confirmation(read.json()))


def moved_on(ready: Occurring) -> None:
    """Write the main structure of the current revision: the own estimate is then out of date."""
    path = f"{ready.main_path()}/nodes"
    sent = {"kind": "task", "parent_id": None, "task": {"label": "Recette"}}
    made = ready.api.post(path, headers=ready.risks.headers, json=sent)
    assert made.status_code == 201, made.text


def declared_occurrence(ready: Occurring, report: dict[str, Any]) -> Any:
    """Confirm the occurrence as a report read before was, the own estimate as it stands."""
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report["main_structure_lock_version"],
        "risk_lock_version": report["risk_lock_version"],
    }
    return ready.api.post(f"{ready.path}/occurrence", headers=ready.risks.headers, json=sent)


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_report_and_the_declaration_of_an_occurrence_wait_for_the_own_estimate(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « la déclaration de sa survenance n'aboutit qu'une fois le devis propre mis à
    # jour » : report and declaration refused by 409 ``own_estimate_up_to_date``, then, the own
    # estimate pruned, ``own_estimate_whole``; the risk stays identified, nothing is written.
    ready = occurring(api, project)
    report = ready.reported()
    moved_on(ready)
    before = ready.read()
    refused_by(ready.report(), LATE)
    refused_by(declared_occurrence(ready, report), LATE)
    assert ready.read() == before
    own = Declared(ready.risks, ready.risk, on(project.tree, ready.read()["structure_id"]))
    pruned(project, own)
    before = ready.read()
    refused_by(ready.report(), WHOLE)
    refused_by(declared_occurrence(ready, report), WHOLE)
    assert ready.read() == before


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_report_of_an_occurrence_is_read_once_the_own_estimate_is_updated(
    api: ContractClient, project: Costed
) -> None:
    ready = occurring(api, project)
    moved_on(ready)
    refused_by(ready.report(), LATE)
    assert update_own(ready).status_code == 200
    assert ready.report().status_code == 200


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-3090")
def test_the_commands_of_a_risk_name_the_own_estimate_last_and_for_an_identified_risk_alone() -> (
    None
):
    # The rule of the commands, which the 409 of the review and of the occurrence shares: after the
    # conditions of the risk, whole before up to date; without a current revision, neither: every
    # command names that revision first, before the conditions of the risk (#7609).
    lacking = (WHOLE, LATE)
    identified = RiskStanding(
        "identified",
        cited=False,
        terminal=False,
        current=True,
        kind=PROJECT_MANAGER,
        own_estimate_missing=lacking,
    )
    assert risk_conditions("review", identified) == lacking
    assert risk_conditions("declare_occurrence", identified) == lacking
    assert risk_conditions("update", identified) == ()
    waiting = replace(identified, current=False)
    assert risk_conditions("review", waiting) == (CURRENT,)
    assert risk_conditions("declare_occurrence", waiting) == (CURRENT,)
    occurred = replace(waiting, state="occurred", cited=True)
    assert risk_conditions("update", occurred) == (CURRENT, "risk_not_occurred")
    assert risk_conditions("update_provision", occurred) == (CURRENT, "risk_identified")
    assert risk_conditions("delete", occurred) == (CURRENT, "risk_not_occurred", "risk_not_cited")
    participant = replace(waiting, kind="contributor")
    assert risk_conditions("declare_occurrence", participant) == ("is_project_manager", CURRENT)
    dismissed = RiskStanding(
        "dismissed",
        cited=False,
        terminal=False,
        current=True,
        kind=PROJECT_MANAGER,
        own_estimate_missing=lacking,
    )
    assert risk_conditions("review", dismissed) == ()
    assert risk_conditions("declare_occurrence", dismissed) == ("risk_identified",)
