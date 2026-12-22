# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The copy of a revision: its differentials and the own estimates of its risks (US-2550/L3).

A revision created from a marked one takes up every structure of it — the differentials not merged
and the own estimates of the risks identified or dismissed included, with their tasks, their lines
and their lineages — but the differentials already merged, which it does not take up
(WF-REV-0100, E-04, #1758); every table that bears the revision holds as many rows in it as in the
revision marked, the structures not taken up left out (WF-DAT-0010). That a merge and an
occurrence consume a structure for real is proved with US-2560 and US-2620: here a structure is
marked merged around the service.
"""

from datetime import UTC, datetime
from itertools import pairwise
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import on, opened_amendment, structures_path
from estimate_support import Costing, Lines, costing
from nodes_support import Tree, mark, opened
from planning_support import insert_link, insert_task
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risks_support import Costed, costed, declared, material
from sqlalchemy import func, select, text, update

from waterfall.core.estimate.tables import (
    EstimateLine,
    RevisionRate,
)
from waterfall.core.planning.interface import copy_links, copy_structure_nodes
from waterfall.core.planning.tables import Node, Task, TaskLink
from waterfall.core.revisions.interface import RevisionCopy
from waterfall.core.revisions.tables import CostStructure
from waterfall.core.risks.tables import RiskEvaluation
from waterfall.platform.database import utc_now
from waterfall.platform.identifiers import drawn_in_order

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session
    from support import ContractClient

    from waterfall.platform.database import Database


# The instant the drawing of the identifiers is replayed under: the same for both copies.
DRAWN_AT = datetime(2026, 11, 2, tzinfo=UTC)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed(api, stage, costs)


def structures_of(session: Session, revision_id: UUID) -> list[CostStructure]:
    """Read the structures of a revision, in the order of their lineage."""
    return list(
        session.scalars(
            select(CostStructure)
            .where(CostStructure.revision_id == revision_id)
            .order_by(CostStructure.lineage_id)
        )
    )


def counts(session: Session, revision_id: UUID, excluded: list[UUID]) -> dict[str, int]:
    """Count the rows each table that bears a revision holds for it, the structures left out."""
    kept = [each.id for each in structures_of(session, revision_id) if each.id not in excluded]

    def count(table: Any, *criteria: Any) -> int:
        return session.scalar(select(func.count()).select_from(table).where(*criteria)) or 0

    nodes = select(Node.id).where(Node.revision_id == revision_id, Node.structure_id.in_(kept))
    return {
        "cost_structure": len(kept),
        "node": count(Node, Node.revision_id == revision_id, Node.structure_id.in_(kept)),
        "task": count(Task, Task.structure_id.in_(kept)),
        "task_link": count(
            TaskLink, TaskLink.revision_id == revision_id, TaskLink.structure_id.in_(kept)
        ),
        "estimate_line": count(EstimateLine, EstimateLine.node_id.in_(nodes)),
        "risk_evaluation": count(RiskEvaluation, RiskEvaluation.revision_id == revision_id),
        # The images of the calendars, the categories and the roles are kept by the marking of a
        # revision, not copied: only the rates are.
        "revision_rate": count(RevisionRate, RevisionRate.revision_id == revision_id),
    }


@pytest.mark.requirement("WF-REV-0100-A")
def test_a_revision_created_from_a_marked_one_takes_up_its_differentials_and_risks_own_estimates(
    api: ContractClient, project: Costed
) -> None:
    # « une révision créée à partir d'une révision marquée en reprend toutes les structures,
    # différentielles et propres des risques comprises, hors les structures différentielles déjà
    # fusionnées »: the main structure, the differentials not merged, with their tasks, lines and
    # lineages, and the own estimates of the risks, one identified, one dismissed. With each
    # differential not merged, its base, naming its copy, and the rows of each table but those of
    # the merged one (US-3050/L2). The branches, born of one state of the main structure, share
    # one base, which the merged one names too: it is taken up once, for the others (EP-45).
    stage = project.stage
    first = on(project.tree, opened_amendment(api, project, "Avenant 1"))
    second_id = opened_amendment(api, project, "Avenant 2")
    merged_id = opened_amendment(api, project, "Avenant fusionné")
    Lines(first).made(first.made("Essais"), **material(project.costs, "Banc d'essai", "50.00"))
    identified = declared(project)
    dismissed = declared(project, "Fournisseur défaillant")
    with stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure).where(CostStructure.id == UUID(merged_id)).values(is_merged=True)
        )
        connection.execute(
            update(RiskEvaluation)
            .where(RiskEvaluation.risk_id == dismissed.risk_id)
            .values(state="dismissed", provision_node_id=None)
        )
    mark(stage, project.tree.revision)

    created = opened(api, stage)
    new_id = UUID(created["revision_id"])
    with stage.database.transaction() as session:
        marked = structures_of(session, project.revision_id)
        taken = structures_of(session, new_id)
        by_lineage = {each.lineage_id: each for each in taken}
        merged = next(each for each in marked if each.id == UUID(merged_id))
        merged_base = next(each for each in marked if each.id == merged.base_id)
        left = (merged,)
        # Every structure of the revision marked but the one merged is in the new one, under an
        # identifier of its own and its lineage, its label, its kind and its risk; a branch names
        # the copy of its base, the one base of the state they were born of.
        assert len(marked) == 7
        assert len(taken) == 6
        assert (merged.lineage_id in by_lineage, merged_base.lineage_id in by_lineage) == (
            False,
            True,
        )
        assert (
            [each.kind for each in marked].count("base")
            == 1
            == [each.kind for each in taken].count("base")
        )
        lineage_of = {each.id: each.lineage_id for each in (*marked, *taken)}
        for source in marked:
            if source in left:
                continue
            copy = by_lineage[source.lineage_id]
            assert copy.id != source.id
            assert (copy.kind, copy.label, copy.risk_id) == (
                source.kind,
                source.label,
                source.risk_id,
            )
            assert (copy.planning_start_on, copy.is_merged) == (source.planning_start_on, False)
            if source.base_id is not None:
                assert copy.base_id is not None
                named = (lineage_of[copy.base_id], copy.revision_id)
                assert named == (lineage_of[source.base_id], new_id)
        assert {each.kind for each in taken} == {"main", "amendment", "risk", "base"}
        assert {each.risk_id for each in taken if each.kind == "risk"} == {
            identified.risk_id,
            dismissed.risk_id,
        }
        # The nodes of each structure taken up: the lineages of its source, in the same shape.
        for source in marked:
            if source in left:
                continue
            copy = by_lineage[source.lineage_id]
            shapes = [
                sorted(
                    (each.lineage_id, each.kind, each.rank)
                    for each in session.scalars(select(Node).where(Node.structure_id == id_))
                )
                for id_ in (source.id, copy.id)
            ]
            assert shapes[0] == shapes[1]
        # Every table that bears the revision: as many rows as in the revision marked, but those
        # of the structure merged (WF-DAT-0010).
        excluded = [each.id for each in left]
        assert counts(session, new_id, []) == counts(session, project.revision_id, excluded)
    listed_in_new = [
        (each["kind"], each["label"])
        for each in api.get(
            f"{PROJECTS}/{project.project_id}/revisions/{new_id}/structures",
            headers=stage.manager.headers,
        ).json()
    ]
    assert ("amendment", "Avenant fusionné") not in listed_in_new
    assert "base" not in {kind for kind, _ in listed_in_new}
    assert listed_in_new.count(("amendment", "Avenant 1")) == 1
    assert listed_in_new.count(("amendment", "Avenant 2")) == 1
    assert second_id != merged_id


@pytest.mark.requirement("WF-REV-0100-A")
def test_a_differential_taken_up_is_read_against_the_main_structure_as_it_was(
    api: ContractClient, project: Costed
) -> None:
    # The lineages are kept: the differential of the revision created is still the diff with the
    # main structure it was, its additions added and the rest unchanged.
    stage = project.stage
    amendment = on(project.tree, opened_amendment(api, project, "Avenant 1"))
    Lines(amendment).made(amendment.made("Essais"), **material(project.costs, "Banc", "50.00"))
    mark(stage, project.tree.revision)
    created = opened(api, stage)
    copied = Tree(api, stage, created)
    path = structures_path(project).replace(str(project.revision_id), created["revision_id"])
    structures = api.get(path, headers=stage.manager.headers).json()
    (found,) = [each for each in structures if each["kind"] == "amendment"]
    assert found["label"] == "Avenant 1"
    read = on(copied, found["structure_id"]).read().json()
    marks = {
        (each["task"] or each["estimate_line"])["label"]: each["difference"]
        for each in read["items"]
    }
    assert marks == {
        "Étude": "unchanged",
        "Plans": "unchanged",
        "Réalisation": "unchanged",
        "Fabrication": "unchanged",
        "Essais": "added",
        "Banc": "added",
    }


@pytest.mark.story("US-3070")
def test_the_copy_of_the_links_remaps_their_ends_and_structures_and_leaves_out_a_link_cut(
    api: ContractClient, project: Costed
) -> None:
    # The links of two structures copied each under an identifier of its own, their two ends and
    # their structure remapped; the link one of whose tasks is not copied is left out, and so is
    # the link of a structure that is not copied (US-3070/L3, the copy of the links by the link).
    stage = project.stage
    sources = [project.structure_id, UUID(opened_amendment(api, project, "Avenant 1"))]
    targets = [UUID(opened_amendment(api, project, f"Avenant {each}")) for each in (2, 3)]
    other = UUID(opened_amendment(api, project, "Avenant 4"))
    revision_id = project.revision_id
    with stage.owner.begin() as connection:
        rank = 100

        def task(structure_id: UUID) -> UUID:
            nonlocal rank
            rank += 1
            return insert_task(connection, project.project_id, revision_id, structure_id, rank=rank)

        first, second, cut = (task(sources[0]) for _ in range(3))
        third, fourth = task(sources[1]), task(sources[1])
        apart_first, apart_second = task(other), task(other)
        copies = [task(targets[0]), task(targets[0]), task(targets[1]), task(targets[1])]
        links = [
            (sources[0], first, second),
            (sources[0], second, cut),
            (sources[1], third, fourth),
            (other, apart_first, apart_second),
        ]
        for structure_id, predecessor, successor in links:
            connection.execute(
                insert_link(project.project_id, revision_id, structure_id, predecessor, successor)
            )
    nodes = dict(zip((first, second, third, fourth), copies, strict=True))
    structures = dict(zip(sources, targets, strict=True))

    with stage.owner.connect() as connection:
        kept_ids = set(connection.scalars(select(TaskLink.id)))
    with stage.database.transaction() as session:
        copy_links(
            RevisionCopy(
                session, project.project_id, revision_id, revision_id, utc_now(), None, {}
            ),
            nodes,
            structures,
        )
        session.flush()
        copied = list(
            session.scalars(
                select(TaskLink).where(
                    TaskLink.revision_id == revision_id,
                    TaskLink.structure_id.in_(targets),
                    TaskLink.predecessor_id.in_(copies),
                )
            )
        )
        assert {(each.structure_id, each.predecessor_id, each.successor_id) for each in copied} == {
            (targets[0], copies[0], copies[1]),
            (targets[1], copies[2], copies[3]),
        }
        assert len({each.id for each in copied}) == 2
        assert {each.id for each in copied}.isdisjoint(kept_ids)


@pytest.mark.story("US-4780")
def test_the_identifiers_of_a_copied_revision_do_not_depend_on_the_physical_order_of_its_rows(
    api: ContractClient, project: Costed
) -> None:
    # The nodes and the links of the source are read in the order of their identifiers, so that the
    # copies, drawn in that order, take the same identifiers whatever the order the pages hold the
    # rows in (#5060). One structure is copied twice, each time rolled back, under a drawing
    # replayed from 1, the rows of the source laid again in the reverse order between the two
    # copies: the copies are alike.
    stage = project.stage
    source = UUID(opened_amendment(api, project, "Avenant 1"))
    target = UUID(opened_amendment(api, project, "Avenant 2"))
    revision_id = project.revision_id
    with stage.owner.begin() as connection:
        # A differential opened holds the nodes of the main structure already: the ranks of the
        # targets are moved out of the way of the ones the source brings, which they must not meet.
        connection.execute(
            update(Node).where(Node.structure_id == target).values(rank=Node.rank + 1000)
        )
        nodes = [
            insert_task(connection, project.project_id, revision_id, source, rank=100 + each)
            for each in range(6)
        ]
        for predecessor, successor in pairwise(nodes):
            connection.execute(
                insert_link(project.project_id, revision_id, source, predecessor, successor)
            )

    def held_in_pages() -> tuple[list[UUID], list[UUID]]:
        """Read the nodes and the links of the source in the order their pages hold them."""
        with stage.owner.connect() as connection:
            return (
                list(
                    connection.scalars(
                        select(Node.id).where(Node.structure_id == source).order_by(text("ctid"))
                    )
                ),
                list(
                    connection.scalars(
                        select(TaskLink.id)
                        .where(TaskLink.structure_id == source)
                        .order_by(text("ctid"))
                    )
                ),
            )

    def copied() -> tuple[dict[UUID, UUID], dict[tuple[UUID, UUID], UUID]]:
        """Copy the source into a target, the drawing replayed; give its nodes and links copied."""
        with stage.database.transaction() as session, drawn_in_order(DRAWN_AT):
            # The sources are read in the order of the pages, not of an index, unless the copy sorts
            # them: the plan the server chooses on so few rows must not hide the order.
            for setting in ("enable_indexscan", "enable_bitmapscan", "enable_indexonlyscan"):
                session.execute(text(f"SET LOCAL {setting} = off"))
            copy = RevisionCopy(
                session,
                project.project_id,
                revision_id,
                revision_id,
                utc_now(),
                None,
                {source: target},
                within_revision=True,
            )
            copy_structure_nodes(copy)
            session.flush()
            links = {
                (each.predecessor_id, each.successor_id): each.id
                for each in session.scalars(select(TaskLink).where(TaskLink.structure_id == target))
            }
            found = {each: copy.identifiers[each] for each in nodes}, links
            # Rolled back: the second copy draws the same identifiers, the first must not hold them.
            session.rollback()
            return found

    first = copied()
    before = held_in_pages()
    with stage.owner.begin() as connection:
        # An update writes a row again, at the end of its page: in the reverse order of the
        # identifiers, the pages then hold the rows in the reverse order.
        for each in sorted(before[0], reverse=True):
            connection.execute(update(Node).where(Node.id == each).values(rank=Node.rank))
        for each in sorted(before[1], reverse=True):
            connection.execute(
                update(TaskLink).where(TaskLink.id == each).values(lag_value=TaskLink.lag_value)
            )
    assert held_in_pages() != before
    second = copied()

    assert len(first[1]) == len(second[1]) == 5
    assert first == second


@pytest.mark.requirement("WF-REV-0100-A")
def test_a_base_only_the_merged_differential_names_is_not_taken_up_with_it(
    api: ContractClient, project: Costed
) -> None:
    # « les structures différentielles déjà fusionnées » are not taken up, nor the base that only
    # they name (``copy_structures``, EP-45): the revision marked holds it, the next none, while
    # the differential not merged of another state is copied with its own.
    stage = project.stage
    merged_id = opened_amendment(api, project, "Avenant fusionné")
    project.tree.made("Tâche de l'état suivant")
    kept_id = opened_amendment(api, project, "Avenant 2")
    with stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure).where(CostStructure.id == UUID(merged_id)).values(is_merged=True)
        )
    mark(stage, project.tree.revision)
    created = opened(api, stage)
    with stage.database.transaction() as session:
        marked = structures_of(session, project.revision_id)
        taken = structures_of(session, UUID(created["revision_id"]))
        merged_base = next(each.base_id for each in marked if each.id == UUID(merged_id))
        kept_base = next(each.base_id for each in marked if each.id == UUID(kept_id))
        assert merged_base != kept_base
        assert [each.kind for each in marked].count("base") == 2
        assert merged_base in {each.id for each in marked}
        assert [each.kind for each in taken].count("base") == 1
        lineages = {each.lineage_id for each in taken}
        base_lineages = {each.lineage_id: each.id for each in marked if each.kind == "base"}
        kept_lineage = next(each for each, held in base_lineages.items() if held == kept_base)
        merged_lineage = next(each for each, held in base_lineages.items() if held == merged_base)
        assert (kept_lineage in lineages, merged_lineage in lineages) == (True, False)
