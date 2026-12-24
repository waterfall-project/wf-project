# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The coverage of the risks of a revision, private to the module (``getProjectRiskCoverage``).

The reserve is the one the reference of the project conserves (``sharing.reserve_of``, M-01),
whichever revision is read; the provisions left are those of the risks the revision identifies,
their severity weighted by their probability, to the cent; the cost of the occurred is the sum of
their costs at occurrence, signed, which nothing changes after the occurrence (an opportunity that
occurred lowers it); the variance is the reserve less the two (WF-RIS-0050). What the occurred risks
cost today is shown beside, outside the variance (#1761): the share each froze at its occurrence,
augmented by the re-estimated amount of the lines it added (``occurred_amounts``; EP-30, "La
survenance").

A marked revision keeps the figures of its risks — the provisions left, the cost of the occurred,
their re-estimated amount — and keeps them as marked (WF-DAT-0040); the reserve is not one of
them, written once by the designation of the reference and never computed again, so it is read of
the reference of the project as everywhere else, and the variance deduced (``conserved_coverage``).
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.estimate.interface import Coverage
from waterfall.core.projects.interface import project_facts
from waterfall.core.risks.commands import IDENTIFIED, OCCURRED
from waterfall.core.risks.reading import NOUGHT, occurred_amounts, provision_of, recorded_severity
from waterfall.core.risks.sharing import reserve_of
from waterfall.core.risks.tables import RiskEvaluation

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class RiskFigures:
    """A risk as the coverage counts it: its state, the severity it is recorded at, its figures.

    ``severity`` is the signed one of the evaluation (``recorded_severity``), ``occurrence_cost``
    its cost at occurrence, none while it has not occurred.
    """

    risk_id: UUID
    state: str
    severity: Decimal
    probability: Decimal
    occurrence_cost: Decimal | None = None


def _reserve(session: Session, project_id: UUID) -> Decimal:
    """Give the reserve the reference of the project conserves."""
    return reserve_of(session, project_id, project_facts(session, project_id).reference_revision_id)


def coverage_of(session: Session, project_id: UUID, revision_id: UUID) -> Coverage:
    """Give the coverage of the risks of a revision of a project, which the caller has read."""
    reserve = _reserve(session, project_id)
    evaluations = session.scalars(
        select(RiskEvaluation).where(
            RiskEvaluation.project_id == project_id,
            RiskEvaluation.revision_id == revision_id,
            RiskEvaluation.state.in_((IDENTIFIED, OCCURRED)),
        )
    ).all()
    by_risk: Mapping[UUID, Decimal] = {}
    if any(each.state == OCCURRED for each in evaluations):
        by_risk = occurred_amounts(session, project_id, revision_id)
    risks = [
        RiskFigures(
            each.risk_id,
            each.state,
            recorded_severity(each),
            each.probability,
            each.occurrence_cost,
        )
        for each in evaluations
    ]
    return coverage_from(reserve, risks, by_risk)


def coverage_from(
    reserve: Decimal, risks: Iterable[RiskFigures], reestimated: Mapping[UUID, Decimal]
) -> Coverage:
    """Give the coverage of the risks of a revision from its reserve and the risks read.

    Pure: the provisions left are those of the identified risks, the cost of the occurred is the
    sum of their costs at occurrence, signed, and the variance is the reserve less the two
    (WF-RIS-0050); ``reestimated`` the re-estimated amount of the lines each occurred risk added,
    by risk. A dismissed risk counts nowhere. The numeric examples of WF-RIS-0050 replay it
    (US-4730).
    """
    held = list(risks)
    remaining = sum(
        (
            provision_of(each.severity, each.probability)
            for each in held
            if each.state == IDENTIFIED
        ),
        NOUGHT,
    )
    occurred = [each for each in held if each.state == OCCURRED]
    cost = sum((each.occurrence_cost or NOUGHT for each in occurred), NOUGHT)
    added = sum((reestimated.get(each.risk_id, NOUGHT) for each in occurred), NOUGHT)
    return Coverage(reserve, remaining, cost, added, reserve - (remaining + cost))


def conserved_coverage(
    session: Session, project_id: UUID, kept: Mapping[str, str] | None
) -> dict[str, str] | None:
    """Give the coverage a marking kept with the reserve of the reference of the project.

    The figures of the risks stay as the marking kept them; the reserve is the one the reference
    conserves, which a revision marked before it was designated could not keep, and the variance is
    deduced from it. A document that kept no coverage, or one whose figures are missing, null, not
    decimal or not finite, gives none (#4183): the caller computes the coverage at the reading, as
    it does for a revision whose marking kept nothing. The figures are judged before the reserve is
    read, which a document that gives none does not need.
    A view of the portfolio at a past date adds nothing for the coverage it computes, no line of a
    quote being read there (WF-DAT-0040).
    """
    if kept is None or "remaining_provisions" not in kept or "occurred_cost" not in kept:
        return None
    try:
        left = Decimal(kept["remaining_provisions"])
        cost = Decimal(kept["occurred_cost"])
    except InvalidOperation, TypeError, ValueError:
        return None
    if not (left.is_finite() and cost.is_finite()):
        return None
    reserve = _reserve(session, project_id)
    return {
        **kept,
        "reserve": format(reserve, "f"),
        "coverage_variance": format(reserve - (left + cost), "f"),
    }
