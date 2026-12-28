# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A risk declared, read and renamed (WF-RIS-0010, WF-RIS-0020).

``createRisk``, ``getRisk`` and ``updateRisk`` (US-2570/L1), under ``risks.read`` and
``risks.write``: a risk is read by whoever consults its project, declared and renamed by its
contributors. The declaration is an entry of the current revision; the change of the identity is a
datum of the project, which writes no revision (H-02, #1783). Both are refused on a project without
a current revision, which neither opens (409 ``current_revision_exists``, #7054, #7609). The
response names the computed fields of the risk and what each depends on, by its state
(``computed_fields``, WF-IHM-0030).

Registered by the application from US-2550/L1; served by US-2570/L1.
"""

from collections.abc import Iterable
from decimal import Decimal
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from waterfall.api.actors import actor_ref
from waterfall.api.authentication import Transaction
from waterfall.api.contract.models import EstimateLineWrite, Risk, RiskUpdate, RiskWrite
from waterfall.api.evaluation import Acting, RequiresProject
from waterfall.api.nodes import FIELD_NOT_ACCEPTED, Sent, Writing, line_entry, unknown_fields
from waterfall.api.projects import viewer_of
from waterfall.api.wire import money_of, text_of
from waterfall.core.planning.interface import Writer
from waterfall.core.projects.interface import Viewer
from waterfall.core.risks.interface import (
    OMITTED,
    FirstLine,
    RiskEntry,
    RiskIdentityChange,
    RiskView,
    create_risk,
    read_risk,
    update_risk,
)
from waterfall.core.users.interface import Author, read_authors
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, UnprocessableError

router = APIRouter(tags=["risks"])

CONSULT = "risks.read"
CHANGE = "risks.write"
# What the computed fields of a risk depend on, by field (``RiskComputedField``): the provision of
# an identified risk on its severity and its probability, that of another on the reference; the
# severity of an occurred risk on its cost at occurrence, that of the others on their own estimate.
SEVERITY = {"field": "severity", "dependencies": ["own_estimate"]}
SEVERITY_OCCURRED = {"field": "severity", "dependencies": ["occurrence_estimate"]}
PROVISION_IDENTIFIED = {"field": "provision_amount", "dependencies": ["severity_and_probability"]}
PROVISION_REFERENCE = {"field": "provision_amount", "dependencies": ["reference_provision"]}
OCCURRENCE_COST = {"field": "occurrence_cost", "dependencies": ["occurrence_estimate"]}


def computed_in(state: str) -> list[dict[str, str | list[str]]]:
    """Name the computed fields of a risk in a state, in the order of the contract."""
    if state == "identified":
        return [SEVERITY, PROVISION_IDENTIFIED]
    if state == "occurred":
        return [SEVERITY_OCCURRED, PROVISION_REFERENCE, OCCURRENCE_COST]
    return [SEVERITY, PROVISION_REFERENCE]


def _computed(view: RiskView) -> list[dict[str, str | list[str]]]:
    """Name the computed fields of a risk, by its state, in the order of the contract."""
    return computed_in(view.state)


def computed_faults(sent: dict[str, object], state: str) -> list[FieldError]:
    """Name the severity and the provision a body carries, each with what it depends on.

    Neither is ever entered (WF-IHM-0030): the refusal is judged with the shape of the body, before
    any state of the project, and nothing is written. ``depends_on`` is what ``computed_fields``
    says of the field in the state of the risk.
    """
    return [
        FieldError(f"/{each['field']}", FIELD_NOT_ACCEPTED, {"depends_on": each["dependencies"]})
        for each in computed_in(state)
        if each["field"] in ("severity", "provision_amount") and each["field"] in sent
    ]


def computed_faults_of(
    session: Session, project_id: UUID, risk_id: UUID, viewer: Viewer, sent: dict[str, object]
) -> list[FieldError]:
    """Name the severity and the provision a body of a risk already declared carries.

    The risk is read, as its state tells what each depends on, only when the body carries one.
    """
    if "severity" not in sent and "provision_amount" not in sent:
        return []
    return computed_faults(sent, read_risk(session, project_id, risk_id, None, viewer).state)


def refuse(faults: list[FieldError]) -> None:
    """Refuse a body with all its faulty fields at once (422), when it has any."""
    if faults:
        raise UnprocessableError(VALIDATION_FAILED, fields=tuple(faults))


def computed_asked_of(
    project_id: UUID, risk_id: UUID, sent: Sent, actor: Acting, session: Transaction
) -> None:
    """Refuse, before the body, the severity and the provision of a risk already declared."""
    refuse(computed_faults_of(session, project_id, risk_id, viewer_of(actor), sent))


def authors_of(session: Session, views: Iterable[RiskView]) -> dict[UUID, Author]:
    """Name the authors of the risks given as they are today, in one statement."""
    return read_authors(
        session,
        {each for view in views for each in (view.created_by, view.updated_by) if each is not None},
    )


def described(session: Session, view: RiskView, authors: dict[UUID, Author] | None = None) -> Risk:
    """Describe a risk as the contract does, its authors named as they are today.

    ``authors`` are those a register has named at once for all its risks; none, they are read here.
    """
    if authors is None:
        authors = authors_of(session, [view])
    task = view.provision_task
    cell = view.matrix_cell
    return Risk.model_validate(
        {
            "risk_id": view.risk_id,
            "label": view.label,
            "description": view.description,
            "mitigation_notes": view.mitigation_notes,
            "probability": text_of(view.probability),
            "severity": money_of(view.severity),
            "provision_amount": money_of(view.provision_amount),
            "occurrence_cost": (
                None if view.occurrence_cost is None else money_of(view.occurrence_cost)
            ),
            "occurred_reestimated_amount": (
                None
                if view.occurred_reestimated_amount is None
                else money_of(view.occurred_reestimated_amount)
            ),
            "state": view.state,
            "structure_id": view.structure_id,
            "provision_node_id": view.provision_node_id,
            "provision_cost_category_id": view.provision_cost_category_id,
            "provision_cost_category_label": view.provision_cost_category_label,
            "provision_cost_category_is_active": view.provision_cost_category_is_active,
            "provision_subproject_id": view.provision_subproject_id,
            "provision_subproject_label": view.provision_subproject_label,
            "provision_task": (
                None if task is None else {"node_id": task.node_id, "label": task.label}
            ),
            "matrix_cell": {
                "probability_level": cell.probability_level,
                "severity_level": cell.severity_level,
                "zone": cell.zone,
            },
            "last_review_on": view.last_review_on,
            "trend": view.trend,
            "computed_fields": _computed(view),
            "available_commands": [
                {
                    "command": command.command,
                    "is_available": command.is_available,
                    "missing_conditions": list(command.missing_conditions),
                }
                for command in view.commands
            ],
            "audit": {
                "created_at": view.created_at,
                "created_by": actor_ref(
                    None if view.created_by is None else authors.get(view.created_by)
                ),
                "updated_at": view.updated_at,
                "updated_by": actor_ref(
                    None if view.updated_by is None else authors.get(view.updated_by)
                ),
            },
            "lock_version": view.lock_version,
        }
    )


def id_of(value: object) -> UUID | None:
    """Give the identifier a body carries, none when it carries none."""
    root = getattr(value, "root", None)
    return root if isinstance(root, UUID) else None


def declaration_asked(sent: Sent) -> None:
    """Refuse, before the body, the fields a declaration does not accept, all named together (422).

    The severity and the provision (WF-IHM-0030), then a field of the cost line that its schema
    does not know: the line is a line of the grid, refused as the creation of one refuses it,
    under ``/first_line/estimate_line`` (#6461).
    """
    held: object = sent.get("first_line")
    facet: object = (
        cast("dict[str, Any]", held).get("estimate_line") if isinstance(held, dict) else None
    )
    unknown = unknown_fields(facet, EstimateLineWrite, "/first_line/estimate_line")
    refuse(computed_faults(sent, "identified") + unknown)


def change_asked(
    project_id: UUID, risk_id: UUID, sent: Sent, actor: Acting, session: Transaction
) -> None:
    """Refuse, before the body, the fields a change of identity does not accept, all named (422).

    The severity and the provision (WF-IHM-0030), then the cost line of a declaration, which is
    the declaration's alone (#6461).
    """
    faults = computed_faults_of(session, project_id, risk_id, viewer_of(actor), sent)
    if "first_line" in sent:
        faults.append(FieldError("/first_line", FIELD_NOT_ACCEPTED))
    refuse(faults)


def first_line_of(body: RiskWrite) -> FirstLine | None:
    """Read the cost line a declaration carries: its facet as a grid sends it, its task."""
    line = body.first_line
    if line is None:
        return None
    return FirstLine(
        estimate_line=line_entry(
            line.estimate_line, frozenset(line.estimate_line.model_fields_set), None
        ),
        task_node_id=id_of(line.task_node_id),
    )


@router.post(
    "/projects/{project_id}/risks",
    operation_id="createRisk",
    dependencies=[
        Depends(RequiresProject(CONSULT, CHANGE)),
        Depends(declaration_asked),
    ],
    status_code=201,
    response_model=Risk,
    response_model_exclude_unset=True,
)
def post_risk(
    project_id: UUID,
    body: RiskWrite,
    actor: Acting,
    writer: Writing,
    session: Transaction,
) -> Risk:
    """Declare a risk in the current revision of a project."""
    entry = RiskEntry(
        label=body.label,
        probability=Decimal(body.probability.root.root),
        description=None if body.description is None else body.description.root,
        mitigation_notes=None if body.mitigation_notes is None else body.mitigation_notes.root,
        provision_cost_category_id=id_of(body.provision_cost_category_id),
        provision_subproject_id=id_of(body.provision_subproject_id),
        provision_task_id=id_of(body.provision_task_id),
        first_line=first_line_of(body),
    )
    view = create_risk(session, project_id, entry, writer, viewer_of(actor))
    return described(session, view)


@router.get(
    "/projects/{project_id}/risks/{risk_id}",
    operation_id="getRisk",
    dependencies=[Depends(RequiresProject(CONSULT))],
    response_model=Risk,
    response_model_exclude_unset=True,
)
def get_risk(
    project_id: UUID,
    risk_id: UUID,
    actor: Acting,
    session: Transaction,
    revision_id: Annotated[UUID | None, Query()] = None,
) -> Risk:
    """Read a risk in a revision: the one named, else the current, else the last marked."""
    view = read_risk(session, project_id, risk_id, revision_id, viewer_of(actor))
    return described(session, view)


@router.patch(
    "/projects/{project_id}/risks/{risk_id}",
    operation_id="updateRisk",
    dependencies=[
        Depends(RequiresProject(CONSULT, CHANGE)),
        Depends(change_asked),
    ],
    response_model=Risk,
    response_model_exclude_unset=True,
)
def patch_risk(
    project_id: UUID,
    risk_id: UUID,
    body: RiskUpdate,
    actor: Acting,
    session: Transaction,
) -> Risk:
    """Write the identity of a risk at the counter read, a datum of the project (H-02).

    Outside the history (#1783): the writer has no stack. A description or notes not sent stay.
    The severity and the provision are refused, naming what they depend on (WF-IHM-0030).
    """
    sent = body.model_fields_set
    description = None if body.description is None else body.description.root
    notes = None if body.mitigation_notes is None else body.mitigation_notes.root
    change = RiskIdentityChange(
        risk_id,
        body.label,
        body.lock_version.root,
        description=description if "description" in sent else OMITTED,
        mitigation_notes=notes if "mitigation_notes" in sent else OMITTED,
    )
    writer = Writer(Act(actor.user_id, utc_now()), None)
    view = update_risk(session, project_id, change, writer, viewer_of(actor))
    return described(session, view)
