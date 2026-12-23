# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The analysis of the workbook of an estimate against a structure, private to the module.

The lines read (``excel/reader``) are matched with those of the structure by their lineage, the
« ID ligne » column the export writes; a line without one, or with one the structure does not
hold — or one an earlier row of the file took already —, is a new line. Its task is the one
« Tâches » gives its entry the lineage of, or else the one task of the structure that carries its
label (``AMBIGUOUS_TASK_LABEL`` for several, ``UNKNOWN_TASK`` for none, ``params.value`` the cell);
its role or its category is read by the code between the last parentheses of the entry of the list
of « Paramètres », « label (code) », or by its code alone, the label being only indicative (#2689):
a role renamed since the export, or the file of a marked revision imported into the current one, is
read as it was; a category by its accounting code (WF-REF-0040, #2688); a code a role and a category
share by the label the entry gives when it is that of one kind only, else by the kind of the line
it replaces, and a new line then is rejected (``UNKNOWN_RESOURCE_ROLE``), as an entry of no
known code is; its subproject by its code (``UNKNOWN_SUBPROJECT``). Each line
is then judged as its entry is (``entries.judged_line``): its refusals on a field reject it, by the
code of the field and the header of its column (``params.header``), a provision category among them
(``PROVISION_CATEGORY_RESERVED``), and a product or a reestimated amount that overflows its
column, priced on the task as it stands (``VALIDATION_FAILED`` at the quantity, #3095); and the
rule of a subproject that received actual costs, which rejects nothing before EP-09
(``SUBPROJECT_HAS_ACTUAL_COSTS``). On the main structure, a new line
under a completed task, or a line changed or moved under or from one, is rejected as its entry is
refused (``STATE_FORBIDS_OPERATION``, ``task_not_completed``, #1767). A labour line whose role would
leave its task without an hour in its week, the roles of the lines its task keeps intersected day
by day in the order of the file, is rejected (``TASK_WITHOUT_WORKING_HOURS``, WF-PLA-0010): judged
on the structure the import leaves, every write of the file made, so that its application, which
writes them in one write of the tree, finds what the report says. The lines of the structure the
file no longer carries are removed, but kept under a started or completed task (``kept``,
WF-INTF-0100). A provision line of a risk, on the main structure, is its risk's alone (WF-RIS-0010):
a line of the file that carries its lineage is ignored and named (``provision_lines``), and the line
the file no longer carries is kept and signalled (``kept``), never removed (US-2580/L2). An
estimate exported filtered to what a differential designates (``WorkbookRead.scope``), which the
opening admits on a differential alone, removes nothing: a line or a task it does not carry is left
as it is, neither removed nor kept, and the report says the file filtered (``filtered``; US-4950,
#6766). A cell
empty reads as nought for a figure — the default of a creation —, as no subproject, and as the label
left as it is, composed at a creation.

What the workbook does not give is no refusal: a tab without the headers of lines is ignored, as an
unknown column; a header of a column read that a tab lacks reads its cells empty, and what follows
— lines created for want of a lineage, values changed, lines rejected — is in ``differences`` and
``rejected``, which the user reads before confirming (WF-INTF-0080).

The report is the contract's (``ImportReport``): nothing is written by the analysis.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Protocol
from uuid import UUID

from waterfall.core.cost_settings.interface import (
    CostCategoryFilters,
    CostCategorySort,
    Page,
    category_label_of,
    list_cost_categories,
)
from waterfall.core.estimate.costing import (
    HOURLY_RATE_MISSING,
    TASK_WITHOUT_WORKING_HOURS,
    calendar_hours,
)
from waterfall.core.estimate.entries import ConsumptionYearError, LineEntry, judged_line
from waterfall.core.estimate.excel import reader
from waterfall.core.estimate.excel.writer import FORMAT_VERSION
from waterfall.core.estimate.reading import COMPLETED, NOT_STARTED, TASK_NOT_COMPLETED, rows_of
from waterfall.core.estimate.recalling import remembering
from waterfall.core.estimate.remaining.reviewing import provisions_of
from waterfall.core.estimate.tables import (
    DISBURSEMENT_SCALE,
    HOURS_SCALE,
    LABEL_LENGTH,
    QUANTITY_SCALE,
)
from waterfall.core.estimate.writing import judged_amounts
from waterfall.core.planning.interface import (
    BearingTask,
    NodeFilters,
    Place,
    lineages_of,
    lines_of,
    list_nodes,
)
from waterfall.core.projects.interface import (
    NOBODY,
    SubprojectFilters,
    SubprojectSort,
    list_subprojects,
)
from waterfall.core.resource_settings.interface import (
    RoleFilters,
    RoleSort,
    RoleWindow,
    list_roles,
    role_calendars,
)
from waterfall.core.revisions.interface import structure_facts
from waterfall.platform.decimals import rounded_to
from waterfall.platform.errors import STATE_FORBIDS_OPERATION, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from sqlalchemy.orm import Session

    from waterfall.core.cost_settings.interface import CostCategoryView
    from waterfall.core.estimate.entries import Draft
    from waterfall.core.estimate.excel.reader import ReadLine, WorkbookRead
    from waterfall.core.estimate.tables import EstimateLine
    from waterfall.core.exchanges.interface import ImportTarget
    from waterfall.core.planning.interface import TaskView
    from waterfall.core.resource_settings.interface import RoleView

TASK = "task"
LINE = "estimate_line"
NUMBER_INVALID = "NUMBER_INVALID"
VALUE_REQUIRED = "VALUE_REQUIRED"
VALUE_TOO_LONG = "VALUE_TOO_LONG"
UNKNOWN_TASK = "UNKNOWN_TASK"
UNKNOWN_RESOURCE_ROLE = "UNKNOWN_RESOURCE_ROLE"
UNKNOWN_SUBPROJECT = "UNKNOWN_SUBPROJECT"
AMBIGUOUS_TASK_LABEL = "AMBIGUOUS_TASK_LABEL"
DUPLICATE_LINEAGE = "DUPLICATE_LINEAGE"
PROVISION_LINES = "provision_lines"
NOUGHT = Decimal(0)
EVERY = 10**9
# The header of the column that carries each field of a line, as a refusal of its entry names it.
HEADERS = {
    "label": reader.LABEL_HEADER,
    "cost_category_id": reader.ROLE_OR_CATEGORY_HEADER,
    "resource_role_id": reader.ROLE_OR_CATEGORY_HEADER,
    "quantity": reader.QUANTITY_HEADER,
    "hours": reader.HOURS_HEADER,
    "unit_disbursement": reader.DISBURSEMENT_HEADER,
    "payment_delay_days": reader.PAYMENT_DELAY_HEADER,
    "subproject_id": reader.SUBPROJECT_HEADER,
}

type Report = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Aimed:
    """The structure an import aims at, as read: its tasks, its lines by lineage, their tasks.

    ``revision_id`` is none, and the structure empty, for a project without a revision yet.
    ``provisions`` the provision lines of the main structure, by their node, which no import
    writes: those of a risk, of a category of the provision kind (EP-08, "Ce qui reconnaît une
    ligne de provision").
    """

    project_id: UUID
    revision_id: UUID | None
    is_main: bool
    tasks: dict[UUID, TaskView]
    task_lineages: dict[UUID, UUID]
    lines: dict[UUID, EstimateLine]
    bearers: dict[UUID, UUID]
    provisions: frozenset[UUID] = frozenset()

    def bearer(self, task_id: UUID) -> BearingTask:
        """Give a task of the structure as the entry of a line judges it."""
        task, revision = self.tasks[task_id], self.revision_id
        if revision is None:
            msg = "a structure without a revision holds no task"
            raise LookupError(msg)
        return BearingTask(
            task_id,
            revision,
            task.label,
            task.start,
            task.finish,
            task.calendar_hours,
            task.progress,
            self.is_main,
        )


def readings(text: str) -> list[tuple[str, str | None]]:
    """Give the ways an entry « label (code) » can be read, as (code, label), the likeliest first.

    The code is the one between the parentheses that end the text (#2689): each « ( » of the text
    from the right opens one reading, so that a code which holds parentheses is found too
    (« Pièce (A(B)) », code « A(B) »); the text whole, as a code alone, comes last.
    """
    stripped = text.strip()
    found: list[tuple[str, str | None]] = []
    if stripped.endswith(")"):
        openings = [at for at, each in enumerate(stripped) if each == "("]
        found = [
            (stripped[at + 1 : -1].strip(), stripped[:at].strip()) for at in reversed(openings)
        ]
    return [*found, (stripped, None)]


def designation(text: str) -> tuple[str, str | None]:
    """Give the code an entry « label (code) » designates, and its label; a text alone, as code.

    The code is the one between the last parentheses that end the text (#2689); a text that does
    not end so is a code alone, without a label.
    """
    return readings(text)[0]


@dataclass(frozen=True, slots=True)
class Reference:
    """What a line names of the reference and the project: roles, categories, subprojects.

    ``roles`` by their code, ``categories`` by their accounting code (#2688), ``subprojects`` by
    their code.
    """

    roles: dict[str, RoleView]
    categories: dict[str, CostCategoryView]
    subprojects: dict[str, UUID]
    roles_by_id: dict[UUID, RoleView]

    def named(
        self, text: str, *, labour: bool | None = None
    ) -> tuple[RoleView | None, CostCategoryView | None]:
        """Give the role or the category a cell names, by its code; neither when none bears it.

        A code a role and a category share is read by the label of the entry when it is the label
        of one of the two kinds and not of the other; else by ``labour``, the kind of the line the
        entry replaces (true for a labour line), and for a new line, or an entry without a label
        or with one of neither, it is neither: the entry is ambiguous. A code is looked for by
        each reading of the text (``readings``), so that it may hold parentheses.
        """
        for code, label in readings(text):
            role, category = self.roles.get(code), self.categories.get(code)
            if role is not None and category is not None:
                if label == category.label and label != role.label:
                    return None, category
                if label == role.label and label != category.label:
                    return role, None
                if labour is None:
                    return None, None
                return (role, None) if labour else (None, category)
            if role is not None or category is not None:
                return role, category
        return None, None


@dataclass(frozen=True, slots=True)
class Planned:
    """A line of the file accepted: its row, its task, what it writes, the line it changes."""

    line: ReadLine
    task_id: UUID
    entry: LineEntry
    current: EstimateLine | None
    role_id: UUID | None
    label: str
    fields: tuple[str, ...]


@dataclass(slots=True)
class Analysis:
    """What the analysis finds: the lines accepted, the rejections, the lines left behind.

    ``removed`` the lines left behind the import removes, those of ``left`` under a task unstarted
    — and, at the application, that the report confirmed announced removed; ``provisions`` the
    designations of the provision lines the file carries, ignored, in its order.
    """

    planned: list[Planned] = field(default_factory=list[Planned])
    rejected: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    left: list[UUID] = field(default_factory=list[UUID])
    removed: list[UUID] = field(default_factory=list[UUID])
    provisions: list[str] = field(default_factory=list[str])


@dataclass(frozen=True, slots=True)
class Judging:
    """How the lines of a file are judged.

    ``locking`` as the application writes, not as the analysis, which cannot lock; ``headers`` the
    column of each field in the workbook read — a field no column carries, the subproject of a tab
    of a remaining to commit, is named by none.
    """

    locking: bool
    headers: Mapping[str, str] = field(default_factory=lambda: HEADERS)


@dataclass(frozen=True, slots=True)
class Confirmed:
    """What the report a user confirmed holds back, which its application analyses again with.

    ``rejected`` the rows it rejected, by tab and row, which the application leaves as they are
    whatever the analysis now finds; ``removed`` the lineages of the lines it announced removed,
    the others left as they are — one entered since the analysis among them (WF-INTF-0080).
    """

    rejected: frozenset[tuple[str, int]]
    removed: frozenset[str]


def aimed(session: Session, target: ImportTarget) -> Aimed:
    """Read the structure an import aims at; an empty one when the project has no revision yet."""
    project_id, revision_id, structure_id = (
        target.project_id,
        target.revision_id,
        target.structure_id,
    )
    if revision_id is None or structure_id is None:
        return Aimed(
            project_id, None, is_main=True, tasks={}, task_lineages={}, lines={}, bearers={}
        )
    is_main = structure_facts(session, project_id, structure_id, lock=False).is_main
    read = list_nodes(
        session, Place(project_id, revision_id, structure_id), NodeFilters(kinds=(TASK,))
    )
    tasks = {item.node_id: item.task for item in read.items if item.task is not None}
    bearing = lines_of(session, project_id, list(tasks))
    nodes = [node for held in bearing.values() for node in held]
    rows = {row.node_id: row for row in rows_of(session, project_id, nodes)}
    lineages = lineages_of(session, project_id, nodes)
    task_lineages = {item.node_id: item.lineage_id for item in read.items}
    provisions = provisions_of(session, list(rows.values())) if is_main else frozenset[UUID]()
    held = Aimed(project_id, revision_id, is_main, tasks, task_lineages, {}, {}, provisions)
    for task_id, lines in bearing.items():
        for node in lines:
            if node in rows:
                held.lines[lineages[node]] = rows[node]
                held.bearers[node] = task_id
    return held


def reference_of(session: Session, project_id: UUID) -> Reference:
    """Read the roles by code, the categories by accounting code, the subprojects by code."""
    every = frozenset({True, False})
    roles = list_roles(
        session,
        RoleFilters(states=every),
        RoleSort(category_label_of),
        RoleWindow(EVERY, 0),
        may_change=False,
    ).roles
    categories = list_cost_categories(
        session,
        CostCategoryFilters(states=every),
        CostCategorySort(),
        Page(EVERY, 0),
        may_change=False,
    ).categories
    named_roles = {role.code: role for role in roles}
    named_categories = {category.accounting_code: category for category in categories}
    # The commands of the subprojects are not read: an account that holds no permission lists them.
    viewer = NOBODY
    subprojects = list_subprojects(
        session, project_id, viewer, SubprojectFilters(), SubprojectSort()
    )
    return Reference(
        named_roles,
        named_categories,
        {each.code: each.subproject_id for each in subprojects},
        {role.resource_role_id: role for role in roles},
    )


def rejection(line: ReadLine, code: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Give the rejection of a line by its tab and its row, its reason and its parameters."""
    return {"sheet": line.sheet, "row": line.row, "code": code, "params": dict(params or {})}


@dataclass(frozen=True, slots=True)
class Designations:
    """What designates a task: « Tâches » by entry, the tasks by lineage and by label."""

    entries: Mapping[str, str]
    by_lineage: dict[str, UUID]
    by_label: dict[str, list[UUID]]


def designations(held: Aimed, entries: Mapping[str, str]) -> Designations:
    """Index the tasks of a structure by their lineage and their label, in the order of the plan."""
    by_label: dict[str, list[UUID]] = {}
    for node, task in held.tasks.items():
        by_label.setdefault(task.label, []).append(node)
    by_lineage = {str(held.task_lineages[node]): node for node in held.tasks}
    return Designations(entries, by_lineage, by_label)


def designated_task(line: ReadLine, held: Aimed, named: Designations) -> UUID | dict[str, Any]:
    """Designate the task of a line: by « Tâches », else by its label; or give its rejection."""
    text = line.task
    if text is None:
        return rejection(line, VALUE_REQUIRED, {"header": reader.TASK_HEADER})
    lineage = named.entries.get(text)
    if lineage is not None:
        found = named.by_lineage.get(lineage)
        return rejection(line, UNKNOWN_TASK, {"value": text}) if found is None else found
    same = named.by_label.get(text, [])
    if len(same) == 1:
        return same[0]
    if not same:
        return rejection(line, UNKNOWN_TASK, {"value": text})
    tasks = [named_task(held, node) for node in same]
    return rejection(line, AMBIGUOUS_TASK_LABEL, {"label": text, "tasks": tasks})


def named_task(held: Aimed, task_id: UUID) -> dict[str, str]:
    """Name a task of the structure as a report does: by its lineage and its label."""
    return {"lineage_id": str(held.task_lineages[task_id]), "label": held.tasks[task_id].label}


def by_lineage(refused: ConsumptionYearError, held: Aimed) -> ConsumptionYearError:
    """Name the tasks a write of the structure refused as a report does: by lineage and label."""
    tasks: list[dict[str, str]] = []
    for each in refused.params["tasks"]:
        node_id = UUID(each["node_id"])
        tasks.append({"lineage_id": str(held.task_lineages[node_id]), "label": each["label"]})
    return ConsumptionYearError(refused.code, {"tasks": tasks})


def _figure(value: Decimal | None) -> Decimal:
    return NOUGHT if value is None else value


def _rounded(value: Decimal | None, scale: int, *, keep_none: bool) -> Decimal | None:
    """Round a figure of a cell to the scale of its column (US-4040).

    An empty cell of the figure the line does not accept stays empty, the other counts for nought.
    """
    if value is None:
        return None if keep_none else NOUGHT
    return rounded_to(value, scale)


def entry_of(
    line: ReadLine,
    reference: Reference,
    rejected: list[dict[str, Any]],
    current: EstimateLine | None,
) -> tuple[LineEntry, UUID | None] | None:
    """Give what a line sends, as its entry would; or none, its rejections added."""
    before = len(rejected)
    role = category = None
    text = line.role_or_category
    if text is None:
        rejected.append(rejection(line, VALUE_REQUIRED, {"header": reader.ROLE_OR_CATEGORY_HEADER}))
    else:
        labour = None if current is None else current.resource_role_id is not None
        role, category = reference.named(text, labour=labour)
        if role is None and category is None:
            rejected.append(rejection(line, UNKNOWN_RESOURCE_ROLE, {"value": text}))
    subproject = None
    if line.subproject is not None:
        subproject = reference.subprojects.get(line.subproject)
        if subproject is None:
            rejected.append(rejection(line, UNKNOWN_SUBPROJECT, {"value": line.subproject}))
    delay = _figure(line.payment_delay)
    if delay != delay.to_integral_value():
        header = reader.PAYMENT_DELAY_HEADER
        rejected.append(rejection(line, NUMBER_INVALID, {"value": str(delay), "header": header}))
    if line.label is not None and len(line.label) > LABEL_LENGTH:
        params = {"max_length": LABEL_LENGTH, "header": reader.LABEL_HEADER}
        rejected.append(rejection(line, VALUE_TOO_LONG, params))
    if len(rejected) > before:
        return None
    # A labour line sends its role and its hours, another its category and its disbursement; the
    # figure of the other kind is sent only when the cell carries one, which the entry refuses.
    labour = role is not None
    sent = {"quantity", "payment_delay_days", "subproject_id"}
    sent |= {"resource_role_id", "hours"} if labour else {"cost_category_id", "unit_disbursement"}
    if (line.disbursement if labour else line.hours) is not None:
        sent.add("unit_disbursement" if labour else "hours")
    if line.label is not None:
        sent.add("label")
    entry = LineEntry(
        label=line.label,
        cost_category_id=None if category is None else category.cost_category_id,
        quantity=rounded_to(_figure(line.quantity), QUANTITY_SCALE),
        resource_role_id=None if role is None else role.resource_role_id,
        hours=_rounded(line.hours, HOURS_SCALE, keep_none=not labour),
        unit_disbursement=_rounded(line.disbursement, DISBURSEMENT_SCALE, keep_none=labour),
        payment_delay_days=int(delay),
        subproject_id=subproject,
        sent=frozenset(sent),
    )
    return entry, None if role is None else role.resource_role_id


def changed_columns(draft: Draft, current: EstimateLine, *, moved: bool) -> tuple[str, ...]:
    """Name the columns a line changes, in the order of ``NodeColumn``, then ``parent``."""
    pairs = (
        ("label", draft.label, current.label),
        ("cost_category", draft.cost_category_id, current.cost_category_id),
        ("resource_role", draft.resource_role_id, current.resource_role_id),
        ("quantity", draft.quantity, current.quantity),
        ("hours", draft.hours, current.hours),
        ("unit_disbursement", draft.unit_disbursement, current.unit_disbursement),
        ("subproject", draft.subproject_id, current.subproject_id),
        ("payment_delay_days", draft.payment_delay_days, current.payment_delay_days),
    )
    changed = [name for name, after, held in pairs if after != held]
    return (*changed, "parent") if moved else tuple(changed)


def judged(
    session: Session,
    line: ReadLine,
    held: Aimed,
    sent: tuple[UUID, LineEntry, EstimateLine | None],
    judging: Judging,
) -> Draft | list[dict[str, Any]]:
    """Judge a line as its entry is; give its draft, or the rejections of its fields."""
    task_id, entry, current = sent
    headers = judging.headers
    try:
        bearer = held.bearer(task_id)
        draft = judged_line(
            session, (held.project_id, bearer), entry, current, locking=judging.locking
        )
        # Its amounts priced as its application prices them: a line that overflows is rejected here.
        # A line left as it is, or only moved under another task, is not written, so not priced:
        # the application moves it without writing its amounts, no rejection can reach it.
        if current is None or changed_columns(draft, current, moved=False):
            held_line = None if current is None else current.node_id
            judged_amounts(session, (held.project_id, bearer, held_line), draft)
    except ConsumptionYearError as refusal:
        # The line cannot be priced in a year its column keeps: rejected at the report, as a
        # figure that overflows is, naming the task by its lineage as a report does (US-4050).
        return [rejection(line, refusal.code, {"tasks": [named_task(held, task_id)]})]
    except UnprocessableError as refusal:
        found: list[dict[str, Any]] = []
        if refusal.code == HOURLY_RATE_MISSING:
            # The category of the line has no rate: the column that designates it is the reason.
            header = reader.ROLE_OR_CATEGORY_HEADER
            return [rejection(line, HOURLY_RATE_MISSING, {**refusal.params, "header": header})]
        for fault in refusal.fields:
            header = headers.get(fault.pointer.rsplit("/", 1)[-1])
            named = {} if header is None else {"header": header}
            found.append(rejection(line, fault.code, {**fault.params, **named}))
        return found
    return draft


def _completed(held: Aimed, tasks: Iterable[UUID]) -> UUID | None:
    """Give the first completed task among those named, on the main structure alone (#1767)."""
    if not held.is_main:
        return None
    return next((each for each in tasks if held.tasks[each].progress == COMPLETED), None)


@dataclass(frozen=True, slots=True)
class Matched:
    """The lines read matched with those of the structure by their lineage.

    ``lines`` each line alone on its lineage, in the order of the file, with the line of the
    structure it updates, none for one it creates; ``taken`` the lineages of the structure the file
    carries, those of a line rejected among them; ``rejected`` the lines of a lineage doubled.
    """

    lines: list[tuple[ReadLine, EstimateLine | None]]
    taken: set[UUID]
    rejected: list[dict[str, Any]]


def matched(held: Aimed, read: WorkbookRead) -> Matched:
    """Match each line read with the line of the structure of its lineage; one without creates.

    Pure: the numeric examples replay it (WF-INTF-0100), as ``accepted`` and ``left_behind``.
    """
    taken: set[UUID] = {
        lineage
        for each in read.rejected
        if (lineage := lineage_of(each.lineage)) is not None and lineage in held.lines
    }
    alone, doubled, twice = alone_on_lineage(read.lines)
    taken |= twice & held.lines.keys()
    lines: list[tuple[ReadLine, EstimateLine | None]] = []
    for line in alone:
        lineage = lineage_of(line.lineage)
        current = held.lines.get(lineage) if lineage is not None and lineage not in taken else None
        if current is not None and lineage is not None:
            taken.add(lineage)
        lines.append((line, current))
    return Matched(lines, taken, doubled)


def left_behind(
    held: Aimed, read: WorkbookRead, taken: Collection[UUID], confirmed: Confirmed | None = None
) -> tuple[list[UUID], list[UUID]]:
    """Give the lines of the structure the file no longer carries, then those of them it removes.

    A filtered file leaves alone what it does not carry: it designates part of a differential.
    ``taken`` the lineages the file carries (``Matched``), ``confirmed`` as ``analyse`` reads it.
    """
    if read.scope is not None:
        return [], []
    left = {line.node_id: lineage for lineage, line in held.lines.items() if lineage not in taken}
    removed = [
        node
        for node, lineage in left.items()
        if not started(held, node)
        and node not in held.provisions
        and (confirmed is None or str(lineage) in confirmed.removed)
    ]
    return list(left), removed


def analyse(
    session: Session, held: Aimed, read: WorkbookRead, confirmed: Confirmed | None = None
) -> Analysis:
    """Match and judge every line read against the structure; nothing is written.

    ``confirmed`` the report the application writes, none for the analysis: a row it rejected is
    left out before the hours of the tasks are judged, and only the lines it announced removed go,
    so that the hours are judged on what the application writes.
    """
    reference = reference_of(session, held.project_id)
    named = designations(held, read.tasks)
    found = Analysis(rejected=[reader_rejection(each) for each in read.rejected])
    carried = matched(held, read)
    found.rejected += carried.rejected
    # Nothing is written here, so what the pricing of each line reads is read once for all of them.
    with remembering(session):
        for line, current in carried.lines:
            if current is not None and ignored_provision(held, current, found):
                continue
            judging = Judging(locking=confirmed is not None)
            plan(session, (line, current), held, (reference, named), (found, judging))
    found.left, found.removed = left_behind(held, read, carried.taken, confirmed)
    if confirmed is not None:
        found.planned = [
            each
            for each in found.planned
            if (each.line.sheet, each.line.row) not in confirmed.rejected
        ]
    judge_hours(session, held, reference, found)
    return found


def plan(
    session: Session,
    read: tuple[ReadLine, EstimateLine | None],
    held: Aimed,
    named: tuple[Reference, Designations],
    outcome: tuple[Analysis, Judging],
) -> None:
    """Plan a line read, or reject it; a line rejected that exists is left as it is."""
    line, current = read
    reference, designated = named
    found, judging = outcome
    task = designated_task(line, held, designated)
    if isinstance(task, dict):
        found.rejected.append(task)
        entry_of(line, reference, found.rejected, current)
        return
    sent = entry_of(line, reference, found.rejected, current)
    if sent is None:
        return
    draft = judged(session, line, held, (task, sent[0], current), judging)
    if isinstance(draft, list):
        found.rejected.extend(draft)
        return
    planned = accepted(held, read, task, sent, draft)
    if isinstance(planned, Planned):
        found.planned.append(planned)
    else:
        found.rejected.append(planned)


def accepted(
    held: Aimed,
    read: tuple[ReadLine, EstimateLine | None],
    task: UUID,
    sent: tuple[LineEntry, UUID | None],
    draft: Draft,
) -> Planned | dict[str, Any]:
    """Give what a line judged writes, and the columns it changes; or its rejection.

    ``read`` the line and the one it updates, none for one it creates; ``sent`` its entry and its
    role (``entry_of``), ``draft`` the line as its entry leaves it. Rejected on the main structure
    under a completed task, or when it leaves one (#1767).
    """
    line, current = read
    entry, role_id = sent
    fields: tuple[str, ...] = ()
    if current is not None:
        before = held.bearers[current.node_id]
        fields = changed_columns(draft, current, moved=before != task)
        concerned = (before, task) if fields else ()
    else:
        concerned = (task,)
    completed = _completed(held, concerned)
    if completed is not None:
        params = {"missing_condition": TASK_NOT_COMPLETED, "tasks": [named_task(held, completed)]}
        return rejection(line, STATE_FORBIDS_OPERATION, params)
    return Planned(line, task, entry, current, role_id, draft.label, fields)


def judge_hours(session: Session, held: Aimed, reference: Reference, found: Analysis) -> None:
    """Reject a labour line that would leave its task without an hour, on the structure written.

    A line whose role arrives in a task — created, given another role, or moved — is judged on
    the roles its task bears once the import is written: those of its lines the import leaves as
    they are, those of the lines it keeps the role and the task of, then those of the lines
    accepted before it in the order of the file. A line rejected stays as it is, its role in its
    task: the lines are judged again until no rejection follows, so that every task the import
    leaves has an hour in its week (WF-PLA-0010) — which its application, a single write of the
    tree, does not judge line by line.
    """
    arriving = [_arrives(held, each) for each in found.planned]
    employed = {
        line.resource_role_id for line in held.lines.values() if line.resource_role_id is not None
    }
    employed |= {each.role_id for each in found.planned if each.role_id is not None}
    calendars = role_calendars(session, employed)
    weeks = calendar_hours(session, calendars.values())
    refused: dict[int, dict[str, Any]] = {}
    while True:
        kept = _kept_roles(held, found, refused, arriving)
        now: dict[int, dict[str, Any]] = {}
        for rank, each in enumerate(found.planned):
            if rank in refused or not arriving[rank] or each.role_id is None:
                continue
            roles = kept.setdefault(each.task_id, set())
            if _works({*roles, each.role_id}, calendars, weeks):
                roles.add(each.role_id)
                continue
            named = [_named_role(reference, role) for role in sorted({*roles, each.role_id})]
            params = {"resource_roles": named, "tasks": [named_task(held, each.task_id)]}
            now[rank] = rejection(each.line, TASK_WITHOUT_WORKING_HOURS, params)
        if not now:
            break
        refused.update(now)
    found.rejected.extend(refused[rank] for rank in sorted(refused))
    found.planned = [each for rank, each in enumerate(found.planned) if rank not in refused]


def _arrives(held: Aimed, planned: Planned) -> bool:
    """Tell whether the role of a line accepted arrives in its task: created, changed or moved."""
    current = planned.current
    return (
        current is None
        or held.bearers[current.node_id] != planned.task_id
        or current.resource_role_id != planned.role_id
    )


def _kept_roles(
    held: Aimed, found: Analysis, refused: Mapping[int, Any], arriving: list[bool]
) -> dict[UUID, set[UUID]]:
    """Give the roles each task bears before the roles that arrive: those that stay in it.

    The lines the import leaves as they are, a line rejected among them, under their task; the
    lines accepted whose role does not arrive, under theirs; neither those removed nor those
    written.
    """
    written = {
        each.current.node_id
        for rank, each in enumerate(found.planned)
        if rank not in refused and each.current is not None
    }
    gone = written | set(found.removed)
    kept: dict[UUID, set[UUID]] = {}
    for line in held.lines.values():
        if line.node_id not in gone and line.resource_role_id is not None:
            kept.setdefault(held.bearers[line.node_id], set()).add(line.resource_role_id)
    for rank, each in enumerate(found.planned):
        if rank not in refused and not arriving[rank] and each.role_id is not None:
            kept.setdefault(each.task_id, set()).add(each.role_id)
    return kept


def ignored_provision(held: Aimed, current: EstimateLine, found: Analysis) -> bool:
    """Tell a line of the file that carries the lineage of a provision line, which it ignores.

    The line of the structure is left as it is, its designation named in the report
    (``provision_lines``, WF-INTF-0100, WF-INTF-0120, WF-RIS-0010).
    """
    if current.node_id not in held.provisions:
        return False
    found.provisions.append(current.label)
    return True


def ignored_of(found: Analysis) -> list[dict[str, Any]]:
    """Give what the report says the file carried and the import ignored (``ImportIgnored``)."""
    if not found.provisions:
        return []
    labels = list(found.provisions)
    return [{"kind": PROVISION_LINES, "count": len(labels), "labels": labels}]


def started(held: Aimed, node: UUID) -> bool:
    """Tell whether the task that bears a line of the structure is started or completed."""
    return held.tasks[held.bearers[node]].progress != NOT_STARTED


def _works(
    roles: set[UUID], calendars: Mapping[UUID, UUID], weeks: Mapping[UUID, tuple[Decimal, ...]]
) -> bool:
    """Tell whether the calendars of the roles share an hour on a day of the week."""
    days = [weeks[calendars[role]] for role in roles]
    return any(min(day) > 0 for day in zip(*days, strict=True))


def _named_role(reference: Reference, role_id: UUID) -> dict[str, str]:
    role = reference.roles_by_id[role_id]
    return {"resource_role_id": str(role_id), "code": role.code, "label": role.label}


class Lineaged(Protocol):
    """A line read, at its tab and its row, with the lineage its cell carries."""

    @property
    def sheet(self) -> str:
        """Give the tab the line is read on."""
        ...

    @property
    def row(self) -> int:
        """Give the Excel row of the line."""
        ...

    @property
    def lineage(self) -> str | None:
        """Give the lineage the cell carries, as typed."""
        ...


def alone_on_lineage[Line: Lineaged](
    lines: Sequence[Line],
) -> tuple[list[Line], list[dict[str, Any]], set[UUID]]:
    """Split the lines read: those alone on their lineage, the rejections of the others, and theirs.

    A lineage that two lines of the file carry — on a tab or on two — cannot say which of them is
    the line it names, and none is preferred (as the actual costs do, ``DUPLICATE_COST_LINE``):
    each of them is rejected, ``DUPLICATE_LINEAGE``, ``params.lines`` the tab and the row of the
    others in the order of the file (#2798). The lineages of the doubled lines are given so that
    the analysis leaves the lines of the structure that carry them as they are.

    The double is judged on the lines read (``read.lines``): a copy the reader has already rejected
    — a cell unreadable — is refused as it is and counts for no double; the analysis takes the
    lineage it carries (``taken``), so that the line of the structure is left as it is.
    """
    by_lineage: dict[UUID, list[Line]] = defaultdict(list)
    for line in lines:
        if (lineage := lineage_of(line.lineage)) is not None:
            by_lineage[lineage].append(line)
    doubled = {lineage for lineage, carried in by_lineage.items() if len(carried) > 1}
    rejected: list[dict[str, Any]] = []
    for line in lines:
        lineage = lineage_of(line.lineage)
        if lineage is not None and lineage in doubled:
            others = [
                {"sheet": other.sheet, "row": other.row}
                for other in by_lineage[lineage]
                if other is not line
            ]
            rejected.append(
                {
                    "sheet": line.sheet,
                    "row": line.row,
                    "code": DUPLICATE_LINEAGE,
                    "params": {"lines": others},
                }
            )
    alone = [line for line in lines if lineage_of(line.lineage) not in doubled]
    return alone, rejected, doubled


def lineage_of(text: str | None) -> UUID | None:
    """Read the lineage a cell carries; none for an empty cell or a text no identifier."""
    if text is None:
        return None
    try:
        return UUID(text)
    except ValueError:
        return None


def reader_rejection(rejection: reader.Rejection) -> dict[str, Any]:
    """Give a cell the reading refused as the report rejects a line."""
    return {
        "sheet": rejection.sheet,
        "row": rejection.row,
        "code": rejection.code,
        "params": dict(rejection.params),
    }


def report_of(held: Aimed, read: WorkbookRead, found: Analysis) -> Report:
    """Give the report of an analysis, as the contract reads it (``ImportReport``).

    The rejections in the order of the workbook, tab by tab and row by row; the lines added and
    updated in the order of the file, then those it removes or keeps in the order of the structure.
    """
    rows = [(line.sheet, line.row) for line in read.lines]
    rows += [(each.sheet, each.row) for each in read.rejected]
    tabs = {sheet: rank for rank, sheet in enumerate(dict.fromkeys(sheet for sheet, _ in rows))}
    rejected = sorted(found.rejected, key=lambda each: (tabs.get(each["sheet"], 0), each["row"]))
    lineages = {row.node_id: lineage for lineage, row in held.lines.items()}
    differences: list[dict[str, Any]] = []
    for each in found.planned:
        if each.current is None:
            differences.append(difference("added", None, each.label))
        elif each.fields:
            lineage = lineages[each.current.node_id]
            differences.append(difference("updated", lineage, each.label, each.fields))
    removed = set(found.removed)
    for node in found.left:
        change = "removed" if node in removed else "kept"
        differences.append(difference(change, lineages[node], held.lines[lineages[node]].label))
    rejected_rows = {(each["sheet"], each["row"]) for each in rejected}
    written = sum(1 for each in found.planned if each.current is None or each.fields)
    read_count = len(set(rows))
    unchanged = read_count - len(rejected_rows) - written - len(found.provisions)
    # Said of a filtered file alone: the reports of a whole one do not carry it (US-4950).
    filtered = {} if read.scope is None else {"filtered": True}
    return {
        "format_version": str(FORMAT_VERSION),
        **filtered,
        "read_count": read_count,
        "unchanged_count": unchanged,
        "rejected": rejected,
        "refusals": [],
        "differences": differences,
        "ignored": ignored_of(found),
        "completed_tasks": [],
        "date_mismatches": [],
        "signals": [],
        "requires_confirmation_reasons": [],
        # An estimate carries no unit constants: only a planning does (WF-PLA-0160).
        "unit_constants": None,
    }


def difference(
    change: str, lineage: UUID | None, label: str, fields: tuple[str, ...] = ()
) -> dict[str, Any]:
    """Give a difference of the file with the structure, on a line (``ImportDifference``)."""
    return {
        "change": change,
        "target": LINE,
        "lineage_id": None if lineage is None else str(lineage),
        "label": label,
        "fields": list(fields),
    }
