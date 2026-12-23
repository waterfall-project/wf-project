# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The time/time diagram of a project (``getMilestoneTracking``; US-1710, US-4690).

For each milestone inscribed in the tracking, the points of the revisions marked In progress that
forecast it, up to its completion (WF-IND-0090). A project before In progress is refused (409).
The point of a revision is of a kind the service says, so that the front compares no date
(WF-ARC-0020): ``marking``, at its marking, when the forecast date is not before the day of the
marking; ``overdue``, on the diagonal — at the forecast date —, when the revision forecasts the
milestone before its own day of marking, the milestone not being completed then; several in a row
that keep the same date give one, and its x-coordinate never goes back before the previous point's;
a later revision that forecasts it again after its own marking resumes by a point ``marking``.
``completion``, at midnight of the completion date, ends a completed milestone. A revision marked on
the day of the completion or after it adds no point (#6644): the curve never goes back, and ends at
the completion. No point of the current day, none of the current
revision: a milestone no marked revision forecasts has no point.

Nothing is kept for the diagram: the dates of a milestone in a marked revision are lines of ``task``
that do not change (WF-DAT-0030), read by lineage (``milestone_forecasts``). The revision of the
day — the current one, else the last marked — gives the milestones, their ``label`` and their
``completed_on``: a lineage inscribed that is no milestone there (a duration given since, subtasks)
is not rendered, its inscription left as it is (#2498); a milestone completed then reopened is not
completed (WF-RAE-0030). A revision marked is read when it kept the indicators of the project, which
only a project In progress does (US-1670/L1).

Declared by US-1660/L1, the socle of EP-10; ``at`` is the instant of the computation, read by the
caller.
"""

from datetime import UTC, date, datetime, time
from typing import TYPE_CHECKING, Any

from waterfall.core.indicators.interface.project_indicators import current_day_reading
from waterfall.core.indicators.interface.stored_documents import kept_revisions
from waterfall.core.indicators.shaping import context_document, instant
from waterfall.core.planning.interface import (
    milestone_forecasts,
    tasks_for_indicators,
    tracked_milestones,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.indicators.interface.documents import Document
    from waterfall.core.planning.interface import IndicatorTask

COMPLETED = "completed"
MARKING, OVERDUE, COMPLETION = "marking", "overdue", "completion"


def _point(kind: str, marked_at: datetime, forecast: date) -> dict[str, str]:
    return {"kind": kind, "marked_at": instant(marked_at), "forecast_date": forecast.isoformat()}


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def _points(
    task: IndicatorTask,
    kept: list[tuple[UUID, datetime]],
    forecasts: Mapping[UUID, Mapping[UUID, date]],
    done: date | None,
) -> list[dict[str, str]]:
    """Give the points of a milestone: by marking that holds it, up to its completion."""
    points: list[dict[str, str]] = []
    held: date | None = None
    latest: datetime | None = None
    for revision_id, marked_at in kept:
        marked_on = marked_at.astimezone(UTC).date()
        if done is not None and marked_on >= done:
            break
        found = forecasts.get(revision_id, {}).get(task.lineage_id)
        if found is None:
            continue
        if found >= marked_on:
            points.append(_point(MARKING, marked_at, found))
            latest, held = marked_at, None
        elif found != held:
            where = _midnight(found) if latest is None else max(_midnight(found), latest)
            points.append(_point(OVERDUE, where, found))
            latest, held = where, found
    if done is not None:
        points.append(_point(COMPLETION, _midnight(done), done))
    return points


def milestone_points(
    task: IndicatorTask,
    kept: list[tuple[UUID, datetime]],
    forecasts: Mapping[UUID, Mapping[UUID, date]],
) -> dict[str, Any]:
    """Draw a milestone: its points by marking, then its completion if it has one.

    Pure: ``kept`` the revisions that kept the indicators, by their marking, earliest first;
    ``forecasts`` the finish of each milestone in each, by lineage. The numeric examples of
    WF-IND-0090 replay it without the database (US-4730).
    """
    done = task.completed_on if task.progress == COMPLETED else None
    return {
        "lineage_id": str(task.lineage_id),
        "label": task.label,
        "completed_on": None if done is None else done.isoformat(),
        "points": _points(task, kept, forecasts, done),
    }


def milestone_tracking(session: Session, project_id: UUID, at: datetime) -> Document:
    """Give the forecast finishes of the tracked milestones of a project, by marking."""
    reading = current_day_reading(session, project_id, at)
    tracked = set(tracked_milestones(session, project_id))
    tasks = [
        each
        for each in tasks_for_indicators(session, project_id, reading.basis.revision_id)
        if each.is_milestone and each.lineage_id in tracked
    ]
    kept = kept_revisions(session, project_id)
    forecasts = milestone_forecasts(
        session, project_id, [each.lineage_id for each in tasks], [each for each, _ in kept]
    )
    return {
        "context": context_document(reading.context),
        "milestones": [milestone_points(each, kept, forecasts) for each in tasks],
    }
