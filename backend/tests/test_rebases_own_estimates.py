# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The update of the own estimate of a risk (WF-RIS-0070; US-3090/L1).

The own estimate whole of a risk is a differential of the main structure: its update is that of a
differential, on the same routes (``getStructureRebaseReport``, ``rebaseCostStructure``), under the
permissions of the risks. Its report announces besides the severity and the provision the update
would record, computed on the project of the day; its application records them, the provision line
of the risk being the only write of the main structure, which leaves every other own estimate up to
date. A pruned own estimate, that of a risk occurred, a marked revision, a background task and an
own estimate up to date refuse it, the first condition named in the order of the contract. Every
answer is checked against the contract (``ContractClient``).

The risks are declared and written through the service, as their manager does (``Risks``); an own
estimate pruned or consumed, which the stories of the pruning and of the occurrence write, is set
around the service.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import (
    contributor_with,
    listed,
    node_labelled,
    on,
    started_marking,
)
from estimate_support import YEAR, Costing, Lines, costing
from history_support import link, undo, undone
from nodes_support import entries, mark, signed_in
from projects_support import Scene, put_in_state
from projects_support import scene as make_scene
from rebases_support import confirmation, rebase_path
from risks_support import STUDY, Costed, Risks, costed
from sqlalchemy import delete, select, update

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node, Task
from waterfall.core.revisions.commands import (
    OwnEstimateUpdate,
    RebaseState,
    RevisionState,
    rebase_conditions,
    structure_commands_of,
)
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from nodes_support import Tree
    from projects_support import Person
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

REFUSED = "STATE_FORBIDS_OPERATION"
PLANS = "Plans"
# What the own estimate of the first risk designates, and what the main structure re-estimates of
# the same line after: the own estimate keeps its value (``kept``), its severity goes 100 to 50.
DESIGNATED, REESTIMATED = "700.00", "650.00"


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


@dataclass(frozen=True)
class Declared:
    """A risk declared through the service, and the tree of its own estimate."""

    risks: Risks
    risk: dict[str, Any]
    own: Tree

    @property
    def structure_id(self) -> str:
        """Give the identifier of its own estimate."""
        return str(self.risk["structure_id"])

    def read(self) -> dict[str, Any]:
        """Read the risk, in the current revision."""
        return self.risks.risk(self.risk)


def declared(api: ContractClient, project: Costed, label: str) -> Declared:
    """Declare a risk at 30 % through the service; give it with the tree of its own estimate."""
    risks = Risks(api, project)
    risk = risks.declared(label=label)
    return Declared(risks, risk, on(project.tree, str(risk["structure_id"])))


def designating(api: ContractClient, project: Costed) -> Declared:
    """Declare a risk whose own estimate carries Plans to 700: a severity of 100, 30 provisioned."""
    risk = declared(api, project, "Plans à reprendre")
    Lines(risk.own).changed(node_labelled(risk.own, PLANS), unit_disbursement=DESIGNATED)
    return risk


def adding(api: ContractClient, project: Costed) -> Declared:
    """Declare a risk whose own estimate adds a task and a line of 200: a severity of 200."""
    risk = declared(api, project, "Grue indisponible")
    risk.risks.costed_in(risk.risk, "200.00")
    return risk


def reestimated(project: Costed, amount: str = REESTIMATED) -> None:
    """Re-estimate Plans in the main structure, as the manager does."""
    Lines(project.tree).changed(node_labelled(project.tree, PLANS), unit_disbursement=amount)


def state(api: ContractClient, project: Costed, structure_id: str) -> dict[str, Any]:
    """Read a structure as the list of its revision gives it."""
    return next(each for each in listed(api, project) if each["structure_id"] == structure_id)


def report(api: ContractClient, project: Costed, structure_id: str, who: Any = None) -> Any:
    """Ask for the report of the update of a structure, as the manager by default."""
    headers = (who or project.stage.manager).headers
    return api.get(rebase_path(project, structure_id), headers=headers)


def found(api: ContractClient, project: Costed, structure_id: str) -> dict[str, Any]:
    """Read the report of the update of a structure, which must be given."""
    answer = report(api, project, structure_id)
    assert answer.status_code == 200, answer.text
    return answer.json()


def sent(project: Costed, structure_id: str, body: dict[str, Any], who: Any = None) -> Any:
    """Send the confirmation of an update, as the manager by default; give the answer."""
    headers = (who or project.stage.manager).headers
    return project.tree.api.post(rebase_path(project, structure_id), headers=headers, json=body)


def rebased(api: ContractClient, project: Costed, structure_id: str, who: Any = None) -> Any:
    """Read the report of an update and confirm it with its counters; give the answer."""
    return sent(project, structure_id, confirmation(found(api, project, structure_id)), who)


def refusal(answer: Any) -> tuple[int, str, dict[str, Any]]:
    """Give the status, the code and the parameters of a refusal."""
    body = answer.json()
    return answer.status_code, body["code"], body.get("params", {})


def held(api: ContractClient, project: Costed, risk: Declared) -> dict[str, Any]:
    """Read everything the update of an own estimate may write: structures, trees, the risk."""
    return {
        "structures": [
            (each["structure_id"], each["lock_version"], each["is_up_to_date"])
            for each in listed(api, project)
        ],
        "main": project.tree.read().json(),
        "own": risk.own.read().json(),
        "risk": risk.read(),
    }


def figures(risk: Declared) -> tuple[str, str]:
    """Read the severity and the provision of a risk."""
    read = risk.read()
    return read["severity"], read["provision_amount"]


def provision_line(project: Costed) -> dict[str, str]:
    """Read the amount of each provision line of the main structure, by its label."""
    return {
        each["estimate_line"]["label"]: each["estimate_line"]["reestimated_amount"]
        for each in project.tree.items()
        if each["kind"] == "estimate_line" and each["estimate_line"]["label"].startswith("Prov")
    }


def written_main(project: Costed) -> dict[str, Any]:
    """Read what is written of the main structure but its provision lines.

    The counter of each task — its totals follow its lines —, and each other line entire.
    """
    return {
        each["node_id"]: each["lock_version"] if each["kind"] == "task" else each
        for each in project.tree.items()
        if each["kind"] == "task" or not each["estimate_line"]["label"].startswith("Prov")
    }


# --- The state up to date -------------------------------------------------------------------------


@pytest.mark.requirement("WF-RIS-0070-A")
def test_an_own_estimate_is_up_to_date_but_after_a_write_of_the_main_that_is_no_provision_line(
    api: ContractClient, project: Costed
) -> None:
    # « Après une réestimation dans la structure principale, le devis propre d'un risque identifié
    # est en retard, et sa gravité et sa provision sont inchangées »: up to date at the declaration
    # and after its entries, out of date once the main structure re-estimates a line, whether it
    # designates it or not, its severity and its provision as they were; up to date after its
    # update; a provision line written since — a review that changes the probability — leaves it so.
    risk = designating(api, project)
    assert state(api, project, risk.structure_id)["is_up_to_date"] is True
    assert figures(risk) == ("100.00", "30.00")
    Lines(project.tree).changed(node_labelled(project.tree, "Fabrication"), quantity="2")
    assert state(api, project, risk.structure_id)["is_up_to_date"] is False
    assert figures(risk) == ("100.00", "30.00")
    answer = rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    assert answer.json()["is_up_to_date"] is True
    risk.risks.reviewed(risk.read(), probability="0.5")
    assert state(api, project, risk.structure_id)["is_up_to_date"] is True
    assert figures(risk) == ("100.00", "50.00")


@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_update_of_one_own_estimate_puts_none_other_out_of_date(
    api: ContractClient, project: Costed
) -> None:
    # « La mise à jour du devis propre d'un risque ne met pas en retard celui d'un autre »: the
    # update of the first writes its provision line again in the main structure, 30 to 15, and the
    # second, updated before it, stays up to date.
    first, second = designating(api, project), adding(api, project)
    reestimated(project)
    assert rebased(api, project, second.structure_id).status_code == 200
    counter = state(api, project, project.tree.structure_id)["lock_version"]
    answer = rebased(api, project, first.structure_id)
    assert answer.status_code == 200, answer.text
    assert state(api, project, project.tree.structure_id)["lock_version"] > counter
    assert provision_line(project)[f"Provision — {first.risk['label']}"] == "15.00"
    assert state(api, project, second.structure_id)["is_up_to_date"] is True
    assert state(api, project, first.structure_id)["is_up_to_date"] is True


# --- What it recomputes and keeps -----------------------------------------------------------------


@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_report_announces_the_severity_and_the_provision_and_writes_nothing(
    api: ContractClient, project: Costed
) -> None:
    # « Une ligne que le devis propre porte à … et que le projet a réestimée … garde [sa valeur]
    # après la mise à jour, et le compte rendu la nomme »: the report of an own estimate is that of
    # a differential — Plans kept, its figures named — and announces the severity recomputed on the
    # project of the day, 700 - 650, and its provision at 30 %; it writes nothing.
    risk = designating(api, project)
    reestimated(project)
    before = held(api, project, risk)
    read = found(api, project, risk.structure_id)
    plans = node_labelled(project.tree, PLANS)
    assert read["differences"] == [
        {
            "change": "kept",
            "target": "estimate_line",
            "lineage_id": plans["lineage_id"],
            "label": PLANS,
            "predecessor_label": None,
            # The coupled columns, kept together.
            "fields": ["resource_role", "hours", "unit_disbursement"],
        }
    ]
    assert read["refusals"] == []
    assert (read["severity"], read["provision_amount"]) == ("50.00", "15.00")
    counters = {each[0]: each[1] for each in before["structures"]}
    assert read["main_structure_lock_version"] == counters[project.tree.structure_id]
    assert read["structure_lock_version"] == counters[risk.structure_id]
    assert held(api, project, risk) == before


@pytest.mark.story("US-3090")
def test_the_update_gives_the_own_estimate_the_start_of_the_main_structure(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] (EP-30, « Tables et migrations »: « La date de début de planning d'un devis propre
    # est celle de la structure principale, recopiée à sa naissance, à sa recomposition et à sa
    # mise à jour »): the main structure moved to another start puts the own estimate out of date;
    # its update gives it that start.
    risk = designating(api, project)
    main = state(api, project, project.tree.structure_id)
    start = f"{YEAR + 1}-01-04"
    moved = api.patch(
        f"/api/v1/projects/{project.project_id}/revisions/{project.revision_id}"
        f"/structures/{project.tree.structure_id}",
        headers=project.stage.manager.headers,
        json={"planning_start_on": start, "lock_version": main["lock_version"]},
    )
    assert moved.status_code == 200, moved.text
    assert state(api, project, risk.structure_id)["is_up_to_date"] is False
    answer = rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    assert answer.json()["planning_start_on"] == start


@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_update_records_what_its_report_announced_the_value_kept(
    api: ContractClient, project: Costed
) -> None:
    # « rebaseCostStructure enregistre la gravité calculée sur le projet du jour, et la ligne de
    # provision en prend le montant dans la même écriture »: the own estimate keeps Plans at 700,
    # its severity is 50, its provision 15, the line of the main structure 15; the main structure
    # is otherwise as it was.
    risk = designating(api, project)
    reestimated(project)
    announced = found(api, project, risk.structure_id)
    main = written_main(project)
    answer = sent(project, risk.structure_id, confirmation(announced))
    assert answer.status_code == 200, answer.text
    assert answer.json()["lock_version"] > announced["structure_lock_version"]
    own = node_labelled(risk.own, PLANS)["estimate_line"]
    assert own["unit_disbursement"] == DESIGNATED
    assert figures(risk) == (announced["severity"], announced["provision_amount"])
    assert provision_line(project) == {f"Provision — {risk.risk['label']}": "15.00"}
    assert written_main(project) == main


@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_report_that_keeps_nothing_and_refuses_nothing_signals_nothing_but_its_severity(
    api: ContractClient, project: Costed
) -> None:
    # « Une mise à jour qui ne signale rien s'applique sans confirmation »: the own estimate that
    # adds a line of 200 receives the re-estimation of Plans, carried; nothing kept, nothing
    # refused — its severity, 200, is announced and is no signal.
    risk = adding(api, project)
    reestimated(project)
    read = found(api, project, risk.structure_id)
    assert [each["change"] for each in read["differences"]] == ["updated"]
    assert read["refusals"] == []
    assert (read["severity"], read["provision_amount"]) == ("200.00", "60.00")
    assert rebased(api, project, risk.structure_id).status_code == 200
    assert node_labelled(risk.own, PLANS)["estimate_line"]["unit_disbursement"] == REESTIMATED
    assert figures(risk) == ("200.00", "60.00")


@pytest.mark.story("US-3090")
def test_the_own_estimate_of_a_dismissed_risk_is_updated_without_a_provision_line(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « elle est offerte sur le devis propre d'un risque identifié ou écarté »: the
    # severity of a dismissed risk is recomputed, 100 to 50; its provision is the one it reads,
    # nought without a reference, and no provision line is written.
    risk = designating(api, project)
    risk.risks.reviewed(risk.read(), state="dismissed")
    assert provision_line(project) == {}
    reestimated(project)
    read = found(api, project, risk.structure_id)
    assert (read["severity"], read["provision_amount"]) == ("50.00", "0.00")
    main = written_main(project)
    assert rebased(api, project, risk.structure_id).status_code == 200
    assert figures(risk) == ("50.00", "0.00")
    assert provision_line(project) == {}
    assert written_main(project) == main


@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_task_the_own_estimate_modifies_and_the_project_removed_stays_as_an_addition(
    api: ContractClient, project: Costed
) -> None:
    # « Une tâche que le devis propre modifie et que le projet a supprimée y figure, après la mise
    # à jour, comme une tâche ajoutée, et le compte rendu la nomme »: Étude, renamed in the own
    # estimate, removed from the main structure, stays there, added, and is named kept.
    risk = declared(api, project, "Étude à reprendre")
    study = node_labelled(risk.own, STUDY)
    risk.own.changed(study, label="Étude reprise")
    main_study = node_labelled(project.tree, STUDY)
    gone = project.tree.api.delete(
        f"{project.tree.path}/nodes/{main_study['node_id']}",
        headers=project.stage.manager.headers,
        params={"lock_version": main_study["lock_version"]},
    )
    assert gone.status_code == 200, gone.text
    read = found(api, project, risk.structure_id)
    assert {(each["change"], each["target"], each["label"]) for each in read["differences"]} >= {
        ("kept", "task", "Étude reprise")
    }
    assert rebased(api, project, risk.structure_id).status_code == 200
    assert node_labelled(risk.own, "Étude reprise")["difference"] == "added"


@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_task_added_after_a_task_the_project_pushed_a_year_is_priced_on_its_new_dates(
    api: ContractClient, project: Costed, costs: Costing
) -> None:
    # « La mise à jour d'un devis propre dont une tâche ajoutée suit une tâche que le projet a
    # repoussée d'un an recalcule sa gravité sur les dates nouvelles, et sa provision la suit »: at
    # 3 % of inflation, the line of 10 hours at 65.00 of the task the own estimate adds after
    # Montage, 650.00 in the year of the rates, is 669.50 once Montage is pushed a year later.
    path = f"/api/v1/projects/{project.project_id}"
    counter = api.get(path, headers=project.stage.manager.headers).json()["lock_version"]
    inflation = {"inflation_rate": "0.03", "lock_version": counter}
    assert api.patch(path, headers=project.stage.manager.headers, json=inflation).status_code == 200
    dates = {"scheduling_mode": "manual"}
    montage = project.tree.made(
        "Montage",
        task={**dates, "start": {"date": f"{YEAR}-12-14"}, "finish": {"date": f"{YEAR}-12-15"}},
    )
    risk = declared(api, project, "Renfort du montage")
    labour = {"label": "Monteurs", "quantity": "1", "resource_role_id": str(costs.role)}
    Lines(risk.own).made(risk.own.made("Renfort"), **labour, hours="10")
    reinforcing, held_montage = (node_labelled(risk.own, each) for each in ("Renfort", "Montage"))
    assert link(risk.own, reinforcing, project.stage.manager, held_montage).status_code == 200
    assert figures(risk) == ("650.00", "195.00")
    pushed = node_labelled(project.tree, "Montage")
    assert pushed["node_id"] == montage["node_id"]
    project.tree.changed(
        pushed, start={"date": f"{YEAR + 1}-12-14"}, finish={"date": f"{YEAR + 1}-12-15"}
    )
    assert figures(risk) == ("650.00", "195.00")
    read = found(api, project, risk.structure_id)
    assert (read["severity"], read["provision_amount"]) == ("669.50", "200.85")
    assert rebased(api, project, risk.structure_id).status_code == 200
    assert figures(risk) == ("669.50", "200.85")


# --- What refuses it ------------------------------------------------------------------------------


def a_loop(project: Costed, risk: Declared) -> None:
    """Make the update close a loop: Réalisation follows Étude in the main, the reverse in it."""
    manager = project.stage.manager
    making = node_labelled(project.tree, "Réalisation")
    assert (
        link(project.tree, making, manager, node_labelled(project.tree, STUDY)).status_code == 200
    )
    study = node_labelled(risk.own, STUDY)
    assert link(risk.own, study, manager, node_labelled(risk.own, "Réalisation")).status_code == 200


@pytest.mark.requirement("WF-RIS-0070-A")
def test_an_update_that_would_leave_a_loop_is_refused_naming_it_and_goes_through_without_it(
    api: ContractClient, project: Costed
) -> None:
    # « Une mise à jour qui laisserait une boucle de liaisons dans le devis propre est refusée et
    # nomme le motif »: the report names it (ReportRefusal), neither severity nor provision being
    # announced; the update is refused by it (422), nothing written; the link removed from the own
    # estimate, it goes through.
    risk = designating(api, project)
    a_loop(project, risk)
    read = found(api, project, risk.structure_id)
    assert [each["code"] for each in read["refusals"]] == ["LINK_CYCLE"]
    assert (read["severity"], read["provision_amount"]) == (None, None)
    before = held(api, project, risk)
    answer = sent(project, risk.structure_id, confirmation(read))
    assert refusal(answer) == (422, "LINK_CYCLE", read["refusals"][0]["params"])
    assert held(api, project, risk) == before
    study = node_labelled(risk.own, STUDY)
    assert link(risk.own, study, project.stage.manager).status_code == 200
    answer = rebased(api, project, risk.structure_id)
    assert answer.status_code == 200, answer.text
    assert answer.json()["is_up_to_date"] is True


@pytest.mark.story("US-3090")
def test_a_counter_changed_since_the_report_is_refused_and_nothing_is_written(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « un compteur changé depuis la lecture, 412 STALE_LOCK_VERSION, rien n'est écrit »:
    # the main structure written since the report; the counter named is the own estimate's.
    risk = designating(api, project)
    reestimated(project)
    read = found(api, project, risk.structure_id)
    project.tree.made("Livraison")
    before = held(api, project, risk)
    answer = sent(project, risk.structure_id, confirmation(read))
    expected = {"expected_lock_version": state(api, project, risk.structure_id)["lock_version"]}
    assert refusal(answer) == (412, "STALE_LOCK_VERSION", expected)
    assert held(api, project, risk) == before


def pruned(project: Costed, risk: Declared) -> None:
    """Prune an own estimate around the service, as a marking does: no base, a revision named."""
    structure_id = UUID(risk.structure_id)
    with project.stage.owner.begin() as connection:
        base = connection.scalar(
            select(CostStructure.id).where(CostStructure.differential_id == structure_id)
        )
        nodes = select(Node.id).where(Node.structure_id == base)
        connection.execute(delete(EstimateLine).where(EstimateLine.node_id.in_(nodes)))
        connection.execute(delete(Task).where(Task.node_id.in_(nodes)))
        connection.execute(
            delete(Node).where(Node.structure_id == base, Node.parent_id.is_not(None))
        )
        connection.execute(delete(Node).where(Node.structure_id == base))
        connection.execute(delete(CostStructure).where(CostStructure.id == base))
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == structure_id)
            .values(pruned_revision_id=project.revision_id)
        )


def consumed(project: Costed, risk: Declared) -> None:
    """Consume an own estimate around the service, as the occurrence of its risk does."""
    with project.stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(risk.structure_id))
            .values(is_merged=True)
        )


@pytest.mark.story("US-3090")
def test_a_pruned_or_consumed_own_estimate_has_no_report_nor_update_its_condition_named(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « sur un devis propre élagué, il est refusé, la condition nommée » ; « refusée par
    # 409 sur celui d'un risque survenu »: own_estimate_whole, risk_not_occurred, for the report and
    # the update alike, before structure_out_of_date; nothing is written.
    whole, gone = designating(api, project), adding(api, project)
    reestimated(project)
    pruned(project, whole)
    consumed(project, gone)
    any_counters = {
        "confirmed": True,
        "main_structure_lock_version": 1,
        "structure_lock_version": 1,
    }
    for risk, condition in ((whole, "own_estimate_whole"), (gone, "risk_not_occurred")):
        before = held(api, project, risk)
        missing = {"missing_condition": condition}
        assert refusal(report(api, project, risk.structure_id)) == (409, REFUSED, missing)
        assert refusal(sent(project, risk.structure_id, any_counters)) == (409, REFUSED, missing)
        assert held(api, project, risk) == before


@pytest.mark.story("US-3090")
def test_an_own_estimate_up_to_date_and_a_background_task_refuse_the_update(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « refusée par 409 … pendant un traitement de fond et sur un devis propre … à jour,
    # la première condition qui manque nommée dans l'ordre du contrat »: structure_out_of_date on an
    # own estimate up to date; no_background_task_running during a marking, before it; nothing is
    # written.
    risk = designating(api, project)
    current = {"missing_condition": "structure_out_of_date"}
    assert refusal(report(api, project, risk.structure_id)) == (409, REFUSED, current)
    reestimated(project)
    read = found(api, project, risk.structure_id)
    started_marking(api, project)
    before = held(api, project, risk)
    running = {"missing_condition": "no_background_task_running"}
    assert refusal(report(api, project, risk.structure_id)) == (409, REFUSED, running)
    assert refusal(sent(project, risk.structure_id, confirmation(read))) == (409, REFUSED, running)
    assert held(api, project, risk) == before


@pytest.mark.story("US-3090")
def test_the_update_of_an_own_estimate_is_refused_on_a_marked_revision_and_a_terminal_project(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090] « refusée par 409 … sur une révision marquée »: revision_draft; on a terminal
    # project, project_not_terminal, first.
    risk = designating(api, project)
    reestimated(project)
    read = found(api, project, risk.structure_id)
    mark(project.stage, project.tree.revision)
    draft = {"missing_condition": "revision_draft"}
    assert refusal(report(api, project, risk.structure_id)) == (409, REFUSED, draft)
    assert refusal(sent(project, risk.structure_id, confirmation(read))) == (409, REFUSED, draft)
    put_in_state(project.stage.owner, str(project.project_id), "completed")
    terminal = {"missing_condition": "project_not_terminal"}
    assert refusal(report(api, project, risk.structure_id)) == (409, REFUSED, terminal)


# --- The conditions and the commands --------------------------------------------------------------

# The update of an own estimate whole and out of date of the current revision, all its conditions
# held.
HELD = RebaseState(
    terminal=False,
    current=True,
    no_task_running=True,
    differential=False,
    out_of_date=True,
    own_estimate=True,
)


@pytest.mark.parametrize(
    ("state_of", "missing"),
    [
        (HELD, []),
        (replace(HELD, out_of_date=False), ["structure_out_of_date"]),
        (replace(HELD, pruned=True), ["own_estimate_whole"]),
        (
            replace(HELD, pruned=True, out_of_date=False),
            ["own_estimate_whole", "structure_out_of_date"],
        ),
        (replace(HELD, consumed=True, pruned=True), ["risk_not_occurred"]),
        (
            replace(HELD, no_task_running=False, consumed=True),
            ["no_background_task_running", "risk_not_occurred"],
        ),
        (replace(HELD, current=False, consumed=True), ["revision_draft"]),
        (replace(HELD, terminal=True), ["project_not_terminal"]),
    ],
)
@pytest.mark.story("US-3090")
def test_the_conditions_of_the_update_of_an_own_estimate_follow_the_order_of_the_contract(
    state_of: RebaseState, missing: list[str]
) -> None:
    # [US-3090] « la première condition qui manque nommée dans l'ordre du contrat »: those of a
    # differential, then risk_not_occurred, own_estimate_whole, and last structure_out_of_date.
    assert rebase_conditions(state_of) == missing


@pytest.mark.story("US-3090")
def test_the_own_estimate_lists_its_update_under_the_entry_of_the_risks() -> None:
    # [US-3090] « la mise à jour d'un devis propre est une saisie des risques, sous leur permission
    # d'écriture »: listed to whoever holds risks.write, not to whoever opens the differentials;
    # lacking own_estimate_whole on a pruned one, structure_out_of_date on one up to date.
    revision = RevisionState(
        marked=False, no_task_running=True, has_tasks_and_lines=True, reference_correctable=True
    )

    def listed_rebase(permissions: tuple[str, ...], own: OwnEstimateUpdate) -> Any:
        commands = dict(
            structure_commands_of(permissions, "contributor", "in_progress", revision, nature=own)
        )
        return commands.get("rebase")

    late = OwnEstimateUpdate(pruned=False, up_to_date=False)
    assert listed_rebase(("risks.write",), late) == ()
    assert listed_rebase(("revisions.write",), late) is None
    assert listed_rebase(("risks.write",), replace(late, pruned=True)) == ("own_estimate_whole",)
    current = replace(late, up_to_date=True)
    assert listed_rebase(("risks.write",), current) == ("structure_out_of_date",)


@pytest.mark.story("US-3090")
def test_the_list_of_the_structures_says_the_update_of_an_own_estimate(
    api: ContractClient, project: Costed
) -> None:
    # [US-3090]: on the own estimate of a risk, its command rebase is listed, unavailable while it
    # is up to date, available once out of date; on a consumed one, it is not listed.
    risk, gone = designating(api, project), adding(api, project)
    commands = {
        each["command"]: each["missing_conditions"]
        for each in state(api, project, risk.structure_id)["available_commands"]
    }
    assert commands["rebase"] == ["structure_out_of_date"]
    reestimated(project)
    consumed(project, gone)
    late = state(api, project, risk.structure_id)["available_commands"]
    assert {"command": "rebase", "is_available": True, "missing_conditions": []} in late
    held_commands = state(api, project, gone.structure_id)["available_commands"]
    assert "rebase" not in {each["command"] for each in held_commands}


# --- The permission -------------------------------------------------------------------------------


@pytest.mark.story("US-3090")
def test_the_update_of_an_own_estimate_is_an_entry_of_the_risks(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # [US-3090] « la mise à jour d'un devis propre est une saisie des risques, sous leur permission
    # d'écriture, et non sous celle de l'ouverture d'un différentiel »: whoever manages the
    # revisions without the risks does not see the report (404) and is refused the update (403
    # PERMISSION_MISSING risks.write, or 404 without reading the risks); whoever reads the risks
    # reads the report; whoever enters them updates it.
    risk = designating(api, project)
    reestimated(project)
    read = found(api, project, risk.structure_id)
    before = held(api, project, risk)
    revisions = contributor_with(project, realm, "revisions.read", "revisions.write")
    assert report(api, project, risk.structure_id, revisions).status_code == 404
    assert sent(project, risk.structure_id, confirmation(read), revisions).status_code == 404
    reader = contributor_with(project, realm, "revisions.read", "revisions.write", "risks.read")
    assert report(api, project, risk.structure_id, reader).json() == read
    refused = sent(project, risk.structure_id, confirmation(read), reader)
    assert refusal(refused) == (403, "PERMISSION_MISSING", {"missing_permission": "risks.write"})
    assert held(api, project, risk) == before
    writer: Person = contributor_with(project, realm, "risks.read", "risks.write")
    answer = sent(project, risk.structure_id, confirmation(read), writer)
    assert answer.status_code == 200, answer.text


@pytest.mark.story("US-3090")
def test_whoever_enters_the_risks_alone_does_not_update_a_differential(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # [US-3090]: the permission is judged by the nature of the structure — a differential keeps
    # that of the opening of a differential.
    opened = api.post(
        f"/api/v1/projects/{project.project_id}/revisions/{project.revision_id}/structures",
        headers=project.stage.manager.headers,
        json={"kind": "amendment", "label": "Avenant 1"},
    )
    assert opened.status_code == 201, opened.text
    amendment = opened.json()["structure_id"]
    reestimated(project)
    read = found(api, project, amendment)
    risky = contributor_with(project, realm, "risks.read", "risks.write")
    assert report(api, project, amendment, risky).status_code == 404
    assert sent(project, amendment, confirmation(read), risky).status_code == 404


# --- The history ----------------------------------------------------------------------------------


@pytest.mark.story("US-3090")
@pytest.mark.requirement("WF-IHM-0110-A")
def test_the_update_is_no_entry_of_the_history_an_entry_before_it_undone_but_on_what_it_wrote(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # « La mise à jour n'est pas annulable »; [US-3090] « une saisie du devis propre faite avant
    # elle s'annule encore, sauf sur ce qu'elle a réglé, où l'annulation est refusée en nommant
    # l'objet »: the stack holds the two entries of the own estimate, not the update; the entry on
    # a task it did not write is undone; the one on Fabrication, the line the update carried a
    # value into, is refused, the line named.
    who = signed_in(project.stage, realm)
    risk = declared(api, project, "Fabrication à revoir")
    line = node_labelled(risk.own, "Fabrication")
    assert Lines(risk.own).change(line, who, quantity="2").status_code == 200
    spared = node_labelled(risk.own, STUDY)
    assert risk.own.change(spared, who, description="Gabarit").status_code == 200
    stacked = [(each.id, each.rank, each.undone) for each in entries(project.stage)]
    assert len(stacked) == 2
    Lines(project.tree).changed(
        node_labelled(project.tree, "Fabrication"), unit_disbursement="450.00"
    )
    assert rebased(api, project, risk.structure_id).status_code == 200
    assert [(each.id, each.rank, each.undone) for each in entries(project.stage)] == stacked
    first = undone(risk.own, who)
    assert first["undone"]["node_ids"] == [spared["node_id"]]
    refused = undo(risk.own, who)
    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] == "UNDO_CONFLICT"
    assert refused.json()["params"]["conflicting_object_id"] == line["node_id"]
