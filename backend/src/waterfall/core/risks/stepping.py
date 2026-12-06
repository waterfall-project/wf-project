# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the occurred risks of a revision did to the earned value, as the curves mark it (US-3120).

Private to the module; the interface offers ``occurrence_steps``. An occurrence completes the tasks
its own estimate abandons and reopens the completed tasks it modifies: the earned value it brought,
signed, is written with the occurrence (``RiskEvaluation.occurrence_earned_value``, US-3100/L2), and
the day of the occurrence is that of its review of occurrence. The indicators read both here, and
recompute nothing: the curves of the earned value mark the occurrence by a step (WF-IND-0140).
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import func, select

from waterfall.core.risks.commands import OCCURRED
from waterfall.core.risks.tables import Risk, RiskEvaluation, RiskReview

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import date

    from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class OccurrenceStep:
    """An occurrence that completed or reopened tasks: its risk, its day, the earned value it made.

    ``amount`` is the amount written, signed: the budgeted amount of the tasks it completed less
    that of the tasks it reopened, nought for an occurrence that did both for the same amount. It
    serves as the step only for an evaluation without detail; otherwise the step is read from
    ``tasks``, the detail by the lineage of each task (``RiskEvaluation.occurrence_tasks``, whose
    sum ``amount`` is), at the current budgeted amount of the lines of reference. None for an
    occurrence written without it, which a scope narrower than the project cannot count.
    """

    risk_id: UUID
    label: str
    day: date
    amount: Decimal
    tasks: Mapping[UUID, Decimal] | None = None


def occurrence_steps(
    session: Session, project_id: UUID, revision_id: UUID
) -> tuple[OccurrenceStep, ...]:
    """Give the occurrences of a revision that completed or reopened a task, by day then risk.

    The evaluations of the risks occurred in the revision, with the day of the last review that
    moved them there: those whose occurrence completed and reopened no task carry no earned value
    and give no step. One statement.
    """
    # An occurred risk is terminal: no review, update or return to identified follows it (the
    # commands refuse them, ``RISK_NOT_OCCURRED``; the undoing does not cover an occurrence). A
    # risk has one review of occurrence, its last, ``Risk.last_review_on``: the maximum is that day.
    reviewed = (
        select(RiskReview.risk_id, func.max(RiskReview.reviewed_on).label("day"))
        .where(RiskReview.project_id == project_id, RiskReview.state == OCCURRED)
        .group_by(RiskReview.risk_id)
        .subquery()
    )
    rows = session.execute(
        select(
            RiskEvaluation.risk_id,
            Risk.label,
            reviewed.c.day,
            RiskEvaluation.occurrence_earned_value,
            RiskEvaluation.occurrence_tasks,
        )
        .join(
            Risk,
            (Risk.project_id == RiskEvaluation.project_id) & (Risk.id == RiskEvaluation.risk_id),
        )
        .join(reviewed, reviewed.c.risk_id == RiskEvaluation.risk_id)
        .where(
            RiskEvaluation.project_id == project_id,
            RiskEvaluation.revision_id == revision_id,
            RiskEvaluation.state == OCCURRED,
            RiskEvaluation.occurrence_earned_value.is_not(None),
        )
        .order_by(reviewed.c.day, RiskEvaluation.risk_id)
    )
    return tuple(
        OccurrenceStep(risk_id, label, day, amount, _by_lineage(tasks))
        for risk_id, label, day, amount, tasks in rows
        if amount is not None
    )


def _by_lineage(tasks: Mapping[str, str] | None) -> Mapping[UUID, Decimal] | None:
    """Read the detail by task an evaluation keeps: the lineage and the amount, both as written."""
    if tasks is None:
        return None
    return {UUID(lineage): Decimal(amount) for lineage, amount in tasks.items()}
