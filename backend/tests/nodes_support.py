# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the tree of the tasks share (US-1380/L2): a structure, its writes, refusals.

The main structure of the current revision of a project, its planning started on a Monday, read
and written through the service as its manager does by default; the refusals read back, a
contributor whose token carries a session of sign-in, the entries of the history, a state put
around the service as US-1410 will, a revision marked as the worker marks it, a reference and its
passage In progress dated at a set day.
"""

from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from access_rows import role
from opening_support import opened_revision
from planning_support import DAY
from project_rows import STAMP, risk_row, structure_row
from projects_support import MANAGING, PROJECTS, Person, Scene, contribute
from realm import KEY
from sqlalchemy import case, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from support import bearer, raw_account

from waterfall.core.access_roles.tables import UserAccessRole
from waterfall.core.cost_settings.tables import CostCategory
from waterfall.core.history.tables import UndoEntry
from waterfall.core.planning.tables import Node, Task, TrackingEntry
from waterfall.core.projects.tables import OrderItem, ProjectStateTransition, WorkPackage
from waterfall.core.revisions.interface import mark_revision
from waterfall.core.revisions.tables import CostStructure
from waterfall.core.risks.tables import Risk, RiskEvaluation
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from collections.abc import Generator

    from realm import TestRealm
    from support import ContractClient


CONSULT = "planning.read"
CHANGE = "planning.write"
# The Friday after the Monday the structures of these tests start their planning on, a Saturday,
# and the following Monday.
FRIDAY = DAY + timedelta(days=4)
SATURDAY = DAY + timedelta(days=5)
NEXT_MONDAY = DAY + timedelta(days=7)
SESSION = "office"


class Tree:
    """The main structure of the current revision of the project of a stage, and its writes."""

    def __init__(self, api: ContractClient, stage: Scene, revision: dict[str, Any]) -> None:
        """Read the main structure of the revision, and start its planning on a Monday."""
        self.api = api
        self.stage = stage
        self.revision = revision
        base = f"{PROJECTS}/{stage.project['project_id']}/revisions/{revision['revision_id']}"
        listed = api.get(f"{base}/structures", headers=stage.manager.headers)
        assert listed.status_code == 200, listed.text
        self.structure_id = listed.json()[0]["structure_id"]
        self.path = f"{base}/structures/{self.structure_id}"
        with stage.owner.begin() as connection:
            connection.execute(
                update(CostStructure)
                .where(CostStructure.id == UUID(self.structure_id))
                .values(planning_start_on=DAY)
            )
        self.created_at = scheduled_at(self)

    def create(self, label: str, who: Person | None = None, **body: Any) -> Any:
        """Ask for a task, as the manager does by default; give the answer."""
        task = {"label": label, **body.pop("task", {})}
        sent = {"kind": "task", "parent_id": None, "task": task, **body}
        headers = (who or self.stage.manager).headers
        return self.api.post(f"{self.path}/nodes", headers=headers, json=sent)

    def made(self, label: str, **body: Any) -> dict[str, Any]:
        """Create a task that must be created; give the node created."""
        answer = self.create(label, **body)
        assert answer.status_code == 201, answer.text
        return answer.json()["nodes"][0]

    def change(self, node: dict[str, Any], who: Person | None = None, **body: Any) -> Any:
        """Change the facet of a task at the counter read; give the answer."""
        sent = {"lock_version": node["lock_version"], **body}
        headers = (who or self.stage.manager).headers
        path = f"{self.path}/nodes/{node['node_id']}/task"
        return self.api.patch(path, headers=headers, json=sent)

    def changed(self, node: dict[str, Any], **body: Any) -> dict[str, Any]:
        """Change a task that must be changed; give what is answered."""
        answer = self.change(node, **body)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def read(self, query: str = "", who: Person | None = None) -> Any:
        """Read the structure with a query; give the answer."""
        headers = (who or self.stage.manager).headers
        return self.api.get(f"{self.path}/nodes{query}", headers=headers)

    def items(self, query: str = "") -> list[dict[str, Any]]:
        """Read the nodes the query retains, in their order."""
        answer = self.read(query)
        assert answer.status_code == 200, answer.text
        return answer.json()["items"]

    def labels(self, query: str = "") -> list[str]:
        """Read the labels of the tasks the query retains, in their order."""
        return [item["task"]["label"] for item in self.items(query)]

    def node(self, node_id: str) -> dict[str, Any]:
        """Read a node of the structure as the reading gives it."""
        return next(item for item in self.items() if item["node_id"] == node_id)


def starts_in_november(tree: Tree, year: int) -> None:
    """Start the planning on the first Monday of November of a year, before any task is made.

    Thirty days of three a week from there cross into the next year, and thirty days of five do
    not, whatever the year: a ``Tree`` starts on ``DAY``, a fixed date, which leaves the year of
    the revisions behind (#7847).
    """
    first = date(year, 11, 1)
    monday = first + timedelta(days=-first.weekday() % 7)
    with tree.stage.owner.begin() as connection:
        structure = CostStructure.id == UUID(tree.structure_id)
        connection.execute(update(CostStructure).where(structure).values(planning_start_on=monday))


def scheduled_at(tree: Tree) -> datetime:
    """Read the instant the dates of the structure were last computed."""
    with tree.stage.database.transaction() as session:
        found = session.scalar(
            select(CostStructure.scheduled_at).where(CostStructure.id == UUID(tree.structure_id))
        )
    assert found is not None
    return found


def opened(api: ContractClient, stage: Scene) -> dict[str, Any]:
    """Open the current revision of the project of the stage, as its manager does."""
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions"
    return opened_revision(api, path, stage.manager.headers)


def lotted(tree: Tree, *packages: tuple[str, list[tuple[str, list[str]]]]) -> None:
    """Write the work breakdown of the project: packages of items of deliverables, by label."""
    path = f"{PROJECTS}/{tree.stage.project['project_id']}/work-breakdown"
    headers = tree.stage.manager.headers
    read = tree.api.get(path, headers=headers).json()
    sent = [
        {
            "label": label,
            "order_items": [
                {"label": item, "deliverables": [{"label": each} for each in deliverables]}
                for item, deliverables in items
            ],
        }
        for label, items in packages
    ]
    answer = tree.api.put(
        path, headers=headers, json={"work_packages": sent, "lock_version": read["lock_version"]}
    )
    assert answer.status_code == 200, answer.text


def refusal(answer: Any) -> tuple[int, str, dict[str, Any]]:
    """Give the status, the code and the parameters of a refusal."""
    body = answer.json()
    return answer.status_code, body["code"], body.get("params", {})


def faults(answer: Any) -> list[tuple[str, str, dict[str, Any]]]:
    """Give the fields a refusal of 422 names, each with its code and its parameters."""
    assert answer.status_code == 422, answer.text
    return [
        (each["pointer"], each["code"], each.get("params", {})) for each in answer.json()["fields"]
    ]


def instant(day: date, hours: str) -> dict[str, str]:
    """Write an instant of work as the contract reads it."""
    return {"date": day.isoformat(), "hours": hours}


def signed_in(
    stage: Scene,
    realm: TestRealm,
    permissions: tuple[str, ...] = MANAGING,
    kind: str = "contributor",
) -> Person:
    """Write a contributor of the project whose token carries a session of sign-in (``sid``).

    The role it holds carries ``permissions``, those of a project manager by default; ``kind`` its
    quality on the project.
    """
    account = raw_account(email=f"{uuid4().hex}@example.org", first_name="Léa")
    held = role(stage.database, f"Rôle {uuid4().hex}", permissions=permissions)
    with stage.database.transaction() as session:
        session.execute(insert(UserAccount).values(**account))
        session.execute(
            insert(UserAccessRole).values(user_account_id=account["id"], access_role_id=held)
        )
    token = realm.token(str(account["idp_subject"]), KEY, claims={"sid": SESSION})
    who = Person(bearer(token), UUID(str(account["id"])))
    contribute(stage.database, stage.project["project_id"], who, kind)
    return who


def entries(stage: Scene) -> list[UndoEntry]:
    """Read the entries of the history, in the order of their stack."""
    with stage.database.transaction() as session:
        found = session.scalars(select(UndoEntry).order_by(UndoEntry.rank)).all()
        session.expunge_all()
        return list(found)


def set_progress(stage: Scene, node_id: str, progress: str, on: date) -> None:
    """Put a task in a state around the service, as US-1410 will."""
    completed = on if progress == "completed" else None
    with stage.owner.begin() as connection:
        connection.execute(
            update(Task)
            .where(Task.node_id == UUID(node_id))
            .values(progress=progress, started_on=on, completed_on=completed)
        )


def mark(stage: Scene, revision: dict[str, Any], label: str = "v1.0") -> None:
    """Mark a revision by the transaction of the worker (US-0970), under a label of the project."""
    with (
        logging_context(correlation_id="marking"),
        Session(stage.owner) as session,
        session.begin(),
    ):
        marked = UUID(revision["revision_id"])
        mark_revision(session, marked, label, None, Act(None, utc_now()))


@contextmanager
def referencing_on(stage: Scene, day: date) -> Generator[None]:
    """Date at ``day`` the reference written within and the passage In progress, on any day run.

    A new revision opens from the last marked one: a reference marked at the real instant, once
    past the day of the first review, would be the one the next reviews open from, without what
    the earlier ones recorded (#7883). ``mark`` dates it at nine. On the way out, the passage is
    dated a minute later, so the reference stays no review and the markings after it are reviews.
    The transitions before the passage, the creation included, are dated a minute before nine, so
    that the passage stays the last of the project.
    """
    at = datetime(day.year, day.month, day.day, 9, 0, tzinfo=UTC)
    minute = timedelta(minutes=1)
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(f"{__name__}.utc_now", lambda: at)
        yield
    passage = ProjectStateTransition.to_state == "in_progress"
    with stage.owner.begin() as connection:
        connection.execute(
            update(ProjectStateTransition)
            .where(ProjectStateTransition.project_id == UUID(stage.project["project_id"]))
            .values(occurred_at=case((passage, at + minute), else_=at - minute))
        )


def put_facts(stage: Scene, node_id: str, **facts: object) -> None:
    """Put columns of the facet of a task around the service, as the engine and US-1410 will."""
    with stage.owner.begin() as connection:
        connection.execute(update(Task).where(Task.node_id == UUID(node_id)).values(**facts))


def put_risk(stage: Scene, node_id: str, risk_id: UUID) -> None:
    """Make a node come from the occurrence of a risk, around the service, as US-2620 will.

    The risk is written in the project of the stage first if it is not there yet: the node names
    it by its key (EP-08).
    """
    project_id = UUID(stage.project["project_id"])
    with stage.owner.begin() as connection:
        connection.execute(
            pg_insert(Risk)
            .values(**risk_row(project_id, id=risk_id))
            .on_conflict_do_nothing(index_elements=[Risk.id])
        )
        connection.execute(
            update(Node).where(Node.id == UUID(node_id)).values(origin_risk_id=risk_id)
        )


def put_occurred_risk(stage: Scene, node_id: str, risk_id: UUID) -> None:
    """Make a node come from a risk that occurred in the revision of the node, around the service.

    What ``put_risk`` does, and the risk is evaluated occurred there — at a cost of nought, its own
    estimate an empty structure of the revision — as the filters of the origin name only the risks
    that occurred (``UNKNOWN_RISK``).
    """
    put_risk(stage, node_id, risk_id)
    project_id = UUID(stage.project["project_id"])
    with stage.owner.begin() as connection:
        revision_id = connection.scalar(select(Node.revision_id).where(Node.id == UUID(node_id)))
        assert revision_id is not None
        category = connection.scalar(select(CostCategory.id).limit(1))
        structure = structure_row(
            project_id, revision_id, kind="risk", risk_id=risk_id, is_merged=True
        )
        connection.execute(insert(CostStructure).values(**structure))
        connection.execute(
            insert(RiskEvaluation).values(
                project_id=project_id,
                risk_id=risk_id,
                revision_id=revision_id,
                probability=0,
                state="occurred",
                structure_id=structure["id"],
                provision_cost_category_id=category,
                occurrence_cost=0,
                occurrence_frozen_cost=0,
                **STAMP,
            )
        )


def work_breakdown(stage: Scene) -> tuple[UUID, UUID]:
    """Write a work package and an order item of the project of a stage; give their identifiers."""
    package, item = uuid4(), uuid4()
    element = {"project_id": UUID(stage.project["project_id"]), **STAMP}
    with stage.owner.begin() as connection:
        # The project holds a bare work package at the position 0 already.
        connection.execute(
            insert(WorkPackage).values(id=package, label="Lot", position=1, **element)
        )
        connection.execute(
            insert(OrderItem).values(
                id=item, work_package_id=package, label="Poste", position=0, **element
            )
        )
    return package, item


def inscribed(stage: Scene, node: dict[str, Any], timeline_id: str) -> None:
    """Inscribe the lineage of a task to a timeline."""
    with stage.database.transaction() as session:
        session.execute(
            insert(TrackingEntry).values(
                id=uuid4(),
                project_id=UUID(stage.project["project_id"]),
                lineage_id=UUID(node["lineage_id"]),
                kind="timeline",
                timeline_id=UUID(timeline_id),
                **STAMP,
            )
        )


def inscribed_lineages(stage: Scene) -> set[UUID]:
    """Read the lineages the project has inscriptions for."""
    with stage.database.transaction() as session:
        return set(
            session.scalars(
                select(TrackingEntry.lineage_id).where(
                    TrackingEntry.project_id == UUID(stage.project["project_id"])
                )
            )
        )
