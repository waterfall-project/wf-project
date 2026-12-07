# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The update of the own estimate of a risk, private to the module (WF-RIS-0070; US-3090/L1).

The own estimate whole of a risk is a differential of the main structure, with its base: its update
is that of a differential (``rebasing_of``, ``rebase_differential``), its conditions extended to its
nature — a risk not occurred, an own estimate whole, out of date (EP-30, "La recomposition, la mise
à jour et l'élagage"). What it records besides — the severity, the gap of the totals of the own
estimate and of its base once the base is the main structure as it is, computed on the project of
the day; and the provision, the severity weighted by the probability, its line rewritten in the
same write — is what the risks record at each write of the own estimate
(``follow_own_estimate``): the replay of the dates that ends the update counts it, and the write of
the provision line leaves every own estimate up to date as it was (``provision_written``).

``own_estimate_rebase_report`` is its report (``getStructureRebaseReport``): that of a
differential, and the severity and the provision the update would record, read once the update is
applied by the same function in a savepoint rolled back (``foreseen_rebase``) — the dates of the
own estimate replayed on the project of the day price its lines, which no reading of the report
could compute without writing them. Nothing is kept: a read. Both are null when a reason refuses
the update, which records nothing, a loop leaving the dates uncomputed.

The update is under the permission of the entry of the risks, which the API judges by the nature of
the structure. It is not an entry of the history, nor of the journal, as that of a differential.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.planning.interface import foreseen_rebase
from waterfall.core.revisions.interface import structure_facts
from waterfall.core.risks.reading import (
    evaluation_of,
    provision_read,
    recorded_severity,
    reference_share,
)

if TYPE_CHECKING:
    from decimal import Decimal
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import Place
    from waterfall.core.revisions.interface import RebaseReport
    from waterfall.platform.audit import Act


class OwnEstimateRecordError(RuntimeError):
    """The update of an own estimate recorded no evaluation: a defect, never a refusal.

    Raised by ``own_estimate_rebase_report`` when the savepoint of an update that no reason
    refuses holds no evaluation of the risk to read, so that a null severity means a refusal alone.
    """

    def __init__(self, structure_id: UUID) -> None:
        super().__init__(f"the update of the own estimate {structure_id} recorded no evaluation")


@dataclass(frozen=True, slots=True)
class OwnEstimateRebaseReport:
    """The report of the update of an own estimate: a differential's, and what it would record.

    ``severity`` and ``provision_amount`` the severity and the provision of the risk once updated,
    none when a reason refuses the update.
    """

    report: RebaseReport
    severity: Decimal | None
    provision_amount: Decimal | None


def own_estimate_rebase_report(session: Session, place: Place, act: Act) -> OwnEstimateRebaseReport:
    """Give what the update of the own estimate of a risk would do, and what it would record.

    Refused as its update is (404, 409); writes nothing.
    """
    project_id, revision_id = place.project_id, place.revision_id

    def recorded() -> tuple[Decimal, Decimal]:
        """Read the severity and the provision the update recorded, as ``getRisk`` reads them.

        An update that was not refused has recorded them: a risk or an evaluation missing is a
        defect, not a report without figures, which only a refusal gives.
        """
        risk_id = structure_facts(session, project_id, place.structure_id, lock=False).risk_id
        evaluation = (
            None if risk_id is None else evaluation_of(session, project_id, risk_id, revision_id)
        )
        if risk_id is None or evaluation is None:
            raise OwnEstimateRecordError(place.structure_id)
        share = reference_share(session, project_id, risk_id)
        return recorded_severity(evaluation), provision_read(evaluation, share)

    report, seen = foreseen_rebase(session, place, act, recorded)
    severity, provision = (None, None) if seen is None else seen
    return OwnEstimateRebaseReport(report, severity, provision)
