# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An own estimate pruned against its base, recomposed, then updated as if it had stayed whole.

The merge of an amendment leaves every own estimate out of date, and the revision it marks prunes
each against its base, which it keeps (US-4890/L1). Opened in the next revision, it is recomposed
from that base (``recomposeCostStructure``), out of date still, then updated against it
(``getStructureRebaseReport``, ``rebaseCostStructure``): the report presents what it would have
presented had it stayed whole — the same differences, the same values kept, the same refusals —,
and what it designates is unchanged, lineage by lineage and value by value (EP-45, "Le modèle des
branches", "La recomposition"; US-4890/L2). Before a marking or the merge of an amendment, the risks
recompose and update it as they do one pruned against a marked revision (``core/risks/marking``).

"Stayed whole" is the rule of EP-30 that US-4890 lifts — out of date at the marking, an own estimate
is not pruned —: a twin of the own estimate, the same designations on a risk of the same
probability, is kept whole at the marking of the merge by leaving it out of the own estimates the
pruning reads, and its report, read in the next revision, is the one the recomposed own estimate
must give.

On the project costed at 1 000 (``risks_support.costed``) given a line of labour of 100 hours under
``Étude``, whose own estimate carries the line to 130 hours; the amendment merged re-estimates it
to 110 hours. Every answer is checked against the contract (``ContractClient``).
"""

import json
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from amendments_support import on, opened_amendment
from estimate_support import Costing, Lines, costing
from history_support import link
from merges_support import AT_ONCE, client, copy_of, main_of, merged, revision_of, task_of
from nodes_support import Tree
from own_estimates_support import held_lines, held_tasks
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from rebases_support import confirmation
from risks_support import MAKING, STUDY, Costed, Risks, costed, recomposed
from test_own_estimates_whole import ADDED, HOURS, WIRING, designated, labelled

from waterfall.core.revisions.interface import (
    branch_base,
    own_estimate_state,
    own_estimate_states,
)
from waterfall.worker.marking import mark as mark_task
from waterfall.worker.merge import merge
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session
    from support import ContractClient

    from waterfall.core.revisions.interface import OwnEstimateState
    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-4890")

# The hours the own estimate designates, and those the amendment merged re-estimates the line to.
DESIGNATED, REESTIMATED = "130", "110"
RECEIVED = "Recette"
LINK_CYCLE = "LINK_CYCLE"
OUT_OF_DATE = "OWN_ESTIMATES_OUT_OF_DATE"
# What the pruning at the marking reads the own estimates of the revision by.
PRUNING_READS = "waterfall.core.revisions.interface.pruning.own_estimate_states"


@pytest.fixture
def api(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
) -> ContractClient:
    """Give a client of the application that deposits its tasks in the queue of the test."""
    return client(contract, database, keycloak, realm_settings, queue)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the merges and the markings."""
    queue.prepare()
    tasks = {"structure_merge": merge, "revision_mark": mark_task}
    return Worker(database, queue, tasks, "worker", AT_ONCE)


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


# --- What the tests read and write ---------------------------------------------------------------


def _state(project: Costed, structure_id: object) -> OwnEstimateState:
    """Read the state of an own estimate through the interface of the revisions."""
    with project.stage.database.transaction() as session:
        return own_estimate_state(session, project.project_id, UUID(str(structure_id)))


def _base(project: Costed, structure_id: object) -> UUID | None:
    """Read the base a branch names."""
    with project.stage.database.transaction() as session:
        return branch_base(session, project.project_id, UUID(str(structure_id)))


def _rebase_path(project: Costed, revision_id: object, structure_id: object) -> str:
    """Give the path of the update of a structure of a revision."""
    revision = f"{PROJECTS}/{project.project_id}/revisions/{revision_id}"
    return f"{revision}/structures/{structure_id}/rebase"


def _report(api: ContractClient, project: Costed, revision_id: object, own: object) -> Any:
    """Read the report of the update of a structure of a revision, which must be given."""
    path = _rebase_path(project, revision_id, own)
    answer = api.get(path, headers=project.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _confirmed(api: ContractClient, project: Costed, revision_id: object, own: object) -> Any:
    """Read the report of an update and confirm it with its counters; give the answer."""
    sent = confirmation(_report(api, project, revision_id, own))
    path = _rebase_path(project, revision_id, own)
    return api.post(path, headers=project.stage.manager.headers, json=sent)


def _without_nodes(held: Any) -> Any:
    """Give ``held`` with every ``node_id`` key removed, at any depth."""
    if isinstance(held, dict):
        mapping = cast("dict[str, Any]", held)
        return {key: _without_nodes(each) for key, each in mapping.items() if key != "node_id"}
    if isinstance(held, list):
        return [_without_nodes(each) for each in cast("list[Any]", held)]
    return held


def _own_tree(api: ContractClient, project: Costed, opened: dict[str, Any], own: object) -> Tree:
    """Give the tree of the structure ``own`` of the revision ``opened``."""
    return on(Tree(api, project.stage, opened), str(own))


def _main_held(api: ContractClient, project: Costed, opened: dict[str, Any]) -> list[Any]:
    """Read the main structure of the revision ``opened``: its nodes, and the lines they carry."""
    main = _own_tree(api, project, opened, main_of(project, opened["revision_id"]))
    return sorted(
        (
            each["lineage_id"],
            json.dumps(each["task"], sort_keys=True),
            json.dumps(each["estimate_line"], sort_keys=True),
        )
        for each in main.items()
    )


def _said(report: dict[str, Any]) -> dict[str, Any]:
    """Give what a report presents, its counters left out, which are those of its structures.

    The differences in an order of their own, without the lineage of a node the own estimate adds,
    which two own estimates that add the same task give each its own: named by its label.
    """
    added = {
        each["lineage_id"]
        for each in report["differences"]
        if each["change"] == "added" and each["target"] != "link"
    }
    differences = [
        {**each, "lineage_id": None} if each["lineage_id"] in added else each
        for each in report["differences"]
    ]
    # A refusal names the nodes of its own estimate: by their label.
    refusals = _without_nodes(report["refusals"])
    return {
        "differences": sorted(differences, key=lambda each: json.dumps(each, sort_keys=True)),
        "refusals": sorted(refusals, key=lambda each: json.dumps(each, sort_keys=True)),
        "severity": report["severity"],
        "provision_amount": report["provision_amount"],
    }


def _hours(kept: dict[str, Any]) -> tuple[str, str]:
    """Give the hours a difference ``kept`` presents: the own estimate's, then the project's."""
    values = kept["values"]
    return values["branch"]["estimate_line"]["hours"], values["project"]["estimate_line"]["hours"]


def _designations(tree: Tree) -> dict[str, tuple[str, Any]]:
    """Read what an own estimate designates: by lineage, its mark and its own values.

    The label of a task, the label and the hours of a line; the nodes unchanged left out.
    """
    held: dict[str, tuple[str, Any]] = {}
    for each in tree.items():
        if each["difference"] == "unchanged":
            continue
        line = each["estimate_line"]
        value = (each["task"]["label"],) if line is None else (line["label"], line["hours"])
        held[each["lineage_id"]] = (each["difference"], value)
    return held


def _merge_reestimating(api: ContractClient, project: Costed, worker: Worker) -> str:
    """Open an amendment that re-estimates the line to 110 hours and adds a task; merge it.

    The own estimates are up to date before the merge, which writes the main structure and marks
    the revision: out of date, each is pruned against its base, the project of before the amendment.
    Give the amendment.
    """
    amendment = opened_amendment(api, project)
    tree = on(project.tree, amendment)
    Lines(tree).changed(labelled(tree.items())[WIRING], hours=REESTIMATED)
    tree.made(RECEIVED)
    task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task
    return amendment


def _left_whole(monkeypatch: pytest.MonkeyPatch, *structures: str) -> None:
    """Keep own estimates whole at the next marking: the rule of EP-30, before US-4890.

    The pruning (``core/revisions``, ``prune_own_estimates``) no longer reads them among the own
    estimates of the revision being marked.
    """
    left = {UUID(each) for each in structures}

    def read(session: Session, project_id: UUID, revision_id: UUID) -> tuple[OwnEstimateState, ...]:
        return tuple(
            each
            for each in own_estimate_states(session, project_id, revision_id)
            if each.structure_id not in left
        )

    monkeypatch.setattr(PRUNING_READS, read)


def _looping(project: Costed, own: Tree) -> None:
    """Make an own estimate carry the line to 130 hours and link Réalisation after Étude."""
    Lines(own).changed(labelled(own.items())[WIRING], hours=DESIGNATED)
    read = labelled(own.items())
    answer = link(own, read[MAKING], project.stage.manager, read[STUDY])
    assert answer.status_code == 200, answer.text


def _merge_looping(api: ContractClient, project: Costed, worker: Worker) -> None:
    """Merge an amendment that re-estimates the line to 110 hours and links Étude after Réalisation.

    Once merged, an own estimate that links Réalisation after Étude cannot be updated: its update
    would leave a loop of links, a reason that refuses it.
    """
    amendment = opened_amendment(api, project)
    tree = on(project.tree, amendment)
    Lines(tree).changed(labelled(tree.items())[WIRING], hours=REESTIMATED)
    read = labelled(tree.items())
    answer = link(tree, read[STUDY], project.stage.manager, read[MAKING])
    assert answer.status_code == 200, answer.text
    task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task


# --- The report, as had it stayed whole ----------------------------------------------------------


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.parametrize("scene", ["kept", "refused"])
def test_recomposed_then_updated_an_own_estimate_presents_the_report_it_would_have_whole(
    api: ContractClient,
    project: Costed,
    worker: Worker,
    monkeypatch: pytest.MonkeyPatch,
    scene: str,
) -> None:
    # « Une valeur changée à la fois dans le différentiel et dans la structure principale garde,
    # après la mise à jour, celle du différentiel, et le compte rendu la nomme. » ; « Une mise à
    # jour qui laisserait une boucle de liaisons dans le différentiel est refusée et nomme le
    # motif. »
    # [US-4890] Ouvert, il est recomposé, puis mis à jour ; le compte rendu de sa mise à jour
    # présente ce qu'il aurait présenté resté entier — les mêmes différences, les mêmes valeurs
    # gardées, les mêmes refus. Two twins, the same designations on two risks of the same
    # probability: one pruned against its base at the marking of the merge, the other kept whole.
    risks = Risks(api, project)
    pruned, whole = risks.declared("0.5", "Élagué"), risks.declared("0.5", "Resté entier")
    designate = designated if scene == "kept" else _looping
    for each in (pruned, whole):
        designate(project, on(project.tree, each["structure_id"]))
    _left_whole(monkeypatch, whole["structure_id"])
    if scene == "kept":
        _merge_reestimating(api, project, worker)
    else:
        _merge_looping(api, project, worker)
    assert _state(project, pruned["structure_id"]).pruned
    assert _state(project, whole["structure_id"]).whole
    opened = risks.revision()
    revision_id = opened["revision_id"]
    own = copy_of(project, pruned["structure_id"], revision_id)
    twin = copy_of(project, whole["structure_id"], revision_id)
    assert (_state(project, own).pruned, _state(project, twin).whole) == (True, True)
    # The two name the one copy of the base they kept, the project of before the amendment.
    assert _base(project, own) == _base(project, twin)
    answered = recomposed(api, project, (revision_id, own))
    assert (answered["is_pruned"], answered["is_up_to_date"]) == (False, False)
    recomposed_report = _report(api, project, revision_id, own)
    whole_report = _report(api, project, revision_id, twin)
    assert _said(recomposed_report) == _said(whole_report)
    kept = [each for each in recomposed_report["differences"] if each["change"] == "kept"]
    assert [(each["label"], _hours(each)) for each in kept] == [(WIRING, (DESIGNATED, REESTIMATED))]
    if scene == "kept":
        assert recomposed_report["refusals"] == []
        # The lineage of a node the own estimate adds is its own: the designations are compared
        # without it.
        held = [
            sorted(_designations(_own_tree(api, project, opened, each)).values(), key=repr)
            for each in (own, twin)
        ]
        assert held[0] == held[1]
    else:
        # Refused, and naming the motive: a loop of links, as in the refused example.
        assert [each["code"] for each in recomposed_report["refusals"]] == [LINK_CYCLE]
        assert [each["code"] for each in whole_report["refusals"]] == [LINK_CYCLE]
        refused = _confirmed(api, project, revision_id, own)
        twin_refused = _confirmed(api, project, revision_id, twin)
        assert refused.status_code == twin_refused.status_code == 422, refused.text
        assert refused.json()["code"] == twin_refused.json()["code"]


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_line_at_130_hours_keeps_130_through_the_copy_the_recomposition_and_the_update(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Une ligne que le devis propre porte à 130 heures et que le projet a réestimée à 110 garde
    # 130 après la mise à jour, et le compte rendu la nomme. » ; « Après la mise à jour, le
    # différentiel n'est plus à actualiser, et ce qu'il désignait est inchangé. » [US-4890] The
    # project re-estimates it to 110 by the merge of an amendment: the line keeps 130 after the
    # copy, the recomposition and the update, which names it; what the own estimate designates is
    # unchanged, lineage by lineage and value by value, and it is up to date.
    risks = Risks(api, project)
    risk = risks.declared("0.5")
    designated(project, on(project.tree, risk["structure_id"]))
    before = _designations(on(project.tree, risk["structure_id"]))
    assert {mark for mark, _ in before.values()} == {"added", "modified", "removed"}
    _merge_reestimating(api, project, worker)
    state = _state(project, risk["structure_id"])
    assert (state.pruned, state.pruned_revision_id, state.up_to_date) == (True, None, False)
    opened = risks.revision()
    revision_id = opened["revision_id"]
    own = copy_of(project, risk["structure_id"], revision_id)
    assert held_lines(project, own).keys() == {WIRING}
    recomposed(api, project, (revision_id, own))
    report = _report(api, project, revision_id, own)
    named = {each["label"]: each for each in report["differences"] if each["change"] == "kept"}
    assert "hours" in named[WIRING]["fields"]
    assert _hours(named[WIRING]) == (DESIGNATED, REESTIMATED)
    assert report["refusals"] == []
    answer = _confirmed(api, project, revision_id, own)
    assert answer.status_code == 200, answer.text
    assert _state(project, own).up_to_date
    tree = on(Tree(api, project.stage, opened), str(own))
    after = _designations(tree)
    assert after == before
    read = labelled(tree.items())
    assert read[WIRING]["estimate_line"]["hours"] == DESIGNATED
    assert read[RECEIVED]["difference"] == "unchanged"
    assert {ADDED, RECEIVED} <= held_tasks(project, own)


# --- Before a marking, before the merge of an amendment ------------------------------------------


@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_marking_recomposes_and_updates_an_own_estimate_pruned_against_its_base(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Au marquage d'une révision, le devis propre à actualiser d'un risque identifié est mis à
    # jour sans confirmation quand sa mise à jour ne signale rien » : [US-4890] pruned against its
    # base and never opened, it is recomposed from that base, updated, then pruned against the
    # revision marked, up to date — what it designates kept, the task the amendment added not
    # designated.
    risks = Risks(api, project)
    risk = risks.declared("0.5")
    on(project.tree, risk["structure_id"]).made(ADDED)
    amendment = opened_amendment(api, project)
    on(project.tree, amendment).made(RECEIVED)
    task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task
    opened = risks.revision()
    revision_id = opened["revision_id"]
    own = copy_of(project, risk["structure_id"], revision_id)
    assert _state(project, own).pruned_revision_id is None
    read = revision_of(api, project, revision_id)
    path = f"{PROJECTS}/{project.project_id}/revisions/{revision_id}/mark"
    sent = {"version_name": "v-suivante", "lock_version": read["lock_version"]}
    answer = api.post(path, headers=project.stage.manager.headers, json=sent)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    marking = task_of(api, project, answer)
    assert marking["status"] == "succeeded", marking
    state = _state(project, own)
    assert (state.pruned, state.pruned_revision_id, state.up_to_date) == (
        True,
        UUID(revision_id),
        True,
    )
    assert _base(project, own) is None
    assert held_tasks(project, own) == {ADDED}


@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_merge_names_a_risk_pruned_against_its_base_whose_update_keeps_a_value(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « lorsqu'elle garde une valeur ou qu'elle est refusée, le marquage n'aboutit pas et nomme le
    # risque » ; « La contractualisation d'un avenant met à jour de même les devis propres en
    # retard » : [US-4890] pruned against its base, the own estimate is recomposed and its update
    # keeps 130 against 110: the merge of the second amendment fails naming the risk, nothing
    # written — the own estimate pruned against its base still.
    risks = Risks(api, project)
    risk = risks.declared("0.5")
    designated(project, on(project.tree, risk["structure_id"]))
    second = opened_amendment(api, project, "Avenant 2")
    on(project.tree, second).made("Option")
    _merge_reestimating(api, project, worker)
    opened = risks.revision()
    revision_id = opened["revision_id"]
    own = copy_of(project, risk["structure_id"], revision_id)
    taken = copy_of(project, second, revision_id)
    brought = _confirmed(api, project, revision_id, taken)
    assert brought.status_code == 200, brought.text
    main_before = _main_held(api, project, opened)
    task = merged(api, project, worker, taken, revision_id, name="v3.0")
    assert task["status"] == "failed", task
    assert (task["problem"]["code"], task["problem"]["status"]) == (OUT_OF_DATE, 409)
    assert task["problem"]["params"] == {
        "risks": [{"risk_id": risk["risk_id"], "label": risk["label"]}]
    }
    # Nothing written: the main structure is as it was, as the own estimate is.
    assert _main_held(api, project, opened) == main_before
    state = _state(project, own)
    assert (state.pruned, state.pruned_revision_id, state.up_to_date) == (True, None, False)
    assert _base(project, own) is not None
