# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The base the branches born of one state of the main structure share (US-4880/L2, EP-45).

Two differentials, or a differential and the own estimate of a risk, born or updated on the same
state of the main structure name one base: the revision holds one copy of the project by state,
which the count of its structures of the kind ``base`` says. A base is never written for one branch
— the update gives the branch the base of the state of today —, and it goes with the last branch
that names it, not before. Each sentence of the verification of WF-REV-0110-A is seen again here on
a base shared with a twin differential, whose base stays as it was. Every answer is checked against
the contract (``ContractClient``).
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
import risk_own_estimate_support as own_estimates
from amendments_support import (
    BEFORE,
    MAIN_ADDED,
    MAIN_REESTIMATED,
    MAIN_REMOVED,
    MAIN_RENAMED,
    OWN_ADDED,
    OWN_REMOVED,
    OWN_RENAMED,
    OutOfDate,
    deleted,
    listed,
    node_labelled,
    on,
    opened_amendment,
    structures_path,
)
from estimate_support import YEAR, Costing, Lines, costing
from history_support import link
from installed_reference import holding
from merges_support import client, merged, merging_worker
from nodes_support import Tree, mark, opened, signed_in
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from rebases_support import confirmation, outline, read_report, rebased
from risks_support import MAKING, STUDY, Costed, Risks, costed
from sqlalchemy import select

from waterfall.core.planning.tables import Node
from waterfall.core.revisions.interface import branch_base
from waterfall.core.revisions.interface.shared import NEVER_BORNE
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from projects_support import Person
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.worker.runner import Worker

TWIN = "Avenant jumeau"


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
    return merging_worker(database, queue)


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


def bases(project: Costed, revision_id: object = None) -> list[UUID]:
    """Read the bases of a revision, the current one by default, around the service."""
    held = project.revision_id if revision_id is None else UUID(str(revision_id))
    with project.stage.database.transaction() as session:
        return sorted(
            session.scalars(
                select(CostStructure.id).where(
                    CostStructure.project_id == project.project_id,
                    CostStructure.revision_id == held,
                    CostStructure.kind == "base",
                )
            )
        )


def base_of(project: Costed, structure_id: object) -> UUID | None:
    """Read the base a branch names, around the service."""
    with project.stage.database.transaction() as session:
        return branch_base(session, project.project_id, UUID(str(structure_id)))


def shape(project: Costed, structure_id: UUID) -> list[tuple[UUID, str]]:
    """Read the nodes of a structure by their lineage and their kind, in that order."""
    with project.stage.database.transaction() as session:
        rows = session.execute(
            select(Node.lineage_id, Node.kind).where(
                Node.project_id == project.project_id, Node.structure_id == structure_id
            )
        )
        return sorted((lineage, kind) for lineage, kind in rows)


def state_of(api: ContractClient, project: Costed, structure_id: object) -> dict[str, Any]:
    """Read a structure as the list of its revision gives it."""
    return next(each for each in listed(api, project) if each["structure_id"] == str(structure_id))


def applied(api: ContractClient, late: OutOfDate) -> dict[str, Any]:
    """Update a differential, its report confirmed; the update must be done: give the structure."""
    answer = rebased(api, late)
    assert answer.status_code == 200, answer.text
    return answer.json()


def abandoned(api: ContractClient, project: Costed, structure_id: str) -> None:
    """Abandon a differential at the counter it holds now, which must be done."""
    counter = state_of(api, project, structure_id)["lock_version"]
    answer = api.delete(
        f"{structures_path(project)}/{structure_id}",
        headers=project.stage.manager.headers,
        params={"lock_version": counter},
    )
    assert answer.status_code == 204, answer.text


def twinned(api: ContractClient, project: Costed) -> tuple[OutOfDate, str]:
    """Open a differential and its twin on one state, then make the first out of date.

    As ``amendments_support.out_of_date`` does, the twin opened just after the differential, on the
    same state of the main structure: both name one base.
    """
    tree, manager = project.tree, project.stage.manager
    for each in BEFORE:
        tree.made(each)
    structure_id = opened_amendment(api, project)
    twin = opened_amendment(api, project, TWIN)
    assert base_of(project, structure_id) == base_of(project, twin) is not None
    amendment = on(tree, structure_id)
    tree.made(MAIN_ADDED)
    tree.changed(node_labelled(tree, MAIN_RENAMED[0]), label=MAIN_RENAMED[1])
    Lines(tree).changed(
        node_labelled(tree, MAIN_REESTIMATED[0]), unit_disbursement=MAIN_REESTIMATED[1]
    )
    deleted(tree, MAIN_REMOVED, manager)
    amendment.made(OWN_ADDED)
    amendment.changed(node_labelled(amendment, OWN_RENAMED[0]), label=OWN_RENAMED[1])
    deleted(amendment, OWN_REMOVED, manager)
    return OutOfDate(project, structure_id, amendment), twin


def untouched(project: Costed, twin: str, base: UUID, held: list[tuple[UUID, str]]) -> None:
    """Say that the twin still names its base, as it was: no base is written for another branch."""
    assert base_of(project, twin) == base
    assert shape(project, base) == held


# --- One base by state ---------------------------------------------------------------------------


@pytest.mark.story("US-4880")
def test_the_branches_born_of_one_state_name_one_base_which_the_revision_holds_once(
    api: ContractClient, project: Costed
) -> None:
    # [US-4880] « deux branches — deux avenants, deux devis propres entiers, ou l'un et l'autre —
    # nées ou mises à jour sur le même état de la structure principale nomment la même base : la
    # révision n'en porte qu'une copie ». The provision line a risk writes leaves the state of the
    # main structure as its bases hold it: the base takes the new counter, and an amendment opened
    # after it names it still. A write of the main structure makes a new state, and a new base.
    risks = Risks(api, project)
    first = opened_amendment(api, project, "Avenant 1")
    second = opened_amendment(api, project, "Avenant 2")
    risk = risks.declared()
    after = opened_amendment(api, project, "Avenant 3")
    own = risks.risk(risk)["structure_id"]
    [base] = bases(project)
    assert {base_of(project, each) for each in (first, second, own, after)} == {base}
    assert shape(project, base) == shape(project, UUID(first))
    project.tree.made(MAIN_ADDED)
    fourth = opened_amendment(api, project, "Avenant 4")
    assert len(bases(project)) == 2
    assert base_of(project, fourth) not in {base, None}
    assert {each["difference"] for each in on(project.tree, fourth).items()} == {"unchanged"}


@pytest.mark.story("US-4880")
def test_a_base_goes_with_its_last_branch_and_not_before(
    api: ContractClient, project: Costed
) -> None:
    # [US-4880] « une base disparaît quand plus aucune branche ne la nomme — à la fusion, à
    # l'abandon, à l'élagage, à la suppression d'un risque, à la mise à jour —, et pas avant » :
    # the abandonment of one of two differentials leaves their base, with its nodes; the deletion
    # of the risk that named it last takes it, and its nodes.
    risks = Risks(api, project)
    first = opened_amendment(api, project, "Avenant 1")
    second = opened_amendment(api, project, "Avenant 2")
    [base] = bases(project)
    held = shape(project, base)
    assert held
    abandoned(api, project, first)
    assert bases(project) == [base]
    assert shape(project, base) == held
    risk = risks.declared()
    assert base_of(project, risks.risk(risk)["structure_id"]) == base
    abandoned(api, project, second)
    assert bases(project) == [base]
    assert shape(project, base) == held
    removed = risks.remove(risks.risk(risk))
    assert removed.status_code == 204, removed.text
    assert bases(project) == []
    assert shape(project, base) == []


@pytest.mark.story("US-4880")
def test_the_update_leaves_a_base_its_other_branches_and_releases_one_it_was_the_last_of(
    api: ContractClient, project: Costed
) -> None:
    # [US-4880] « la mise à jour donne à la branche la base de l'état courant de la structure
    # principale — celle d'une autre branche déjà à jour, ou une base nouvelle — sans changer la
    # base des autres branches » ; the base it leaves goes with its last branch.
    late, twin = twinned(api, project)
    old = base_of(project, late.structure_id)
    assert old is not None
    held = shape(project, old)
    fresh = opened_amendment(api, project, "Avenant à jour")
    today = base_of(project, fresh)
    assert today is not None
    assert today != old
    applied(api, late)
    assert base_of(project, late.structure_id) == today
    untouched(project, twin, old, held)
    assert bases(project) == sorted([old, today])
    applied(api, OutOfDate(project, twin, on(project.tree, twin)))
    assert base_of(project, twin) == today
    assert bases(project) == [today]
    assert shape(project, old) == []


@pytest.mark.story("US-4880")
def test_the_marking_prunes_an_own_estimate_and_leaves_the_base_a_differential_names(
    api: ContractClient, project: Costed
) -> None:
    # [US-4880] The pruning of an own estimate up to date at the marking takes its base from it,
    # which goes only with its last branch: a differential of the same state keeps it, with its
    # nodes, in the revision marked; the next revision takes it up once, for the differential.
    risks = Risks(api, project)
    structure_id = opened_amendment(api, project)
    risk = risks.declared()
    own = risks.risk(risk)["structure_id"]
    [base] = bases(project)
    held = shape(project, base)
    mark(project.stage, project.tree.revision)
    assert base_of(project, own) is None
    assert base_of(project, structure_id) == base
    assert shape(project, base) == held
    opened = risks.revision()
    taken = bases(project, opened["revision_id"])
    assert len(taken) == 1
    risks.abandon(opened)
    # The abandonment of a revision takes its bases with it.
    assert bases(project, opened["revision_id"]) == []


# --- WF-REV-0110-A on a shared base ---------------------------------------------------------------


@pytest.mark.requirement("WF-REV-0110-A")
def test_a_task_the_main_received_is_not_read_removed_and_the_twin_base_is_never_written(
    api: ContractClient, project: Costed
) -> None:
    # « Après l'ajout d'une tâche à la structure principale, la grille d'un différentiel ouvert
    # auparavant ne la présente pas retirée, et le dit à actualiser. » — on a base shared with a
    # twin, which the update of the first does not write.
    structure_id = opened_amendment(api, project)
    twin = opened_amendment(api, project, TWIN)
    base = base_of(project, twin)
    assert base is not None
    held = shape(project, base)
    project.tree.made(MAIN_ADDED)
    own = on(project.tree, structure_id)
    assert MAIN_ADDED not in {
        (each["task"] or each["estimate_line"])["label"] for each in own.items()
    }
    assert "removed" not in {each["difference"] for each in own.items()}
    assert state_of(api, project, structure_id)["is_up_to_date"] is False
    applied(api, OutOfDate(project, structure_id, own))
    untouched(project, twin, base, held)
    assert node_labelled(own, MAIN_ADDED)["difference"] == "unchanged"
    assert "removed" not in {each["difference"] for each in on(project.tree, twin).items()}


@pytest.mark.requirement("WF-REV-0110-A")
def test_a_differential_taken_up_with_its_twin_and_updated_presents_what_the_main_received(
    api: ContractClient, project: Costed
) -> None:
    # « Un différentiel créé dans une révision, repris par la suivante puis mis à jour, présente
    # les tâches que la structure principale a reçues entre-temps, sans les désigner. » — the copy
    # of the revision takes their one base up once, and both name its copy.
    stage = project.stage
    structure_id = opened_amendment(api, project)
    opened_amendment(api, project, TWIN)
    on(project.tree, structure_id).made(OWN_ADDED)
    project.tree.made(MAIN_ADDED)
    mark(stage, project.tree.revision)
    created = api.post(
        f"{PROJECTS}/{project.project_id}/revisions", headers=stage.manager.headers, json={}
    )
    assert created.status_code == 201, created.text
    new_id = created.json()["revision_id"]
    path = structures_path(project).replace(str(project.revision_id), new_id)
    taken = {
        each["label"]: each["structure_id"]
        for each in api.get(path, headers=stage.manager.headers).json()
        if each["kind"] == "amendment"
    }
    [copied] = bases(project, new_id)
    assert {base_of(project, each) for each in taken.values()} == {copied}
    tree = Tree(api, stage, created.json())
    own = on(tree, taken["Avenant 1"])
    rebase = f"{path}/{taken['Avenant 1']}/rebase"
    report = api.get(rebase, headers=stage.manager.headers)
    assert report.status_code == 200, report.text
    updated = api.post(rebase, headers=stage.manager.headers, json=confirmation(report.json()))
    assert updated.status_code == 200, updated.text
    assert updated.json()["is_up_to_date"] is True
    assert node_labelled(own, MAIN_ADDED)["difference"] == "unchanged"
    assert node_labelled(own, OWN_ADDED)["difference"] == "added"
    assert base_of(project, taken[TWIN]) == copied


@pytest.mark.requirement("WF-REV-0110-A")
def test_after_the_update_on_a_shared_base_the_differential_is_up_to_date_and_designates_the_same(
    api: ContractClient, project: Costed
) -> None:
    # « Après la mise à jour, le différentiel n'est plus à actualiser, et ce qu'il désignait est
    # inchangé. » — its twin keeps the base they shared, as it was.
    late, twin = twinned(api, project)
    base = base_of(project, twin)
    assert base is not None
    held = shape(project, base)
    designated = {
        each["lineage_id"]: each["difference"]
        for each in late.amendment.items()
        if each["difference"] != "unchanged"
    }
    done = applied(api, late)
    assert done["is_up_to_date"] is True
    assert {
        each["lineage_id"]: each["difference"]
        for each in late.amendment.items()
        if each["difference"] != "unchanged"
    } == designated
    untouched(project, twin, base, held)


@pytest.mark.requirement("WF-REV-0110-A")
def test_a_value_both_change_on_a_shared_base_keeps_the_differential_s_and_the_report_names_it(
    api: ContractClient, project: Costed
) -> None:
    # « Une valeur changée à la fois dans le différentiel et dans la structure principale garde,
    # après la mise à jour, celle du différentiel, et le compte rendu la nomme. »
    late, twin = twinned(api, project)
    base = base_of(project, twin)
    assert base is not None
    held = shape(project, base)
    main, own = project.tree, late.amendment
    main.changed(node_labelled(main, OWN_RENAMED[0]), label="Formation interne")
    report = read_report(api, late)
    kept = [each for each in report["differences"] if each["change"] == "kept"]
    assert node_labelled(own, OWN_RENAMED[1])["lineage_id"] in {each["lineage_id"] for each in kept}
    applied(api, late)
    assert node_labelled(own, OWN_RENAMED[1])["difference"] == "modified"
    untouched(project, twin, base, held)


@pytest.mark.requirement("WF-REV-0110-A")
def test_a_task_modified_and_lost_by_the_main_reads_added_after_the_update_on_a_shared_base(
    api: ContractClient, project: Costed
) -> None:
    # « Une tâche que le différentiel modifie et que la structure principale a perdue depuis y
    # figure, après la mise à jour, comme une tâche ajoutée. »
    structure_id = opened_amendment(api, project)
    twin = opened_amendment(api, project, TWIN)
    base = base_of(project, twin)
    assert base is not None
    held = shape(project, base)
    own = on(project.tree, structure_id)
    own.changed(node_labelled(own, MAKING), label="Réalisation reprise")
    deleted(project.tree, MAKING, project.stage.manager)
    applied(api, OutOfDate(project, structure_id, own))
    assert (1, "Réalisation reprise", "added") in outline(own)
    untouched(project, twin, base, held)


@pytest.mark.requirement("WF-REV-0110-A")
def test_an_update_that_would_leave_a_loop_is_refused_on_a_shared_base_naming_its_reason(
    api: ContractClient, project: Costed
) -> None:
    # « Une mise à jour qui laisserait une boucle de liaisons dans le différentiel est refusée et
    # nomme le motif. » — nothing written, neither the differential nor the base it shares.
    late, twin = twinned(api, project)
    base = base_of(project, twin)
    assert base is not None
    held = shape(project, base)
    main, own, manager = project.tree, late.amendment, project.stage.manager
    making = node_labelled(main, MAKING)
    assert link(main, making, manager, node_labelled(main, MAIN_RENAMED[1])).status_code == 200
    study = node_labelled(own, STUDY)
    assert link(own, study, manager, node_labelled(own, MAKING)).status_code == 200
    report = read_report(api, late)
    assert report["refusals"][0]["code"] == "LINK_CYCLE"
    answer = rebased(api, late)
    assert (answer.status_code, answer.json()["code"]) == (422, "LINK_CYCLE")
    assert base_of(project, late.structure_id) == base
    assert state_of(api, project, late.structure_id)["is_up_to_date"] is False
    untouched(project, twin, base, held)


@pytest.mark.requirement("WF-REV-0110-A")
def test_an_update_that_signals_nothing_goes_through_and_one_that_keeps_a_value_waits(
    api: ContractClient, project: Costed
) -> None:
    # « Un différentiel à actualiser dont la mise à jour ne signale rien, ouvert, est mis à jour
    # sans confirmation, et sa grille présente ce que la structure principale a reçu ; celui dont
    # la mise à jour garde une valeur reste à actualiser jusqu'à la confirmation de son compte
    # rendu. » — the service's part, on a base shared by the two: the report of the first keeps
    # nothing, and its update gives its grid what the main structure received; the report of the
    # second keeps a value, and reading it leaves the differential out of date.
    structure_id = opened_amendment(api, project)
    twin = opened_amendment(api, project, TWIN)
    main = project.tree
    on(main, twin).changed(node_labelled(on(main, twin), MAKING), label="Réalisation sous-traitée")
    main.made(MAIN_ADDED)
    main.changed(node_labelled(main, MAKING), label="Réalisation interne")
    quiet = OutOfDate(project, structure_id, on(main, structure_id))
    assert not [each for each in read_report(api, quiet)["differences"] if each["change"] == "kept"]
    applied(api, quiet)
    assert node_labelled(quiet.amendment, MAIN_ADDED)["difference"] == "unchanged"
    assert node_labelled(quiet.amendment, "Réalisation interne")["difference"] == "unchanged"
    loud = OutOfDate(project, twin, on(main, twin))
    assert [each for each in read_report(api, loud)["differences"] if each["change"] == "kept"]
    assert state_of(api, project, twin)["is_up_to_date"] is False
    applied(api, loud)
    assert state_of(api, project, twin)["is_up_to_date"] is True
    assert base_of(project, twin) == base_of(project, structure_id)


# --- The own estimate put out of date by the reference, updated -----------------------------------


def counter_of_base(project: Costed, base: UUID) -> int | None:
    """Read the counter of the main structure a base bears, around the service."""
    with project.stage.database.transaction() as session:
        return session.scalar(
            select(CostStructure.main_lock_version).where(
                CostStructure.project_id == project.project_id, CostStructure.id == base
            )
        )


@pytest.mark.story("US-4880")
@pytest.mark.requirement("WF-PRJ-0040-A")
def test_an_own_estimate_put_out_of_date_by_the_reference_takes_on_its_update_the_base_of_today(
    api: ContractClient, project: Costed, costs: Costing, realm: TestRealm
) -> None:
    # [US-4880] « la mise à jour donne à la branche la base de l'état courant » — of an own estimate
    # a rate the main structure does not employ puts out of date (``put_out_of_date``, counter
    # ``NEVER_BORNE``, #5083), as the main structure then gets written: a differential opened of
    # that state has born its base, and the update finds it, none more; a branch born after shares
    # it. A base of a counter the main structure never bears is shared by no branch.
    risk = own_estimates.declared(api, project, "Renfort")
    task = risk.own.made("Renfort")
    labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
    Lines(risk.own).made(task, **labour, hours="10")
    old = base_of(project, risk.structure_id)
    assert old is not None
    changing = holding(project.stage.database, realm, "cost_settings.read", "cost_settings.write")
    raised = api.put(
        f"/api/v1/reference/cost-categories/{costs.labour}/hourly-rates/{YEAR}",
        headers=changing,
        json={"amount": "75.00", "lock_version": 1},
    )
    assert raised.status_code == 200, raised.text
    with project.stage.database.transaction() as session:
        held = session.scalar(
            select(CostStructure.main_lock_version).where(
                CostStructure.id == UUID(str(risk.structure_id))
            )
        )
    assert held == NEVER_BORNE
    assert base_of(project, risk.structure_id) == old
    project.tree.made(MAIN_ADDED)
    fresh = opened_amendment(api, project, "Avenant à jour")
    today = base_of(project, fresh)
    assert today not in {old, None}
    assert today is not None
    assert counter_of_base(project, today) != NEVER_BORNE
    assert bases(project) == sorted([old, today])
    answer = own_estimates.rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    assert base_of(project, risk.structure_id) == today
    assert bases(project) == [today]
    assert shape(project, old) == []
    after = opened_amendment(api, project, "Avenant né après")
    assert base_of(project, after) == today
    assert bases(project) == [today]
    assert NEVER_BORNE not in {counter_of_base(project, each) for each in bases(project)}


# --- The merge leaves the base in the revision it marks ------------------------------------------


@pytest.mark.story("US-4880")
def test_a_base_the_merged_differential_alone_names_stays_in_the_revision_marked_not_taken_up(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # [US-4880] « une base disparaît quand plus aucune branche ne la nomme — à la fusion, … » as
    # the code holds it: the merge marks the revision and leaves the base of the differential in
    # it, with its nodes, against which the differential is read there (WF-REV-0100); the revision
    # that follows takes up no base, no branch of it naming one (``copy_structures``).
    structure_id = opened_amendment(api, project)
    base = base_of(project, structure_id)
    assert base is not None
    held = shape(project, base)
    assert held
    task = merged(api, project, worker, structure_id)
    assert task["status"] == "succeeded", task
    assert bases(project) == [base]
    assert shape(project, base) == held
    assert base_of(project, structure_id) == base
    following = opened(api, project.stage)
    assert bases(project, following["revision_id"]) == []


@pytest.mark.story("US-4880")
def test_a_base_a_branch_not_merged_names_too_is_taken_up_by_the_revision_that_follows(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # [US-4880] The merge leaves the base in the revision it marks as it is, its twin not merged
    # naming it: the revision that follows takes it up, once, and the twin names its copy.
    structure_id = opened_amendment(api, project)
    twin = opened_amendment(api, project, TWIN)
    base = base_of(project, structure_id)
    assert base is not None
    assert base_of(project, twin) == base
    held = shape(project, base)
    task = merged(api, project, worker, structure_id)
    assert task["status"] == "succeeded", task
    assert bases(project) == [base]
    assert shape(project, base) == held
    following = opened(api, project.stage)
    [copied] = bases(project, following["revision_id"])
    assert copied != base
    with project.stage.database.transaction() as session:
        named = session.scalar(
            select(CostStructure.base_id).where(
                CostStructure.project_id == project.project_id,
                CostStructure.revision_id == UUID(following["revision_id"]),
                CostStructure.kind == "amendment",
            )
        )
    assert named == copied


# --- The deletion of a risk undone ----------------------------------------------------------------


def turned(api: ContractClient, project: Costed, who: Person) -> None:
    """Undo the last change of a contributor in the current revision, which must be undone."""
    path = f"{PROJECTS}/{project.project_id}/revisions/{project.revision_id}/undo"
    answer = api.post(path, headers=who.headers)
    assert answer.status_code == 200, answer.text
    assert answer.json()["undone"]["kind"] == "risk_delete"


@pytest.mark.story("US-4880")
@pytest.mark.requirement("WF-RIS-0020-A")
def test_a_deletion_undone_names_again_the_base_a_differential_held_and_makes_one_if_none_was(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # [US-4880] The own estimate created again names the base it had if the revision still holds
    # it, as it is — a differential names it, which the deletion of the risk left —, and else
    # creates it again under its identifier: the base born with its last branch is born again with
    # it (``_held_base``).
    who = signed_in(project.stage, realm)
    risks = Risks(api, project)
    amendment = opened_amendment(api, project)
    answer = api.post(
        f"{risks.base}/risks", headers=who.headers, json={"label": "Pluie", "probability": "0.3"}
    )
    assert answer.status_code == 201, answer.text
    risk = answer.json()
    [base] = bases(project)
    assert base_of(project, risk["structure_id"]) == base_of(project, amendment) == base
    assert risks.remove(risks.risk(risk), who).status_code == 204
    assert bases(project) == [base]
    turned(api, project, who)
    assert base_of(project, risks.risk(risk)["structure_id"]) == base
    assert bases(project) == [base]
    abandoned(api, project, amendment)
    assert bases(project) == [base]
    assert risks.remove(risks.risk(risk), who).status_code == 204
    assert bases(project) == []
    turned(api, project, who)
    assert bases(project) == [base]
    assert base_of(project, risks.risk(risk)["structure_id"]) == base
