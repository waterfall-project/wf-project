# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The marking and the merge of an amendment before the own estimates (WF-RIS-0070; US-3090/L3).

A marked revision no longer changes, and its reserve is frozen when it becomes the reference: before
any other write, the task of ``markRevision`` and that of ``mergeCostStructure`` bring up to date
the own estimate of each risk identified — recomposed if it is pruned and out of date, then updated
without a confirmation when its update signals nothing —, and fail, ``OWN_ESTIMATES_OUT_OF_DATE``,
naming the risks whose update keeps a value or is refused, nothing written. The whole own estimate
of a dismissed risk is updated as a matter of course; that of an occurred risk does not count; one
pruned and up to date is not touched. The merge writes no own estimate: the revision it marks prunes
them, out of date, against their base, which they keep (US-4890).

On the project costed at 1 000 (``risks_support.costed``): ``Étude`` with its line ``Plans`` of 600,
``Réalisation`` with ``Fabrication`` of 400. Every answer is checked against the contract
(``ContractClient``), the task failed among them (``BackgroundTaskRef.problem``).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import node_labelled, on, opened_amendment
from estimate_support import Costing, Lines, costing
from history_support import link
from merges_support import (
    AT_ONCE,
    client,
    main_of,
    merged,
    project_of,
    revision_of,
    structure_row,
    task_of,
)
from nodes_support import Tree, mark
from occurrence_support import occurring
from own_estimates_support import held_tasks
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risk_own_estimate_support import (
    DESIGNATED,
    Declared,
    declared,
    designating,
    figures,
    reestimated,
)
from risk_own_estimate_support import rebased as updated
from risks_support import MAKING, STUDY, Costed, Risks, costed, material, occur
from sqlalchemy import select, text, update
from test_consumption_year import far
from test_consumption_year_redating import changing, sixteen_hours_a_day

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.revisions.interface import branch_base, own_estimate_state
from waterfall.core.revisions.tables import CostStructure
from waterfall.worker.marking import mark as mark_task
from waterfall.worker.merge import merge
from waterfall.worker.occurrence import occur as occur_task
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

pytestmark = pytest.mark.requirement("WF-RIS-0070-A")

OUT_OF_DATE = "OWN_ESTIMATES_OUT_OF_DATE"
# The task the main structure receives, which leaves the own estimates out of date and keeps
# nothing of what they designate.
RECETTE = "Recette"
MAIN_AFTER_UPDATE = 4
# The last year a line may be consumed in (WF-DAT-0100).
LAST_YEAR = 2100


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
    """Give a worker on the queue of the test that runs the markings and the merges."""
    queue.prepare()
    tasks = {"structure_merge": merge, "revision_mark": mark_task, "risk_occurrence": occur_task}
    return Worker(database, queue, tasks, "worker", AT_ONCE)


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
    """Give the project costed at 1 000 in its current revision."""
    return costed(api, stage, costs)


def marked(
    api: ContractClient, project: Costed, worker: Worker, revision_id: object = None
) -> dict[str, Any]:
    """Ask the marking of a revision, the current one by default, and run it; give its task."""
    revision_id = revision_id or project.revision_id
    read = revision_of(api, project, revision_id)
    path = f"{PROJECTS}/{project.project_id}/revisions/{revision_id}/mark"
    sent = {"version_name": f"v-{str(revision_id)[-12:]}", "lock_version": read["lock_version"]}
    answer = api.post(path, headers=project.stage.manager.headers, json=sent)
    assert answer.status_code == 202, answer.text
    assert worker.step()
    return task_of(api, project, answer)


def failed_naming(task: dict[str, Any], *risks: Declared) -> None:
    """Assert a task failed by ``OWN_ESTIMATES_OUT_OF_DATE``, naming the risks in their order."""
    assert task["status"] == "failed", task
    named = [{"risk_id": each.risk["risk_id"], "label": each.risk["label"]} for each in risks]
    assert (task["problem"]["code"], task["problem"]["status"]) == (OUT_OF_DATE, 409)
    assert task["problem"]["params"] == {"risks": named}


def state_of(project: Costed, structure_id: object) -> OwnEstimateState:
    """Read the state of an own estimate through the interface of the revisions."""
    with project.stage.database.transaction() as session:
        return own_estimate_state(session, project.project_id, UUID(str(structure_id)))


def kept_against(api: ContractClient, project: Costed, label: str) -> Declared:
    """Declare a risk whose own estimate carries Plans to 700, which the project re-estimates.

    Its update keeps 700 against the project (``kept``): a signal, which no task applies alone.
    """
    risk = declared(api, project, label)
    Lines(risk.own).changed(node_labelled(risk.own, "Plans"), unit_disbursement=DESIGNATED)
    return risk


def looping(api: ContractClient, project: Costed, label: str) -> Declared:
    """Declare a risk whose own estimate links Réalisation after Étude.

    Once the main structure links Étude after Réalisation (``looped``), its update would leave a
    loop of links: a reason refuses it.
    """
    risk = declared(api, project, label)
    who = project.stage.manager
    made = link(risk.own, node_labelled(risk.own, MAKING), who, node_labelled(risk.own, STUDY))
    assert made.status_code == 200, made.text
    return risk


def looped(project: Costed) -> None:
    """Link Étude after Réalisation in the main structure, as the manager does."""
    tree = project.tree
    made = link(
        tree, node_labelled(tree, STUDY), project.stage.manager, node_labelled(tree, MAKING)
    )
    assert made.status_code == 200, made.text


def tasks_of(project: Costed, structure_id: object) -> set[str]:
    """Read the tasks a structure holds, around the service, by label."""
    return held_tasks(project, UUID(str(structure_id)))


def base_of(project: Costed, structure_id: object) -> UUID | None:
    """Read the base a branch names, through the interface of the revisions."""
    with project.stage.database.transaction() as session:
        return branch_base(session, project.project_id, UUID(str(structure_id)))


# --- The marking ---------------------------------------------------------------------------------


def test_the_marking_updates_an_own_estimate_out_of_date_whose_update_signals_nothing(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Au marquage d'une révision, le devis propre en retard d'un risque identifié est mis à jour
    # sans confirmation quand sa mise à jour ne signale rien » : the task brings it up to date —
    # it holds the task the project received —, then prunes it, as it prunes one up to date.
    risk = designating(api, project)
    project.tree.made(RECETTE)
    assert state_of(project, risk.structure_id).up_to_date is False
    task = marked(api, project, worker)
    assert task["status"] == "succeeded", task
    state = state_of(project, risk.structure_id)
    assert (state.pruned_revision_id, state.up_to_date) == (project.revision_id, True)
    assert revision_of(api, project, project.revision_id)["status"] == "marked"


def test_the_marking_fails_naming_the_risks_whose_update_keeps_a_value_nothing_written(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « lorsqu'elle garde une valeur … le marquage n'aboutit pas et nomme le risque » : two risks
    # keep Plans against the project, a third would update alone; the task fails naming the two,
    # in the order of the list of the risks, and writes nothing — the third out of date still, the
    # revision current, no own estimate pruned.
    first = kept_against(api, project, "Premier")
    quiet = declared(api, project, "Sans écart")
    second = kept_against(api, project, "Second")
    reestimated(project)
    counters = [structure_row(project, each.structure_id).lock_version for each in (first, quiet)]
    failed_naming(marked(api, project, worker), first, second)
    assert revision_of(api, project, project.revision_id)["status"] == "draft"
    for each in (first, quiet, second):
        state = state_of(project, each.structure_id)
        assert (state.whole, state.up_to_date) == (True, False)
    assert [
        structure_row(project, each.structure_id).lock_version for each in (first, quiet)
    ] == counters
    # Updated from its own estimate, as the message asks, the marking goes through.
    for each in (first, second):
        assert updated(api, project, each.structure_id).status_code == 200
    assert marked(api, project, worker)["status"] == "succeeded"


def test_the_marking_fails_naming_the_risk_whose_update_a_reason_refuses(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « lorsqu'elle … est refusée, le marquage n'aboutit pas et nomme le risque » : a loop of links.
    risk = looping(api, project, "Boucle")
    looped(project)
    failed_naming(marked(api, project, worker), risk)
    assert revision_of(api, project, project.revision_id)["status"] == "draft"
    assert state_of(project, risk.structure_id).up_to_date is False


def test_the_whole_own_estimate_of_a_dismissed_risk_is_updated_as_a_matter_of_course(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « le devis propre entier d'un risque écarté est mis à jour d'office, sans que ce qu'il garde
    # soit présenté » : its update keeps Plans, which no identified risk could; the marking goes
    # through, the own estimate updated, then pruned as one up to date.
    risk = kept_against(api, project, "Écarté")
    risk.risks.reviewed(risk.read(), state="dismissed")
    reestimated(project)
    task = marked(api, project, worker)
    assert task["status"] == "succeeded", task
    state = state_of(project, risk.structure_id)
    assert (state.pruned_revision_id, state.up_to_date) == (project.revision_id, True)


@pytest.mark.story("US-4890")
def test_a_dismissed_risk_whose_update_is_refused_has_its_own_estimate_pruned_against_its_base(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « le devis propre d'un risque écarté dont la mise à jour d'office est refusée » ne bloque pas
    # le marquage ; [US-4890] il n'est pas davantage repris entier : out of date, pruned against
    # its base, which it keeps — the link it adds, its two tasks.
    risk = looping(api, project, "Écarté")
    risk.risks.reviewed(risk.read(), state="dismissed")
    looped(project)
    task = marked(api, project, worker)
    assert task["status"] == "succeeded", task
    state = state_of(project, risk.structure_id)
    assert (state.pruned, state.pruned_revision_id, state.up_to_date) == (True, None, False)
    assert base_of(project, risk.structure_id) is not None
    assert tasks_of(project, risk.structure_id) == {STUDY, MAKING}


def test_the_own_estimate_of_an_occurred_risk_does_not_count(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « celui d'un risque survenu ne compte pas » : its own estimate would keep Plans; the marking
    # goes through without touching it.
    risk = kept_against(api, project, "Survenu")
    reestimated(project)
    occur(project.stage, risk.risk["risk_id"], project.revision_id)
    counter = structure_row(project, risk.structure_id).lock_version
    task = marked(api, project, worker)
    assert task["status"] == "succeeded", task
    assert structure_row(project, risk.structure_id).lock_version == counter


@pytest.mark.story("US-4120")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_the_marking_fails_naming_the_risk_whose_update_dates_a_line_in_2101_nothing_written(
    api: ContractClient, project: Costed, worker: Worker, realm: TestRealm
) -> None:
    # « une tâche d'un devis propre non consommé datée au-delà de 2100, puis la révision marquée :
    # le marquage est refusé, OWN_ESTIMATES_OUT_OF_DATE, le risque nommé, rien d'écrit » (#5869).
    # The project starts on Monday the 27th of December 2100; the own estimate adds ``Essais``, of
    # four days, then ``Mise en service`` after it, with a line, on Friday the 31st. Sixteen hours a
    # day redate the main structure, which bears no line past 2100, and leave the own estimate out
    # of date (#5083): its update before the marking would carry its line into 2101, refused (422,
    # US-4050), and names the risk.
    far(project.tree)
    project.tree.made(RECETTE)
    risk = declared(api, project, "Mise en service tardive")
    trials = risk.own.made("Essais", task={"duration": {"value": "4", "unit": "d"}})
    commissioning = risk.own.made("Mise en service")
    Lines(risk.own).made(commissioning, **material(project.costs, "Raccordement", "100.00"))
    linked = link(risk.own, risk.own.node(commissioning["node_id"]), project.stage.manager, trials)
    assert linked.status_code == 200, linked.text
    assert year_of(risk.own, "Raccordement") == LAST_YEAR
    assert sixteen_hours_a_day(api, changing(project.stage, realm)).status_code == 200
    assert state_of(project, risk.structure_id).up_to_date is False
    counter = structure_row(project, risk.structure_id).lock_version
    failed_naming(marked(api, project, worker), risk)
    assert revision_of(api, project, project.revision_id)["status"] == "draft"
    state = state_of(project, risk.structure_id)
    assert (state.whole, state.up_to_date) == (True, False)
    assert structure_row(project, risk.structure_id).lock_version == counter
    assert year_of(risk.own, "Raccordement") == LAST_YEAR


def year_of(tree: Tree, label: str) -> int:
    """Read the year of consumption of the line of a structure that bears a label."""
    lines = tree.items("?kinds=estimate_line")
    return next(
        each["estimate_line"]["consumption_year"]
        for each in lines
        if each["estimate_line"]["label"] == label
    )


def opened_after_marking(
    api: ContractClient, project: Costed, worker: Worker, risk: Declared
) -> tuple[dict[str, Any], str]:
    """Mark the revision, open the next one; give it and the copy of the own estimate there."""
    assert marked(api, project, worker)["status"] == "succeeded"
    opened = Risks(api, project).revision()
    copy = risk.risks.risk(risk.risk, opened["revision_id"])["structure_id"]
    return opened, copy


def test_an_own_estimate_pruned_and_up_to_date_is_not_touched(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Un devis propre élagué et à jour n'est pas touché » : marked again, the copy pruned in the
    # revision opened still names the first marked revision, its counter unchanged — no
    # recomposition, no update.
    risk = designating(api, project)
    opened, copy = opened_after_marking(api, project, worker, risk)
    state = state_of(project, copy)
    assert (state.pruned_revision_id, state.up_to_date) == (project.revision_id, True)
    counter = structure_row(project, copy).lock_version
    assert marked(api, project, worker, opened["revision_id"])["status"] == "succeeded"
    assert state_of(project, copy).pruned_revision_id == project.revision_id
    assert structure_row(project, copy).lock_version == counter


def test_an_own_estimate_pruned_and_out_of_date_is_recomposed_then_updated(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « le devis propre de chaque risque identifié est recomposé s'il est élagué et en retard, puis
    # mis à jour » : the main structure of the revision opened receives a task; the marking
    # recomposes the copy, updates it — it holds the task — and prunes it, naming the revision it
    # marks.
    risk = designating(api, project)
    opened, copy = opened_after_marking(api, project, worker, risk)
    Tree(api, project.stage, opened).made(RECETTE)
    state = state_of(project, copy)
    assert (state.pruned, state.up_to_date) == (True, False)
    revision_id = UUID(opened["revision_id"])
    assert marked(api, project, worker, revision_id)["status"] == "succeeded"
    state = state_of(project, copy)
    assert (state.pruned_revision_id, state.up_to_date) == (revision_id, True)


# --- The merge of an amendment -------------------------------------------------------------------


def amended(api: ContractClient, project: Costed) -> str:
    """Open an amendment, write the main structure, update the amendment; give the amendment.

    The main structure receives ``Recette``: the own estimates are out of date, the amendment
    brought up to date, which adds ``Avenant``.
    """
    amendment = opened_amendment(api, project)
    project.tree.made(RECETTE)
    assert updated(api, project, amendment).status_code == 200
    on(project.tree, amendment).made("Avenant")
    return amendment


@pytest.mark.story("US-3090")
@pytest.mark.story("US-4890")
def test_the_merge_updates_the_own_estimates_out_of_date_then_prunes_them_against_their_base(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « La contractualisation d'un avenant met à jour de même les devis propres en retard » : the
    # task carries ``Recette`` into the own estimate's base, and the revision the merge marks
    # prunes it, out of date, the merge having written ``Avenant`` in the main structure, against
    # that base, which it keeps — [US-3090] the severity it freezes is the project's before the
    # amendment, [US-4890] its base the project's before the amendment too.
    risk = designating(api, project)
    amendment = amended(api, project)
    task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task
    assert tasks_of(project, risk.structure_id) == {STUDY}
    state = state_of(project, risk.structure_id)
    assert (state.pruned, state.pruned_revision_id, state.up_to_date) == (True, None, False)
    base = base_of(project, risk.structure_id)
    assert base is not None
    held = tasks_of(project, base)
    assert RECETTE in held
    assert "Avenant" not in held
    assert figures(risk) == ("100.00", "30.00")
    assert structure_row(project, amendment).is_merged is True


def test_the_merge_fails_naming_the_risk_whose_update_keeps_a_value_nothing_written(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « … et n'aboutit pas lorsque l'une de ces mises à jour garde une valeur ou est refusée » : the
    # differential stays unmerged at its counter, the revision current.
    risk = kept_against(api, project, "Gardé")
    amendment = opened_amendment(api, project)
    reestimated(project)
    assert updated(api, project, amendment).status_code == 200
    on(project.tree, amendment).made("Avenant")
    counter = structure_row(project, amendment).lock_version
    failed_naming(merged(api, project, worker, amendment), risk)
    row = structure_row(project, amendment)
    assert (row.is_merged, row.lock_version) == (False, counter)
    assert revision_of(api, project, project.revision_id)["status"] == "draft"
    assert state_of(project, risk.structure_id).up_to_date is False


def test_without_a_current_revision_the_merge_goes_through_an_own_estimate_pruned_out_of_date(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # #4739: the merge without a current revision opens it, then brings up to date the copy of the
    # own estimate there — pruned, out of date —, whose update writes the provision line of the
    # main structure and advances its counter before the merge writes: the differential, judged up
    # to date before, is merged all the same, and the own estimate holds the project of the day.
    risk = designating(api, project)
    amendment = opened_amendment(api, project)
    on(project.tree, amendment).made("Avenant")
    mark(project.stage, {"revision_id": str(project.revision_id)})
    # Out of date in the marked revision, around the service and past the guard of the marked
    # rows: no write of the service leaves one pruned so there, and its copy keeps the state it had
    # (``keep_differential_states``).
    with project.stage.owner.begin() as connection:
        connection.execute(text("SET LOCAL session_replication_role = replica"))
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(risk.structure_id))
            .values(main_lock_version=0)
        )
        # Its provision line off the figure the update gives it, which it rewrites in the main
        # structure of the revision opened, and advances the counter of: 30 for 99.
        connection.execute(
            update(EstimateLine)
            .where(EstimateLine.cost_category_id == project.costs.provision)
            .values(unit_disbursement=Decimal("99.00"))
        )
    # What the test stands on: the own estimate is pruned — not whole — and out of date.
    before = state_of(project, risk.structure_id)
    assert (before.pruned, before.up_to_date) == (True, False)
    task = merged(api, project, worker, amendment, name="Avenant 1")
    assert task["status"] == "succeeded", task
    created = UUID(project_of(api, project)["reference_revision_id"])
    assert created != project.revision_id
    # The counter of the main structure of the revision opened: 2 at its copy, which the merge
    # alone leaves at 3; the update of the own estimate rewrote the provision line before, and
    # advanced it once more (#4739).
    assert structure_row(project, main_of(project, created)).lock_version == MAIN_AFTER_UPDATE
    with project.stage.database.transaction() as session:
        copy = session.scalar(
            select(CostStructure.id).where(
                CostStructure.revision_id == created,
                CostStructure.risk_id == UUID(risk.risk["risk_id"]),
            )
        )
    assert copy is not None
    state = state_of(project, copy)
    # Recomposed and updated before the merge, then out of date by its write, and pruned against
    # its base by the marking of the merge (US-4890).
    assert (state.pruned, state.pruned_revision_id, state.up_to_date) == (True, None, False)
    base = base_of(project, copy)
    assert base is not None
    assert "Avenant" not in tasks_of(project, base)


# --- The occurrence, judged again under its locks ------------------------------------------------


@pytest.mark.story("US-3090")
def test_the_task_of_an_occurrence_judges_the_own_estimate_again_under_its_locks(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # [US-3090] « la déclaration de sa survenance n'aboutit qu'une fois le devis propre mis à
    # jour », judged by the request without a lock, then by the task under its locks (#5625): out
    # of date between the two — around the service, no write of the project going through while
    # the task waits —, the task fails 409 ``own_estimate_up_to_date``, the risk identified still.
    ready = occurring(api, project)
    report = ready.reported()
    sent = {
        "confirmed": True,
        "main_structure_lock_version": report["main_structure_lock_version"],
        "risk_lock_version": report["risk_lock_version"],
        "creates_current_revision": report["creates_current_revision"],
    }
    answer = api.post(f"{ready.path}/occurrence", headers=ready.risks.headers, json=sent)
    assert answer.status_code == 202, answer.text
    with project.stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(ready.read()["structure_id"]))
            .values(main_lock_version=0)
        )
    assert worker.step()
    task = task_of(api, project, answer)
    assert task["status"] == "failed", task
    problem = task["problem"]
    assert (problem["code"], problem["params"]) == (
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "own_estimate_up_to_date"},
    )
    assert ready.read()["state"] == "identified"
