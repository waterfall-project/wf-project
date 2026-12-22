# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the update of the own estimate of a risk share (US-3090/L1).

A risk declared through the service, as its manager does (``Risks``), and its own estimate; the
report and the update read and sent as the manager does, the state of what the update may write
read before and after. An own estimate pruned or consumed, which the stories of the pruning and of
the occurrence write, is set around the service.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID

from amendments_support import listed, node_labelled, on
from estimate_support import Lines
from rebases_support import confirmation, rebase_path
from risks_support import Costed, Risks
from sqlalchemy import delete, select, update

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node, Task
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from nodes_support import Tree
    from support import ContractClient

REFUSED = "STATE_FORBIDS_OPERATION"
PLANS = "Plans"
# What the own estimate of the first risk designates, and what the main structure re-estimates of
# the same line after: the own estimate keeps its value (``kept``), its severity goes 100 to 50.
DESIGNATED, REESTIMATED = "700.00", "650.00"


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


def pruned(project: Costed, risk: Declared) -> None:
    """Prune an own estimate around the service, as a marking does: no base, a revision named.

    The base goes with it, its nodes too, if no other branch names it (EP-45).
    """
    structure_id = UUID(risk.structure_id)
    with project.stage.owner.begin() as connection:
        base = connection.scalar(
            select(CostStructure.base_id).where(CostStructure.id == structure_id)
        )
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == structure_id)
            .values(pruned=True, pruned_revision_id=project.revision_id, base_id=None)
        )
        if connection.scalar(select(CostStructure.id).where(CostStructure.base_id == base)):
            return
        nodes = select(Node.id).where(Node.structure_id == base)
        connection.execute(delete(EstimateLine).where(EstimateLine.node_id.in_(nodes)))
        connection.execute(delete(Task).where(Task.node_id.in_(nodes)))
        connection.execute(
            delete(Node).where(Node.structure_id == base, Node.parent_id.is_not(None))
        )
        connection.execute(delete(Node).where(Node.structure_id == base))
        connection.execute(delete(CostStructure).where(CostStructure.id == base))


def consumed(project: Costed, risk: Declared) -> None:
    """Consume an own estimate around the service, as the occurrence of its risk does."""
    with project.stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(risk.structure_id))
            .values(is_merged=True)
        )
