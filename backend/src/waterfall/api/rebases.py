# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The update of a differential, or of an own estimate, from the main structure (WF-REV-0100).

``getStructureRebaseReport`` (US-3050/L3), the report before the update: what it would carry from
the main structure into the differential, what the differential keeps against it, and what refuses
it, with the counters of the two structures read. ``rebaseCostStructure`` (US-3050/L4) applies it,
under the command ``rebase`` of the structure, guarded as the opening of a differential is
(``create_structure``): the update the report presented, at the counters of the two structures it
read (412), by the same function, answered as the list of the structures gives the differential,
up to date. A reason of the report refuses it (422, the first), nothing being written.

The report is a read, by whoever consults the revisions of the project, without a 403, as the
report of a merge: it writes nothing. A structure that has no report — not a differential not
merged of the current revision, out of date — is refused with the 409 of its update, by the first
condition its command lacks. What the planning and the estimate find of the update
(``rebase_report``) is validated here against the models of the contract
(``StructureRebaseReport``, its ``ImportDifference`` and ``ReportRefusal``).

The own estimate of a risk is updated on the same routes (WF-RIS-0070; US-3090/L1), under the
permissions of the risks: the report read by whoever consults them, the update an entry of the
risks (``risks.write``), not of the opening of a differential (EP-30, "Le service d'API et le
worker"). The guard of the two routes judges the permissions by the nature of the structure the
path names (``RequiresByNature``), before the parameters and the body, as every guard does; a
structure that is not an own estimate is judged as a differential, an unknown one included, which
the update then refuses (404). The report of an own estimate announces besides the severity and
the provision the update would record (``own_estimate_rebase_report``), null for a differential.

``recomposeCostStructure`` (US-3070/L5), beside the update: the own estimate of a risk pruned by a
marking made whole again in the current revision, without a body nor a confirmation, under the
command ``recompose`` of the structure, guarded by the entry of the risks (``risks.write``) whatever
the structure named — the command is listed on an own estimate pruned alone, any other structure
refused by the condition it lacks (409, ``own_estimate_pruned``) —, answered as the list of the
structures gives it, whole.

Registered by the application from US-3050/L3; the update from US-3050/L4; the own estimate from
US-3090/L1; the recomposition from US-3070/L5.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import ValidationError

from waterfall.api.amendments import CHANGE, CONSULT_REVISIONS
from waterfall.api.authentication import ServicesOf, Transaction
from waterfall.api.contract.models import StructureRebase, StructureRebaseReport
from waterfall.api.evaluation import IDENTIFIER, Acting, RequiresProject
from waterfall.api.nodes import Placed, Writing
from waterfall.api.projects import viewer_of
from waterfall.api.revisions import CONSULT, REVISION, amounts_of, structure_body
from waterfall.api.wire import money_of
from waterfall.core.access_roles.interface import require_project
from waterfall.core.planning.interface import Place, rebase_differential, recompose_own_estimate
from waterfall.core.revisions.interface import is_own_estimate, read_cost_structure, rebase_report
from waterfall.core.risks.interface import own_estimate_rebase_report
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from decimal import Decimal

router = APIRouter(tags=["revisions"])

REBASE = f"{REVISION}/structures/{{structure_id}}/rebase"
RECOMPOSE = f"{REVISION}/structures/{{structure_id}}/recompose"
# The permissions of the risks, which guard the update of an own estimate (EP-30).
CONSULT_RISKS = "risks.read"
ENTER_RISKS = "risks.write"


class RequiresByNature(RequiresProject):
    """The permissions an update asks for, by the nature of the structure the path names (EP-30).

    ``permissions`` those of a differential, and of any structure that is not an own estimate;
    ``own_estimate`` those of the own estimate of a risk. The kind of a structure never changes:
    it is read in the transaction of the guard, before the parameters are validated, as the project
    is. A path whose identifiers cannot name a structure is judged as a differential's.
    """

    __slots__ = ("own_estimate",)

    def __init__(self, *permissions: str, own_estimate: tuple[str, ...]) -> None:
        super().__init__(*permissions)
        self.own_estimate = own_estimate

    def __call__(self, request: Request, actor: Acting, services: ServicesOf) -> None:
        """Refuse the update as the caller stands on the project and its structure, or let it be."""
        named = request.path_params
        try:
            project_id = IDENTIFIER.validate_python(named.get("project_id"))
        except ValidationError:
            raise NotFoundError(NOT_FOUND) from None
        with services.database.transaction() as session:
            asked = self.permissions
            try:
                revision_id = IDENTIFIER.validate_python(named.get("revision_id"))
                structure_id = IDENTIFIER.validate_python(named.get("structure_id"))
            except ValidationError:
                pass
            else:
                if is_own_estimate(session, project_id, revision_id, structure_id):
                    asked = self.own_estimate
            require_project(session, actor, project_id, *asked)


@router.get(
    REBASE,
    operation_id="getStructureRebaseReport",
    dependencies=[Depends(RequiresByNature(CONSULT, own_estimate=(CONSULT_RISKS,)))],
    response_model=None,
)
def get_rebase_report(
    project_id: UUID, revision_id: UUID, structure_id: UUID, actor: Acting, session: Transaction
) -> dict[str, Any]:
    """Give what the update of a structure would do, and what refuses it; writes nothing.

    For an own estimate, the severity and the provision its update would record besides.
    """
    act = Act(actor.user_id, utc_now())
    severity: Decimal | None = None
    provision: Decimal | None = None
    if is_own_estimate(session, project_id, revision_id, structure_id):
        place = Place(project_id, revision_id, structure_id)
        foreseen = own_estimate_rebase_report(session, place, act)
        report, severity, provision = foreseen.report, foreseen.severity, foreseen.provision_amount
    else:
        report = rebase_report(session, (project_id, revision_id, structure_id), act)
    return StructureRebaseReport.model_validate(
        {
            "main_structure_lock_version": report.main_structure_lock_version,
            "structure_lock_version": report.structure_lock_version,
            "differences": list(report.found.differences),
            "refusals": list(report.found.refusals),
            "severity": None if severity is None else money_of(severity),
            "provision_amount": None if provision is None else money_of(provision),
        }
    ).model_dump(mode="json", exclude_unset=True)


@router.post(
    REBASE,
    operation_id="rebaseCostStructure",
    dependencies=[
        Depends(
            RequiresByNature(CONSULT_REVISIONS, CHANGE, own_estimate=(CONSULT_RISKS, ENTER_RISKS))
        )
    ],
    response_model=None,
)
def post_rebase(
    place: Placed, body: StructureRebase, writer: Writing, actor: Acting, session: Transaction
) -> dict[str, Any]:
    """Update a differential, or an own estimate, from the main structure, at the counters read.

    Refused as its report is (409, the first condition its command ``rebase`` lacks), at another
    counter of either structure (412), by a reason of the report (422); nothing is written then.
    The own estimate of a risk records its severity and its provision in the same write.
    """
    counters = (body.main_structure_lock_version.root, body.structure_lock_version.root)
    rebase_differential(session, place, writer, counters)
    view = read_cost_structure(
        session, place.project_id, place.revision_id, place.structure_id, viewer_of(actor)
    )
    amount = amounts_of(session, place.project_id, place.revision_id, [view])
    return structure_body(view, amount.get(view.structure_id))


@router.post(
    RECOMPOSE,
    operation_id="recomposeCostStructure",
    dependencies=[Depends(RequiresProject(CONSULT_RISKS, ENTER_RISKS))],
    response_model=None,
)
def post_recompose(
    place: Placed, writer: Writing, actor: Acting, session: Transaction
) -> dict[str, Any]:
    """Recompose the own estimate of a risk pruned; answer the structure, whole.

    Refused by the first condition its command ``recompose`` lacks (409); nothing is written then.
    The answer is built before the transaction ends, as the structure the recomposition left.
    """
    recompose_own_estimate(session, place, writer)
    view = read_cost_structure(
        session, place.project_id, place.revision_id, place.structure_id, viewer_of(actor)
    )
    amount = amounts_of(session, place.project_id, place.revision_id, [view])
    return structure_body(view, amount.get(view.structure_id))
