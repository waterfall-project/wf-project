# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The own estimate of a risk pruned against its base at the marking, its reading, its copy.

The marking prunes every own estimate whole (EP-45, "Le modèle des branches"; US-4890/L1): up to
date, against the revision marked, as EP-30 did; out of date — after the merge of an amendment,
which writes the main structure and marks in the same operation, every one is —, against its base,
which it keeps and names. Its grid presents what it designated against that base, in the revision
marked and in the next, which takes it up pruned, naming the copy of its base, taken once for every
branch that names it; an amendment not merged is taken up whole, with its base. Its severity and its
provision are those of its last update, unchanged by the copy (WF-RIS-0070).

On the project costed at 1 000 (``risks_support.costed``) given a line of labour of 100 hours under
``Étude``: one risk whose own estimate adds ``Renfort``, carries the line to 130 hours and abandons
``Réalisation``, another whose own estimate designates nothing; an amendment merged that adds
``Recette``, another left open that adds ``Option``. Every answer is checked against the contract
(``ContractClient``).
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import on, opened_amendment
from estimate_support import Costing, Lines, costing
from merges_support import AT_ONCE, client, merged
from nodes_support import Tree
from own_estimates_support import held_lines, held_tasks
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risks_support import MAKING, STUDY, Costed, Risks, costed
from sqlalchemy import select
from test_own_estimates_whole import ADDED, HOURS, WIRING, designated, labelled

from waterfall.core.revisions.interface import branch_base, own_estimate_state
from waterfall.core.revisions.tables import CostStructure
from waterfall.worker.merge import merge
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.core.revisions.interface import OwnEstimateState
    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-4890")

# What the own estimate that designates presents, pruned against its base: what it designates,
# ``Étude`` its ancestor unchanged, ``Réalisation`` abandoned with its line — nothing else.
PRESENTED = {
    STUDY: "unchanged",
    WIRING: "modified",
    ADDED: "added",
    MAKING: "removed",
    "Fabrication": "removed",
}
RECEIVED, OPTION = "Recette", "Option"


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
    """Give a worker on the queue of the test that runs the merges."""
    queue.prepare()
    return Worker(database, queue, {"structure_merge": merge}, "worker", AT_ONCE)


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
    """Read the base a branch names."""
    with project.stage.database.transaction() as session:
        return branch_base(session, project.project_id, UUID(str(structure_id)))


def _bases(project: Costed, revision_id: object) -> set[UUID]:
    """Read the bases a revision holds."""
    with project.stage.database.transaction() as session:
        return set(
            session.scalars(
                select(CostStructure.id).where(
                    CostStructure.revision_id == UUID(str(revision_id)),
                    CostStructure.kind == "base",
                )
            )
        )


def _copies(project: Costed, revision_id: object, *structures: object) -> list[str]:
    """Give the copy of each structure in a revision, by its lineage."""
    with project.stage.database.transaction() as session:
        rows = session.execute(
            select(CostStructure.id, CostStructure.lineage_id).where(
                CostStructure.revision_id == UUID(str(revision_id))
            )
        ).all()
        lineages = dict(
            session.execute(
                select(CostStructure.id, CostStructure.lineage_id).where(
                    CostStructure.id.in_([UUID(str(each)) for each in structures])
                )
            ).all()
        )
    copied = {lineage: str(each) for each, lineage in rows}
    return [copied[lineages[UUID(str(each))]] for each in structures]


def _marks(own: Tree) -> dict[str, str]:
    """Read the mark of each node a structure presents, by its label."""
    return {label: each["difference"] for label, each in labelled(own.items()).items()}


def _figures(risks: Risks, risk: dict[str, Any], revision_id: object) -> tuple[str, str]:
    """Read the severity and the provision of a risk in a revision."""
    read = risks.risk(risk, revision_id)
    return read["severity"], read["provision_amount"]


def _listed(api: ContractClient, project: Costed, revision_id: object) -> dict[str, Any]:
    """List the structures of a revision, by identifier."""
    path = f"{PROJECTS}/{project.project_id}/revisions/{revision_id}/structures"
    answer = api.get(path, headers=project.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return {each["structure_id"]: each for each in answer.json()}


@pytest.mark.requirement("WF-REV-0100-A")
@pytest.mark.requirement("WF-RIS-0030-A")
def test_after_the_merge_of_an_amendment_no_own_estimate_is_taken_up_whole(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « une révision créée à partir d'une révision marquée en reprend toutes les structures,
    # différentielles et propres des risques comprises » : chaque devis propre est repris, réduit à
    # ce qu'il désigne ; chaque avenant non fusionné est repris entier, avec sa base. The merge
    # leaves the two own estimates out of date: the marking prunes them against the base of the
    # project before the amendment, which the amendment left open shares; the revision opened
    # takes that base up once, for the three (``copy_structures`` copies every base a branch names,
    # that of an own estimate pruned against its base alone too).
    risks = Risks(api, project)
    first, second = risks.declared("0.5", "Premier"), risks.declared("0.2", "Second")
    designated(project, on(project.tree, first["structure_id"]))
    figures = [_figures(risks, each, project.revision_id) for each in (first, second)]
    merged_away, left_open = opened_amendment(api, project), opened_amendment(api, project, "B")
    on(project.tree, merged_away).made(RECEIVED)
    on(project.tree, left_open).made(OPTION)
    task = merged(api, project, worker, merged_away)
    assert task["status"] == "succeeded", task
    owns = (first["structure_id"], second["structure_id"])
    [base] = _bases(project, project.revision_id)
    for own in owns:
        state = _state(project, own)
        assert (state.pruned, state.pruned_revision_id, state.up_to_date) == (True, None, False)
        assert _base(project, own) == base
    assert _base(project, left_open) == base
    assert held_tasks(project, UUID(owns[0])) == {STUDY, ADDED}
    assert set(held_lines(project, UUID(owns[0]))) == {WIRING}
    assert held_tasks(project, UUID(owns[1])) == set()
    # The base is the project before the amendment.
    assert RECEIVED not in held_tasks(project, base)
    opened = risks.revision()
    revision_id = opened["revision_id"]
    copies = _copies(project, revision_id, *owns, left_open)
    [copied_base] = _bases(project, revision_id)
    listed = _listed(api, project, revision_id)
    for own in copies[:2]:
        assert (listed[own]["is_pruned"], listed[own]["is_up_to_date"]) == (True, False)
        assert _state(project, own).pruned_revision_id is None
        assert _base(project, own) == copied_base
    assert held_tasks(project, UUID(copies[0])) == {STUDY, ADDED}
    assert held_tasks(project, UUID(copies[1])) == set()
    # The amendment left open: whole, with its base, shared; what it presents unchanged.
    assert _base(project, copies[2]) == copied_base
    assert {STUDY, MAKING, OPTION} <= held_tasks(project, UUID(copies[2]))
    amendment = _marks(on(Tree(api, project.stage, opened), copies[2]))
    assert amendment[OPTION] == "added"
    assert {mark for label, mark in amendment.items() if label != OPTION} == {"unchanged"}
    # [US-4890] Its severity and its provision are those of its last entry, unchanged by the copy.
    assert [_figures(risks, each, revision_id) for each in (first, second)] == figures


@pytest.mark.requirement("WF-RIS-0030-A")
@pytest.mark.story("US-4920")
def test_the_grid_of_an_own_estimate_pruned_against_its_base_presents_what_it_designated(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « dans une révision marquée, sa grille présente ce qu'il désignait — les tâches et les lignes
    # ajoutées, modifiées avec la valeur du projet en regard, abandonnées, sous leurs tâches
    # parentes — et non le projet entier » : in the revision the merge marked, against the base it
    # kept, the project of before the amendment in regard; then in the revision opened, against
    # the copy of that base. [US-4890] The revision the merge marks freezes the severity of the
    # project before the amendment (WF-RIS-0070).
    risks = Risks(api, project)
    risk = risks.declared("0.5")
    own_id = risk["structure_id"]
    designated(project, on(project.tree, own_id))
    before = _figures(risks, risk, project.revision_id)
    amendment = opened_amendment(api, project)
    on(project.tree, amendment).made(RECEIVED)
    task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task
    assert _figures(risks, risk, project.revision_id) == before
    own = on(project.tree, own_id)
    assert _marks(own) == PRESENTED
    read = labelled(own.items())
    assert read[WIRING]["estimate_line"]["hours"] == "130"
    # [US-4920] The value of its base in regard, ``other`` naming the hours; no other node a base.
    assert read[WIRING]["base"]["estimate_line"]["hours"] == HOURS
    assert "other" in read[WIRING]["changes"]
    assert [label for label, each in read.items() if each["base"] is not None] == [WIRING]
    assert read[WIRING]["parent_id"] == read[STUDY]["node_id"]
    assert read[MAKING]["editable_fields"] == []
    assert [each["row_number"] for each in own.items()] == list(range(1, len(PRESENTED) + 1))
    kept = labelled(own.items("?difference=added,modified,removed"))
    assert {label: each["difference"] for label, each in kept.items()} == PRESENTED
    opened = risks.revision()
    [copy] = _copies(project, opened["revision_id"], own_id)
    copied = on(Tree(api, project.stage, opened), copy)
    assert _marks(copied) == PRESENTED
    wiring = labelled(copied.items())[WIRING]
    assert (wiring["estimate_line"]["hours"], wiring["base"]["estimate_line"]["hours"]) == (
        "130",
        HOURS,
    )


@pytest.mark.requirement("WF-REV-0100-A")
def test_a_single_own_estimate_pruned_without_an_open_amendment_takes_its_base_up_once(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « une révision créée à partir d'une révision marquée en reprend toutes les structures,
    # différentielles et propres des risques comprises » : chaque devis propre est repris, réduit à
    # ce qu'il désigne. [#6827] A single own estimate is out of date at the marking, and no
    # amendment is left open: the marking prunes it against its base all the same, and the
    # revision opened takes that base up once, for it alone, with no own estimate whole.
    risks = Risks(api, project)
    risk = risks.declared("0.5")
    own_id = risk["structure_id"]
    designated(project, on(project.tree, own_id))
    amendment = opened_amendment(api, project)
    on(project.tree, amendment).made(RECEIVED)
    task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task
    state = _state(project, own_id)
    assert (state.pruned, state.pruned_revision_id, state.up_to_date) == (True, None, False)
    [base] = _bases(project, project.revision_id)
    assert _base(project, own_id) == base
    opened = risks.revision()
    revision_id = opened["revision_id"]
    [copy] = _copies(project, revision_id, own_id)
    [copied_base] = _bases(project, revision_id)
    assert _base(project, copy) == copied_base
    assert copied_base != base
    # No own estimate whole: the only one the revision holds is pruned, out of date as before.
    listed = _listed(api, project, revision_id)
    assert (listed[copy]["is_pruned"], listed[copy]["is_up_to_date"]) == (True, False)
    assert held_tasks(project, UUID(copy)) == {STUDY, ADDED}
    assert set(held_lines(project, UUID(copy))) == {WIRING}
    assert RECEIVED not in held_tasks(project, copied_base)


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.story("US-4920")
def test_an_own_estimate_pruned_against_its_base_is_written_by_no_write_that_answers_marks(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # [US-4920] The own estimate pruned against its base is read with the base it kept, but no
    # write answers ``NodesWritten`` for it, so none gives marks back: a line entered is refused
    # (409 ``own_estimate_whole``) before it is recomposed, and the read that follows is unchanged.
    risks = Risks(api, project)
    own_id = risks.declared("0.5")["structure_id"]
    designated(project, on(project.tree, own_id))
    amendment = opened_amendment(api, project)
    on(project.tree, amendment).made(RECEIVED)
    task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task
    opened = risks.revision()
    [copy] = _copies(project, opened["revision_id"], own_id)
    own = on(Tree(api, project.stage, opened), copy)
    before = labelled(own.items())
    answer = Lines(own).change(before[WIRING], label="Câblage des baies")
    assert answer.status_code == 409, answer.text
    assert answer.json()["params"] == {"missing_condition": "own_estimate_whole"}
    after = labelled(own.items())
    assert after[WIRING]["base"]["estimate_line"]["hours"] == HOURS
    assert after == before
