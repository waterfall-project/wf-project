# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The instant since which a differential or an own estimate is out of date (US-4230/L2).

« chaque ligne dit son état, « à jour » ou « à actualiser », et, à actualiser, la date depuis
laquelle elle l'est — la date de la première écriture de la structure principale que la ligne n'a
pas reçue » : the service keeps it (``cost_structure.out_of_date_since``, migration ``0068``) and
serves it (``CostStructure.out_of_date_since``, #5975). Three writes alone touch it (EP-42, « Tables
et migrations »): the write of the main structure that puts a structure out of date dates it — a
differential always, an own estimate unless the write is a provision line —, the update clears it,
the copy of a revision takes it up; the recomposition of an own estimate pruned writes none (#6025).

On the project costed at 1 000 (``risks_support.costed``), through the service, as its manager
does; every answer is checked against the contract (``ContractClient``).
"""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import listed, node_labelled, on, opened_amendment, out_of_date
from estimate_support import Costing, Lines, costing
from history_support import undone
from nodes_support import Tree, mark, signed_in
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from rebases_support import rebased
from risk_own_estimate_support import (
    DESIGNATED,
    PLANS,
    adding,
    consumed,
    declared,
    provision_line,
    reestimated,
)
from risks_support import STUDY, Costed, Risks, costed, recomposed
from sqlalchemy import select, update
from test_own_estimates_whole import HOURS, WIRING, designated

from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-4230")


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


def served(project: Costed, structure_id: object, revision_id: object = None) -> dict[str, Any]:
    """Read a structure as the list of its revision serves it, the current one by default."""
    revision = project.revision_id if revision_id is None else revision_id
    path = f"{PROJECTS}/{project.project_id}/revisions/{revision}/structures"
    answer = project.tree.api.get(path, headers=project.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return next(each for each in answer.json() if each["structure_id"] == str(structure_id))


def since(read: dict[str, Any]) -> datetime | None:
    """Give the instant a structure served is out of date since, ``None`` when it says none."""
    value = read["out_of_date_since"]
    return None if value is None else datetime.fromisoformat(value)


def kept(project: Costed, structure_id: object) -> CostStructure:
    """Read the row of a structure, around the service."""
    with project.stage.database.transaction() as session:
        row = session.scalars(
            select(CostStructure).where(CostStructure.id == UUID(str(structure_id)))
        ).one()
        session.expunge(row)
        return row


def scheduled(project: Costed, revision_id: object = None) -> datetime:
    """Read the instant the dates of the main structure of a revision were last computed at.

    The instant of the last write that redated it: ``scheduled_at`` moves with it.
    """
    revision = project.revision_id if revision_id is None else revision_id
    with project.stage.database.transaction() as session:
        found = session.scalar(
            select(CostStructure.scheduled_at).where(
                CostStructure.revision_id == UUID(str(revision)), CostStructure.kind == "main"
            )
        )
    assert found is not None
    return found


def test_a_differential_is_dated_by_the_first_write_of_the_main_structure_it_does_not_receive(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    # « à actualiser, la date depuis laquelle elle l'est — la date de la première écriture de la
    # structure principale que la ligne n'a pas reçue » : none while up to date; the instant of the
    # write that adds a task to the main structure; the same after a second write and after its
    # undoing, which advance the counter of the main structure as writes do.
    amendment = opened_amendment(api, project)
    opened = served(project, amendment)
    assert (opened["is_up_to_date"], opened["out_of_date_since"]) == (True, None)
    project.tree.made("Recette")
    first = scheduled(project)
    late = served(project, amendment)
    assert (late["is_up_to_date"], since(late)) == (False, first)
    assert kept(project, amendment).out_of_date_since == first
    project.tree.made("Mise en service")
    assert scheduled(project) > first
    assert since(served(project, amendment)) == first
    # A write of a project manager whose session of sign-in keeps its history, then its undoing.
    writer = signed_in(project.stage, realm)
    changed = project.tree.change(node_labelled(project.tree, "Recette"), writer, label="Usine")
    assert changed.status_code == 200, changed.text
    undone(project.tree, writer)
    again = served(project, amendment)
    assert (again["is_up_to_date"], since(again)) == (False, first)
    # The main structure says none: it is never out of date.
    main = next(each for each in listed(api, project) if each["kind"] == "main")
    assert main["out_of_date_since"] is None


def test_a_provision_line_dates_a_differential_and_not_an_own_estimate(
    api: ContractClient, project: Costed
) -> None:
    # The write of a provision line, under the frame of the provision, carries the own estimates up
    # to date over to the new counter of the main structure: the own estimate whose risk the line
    # provisions stays up to date, undated; the differential, which did not receive the line, is
    # dated by it. A write of the main structure of its own dates the own estimate then.
    risk = declared(api, project, "Plans à reprendre")
    amendment = opened_amendment(api, project)
    provisions = provision_line(project)
    before = utc_now()
    Lines(risk.own).changed(node_labelled(risk.own, PLANS), unit_disbursement=DESIGNATED)
    after = utc_now()
    assert provision_line(project) != provisions
    own = served(project, risk.structure_id)
    assert (own["is_up_to_date"], own["out_of_date_since"]) == (True, None)
    assert kept(project, risk.structure_id).out_of_date_since is None
    late = served(project, amendment)
    dated = since(late)
    assert late["is_up_to_date"] is False
    assert dated is not None
    assert before <= dated <= after
    before = utc_now()
    reestimated(project)
    after = utc_now()
    own = served(project, risk.structure_id)
    written = since(own)
    assert own["is_up_to_date"] is False
    assert written is not None
    assert before <= written <= after
    assert since(served(project, amendment)) == dated


def test_the_update_of_a_differential_clears_its_date(api: ContractClient, project: Costed) -> None:
    # « Sa mise à jour (rebaseCostStructure) la remet à nul avec l'état » (#5975).
    late = out_of_date(api, project)
    assert since(served(project, late.structure_id)) is not None
    answer = rebased(api, late)
    assert answer.status_code == 200, answer.text
    assert (answer.json()["is_up_to_date"], answer.json()["out_of_date_since"]) == (True, None)
    assert kept(project, late.structure_id).out_of_date_since is None


def test_the_copy_of_a_revision_takes_up_the_date_with_the_state(
    api: ContractClient, project: Costed
) -> None:
    # « la copie d'une révision la reprend avec l'état (createRevision) » : the differential taken
    # up out of date keeps the instant it was out of date since; the one up to date none.
    late = out_of_date(api, project)
    current = opened_amendment(api, project, "Avenant 2")
    dated = since(served(project, late.structure_id))
    assert dated is not None
    mark(project.stage, {"revision_id": str(project.revision_id)})
    opened = Risks(api, project).revision()
    revision = UUID(opened["revision_id"])
    with project.stage.database.transaction() as session:
        copies = {
            row.label: row.id
            for row in session.scalars(
                select(CostStructure).where(
                    CostStructure.revision_id == revision, CostStructure.kind == "amendment"
                )
            )
        }
    taken = served(project, copies["Avenant 1"], revision)
    assert (taken["is_up_to_date"], since(taken)) == (False, dated)
    assert kept(project, copies["Avenant 1"]).out_of_date_since == dated
    fresh = served(project, copies["Avenant 2"], revision)
    assert (fresh["is_up_to_date"], fresh["out_of_date_since"]) == (True, None)
    assert served(project, current)["out_of_date_since"] is None


def _pruned_late(api: ContractClient, project: Costed, *labels: str) -> tuple[Tree, list[str]]:
    """Prune the own estimates of risks by a marking, then put their copies out of date.

    Give the main structure of the next revision, and the own estimates copied there, pruned, out
    of date since the task the main structure received, in the order of ``labels``.
    """
    lineages: list[UUID] = []
    for label in labels:
        risk = Risks(api, project).declared("0.5", label)
        designated(project, on(project.tree, risk["structure_id"]))
        lineages.append(UUID(risk["structure_id"]))
    mark(project.stage, {"revision_id": str(project.revision_id)})
    opened = Risks(api, project).revision()
    with project.stage.database.transaction() as session:
        copies = {
            row.lineage_id: str(row.id)
            for row in session.scalars(
                select(CostStructure).where(
                    CostStructure.revision_id == UUID(opened["revision_id"]),
                    CostStructure.kind == "risk",
                )
            )
        }
    main = Tree(api, project.stage, opened)
    main.made("Recette")
    return main, [copies[each] for each in lineages]


def test_the_recomposition_of_an_own_estimate_pruned_writes_no_date(
    api: ContractClient, project: Costed
) -> None:
    # « La recomposition d'un devis propre élagué n'écrit pas la date » (#5975, #6025): pruned, an
    # own estimate is dated by the write of the main structure it did not receive, and keeps that
    # date once whole; one out of date since before the service kept the date is recomposed out of
    # date without one (``structure_recomposed_late``).
    main, (dated_own, undated_own) = _pruned_late(api, project, "Daté", "Sans date")
    revision = main.revision["revision_id"]
    dated = scheduled(project, revision)
    assert since(served(project, dated_own, revision)) == dated
    with project.stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(undated_own))
            .values(out_of_date_since=None)
        )
    answer = recomposed(api, project, (revision, dated_own))
    assert (answer["is_pruned"], answer["is_up_to_date"], since(answer)) == (False, False, dated)
    answer = recomposed(api, project, (revision, undated_own))
    assert (answer["is_pruned"], answer["is_up_to_date"], since(answer)) == (False, False, None)
    assert kept(project, undated_own).out_of_date_since is None


def _renamed(risks: Risks, risk: dict[str, Any]) -> dict[str, Any]:
    """Rename a risk: its provision line is written again under its label (``rename_provision``)."""
    answer = risks.update(risk, label="Grue à louer")
    assert answer.status_code == 200, answer.text
    return answer.json()


def _reviewed(risks: Risks, risk: dict[str, Any]) -> dict[str, Any]:
    """Review a risk at another probability: the amount of its line moves (``set_provision``)."""
    return risks.reviewed(risk, probability="0.6")


@pytest.mark.parametrize("act", [_renamed, _reviewed], ids=["rename_provision", "review"])
def test_a_write_of_a_provision_line_dates_a_differential_at_the_instant_of_its_act(
    api: ContractClient, project: Costed, act: Any
) -> None:
    # The instant of the act is passed down the signatures to the write of the counter of the main
    # structure: the date is the one the risk bears as its last update, not one read again there.
    risk = adding(api, project)
    amendment = opened_amendment(api, project)
    answered = act(risk.risks, risk.read())
    instant = datetime.fromisoformat(answered["audit"]["updated_at"])
    assert since(served(project, amendment)) == instant
    assert kept(project, amendment).out_of_date_since == instant


def test_a_differential_merged_and_an_own_estimate_consumed_are_served_without_date(
    api: ContractClient, project: Costed
) -> None:
    # « À jour ou à actualiser » is said of a structure still to update: the row of one merged, or
    # consumed, out of date keeps its date, which nothing clears, and its reading says none.
    risk = adding(api, project)
    late = out_of_date(api, project)
    dated = since(served(project, late.structure_id))
    own = since(served(project, risk.structure_id))
    assert dated is not None
    assert own is not None
    with project.stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(late.structure_id))
            .values(is_merged=True)
        )
    consumed(project, risk)
    assert served(project, late.structure_id)["out_of_date_since"] is None
    assert served(project, risk.structure_id)["out_of_date_since"] is None
    assert kept(project, late.structure_id).out_of_date_since == dated
    assert kept(project, risk.structure_id).out_of_date_since == own
