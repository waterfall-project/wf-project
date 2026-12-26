# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A project of the set written, event after event, by the interfaces of the modules.

As the portfolio of the witness writes its projects (``witness.portfolio``), at the instants the
file gives (``Act.at``), the first project manager of the project the writer of what is judged:
each event opens a revision, or takes the one in progress, changes the model of the project
(``project_model``), reconciles the structure with it — the tasks and the lines of the witness —,
then, for a review, reads the dates the engine gives, lays the states, the remaining to commit and
the actual costs that follow (``project_tracking``), reviews the risks and marks.
"""

from dataclasses import dataclass, field, replace
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from waterfall.core.costs.interface import CostLineLoad
from waterfall.core.estimate.interface import (
    LineEntry,
    LineRemaining,
    lines_for_indicators,
    set_line_remaining,
)
from waterfall.core.planning.interface import (
    DifferentialLoad,
    NodeFilters,
    Place,
    ProgressLoad,
    TimelineView,
    Writer,
    list_nodes,
    load_differential,
    load_merge,
    load_progress,
    load_rebase,
    load_recomposition,
    load_timeline,
    nodes_of_lineages,
    task_of_lineage,
)
from waterfall.core.projects.interface import (
    BORN_LOCK_VERSION,
    ContributorEntry,
    ContributorsLoad,
    DeliverableEntry,
    ExitRequest,
    OrderItemEntry,
    ProjectChange,
    ProjectDraft,
    ProjectLoad,
    SubprojectLoad,
    SubprojectWrite,
    Viewer,
    WorkBreakdownLoad,
    WorkPackageEntry,
    exit_project,
    load_contributors,
    load_project,
    load_subprojects,
    load_work_breakdown,
    stored_lock_version,
    update_project,
)
from waterfall.core.revisions.interface import (
    OWN_ESTIMATE_UP_TO_DATE,
    OWN_ESTIMATE_WHOLE,
    ReferenceToDesignate,
    aimed_structure,
    designate_reference,
    load_marking,
    load_revision,
    own_estimate_lacks,
)
from waterfall.core.risks.interface import (
    OccurrenceLoad,
    RiskEntry,
    RiskLoad,
    RiskReviewEntry,
    load_occurrence,
    load_risk,
    read_risk,
    review_risk,
)
from waterfall.demo.project_model import (
    COMPLETED,
    NOT_STARTED,
    LineState,
    Model,
    TaskState,
    UnknownKeyError,
    duration_of,
    identifier,
    lag_of,
)
from waterfall.demo.project_tracking import Spending, done_share, lay_state, left_of, weekly
from waterfall.platform.identifiers import new_id
from waterfall.witness.estimate_lines import write_lines
from waterfall.witness.filling import Inscription, LineRow, LinkRow, Moment, TaskRow
from waterfall.witness.portfolio import write_import
from waterfall.witness.tasks import add_tasks, inscribe, write_tasks

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from datetime import date
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import NodeView
    from waterfall.demo.project_format import (
        Amendment,
        Anchor,
        Declare,
        Draft,
        Exit,
        Monthly,
        Offer,
        Order,
        ProjectFile,
        Review,
        RiskChange,
        TaskSpec,
    )
    from waterfall.platform.audit import Act

MONTH_NAMES = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)
HOURS_OF_A_DAY = Decimal(7)
LINK_TYPES = {
    "FS": "finish_to_start",
    "SS": "start_to_start",
    "FF": "finish_to_finish",
    "SF": "start_to_finish",
}
ANY_DAY = "{fin}"


@dataclass(frozen=True, slots=True)
class Directory:
    """What the files of the set name by a code or an address, under the identifiers imposed.

    ``roles`` give the identifier of a role and of the category of labour it is in.
    """

    activities: Mapping[str, UUID]
    categories: Mapping[str, UUID]
    roles: Mapping[str, tuple[UUID, UUID]]
    accounts: Mapping[str, UUID]


def _identified(node_of: Callable[[UUID], UUID]) -> Callable[[LineRow], UUID]:
    """Give the node of a line: that of its lineage."""

    def identified(row: LineRow) -> UUID:
        return node_of(row.lineage_id)

    return identified


@dataclass(slots=True)
class _Risks:
    """The risks declared: the tasks of their own estimate, by key, until they occur."""

    own: dict[str, tuple[TaskSpec, ...]] = field(default_factory=dict[str, "tuple[TaskSpec, ...]"])


class ProjectWriting:
    """The writes of one project of the set, in the order of its events."""

    def __init__(
        self,
        session: Session,
        act: Act,
        described: ProjectFile,
        given: tuple[Anchor, Directory],
    ) -> None:
        """Hold the project before its creation."""
        self.session = session
        self.act = act
        self.file = described
        self.anchor, self.directory = given
        key = described.key
        self.project_id = identifier(key, "project")
        managers = [each for each in described.contributors if each.kind == "project_manager"]
        self.manager = Viewer(self._account(managers[0].email), ())
        self.planning_start = described.planning_start.on(self.anchor)
        self.model = Model()
        self.spending = Spending(described.seed)
        self.risks = _Risks()
        self.current: UUID | None = None
        self.marked: UUID | None = None
        self.revisions = 0
        self.imports = 0
        self.documents = 0
        self.last_review: date | None = None
        self.in_progress = False

    def run(self) -> None:
        """Write the project: its creation, then its events in their order."""
        self._create(replace(self.act, at=self.file.created.at(self.anchor)))
        for event in self.file.events:
            act = replace(self.act, at=event.at.at(self.anchor))
            if event.type == "offer":
                self._offer(event, act)
            elif event.type == "order":
                self._order(event, act)
            elif event.type == "review":
                self._review(event, act)
            elif event.type == "amendment":
                self._amendment(event, act)
            elif event.type == "draft":
                self._draft(event, act)
            else:
                self._exit(event, act)

    # --- What the file names ------------------------------------------------------------------

    def _account(self, email: str) -> UUID:
        found = self.directory.accounts.get(email)
        if found is None:
            what = "account"
            raise UnknownKeyError(what, email)
        return found

    def _named[Item](self, what: str, among: Mapping[str, Item], key: str) -> Item:
        found = among.get(key)
        if found is None:
            raise UnknownKeyError(what, key)
        return found

    def _id(self, kind: str, *parts: object) -> UUID:
        return identifier(self.file.key, kind, *parts)

    def _lineage(self, key: str) -> UUID:
        return self._id("task", key)

    def _filled(self, text: str, day: date) -> str:
        """Give a text with the month and the year of a day where it asks for them."""
        month = MONTH_NAMES[day.month - 1]
        dated = f"{month} {day.year}"
        if month.startswith(("a", "o")):
            # French elides "de" before the months that open on a vowel.
            text = text.replace("de {mois}", f"d'{dated}")
        return text.replace("{mois}", dated)

    # --- The project --------------------------------------------------------------------------

    def _create(self, act: Act) -> None:
        identity = self.file.project
        code = identity.code if identity.code_at == "creation" else None
        activity = self._named("activity", self.directory.activities, identity.activity)
        draft = ProjectDraft(identity.label, identity.description, identity.client, code, activity)
        load_project(self.session, ProjectLoad(self.project_id, draft), act)
        entries = tuple(
            ContributorEntry(self._account(each.email), each.kind)
            for each in self.file.contributors
        )
        load_contributors(self.session, ContributorsLoad(self.project_id, entries, 1), act)
        values: dict[str, object] = {
            "inflation_rate": identity.inflation_rate,
            "win_probability": identity.win_probability,
        }
        self._update(values, act)
        if self.file.subprojects:
            loads = tuple(
                SubprojectLoad(
                    self._id("subproject", each.key),
                    SubprojectWrite(f"{identity.code}/{each.key}", each.label),
                )
                for each in self.file.subprojects
            )
            load_subprojects(self.session, self.project_id, loads, act)
        if self.file.work_packages:
            self._breakdown(act)
        for each in self.file.timelines:
            view = TimelineView(self._id("timeline", each.key), each.label)
            load_timeline(self.session, self.project_id, view, act)

    def _update(self, values: dict[str, object], act: Act) -> None:
        counter = stored_lock_version(self.session, self.project_id)
        change = ProjectChange(values, counter)
        update_project(self.session, self.project_id, change, act, self.manager)

    def _breakdown(self, act: Act) -> None:
        entries = tuple(
            WorkPackageEntry(
                package.label,
                tuple(
                    OrderItemEntry(
                        item.label,
                        tuple(
                            DeliverableEntry(label, self._id("deliverable", item.key, label))
                            for label in item.deliverables
                        ),
                        self._id("order_item", item.key),
                    )
                    for item in package.order_items
                ),
                self._id("work_package", package.key),
            )
            for package in self.file.work_packages
        )
        load = WorkBreakdownLoad(self.project_id, entries, BORN_LOCK_VERSION)
        load_work_breakdown(self.session, load, act)

    # --- Revisions and structures -------------------------------------------------------------

    def _open(self, act: Act) -> tuple[UUID, bool]:
        """Give the revision in progress, opened if there is none; tell whether it opened it."""
        if self.current is not None:
            return self.current, False
        self.revisions += 1
        self.current = self._id("revision", self.revisions)
        load_revision(self.session, self.project_id, self.current, act)
        return self.current, True

    def _place(self, revision_id: UUID) -> Place:
        structure_id = aimed_structure(self.session, self.project_id, revision_id, None)
        if structure_id is None:
            message = f"the revision {revision_id} of {self.file.key} holds no main structure"
            raise ValueError(message)
        return Place(self.project_id, revision_id, structure_id)

    def _nodes(self, place: Place, lineages: Iterable[UUID]) -> Callable[[UUID], UUID]:
        """Give the node of each lineage in a structure: the one it holds, else a new one."""
        held = nodes_of_lineages(self.session, self.project_id, place.structure_id, list(lineages))
        made = {lineage: node_id for lineage, (node_id, _) in held.items()}

        def node_of(lineage: UUID) -> UUID:
            if lineage not in made:
                made[lineage] = new_id()
            return made[lineage]

        return node_of

    def _task_row(
        self, key: str, state: TaskState, place: tuple[int, bool], node_id: UUID
    ) -> TaskRow:
        spec = state.spec
        position, summary = place
        start = self.planning_start if spec.start is None else spec.start.on(self.anchor)
        finish = start if spec.finish is None else spec.finish.on(self.anchor)
        hours = Decimal(0) if spec.milestone else HOURS_OF_A_DAY
        return TaskRow(
            revision=self.revisions,
            node_id=node_id,
            lineage_id=self._lineage(key),
            parent_lineage_id=None if spec.parent is None else self._lineage(spec.parent),
            position=position,
            label=spec.label,
            description=spec.description,
            is_summary=summary,
            is_milestone=spec.milestone,
            scheduling_mode=spec.mode,
            duration=duration_of(spec.duration),
            start=Moment(date=start, hours=Decimal(0)),
            finish=Moment(date=finish, hours=hours),
            order_item_id=(
                None if spec.order_item is None else self._id("order_item", spec.order_item)
            ),
            work_package_id=(
                None if spec.work_package is None else self._id("work_package", spec.work_package)
            ),
            predecessors=[
                LinkRow(
                    predecessor_lineage_id=self._lineage(link.after),
                    link_type=LINK_TYPES[link.type],
                    lag=lag_of(link.lag),
                )
                for link in spec.links
            ],
            progress=NOT_STARTED if summary else state.progress,
            started_on=None if summary else state.started_on,
            completed_on=None if summary else state.completed_on,
            inscriptions=[
                Inscription(
                    kind=each.kind,
                    timeline_id=(
                        None if each.timeline is None else self._id("timeline", each.timeline)
                    ),
                )
                for each in spec.inscriptions
            ],
        )

    def _rows(self, model: Model, node_of: Callable[[UUID], UUID]) -> list[TaskRow]:
        summaries, positions = model.summaries(), model.positions()
        return [
            self._task_row(
                key, state, (positions[key], key in summaries), node_of(self._lineage(key))
            )
            for key, state in model.tasks.items()
        ]

    def _write_tasks(self, place: Place, model: Model, act: Act) -> list[TaskRow]:
        node_of = self._nodes(place, (self._lineage(key) for key in model.tasks))
        rows = self._rows(model, node_of)
        written = (self.planning_start, rows)
        write_tasks(self.session, place, written, lambda row: row.node_id, act)
        return rows

    def _line_row(self, task: str, line: LineState, rank: int) -> LineRow:
        spec = line.spec
        if spec.role is None:
            role, category = (
                None,
                self._named("category", self.directory.categories, spec.category or ""),
            )
        else:
            role, category = self._named("role", self.directory.roles, spec.role)
        lineage = self._id("line", task, spec.key)
        return LineRow(
            revision=self.revisions,
            node_id=lineage,
            lineage_id=lineage,
            task_lineage_id=self._lineage(task),
            position=rank,
            label=spec.label,
            cost_category_id=category,
            resource_role_id=role,
            quantity=line.figures.quantity,
            hours=line.figures.hours,
            unit_disbursement=line.figures.unit_disbursement,
            payment_delay_days=spec.payment_delay_days,
            subproject_id=(
                None if spec.subproject is None else self._id("subproject", spec.subproject)
            ),
        )

    def _line_rows(self, tasks: Iterable[tuple[str, TaskState]]) -> list[LineRow]:
        return [
            self._line_row(key, line, rank)
            for key, state in tasks
            for rank, line in enumerate(state.lines.values(), start=1)
        ]

    def _write_lines(
        self, place: Place, rows: list[LineRow], act: Act, *, additive: bool = False
    ) -> None:
        node_of = self._nodes(place, (row.lineage_id for row in rows))
        written = (rows, _identified(node_of))
        write_lines(self.session, place, written, act, additive=additive)

    def _write(self, place: Place, model: Model, act: Act) -> None:
        """Reconcile a structure with the model: its tasks, then its lines."""
        self._write_tasks(place, model, act)
        self._write_lines(place, self._line_rows(model.tasks.items()), act)

    def _inscribe(self, model: Model, act: Act) -> None:
        summaries, positions = model.summaries(), model.positions()
        rows = [
            self._task_row(key, state, (positions[key], key in summaries), self._lineage(key))
            for key, state in model.tasks.items()
            if state.spec.inscriptions
        ]
        inscribe(self.session, self.project_id, rows, act)

    def _dates(self, place: Place) -> dict[UUID, NodeView]:
        """Give each task of a structure as the engine dates it, by lineage."""
        read = list_nodes(self.session, place, NodeFilters(kinds=("task",)))
        return {each.lineage_id: each for each in read.items}

    def _date_descriptions(self, place: Place, act: Act) -> None:
        """Write in the descriptions that ask for it the day their task finishes on."""
        asking = [
            (key, state)
            for key, state in self.model.tasks.items()
            if state.spec.description is not None and ANY_DAY in state.spec.description
        ]
        if not asking:
            return
        dates = self._dates(place)
        for key, state in asking:
            task = dates[self._lineage(key)].task
            if task is None or state.spec.description is None:
                continue
            day = task.finish.day.strftime("%d/%m/%Y")
            described = state.spec.description.replace(ANY_DAY, day)
            state.spec = state.spec.model_copy(update={"description": described})
        self._write_tasks(place, self.model, act)

    # --- The events ---------------------------------------------------------------------------

    def _changed(self, event: Offer | Monthly | Draft, act: Act) -> tuple[UUID, Place]:
        """Open the revision of an event and bring its structure to what the event changes."""
        first = self.revisions == 0
        revision_id, _ = self._open(act)
        self.model.apply(event.changes)
        place = self._place(revision_id)
        self._write(place, self.model, act)
        self._date_descriptions(place, act)
        if first or any(each.op == "add" for each in event.changes):
            self._inscribe(self.model, act)
        return revision_id, place

    def _offer(self, event: Offer, act: Act) -> None:
        revision_id, place = self._changed(event, act)
        for change in event.risks:
            self._risk(change, place, act)
        self._mark(revision_id, event.name, event.description, act)

    def _draft(self, event: Draft, act: Act) -> None:
        revision_id, place = self._changed(event, act)
        if self.in_progress:
            self._progress(place, act, Decimal(1))
        for change in event.risks:
            self._risk(change, self._place(revision_id), act)

    def _mark(self, revision_id: UUID, name: str, description: str, act: Act) -> None:
        day = act.at.date()
        load_marking(
            self.session,
            revision_id,
            self._filled(name, day),
            self._filled(description, day),
            act,
        )
        self.marked, self.current = revision_id, None

    def _order(self, _event: Order, act: Act) -> None:
        if self.marked is None:
            message = f"{self.file.key} is ordered without a marked revision"
            raise ValueError(message)
        if self.file.project.code_at == "order":
            self._update({"code": self.file.project.code}, act)
        counter = stored_lock_version(self.session, self.project_id)
        designated = ReferenceToDesignate(self.marked, counter, act.at)
        designate_reference(self.session, self.project_id, designated, act, self.manager)
        self.in_progress = True

    def _review(self, event: Monthly, act: Act) -> None:
        revision_id, place = self._changed(event, act)
        reached = self._progress(place, act, event.cost_factor)
        for change in event.risks:
            self._risk(change, self._place(revision_id), act)
        description = event.description
        if reached:
            description = f"{description}\nJalons franchis : {', '.join(reached)}."
        self._mark(revision_id, event.name, description, act)
        self.last_review = act.at.date()

    def _progress(self, place: Place, act: Act, factor: Decimal) -> list[str]:
        """Lay the states, the remaining and the costs of a day; name the milestones reached."""
        day = act.at.date()
        dates = self._dates(place)
        self._estimated(place)
        changed: list[tuple[str, TaskState]] = []
        finishes: dict[str, date] = {}
        summaries = self.model.summaries()
        for key, state in self.model.tasks.items():
            task = dates[self._lineage(key)].task
            if task is None or (key in summaries and not state.lines):
                continue
            finishes[key] = task.finish.day
            if lay_state(state, task.start.day, task.finish.day, day):
                changed.append((key, state))
        shares: dict[UUID, Decimal] = {}
        for key, state in self.model.tasks.items():
            if key not in finishes:
                continue
            for line in state.lines.values():
                left_of(state, line, finishes[key], day)
                share = self._consumed(state, line, finishes[key], day - timedelta(days=1))
                if share is not None:
                    shares[self._id("line", key, line.spec.key)] = share
        for key, state in changed:
            if key in summaries:
                continue
            node = dates[self._lineage(key)]
            load = ProgressLoad(node.node_id, state.progress, state.started_on, state.completed_on)
            load_progress(self.session, self.project_id, load, act)
        for key, state in changed:
            if key in summaries and state.progress == COMPLETED:
                self._close_own_lines(place, key, state, act)
        self._write_lines(place, self._line_rows(self.model.tasks.items()), act)
        self._import(shares, factor, act)
        return [
            f"{state.spec.label} ({state.completed_on:%d/%m/%Y})"
            for _, state in changed
            if state.spec.milestone and state.progress == COMPLETED and state.completed_on
        ]

    def _consumed(
        self, state: TaskState, line: LineState, finish: date, day: date
    ) -> Decimal | None:
        """Give the share of a line consumed by the end of a day, none before its task starts.

        A disbursement committed by another task is consumed whole once that task is completed, and
        nothing of it is left to commit from then on.
        """
        if line.spec.engaged_by is not None:
            if self.model.task(line.spec.engaged_by).progress != COMPLETED:
                return None
            line.figures = line.planned.nought()
            return Decimal(1)
        if state.started_on is None:
            return None
        if state.progress == COMPLETED:
            return Decimal(1)
        if line.spec.role is None:
            return Decimal(0)
        return done_share(state.started_on, finish, day)

    def _close_own_lines(self, place: Place, key: str, state: TaskState, act: Act) -> None:
        """Set to nought the own lines of a summary that finishes, by the gesture of the review.

        A summary that bears lines of its own is completed by them once its subordinates are
        (WF-PLA-0040): no state is laid on it.
        """
        writer = Writer(replace(act, author=self.manager.user_id), None)
        for line in state.lines.values():
            row = self._line_row(key, line, 1)
            held = nodes_of_lineages(
                self.session, self.project_id, place.structure_id, [row.lineage_id]
            )
            node_id, version = held[row.lineage_id]
            figure = "hours" if row.resource_role_id is not None else "quantity"
            figures = LineEntry(
                label=row.label,
                cost_category_id=row.cost_category_id,
                resource_role_id=row.resource_role_id,
                quantity=row.quantity,
                hours=row.hours,
                unit_disbursement=row.unit_disbursement,
                sent=frozenset({figure}),
                lock_version=version,
            )
            entry = LineRemaining(figures, completed_on=state.completed_on)
            set_line_remaining(self.session, place, node_id, entry, writer)

    def _estimated(self, place: Place) -> None:
        """Keep the amount of each line whose figures are its planned ones, as it is priced."""
        lineages = {
            self._id("line", key, line.spec.key): line
            for key, state in self.model.tasks.items()
            for line in state.lines.values()
            if line.figures == line.planned
        }
        held = nodes_of_lineages(self.session, self.project_id, place.structure_id, list(lineages))
        by_node = {node_id: lineage for lineage, (node_id, _) in held.items()}
        for line in lines_for_indicators(self.session, self.project_id, place.revision_id):
            lineage = by_node.get(line.node_id)
            if lineage is not None:
                self.spending.estimated[lineage] = line.reestimated_amount

    def _import(self, shares: Mapping[UUID, Decimal], factor: Decimal, act: Act) -> None:
        """Import what was spent and not booked yet, each cost on the date it was committed.

        The import covers the days since the last review, to the day before this one.
        """
        due = self.spending.due(shares, factor)
        if not due:
            return
        self.imports += 1
        after = self.last_review or self.planning_start - timedelta(days=1)
        last = act.at.date() - timedelta(days=1)
        first = min(after + timedelta(days=1), last)
        loads: list[CostLineLoad] = []
        for (document, subproject), amount in sorted(self._pieces(due, (first, last)).items()):
            self.documents += 1
            code = f"{self.file.project.code}/{subproject}" if subproject else None
            loads.append(
                CostLineLoad(
                    cost_line_id=self._id("cost", self.documents),
                    document_number=f"{self.file.seed % 100:02d}{self.documents:08d}",
                    document_item="10",
                    document_date=document,
                    amount=amount,
                    subproject_code=code,
                    passthrough={},
                )
            )
        entry = self._id("import", self.imports)
        requested = (self.manager.user_id, act)
        write_import(self.session, self.project_id, (entry, loads), requested, (first, last))

    def _pieces(
        self, due: Mapping[UUID, Decimal], period: tuple[date, date]
    ) -> dict[tuple[date, str], Decimal]:
        """Date the amounts due within the period of an import, by date and subproject.

        A disbursement bears the day of what commits it; labour is spread over the weeks worked of
        its task, one piece a week and a subproject for all its lines.
        """
        first, last = period
        held = {
            self._id("line", key, line.spec.key): (state, line.spec)
            for key, state in self.model.tasks.items()
            for line in state.lines.values()
        }
        pieces: dict[tuple[date, str], Decimal] = {}
        for lineage, amount in due.items():
            state, spec = held[lineage]
            subproject = spec.subproject or ""
            if spec.role is None:
                committed = state if spec.engaged_by is None else self.model.task(spec.engaged_by)
                day = committed.completed_on or last
                dated = [(min(max(day, first), last), amount)]
            else:
                end = min(state.completed_on or last, last)
                start = max(state.started_on or end, first)
                dated = weekly(min(start, max(end, first)), max(end, first), amount)
            for day, share in dated:
                pieces[day, subproject] = pieces.get((day, subproject), Decimal(0)) + share
        return {key: amount for key, amount in pieces.items() if amount > 0}

    def _amendment(self, event: Amendment, act: Act) -> None:
        revision_id, opened = self._open(act)
        main = self._place(revision_id)
        if opened:
            self._write(main, self.model, act)
        structure_id = self._id("amendment", event.name)
        load = DifferentialLoad(structure_id, event.label, {})
        load_differential(self.session, (self.project_id, revision_id), load, act)
        changed = self.model.copy()
        changed.apply(event.changes)
        place = Place(self.project_id, revision_id, structure_id)
        self._write(place, changed, act)
        day = act.at.date()
        named = (self._filled(event.name, day), self._filled(event.description, day))
        load_merge(self.session, place, named, act)
        self.model = changed
        self._inscribe(self.model, act)
        self.marked, self.current = revision_id, None

    def _exit(self, event: Exit, act: Act) -> None:
        counter = stored_lock_version(self.session, self.project_id)
        request = ExitRequest(event.state, event.reason, counter)
        exit_project(self.session, self.project_id, request, act, self.manager)

    # --- The risks ----------------------------------------------------------------------------

    def _risk(self, change: RiskChange, place: Place, act: Act) -> None:
        writer = Writer(replace(act, author=self.manager.user_id), None)
        if change.op == "declare":
            self._declare(change, place, writer)
        elif change.op == "review":
            self._review_risk(change, place, writer)
        else:
            risk_id = self._id("risk", change.key)
            self._up_to_date(risk_id, place, writer.act)
            load_occurrence(self.session, self.project_id, OccurrenceLoad(risk_id), writer.act)
            for spec in self.risks.own.pop(change.key, ()):
                self.model.add(spec)

    def _declare(self, change: Declare, place: Place, writer: Writer) -> None:
        risk_id = self._id("risk", change.key)
        lineage = self._lineage(change.provision_task)
        task = task_of_lineage(self.session, self.project_id, place.structure_id, lineage)
        if task is None:
            what = "task"
            raise UnknownKeyError(what, change.provision_task)
        entry = RiskEntry(
            label=change.label,
            probability=change.probability,
            description=change.description,
            mitigation_notes=change.mitigation,
            provision_cost_category_id=None,
            provision_subproject_id=(
                None if change.subproject is None else self._id("subproject", change.subproject)
            ),
            provision_task_id=task.node_id,
        )
        structure_id = new_id()
        load = RiskLoad(entry, risk_id, structure_id, self._id("provision", change.key))
        load_risk(self.session, self.project_id, load, writer, self.manager)
        own = Place(self.project_id, place.revision_id, structure_id)
        rows = [
            self._task_row(spec.key, TaskState.of(spec), (rank, False), new_id())
            for rank, spec in enumerate(change.tasks, start=1)
        ]
        written = (self.planning_start, rows)
        add_tasks(self.session, own, written, lambda row: row.node_id, writer.act)
        lines = self._line_rows((spec.key, TaskState.of(spec)) for spec in change.tasks)
        self._write_lines(own, lines, writer.act, additive=True)
        self.risks.own[change.key] = change.tasks

    def _up_to_date(self, risk_id: UUID, place: Place, act: Act) -> None:
        """Bring the own estimate of a risk up to date, as the screen does before a review."""
        read = read_risk(self.session, self.project_id, risk_id, place.revision_id, self.manager)
        lacks = own_estimate_lacks(self.session, self.project_id, read.structure_id)
        if OWN_ESTIMATE_UP_TO_DATE not in lacks:
            return
        own = Place(self.project_id, place.revision_id, read.structure_id)
        if OWN_ESTIMATE_WHOLE in lacks:
            load_recomposition(self.session, own, act)
        load_rebase(self.session, own, act)

    def _review_risk(self, change: Review, place: Place, writer: Writer) -> None:
        risk_id = self._id("risk", change.key)
        if change.state == "identified":
            self._up_to_date(risk_id, place, writer.act)
        read = read_risk(self.session, self.project_id, risk_id, place.revision_id, self.manager)
        entry = RiskReviewEntry(risk_id, change.probability, change.state, read.lock_version)
        review_risk(self.session, self.project_id, entry, writer, self.manager)
        if change.state == "dismissed":
            self.risks.own.pop(change.key, None)
