# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The readable core of the witness structure, dated and priced, read as ``listNodes`` reads it.

The core is described once in ``wftools.mockwitness`` (#287), the thousand tasks drawn about it
in ``wftools.mockstructure``: here the whole structure, the core first, is dated in hours of work
on the calendar of each task, its total float and its critical path found, its lines priced
(``wftools.mockdating``, WF-PLA-0010, WF-PLA-0100, WF-DEV-0020), its summaries summed
(WF-DEV-0050) and its lines consumed in the year their task starts, and its nodes emitted as
the server renders them, numbered from its first row (EP-02/L27, #376). The named examples of
``listNodes`` — ``nodes``, ``nodes_planning``, ``nodes_estimate``, ``nodes_milestone``,
``nodes_risk_occurred`` — are readings of this one tree, by ``subtree_of``, ``kinds``,
``search`` and the sort of the lines under each task (``wftools.mocksort``, #526), and the
``dependencies_*`` examples say what its computed values depend on: one identifier, one lineage
and one figure for each node, whatever the example (EP-02/L21).

The formulas of the dating are simple and said in ``wftools.mockdating``, to be replaced by the
kernel of EP-06 to EP-08. Nothing here reads the clock: the examples are read at
``mockwitness.TODAY``. The lines of the current revision show the quantities and the amount of
its previous review, the reference 101 as marked (``current``, WF-RAE-0040); the readings of a
marked revision show none.
"""

import functools
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import TYPE_CHECKING, cast

from wftools import mocktext
from wftools.mockcalendar import (
    Calendar,
    Instant,
    to_hours,
)
from wftools.mockdating import (
    Amounts,
    Dated,
    Span,
    awaiting_own_lines,
    float_of,
    payment_delay,
    price_spread,
    progress_at,
    schedule,
    span_of,
    tasks_in_order,
)
from wftools.mockids import universe
from wftools.mockstructure import (
    LABOUR_RATES,
    WITNESS,
    WITNESS_PRICING,
    JsonObject,
    JsonValue,
    Pricing,
    Projection,
    charged_subprojects,
    computable,
    decimal,
    described,
    labels,
    line_fields,
    money,
    share,
    task_fields,
)
from wftools.mockwitness import (
    CORE,
    INSCRIBED,
    MILESTONE_TRACKING,
    PLANNING_START,
    SCHEDULED_AT,
    TODAY,
    TRACKED,
    WEEKDAYS,
    Line,
    Task,
    WorkPackage,
    lineage_id,
    node_id,
    role_calendars,
)
from wftools.mockwitnessrisks import reference

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from datetime import date, datetime

    from wftools.mocksort import LineSort

READ_ON = TODAY.date()
"""The day the examples are read: the progress of the tasks is at that day."""


TASK, ESTIMATE_LINE = "task", "estimate_line"

PREVIOUS = (
    "previous_quantity",
    "previous_hours",
    "previous_unit_disbursement",
    "previous_reestimated_amount",
)
"""What a line keeps of the previous review of the remaining to commit (WF-RAE-0040)."""

NO_BUDGET = "no_budgeted_amount"
"""Why the physical progress of a summary without any budget cannot be computed (WF-IND-0010)."""


def lineage(number: int) -> str:
    """Return the identifier of the lineage of a node: 6nn for the core, generated otherwise."""
    return lineage_id(number)


# --- Emitting the nodes -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Row:
    """A node of the core as the readings filter it: its place in the tree, what it carries."""

    number: int
    parent: int | None
    row: int
    kind: str
    label: str
    node: JsonObject
    hours: Decimal = Decimal(0)
    amounts: Amounts = field(default_factory=Amounts)
    quantity: Decimal = Decimal(1)
    opened: list[JsonValue] | None = None
    """The fields a line closed on the main structure accepts on a differential (``opened``)."""


@dataclass(frozen=True, slots=True)
class Place:
    """Where a node sits: under which task, at which rank among its siblings, its row, its level.

    The rank counts the siblings in the order of the plan — the lines of the task, then its
    subordinates — from one, as the contract reads `Node.position` (#1183).
    """

    parent: Task | None
    position: int
    row: int
    level: int

    @property
    def bearing(self) -> Task:
        """Return the task that bears a line: a line is never a root."""
        if self.parent is None:
            message = "a line is borne by a task"
            raise ValueError(message)
        return self.parent


@dataclass(slots=True)
class _Emitter:
    """The nodes of the core in the order of the plan, numbered as they are made."""

    dated: Mapping[int, Dated]
    labels: Mapping[str, str]
    today: date
    rates: Mapping[str, Decimal] = field(default_factory=lambda: dict(LABOUR_RATES))
    projection: Projection = WITNESS
    previous: Mapping[int, Line] = field(default_factory=dict[int, Line])
    previous_spans: Mapping[int, Span] = field(default_factory=dict[int, Span])
    rows: list[Row] = field(default_factory=list[Row])
    row_of: dict[int, int] = field(default_factory=dict[int, int])
    charged: frozenset[str] = field(default_factory=charged_subprojects)
    roles: Mapping[str, Calendar] = field(default_factory=role_calendars)

    def task(self, task: Task, parent: Task | None, position: int, level: int) -> Amounts:
        """Append a task, its lines and its subordinates; return the amounts it sums."""
        place = Place(parent, position, self._number(task.number), level)
        facet = self._task_facet(self.dated[task.number])
        node = self._node(task.number, place, TASK, facet, task.origin_risk)
        if task.links:
            node["predecessors"] = in_plan_order(
                [
                    {
                        "predecessor_node_id": node_id(link.predecessor),
                        "link_type": link.link_type,
                        "lag": {"value": str(link.lag), "unit": link.unit},
                    }
                    for link in task.links
                ],
                # The rows of these predecessors alone, not of the whole structure (#7502).
                {
                    node_id(link.predecessor): self.row_of[link.predecessor]
                    for link in task.links
                    if link.predecessor in self.row_of
                }.__getitem__,
            )
        fields = task_fields(
            is_summary=bool(task.children),
            is_milestone=task.is_milestone,
            is_manual=task.manual is not None,
        )
        node["computed_fields"] = fields.computed
        node["editable_fields"] = fields.editable
        above = None if parent is None else parent.number
        self.rows.append(Row(task.number, above, place.row, TASK, task.label, node))
        amounts = Amounts()
        for rank, line in enumerate(task.lines, start=1):
            below = Place(task, rank, self._number(line.number), level + 1)
            amounts += self._line(line, below, progress=str(facet["progress"]))
        for rank, child in enumerate(task.children, start=len(task.lines) + 1):
            amounts += self.task(child, task, rank, level + 1)
        facet.update(amounts.rendered())
        if task.children:
            facet["physical_progress"] = self._physical_progress(task)
        return amounts

    def _line(self, line: Line, place: Place, *, progress: str) -> Amounts:
        """Append a line of a task, its amount spread over its task's years; return its amounts.

        A line of a task started or completed does not leave a subproject charged with actual
        costs (WF-PRJ-0050): it does not name it among the fields it accepts. A line of a task
        completed accepts none, read as the main structure reads it: it is not modified until the
        task is reopened from the Kanban (WF-RAE-0040); the fields a differential opens to it,
        for the amendment to rebudget it, are kept aside (``opened``; WF-REV-0050, F-01, #1766).
        """
        task = place.bearing
        completed = progress == "completed"
        held = progress != "not_started" and line.subproject in self.charged
        placed = self.dated[task.number]
        span = span_of(placed, line, self.roles)
        amounts = price_spread(
            line,
            span,
            self.rates,
            budget_span=self.previous_spans.get(line.number),
            projection=self.projection,
        )
        year = span.year(amounts.base)
        facet: JsonObject = {
            "label": line.label,
            "cost_category_id": line.category,
            "cost_category_label": self.labels[line.category],
            "resource_role_id": line.role,
            "resource_role_label": None if line.role is None else self.labels[line.role],
            "quantity": decimal(line.quantity),
            "hours": None if line.hours is None else decimal(line.hours),
            "unit_disbursement": None if line.unit is None else money(line.unit),
            "payment_delay_days": payment_delay(line),
            "subproject_id": line.subproject,
            "subproject_label": None if line.subproject is None else self.labels[line.subproject],
            **amounts.rendered(),
            **self._previous(line.number, span),
            "remaining_reason": line.reason,
            "consumption_year": year,
            "is_computed": line.is_provision,
            "uses_inactive_object": False,
            "remaining_entry": _remaining_entry(completed=completed, provision=line.is_provision),
        }
        node = self._node(line.number, place, ESTIMATE_LINE, facet, line.origin_risk)
        is_labour, is_provision = line.hours is not None, line.is_provision
        fields = line_fields(
            is_labour=is_labour, is_provision=is_provision, is_held=held, is_closed=completed
        )
        node["computed_fields"] = fields.computed
        node["editable_fields"] = fields.editable
        opened = None
        if completed:
            opened = line_fields(is_labour=is_labour, is_provision=is_provision, is_held=held)
        hours = Decimal(0) if line.hours is None else line.hours
        self.rows.append(
            Row(
                line.number,
                task.number,
                place.row,
                ESTIMATE_LINE,
                line.label,
                node,
                hours,
                amounts,
                line.quantity,
                None if opened is None else opened.editable,
            )
        )
        return amounts

    def _previous(self, number: int, span: Span) -> JsonObject:
        """Return the quantities of a line at the previous review and its amount re-estimated.

        Null before the first review, and for a line added since, as the merged ones; the hours
        null for a line without, the unit disbursement null for a labour line (WF-RAE-0040). The
        amount, inflation included, on the year the review consumed the line (WF-DEV-0020).
        """
        before = self.previous.get(number)
        if before is None:
            return dict.fromkeys(PREVIOUS)
        kept = self.previous_spans.get(number, span)
        amounts = price_spread(before, kept, self.rates, projection=self.projection)
        return {
            "previous_quantity": decimal(before.quantity),
            "previous_hours": None if before.hours is None else decimal(before.hours),
            "previous_unit_disbursement": None if before.unit is None else money(before.unit),
            "previous_reestimated_amount": money(amounts.reestimated),
        }

    def _number(self, number: int) -> int:
        """Return the row of a node in the structure, numbered before any was made."""
        return self.row_of[number]

    def _task_facet(self, placed: Dated) -> JsonObject:
        """Return the facet of a task: its mode, its dates, its progress, its float."""
        task = placed.task
        state = progress_at(self.dated, task.number, self.today)
        # The duration in the unit it was entered in, as kept (WF-PLA-0160).
        work = placed.calendar.work_between(placed.start, placed.finish)
        duration = work / to_hours(1, task.unit)
        facet: JsonObject = {
            "label": task.label,
            **({} if task.description is None else {"description": task.description}),
            "scheduling_mode": "automatic" if task.manual is None else "manual",
            "duration": {"value": decimal(duration), "unit": task.unit},
            "start": _instant(placed.start),
            "finish": _instant(placed.finish),
            "progress": state,
            # Overdue: started, and past its finish at the day the examples are read.
            "finish_overdue": state == "started" and placed.finish.day < self.today,
            "awaiting_own_lines": awaiting_own_lines(self.dated, task.number, self.today),
        }
        started_on, completed_on = self._dates_of(task, state)
        if started_on is not None:
            facet["started_on"] = started_on.isoformat()
        if completed_on is not None:
            facet["completed_on"] = completed_on.isoformat()
        facet["is_summary"] = bool(task.children)
        facet["is_milestone"] = task.is_milestone
        facet["calendar_hours"] = calendar_hours(placed.calendar)
        if task.bears is not None:
            # A task bears a lot or a post, never both, named, that the grid shows without
            # reading the work breakdown (WF-PLA-0130, WF-PLA-0170, WF-ARC-0020).
            lot = isinstance(task.bears, WorkPackage)
            facet["order_item_id"] = None if lot else task.bears.identifier
            facet["work_package_id"] = task.bears.identifier if lot else None
            facet["work_breakdown_label"] = task.bears.label
        tracking = _tracking(task)
        if tracking:
            facet["tracking"] = tracking
        # A summary bears the smallest float of its subordinates, none when none bears one; the
        # critical path counts the floats nil or negative (WF-PLA-0100, #402).
        total_float = float_of(self.dated, task.number)
        facet["total_float"] = (
            None if total_float is None else {"value": decimal(total_float), "unit": "d"}
        )
        facet["is_critical"] = total_float is not None and total_float <= 0
        facet["link_conflicts"] = self._conflicts(placed)
        return facet

    def _conflicts(self, placed: Dated) -> list[JsonValue]:
        """Return the links a task cannot satisfy, or that are not satisfied for it (WF-PLA-0020).

        Each by its two tasks, its manual task and its type, in the order of the plan of their
        predecessor, then of their successor: a summary, never linked to a task in manual mode,
        bears none. The witness links no summary to a predecessor it cannot satisfy: the manual
        task is the successor itself (``LinkConflict.manual_node_id``).
        """
        found = sorted(
            placed.conflicts,
            key=lambda each: (self.row_of[each.predecessor], self.row_of[each.successor]),
        )
        return [
            {
                "predecessor_node_id": node_id(each.predecessor),
                "successor_node_id": node_id(each.successor),
                "manual_node_id": node_id(each.successor),
                "link_type": each.link_type,
            }
            for each in found
        ]

    def _dates_of(self, task: Task, state: str) -> tuple[date | None, date | None]:
        """Return when a task started and when it completed, as far as it has (WF-PLA-0130).

        A task starts on its first day and completes on its last, or on the day of the gesture
        that declared it (``Task.declared_on``); a milestone goes from not started to completed
        without passing through started (WF-PLA-0050), and takes the day it completes as the day
        it started (WF-PLA-0130); a summary starts with the first of its subordinates and completes
        with the last.
        """
        if task.children:
            starts: list[date] = []
            ends: list[date] = []
            for child in task.children:
                started, completed = self._dates_of(
                    child, progress_at(self.dated, child.number, self.today)
                )
                starts.extend([started] if started is not None else [])
                ends.extend([completed] if completed is not None else [])
            return min(starts, default=None), max(
                ends, default=None
            ) if state == "completed" else None
        placed, on = self.dated[task.number], task.declared_on
        completed = (on or placed.finish.day) if state == "completed" else None
        if task.is_milestone or state == "not_started":
            # A task completed without having started — a milestone — starts on the day it
            # completes, and reopened, it loses both (WF-PLA-0130).
            return completed, completed
        return on if on is not None and state == "started" else placed.start.day, completed

    def _physical_progress(self, summary: Task) -> JsonObject:
        """Return the physical progress of a summary (WF-IND-0060).

        The budget of the lines of its completed tasks over the budget of the lines of its
        subtree, its own lines included — earned when it is completed —, the lines of provision
        out of both (WF-IND-0060, WF-IND-0030); not computable without any budget (WF-IND-0010).
        """
        below = {summary.number, *(task.number for task in tasks_in_order(summary.children))}
        budgeted = Decimal(0)
        completed = Decimal(0)
        for row in self.rows:
            if row.kind != ESTIMATE_LINE or row.parent not in below:
                continue
            if cast("JsonObject", row.node[ESTIMATE_LINE])["is_computed"] is True:
                continue
            budgeted += row.amounts.budgeted
            if progress_at(self.dated, row.parent, self.today) == "completed":
                completed += row.amounts.budgeted
        if budgeted == 0:
            return {"is_computable": False, "value": None, "reason": NO_BUDGET}
        return computable(decimal(share(completed / budgeted)))

    @staticmethod
    def _node(
        number: int, place: Place, kind: str, facet: JsonObject, origin: int | None
    ) -> JsonObject:
        """Return a node; ``origin`` the risk whose occurrence merged it, if any (#1761)."""
        return {
            "node_id": node_id(number),
            "lineage_id": lineage_id(number),
            "kind": kind,
            "parent_id": None if place.parent is None else node_id(place.parent.number),
            "position": place.position,
            "row_number": place.row,
            "level": place.level,
            "origin_risk_id": None if origin is None else universe(origin),
            "lock_version": 1,
            kind: facet,
        }


def _remaining_entry(*, completed: bool, provision: bool) -> JsonObject:
    """Return whether a line takes a re-estimate, and else the conditions it lacks.

    The lines of a completed task are not modified (WF-RAE-0040); a line of provision is computed
    from its risk and never re-estimated (WF-RIS-0010, WF-RAE-0010): in the order of
    `CommandCondition`.
    """
    missing: list[JsonValue] = []
    if completed:
        missing.append("task_not_completed")
    if provision:
        missing.append("line_not_provision")
    return {"is_available": not missing, "missing_conditions": missing}


def _tracking(task: Task) -> list[JsonValue]:
    """Return the inscriptions of a task: to its timelines, and to the time/time tracking.

    Those a write gave it, or else those of the witness (``INSCRIBED``, ``TRACKED``).
    """
    if task.inscriptions is not None:
        return [
            {"kind": MILESTONE_TRACKING, "timeline_id": None}
            if entry == MILESTONE_TRACKING
            else {"kind": "timeline", "timeline_id": entry}
            for entry in task.inscriptions
        ]
    entries: list[JsonValue] = [
        {"kind": "timeline", "timeline_id": timeline} for timeline in INSCRIBED.get(task.number, ())
    ]
    if task.number in TRACKED:
        entries.append({"kind": "milestone_tracking", "timeline_id": None})
    return entries


def calendar_hours(calendar: Calendar) -> JsonObject:
    """Return the hours of each day of a calendar as `WeeklyHours` carries them, 0 for a day off.

    The calendar applicable to a task, the one its dates are counted on (WF-PLA-0010).
    """
    return {day: decimal(hours) for day, hours in zip(WEEKDAYS, calendar.week, strict=True)}


def stamp(at: datetime) -> str:
    """Return an instant as the contract carries it, in universal time: 2026-06-03T14:05:00Z."""
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def _instant(at: Instant) -> JsonObject:
    """Return an instant of work as the contract carries it (WF-DAT-0100)."""
    return {"date": at.day.isoformat(), "hours": decimal(at.hours)}


def in_plan_order(links: Iterable[JsonObject], row_of: Callable[[str], int]) -> list[JsonValue]:
    """Give the predecessors of a node as the service renders them (``Node.predecessors``, #5786).

    Each at the row of the task it names (``row_of``, by identifier), in the order of the plan: by
    that row, never in the order they were entered or received (``PlanView._predecessors``). One
    whose task has no row raises, as in the service: a caller that prunes the plan leaves out
    itself the links to what it prunes.
    """
    ranked = sorted(
        ((row_of(cast("str", link["predecessor_node_id"])), link) for link in links),
        key=lambda each: each[0],
    )
    return [{**link, "predecessor_row_number": row} for row, link in ranked]


def rows_of(roots: Iterable[Task]) -> dict[int, int]:
    """Return the row of each node, by its number: depth first, a task, its lines, its tasks.

    Numbered before any node is made, so that a link names a predecessor further down.
    """
    rows: dict[int, int] = {}

    def number(task: Task) -> None:
        rows[task.number] = len(rows) + 1
        for line in task.lines:
            rows[line.number] = len(rows) + 1
        for child in task.children:
            number(child)

    for root in roots:
        number(root)
    return rows


def core(
    roots: Iterable[Task] = CORE,
    today: date = READ_ON,
    pricing: Pricing = WITNESS_PRICING,
    previous: Iterable[Task] = (),
    start: date = PLANNING_START,
) -> list[Row]:
    """Date, price and emit the core: its nodes in the order of the plan, rows numbered from one.

    Its labour lines at the hourly rates given, those of the reference year of the revision, and
    projected from that year (``pricing``: of 2026 by default, of 2025 for the offer, #1628); each
    with its quantities in the previous review described, if
    any, and the amount they gave. The previous review of the witness is its reference 101: a line
    it bore keeps its budget projected on the year the reference consumed it, wherever a write
    moves its task (WF-DEV-0020, WF-RAE-0010). A structure is read once at a day, at some rates,
    after a previous review, from a planning start — the witness's unless a write moves it
    (WF-PLA-0020) —: the readings, the writes and the indicators read the same one again and
    again. Its nodes are shared by every reading of it: a caller that changes one copies it first.
    """
    return list(_core(tuple(roots), today, pricing, tuple(previous), start))


@functools.cache
def _core(
    roots: tuple[Task, ...],
    today: date,
    pricing: Pricing,
    previous: tuple[Task, ...],
    start: date,
) -> tuple[Row, ...]:
    before = {line.number: line for task in tasks_in_order(previous) for line in task.lines}
    spans: dict[int, Span] = {}
    roles = role_calendars()
    if previous:
        dated = schedule(previous)
        spans = {
            line.number: span_of(dated[task.number], line, roles)
            for task in tasks_in_order(previous)
            for line in task.lines
        }
    emitter = _Emitter(
        schedule(roots, start),
        labels(),
        today,
        pricing.by_category(),
        pricing.projection,
        before,
        spans,
        row_of=rows_of(roots),
        roles=roles,
    )
    for rank, root in enumerate(roots, start=1):
        emitter.task(root, None, rank, 1)
    return tuple(emitter.rows)


def current(roots: Iterable[Task] | None = None) -> list[Row]:
    """Return the current revision 102 today, as described or as a write leaves it.

    Its whole structure, the core first, then the thousand tasks drawn about it
    (``mockstructure.described``), dated together. Its lines show the quantities of its previous
    review, the reference 101, marked on 1 February 2026 while the project was in progress, and
    the amount it re-estimated them at: what ``remaining_indicators`` compares the remaining to
    commit of today with (WF-RAE-0020, WF-RAE-0040). The review is read from the structure as
    described — never from the one a write leaves, which would rewrite the review with what the
    write entered: a line a write adds has none.
    """
    return core(described() if roots is None else roots, previous=REFERENCE)


def opened(rows: Iterable[Row]) -> list[Row]:
    """Return a structure read as a differential or the own estimate of a risk reads it.

    The emitter reads every structure as the main one, whose lines of a task completed accept no
    field (WF-RAE-0040); a differential, or an own estimate, opens them, for the amendment to
    rebudget them (WF-REV-0050; F-01, #1766). A line opened is a copy: the nodes of a reading are
    shared by every reading of it.
    """
    return [
        row
        if row.opened is None
        else replace(row, node={**row.node, "editable_fields": row.opened}, opened=None)
        for row in rows
    ]


REFERENCE = reference(described())
"""The reference 101 as marked, the previous review of the current revision, read once."""


def alone(roots: Iterable[Task] = CORE) -> list[Row]:
    """Return the core read alone, as if the structure bore nothing else: a declared variant.

    Its float runs to the end of the core, not of the structure; its totals are its own.
    """
    return core(roots, previous=reference(CORE))


# --- The readings of listNodes ----------------------------------------------------------------


def subtree(
    rows: list[Row],
    root: int,
    kinds: frozenset[str] | None = None,
    sort: LineSort | None = None,
) -> JsonObject:
    """Return the reading of the subtree of a task, it included, restricted to some kinds.

    ``subtree_of``, then ``kinds``: the nodes under the task, in the order of the plan, the lines
    of each task in the order of ``sort`` when there is one. The totals are those of the subtree
    read, whatever ``kinds`` renders of it (#487) and whatever the sort.
    """
    below = {root}
    for row in rows:
        if row.parent in below:
            below.add(row.number)
    retained = [row for row in rows if row.number in below]
    return _answer(rows, retained, [], kinds, sort)


def whole(rows: list[Row]) -> JsonObject:
    """Return the reading of the whole structure, without a filter: every node, every total."""
    return _answer(rows, rows, [])


ALWAYS = ("node_id", "row_number", "level", "lock_version")
"""What a reading renders of each node whatever `fields` names (`NodeFields`, #166)."""


def with_fields(
    nodes: Iterable[JsonObject], names: Iterable[str], always: Iterable[str] = ALWAYS
) -> list[JsonObject]:
    """Return the nodes as a reading that names `fields` renders them (`NodeFields`, #166).

    A property of `Node` named is rendered whole; a property of a facet, `task.label`, renders
    the facet with its properties named alone; a facet of which nothing is named is omitted, and
    what a node does not bear is not rendered. What is always rendered comes first, in its order.
    """
    named = list(names)
    kept = [*always, *(name for name in named if "." not in name)]
    facets: dict[str, list[str]] = {}
    for name in named:
        if "." in name:
            facet, key = name.split(".", 1)
            facets.setdefault(facet, []).append(key)
    read: list[JsonObject] = []
    for node in nodes:
        rendered: JsonObject = {key: node[key] for key in kept if key in node}
        for facet, keys in facets.items():
            if facet in node and facet not in rendered:
                values = cast("JsonObject", node[facet])
                rendered[facet] = {key: values[key] for key in keys if key in values}
        read.append(rendered)
    return read


def search(rows: list[Row], text: str) -> JsonObject:
    """Return the reading of a search: the nodes whose label holds the text, and their ancestors.

    Whatever the case and the accents of either, as every search (`mocktext.holds`).

    An ancestor rendered for the readability of the tree alone is not counted in the totals.
    """
    return filtered(rows, lambda row: mocktext.holds(row.label, text))


def filtered(rows: list[Row], keep: Callable[[Row], bool]) -> JsonObject:
    """Return the reading of a filter: the nodes it retains, and their ancestors (WF-IHM-0060).

    A filter on a line — a bound of one of its columns, ``<column>_min`` — retains the lines that
    satisfy it, their tasks rendered for the readability of the tree alone and counted in no total;
    the totals are those of the lines retained (WF-IHM-0130).
    """
    by_number = {row.number: row for row in rows}
    found = {row.number for row in rows if keep(row)}
    ancestors: set[int] = set()
    for number in found:
        parent = by_number[number].parent
        while parent is not None and parent not in found:
            ancestors.add(parent)
            parent = by_number[parent].parent
    retained = [row for row in rows if row.number in found]
    readable = [row for row in rows if row.number in ancestors]
    return _answer(rows, retained, readable)


def summaries(rows: list[Row], max_level: int) -> JsonObject:
    """Return the reading of the task tree: the summaries down to a level (WF-PLA-0110).

    ``kinds=task``, ``summaries_only``, ``max_level``: no leaf, no milestone, nothing deeper.
    The ancestors of a summary are summaries of lower levels, retained already: the tree stays
    whole. The totals are those of the tasks retained and the lines they bear, which ``kinds``
    does not render (#487).
    """
    retained = [
        row
        for row in rows
        if row.kind == TASK
        and cast("JsonObject", row.node["task"])["is_summary"]
        and cast("int", row.node["level"]) <= max_level
    ]
    return _answer(rows, _with_lines(rows, retained), [], _TASK_ONLY)


def timeline(rows: list[Row], timeline_id: str) -> JsonObject:
    """Return the reading of a timeline: the tasks inscribed on it, in the order of the plan.

    ``kinds=task``, ``timeline_id``: a timeline is no tree, and renders no ancestor of what is
    inscribed on it (WF-PLA-0140). The totals are those of the tasks retained and the lines they
    bear, which ``kinds`` does not render (#487).
    """
    retained = [
        row for row in rows if row.kind == TASK and timeline_id in INSCRIBED.get(row.number, ())
    ]
    return _answer(rows, _with_lines(rows, retained), [], _TASK_ONLY)


_TASK_ONLY = frozenset({TASK})


def _with_lines(rows: list[Row], tasks: list[Row]) -> list[Row]:
    """Return tasks retained by a filter on a task, with the lines they bear, in plan order."""
    kept = {row.number for row in tasks}
    return [row for row in rows if row.number in kept or (row.kind != TASK and row.parent in kept)]


def startable(rows: list[Row]) -> JsonObject:
    """Return the answer of listStartableTasks: the tasks of the Kanban (WF-RAE-0030).

    The tasks by their state, each column in the order of the plan: every task not started,
    saying whether its predecessors are all completed — the milestones the Kanban signals —, the
    tasks started, and the tasks completed, which the Kanban reopens (#425). No summary, whose
    progress derives from its subordinates, but the one its facet says awaits its own lines alone
    (``mockdating.awaiting_own_lines``): started, it is listed among the tasks started, for its
    card to signal it (WF-PLA-0040; #1851).
    """
    facets = {
        cast("str", row.node["node_id"]): cast("JsonObject", row.node["task"])
        for row in rows
        if row.kind == TASK
    }

    def listed(node: JsonObject) -> bool:
        facet = facets[cast("str", node["node_id"])]
        return not facet["is_summary"] or facet["awaiting_own_lines"] is True

    cards = [row.node for row in rows if row.kind == TASK and listed(row.node)]

    def progress(node: JsonObject) -> str:
        return cast("str", facets[cast("str", node["node_id"])]["progress"])

    def ready(node: JsonObject) -> bool:
        links = cast("list[JsonObject]", node.get("predecessors", []))
        return all(
            facets[cast("str", link["predecessor_node_id"])]["progress"] == "completed"
            for link in links
        )

    return {
        "not_started": [
            {**node, "predecessors_completed": ready(node)}
            for node in cards
            if progress(node) == "not_started"
        ],
        "started": [node for node in cards if progress(node) == "started"],
        "completed": [node for node in cards if progress(node) == "completed"],
    }


def _answer(
    structure: list[Row],
    retained: list[Row],
    readable: list[Row],
    kinds: frozenset[str] | None = None,
    sort: LineSort | None = None,
) -> JsonObject:
    """Return the answer of listNodes: the nodes in the order of the plan, the totals, the meta.

    A sort moves the lines of each task among the places its lines hold, and nothing else: the
    tasks, and the subtrees under them, keep the order of the plan (``mocksort.LineSort``, #526).

    The totals count the retained nodes and sum the retained lines (`NodeTotals`), never the
    amounts of the tasks, which would count the lines twice. ``kinds`` chooses what is rendered,
    never what is summed: a reading of the tasks alone has the totals of the full one (#487). The
    meta says what the structure read holds whatever the reading retains: the level of its deepest
    summary, which the task tree offers down to (`NodeListMeta`, #494), and when its dates were last
    computed (#1404).
    """
    shown = sorted(
        (row for row in [*retained, *readable] if kinds is None or row.kind in kinds),
        key=lambda row: row.row,
    )
    if sort is not None:
        shown = _lines_sorted(shown, sort)
    lines = [row for row in retained if row.kind == ESTIMATE_LINE]
    amounts = sum((row.amounts for row in lines), Amounts())
    return {
        "items": [row.node for row in shown],
        "totals": {
            "task_count": sum(1 for row in retained if row.kind == TASK),
            "estimate_line_count": len(lines),
            "hours": hours_total(lines),
            **amounts.rendered(),
        },
        "meta": {"summary_depth": summary_depth(structure), "scheduled_at": stamp(SCHEDULED_AT)},
    }


def hours_total(lines: Iterable[Row]) -> str:
    """Return the hours of some lines as `NodeTotals.hours` sums them: quantity times hours (#7095).

    A line without hours, which its row carries at zero, counts none.
    """
    return decimal(sum((row.quantity * row.hours for row in lines), Decimal(0)))


def _lines_sorted(shown: list[Row], sort: LineSort) -> list[Row]:
    """Return the rows of a reading, the lines of each task sorted in the places they hold."""
    places: dict[int | None, list[int]] = {}
    for at, row in enumerate(shown):
        if row.kind == ESTIMATE_LINE:
            places.setdefault(row.parent, []).append(at)
    found = list(shown)
    for held in places.values():
        for at, row in zip(held, sort.ordered([shown[at] for at in held]), strict=True):
            found[at] = row
    return found


def summary_depth(rows: Iterable[Row]) -> int:
    """Return the level of the deepest summary of a structure: 0 for one without a summary.

    The first level is that of the tasks without a parent (`Node.level`, WF-PLA-0110).
    """
    return max(
        (
            cast("int", row.node["level"])
            for row in rows
            if row.kind == TASK and cast("JsonObject", row.node["task"])["is_summary"]
        ),
        default=0,
    )


# --- What a computed value depends on ---------------------------------------------------------


PROVISION_SUBPROJECT = "estimate_line.subproject_id"
"""The subproject of a line of provision, computed from its risk since EP-14/L42p (#764)."""


def dependencies(rows: list[Row], number: int, name: str, inserted_above: int = 0) -> JsonObject:
    """Return what a computed value of a node of the core depends on (WF-IHM-0030).

    The finish of a summary, its direct subordinates (WF-PLA-0040); the amount of a task, its
    lines and its direct subordinates (WF-DEV-0050); the amount of a labour line, the hourly
    rate (WF-DEV-0020); the quantity and the subproject of a provision, its risk (WF-RIS-0010,
    EP-14/L42p); the float of a summary, its direct subordinates, that of a task in manual mode,
    its mode (WF-PLA-0100); the category of a labour line, its role (WF-DEV-0020). The rows are
    named by their number in the whole structure and their label; read again after rows were
    inserted above them, they bear their new numbers (WF-PLA-0080).
    """
    row = next(each for each in rows if each.number == number)
    children = [each for each in rows if each.parent == number]
    rules: list[JsonValue]
    named: list[Row] = []
    if row.kind == TASK and name == "task.finish":
        rules, named = ["subordinates"], [each for each in children if each.kind == TASK]
    elif row.kind == TASK and name == "task.base_amount":
        rules, named = ["lines_and_subordinates"], children
    elif row.kind == TASK and name == "task.total_float":
        subordinates = [each for each in children if each.kind == TASK]
        rules, named = (["subordinates"], subordinates) if subordinates else (["manual_mode"], [])
    elif row.kind == ESTIMATE_LINE and name == "estimate_line.base_amount":
        rules = ["hourly_rate" if row.hours else "unit_disbursement"]
    elif row.kind == ESTIMATE_LINE and name in {"estimate_line.quantity", PROVISION_SUBPROJECT}:
        rules = ["risk"]
    elif row.kind == ESTIMATE_LINE and name == "estimate_line.cost_category_id":
        rules = ["resource_role"]
    else:
        message = f"{name} of {row.label} is not a computed value the core explains"
        raise ValueError(message)
    return {
        "node_id": node_id(number),
        "field": name,
        "depends_on": rules,
        "rows": [
            {
                "node_id": node_id(each.number),
                "row_number": each.row + inserted_above,
                "label": each.label,
            }
            for each in named
        ],
    }
