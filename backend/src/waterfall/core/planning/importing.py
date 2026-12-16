# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a planning of MS Project brings to a structure, and its report, private to the module.

The analysis of an import and its application (US-1430/L3) build the same plan, the second under
the lock of the structure, so that the application judges again what the analysis accepted
(EP-06, "Le format MS Project"; WF-INTF-0040):

- **The matching.** A task of the file is the task of the structure whose lineage it carries —
  the one the export writes —, else the one whose external identifier is its ``UID``, else a task
  created, which keeps that ``UID`` as its external identifier; a task of the structure is matched
  once, by the first row of the file that names it. A task matched keeps its lineage, its state,
  its attachment and its external identifier; the file gives it its label, its description — its
  notes (#1339) —, its place, its duration and its mode, and its dates in manual mode.
- **The tree.** The tree of the file, in its order; a task of the structure the file no longer
  carries is removed (WF-PLA-0070) — or kept, started or completed, under its parent after the
  tasks of the file, and signalled (``kept``). Its ancestors are started too, hence never removed.
- **A row rejected** (``rejected``, by its row in the file, counted from 1): a label empty or too
  long (``VALUE_REQUIRED``, ``VALUE_TOO_LONG``), a task the file creates is then not created, its
  subtasks rising to its parent; and a task the file makes a milestone — a leaf of nought
  duration — while the import keeps a started subtask under it (``MILESTONE_HAS_NO_SUBTASK``,
  WF-PLA-0050, #1772): the only site the file leaves the refusal, an MS Project file carrying no
  subtask under a leaf. A task matched and rejected stays as it stands, at the place the file
  gives it.
- **The mode.** A summary is automatic: one the file carries in manual mode is signalled
  (``SUMMARY_TASK_DERIVED``, its dates of the file). A leaf is manual when the file says so, or
  when it bears a date constraint, which ``ignored`` names (WF-INTF-0040); its dates are those of
  the file, read on the calendar of the task in the file, their hours bounded by the day of its
  calendar in Waterfall, and a day without hours there is kept at hour nought and signalled
  (``NON_WORKING_DAY``, WF-PLA-0020).
- **The units.** A duration and a lag keep their unit and their value in it, their hours over those
  of the unit at the constants of the file: « 2 j » entered at seven hours a day is two days
  (WF-PLA-0160, 1.0.5); one in minutes or in hours keeps its hours, elapsed time is not concerned.
  The constants of the file are not imported, and the report gives them beside those of the
  installation when they differ (``unit_constants``, #2580).
- **The calendar gap** (US-2000/L2, ``calendar_gap``). A file whose constants, project calendar or
  own calendar of a task differ from the installation's is said in the report, which offers to
  keep the durations — the units above, the default — or the dates: each automatic leaf then
  lasts the work between its dates of the file on its Waterfall calendar, its lags keeping their
  value in their unit; a manual one keeps its dates of the file under either rule. The rule is the
  import's (``ImportTarget.duration_rule``); a file without a gap ignores it.
- **The report.** The differences — the start of the structure (``planning_start_on``), each task
  added, updated (``label``, ``description``, ``scheduling_mode``, ``duration``, ``start``,
  ``finish`` for a manual leaf, ``parent``), removed — the work package or order item it bore
  named — or kept, each link added, updated or removed —, the engine replayed on the structure the
  import leaves for ``date_mismatches`` — the start and the finish of each task of the file read
  on its calendar in the file, the duration of a summary, by their day and its value in a gap —
  and the refusals of the whole file:
  a main structure left without a task while it bears the provision line of a risk
  (``PROVISION_WITHOUT_TASK``, the risks named; WF-RIS-0010, #4011), the task of an order item
  outside the subtree of that of its work package (``ORDER_ITEM_OUTSIDE_WORK_PACKAGE``, the main
  structure alone), a planning beyond fifteen years (``PROJECT_HORIZON_EXCEEDED``,
  WF-PLA-0150), and a task left without an hour in its week (``TASK_WITHOUT_WORKING_HOURS``,
  WF-PLA-0010, #4799), whose dates are then not compared.
"""

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from waterfall.core.exchanges.interface import KEEP_DATES, KEEP_DURATIONS
from waterfall.core.planning.attachments import OUTSIDE, carriers, strays
from waterfall.core.planning.calendar_gap import calendar_gap, gap_tasks, kept_dates, value_in_unit
from waterfall.core.planning.calendars import named_default_calendar
from waterfall.core.planning.dating import (
    AUTOMATIC,
    LINK_CYCLE,
    LINK_FORBIDDEN,
    MANUAL,
    PROJECT_HORIZON_EXCEEDED,
    TASK_WITHOUT_WORKING_HOURS,
    constants_of,
    duration_of,
    roles_named,
)
from waterfall.core.planning.entries import decimal_text
from waterfall.core.planning.interface.facets import calendars_of
from waterfall.core.planning.msproject import (
    DATE_CONSTRAINTS,
    FileCalendar,
    MsProject,
    MsTask,
    ReadProject,
    calendar_of,
    carried,
    hours_of,
    lag_of,
)
from waterfall.core.planning.msproject import (
    calendars_of as file_calendars_of,
)
from waterfall.core.planning.msproject import (
    constants_of as file_constants_of,
)
from waterfall.core.planning.msproject import (
    duration_of as file_duration_of,
)
from waterfall.core.planning.provisioning import owners_named, provision_moves
from waterfall.core.planning.scheduling import (
    Duration,
    Lag,
    Link,
    LinkCycleError,
    LinkForbiddenError,
    Schedule,
    Structure,
    TaskWithoutWorkingHoursError,
    WorkInstant,
    decimal_of,
    schedule,
)
from waterfall.core.planning.scheduling import Task as Planned
from waterfall.core.planning.snapshotting import taken
from waterfall.core.planning.tables import LABEL_LENGTH
from waterfall.core.planning.tree import Tree, read_links, read_tree
from waterfall.core.planning.views import NOT_STARTED, state_of
from waterfall.core.projects.interface import work_breakdown_items
from waterfall.core.revisions.interface import structure_facts
from waterfall.platform.database import DESCRIPTION_LENGTH
from waterfall.platform.errors import UnprocessableError
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from datetime import date

    from sqlalchemy.orm import Session

    from waterfall.core.exchanges.interface import DurationRule, ImportTarget
    from waterfall.core.planning.calendars import Applicable
    from waterfall.core.planning.scheduling import (
        Calendar,
        DurationUnit,
        LagUnit,
        LinkType,
        ScheduledTask,
        UnitConstants,
    )
    from waterfall.core.planning.tables import Task, TaskLink
    from waterfall.core.projects.interface import WorkBreakdownItem
    from waterfall.core.revisions.interface import StructureFacts

VALUE_REQUIRED = "VALUE_REQUIRED"
VALUE_TOO_LONG = "VALUE_TOO_LONG"
MILESTONE_HAS_NO_SUBTASK = "MILESTONE_HAS_NO_SUBTASK"
NON_WORKING_DAY = "NON_WORKING_DAY"
SUMMARY_TASK_DERIVED = "SUMMARY_TASK_DERIVED"
PREDECESSORS = "predecessors"
PROVISION_WITHOUT_TASK = "PROVISION_WITHOUT_TASK"

type Json = dict[str, Any]
type Pair = tuple[UUID, UUID]
# The constants of the file, then those of the installation.
type Constants = tuple[UnitConstants, UnitConstants]


@dataclass(frozen=True, slots=True)
class Aimed:
    """The structure an import writes in as it stands: none yet for a project without revision."""

    project_id: UUID
    facts: StructureFacts | None
    tree: Tree
    links: list[TaskLink]

    @property
    def planning_start_on(self) -> date | None:
        """Give the start of the structure, none without one."""
        return None if self.facts is None else self.facts.planning_start_on

    @property
    def is_main(self) -> bool:
        """Tell whether the structure is the main one: the one a revision created holds."""
        return self.facts is None or self.facts.is_main


def aimed_of(session: Session, target: ImportTarget, *, lock: bool) -> Aimed:
    """Read the structure an import aims at, under its lock for the application."""
    project_id, structure_id = target.project_id, target.structure_id
    if structure_id is None:
        return Aimed(project_id, None, Tree({}, {}), [])
    facts = structure_facts(session, project_id, structure_id, lock=lock)
    tree = read_tree(session, project_id, structure_id)
    return Aimed(project_id, facts, tree, read_links(session, project_id, structure_id))


@dataclass(frozen=True, slots=True)
class Facet:
    """The facet the file gives a task: a summary's mode and duration are derived."""

    label: str
    description: str | None
    mode: str
    duration: Duration
    start: WorkInstant | None = None
    finish: WorkInstant | None = None


@dataclass(slots=True)
class Row:
    """A task of the file: its row, the node it writes, the facet it gives — none if rejected."""

    number: int
    task: MsTask
    node_id: UUID
    old: Task | None
    lineage_id: UUID | None
    parent_id: UUID | None = None
    facet: Facet | None = None
    dropped: bool = False
    file_dates: tuple[WorkInstant, WorkInstant] | None = None


@dataclass(slots=True)
class Plan:
    """The structure an import leaves, and what its report says of it.

    ``by_node`` the rows the import writes, by their node; ``children`` and ``order`` the tree it
    leaves, the order of the plan depth first; ``links`` the links of the file by their two tasks;
    ``gap`` the calendar gap of the file, and ``rule`` the rule of its durations, keeping them
    without a gap; ``constants_differ`` whether the constants of the file differ from the
    installation's, computed once by ``plan_import``; ``carried`` the task each provision line
    under a task removed passes to, by line — a provision is never removed by an import, the
    risk's alone (WF-RIS-0010) —, ``carried_names`` those lines by lineage and label.
    """

    aimed: Aimed
    rows: list[Row]
    kept: list[UUID]
    removed: list[UUID]
    start: date | None
    by_node: dict[UUID, Row]
    children: dict[UUID | None, list[UUID]]
    order: list[UUID]
    links: dict[Pair, tuple[LinkType, Lag]]
    calendars: dict[UUID, Calendar]
    rejected: list[Json]
    signals: list[Json]
    refusals: list[Json]
    schedule: Schedule | None = None
    constants: UnitConstants | None = None
    file_constants: UnitConstants | None = None
    gap: Json | None = None
    constants_differ: bool = False
    rule: DurationRule = KEEP_DURATIONS
    carried: dict[UUID, UUID] = field(default_factory=dict[UUID, UUID])
    carried_names: list[tuple[UUID, str]] = field(default_factory=list[tuple[UUID, str]])

    def parent_of(self, node_id: UUID) -> UUID | None:
        """Give the parent a task has in the structure the import leaves."""
        row = self.by_node.get(node_id)
        return row.parent_id if row is not None else self.aimed.tree.nodes[node_id].parent_id

    def is_summary(self, node_id: UUID) -> bool:
        """Tell whether a task bears a subtask in the structure the import leaves."""
        return bool(self.children.get(node_id))

    def label_of(self, node_id: UUID) -> str:
        """Give the label a task has once imported: the file's, or its own if not written."""
        row = self.by_node.get(node_id)
        if row is not None and row.facet is not None:
            return row.facet.label
        return self.aimed.tree.tasks[node_id].label

    def lineage_of(self, node_id: UUID) -> UUID | None:
        """Give the lineage of a task, none for a task the import creates."""
        node = self.aimed.tree.nodes.get(node_id)
        return None if node is None else node.lineage_id


def _matched(project: MsProject, tree: Tree) -> list[Row]:
    """Match each task of the file, in two passes, else created (#3337).

    The first pass takes, in the order of the file, each row whose lineage is one of the structure.
    The second falls back on the ``UID`` (``external_id``) among the tasks the first left, for the
    rows without such a lineage; but not in a file that defines the field of the lineages: it is an
    export of Waterfall, whose ``UID`` are ranks, and a row without a known lineage is a task the
    user added.
    """
    by_lineage = {tree.nodes[each].lineage_id: each for each in tree.order if each in tree.tasks}
    by_external: dict[str, UUID] = {}
    for each in tree.order:
        external = tree.tasks[each].external_id if each in tree.tasks else None
        if external is not None:
            by_external.setdefault(external, each)
    found: dict[int, UUID] = {}
    taken: set[UUID] = set()
    for number, task in enumerate(project.tasks, start=1):
        node_id = None if task.lineage is None else by_lineage.get(task.lineage)
        if node_id is not None and node_id not in taken:
            found[number] = node_id
            taken.add(node_id)
    rows: list[Row] = []
    for number, task in enumerate(project.tasks, start=1):
        node_id = found.get(number)
        if node_id is None and not project.lineage_declared:
            node_id = by_external.get(str(task.uid))
            if node_id in taken:
                node_id = None
            elif node_id is not None:
                taken.add(node_id)
        if node_id is not None:
            old = tree.tasks[node_id]
            rows.append(Row(number, task, node_id, old, tree.nodes[node_id].lineage_id))
        else:
            rows.append(Row(number, task, new_id(), None, None))
    return rows


def _rejection(row: Row, code: str, params: Json) -> Json:
    """Give a row rejected, by its row in the file, which has a single sheet."""
    return {"sheet": None, "row": row.number, "code": code, "params": params}


def _judge_texts(plan: Plan) -> None:
    """Reject a row whose label is empty or too long, or whose notes are too long for a description.

    A task created then is not (US-4470/L2, CTB-05): the notes are the description, which the
    column keeps to ``DESCRIPTION_LENGTH`` characters, as the entry of a task does.
    """
    for row in plan.rows:
        name = row.task.name
        description = _description(row.task.notes)
        if not name.strip():
            plan.rejected.append(_rejection(row, VALUE_REQUIRED, {"column": "label"}))
        elif len(name) > LABEL_LENGTH:
            params = {"column": "label", "max_length": LABEL_LENGTH}
            plan.rejected.append(_rejection(row, VALUE_TOO_LONG, params))
        elif description is not None and len(description) > DESCRIPTION_LENGTH:
            params = {"column": "description", "max_length": DESCRIPTION_LENGTH}
            plan.rejected.append(_rejection(row, VALUE_TOO_LONG, params))
        else:
            continue
        row.dropped = row.old is None


def _place(plan: Plan, project: MsProject) -> None:
    """Give each task its parent and the tree its order: the file's, the tasks kept after."""
    tree = plan.aimed.tree
    by_uid = {row.task.uid: row for row in plan.rows}
    parents = project.parents()
    for row in plan.rows:
        above = parents[row.task.uid]
        while above is not None and by_uid[above].dropped:
            above = parents[above]
        row.parent_id = None if above is None else by_uid[above].node_id
        if not row.dropped:
            plan.by_node[row.node_id] = row
            plan.children.setdefault(row.parent_id, []).append(row.node_id)
    gone = set(plan.removed)
    for node_id in plan.kept:
        parent = tree.nodes[node_id].parent_id
        while parent is not None and parent in gone:
            parent = tree.nodes[parent].parent_id
        plan.children.setdefault(parent, []).append(node_id)
    pending = list(reversed(plan.children.get(None, [])))
    while pending:
        node_id = pending.pop()
        plan.order.append(node_id)
        pending.extend(reversed(plan.children.get(node_id, [])))


def _carry_provisions(session: Session, plan: Plan) -> None:
    """Pass the provision lines under the tasks removed to the parent of the task removed.

    The nearest ancestor that stays, else the first task of the first level the import leaves
    (WF-PLA-0070, WF-RIS-0010): the structure the file leaves holds its tasks, and the total of
    the estimate does not change. Only the main structure bears provisions. A file that leaves no
    task of the first level refuses the whole file, the risks named, as the deletion of the last
    task refuses it (``PROVISION_WITHOUT_TASK``, ``params.risks``; WF-RIS-0010, #4011).
    """
    tree, facts = plan.aimed.tree, plan.aimed.facts
    if facts is None or not facts.is_main or not plan.removed or not tree.provisions:
        return
    first = next((each for each in plan.children.get(None, []) if each not in plan.removed), None)
    moves = provision_moves(tree, plan.removed, first)
    stranded = [line for line, task in moves.items() if task is None]
    if stranded:
        owners = owners_named(session, plan.aimed.project_id, facts.revision_id, stranded)
        named = [{"risk_id": str(each.risk_id), "label": each.label} for each in owners]
        if not named:
            msg = "A provision line stranded by the import belongs to no risk"
            raise RuntimeError(msg)
        plan.refusals.append({"code": PROVISION_WITHOUT_TASK, "params": {"risks": named}})
        return
    plan.carried = {line: task for line, task in moves.items() if task is not None}
    names = {
        state.object_id: state.label
        for state in taken(session, plan.aimed.project_id, list(plan.carried))
    }
    plan.carried_names = [
        (tree.nodes[each].lineage_id, names.get(each, "")) for each in plan.carried
    ]


def _judge_milestones(plan: Plan, file_children: set[int]) -> None:
    """Reject a task the file makes a milestone while a task kept stays under it (#1772)."""
    kept = set(plan.kept)
    for row in plan.rows:
        if row.old is None or row.dropped or row.task.uid in file_children:
            continue
        below = plan.children.get(row.node_id, [])
        nought = row.task.duration is None or not row.task.duration
        if nought and any(each in kept for each in below) and not _rejected(plan, row):
            named = {"lineage_id": str(row.lineage_id), "label": row.task.name}
            plan.rejected.append(_rejection(row, MILESTONE_HAS_NO_SUBTASK, named))


def _rejected(plan: Plan, row: Row) -> bool:
    """Tell whether a row is rejected already."""
    return any(each["row"] == row.number for each in plan.rejected)


def _signal(row: Row, column: str, code: str, params: Json) -> Json:
    """Give a value of the file kept and signalled, the task by its lineage and its label."""
    lineage = None if row.lineage_id is None else str(row.lineage_id)
    return {
        "lineage_id": lineage,
        "label": row.task.name,
        "column": column,
        "code": code,
        "params": params,
    }


def _kept_day(plan: Plan, row: Row, column: str, at: tuple[WorkInstant, Calendar]) -> WorkInstant:
    """Give a date of a manual task on its calendar; a day without hours kept and signalled.

    Its hours are bounded by those of its day: the calendar of the file may grant more.
    """
    instant, calendar = at
    hours = calendar.hours_on(instant.day)
    if hours > 0:
        return WorkInstant(instant.day, min(instant.hours, hours))
    try:
        following: str | None = calendar.next_working_day(instant.day).isoformat()
    except ValueError:
        following = None
    params = {"date": instant.day.isoformat(), "next_working_day": following}
    plan.signals.append(_signal(row, column, NON_WORKING_DAY, params))
    return WorkInstant(instant.day)


def _description(notes: str | None) -> str | None:
    """Give the description of a task from its notes (C-375, #1339): none for blank notes."""
    if notes is None or not notes.strip():
        return None
    return notes.replace("\r\n", "\n")


def _facets(
    plan: Plan,
    project: MsProject,
    read: tuple[Constants, Mapping[int, FileCalendar]],
    file_children: set[int],
) -> None:
    """Give each row not rejected the facet the file gives it, and its dates of the file."""
    constants, calendars = read
    for row in plan.rows:
        task = row.task
        dated_on = calendar_of(project, calendars, task)
        if task.start is not None and task.finish is not None:
            row.file_dates = (dated_on.instant(task.start), dated_on.instant(task.finish))
        if row.dropped or _rejected(plan, row):
            continue
        row.facet = _facet(plan, row, (constants, dated_on), file_children)


def _facet(
    plan: Plan,
    row: Row,
    read: tuple[Constants, FileCalendar],
    file_children: set[int],
) -> Facet:
    """Give the facet of a row: a summary automatic, a leaf in its mode and its unit."""
    constants, dated_on = read
    task = row.task
    description = _description(task.notes)
    if plan.is_summary(row.node_id):
        if task.manual and task.uid in file_children and task.start and task.finish:
            dates = {
                "start": task.start.date().isoformat(),
                "finish": task.finish.date().isoformat(),
            }
            plan.signals.append(_signal(row, "scheduling_mode", SUMMARY_TASK_DERIVED, dates))
        duration = Duration(Decimal(0), "d") if row.old is None else duration_of(row.old)
        return Facet(task.name, description, AUTOMATIC, duration)
    manual = task.manual or task.constraint in DATE_CONSTRAINTS
    duration = _leaf_duration(plan, row, constants, None if manual else dated_on)
    if (
        row.old is not None
        and not duration.value
        and state_of(plan.aimed.tree, row.node_id).progress != NOT_STARTED
    ):
        # A leaf started or completed does not become a milestone (WF-PLA-0050): it keeps its
        # duration, which the report, the engine replayed and the application all read.
        duration = duration_of(row.old)
    if not manual or row.file_dates is None:
        return Facet(task.name, description, AUTOMATIC, duration)
    calendar = plan.calendars[row.node_id]
    start, finish = row.file_dates
    start = _kept_day(plan, row, "start", (start, calendar))
    finish = _kept_day(plan, row, "finish", (finish, calendar))
    return Facet(task.name, description, MANUAL, duration, start, finish)


def _leaf_duration(
    plan: Plan, row: Row, constants: Constants, dated_on: FileCalendar | None
) -> Duration:
    """Give the duration of a leaf: in its unit at the constants of the file; or its dates kept.

    Keeping the dates (US-2000), an automatic leaf — ``dated_on`` its calendar in the file, none
    for a manual one — lasts the work between them on its Waterfall calendar; a milestone, and a
    duration in elapsed time, keep theirs.
    """
    file_constants, installation = constants
    duration = file_duration_of(row.task, file_constants)
    if (
        plan.rule != KEEP_DATES
        or dated_on is None
        or row.file_dates is None
        or not duration.value
        or duration.is_elapsed
    ):
        return duration
    calendars = (dated_on.calendar, plan.calendars[row.node_id])
    return kept_dates(row.file_dates, calendars, duration.unit, installation)


def _links(plan: Plan, constants: UnitConstants) -> None:
    """Give the links of the file between the tasks it writes, by their two tasks."""
    by_uid = {row.task.uid: row for row in plan.rows}
    for row in plan.rows:
        for link in row.task.predecessors:
            predecessor = by_uid[link.predecessor_uid]
            if row.dropped or predecessor.dropped:
                continue
            pair = (predecessor.node_id, row.node_id)
            plan.links[pair] = (link.link_type, lag_of(link, constants))


def _planned(plan: Plan, node_id: UUID) -> Planned:
    """Give a task of the structure the import leaves as the engine reads it."""
    row = plan.by_node.get(node_id)
    calendar = plan.calendars[node_id]
    parent = plan.parent_of(node_id)
    summary = plan.is_summary(node_id)
    if row is not None and row.facet is not None:
        facet = row.facet
        manual = facet.mode == MANUAL and not summary
        return Planned(
            node_id,
            parent,
            MANUAL if manual else AUTOMATIC,
            facet.duration,
            calendar,
            facet.start if manual else None,
            facet.finish if manual else None,
        )
    task = plan.aimed.tree.tasks[node_id]
    manual = task.scheduling_mode == MANUAL and not summary
    return Planned(
        node_id,
        parent,
        MANUAL if manual else AUTOMATIC,
        duration_of(task),
        calendar,
        WorkInstant(task.start_date, task.start_hours) if manual else None,
        WorkInstant(task.finish_date, task.finish_hours) if manual else None,
    )


def _first_start(project: MsProject) -> date | None:
    """Give the first day a task of the file starts on, for a file that says no start."""
    starts = [task.start.date() for task in project.tasks if task.start is not None]
    return min(starts, default=None)


def _replayed(session: Session, plan: Plan, constants: UnitConstants) -> None:
    """Replay the engine on the structure the import leaves; refuse it beyond the horizon.

    A loop of links, or a link between a summary and its subordinate, which MS Project refuses
    too, fails the analysis by the engine's code, the tasks named by their label. A task left
    without an hour in its week refuses the file (``_hourless``); its dates are not computed.
    """
    if not plan.order or plan.start is None:
        return
    tasks = tuple(_planned(plan, each) for each in plan.order)
    links = tuple(
        Link(pair[0], pair[1], link_type, lag) for pair, (link_type, lag) in plan.links.items()
    )
    try:
        plan.schedule = schedule(Structure(tasks, links, plan.start, constants))
    except LinkCycleError as loop:
        cycle = [{"node_id": None, "label": plan.label_of(each)} for each in loop.cycle]
        raise UnprocessableError(LINK_CYCLE, {"cycle": cycle}) from None
    except LinkForbiddenError:
        raise UnprocessableError(LINK_FORBIDDEN) from None
    except TaskWithoutWorkingHoursError as idle:
        plan.refusals.append(_hourless(session, plan, idle.task_id))
        return
    beyond = plan.schedule.horizon_exceeded_by
    if beyond is not None:
        node = None if beyond not in plan.aimed.tree.nodes else str(beyond)
        named = {"node_id": node, "label": plan.label_of(beyond)}
        plan.refusals.append({"code": PROJECT_HORIZON_EXCEEDED, "params": {"task": named}})


def _hourless(session: Session, plan: Plan, task_id: UUID) -> Json:
    """Give the refusal of a task whose calendar grants no hour, the task and its roles named.

    The task by its lineage and its label, as the report names its objects: the lineage null for
    a task the file creates, which bears no labour line yet, hence no role; a task matched with
    the roles of its labour lines — as ``dated`` names them (US-3330; #4799).
    """
    lineage = plan.lineage_of(task_id)
    roles = [] if lineage is None else roles_named(session, plan.aimed.project_id, task_id)
    named = {
        "lineage_id": None if lineage is None else str(lineage),
        "label": plan.label_of(task_id),
    }
    params = {"resource_roles": roles, "tasks": [named]}
    return {"code": TASK_WITHOUT_WORKING_HOURS, "params": params}


def _named(plan: Plan, node_id: UUID) -> Json:
    """Name a task of the structure by its node and its label, as a refusal does."""
    return {"node_id": str(node_id), "label": plan.label_of(node_id)}


def _strays(plan: Plan, items: Mapping[UUID, WorkBreakdownItem]) -> None:
    """Refuse a file that takes the task of an order item out of that of its work package.

    The main structure alone bears an attachment (WF-PLA-0170); a task keeps its own.
    """
    if not plan.aimed.is_main:
        return
    tree = plan.aimed.tree
    staying = {each for each in plan.order if each in tree.tasks}
    borne = {item: task for item, task in carriers(tree).items() if task in staying}

    def is_under(task_id: UUID, summary: UUID) -> bool:
        above = plan.parent_of(task_id)
        while above is not None and above != summary:
            above = plan.parent_of(above)
        return above == summary

    rank = {node_id: index for index, node_id in enumerate(plan.order)}
    for package_task, item_tasks in strays(items, borne, is_under):
        ordered = sorted(item_tasks, key=rank.__getitem__)
        params = {
            "work_package_task": _named(plan, package_task),
            "order_item_tasks": [_named(plan, each) for each in ordered],
        }
        plan.refusals.append({"code": OUTSIDE, "params": params})


def _gap(
    plan: Plan,
    project: MsProject,
    calendars: Mapping[int, FileCalendar],
    sides: tuple[bool, tuple[Applicable, str]],
    rule: DurationRule,
) -> None:
    """Say the calendar gap of the file, and give the plan its rule: the import's, in a gap."""
    written = [
        (row.task, row.lineage_id, plan.calendars[row.node_id])
        for row in plan.rows
        if row.node_id in plan.calendars
    ]
    gap = calendar_gap(project, calendars, sides, gap_tasks(project, calendars, written), rule)
    plan.gap = gap
    plan.rule = KEEP_DURATIONS if gap is None else rule


def plan_import(
    session: Session, target: ImportTarget, read: ReadProject, *, lock: bool
) -> tuple[Plan, Mapping[UUID, WorkBreakdownItem]]:
    """Build what a planning of MS Project brings to the structure an import aims at.

    Reads the structure — under its lock for the application —, its calendars, the constants of
    the installation and the work breakdown of its project; writes nothing.
    """
    project = read.project
    aimed = aimed_of(session, target, lock=lock)
    tree = aimed.tree
    rows = _matched(project, tree)
    written = {row.node_id for row in rows if row.old is not None}
    absent = [each for each in tree.order if each in tree.tasks and each not in written]
    started = {each for each in absent if state_of(tree, each).progress != NOT_STARTED}
    kept = [each for each in absent if each in started]
    removed = [each for each in absent if each not in started]
    start = (
        project.start.date()
        if project.start is not None
        else aimed.planning_start_on or _first_start(project)
    )
    plan = Plan(
        aimed=aimed,
        rows=rows,
        kept=kept,
        removed=removed,
        start=start,
        by_node={},
        children={},
        order=[],
        links={},
        calendars={},
        rejected=[],
        signals=[],
        refusals=[],
    )
    file_children = {uid for uid in project.parents().values() if uid is not None}
    _judge_texts(plan)
    _place(plan, project)
    _carry_provisions(session, plan)
    _judge_milestones(plan, file_children)
    constants = constants_of(session)
    found = file_constants_of(project)
    # Constants the export of the installation writes are its own, rounded by the schema.
    differ = found != carried(constants)
    file_constants = found if differ else constants
    plan.constants, plan.file_constants = constants, file_constants
    plan.constants_differ = differ
    default = named_default_calendar(session)
    held: Mapping[UUID, Applicable] = (
        calendars_of(session, aimed.project_id, list(tree.tasks)) if tree.tasks else {}
    )
    plan.calendars = {each: held.get(each, default[0]).calendar for each in plan.order}
    calendars = file_calendars_of(project)
    _gap(plan, project, calendars, (differ, default), target.duration_rule)
    _facets(plan, project, ((file_constants, constants), calendars), file_children)
    _links(plan, file_constants)
    items = work_breakdown_items(session, aimed.project_id)
    _strays(plan, items)
    _replayed(session, plan, constants)
    return plan, items


def _lag_unit(unit: str) -> LagUnit:
    """Give the unit of a lag read from its row."""
    return cast("LagUnit", unit)


def _duration_unit(unit: str) -> DurationUnit:
    """Give the unit of a duration read from its row."""
    return cast("DurationUnit", unit)


def task_fields(plan: Plan, row: Row) -> list[str]:
    """Name the columns the file changes of a task matched, in the order of the grid."""
    old, facet = row.old, row.facet
    if old is None or facet is None:
        return []
    fields: list[str] = []
    if old.label != facet.label:
        fields.append("label")
    if (old.description or None) != facet.description:
        fields.append("description")
    if not plan.is_summary(row.node_id):
        if old.scheduling_mode != facet.mode:
            fields.append("scheduling_mode")
        duration = Duration(old.duration_value, _duration_unit(old.duration_unit))
        if duration != facet.duration:
            fields.append("duration")
        if facet.mode == MANUAL:
            if WorkInstant(old.start_date, old.start_hours) != facet.start:
                fields.append("start")
            if WorkInstant(old.finish_date, old.finish_hours) != facet.finish:
                fields.append("finish")
    if plan.aimed.tree.nodes[row.node_id].parent_id != row.parent_id:
        fields.append("parent")
    return fields


def _difference(
    change: str, target: str, named: tuple[UUID | None, str | None], fields: list[str]
) -> Json:
    """Give a difference of the import with the structure."""
    lineage, label = named
    return {
        "change": change,
        "target": target,
        "lineage_id": None if lineage is None else str(lineage),
        "label": label,
        "predecessor_label": None,
        "fields": fields,
    }


def _task_differences(plan: Plan) -> Iterator[Json]:
    """Give the tasks of the file added or updated, in the order of the file."""
    for row in plan.rows:
        if row.dropped or row.facet is None:
            continue
        if row.old is None:
            yield _difference("added", "task", (None, row.facet.label), [])
            continue
        fields = task_fields(plan, row)
        if fields:
            yield _difference("updated", "task", (row.lineage_id, row.facet.label), fields)


def _link_differences(plan: Plan) -> Iterator[Json]:
    """Give the links added, updated or removed, each carried by its successor (WF-PLA-0080)."""
    held = {(link.predecessor_id, link.successor_id): link for link in plan.aimed.links}
    tree = plan.aimed.tree

    def named(change: str, pair: Pair, fields: list[str]) -> Json:
        predecessor, successor = pair
        found = _difference(
            change, "link", (plan.lineage_of(successor), plan.label_of(successor)), fields
        )
        found["predecessor_label"] = plan.label_of(predecessor)
        return found

    for pair, (link_type, lag) in plan.links.items():
        link = held.get(pair)
        if link is None:
            yield named("added", pair, [])
        elif (link.link_type, Lag(link.lag_value, _lag_unit(link.lag_unit))) != (link_type, lag):
            yield named("updated", pair, [PREDECESSORS])
    for pair in held:
        if pair not in plan.links:
            predecessor, successor = pair
            found = _difference(
                "removed",
                "link",
                (tree.nodes[successor].lineage_id, tree.tasks[successor].label),
                [],
            )
            found["predecessor_label"] = tree.tasks[predecessor].label
            yield found


def _absent_differences(plan: Plan, items: Mapping[UUID, WorkBreakdownItem]) -> Iterator[Json]:
    """Give the tasks the file no longer carries: removed, the element they bore named, or kept."""
    tree = plan.aimed.tree
    kept, removed = set(plan.kept), set(plan.removed)
    for node_id in tree.order:
        if node_id not in kept and node_id not in removed:
            continue
        task = tree.tasks[node_id]
        named = (tree.nodes[node_id].lineage_id, task.label)
        if node_id in kept:
            yield _difference("kept", "task", named, [])
            continue
        found = _difference("removed", "task", named, [])
        item_id = task.work_package_id or task.order_item_id
        item = None if item_id is None else items.get(item_id)
        if item is not None:
            found["work_breakdown_label"] = item.label
        yield found


def _mismatches(plan: Plan) -> list[Json]:
    """Name the tasks whose duration or dates in the file differ from the engine's (0040).

    The dates of the file are read on the calendar of the task in the file; the duration is a
    summary's, its work between its dates, a leaf keeping the hours of the file.
    """
    computed = plan.schedule
    if computed is None or plan.refusals:
        return []
    found: list[Json] = []
    for row in plan.rows:
        if row.dropped or row.file_dates is None or row.node_id not in computed.tasks:
            continue
        fields = _differing(plan, row, row.file_dates, computed.tasks[row.node_id])
        if fields:
            lineage = None if row.lineage_id is None else str(row.lineage_id)
            found.append(
                {"lineage_id": lineage, "label": plan.label_of(row.node_id), "fields": fields}
            )
    return found


def _differing(
    plan: Plan, row: Row, read: tuple[WorkInstant, WorkInstant], placed: ScheduledTask
) -> list[str]:
    """Name what of a task differs between the file and the engine: duration, start, finish.

    In a calendar gap, a date compares by its day and a duration by its value in its unit, at the
    constants of each side: their hours do not read the same (US-2000). The date by its day is a
    reading of US-2000/L2 awaiting the author (#3153); the other, kept out: the instants.
    """
    fields: list[str] = []
    span = row.task.duration
    if span is not None and plan.is_summary(row.node_id) and _lasts_otherwise(plan, row, placed):
        fields.append("duration")
    start, finish = read
    if plan.gap is None:
        dates = ((start, placed.start), (finish, placed.finish))
    else:
        dates = ((start.day, placed.start.day), (finish.day, placed.finish.day))
    fields += [
        name
        for name, (in_file, computed) in zip(("start", "finish"), dates, strict=True)
        if in_file != computed
    ]
    return fields


def _lasts_otherwise(plan: Plan, row: Row, placed: ScheduledTask) -> bool:
    """Tell whether a summary lasts otherwise in the file than in the engine."""
    hours = hours_of(row.task.duration or timedelta())
    if plan.gap is None or plan.constants is None or plan.file_constants is None:
        return decimal_of(hours) != placed.work_hours
    unit = row.task.duration_unit or "d"
    return value_in_unit(hours, unit, plan.file_constants) != value_in_unit(
        Fraction(placed.work_hours), unit, plan.constants
    )


def _label(aimed: Aimed) -> str | None:
    """Give the label of the structure an import aims at."""
    return None if aimed.facts is None else aimed.facts.label


def _constants(constants: UnitConstants) -> Json:
    """Give three constants of the units as the report writes them (``UnitConstantValues``)."""
    return {
        "hours_per_day": decimal_text(constants.hours_per_day),
        "hours_per_week": decimal_text(constants.hours_per_week),
        "days_per_month": decimal_text(constants.days_per_month),
    }


def _unit_constants(plan: Plan) -> Json | None:
    """Give the constants of the file and of the installation when they differ (WF-PLA-0160).

    A constant the file does not carry is the default of MS Project; ``None`` when they are equal,
    or those of the installation as a file carries them (``carried``), as the export writes them.
    """
    installation, found = plan.constants, plan.file_constants
    if installation is None or found is None or not plan.constants_differ:
        return None
    return {"file": _constants(found), "installation": _constants(installation)}


def report_of(plan: Plan, read: ReadProject, items: Mapping[UUID, WorkBreakdownItem]) -> Json:
    """Give the report of an import (``ImportReport``), in codes and parameters."""
    aimed = plan.aimed
    differences: list[Json] = []
    if aimed.planning_start_on is not None and plan.start not in {None, aimed.planning_start_on}:
        differences.append(
            _difference("updated", "cost_structure", (None, _label(aimed)), ["planning_start_on"])
        )
    tasks = list(_task_differences(plan))
    differences += [*tasks, *_link_differences(plan), *_absent_differences(plan, items)]
    differences += [
        _difference("updated", "estimate_line", named, ["parent"]) for named in plan.carried_names
    ]
    read_count = len(read.project.tasks)
    ignored = [
        {"kind": each.kind, "count": each.count, "labels": list(each.labels)}
        for each in read.ignored
    ]
    return {
        "format_version": None,
        "read_count": read_count,
        "unchanged_count": read_count - len(plan.rejected) - len(tasks),
        "rejected": sorted(plan.rejected, key=lambda each: each["row"]),
        "refusals": plan.refusals,
        "differences": differences,
        "ignored": ignored,
        "completed_tasks": [],
        "date_mismatches": _mismatches(plan),
        "signals": plan.signals,
        "requires_confirmation_reasons": [],
        "unit_constants": _unit_constants(plan),
        "calendar_gap": plan.gap,
    }
