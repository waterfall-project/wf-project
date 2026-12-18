# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The curves and the workload of the witness, read from its revisions (EP-02/L24, #287).

The revisions are read in ``wftools.mockindicators``: here their amounts are spread in time —
the reference budget on the dates of the reference in force, stepped at each amendment, the
actual cost at the dates of its documents, the remaining to commit on the dates of the current
revision after today (WF-IND-0100, WF-IND-0110) — and their labour hours by month, against the
capacity of each role (WF-DEV-0070). A curve is read at the pace of the month, each point the
cumulative amount at the end of its month, from the end of the month before its first amount
(WF-IND-0100, WF-IND-0110, WF-DAT-0040); the day of the calculation is one point more on the series
that stop or start there; an amendment steps the reference budget at the point of its month.
Each value counts the work of its day; to be replaced by the kernel of EP-08 to EP-11.
"""

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, cast

from wftools import mockhistory
from wftools.mockcalendar import Calendar, Instant
from wftools.mockindicators import (
    END_OF_DAY,
    PROJECT,
    Cost,
    Flow,
    Reading,
    actual,
    budgeted,
    context,
    earned,
    indices_at,
    over,
    remaining_of,
)
from wftools.mockstructure import CENT, JsonObject, JsonValue, decimal, money
from wftools.mockwitness import TODAY, by_identifier, fixture

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from wftools import mockcore


def budget_flows(base: Reading, *, delays: bool = False, scope: str = PROJECT) -> list[Flow]:
    """Return the reference budget of a scope spread on the dates of the reference, by task."""
    return [
        over(base.bearer(line), line.amounts.budgeted, base.delays[line.number] if delays else 0)
        for line in budgeted(base, scope)
    ]


def remaining_flows(reading: Reading, *, delays: bool = False, scope: str = PROJECT) -> list[Flow]:
    """Return the remaining to commit of a scope spread on the dates of the current revision.

    Each line over the hours its task has left to work after the day of the reading; one whose
    task is past its finish whole at the day of the reading (WF-IND-0100, WF-RAE-0040). With the
    payment delays, each shifted by its line's, and a provision of a risk identified, which bears
    none, at the date of its task — its finish, or the day of the reading when it is past. The
    lines of the scope alone: the project, a subproject or none (WF-IND-0020).
    """
    after = Instant(reading.day, END_OF_DAY)
    flows: list[Flow] = []
    for line in reading.lines:
        amount = remaining_of(reading, line)
        if amount == 0 or not reading.in_scope(line, scope):
            continue
        placed = reading.bearer(line)
        calendar, delay = placed.calendar, reading.delays[line.number] if delays else 0
        if delays and mockhistory.is_provision(line):
            at = max(Instant(placed.finish.day, END_OF_DAY), after)
            flows.append(Flow(amount, calendar, at, at))
        else:
            flows.append(ahead(reading, line, amount, delay))
    return flows


def ahead(reading: Reading, line: mockcore.Row, amount: Decimal, delay: int = 0) -> Flow:
    """Return what is left of a line spread over the hours its task works after the reading.

    Over the part of the duration of its task after the day of the reading, pro rata of the
    hours of work: all its hours for a task not started, those after the day for one started or
    late to start; whole at the day of the reading for a task past its finish — in its month, for
    the workload (WF-IND-0100, WF-RAE-0040, WF-DEV-0070).
    """
    after = Instant(reading.day, END_OF_DAY)
    placed = reading.bearer(line)
    calendar = placed.calendar
    if placed.finish <= after:
        return Flow(amount, calendar, after, after, delay)
    return Flow(amount, calendar, max(placed.start, after), placed.finish, delay)


@dataclass(frozen=True, slots=True)
class _Placed:
    """A flow with what its calendar says of its bounds, once: the hours elapsed at each."""

    flow: Flow
    first: date
    last: date
    started: Decimal
    finished: Decimal

    @property
    def span(self) -> Decimal:
        """Return the hours of work the flow is spent over; none for one spent at once."""
        return self.finished - self.started

    def by(self, elapsed: Decimal) -> Decimal:
        """Return what the flow has spent when so many hours of its calendar have elapsed.

        What ``Flow.by`` returns at that day: the hours elapsed are clamped to the bounds of the
        flow, the hours of work of a calendar growing with its instants.
        """
        if self.span <= 0:
            return Decimal(0)
        done = min(max(elapsed, self.started), self.finished) - self.started
        return self.flow.amount * done / self.span


@dataclass(frozen=True, slots=True)
class Spread:
    """Some flows summed at any day: what they have spent by the end of it, to the cent.

    Each flow counts what it has spent rounded to the cent, a half away from nought, as each of its
    parts is (``parts``): the curve at a month-end is the sum of the parts of its lines up to that
    month, those the projection of spending sums by month (US-1690/L4, #3564, #3590).

    The flows in the order they begin and in the order they are spent whole, with the sum of the
    amounts spent whole by each of the latter: at a day, those spent whole are summed at once, and
    the few under way — the tasks of a structure of a thousand are a dozen at a time — are read one
    by one, among the flows begun or among those not spent whole, whichever are the fewer.
    """

    by_first: tuple[_Placed, ...]
    by_last: tuple[_Placed, ...]
    firsts: tuple[date, ...]
    lasts: tuple[date, ...]
    whole: tuple[Decimal, ...]

    @classmethod
    def of(cls, flows: Iterable[Flow]) -> Spread:
        """Return some flows ready to be summed at any day."""
        placed = [
            _Placed(
                flow,
                flow.first,
                flow.last,
                flow.calendar.elapsed(flow.start),
                flow.calendar.elapsed(flow.finish),
            )
            for flow in flows
        ]
        by_first = tuple(sorted(placed, key=lambda each: each.first))
        by_last = tuple(sorted(placed, key=lambda each: each.last))
        total, sums = Decimal(0), [Decimal(0)]
        for each in by_last:
            total += to_cent(each.flow.amount)
            sums.append(total)
        return cls(
            by_first,
            by_last,
            tuple(each.first for each in by_first),
            tuple(each.last for each in by_last),
            tuple(sums),
        )

    def by(self, day: date) -> Decimal:
        """Return what the flows have spent by the end of a day, each rounded to the cent."""
        ended, begun = bisect_right(self.lasts, day), bisect_right(self.firsts, day)
        if begun <= len(self.by_last) - ended:
            under_way = [each for each in self.by_first[:begun] if each.last > day]
        else:
            under_way = [each for each in self.by_last[ended:] if each.first <= day]
        total = self.whole[ended]
        elapsed: dict[tuple[Calendar, int], Decimal] = {}
        for each in under_way:
            key = (each.flow.calendar, each.flow.delay)
            if key not in elapsed:
                shifted = Instant(day - timedelta(days=each.flow.delay), END_OF_DAY)
                elapsed[key] = each.flow.calendar.elapsed(shifted)
            total += to_cent(each.by(elapsed[key]))
        return total


def to_cent(amount: Decimal) -> Decimal:
    """Round an amount to the cent, a half away from nought, as ``Money`` is (#2773)."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def month_end(day: date) -> date:
    """Return the last day of the month of a day."""
    following = (day.replace(day=1) + timedelta(days=32)).replace(day=1)
    return following - timedelta(days=1)


def month_before(day: date) -> date:
    """Return the last day of the month before that of a day: the origin of a curve."""
    return day.replace(day=1) - timedelta(days=1)


def month_ends(start: date, stop: date) -> list[date]:
    """Return the ends of the months from that of a day to that of another, both included."""
    found: list[date] = []
    end = month_end(start)
    while end <= month_end(stop):
        found.append(end)
        end = month_end(end + timedelta(days=1))
    return found


def days_of(flows: Sequence[Flow], since: Iterable[date] = ()) -> list[date]:
    """Return the days a curve of some flows is read at: the ends of their months (WF-IND-0100).

    From the end of the month before the first flow begins — or before an earlier day given, the
    step of an amendment —, where the curve starts at nought, to the end of the month the last is
    spent whole — or of a later day given, an amendment merged after it, the curve flat to its
    step (#5917) —, each point the cumulative amount at the end of its month.
    """
    held = list(since)
    first = month_before(min([*(flow.first for flow in flows), *held]))
    return month_ends(first, max([*(flow.last for flow in flows), *held]))


def up_to(origin: date, day: date) -> list[date]:
    """Return the days a series that stops at the day of the calculation is read at.

    Its origin, the end of each month after it and before the day, and the day itself, one point
    more (WF-IND-0100, WF-IND-0110).
    """
    return sorted({origin, day, *(end for end in month_ends(origin, day) if origin < end < day)})


def _points(values: Iterable[tuple[date, Decimal]]) -> list[JsonValue]:
    return [{"date": day.isoformat(), "amount": money(amount)} for day, amount in values]


@dataclass(frozen=True, slots=True)
class Era:
    """A reference revision in force from a day.

    The first from the start, each other produced by an amendment, which steps the reference
    budget at the point of the month of its day (WF-IND-0100-A, WF-REV-0040).
    """

    since: date
    base: Reading


def budget_series(
    eras: Sequence[Era], *, delays: bool = False, scope: str = PROJECT
) -> tuple[list[JsonValue], list[JsonValue]]:
    """Return the cumulative reference budget of a scope, by the reference in force, and its steps.

    At the end of each month, each point the cumulated of the reference in force then; from the
    end of the month before the first amount, or before the month of an amendment if it is earlier,
    to the month the last is spent, or that of an amendment if it is later (#5917).
    At the point of the month of an amendment, a step: the gap of the two references cumulated at
    that month-end, nought when neither plans anything by then — an amendment is a step all the
    same (WF-IND-0100-A, #4814; DECISIONS, « La marche d'un avenant au point de son mois »). No
    point and no step for a scope no reference budgets a line of.
    """
    flows = [budget_flows(era.base, delays=delays, scope=scope) for era in eras]
    if not any(flows):
        return [], []
    found = days_of([f for each in flows for f in each], [era.since for era in eras[1:]])
    spreads = [Spread.of(each) for each in flows]
    values: list[tuple[date, Decimal]] = []
    steps: list[JsonValue] = []
    before = _in_force(eras, found[0])
    for each in found:
        here = _in_force(eras, each)
        values.append((each, spreads[here].by(each)))
        if here != before:
            change = spreads[here].by(each) - spreads[before].by(each)
            steps.append({"date": each.isoformat(), "amount": money(change), "cause": "amendment"})
        before = here
    return _points(values), steps


def _in_force(eras: Sequence[Era], day: date) -> int:
    """Return the rank of the era in force at the end of a day: the last begun by then."""
    return max(rank for rank, era in enumerate(eras) if rank == 0 or era.since <= day)


def actual_series(costs: list[Cost], origin: date, day: date) -> list[JsonValue]:
    """Return the cumulative actual cost by date of document, month by month up to the day.

    Each point the lines dated by the end of its month, the last the day of the calculation
    (WF-IND-0100, WF-IND-0110).
    """
    return _points((each, actual(costs, each)) for each in up_to(origin, day))


def in_scope(costs: Iterable[Cost], scope: str) -> list[Cost]:
    """Return the lines of actual cost of a scope: all for the project (WF-IND-0020)."""
    return [cost for cost in costs if cost.counts_in(scope)]


def cost_curve(
    reading: Reading,
    eras: Sequence[Era],
    costs: list[Cost],
    *,
    delays: bool = False,
    scope: str = PROJECT,
) -> JsonObject:
    """Return the curve of the cumulative costs of a scope (`CurveSeries`, WF-IND-0100).

    The reference budget by the dates of the reference in force, stepped at each amendment; the
    actual cost by date of document up to today; beyond, the projection of the project manager,
    the remaining spread on the dates of the current revision. With the payment delays, each
    amount shifted by its line's, the provisions of the risks identified at the date of their
    task: the disbursements, past and to come, by month. Of a subproject, or of what belongs to
    none, the lines of that scope alone, and a step the gap of the cumulated of its lines — none
    for a scope no reference budgets a line of (`scope`, WF-IND-0020). A scope without a line in any
    reference nor in the current revision, nor a line of actual cost, has nothing to draw: its three
    series without a point, no step, no month of disbursement.
    """
    day = reading.day
    costs = in_scope(costs, scope)
    budget_points, steps = budget_series(eras, delays=delays, scope=scope)
    flows = remaining_flows(reading, delays=delays, scope=scope)
    drawn = bool(budget_points or costs or flows)
    if budget_points:
        origin = date.fromisoformat(cast("str", cast("JsonObject", budget_points[0])["date"]))
    else:
        origin = month_before(min((cost.on for cost in costs), default=day))
    spent = actual(costs, day)
    projection = [day, *(each for each in (days_of(flows) if flows else []) if each > day)]
    cash_out = (cash_out_by_month(flows, costs, day) if drawn else []) if delays else None
    left = Spread.of(flows)
    return {
        "context": context(reading, stored=reading.is_stored, scope=scope),
        "payment_delays": delays,
        "series": [
            {"name": "reference_budget", "points": budget_points},
            {"name": "actual_cost", "points": actual_series(costs, origin, day) if drawn else []},
            {
                "name": "project_manager_projection",
                # It starts from the actual cost at the day (WF-IND-0100): what is past its
                # finish, whole at that day, is in the point of the end of its month.
                "points": _points(
                    (each, spent + (left.by(each) if each > day else Decimal(0)))
                    for each in (projection if drawn else [])
                ),
            },
        ],
        "steps": steps,
        "cash_out_by_month": cash_out,
        # The indices of each month come with the earned value curves (#6350).
        "indices": None,
    }


def cash_out_by_month(flows: list[Flow], costs: list[Cost], day: date) -> list[JsonValue]:
    """Return the disbursements by month, from the first document to the last flow to come.

    The past by month of date of document, up to the day of the calculation — the lines of cost
    carry no delay of payment —; what is to come by month of the flows shifted by theirs; the
    month of the calculation both (WF-IND-0100).
    """
    first = min((cost.on for cost in costs), default=day).replace(day=1)
    last = month_end(max((flow.last for flow in flows), default=day))
    months: list[JsonValue] = []
    end, before = month_end(first), Decimal(0)
    spread = Spread.of(flows)
    while end <= last:
        future = spread.by(end)
        start = end.replace(day=1)
        past = sum((cost.amount for cost in costs if start <= cost.on <= min(end, day)), Decimal(0))
        months.append(
            {
                "month": end.strftime("%Y-%m"),
                "past": money(past),
                "forecast": money(future - before),
            }
        )
        end, before = month_end(end + timedelta(days=1)), future
    return months


def earned_value_curves(reading: Reading, base: Reading, costs: list[Cost]) -> JsonObject:
    """Return the curves of earned value (`CurveSeries`, WF-IND-0110).

    At the pace of the month (WF-IND-0110): the planned value on the reference in force,
    recomputed whole on it (WF-DEV-0080), to its end; the earned value by date of completion —
    a task completed steps it at the point of its month — and the actual cost by date of
    document, up to today, one point more.
    """
    day = reading.day
    flows = budget_flows(base)
    found = days_of(flows)
    earned_days = up_to(found[0], day)
    planned = Spread.of(flows)
    curves: JsonObject = {
        "context": context(reading, stored=reading.is_stored),
        "payment_delays": False,
        "series": [
            {"name": "planned_value", "points": _points((d, planned.by(d)) for d in found)},
            {
                "name": "earned_value",
                "points": _points((d, earned(reading, d)) for d in earned_days),
            },
            {"name": "actual_cost", "points": actual_series(costs, found[0], day)},
        ],
        "steps": [],
        "cash_out_by_month": None,
    }
    return {**curves, "indices": curve_indices(curves, base)}


def curve_indices(curves: JsonObject, base: Reading) -> list[JsonValue]:
    """Return the indices at each point of the earned value of some curves (WF-IND-0130; #6350).

    Read on the cumulated values of the series themselves: at each date of the series
    ``earned_value``, the earned value over the actual cost of that date, and over the planned
    value the reference ``base`` spreads at that date — the series ``planned_value`` at a month-end,
    its spread at the day of the calculation, which no month ends at.
    """
    planned = Spread.of(budget_flows(base))
    spent = {
        cast("str", point["date"]): Decimal(cast("str", point["amount"]))
        for point in _named(curves, "actual_cost")
    }
    found: list[JsonValue] = []
    for point in _named(curves, "earned_value"):
        on = date.fromisoformat(cast("str", point["date"]))
        gained = Decimal(cast("str", point["amount"]))
        # The actual cost stops at the day like the earned value: both have the same dates.
        found.append(indices_at(on, gained, spent[cast("str", point["date"])], planned.by(on)))
    return found


def _named(curves: JsonObject, name: str) -> list[JsonObject]:
    """Return the points of a series of some curves, by its name."""
    [series] = [each for each in cast("list[JsonObject]", curves["series"]) if each["name"] == name]
    return cast("list[JsonObject]", series["points"])


# --- The parts of a line ------------------------------------------------------------------------


def parts(
    flow: Flow, quantum: Decimal = CENT, rounding: str = ROUND_HALF_EVEN
) -> dict[str, Decimal]:
    """Return the parts of a line in the months it loads, rounded so that they sum to its total.

    Each month what the flow has spent by its end, cumulated and rounded to the quantum — the
    hundredth of an hour, or the cent, a half away from nought, for an amount (``Money``) —,
    less what the months before it already hold: a part is the difference of two roundings of a
    cumulative amount that never falls, so it is never negative, and the last cumulative being the
    whole line, the sum of the parts is the total of the line, rounded. Every total — of a month,
    a task, a role, a category, a nature — is a sum of parts already rounded, which holds the
    equalities of the Vérif of WF-DEV-0090 and WF-DEV-0100 to the hundredth (EP-10, « Les parts
    d'une ligne s'arrondissent de façon que leur somme soit son total »). A month the rounding
    leaves at nought is not one the line loads (#3096).
    """
    found: dict[str, Decimal] = {}
    ends = month_ends(flow.first, flow.last)
    before = Decimal(0)
    for end in ends:
        # The last month closes on the whole line, whatever the flow says at its end.
        cumulated = flow.amount if end == ends[-1] else flow.by(end)
        done = cumulated.quantize(quantum, rounding=rounding)
        if part := done - before:
            found[end.strftime("%Y-%m")] = part
        before = done
    return found


def summed(each: Iterable[dict[str, Decimal]]) -> dict[str, Decimal]:
    """Return some parts summed month by month, in the order of the months."""
    found: dict[str, Decimal] = {}
    for months in each:
        for month, part in months.items():
            found[month] = found.get(month, Decimal(0)) + part
    return {month: found[month] for month in sorted(found) if found[month]}


# --- The workload -------------------------------------------------------------------------------


def org_subtree(org: str) -> set[str]:
    """Return a node of the organisation and the nodes under it (WF-REF-0070)."""
    found = {org}
    for node in fixture("org_nodes"):
        if node["parent_id"] in found:
            found.add(node["org_node_id"])
    return found


REMAINING = frozenset({"marked_remaining", "current_remaining"})
"""The bases of the workload that are a remaining to commit (WF-DEV-0070)."""


def _hours_of(reading: Reading, line: mockcore.Row, basis: str) -> dict[str, Decimal]:
    """Return the hours of a labour line by month, on the basis asked (WF-DEV-0070).

    On the remaining to commit, over the part of its task after the day of the calculation, whole
    at that day when the task is past its finish; otherwise over the whole of its task.
    """
    if basis in REMAINING:
        return parts(ahead(reading, line, line.hours))
    return parts(over(reading.bearer(line), line.hours))


def _task(reading: Reading, number: int, months: dict[str, Decimal]) -> JsonObject:
    """Return a task of the detail of a role: its node, its row, its dates, its hours by month."""
    row = reading.by_number[number]
    facet = reading.task(number)
    return {
        "node_id": row.node["node_id"],
        "row_number": row.node["row_number"],
        "label": facet["label"],
        "start": facet["start"],
        "finish": facet["finish"],
        "hours": decimal(sum(months.values(), Decimal(0))),
        "months": [{"month": month, "hours": decimal(hours)} for month, hours in months.items()],
    }


def _started(task: JsonObject) -> tuple[str, Decimal, int]:
    """Return what orders the tasks of a role: their start, then their row in the plan."""
    start = cast("JsonObject", task["start"])
    hours = Decimal(cast("str", start["hours"]))
    return cast("str", start["date"]), hours, cast("int", task["row_number"])


def tasks_of(
    reading: Reading, lines: Sequence[mockcore.Row], basis: str
) -> list[tuple[JsonObject, dict[str, Decimal]]]:
    """Return the tasks that bear some labour lines of a role, with their hours by month.

    The lines of a task summed (WF-DEV-0090), each by its parts rounded; on the remaining to
    commit, the lines of a task completed are left out by the caller. In the order of their start,
    then of the plan (decision of the author of 2026-11-14, #3181).
    """
    by_task: dict[int, list[dict[str, Decimal]]] = {}
    for line in lines:
        by_task.setdefault(cast("int", line.parent), []).append(_hours_of(reading, line, basis))
    summed_by_task = {number: summed(each) for number, each in by_task.items()}
    found = [(_task(reading, number, months), months) for number, months in summed_by_task.items()]
    return sorted(found, key=lambda pair: _started(pair[0]))


def workload(reading: Reading, basis: str, org: str | None = None) -> JsonObject:
    """Return the workload of the project by role and by month (`WorkloadPlan`, WF-DEV-0070).

    The hours of the labour lines, each spread over its task pro rata of its hours of work in
    each month — on the remaining to commit, of the current revision or of a marked one, without
    the lines of the tasks completed, over the part of the task after the day of the calculation,
    the marking for a marked revision —, each
    active role with its capacity beside, its monthly hours, all its people counted
    (WF-REF-0100); over its capacity, a month is in alert. No ratio of the load to the capacity:
    the plan of a project presents none, the capacity being that of the whole installation —
    the aggregated workload keeps it (decision of the author on #375, option b, WF-PTF-0060).
    Filtered by a node of organisation, the roles under it alone. Each role details its tasks,
    their hours the parts of their lines, whose sum is the hours of the role in each month
    (WF-DEV-0090); a role, as a task, has only the months it loads (#3096).
    """
    kept = None if org is None else org_subtree(org)
    roles: list[JsonValue] = []
    for role in by_identifier("resource_roles", "resource_role_id"):
        if not role["is_active"] or (kept is not None and role["org_node_id"] not in kept):
            continue
        lines = [
            line
            for line in reading.lines
            if reading.facet(line)["resource_role_id"] == role["resource_role_id"]
            # What is left to work: never a task completed (WF-DEV-0070, WF-DEV-0090).
            and (basis not in REMAINING or reading.progress(line) != "completed")
        ]
        tasks = tasks_of(reading, lines, basis)
        capacity = Decimal(role["capacity"]["monthly_hours"])
        months: list[JsonValue] = [
            {
                "month": month,
                "hours": decimal(hours),
                "zone": "alert" if hours > capacity else "nominal",
            }
            for month, hours in summed(months for _, months in tasks).items()
        ]
        roles.append(
            {
                "resource_role_id": role["resource_role_id"],
                "label": role["label"],
                "org_node_id": role["org_node_id"],
                "capacity_monthly_hours": decimal(capacity.quantize(CENT)),
                "months": months,
                "tasks": [task for task, _ in tasks],
            }
        )
    named = {node["org_node_id"]: node["label"] for node in fixture("org_nodes")}
    return {
        # A marked revision is calculated at its marking (Vérif of WF-DEV-0070).
        "context": context(
            reading,
            stored=basis == "marked_remaining",
            at=reading.at if basis == "marked_remaining" else TODAY,
        ),
        "basis": basis,
        "org_node_id": org,
        "org_node_label": None if org is None else named[org],
        "monthly_totals": monthly_totals(cast("list[JsonObject]", roles)),
        "roles": roles,
    }


def monthly_totals(roles: list[JsonObject], key: str = "hours") -> list[JsonValue]:
    """Return the hours of the roles retained, month by month (`WorkloadPlan.monthly_totals`).

    From the first month a role loads to the last, without a gap, a month without load at nought:
    the label of the top of each bar, which the front does not sum (WF-DEV-0070, #1247). The
    amounts of the natures of a projection of spending, the same way (WF-DEV-0100).
    """
    totals: dict[str, Decimal] = {}
    for role in roles:
        for month in cast("list[JsonObject]", role["months"]):
            name = cast("str", month["month"])
            totals[name] = totals.get(name, Decimal(0)) + Decimal(cast("str", month[key]))
    found: list[JsonValue] = []
    if not totals:
        return found
    end = month_end(date.fromisoformat(f"{min(totals)}-01"))
    while (name := end.strftime("%Y-%m")) <= max(totals):
        value = totals.get(name, Decimal(0))
        found.append({"month": name, key: decimal(value) if key == "hours" else money(value)})
        end = month_end(end + timedelta(days=1))
    return found
