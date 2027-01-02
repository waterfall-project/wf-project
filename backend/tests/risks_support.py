# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the amendments and the risks share (EP-08, "Les tests du back").

The rows of the risks written around the service — the evaluation of a risk in a revision, a
review, a share of the reserve, the risk itself being ``project_rows``' (``risk_row``), which the
nodes name —, each valid unless a test changes it; and the three fabrics every lot of the back
starts from, so that none builds its own (US-2550/L1): a project costed at 1 000 through the
service (``costed``), a risk of severity 200 at 30 % declared in it (``declared``), and a
differential of its current revision (``differential``).
Until the stories that serve them, the risk and the differential are written around the service,
by the owner of the tables, as the rows the service will write: the risk with its own estimate, a
task bearing a line of 200, its evaluation identified, and its provision line of 60 in the main
structure, under the first task of the first level, of the category of provision the installation
is delivered with (WF-RIS-0010). A lot that serves one may write it through the service here,
leaving its result unchanged. A helper several test modules read lives here, never in one of them:
the risks through the service (``Risks``), which the tests of the provision (US-2580) write with;
the recomposition of an own estimate a marking pruned (``recompose``, ``recomposed``,
``recomposed_all``, US-3070/L5), which a parcours asks before it writes the own estimate, reviews
its risk or lets it occur in the revision that follows the marking, as the screen does when it
opens the grid of the own estimate.
"""

import time
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from estimate_support import YEAR, Costing, Lines
from nodes_support import Tree, opened
from opening_support import opened_revision
from planning_support import insert_task, node_row
from project_rows import AT, STAMP, base_row, risk_row, structure_row
from projects_support import PROJECTS
from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError

from waterfall.core.cost_settings.interface import (
    CostCategoryDraft,
    CostTypeDraft,
    create_cost_category,
    create_cost_type,
    set_cost_category_activation,
)
from waterfall.core.cost_settings.tables import CostCategory, CostType
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node
from waterfall.core.revisions.tables import CostStructure
from waterfall.core.risks.tables import Risk, RiskEvaluation
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from projects_support import Person, Scene
    from sqlalchemy.engine import Connection
    from support import ContractClient

# The figures of the fabrics: the estimate of the project, the severity of the risk, its
# probability, and the provision they give (WF-RIS-0010).
ESTIMATE = Decimal("1000.00")
SEVERITY = Decimal("200.00")
PROBABILITY = Decimal("0.30")
PROVISION = Decimal("60.00")
# The two tasks of the project costed, each with its line of material and its amount.
STUDY, MAKING = "Étude", "Réalisation"
# The label of the risk the tests of the provision declare.
RISK_LABEL = "Indisponibilité de la grue de levage"
COSTED = ((STUDY, "Plans", "600.00"), (MAKING, "Fabrication", "400.00"))


# --- The rows, around the service ----------------------------------------------------------------

# The statements a reading of the risks sends at most, whatever the number of its risks (#4013): the
# cost measured of each, 34, 23 and 24, and two of margin for the matrix and the detail. The
# register's are the exact counts, without a margin, of the two scenarios its test names: one risk
# in five occurred and no reference, 36 (the epic's 37 less the read of the main structure that the
# base of the severity and the lines of an occurrence share, #5872); a reference designated and no
# risk occurred, 28, where the base reads the structure of the reference once and the shares, which
# no identified risk reads, are not read (US-5750). Each has one more since, the read of the
# withdrawal of the client, once a request (``user_client_closure``, US-5280): 37 and 29. A
# statement more is a read more: it is found, not allowed.
MOST_STATEMENTS_OF_REGISTER = {"occurred": 37, "referenced": 29}
MOST_STATEMENTS_OF_MATRIX = 25
MOST_STATEMENTS_OF_DETAIL = 26


def evaluation_row(
    project_id: UUID,
    risk_id: UUID,
    structure: tuple[UUID, UUID],
    category_id: UUID,
    **overrides: object,
) -> dict[str, object]:
    """Give the columns of the evaluation of a risk, dismissed: neither provision line nor cost.

    ``structure`` is the revision and the own structure of the risk in it.
    """
    revision_id, structure_id = structure
    return {
        "project_id": project_id,
        "risk_id": risk_id,
        "revision_id": revision_id,
        "probability": PROBABILITY,
        "state": "dismissed",
        "structure_id": structure_id,
        "provision_node_id": None,
        "provision_cost_category_id": category_id,
        "provision_subproject_id": None,
        "provision_task_lineage_id": None,
        "occurrence_cost": None,
        **STAMP,
        **overrides,
    }


def review_row(
    project_id: UUID, risk_id: UUID, revision_id: UUID, **overrides: object
) -> dict[str, object]:
    """Give the columns of a review of a risk, which kept it identified at 30 % of 200."""
    return {
        "project_id": project_id,
        "id": uuid4(),
        "risk_id": risk_id,
        "revision_id": revision_id,
        "reviewed_on": AT.date(),
        "probability": PROBABILITY,
        "severity": SEVERITY,
        "state": "identified",
        "created_at": AT,
        **overrides,
    }


def share_row(
    project_id: UUID, risk_id: UUID, revision_id: UUID, **overrides: object
) -> dict[str, object]:
    """Give the columns of the share of a risk in a reference: its provision of 60."""
    return {
        "project_id": project_id,
        "revision_id": revision_id,
        "risk_id": risk_id,
        "provision_amount": PROVISION,
        "created_at": AT,
        **overrides,
    }


def material_line(
    connection: Connection,
    bearer: tuple[UUID, UUID, UUID, UUID],
    category_id: UUID,
    amount: Decimal,
) -> UUID:
    """Write a line of one unit at ``amount`` under a task, last of its lines; give its node.

    ``bearer`` is the project, the revision, the structure and the task of the line.
    """
    project_id, revision_id, structure_id, task_id = bearer
    last = connection.scalar(
        select(func.max(Node.rank)).where(
            Node.project_id == project_id, Node.parent_id == task_id, Node.kind == "estimate_line"
        )
    )
    node = node_row(
        project_id,
        revision_id,
        structure_id,
        kind="estimate_line",
        parent_id=task_id,
        rank=(last or 0) + 1,
    )
    node_id = node["id"]
    assert isinstance(node_id, UUID)
    connection.execute(insert(Node).values(**node))
    connection.execute(
        insert(EstimateLine).values(
            project_id=project_id,
            node_id=node_id,
            kind="estimate_line",
            label="Ligne",
            cost_category_id=category_id,
            resource_role_id=None,
            quantity=Decimal(1),
            hours=None,
            unit_disbursement=amount,
            payment_delay_days=0,
            subproject_id=None,
            base_amount=amount,
            budgeted_amount=None,
            reestimated_amount=amount,
            consumption_year=YEAR,
            **STAMP,
        )
    )
    return node_id


def provision_category(connection: Connection) -> UUID:
    """Give the category of provision the installation is delivered with (WF-RIS-0010)."""
    found = connection.scalars(
        select(CostCategory.id)
        .join(CostType, CostType.id == CostCategory.cost_type_id)
        .where(CostType.kind == "provision")
    ).first()
    assert found is not None
    return found


def occur(stage: Scene, risk_id: str, revision_id: object, cost: str = "200.00") -> None:
    """Make a risk occurred in a revision, around the service, as US-2620 will leave it.

    Its evaluation says occurred at a cost, its provision line is gone; its own estimate is not
    consumed, which the occurrence will do (EP-08, "La fusion et la survenance"): what the tests of
    the transitions need of an occurred risk is its state. It froze no share of its cost
    (``occurrence_frozen_cost`` nought: what the risk costs is then the lines it added, as the
    service writes it, never null for an occurred risk, #5706).
    """
    with stage.owner.begin() as connection:
        evaluation = (
            RiskEvaluation.risk_id == UUID(risk_id),
            RiskEvaluation.revision_id == revision_id,
        )
        line = connection.scalar(select(RiskEvaluation.provision_node_id).where(*evaluation))
        connection.execute(
            update(RiskEvaluation)
            .where(*evaluation)
            .values(
                state="occurred",
                provision_node_id=None,
                occurrence_cost=Decimal(cost),
                occurrence_frozen_cost=Decimal(0),
            )
        )
        connection.execute(delete(Node).where(Node.id == line))


def deactivate_category(stage: Scene, category_id: UUID) -> None:
    """Deactivate a category of the reference through its module, at the version read."""
    with stage.database.transaction() as session:
        held = session.scalar(
            select(CostCategory.lock_version).where(CostCategory.id == category_id)
        )
        assert held is not None
        set_cost_category_activation(
            session, category_id, is_active=False, lock_version=held, act=Act(None, utc_now())
        )


def another_provision(stage: Scene, code: str = "ALE") -> UUID:
    """Give a category of the provision kind, under a nature other than the one installed."""
    act = Act(None, utc_now())
    with stage.database.transaction() as session:
        nature = create_cost_type(session, CostTypeDraft(code, "Aléas", "provision"), act)
        accounting = f"606{sum(map(ord, code)) % 1000:03d}"
        draft = CostCategoryDraft(f"{code}-001", f"Aléas {code}", accounting, nature.cost_type_id)
        return create_cost_category(session, draft, act).cost_category_id


@contextmanager
def concurrently() -> Generator[Callable[[Callable[[], Any]], Future[Any]]]:
    """Give what starts a call in a thread of its own, its future's result joining it.

    Every thread started is waited for when the scene leaves the block, a failure included (#4018):
    a holder opened inside the block has let its locks go by then, and no call outlives its test.
    """
    pool = ThreadPoolExecutor(max_workers=2)
    try:
        yield pool.submit
    finally:
        pool.shutdown(wait=True)


# The sessions that wait, directly or behind another that waits, for a lock the holder holds.
WAITING_ON = text(
    "WITH RECURSIVE blocked(pid) AS ("
    " SELECT pid FROM pg_stat_activity WHERE :holder = ANY(pg_blocking_pids(pid))"
    " UNION"
    " SELECT waiting.pid FROM pg_stat_activity AS waiting, blocked"
    " WHERE blocked.pid = ANY(pg_blocking_pids(waiting.pid))"
    ") SELECT count(*) FROM blocked"
)


def waiting_for_a_lock(stage: Scene, holder: Connection, count: int = 1) -> None:
    """Wait until ``count`` sessions wait for a lock the holder holds, or one held behind it.

    Asked of the server by ``pg_blocking_pids`` (#4018): a session of the base that waits for
    anything else — another test, another lock — is not counted.
    """
    pid = holder.scalar(text("SELECT pg_backend_pid()"))
    for _ in range(150):
        with stage.owner.connect() as connection:
            waiting = connection.scalar(WAITING_ON.bindparams(holder=pid))
        if waiting and waiting >= count:
            return
        time.sleep(0.1)
    pytest.fail(f"fewer than {count} sessions wait for a lock the holder holds")


def lock_held(stage: Scene, structure_id: UUID) -> bool:
    """Tell whether another transaction holds the lock of a structure (``FOR UPDATE NOWAIT``)."""
    with stage.owner.connect() as connection:
        try:
            connection.execute(
                select(CostStructure.id)
                .where(CostStructure.id == structure_id)
                .with_for_update(nowait=True)
            )
        except DBAPIError:
            return True
        return False


# --- The fabrics ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Costed:
    """A project costed at 1 000 in its current revision, written through the service.

    ``tasks`` the node of each task of its main structure, by label: ``Étude`` bearing a line of
    600, ``Réalisation`` a line of 400, both of material.
    """

    stage: Scene
    costs: Costing
    tree: Tree
    lines: Lines
    project_id: UUID
    revision_id: UUID
    structure_id: UUID
    tasks: dict[str, UUID]


def material(costs: Costing, label: str, amount: str) -> dict[str, Any]:
    """Give a line of material, one unit at the amount said, as the service receives it."""
    return {
        "label": label,
        "quantity": "1",
        "cost_category_id": str(costs.material),
        "unit_disbursement": amount,
    }


def costed(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Open the current revision of the project of a stage and cost it at 1 000, as its manager."""
    revision = opened(api, stage)
    tree = Tree(api, stage, revision)
    lines = Lines(tree)
    tasks: dict[str, UUID] = {}
    for task, label, amount in COSTED:
        made = tree.made(task)
        lines.made(made, **material(costs, label, amount))
        tasks[task] = UUID(made["node_id"])
    total = sum(
        (
            Decimal(each["estimate_line"]["reestimated_amount"])
            for each in tree.items()
            if each["kind"] == "estimate_line"
        ),
        Decimal(0),
    )
    assert total == ESTIMATE
    return Costed(
        stage,
        costs,
        tree,
        lines,
        UUID(stage.project["project_id"]),
        UUID(revision["revision_id"]),
        UUID(tree.structure_id),
        tasks,
    )


@dataclass(frozen=True)
class Declared:
    """A risk declared in the current revision of a project costed, as the service will write it.

    Its own structure and the task of it that bears the line of its severity; its provision line in
    the main structure, under ``Étude``.
    """

    risk_id: UUID
    structure_id: UUID
    task_id: UUID
    provision_node_id: UUID


def declared(costed: Costed, label: str = "Retard du fournisseur") -> Declared:
    """Declare a risk of severity 200 at 30 % in a project costed, around the service.

    Its provision of 60 under ``Étude``, of the category of provision; identified.
    """
    project_id, revision_id = costed.project_id, costed.revision_id
    risk = risk_row(project_id, label=label)
    risk_id = risk["id"]
    assert isinstance(risk_id, UUID)
    with costed.stage.owner.connect() as connection:
        counter = connection.scalar(
            select(CostStructure.lock_version).where(CostStructure.id == costed.structure_id)
        )
    # Born up to date, the counter of the main structure retained (EP-30): a marking or a merge
    # that follows leaves it as it is (US-3090/L3), its update asking a base it has not.
    own = structure_row(
        project_id,
        revision_id,
        kind="risk",
        risk_id=risk_id,
        label=label,
        main_lock_version=counter,
    )
    structure_id = own["id"]
    assert isinstance(structure_id, UUID)
    with costed.stage.owner.begin() as connection:
        connection.execute(insert(Risk).values(**risk))
        connection.execute(insert(CostStructure).values(**own))
        task_id = insert_task(connection, project_id, revision_id, structure_id, label=label)
        material_line(
            connection,
            (project_id, revision_id, structure_id, task_id),
            costed.costs.material,
            SEVERITY,
        )
        provision = material_line(
            connection,
            (project_id, revision_id, costed.structure_id, costed.tasks[STUDY]),
            costed.costs.provision,
            PROVISION,
        )
        connection.execute(
            insert(RiskEvaluation).values(
                **evaluation_row(
                    project_id,
                    risk_id,
                    (revision_id, structure_id),
                    costed.costs.provision,
                    state="identified",
                    provision_node_id=provision,
                )
            )
        )
    return Declared(risk_id, structure_id, task_id, provision)


def differential(costed: Costed, label: str = "Avenant 1") -> UUID:
    """Open an empty differential in the current revision of a project costed, around the service.

    A structure of the kind ``amendment``, with its base, empty too (US-3050); a test writes its
    nodes. The copy of the main structure the service makes (``createCostStructure``, US-2550/L3)
    is ``amendments_support``'s.
    """
    project_id, revision_id = costed.project_id, costed.revision_id
    base = base_row(project_id, revision_id)
    row = structure_row(project_id, revision_id, kind="amendment", label=label, base_id=base["id"])
    structure_id = row["id"]
    assert isinstance(structure_id, UUID)
    with costed.stage.owner.begin() as connection:
        connection.execute(insert(CostStructure).values(**base))
        connection.execute(insert(CostStructure).values(**row))
    return structure_id


# --- The risks, through the service --------------------------------------------------------------

# The label of the risk declared by default.
LABEL = "Retard du fournisseur"


class Risks:
    """The risks of a project costed, declared, read, provisioned, written through the service.

    Through the service, as its manager does; the helpers of the tests of the register (US-2600),
    of the identity (US-2570) and of the provision (US-2580).
    """

    def __init__(self, api: ContractClient, project: Costed) -> None:
        self.api = api
        self.project = project
        self.stage = project.stage
        self.base = f"{PROJECTS}/{project.project_id}"
        self.headers = self.stage.manager.headers

    def declared(self, probability: str = "0.3", label: str = LABEL) -> dict[str, Any]:
        """Declare a risk in the current revision; give it."""
        sent = {"label": label, "probability": probability}
        answer = self.api.post(f"{self.base}/risks", headers=self.headers, json=sent)
        assert answer.status_code == 201, answer.text
        return answer.json()

    def read(self, risk: dict[str, Any], revision_id: object = None) -> Any:
        """Read a risk, in the revision named, the current or the last marked otherwise."""
        query = "" if revision_id is None else f"?revision_id={revision_id}"
        return self.api.get(f"{self.base}/risks/{risk['risk_id']}{query}", headers=self.headers)

    def risk(self, risk: dict[str, Any], revision_id: object = None) -> dict[str, Any]:
        """Read a risk that must be read; give it."""
        answer = self.read(risk, revision_id)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def update(self, risk: dict[str, Any], who: Person | None = None, **body: Any) -> Any:
        """Change the identity of a risk at the counter read, as the manager by default."""
        sent = {"label": risk["label"], "lock_version": risk["lock_version"], **body}
        path = f"{self.base}/risks/{risk['risk_id']}"
        headers = self.headers if who is None else who.headers
        return self.api.patch(path, headers=headers, json=sent)

    def own(self, risk: dict[str, Any], revision_id: object) -> str:
        """Give the path of the nodes of the own estimate a risk holds in a revision."""
        held = self.risk(risk, revision_id)["structure_id"]
        return f"{self.base}/revisions/{revision_id}/structures/{held}/nodes"

    def made(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        """Create a node in a structure, as the manager does; give the node created."""
        answer = self.api.post(path, headers=self.headers, json=body)
        assert answer.status_code == 201, answer.text
        return answer.json()["nodes"][0]

    def costed_at(self, risk: dict[str, Any], revision_id: object, amount: str) -> dict[str, Any]:
        """Write a task bearing a line of material at an amount in an own estimate; give it."""
        path = self.own(risk, revision_id)
        task = self.made(path, {"kind": "task", "parent_id": None, "task": {"label": "Grue"}})
        line = material(self.project.costs, "Location", amount)
        sent = {"kind": "estimate_line", "parent_id": task["node_id"], "estimate_line": line}
        return self.made(path, sent)

    def repriced(
        self, risk: dict[str, Any], revision_id: object, line: dict[str, Any], amount: str
    ) -> dict[str, Any]:
        """Change the amount of a line of the own estimate; give the line written."""
        path = f"{self.own(risk, revision_id)}/{line['node_id']}/estimate-line"
        sent = {"lock_version": line["lock_version"], "unit_disbursement": amount}
        answer = self.api.patch(path, headers=self.headers, json=sent)
        assert answer.status_code == 200, answer.text
        return answer.json()["nodes"][0]

    def revision(self, *, whole: bool = False) -> dict[str, Any]:
        """Open the current revision of the project; give it.

        ``whole`` recomposes there every own estimate the marking pruned (US-3070/L5), as the screen
        does when it opens their grids: for a parcours that writes them, reviews their risks or
        lets them occur after a marking.
        """
        answer = opened_revision(self.api, f"{self.base}/revisions", self.headers)
        opened = answer
        if whole:
            recomposed_all(self.api, self.project, opened["revision_id"])
        return opened

    def abandon(self, revision: dict[str, Any]) -> None:
        """Abandon a current revision at the counter read."""
        path = f"{self.base}/revisions/{revision['revision_id']}"
        query = f"?lock_version={revision['lock_version']}"
        answer = self.api.delete(f"{path}{query}", headers=self.headers)
        assert answer.status_code == 204, answer.text

    def declare(self, **body: Any) -> Any:
        """Ask for a risk at 30 %; give the answer."""
        sent = {"label": RISK_LABEL, "probability": "0.3", **body}
        return self.api.post(f"{self.base}/risks", headers=self.headers, json=sent)

    def declared_costed(self, amount: str | None = "200.00", **body: Any) -> dict[str, Any]:
        """Declare a risk that must be declared, its own estimate at an amount unless none."""
        answer = self.declare(**body)
        assert answer.status_code == 201, answer.text
        risk = answer.json()
        if amount is not None:
            self.costed_in(risk, amount)
            return self.risk(risk)
        return risk

    def costed_in(self, risk: dict[str, Any], amount: str) -> None:
        """Write a task bearing a line of material at an amount in the own estimate of a risk."""
        path = f"{self.base}/revisions/{self.project.revision_id}/structures"
        path = f"{path}/{risk['structure_id']}/nodes"
        made = self.api.post(
            path,
            headers=self.headers,
            json={"kind": "task", "parent_id": None, "task": {"label": "Grue"}},
        )
        assert made.status_code == 201, made.text
        line = material(self.project.costs, "Location", amount)
        sent = {
            "kind": "estimate_line",
            "parent_id": made.json()["nodes"][0]["node_id"],
            "estimate_line": line,
        }
        written = self.api.post(path, headers=self.headers, json=sent)
        assert written.status_code == 201, written.text

    def provision(self, risk: dict[str, Any], who: Any = None, **body: Any) -> Any:
        """Change the provision of a risk at the counter read, as the manager by default."""
        sent = {"lock_version": risk["lock_version"], **body}
        headers = self.headers if who is None else who.headers
        return self.api.put(
            f"{self.base}/risks/{risk['risk_id']}/provision", headers=headers, json=sent
        )

    def provisioned(self, risk: dict[str, Any], **body: Any) -> dict[str, Any]:
        """Change the provision of a risk that must be changed; give the risk answered."""
        answer = self.provision(risk, **body)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def review(self, risk: dict[str, Any], who: Any = None, **body: Any) -> Any:
        """Review a risk at the counter read and its probability and state, as the manager does.

        Without a probability or a state sent, those of the risk read: a confirmation.
        """
        sent = {
            "probability": risk["probability"],
            "state": risk["state"],
            "lock_version": risk["lock_version"],
            **body,
        }
        headers = self.headers if who is None else who.headers
        return self.api.post(
            f"{self.base}/risks/{risk['risk_id']}/reviews", headers=headers, json=sent
        )

    def reviewed(self, risk: dict[str, Any], **body: Any) -> dict[str, Any]:
        """Review a risk that must be reviewed; give the risk answered."""
        answer = self.review(risk, **body)
        assert answer.status_code == 201, answer.text
        return answer.json()

    def reviews(self, risk: dict[str, Any], revision_id: object = None) -> list[dict[str, Any]]:
        """List the reviews of a risk, in the revision named or the one the risk is read in."""
        query = "" if revision_id is None else f"?revision_id={revision_id}"
        answer = self.api.get(
            f"{self.base}/risks/{risk['risk_id']}/reviews{query}", headers=self.headers
        )
        assert answer.status_code == 200, answer.text
        return answer.json()

    def remove(self, risk: dict[str, Any], who: Any = None, **query: Any) -> Any:
        """Delete a risk at the counter read, as the manager does; give the answer."""
        params = {"lock_version": risk["lock_version"], **query}
        headers = self.headers if who is None else who.headers
        return self.api.delete(
            f"{self.base}/risks/{risk['risk_id']}", headers=headers, params=params
        )

    def started_marking(self) -> None:
        """Ask for the marking of the current revision, which the worker does not run here."""
        path = f"{self.base}/revisions/{self.project.revision_id}"
        held = self.api.get(path, headers=self.headers).json()
        sent = {"version_name": "v1.0", "lock_version": held["lock_version"]}
        asked = self.api.post(f"{path}/mark", headers=self.headers, json=sent)
        assert asked.status_code == 202, asked.text

    def indicators(self) -> dict[str, Any]:
        """Read the indicators of the estimate of the current revision."""
        answer = self.api.get(f"{self.base}/estimate-indicators", headers=self.headers)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def subproject(self, code: str) -> str:
        """Create a subproject of the project; give its identifier."""
        answer = self.api.post(
            f"{self.base}/subprojects", headers=self.headers, json={"code": code, "label": code}
        )
        assert answer.status_code == 201, answer.text
        return answer.json()["subproject_id"]

    def delete(self, node: dict[str, Any]) -> Any:
        """Delete a node of the main structure, at the counter read."""
        path = f"{self.project.tree.path}/nodes/{node['node_id']}"
        return self.api.delete(
            path, headers=self.headers, params={"lock_version": node["lock_version"]}
        )

    def remaining(self) -> dict[str, Any]:
        """Read the indicators of the remaining to commit of the current revision."""
        answer = self.api.get(f"{self.base}/remaining-indicators", headers=self.headers)
        assert answer.status_code == 200, answer.text
        return answer.json()


def recompose(
    api: ContractClient,
    project: Costed | Scene,
    place: tuple[object, object],
    who: Person | None = None,
) -> Any:
    """Ask for the recomposition of an own estimate, as the manager does by default; the answer.

    ``project`` the project costed, or the stage of its project; ``place`` the revision and the own
    estimate.
    """
    stage = project.stage if isinstance(project, Costed) else project
    revision_id, structure_id = place
    held = stage.project["project_id"]
    path = f"{PROJECTS}/{held}/revisions/{revision_id}/structures/{structure_id}"
    return api.post(f"{path}/recompose", headers=(who or stage.manager).headers)


def recomposed(
    api: ContractClient, project: Costed | Scene, place: tuple[object, object]
) -> dict[str, Any]:
    """Recompose an own estimate that must be recomposed; give the structure answered, whole."""
    answer = recompose(api, project, place)
    assert answer.status_code == 200, answer.text
    return answer.json()


def recomposed_all(api: ContractClient, project: Costed | Scene, revision_id: object) -> None:
    """Recompose every own estimate pruned of a revision, as the screen does at each grid."""
    stage = project.stage if isinstance(project, Costed) else project
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions/{revision_id}/structures"
    answer = api.get(path, headers=stage.manager.headers)
    assert answer.status_code == 200, answer.text
    for each in answer.json():
        if each.get("is_pruned") and not each["is_merged"]:
            recomposed(api, stage, (revision_id, each["structure_id"]))
