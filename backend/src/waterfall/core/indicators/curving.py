# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The curves of a scope of a project at a day, from one read (EP-10, "Les courbes").

The tasks, the lines of the revision computed R and of the reference Ref, the remaining to commit
of R are read once for all the scopes (``read_curve_sources``), the tracked lines of cost of each
scope after (``curves_of_scope``); the series are then drawn from them without the database
(``cost_curve_document``, ``earned_value_curves_document``), at the pace of the month, each line by
its parts rounded to the cent, as the estimate rounds them (WF-IND-0100, WF-IND-0110; US-1690/L4):

- ``reference_budget`` and ``planned_value``, the budgeted amounts of the lines of Ref of the scope
  spread over their tasks as Ref dates them, cumulated by month-end;
- ``earned_value``, those of the lines whose task is completed in R, by month of completion up to
  the day, a task of an occurred risk apart;
- ``actual_cost``, the tracked lines by month of their document up to the day;
- ``project_manager_projection``, from the actual cost at the day, the remaining to commit of each
  line of R spread over the part of its task after the day.

The reference budget reads, at each month-end, the reference then in force: each reference of the
project is in force from the marking of the revision it designates (a merge marking and designating
at once) to that of the next, so that an amendment merged moves
it by a step, at the point of the month of the merge, equal to the gap of the two references
cumulated at that point (``steps``; WF-IND-0100-A, US-2630/L2). The planned value is that of the
reference in force now alone: after an amendment, it totals the new budget (WF-DEV-0080-A).

The earned value is marked, as the budget is by an amendment, by the occurrence of a risk that
completes the tasks it abandons or reopens completed ones: a step on the day of its review of
occurrence, attributed to the risk (``OccurrenceMark``; WF-IND-0140-A, US-3120). The step follows
the current budgeted amount of the lines of Ref of each lineage of the detail of the occurrence,
signed (plus a task completed, minus a task reopened); the amount written serves only an
evaluation without detail. The series already carries it at the point of its
month, the step names it there and adds no point; a reading at a day before it does not carry it.

With the payment delays, the budget and the projection are those of the cash-out, each line shifted
by its own delay, the actual cost not; ``cash_out_by_month`` details it. A scope without a line in
Ref or in R and without cost has nothing to draw: its series have no point.
"""

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from waterfall.core.costs.interface import PROJECT, actual_cost_dates
from waterfall.core.estimate.interface import (
    end_of,
    lines_for_indicators,
    month_before,
    month_of,
    months_between,
    remaining_of_lines,
)
from waterfall.core.indicators.computing import Basis, completions, in_scope, read_lines
from waterfall.core.indicators.formulas import cost_index, schedule_index
from waterfall.core.indicators.series import (
    CashOutMonth,
    Point,
    Spreader,
    SpreadLine,
    cash_out_by_month,
    cumulative,
    cumulative_from,
    cumulative_until,
    events_by_month,
    spread_lines,
)
from waterfall.core.indicators.shaping import classified, context_document, money, unzoned_index
from waterfall.core.projects.interface import current_day
from waterfall.core.revisions.interface import reference_history
from waterfall.core.risks.interface import OccurrenceStep, occurrence_steps

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence
    from datetime import date, datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.cost_settings.interface import IndexThresholds
    from waterfall.core.costs.interface import CostScope
    from waterfall.core.estimate.interface import IndicatorLine, Month
    from waterfall.core.indicators.interface.documents import Document
    from waterfall.core.indicators.shaping import Context

type Dated = Sequence[tuple[date, Decimal]]


@dataclass(frozen=True, slots=True)
class InForce:
    """A reference of the project and the day it stands from: the marking of its revision."""

    since: date
    lines: tuple[IndicatorLine, ...]


@dataclass(frozen=True, slots=True)
class Step:
    """A step of the reference budget: the day of its point, and by how much the budget moves."""

    day: date
    amount: Decimal


@dataclass(frozen=True, slots=True)
class OccurrenceMark:
    """A step of the earned value: an occurrence, its day, and by how much it moves the value.

    ``amount`` is read from the current budgeted amount of the lines of Ref of each lineage of the
    detail of the occurrence; the amount written serves only an evaluation without detail.
    """

    risk_id: UUID
    label: str
    day: date
    amount: Decimal


@dataclass(frozen=True, slots=True)
class CurveReading:
    """What the curves of a scope are drawn from, at a day.

    ``reference`` are the lines of Ref of the scope, ``lines`` those of R with the remaining to
    commit of each, ``earned`` the budgeted amounts of the lines of Ref earned, by day of
    completion, ``costs`` the tracked lines of the scope by day of document, up to the day;
    ``spreader`` that of the computation, which spreads each line once for all its curves.
    ``earlier`` are the references the project had before this one, in the order they stood, and
    ``since`` the day this one stands from, the marking of the revision it designates (a merge
    marks and designates at once): none while the project has had a single reference.
    ``occurrences`` the steps of the earned value in the scope, those of the occurred risks of the
    revision up to the day, each read from the budgeted amount of the lines of Ref of the scope in
    each lineage of its detail.
    """

    day: date
    reference: tuple[IndicatorLine, ...]
    lines: tuple[tuple[IndicatorLine, Decimal], ...]
    earned: Dated
    costs: Dated
    spreader: Spreader = field(default_factory=Spreader, compare=False)
    earlier: tuple[InForce, ...] = ()
    since: date | None = None
    occurrences: tuple[OccurrenceMark, ...] = ()

    @property
    def is_drawn(self) -> bool:
        """Tell whether the scope has anything to draw: a line in Ref or in R, or a cost."""
        return bool(self.reference or self.lines or self.costs)


@dataclass(frozen=True, slots=True)
class CurveSources:
    """What the curves of every scope of a basis are drawn from, read once.

    The lines of Ref and of R, the remaining to commit of each line of R, the day of completion
    of the tasks completed in R: what does not depend on the scope; the spreader every scope
    shares, each line spread once for all of them (#3902); the occurrences of the occurred risks of
    the revision that completed or reopened tasks.
    """

    reference: tuple[IndicatorLine, ...]
    lines: tuple[IndicatorLine, ...]
    remaining: Mapping[UUID, Decimal]
    completed: Mapping[UUID, date]
    spreader: Spreader = field(default_factory=Spreader, compare=False)
    earlier: tuple[InForce, ...] = ()
    since: date | None = None
    occurrences: tuple[OccurrenceStep, ...] = ()


def earlier_references(session: Session, basis: Basis) -> tuple[tuple[InForce, ...], date | None]:
    """Read the references the project had before its reference now, and the day this one stands.

    The journal of the designations says them in order, the revision when each was marked, a
    designation that corrects the one before it left aside (``reference_history``; WF-IND-0100-A,
    #4815): the first reference stands from the origin of the curve, each amendment from its
    marking. They count only when the last is the reference of the basis. The revision a merge
    marks and designates at once (``basis.designated_at``) is the last, its designation not yet
    inscribed — added once: a journal that says it already, its last, is kept as it is (#4262). A
    project that has had a single reference has none before it, and its curves are drawn as they
    always were. ``references_before`` judges the history read here.
    """

    def lines_of(revision_id: UUID) -> tuple[IndicatorLine, ...]:
        return tuple(lines_for_indicators(session, basis.project_id, revision_id))

    return references_before(reference_history(session, basis.project_id), basis, lines_of)


def references_before(
    designated: Iterable[tuple[UUID, datetime]],
    basis: Basis,
    lines_of: Callable[[UUID], tuple[IndicatorLine, ...]],
) -> tuple[tuple[InForce, ...], date | None]:
    """Give the references before the one of the basis, and the day this one stands from.

    Pure: ``designated`` the references the project had, in order, each with its marking
    (``reference_history``); ``lines_of`` gives the lines of one, asked once for each reference
    before the last and never when there is none. A numeric example of WF-IND-0100 replays it
    (US-4730, #6610).
    """
    history = list(designated)
    if basis.designated_at is not None and (not history or history[-1][0] != basis.revision_id):
        history.append((basis.revision_id, basis.designated_at))
    if len(history) <= 1 or history[-1][0] != basis.reference_id:
        return (), None
    kept: dict[UUID, tuple[IndicatorLine, ...]] = {}
    earlier: list[InForce] = []
    for revision_id, marked_at in history[:-1]:
        if revision_id not in kept:
            kept[revision_id] = lines_of(revision_id)
        earlier.append(InForce(current_day(marked_at), kept[revision_id]))
    return tuple(earlier), current_day(history[-1][1])


def read_curve_sources(session: Session, basis: Basis) -> CurveSources:
    """Read, once for all the scopes, the lines, the remaining and the completions of a basis."""
    tasks, lines, reference = read_lines(session, basis)
    remaining = remaining_of_lines(tasks, lines).by_line
    earlier, since = earlier_references(session, basis)
    return CurveSources(
        tuple(reference),
        tuple(lines),
        remaining,
        completions(tasks),
        earlier=earlier,
        since=since,
        occurrences=occurrence_steps(session, basis.project_id, basis.revision_id),
    )


def _sign(amount: Decimal) -> int:
    """Give the sign of an amount: 1, 0 or -1."""
    return (amount > 0) - (amount < 0)


def occurrence_marks(
    sources: CurveSources, budgeted: Iterable[IndicatorLine], day: date, scope: CostScope
) -> tuple[OccurrenceMark, ...]:
    """Give the steps of the earned value of a scope: the occurrences up to the day, what they did.

    A scope counts what changes in it, the project as a narrower one: of each lineage of the
    detail (``OccurrenceStep.tasks``), the budgeted amount of the lines of the scope, signed as
    the amount written is (plus a task completed, minus a task reopened) — the part of the
    lineage the scope carries, as the series of the earned value reads it, which a task
    completes or reopens by its lines in the scope; none when nothing does (the contract). A task
    with lines in two subprojects steps in each by its lines there, and in the project by their
    sum, so that the step of the project is the sum of the steps of the subprojects. An
    occurrence written without that detail gives a step to the project alone, the amount written
    with it; the project keeps a step of nought when the lineages net to nothing, and when a
    lineage of the detail has no line of reference — a task the reference withdrew since the
    occurrence: no scope carries such a lineage.
    """
    held = tuple(budgeted)
    marks: list[OccurrenceMark] = []
    for each in sources.occurrences:
        if each.day > day:
            continue
        amount = each.amount
        if each.tasks is None:
            if scope != PROJECT:
                continue
        else:
            amount = Decimal(0)
            for line in held:
                if line.task_origin_risk_id is None:
                    written = each.tasks.get(line.task_lineage_id, Decimal(0))
                    amount += line.budgeted_amount * _sign(written)
            if amount == 0 and scope != PROJECT:
                continue
        marks.append(OccurrenceMark(each.risk_id, each.label, each.day, amount))
    return tuple(marks)


def curves_of_scope(
    session: Session, project_id: UUID, sources: CurveSources, day: date, scope: CostScope
) -> CurveReading:
    """Give what the curves of a scope are drawn from at a day: the sources, narrowed to it.

    Only the tracked lines of cost of the scope, in the project, are read here.
    """
    budgeted = tuple(line for line in sources.reference if in_scope(scope, line.subproject_id))
    earned = [
        (done, line.budgeted_amount)
        for line in budgeted
        if line.task_origin_risk_id is None
        and (done := sources.completed.get(line.task_lineage_id)) is not None
    ]
    return CurveReading(
        day,
        budgeted,
        tuple(
            (line, sources.remaining.get(line.node_id, Decimal(0)))
            for line in sources.lines
            if in_scope(scope, line.subproject_id)
        ),
        earned,
        actual_cost_dates(session, project_id, day, scope),
        sources.spreader,
        tuple(
            InForce(
                each.since,
                tuple(held for held in each.lines if in_scope(scope, held.subproject_id)),
            )
            for each in sources.earlier
        ),
        sources.since,
        occurrence_marks(sources, budgeted, day, scope),
    )


def read_curves(session: Session, basis: Basis, day: date, scope: CostScope) -> CurveReading:
    """Read what the curves of a scope are drawn from, at a day, on the revisions of a basis."""
    sources = read_curve_sources(session, basis)
    return curves_of_scope(session, basis.project_id, sources, day, scope)


def _spread(
    lines: Iterable[IndicatorLine], reading: CurveReading, *, delayed: bool
) -> tuple[dict[Month, Decimal], date | None]:
    """Spread the budgeted amounts of lines by month; give the parts and the day the last one ends.

    The end is that of the last task, shifted by its delay.
    """
    held = list(lines)
    spreads = [
        SpreadLine(line.budgeted_amount, line.placement, line.payment_delay_days) for line in held
    ]
    shares = spread_lines(spreads, delayed=delayed, spreader=reading.spreader)
    ends = [
        line.placement.finish.day + _delay(line.payment_delay_days, delayed=delayed)
        for line in held
    ]
    return shares, max(ends, default=None)


def _budget(reading: CurveReading, *, delayed: bool) -> tuple[dict[Month, Decimal], list[Point]]:
    """Return the parts of the reference budget by month, and its cumulative series.

    The series runs on to the month of the end of the last task, shifted by its delay: it reaches
    the budget there and does not move after (WF-IND-0100, WF-IND-0110). It is that of the
    reference now in force alone: the planned value of an amendment merged totals the new budget
    (WF-DEV-0080-A).
    """
    shares, end = _spread(reading.reference, reading, delayed=delayed)
    return shares, cumulative(shares, through=end)


def _total_at(shares: Mapping[Month, Decimal], month: Month) -> Decimal:
    """Add up the parts of a reference up to a month, that month included, to the cent.

    From ``0.00``: a month before the first part, which a step of an amendment may draw, is nought
    to the cent, as ``Money`` writes it (#4814).
    """
    return sum((part for each, part in shares.items() if each <= month), Decimal("0.00"))


def _in_force(since: Sequence[date], day: date) -> int:
    """Give the rank of the reference in force at a day: the last marked by then, else the first."""
    return max((rank for rank, each in enumerate(since) if each <= day), default=0)


def _budget_with_amendments(
    reading: CurveReading, *, delayed: bool
) -> tuple[Month | None, list[Point], list[Step]]:
    """Return the first month of the reference budget, its series and its steps.

    Each month-end reads the reference then in force: each stands from the marking of the revision
    it designates to the next's.
    The step of a month where the reference changed is the gap of the two cumulated at that
    month-end, on the point of that month (WF-IND-0100-A), drawn even when that gap is nought, as
    when neither reference plans anything by then: « les avenants y apparaissent comme des
    marches » (#4814). A designation corrected is no earlier reference, and draws none (US-4080/L1).
    The series runs on, flat, to the month of a change merged after the last amount of both, the
    step on its point, the series at the budget of the new reference there (#5917).
    Without an earlier reference, the series of the reference now alone, and no step.
    """
    if not reading.earlier or reading.since is None:
        shares, points = _budget(reading, delayed=delayed)
        return (min(shares) if shares else None), points, []
    versions = [*reading.earlier, InForce(reading.since, reading.reference)]
    spread = [_spread(each.lines, reading, delayed=delayed) for each in versions]
    shared = [shares for shares, _ in spread if shares]
    if not shared:
        return None, [], []
    since = [each.since for each in versions]
    changes = [month_of(day) for day in since[1:]]
    # The series starts at the month before the first amount, or before the month of the first
    # change of reference if it is earlier: the step stands on the point of that month.
    first = min([*(min(shares) for shares in shared), *changes])
    # It runs on, flat, to the month of a change of reference merged after the last amount of
    # either: the step stands on that point, and the series reaches the new budget there (#5917).
    ends = [month_of(end) for _, end in spread if end is not None]
    last = max([*ends, *(max(shares) for shares in shared), *changes])
    points = [Point(end_of(month_before(first)), Decimal("0.00"))]
    steps: list[Step] = []
    before = _in_force(since, points[0].day)
    for month in months_between(first, last):
        here = _in_force(since, end_of(month))
        points.append(Point(end_of(month), _total_at(spread[here][0], month)))
        if here != before:
            gap = _total_at(spread[here][0], month) - _total_at(spread[before][0], month)
            steps.append(Step(end_of(month), gap))
        before = here
    return first, points, steps


def _delay(days: int, *, delayed: bool) -> timedelta:
    return timedelta(days=days if delayed else 0)


def _costs(reading: CurveReading, first: Month | None) -> list[Point]:
    """Return the actual cost up to the day, drawn from the origin of the budget when it has one.

    A scope that has lines and no document is drawn at zero (WF-IND-0100); one with nothing to
    draw has no point.
    """
    if not reading.is_drawn:
        return []
    origin = first if first is not None else month_of(reading.day)
    return cumulative_until(reading.costs, reading.day, from_month=origin)


def _total(events: Iterable[tuple[date, Decimal]]) -> Decimal:
    return sum((amount for _, amount in events), Decimal(0))


def _series(name: str, points: Iterable[Point]) -> dict[str, object]:
    return {
        "name": name,
        "points": [
            {"date": point.day.isoformat(), "amount": money(point.amount)} for point in points
        ],
    }


def _steps_document(steps: Iterable[Step]) -> list[dict[str, str]]:
    """Write the steps as the contract writes them: only amendments move the reference budget."""
    return [
        {"date": step.day.isoformat(), "amount": money(step.amount), "cause": "amendment"}
        for step in steps
    ]


def _occurrences_document(marks: Iterable[OccurrenceMark]) -> list[dict[str, str]]:
    """Write the occurrences as the contract writes the steps of the earned value."""
    return [
        {
            "date": mark.day.isoformat(),
            "amount": money(mark.amount),
            "cause": "risk_occurrence",
            "risk_id": str(mark.risk_id),
            "risk_label": mark.label,
        }
        for mark in marks
    ]


def _cash_out_document(months: Iterable[CashOutMonth]) -> list[dict[str, str]]:
    return [
        {
            "month": f"{each.month.year:04d}-{each.month.month:02d}",
            "past": money(each.past),
            "forecast": money(each.forecast),
        }
        for each in months
    ]


def cost_curve_document(
    reading: CurveReading, context: Context, *, payment_delays: bool
) -> Document:
    """Write the cumulative costs of a scope as the contract writes them (``CurveSeries``).

    The reference budget, the actual cost up to the day, then the projection of the project
    manager, which starts there and ends at the actual cost plus the remaining to commit; with the
    payment delays, the cash-out by month besides (WF-IND-0100). The steps are the amendments
    merged, each at the point of the month of its merge (WF-IND-0100-A, US-2630/L2).
    """
    day = reading.day
    first, budget, steps = _budget_with_amendments(reading, delayed=payment_delays)
    to_come = spread_lines(
        (
            SpreadLine(left, line.placement, line.payment_delay_days)
            for line, left in reading.lines
            if left != 0
        ),
        as_of=day,
        delayed=payment_delays,
        spreader=reading.spreader,
    )
    projection = cumulative_from(to_come, day, _total(reading.costs)) if reading.is_drawn else []
    cash_out = None
    if payment_delays:
        past = events_by_month(reading.costs, until=day)
        cash_out = _cash_out_document(cash_out_by_month(past, to_come))
    return {
        "context": context_document(context),
        "payment_delays": payment_delays,
        "series": [
            _series("reference_budget", budget),
            _series("actual_cost", _costs(reading, first)),
            _series("project_manager_projection", projection),
        ],
        "steps": _steps_document(steps),
        "cash_out_by_month": cash_out,
    }


def earned_value_curves_document(reading: CurveReading, context: Context) -> Document:
    """Write the curves of the earned value of a scope as the contract writes them.

    The planned value, to the end of the reference; the earned value, by month of completion; the
    actual cost, by month of document, both up to the day (WF-IND-0110). The steps are the
    occurrences of the risks that completed or reopened tasks, each on its day (WF-IND-0140-A).
    """
    shares, planned = _budget(reading, delayed=False)
    origin = min(shares) if shares else month_of(reading.day)
    earned = (
        cumulative_until(reading.earned, reading.day, from_month=origin) if reading.is_drawn else []
    )
    return {
        "context": context_document(context),
        "payment_delays": False,
        "series": [
            _series("planned_value", planned),
            _series("earned_value", earned),
            _series("actual_cost", _costs(reading, min(shares) if shares else None)),
        ],
        "steps": _occurrences_document(reading.occurrences),
        "cash_out_by_month": None,
    }


def _cumulated(points: Sequence[Mapping[str, str]]) -> Callable[[str], Decimal]:
    """Give a cumulative series as its reading at a day: the last point not after it, else nought.

    The days are listed once, however many days are read.
    """
    days = [point["date"] for point in points]

    def at(day: str) -> Decimal:
        found = bisect_right(days, day)
        return Decimal(points[found - 1]["amount"]) if found else Decimal(0)

    return at


def _named(curves: Document, name: str) -> Sequence[Mapping[str, str]]:
    """Give the points of a series of the earned value curves, by its name."""
    [series] = [each for each in curves["series"] if each["name"] == name]
    return series["points"]


def curve_indices(
    curves: Document, planned_at_day: Decimal, thresholds: IndexThresholds
) -> list[Document]:
    """Give the cost and schedule indices at each point of the earned value of some curves.

    Read on the cumulated values of the series themselves (WF-IND-0130, WF-IND-0110; US-4700): at
    each point of ``earned_value``, the earned value over the actual cost of that date, and over the
    planned value of that date, each not computable while its denominator is nought, never zero
    (WF-IND-0010). The planned value of the last point, at the date of the calculation, is
    ``planned_at_day`` — the series ends at month-ends, which the day is not —, the one the
    indicators of the scope carry, so that the last point is the pair they show. The zone of each
    index is classified on the ``thresholds`` of the day (WF-REF-0130, WF-REF-0170), so that the
    curves a marking kept, whose document is not rewritten, are read as the curves of the day.
    """
    earned = _named(curves, "earned_value")
    spent, planned = (
        _cumulated(_named(curves, "actual_cost")),
        _cumulated(_named(curves, "planned_value")),
    )
    found: list[Document] = []
    for position, point in enumerate(earned):
        on, gained = point["date"], Decimal(point["amount"])
        value = planned_at_day if position == len(earned) - 1 else planned(on)
        both = {
            "cost_index": unzoned_index(cost_index(gained, spent(on))),
            "schedule_index": unzoned_index(schedule_index(gained, value)),
        }
        found.append({"date": on, **classified(both, thresholds)})
    return found
