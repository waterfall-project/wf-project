# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The minimal reference a project needs (WF-CYC-0120).

``getReferenceReadiness``: the four questions the cost and the resource settings answer, each in
its module, composed by the cost settings in the order of the enumeration — the default calendar
with hours, an active category of labour, an active category of provision for risks, an active role
of resources. The refusal of the creation of a project is EP-04's. Read by whoever may create a
project or consults one of the four functions of the reference, refused to any other as an object
that does not exist (404; author's decision of 2026-11-21, EP-29, US-3500).
"""

from fastapi import APIRouter, Depends

from waterfall.api.authentication import Transaction
from waterfall.api.contract.models import MissingEnum, ReferenceReadiness
from waterfall.api.evaluation import Requires
from waterfall.core.cost_settings.interface import missing_prerequisites

router = APIRouter(tags=["reference"])

# One at least of them: the creation of a project, which the readiness conditions, or one of the
# permissions to consult the reference, the first of which a caller who holds none is refused by.
READERS = (
    "cost_settings.read",
    "resource_settings.read",
    "risk_settings.read",
    "indicator_settings.read",
    "project_create",
)


@router.get(
    "/reference/readiness",
    operation_id="getReferenceReadiness",
    dependencies=[Depends(Requires(one_of=READERS))],
    response_model_exclude_unset=True,
)
def get_reference_readiness(session: Transaction) -> ReferenceReadiness:
    """Name each prerequisite missing, in the order of the enumeration; complete without any.

    The questions are those of the cost settings (``missing_prerequisites``), which the creation
    of a project asks too; ``MissingEnum`` refuses a name the contract does not enumerate.
    """
    missing = [MissingEnum(name) for name in missing_prerequisites(session)]
    return ReferenceReadiness(is_complete=not missing, missing=missing)
