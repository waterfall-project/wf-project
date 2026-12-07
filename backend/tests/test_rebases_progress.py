# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The update of a differential carries the state of the tasks the project entered (#5758).

The state of a task — its progress, the day it started, the day it completed — is the project's:
a differential never designates it. The update copies the main structure into the base of the
differential, states included; it gives the differential the same states, so that a task the
project started since reads started there, and unchanged — for an amendment as for the own
estimate of a risk, the same update (US-3150/L1b). Every answer is checked against the contract
(``ContractClient``).
"""

from datetime import date
from typing import TYPE_CHECKING, Any

import pytest
from amendments_support import OutOfDate, node_labelled, on, opened_amendment
from estimate_support import Costing, costing
from indicators_support import zeroed
from projects_support import Scene, put_in_state
from projects_support import scene as make_scene
from rebases_support import designations, rebased, state_of
from risk_own_estimate_support import adding
from risk_own_estimate_support import rebased as risk_rebased
from risks_support import STUDY, Costed, costed

if TYPE_CHECKING:
    from nodes_support import Tree
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

STARTED_ON = "2026-06-03"
COMPLETED_ON = "2026-06-20"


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
    """Give the project costed at 1 000 in its current revision, in progress: its tasks start."""
    made = costed(api, stage, costs)
    put_in_state(stage.owner, str(made.project_id), "in_progress")
    return made


def started(project: Costed) -> None:
    """Start the study in the main structure, as its manager does on its card."""
    tree = project.tree
    node = node_labelled(tree, STUDY)
    sent = {"progress": "started", "occurred_on": STARTED_ON, "lock_version": node["lock_version"]}
    answer = tree.api.put(
        f"{tree.path}/nodes/{node['node_id']}/progress",
        headers=project.stage.manager.headers,
        json=sent,
    )
    assert answer.status_code == 200, answer.text


def study(tree: Tree) -> tuple[str, Any, Any]:
    """Read the study in a structure: its mark, its progress and the day it started."""
    task = node_labelled(tree, STUDY)
    return task["difference"], task["task"]["progress"], task["task"]["started_on"]


@pytest.mark.requirement("WF-REV-0110-A")
def test_an_amendment_updated_reads_started_and_unchanged_a_task_the_project_started(
    api: ContractClient, project: Costed
) -> None:
    # « La mise à jour d'un différentiel y reporte ce que la structure principale a reçu depuis sa
    # base — saisies … —, sans rien changer de ce qu'il désigne »: the study, started in the main
    # structure since the amendment was opened, reads started in it once updated, as in its base,
    # and unchanged: the amendment designates nothing.
    structure_id = opened_amendment(api, project)
    amendment = on(project.tree, structure_id)
    started(project)
    assert state_of(api, project, structure_id)["is_up_to_date"] is False
    answer = rebased(api, OutOfDate(project, structure_id, amendment))
    assert answer.status_code == 200, answer.text
    assert study(amendment) == ("unchanged", "started", STARTED_ON)
    assert designations(amendment) == {}


@pytest.mark.requirement("WF-REV-0110-A")
@pytest.mark.story("US-3150")
def test_a_task_the_project_lengthens_and_completes_is_written_once_by_the_update(
    api: ContractClient, project: Costed
) -> None:
    # The columns the main structure changes and the state it gives overlap on one task
    # (``plan.carried`` and ``plan.progressed``): the update carries its dates and its state, and
    # writes the task once — its lock version is revised once.
    structure_id = opened_amendment(api, project)
    amendment = on(project.tree, structure_id)
    main = project.tree
    main.changed(node_labelled(main, STUDY), duration={"value": "20", "unit": "d"})
    started(project)
    zeroed(main, node_labelled(main, "Plans"), date.fromisoformat(COMPLETED_ON))
    done = node_labelled(main, STUDY)["task"]
    assert (done["progress"], done["started_on"], done["completed_on"]) == (
        "completed",
        STARTED_ON,
        COMPLETED_ON,
    )
    before = node_labelled(amendment, STUDY)
    answer = rebased(api, OutOfDate(project, structure_id, amendment))
    assert answer.status_code == 200, answer.text
    mine, theirs = node_labelled(amendment, STUDY), node_labelled(main, STUDY)
    assert mine["difference"] == "unchanged"
    assert (mine["task"]["progress"], mine["task"]["started_on"]) == ("completed", STARTED_ON)
    assert mine["task"]["completed_on"] == COMPLETED_ON
    assert mine["task"]["duration"] == theirs["task"]["duration"] != before["task"]["duration"]
    assert (mine["task"]["start"], mine["task"]["finish"]) == (
        theirs["task"]["start"],
        theirs["task"]["finish"],
    )
    assert mine["lock_version"] == before["lock_version"] + 1


@pytest.mark.requirement("WF-RIS-0070-A")
def test_an_own_estimate_updated_reads_started_and_unchanged_a_task_the_project_started(
    api: ContractClient, project: Costed
) -> None:
    # « Ce qu'elle ne peut rattacher est gardé au devis propre … par les règles de la mise à jour
    # d'un différentiel (WF-REV-0110) »: the own estimate that adds a task and its line reads the
    # study the project started since started, unchanged, once updated; it designates its addition
    # alone, as before.
    risk = adding(api, project)
    before = designations(risk.own)
    started(project)
    assert state_of(api, project, risk.structure_id)["is_up_to_date"] is False
    answer = risk_rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    assert study(risk.own) == ("unchanged", "started", STARTED_ON)
    assert designations(risk.own) == before
    assert {mark for mark, _ in before.values()} == {"added"}
