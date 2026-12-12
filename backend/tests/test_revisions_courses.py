# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The course of the differentials at the history of the revisions (US-4250/L1, WF-REV-0070).

``listRevisions`` and ``getRevision`` give each revision the differentials it carries, and, on the
revision a differential was deleted from, the mention of its abandonment, computed at the reading
from the structures by their lineage (``differential_courses``). Here on a project of the service,
the revisions marked by the transaction of the worker and a merge written around the service, as
``test_amendments_copy`` does; the merge and the abandonment of the witness, against the examples of
the contract, are in ``test_witness_courses``.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import opened_amendment, structures_path
from estimate_support import Costing, costing
from nodes_support import mark, opened
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risks_support import Costed, costed, declared
from sqlalchemy import select, update

from waterfall.core.revisions.interface import differential_courses
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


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


def history(api: ContractClient, project: Costed) -> dict[str, list[dict[str, Any]]]:
    """List the revisions of the project as its manager does: the differentials of each, by id."""
    answer = api.get(
        f"{PROJECTS}/{project.project_id}/revisions", headers=project.stage.manager.headers
    )
    assert answer.status_code == 200, answer.text
    return {each["revision_id"]: each["differentials"] for each in answer.json()["items"]}


def read_one(api: ContractClient, project: Costed, revision_id: str) -> list[dict[str, Any]]:
    """Read a revision of the project as its manager does (``getRevision``): its differentials."""
    path = f"{PROJECTS}/{project.project_id}/revisions/{revision_id}"
    answer = api.get(path, headers=project.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()["differentials"]


def deleted(api: ContractClient, project: Costed, revision_id: str, structure_id: str) -> None:
    """Delete a differential from the current revision, as the manager does, at its counter."""
    path = f"{PROJECTS}/{project.project_id}/revisions/{revision_id}/structures/{structure_id}"
    with project.stage.database.transaction() as session:
        counter = session.scalar(
            select(CostStructure.lock_version).where(CostStructure.id == UUID(structure_id))
        )
    answer = api.delete(
        path, headers=project.stage.manager.headers, params={"lock_version": counter}
    )
    assert answer.status_code == 204, answer.text


def opened_amendment_in(api: ContractClient, project: Costed, revision_id: str, label: str) -> str:
    """Open a differential in a current revision of the project other than its first one."""
    path = structures_path(project).replace(str(project.revision_id), revision_id)
    body = {"kind": "amendment", "label": label}
    answer = api.post(path, headers=project.stage.manager.headers, json=body)
    assert answer.status_code == 201, answer.text
    return answer.json()["structure_id"]


def copy_of(project: Costed, revision_id: str, lineage_id: str) -> str:
    """Give the structure of a lineage in a revision."""
    with project.stage.database.transaction() as session:
        found = session.scalar(
            select(CostStructure.id).where(
                CostStructure.revision_id == UUID(revision_id),
                CostStructure.lineage_id == UUID(lineage_id),
            )
        )
    assert found is not None
    return str(found)


def mention(
    lineage: str, structure: str | None, label: str, course: tuple[str, str, str | None]
) -> dict[str, Any]:
    """Write a differential as a revision of the contract carries it.

    ``course`` the revision of its creation, its outcome in the revision, the end of its course.
    """
    created, outcome, ended = course
    return {
        "lineage_id": lineage,
        "structure_id": structure,
        "label": label,
        "created_revision_id": created,
        "outcome": outcome,
        "ended_revision_id": ended,
    }


@pytest.mark.requirement("WF-REV-0070-A")
def test_a_differential_created_taken_up_then_merged_is_at_the_history_of_each_revision(
    api: ContractClient, project: Costed
) -> None:
    # « Un différentiel créé dans une révision, repris par la suivante puis fusionné figure à
    # l'historique de chacune de ces révisions, avec la révision de sa création et celle de sa
    # fusion » — read revision by revision (#6025, point 2): carried on the first, merged on the
    # second, the revision of its merge named on both. The current revision gives them too, a
    # differential it carries not ended; ``getRevision`` as ``listRevisions``. The differentials of
    # a revision come in the order of their labels.
    stage = project.stage
    first = str(project.revision_id)
    lineage = opened_amendment(api, project, "Avenant B")
    other = opened_amendment(api, project, "Avenant A")
    current = history(api, project)[first]
    assert current == [
        mention(other, other, "Avenant A", (first, "carried", None)),
        mention(lineage, lineage, "Avenant B", (first, "carried", None)),
    ]
    assert read_one(api, project, first) == current
    mark(stage, {"revision_id": first})

    second = opened(api, stage)["revision_id"]
    taken = copy_of(project, second, lineage)
    with stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure).where(CostStructure.id == UUID(taken)).values(is_merged=True)
        )
    mark(stage, {"revision_id": second}, "v2.0")

    read = history(api, project)
    other_copy = copy_of(project, second, other)
    assert read[first] == [
        mention(other, other, "Avenant A", (first, "carried", None)),
        mention(lineage, lineage, "Avenant B", (first, "carried", second)),
    ]
    assert read[second] == [
        mention(other, other_copy, "Avenant A", (first, "carried", None)),
        mention(lineage, taken, "Avenant B", (first, "merged", second)),
    ]
    assert read_one(api, project, first) == read[first]
    assert read_one(api, project, second) == read[second]
    # Merged, it is not taken up by the next revision, which carries the other one alone.
    third = opened(api, stage)["revision_id"]
    assert history(api, project)[third] == [
        mention(other, copy_of(project, third, other), "Avenant A", (first, "carried", None))
    ]


@pytest.mark.requirement("WF-REV-0070-A")
def test_a_differential_abandoned_is_at_the_history_up_to_the_last_marked_revision_carrying_it(
    api: ContractClient, project: Costed
) -> None:
    # « un différentiel abandonné y figure jusqu'à la dernière révision marquée qui le portait »:
    # deleted from the current revision, it is named abandoned there, without structure and under
    # its last label, and the marked revisions that carried it name that revision as its end. The
    # mention stays once that revision is marked in turn.
    stage = project.stage
    first = str(project.revision_id)
    lineage = opened_amendment(api, project, "Avenant 1")
    mark(stage, {"revision_id": first})
    second = opened(api, stage)["revision_id"]
    mark(stage, {"revision_id": second}, "v2.0")
    third = opened(api, stage)["revision_id"]
    deleted(api, project, third, copy_of(project, third, lineage))

    read = history(api, project)
    assert read[first] == [mention(lineage, lineage, "Avenant 1", (first, "carried", third))]
    taken = copy_of(project, second, lineage)
    assert read[second] == [mention(lineage, taken, "Avenant 1", (first, "carried", third))]
    assert read[third] == [mention(lineage, None, "Avenant 1", (first, "abandoned", third))]
    mark(stage, {"revision_id": third}, "v3.0")
    assert history(api, project)[third] == read[third]
    # The revision after the one it was abandoned in does not name it any more.
    fourth = opened(api, stage)["revision_id"]
    assert history(api, project)[fourth] == []


@pytest.mark.story("US-4250")
def test_a_differential_abandoned_where_it_was_born_before_any_marking_is_nowhere(
    api: ContractClient, project: Costed
) -> None:
    # « abandonné dans la révision où il est né, avant tout marquage, il ne figure nulle part »:
    # deleted from the revision of its creation, it leaves no row, and no revision names it.
    stage = project.stage
    first = str(project.revision_id)
    gone = opened_amendment(api, project, "Avenant abandonné")
    kept = opened_amendment(api, project, "Avenant gardé")
    deleted(api, project, first, gone)
    assert history(api, project)[first] == [
        mention(kept, kept, "Avenant gardé", (first, "carried", None))
    ]
    mark(stage, {"revision_id": first})
    second = opened(api, stage)["revision_id"]
    born = opened_amendment_in(api, project, second, "Avenant né en v2")
    deleted(api, project, second, born)
    read = history(api, project)
    assert all(each["lineage_id"] not in {gone, born} for ds in read.values() for each in ds)
    assert [each["lineage_id"] for each in read[second]] == [kept]


@pytest.mark.story("US-4250")
def test_the_abandonment_of_a_whole_revision_abandons_no_differential(
    api: ContractClient, project: Costed
) -> None:
    # The decision of the contract (#5976): the last marked revision carries it still, not ended,
    # and the next revision takes it up. Deleted from a current revision then abandoned whole, the
    # mention of its abandonment goes with the revision.
    stage = project.stage
    first = str(project.revision_id)
    lineage = opened_amendment(api, project, "Avenant 1")
    mark(stage, {"revision_id": first})
    second = opened(api, stage)
    deleted(api, project, second["revision_id"], copy_of(project, second["revision_id"], lineage))
    assert history(api, project)[first][0]["ended_revision_id"] == second["revision_id"]
    path = f"{PROJECTS}/{project.project_id}/revisions/{second['revision_id']}"
    held = api.get(path, headers=stage.manager.headers).json()["lock_version"]
    answer = api.delete(path, headers=stage.manager.headers, params={"lock_version": held})
    assert answer.status_code == 204, answer.text

    read = history(api, project)
    assert read == {first: [mention(lineage, lineage, "Avenant 1", (first, "carried", None))]}
    third = opened(api, stage)["revision_id"]
    taken = copy_of(project, third, lineage)
    assert history(api, project)[third] == [
        mention(lineage, taken, "Avenant 1", (first, "carried", None))
    ]


@pytest.mark.story("US-4250")
def test_the_courses_name_the_differentials_alone_not_the_own_estimates_of_the_risks(
    api: ContractClient, project: Costed
) -> None:
    # Only the differentials of kind ``amendment``: the own estimate of a risk is read with the
    # risks, the main structure and the bases of the differentials are never named, and a revision
    # that carries no differential is absent from the reading.
    stage = project.stage
    declared(project)
    with stage.database.transaction() as session:
        assert differential_courses(session, project.project_id) == {}
    lineage = UUID(opened_amendment(api, project, "Avenant 1"))
    with stage.database.transaction() as session:
        courses = differential_courses(session, project.project_id)
    assert list(courses) == [project.revision_id]
    assert [each.lineage_id for each in courses[project.revision_id]] == [lineage]
