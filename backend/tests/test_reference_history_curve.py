# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The curve of the budget of a project whose reference was corrected, then amended (US-4080/L1).

A project costed (``risks_support.costed``) whose first revisions are marked and designated as the
manager does, and whose amendments are merged for real, each at an instant the test sets: the
history of the references (``reference_history``) is read from the journal and the markings the
merge leaves, and the curve of the budget (``getCostCurve``) is drawn from it. Every answer is
checked against the contract (``ContractClient``).
"""

from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import node_labelled, on
from estimate_support import Lines
from merges_support import client, costed_project, merged, merging_worker, tasks_of
from nodes_support import Tree, mark, opened
from projects_support import PROJECTS, designate, put_in_state
from sqlalchemy import select, update

from waterfall.core.indicators.computing import Basis
from waterfall.core.indicators.curving import earlier_references
from waterfall.core.planning.tables import Node, Task
from waterfall.core.projects.interface import current_day
from waterfall.core.revisions.interface import reference_history
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from risks_support import Costed
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.worker.runner import Worker

# The days after the designations the two amendments are merged: more than a month apart, so in two
# months whatever the day the test runs.
FIRST_AFTER, SECOND_AFTER = timedelta(days=40), timedelta(days=80)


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
def project(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed_project(api, owner, database, realm)


def following(api: ContractClient, project: Costed) -> Costed:
    """Open the next revision of the project; give the project costed as it stands in it."""
    revision = opened(api, project.stage)
    tree = Tree(api, project.stage, revision)
    tasks = {label: node for label, (node, _, _) in tasks_of(project, tree.structure_id).items()}
    return replace(
        project,
        tree=tree,
        lines=Lines(tree),
        revision_id=UUID(revision["revision_id"]),
        structure_id=UUID(tree.structure_id),
        tasks=tasks,
    )


def repriced(structure: Tree, amount: str) -> None:
    """Give the line of the making of a structure another amount, as the manager does."""
    Lines(structure).changed(node_labelled(structure, "Fabrication"), unit_disbursement=amount)


def corrected(api: ContractClient, project: Costed) -> Costed:
    """Designate v2 by mistake, then v3, marked before it and priced otherwise: the correction.

    Give the project as it stands in the revision of v3.
    """
    stretched(project)
    mark(project.stage, {"revision_id": str(project.revision_id)}, "v2.0")
    third = following(api, project)
    repriced(third.tree, "300.00")
    stretched(third)
    mark(project.stage, {"revision_id": str(third.revision_id)}, "v3.0")
    designate(api, project.stage, {"revision_id": str(project.revision_id)})
    designate(api, project.stage, {"revision_id": str(third.revision_id)})
    put_in_state(project.stage.owner, str(project.project_id), "in_progress", code="PRJ-4080")
    return third


def amended(
    api: ContractClient,
    project: Costed,
    worker: Worker,
    monkeypatch: pytest.MonkeyPatch,
    when: tuple[datetime, str],
) -> Costed:
    """Merge for real an amendment, at an instant, that prices the making at an amount: ``when``.

    The revision it marks, and designates, is the one after ``project``'s; give the project as it
    stands in that revision.
    """
    at, amount = when
    current = following(api, project)
    path = f"{PROJECTS}/{project.project_id}/revisions/{current.revision_id}/structures"
    made = api.post(
        path,
        headers=project.stage.manager.headers,
        json={"kind": "amendment", "label": "Avenant"},
    )
    assert made.status_code == 201, made.text
    structure_id = made.json()["structure_id"]
    repriced(on(current.tree, structure_id), amount)
    stretched(current)
    for place in ("waterfall.worker.merge", "waterfall.core.revisions.interface.merge_applying"):
        monkeypatch.setattr(f"{place}.utc_now", lambda: at)
    merged(api, current, worker, structure_id, current.revision_id, name=f"v{amount}")
    return current


def history_of(project: Costed) -> list[tuple[UUID, datetime]]:
    """Read the history of the references of the project."""
    with project.stage.database.transaction() as session:
        return reference_history(session, project.project_id)


def earlier_of(project: Costed) -> tuple[list[date], date | None]:
    """Read the days the references before the last stand from, and the day the last stands from."""
    last = history_of(project)[-1][0]
    basis = Basis(project.project_id, last, last)
    with project.stage.database.transaction() as session:
        earlier, since = earlier_references(session, basis)
    return [each.since for each in earlier], since


def stretched(project: Costed) -> None:
    """Spread every task of the current revision of the project over a year from now.

    Around the service, before the revision is marked: so that the budget of each reference runs
    through the months of the merges, a task of the costed project being a day long.
    """
    with project.stage.owner.begin() as connection:
        connection.execute(
            update(Task)
            .where(Task.node_id.in_(select(Node.id).where(Node.revision_id == project.revision_id)))
            .values(finish_date=utc_now().date() + timedelta(days=365))
        )


def budget_steps(api: ContractClient, project: Costed) -> list[tuple[str, str]]:
    """Read the steps of the budget the curve of the project draws: their day and their cause."""
    path = f"{PROJECTS}/{project.project_id}/indicators/cost-curve"
    answer = api.get(path, headers=project.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    body: dict[str, Any] = answer.json()
    return [(each["date"], each["cause"]) for each in body["steps"]]


def month_end(day: datetime) -> str:
    """Give the last day of the month of an instant, as the curve dates its steps."""
    following_month = (day.replace(day=1) + timedelta(days=32)).replace(day=1)
    return (following_month - timedelta(days=1)).date().isoformat()


@pytest.mark.requirement("WF-IND-0100-A")
def test_the_budget_of_v3_replacing_v2_designated_by_mistake_is_drawn_without_a_step(
    api: ContractClient, project: Costed
) -> None:
    # « Un projet dont l'offre v2, désignée par erreur, est remplacée par v3 avant tout coût réel
    # présente la courbe du budget de v3 seule, sans marche. » v2 and v3 are priced otherwise: a
    # curve that kept v2 as an earlier reference would step from one to the other.
    third = corrected(api, project)
    assert [revision_id for revision_id, _ in history_of(third)] == [third.revision_id]
    assert earlier_of(third) == ([], None)
    assert budget_steps(api, third) == []


@pytest.mark.requirement("WF-IND-0100-A")
def test_an_amendment_merged_after_the_correction_is_the_only_step_at_the_month_of_its_merge(
    api: ContractClient, project: Costed, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « Une marche par avenant, au mois de sa fusion. » The merge marks and designates at once: the
    # marking of the amendment is the instant of its designation in the journal, which the strict
    # comparison of the history relies on.
    third = corrected(api, project)
    at = utc_now() + FIRST_AFTER
    amendment = amended(api, third, worker, monkeypatch, (at, "200.00"))
    history = history_of(amendment)
    assert history == [(third.revision_id, history[0][1]), (amendment.revision_id, at)]
    assert earlier_of(amendment) == ([current_day(history[0][1])], current_day(at))
    assert budget_steps(api, amendment) == [(month_end(at), "amendment")]


@pytest.mark.requirement("WF-IND-0100-A")
def test_two_amendments_merged_are_two_steps_each_at_the_month_of_its_merge(
    api: ContractClient, project: Costed, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « Une marche par avenant, au mois de sa fusion. » Two amendments, more than a month apart.
    third = corrected(api, project)
    first_at = utc_now() + FIRST_AFTER
    second_at = utc_now() + SECOND_AFTER
    first = amended(api, third, worker, monkeypatch, (first_at, "200.00"))
    second = amended(api, first, worker, monkeypatch, (second_at, "100.00"))
    history = history_of(second)
    assert history[1:] == [(first.revision_id, first_at), (second.revision_id, second_at)]
    earlier, since = earlier_of(second)
    assert (len(earlier), earlier[1], since) == (2, current_day(first_at), current_day(second_at))
    assert budget_steps(api, second) == [
        (month_end(first_at), "amendment"),
        (month_end(second_at), "amendment"),
    ]
