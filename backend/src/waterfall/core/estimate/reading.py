# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The lines as ``listNodes`` reads them, private to the module (WF-DEV-0020, WF-DEV-0050).

The facet of a line (``EstimateLineFacet``): its figures and its kept amounts, the labels of its
category, its role and its subproject resolved, the object active or deactivated (WF-REF-0150) —
those its marked revision keeps, as they were at its marking (US-1500) —, whether it uses a
deactivated one (``uses_inactive_object``, WF-REF-0010), whether it accepts a
re-estimate (``remaining_entry``, ``task_not_completed``), its remaining to commit before the review
and the reason of its last re-estimate (``previous_*``, ``remaining_reason``, EP-09), its budgeted
amount read as its re-estimated one when the project had no reference at its creation; and the
fields it computes and accepts: a labour line computes its category, and accepts its role and its
hours, another its category and its unit disbursement; a line of a completed task of the main
structure accepts none (#1767), one of a task started or completed does not name a subproject that
received actual costs (WF-PRJ-0050). A provision line — of a category of the provision kind, read on
the images of its revision (EP-08, "Ce qui reconnaît une ligne de provision") — is computed
(``is_computed``): its figures and its subproject are its risk's, it accepts its label alone, never
a re-estimate (``line_not_provision``, after ``task_not_completed``), and carries no payment delay
(WF-RIS-0010, WF-DEV-0020; #4274). The filters of the line retain lines on these values, every
bound inclusive, a line without the value retained by no bound; the sort orders them, a line without
the value after the others ascending, before them descending (WF-IHM-0060).

A reading that writes nothing — ``listNodes``, ``compareRevisions`` — reads the lines as rows, once
for their figures and their facets (``line_columns``), and filters and sorts them on rows too
(``line_rows``); a write reads them as objects of the session (``rows_of``), which it changes
(US-2220, EP-26, "La lecture d'une structure"). The views are the same on both.
"""

from dataclasses import dataclass, replace
from decimal import Decimal
from functools import cache
from typing import TYPE_CHECKING, Any, NamedTuple

from sqlalchemy import select

from waterfall.core.cost_settings.interface import CategoryLabel, category_labels
from waterfall.core.estimate.imaging import kept_labels
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import Amounts, FacetColumns, FacetRead, node_revisions
from waterfall.core.projects.interface import subproject_labels, subprojects_with_actual_costs
from waterfall.core.resource_settings.interface import read_roles
from waterfall.platform.database import among

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping, Sequence
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import BearingTask, LineSort

type Bounds[T] = tuple[T | None, T | None]

COMPLETED = "completed"
NOT_STARTED = "not_started"
TASK_NOT_COMPLETED = "task_not_completed"
LINE_NOT_PROVISION = "line_not_provision"
# The kind of the nature of cost of a provision line (WF-RIS-0010).
PROVISION = "provision"
CATEGORY = "estimate_line.cost_category_id"
# What a provision line computes, its risk writing it, and the one field it accepts (#4274).
PROVISION_COMPUTED = (
    "estimate_line.quantity",
    "estimate_line.unit_disbursement",
    "estimate_line.subproject_id",
)
PROVISION_EDITABLE = ("estimate_line.label",)
# The fields a line may accept, in the order of ``EditableField``.
EDITABLE = (
    "label",
    "cost_category_id",
    "resource_role_id",
    "quantity",
    "hours",
    "unit_disbursement",
    "payment_delay_days",
    "subproject_id",
)


@dataclass(frozen=True, slots=True)
class LineView:
    """The facet of a line as it is read (``EstimateLineFacet``), its labels resolved.

    ``remaining_missing`` the conditions a re-estimate lacks, none when it is open; the previous
    figures those of the review before, none before the first (EP-09); ``is_computed`` true for a
    provision line, whose payment delay is none (#4274).
    """

    label: str
    cost_category_id: UUID
    cost_category_label: str
    resource_role_id: UUID | None
    resource_role_label: str | None
    quantity: Decimal
    hours: Decimal | None
    unit_disbursement: Decimal | None
    payment_delay_days: int | None
    subproject_id: UUID | None
    subproject_label: str | None
    base_amount: Decimal
    budgeted_amount: Decimal
    reestimated_amount: Decimal
    consumption_year: int
    uses_inactive_object: bool
    remaining_missing: tuple[str, ...]
    is_computed: bool = False
    previous_quantity: Decimal | None = None
    previous_hours: Decimal | None = None
    previous_unit_disbursement: Decimal | None = None
    previous_reestimated_amount: Decimal | None = None
    remaining_reason: str | None = None

    @property
    def previous(self) -> tuple[Decimal | None, ...]:
        """Give the four figures of the review before, in the order of the filters."""
        return (
            self.previous_quantity,
            self.previous_hours,
            self.previous_unit_disbursement,
            self.previous_reestimated_amount,
        )


@dataclass(frozen=True, slots=True)
class LineFilters:
    """What a reading retains of the lines (``listNodes``); a filter ``None`` asks nothing.

    ``unassigned`` retains the lines under no subproject (WF-IND-0020); ``previous`` the bounds of
    the four previous figures, in their order, none when no bound is asked: a line without the
    figure is retained by no bound on it.
    """

    subproject_id: UUID | None = None
    unassigned: bool = False
    cost_type_id: UUID | None = None
    cost_category_id: UUID | None = None
    resource_role_id: UUID | None = None
    uses_inactive_object: bool | None = None
    quantity: Bounds[Decimal] = (None, None)
    hours: Bounds[Decimal] = (None, None)
    unit_disbursement: Bounds[Decimal] = (None, None)
    payment_delay_days: Bounds[Decimal] = (None, None)
    consumption_year: Bounds[Decimal] = (None, None)
    base_amount: Bounds[Decimal] = (None, None)
    budgeted_amount: Bounds[Decimal] = (None, None)
    reestimated_amount: Bounds[Decimal] = (None, None)
    previous: tuple[Bounds[Decimal], ...] = ()


class LineRow(NamedTuple):
    """A line as a reading that writes nothing reads it, the columns of its view alone."""

    node_id: UUID
    label: str
    cost_category_id: UUID
    resource_role_id: UUID | None
    quantity: Decimal
    hours: Decimal | None
    unit_disbursement: Decimal | None
    payment_delay_days: int
    subproject_id: UUID | None
    base_amount: Decimal
    budgeted_amount: Decimal | None
    reestimated_amount: Decimal
    consumption_year: int
    previous_quantity: Decimal | None
    previous_hours: Decimal | None
    previous_unit_disbursement: Decimal | None
    previous_reestimated_amount: Decimal | None
    remaining_reason: str | None


# A line as a view reads it: an object of the session for a write, a row for a reading.
type LineColumns = EstimateLine | LineRow

# The columns of a row, in the order of its fields.
_LINE_COLUMNS = (
    EstimateLine.node_id,
    EstimateLine.label,
    EstimateLine.cost_category_id,
    EstimateLine.resource_role_id,
    EstimateLine.quantity,
    EstimateLine.hours,
    EstimateLine.unit_disbursement,
    EstimateLine.payment_delay_days,
    EstimateLine.subproject_id,
    EstimateLine.base_amount,
    EstimateLine.budgeted_amount,
    EstimateLine.reestimated_amount,
    EstimateLine.consumption_year,
    EstimateLine.previous_quantity,
    EstimateLine.previous_hours,
    EstimateLine.previous_unit_disbursement,
    EstimateLine.previous_reestimated_amount,
    EstimateLine.remaining_reason,
)


class _Figures(NamedTuple):
    """What a line counts in the totals, as columns: its quantity, its hours, its amounts, its year.

    The hours are those of one unit: ``counted_hours`` gives what they count.
    """

    quantity: Decimal
    hours: Decimal | None
    base_amount: Decimal
    budgeted_amount: Decimal | None
    reestimated_amount: Decimal
    consumption_year: int


def budgeted_of(line: LineColumns | _Figures) -> Decimal:
    """Give the budgeted amount of a line as read: its re-estimated one without a reference."""
    return line.reestimated_amount if line.budgeted_amount is None else line.budgeted_amount


def counted_hours(quantity: Decimal, hours: Decimal | None) -> Decimal:
    """Give the hours a line counts in a total: its quantity times its hours (WF-DEV-0050; #7095).

    Nought for a line without hours. The line itself presents its hours, those of one unit; the
    workload counts the same product (``workloading``). ``line_tallies`` sums it in its statement.
    """
    return Decimal(0) if hours is None else quantity * hours


def _amounts(line: LineColumns | _Figures) -> Amounts:
    """Give what a line counts in the totals: ``counted_hours``, its three amounts, its year."""
    return Amounts(
        counted_hours(line.quantity, line.hours),
        line.base_amount,
        budgeted_of(line),
        line.reestimated_amount,
        line.consumption_year,
    )


def line_rows(session: Session, project_id: UUID, node_ids: Collection[UUID]) -> list[LineRow]:
    """Read the lines named as rows, for a reading that writes nothing (US-2220)."""
    if not node_ids:
        return []
    rows = session.execute(
        select(*_LINE_COLUMNS).where(
            EstimateLine.project_id == project_id, among(EstimateLine.node_id, node_ids)
        )
    )
    return [LineRow._make(row) for row in rows]


def rows_of(session: Session, project_id: UUID, node_ids: Collection[UUID]) -> list[EstimateLine]:
    """Read the facets of the lines named, as they are in the transaction."""
    if not node_ids:
        return []
    return list(
        session.scalars(
            select(EstimateLine)
            .where(EstimateLine.project_id == project_id, among(EstimateLine.node_id, node_ids))
            .execution_options(populate_existing=True)
        )
    )


def totals_of(
    session: Session, project_id: UUID, node_ids: Collection[UUID]
) -> dict[UUID, Amounts]:
    """Give what each line named counts: ``counted_hours``, its three amounts, its year.

    Read as columns, not as lines of the session: a reading of a whole structure asks them of
    every line before it reads the lines it returns, and a line made an object of the session
    costs several times its columns (#3048). The budgeted amount as ``budgeted_of`` reads it.
    """
    if not node_ids:
        return {}
    rows = session.execute(
        select(
            EstimateLine.node_id,
            EstimateLine.quantity,
            EstimateLine.hours,
            EstimateLine.base_amount,
            EstimateLine.budgeted_amount,
            EstimateLine.reestimated_amount,
            EstimateLine.consumption_year,
        ).where(EstimateLine.project_id == project_id, among(EstimateLine.node_id, node_ids))
    )
    return {row.node_id: _amounts(_Figures(*row[1:])) for row in rows}


@dataclass(frozen=True, slots=True)
class _Named:
    """The category and the role of a line as it reads them: on its revision's images, if any."""

    category: CategoryLabel | None
    role: tuple[str, bool] | None


def _named(
    session: Session,
    project_id: UUID,
    rows: Sequence[LineColumns],
    revisions: Mapping[UUID, UUID] | None = None,
) -> dict[UUID, _Named]:
    """Give, by line, its category and its role: kept by its marked revision, or of the reference.

    A marked revision is read on its images (WF-REV-0030, WF-REF-0130): the labels and the states
    of its roles and its categories at its marking; a current one, or one marked before US-1500,
    on the reference. ``revisions`` the revision of each line, if its caller knows them: read
    otherwise.
    """
    if revisions is None:
        revisions = node_revisions(session, project_id, [row.node_id for row in rows])
    kept = kept_labels(session, project_id, set(revisions.values()))
    categories = category_labels(session, {row.cost_category_id for row in rows})
    roles = {
        role.resource_role_id: (role.label, role.is_active)
        for role in read_roles(
            session,
            {row.resource_role_id for row in rows if row.resource_role_id is not None},
            may_change=False,
        )
    }
    found: dict[UUID, _Named] = {}
    for row in rows:
        revision = revisions.get(row.node_id)
        held = None if revision is None else kept.get(revision)
        category = categories.get(row.cost_category_id)
        role = None if row.resource_role_id is None else roles.get(row.resource_role_id)
        if held is not None:
            category = held.categories.get(row.cost_category_id, category)
            if row.resource_role_id is not None:
                role = held.roles.get(row.resource_role_id, role)
        found[row.node_id] = _Named(category, role)
    return found


def _views(
    session: Session,
    project_id: UUID,
    rows: Sequence[LineColumns],
    named: Mapping[UUID, _Named] | None = None,
) -> dict[UUID, tuple[LineView, bool]]:
    """Give the view of each line, and whether its subproject received actual costs.

    ``named`` the category and the role of each line, if its caller read them already.
    """
    named = _named(session, project_id, rows) if named is None else named
    subprojects = {row.subproject_id for row in rows if row.subproject_id is not None}
    labels = subproject_labels(session, project_id, subprojects)
    # One question for every subproject of the lines read, not one by subproject (#2730).
    costs = subprojects_with_actual_costs(session, subprojects)
    found: dict[UUID, tuple[LineView, bool]] = {}
    for row in rows:
        category, role = named[row.node_id].category, named[row.node_id].role
        inactive = (
            category is None
            or not (category.is_active and category.cost_type_is_active)
            or (role is not None and not role[1])
        )
        provision = category is not None and category.cost_type_kind == PROVISION
        view = LineView(
            label=row.label,
            cost_category_id=row.cost_category_id,
            cost_category_label="" if category is None else category.label,
            resource_role_id=row.resource_role_id,
            resource_role_label=None if role is None else role[0],
            quantity=row.quantity,
            hours=row.hours,
            unit_disbursement=row.unit_disbursement,
            payment_delay_days=None if provision else row.payment_delay_days,
            subproject_id=row.subproject_id,
            subproject_label=None if row.subproject_id is None else labels.get(row.subproject_id),
            base_amount=row.base_amount,
            budgeted_amount=budgeted_of(row),
            reestimated_amount=row.reestimated_amount,
            consumption_year=row.consumption_year,
            uses_inactive_object=inactive,
            remaining_missing=(),
            previous_quantity=row.previous_quantity,
            previous_hours=row.previous_hours,
            previous_unit_disbursement=row.previous_unit_disbursement,
            previous_reestimated_amount=row.previous_reestimated_amount,
            remaining_reason=row.remaining_reason,
            is_computed=provision,
        )
        found[row.node_id] = (view, row.subproject_id in costs)
    return found


def _fields(view: LineView, bearer: BearingTask, *, costs: bool) -> tuple[tuple[str, ...], ...]:
    """Give the fields a line computes and those it accepts (WF-IHM-0030, WF-IHM-0040).

    A provision line computes its figures and its subproject, which its risk writes, and accepts
    its label alone (WF-RIS-0010; #4274).
    """
    closed = bearer.is_main and bearer.progress == COMPLETED
    if view.is_computed:
        return PROVISION_COMPUTED, () if closed else PROVISION_EDITABLE
    labour = view.resource_role_id is not None
    computed = (CATEGORY,) if labour else ()
    if closed:
        return computed, ()
    subproject = not costs or bearer.progress == NOT_STARTED
    return computed, _editable(labour=labour, subproject=subproject)


@cache
def _editable(*, labour: bool, subproject: bool) -> tuple[str, ...]:
    """Give the fields a line accepts, of a labour line or not, its subproject or not.

    Four tuples, written once: a structure read whole asks them of its thousands of lines.
    """
    refused = {"cost_category_id", "unit_disbursement"} if labour else {"resource_role_id", "hours"}
    if not subproject:
        refused.add("subproject_id")
    return tuple(f"estimate_line.{name}" for name in EDITABLE if name not in refused)


class LineLabels(NamedTuple):
    """The labels of a line as the grid reads them: its category, its role, its subproject."""

    cost_category: str
    resource_role: str | None
    subproject: str | None


def line_labels(
    session: Session, project_id: UUID, rows: Sequence[LineColumns]
) -> dict[UUID, LineLabels]:
    """Give the labels of each line, read together: the category, the role and the subproject.

    As the grid reads them (``LineView``): a category or a role on the images of its marked
    revision, a subproject of the project; none for a line that bears no role nor subproject.
    """
    named = _named(session, project_id, rows)
    subprojects = {row.subproject_id for row in rows if row.subproject_id is not None}
    labels = subproject_labels(session, project_id, subprojects)
    found: dict[UUID, LineLabels] = {}
    for row in rows:
        category, role = named[row.node_id].category, named[row.node_id].role
        found[row.node_id] = LineLabels(
            "" if category is None else category.label,
            None if role is None else role[0],
            None if row.subproject_id is None else labels.get(row.subproject_id),
        )
    return found


def read_lines(
    session: Session, project_id: UUID, lines: Mapping[UUID, BearingTask]
) -> dict[UUID, FacetRead]:
    """Give the facet of each line named, read, with the fields it computes and accepts."""
    return _facets(_views(session, project_id, rows_of(session, project_id, lines)), lines)


def line_columns(session: Session, project_id: UUID, node_ids: Collection[UUID]) -> FacetColumns:
    """Read the lines named once as rows: their figures, and a reader of their facets (US-2220).

    What ``totals_of`` and ``read_lines`` give a write, for a reading that writes nothing: one
    statement for both, and no object of the session. The revision of a line is that of the task
    bearing it, which the reader is given: it is not read again.
    """
    rows = {row.node_id: row for row in line_rows(session, project_id, node_ids)}
    figures = {node_id: _amounts(row) for node_id, row in rows.items()}

    def read(lines: Mapping[UUID, BearingTask]) -> dict[UUID, FacetRead]:
        held = [rows[each] for each in lines if each in rows]
        revisions = {row.node_id: lines[row.node_id].revision_id for row in held}
        named = _named(session, project_id, held, revisions)
        return _facets(_views(session, project_id, held, named), lines)

    return FacetColumns(figures, read)


def _facets(
    views: Mapping[UUID, tuple[LineView, bool]], lines: Mapping[UUID, BearingTask]
) -> dict[UUID, FacetRead]:
    """Give the facet of each line of the views, with the fields it computes and accepts."""
    found: dict[UUID, FacetRead] = {}
    for node_id, (view, costs) in views.items():
        bearer = lines[node_id]
        # The view is written with nothing missing: copied only for a line it holds back, the
        # thousands of lines of a structure read whole are not copied for nothing (#3048).
        missing = (TASK_NOT_COMPLETED,) if bearer.progress == COMPLETED else ()
        if view.is_computed:
            missing = (*missing, LINE_NOT_PROVISION)
        whole = replace(view, remaining_missing=missing) if missing else view
        computed, editable = _fields(whole, bearer, costs=costs)
        found[node_id] = FacetRead(whole, whole.label, computed, editable)
    return found


def _within(value: Decimal | int | None, bounds: Bounds[Decimal]) -> bool:
    """Tell whether a value lies between two bounds, inclusive; none lies within a bound."""
    low, high = bounds
    if low is None and high is None:
        return True
    if value is None:
        return False
    return (low is None or low <= value) and (high is None or value <= high)


def _of_type(category: CategoryLabel | None, cost_type_id: UUID | None) -> bool:
    """Tell whether a line's category is of the nature a filter asks, if it asks one."""
    if cost_type_id is None:
        return True
    return category is not None and category.cost_type_id == cost_type_id


def _tests(asked: LineFilters) -> list[Callable[[LineView], bool]]:
    """Give the tests of a line the filters ask for, each on the line alone."""
    tests: list[Callable[[LineView], bool]] = [
        lambda line: _within(line.quantity, asked.quantity),
        lambda line: _within(line.hours, asked.hours),
        lambda line: _within(line.unit_disbursement, asked.unit_disbursement),
        lambda line: _within(line.payment_delay_days, asked.payment_delay_days),
        lambda line: _within(line.consumption_year, asked.consumption_year),
        lambda line: _within(line.base_amount, asked.base_amount),
        lambda line: _within(line.budgeted_amount, asked.budgeted_amount),
        lambda line: _within(line.reestimated_amount, asked.reestimated_amount),
        # No bound asked of the previous figures is an empty ``previous``, which retains all.
        lambda line: all(
            _within(value, bounds)
            for value, bounds in zip(line.previous, asked.previous, strict=False)
        ),
    ]
    if asked.unassigned:
        tests.append(lambda line: line.subproject_id is None)
    if asked.subproject_id is not None:
        tests.append(lambda line: line.subproject_id == asked.subproject_id)
    if asked.cost_category_id is not None:
        tests.append(lambda line: line.cost_category_id == asked.cost_category_id)
    if asked.resource_role_id is not None:
        tests.append(lambda line: line.resource_role_id == asked.resource_role_id)
    if asked.uses_inactive_object is not None:
        tests.append(lambda line: line.uses_inactive_object is asked.uses_inactive_object)
    return tests


def filter_lines(
    session: Session, project_id: UUID, node_ids: Collection[UUID], asked: object
) -> frozenset[UUID]:
    """Keep, of the lines named, those the filters of the line retain (``listNodes``)."""
    if not isinstance(asked, LineFilters):
        return frozenset(node_ids)
    rows = line_rows(session, project_id, node_ids)
    named = _named(session, project_id, rows)
    views = _views(session, project_id, rows, named)
    tests = _tests(asked)
    return frozenset(
        node_id
        for node_id, (view, _) in views.items()
        if all(test(view) for test in tests)
        and _of_type(named[node_id].category, asked.cost_type_id)
    )


def _number(value: Decimal | int | None) -> Decimal | None:
    return None if value is None else Decimal(value)


# The value of a line each column of the sort reads (``NodeColumn``): a text, or a number.
_TEXTS: dict[str, Callable[[LineView], str | None]] = {
    "label": lambda line: line.label,
    "cost_category": lambda line: line.cost_category_label,
    "resource_role": lambda line: line.resource_role_label,
    "subproject": lambda line: line.subproject_label,
}
_NUMBERS: dict[str, Callable[[LineView], Decimal | None]] = {
    "quantity": lambda line: line.quantity,
    "hours": lambda line: line.hours,
    "unit_disbursement": lambda line: line.unit_disbursement,
    "payment_delay_days": lambda line: _number(line.payment_delay_days),
    "consumption_year": lambda line: _number(line.consumption_year),
    "base_amount": lambda line: line.base_amount,
    "budgeted_amount": lambda line: line.budgeted_amount,
    "reestimated_amount": lambda line: line.reestimated_amount,
    "previous_quantity": lambda line: line.previous_quantity,
    "previous_hours": lambda line: line.previous_hours,
    "previous_unit_disbursement": lambda line: line.previous_unit_disbursement,
    "previous_reestimated_amount": lambda line: line.previous_reestimated_amount,
}


def _ordered[K, T: (str, Decimal)](
    given: list[K], value_of: Callable[[K], T | None], *, descending: bool
) -> list[K]:
    """Order by a value, equals in the order given, those without one last ascending, else first."""
    present = [(each, value) for each in given if (value := value_of(each)) is not None]
    absent = [each for each in given if value_of(each) is None]
    ordered = [each for each, _ in sorted(present, key=lambda pair: pair[1], reverse=descending)]
    return [*absent, *ordered] if descending else [*ordered, *absent]


# The columns of the sort whose value a line written bears under another name than the column's.
_WRITTEN = {
    "cost_category": "cost_category_label",
    "resource_role": "resource_role_label",
    "subproject": "subproject_label",
}


def sort_written[K](lines: Mapping[K, Mapping[str, Any]], sort: LineSort) -> list[K] | None:
    """Order lines already written, as ``sort_lines`` orders those it reads; none likewise.

    ``lines`` the facet of each as the API writes it (``EstimateLineFacet``), in the order given:
    a comparison has read and written them, and does not read them again (US-5430).
    """
    name = _WRITTEN.get(sort.column, sort.column)
    if sort.column in _TEXTS:
        return _ordered([*lines], lambda each: lines[each][name], descending=sort.descending)
    if sort.column not in _NUMBERS:
        return None
    numbers = {each: _figure(line[name]) for each, line in lines.items()}
    return _ordered([*lines], numbers.__getitem__, descending=sort.descending)


def _figure(value: str | int | None) -> Decimal | None:
    """Read a figure of a line written: a decimal and an amount as texts, a count as a number."""
    return None if value is None else Decimal(value)


def sort_lines(
    session: Session, project_id: UUID, node_ids: Collection[UUID], sort: LineSort
) -> list[UUID] | None:
    """Order the lines named by a column of the line; none for a column of the task.

    Equal values keep the order given; a line without the value comes after the others ascending,
    before them descending (WF-IHM-0060).
    """
    text, number = _TEXTS.get(sort.column), _NUMBERS.get(sort.column)
    if text is None and number is None:
        return None
    views = _views(session, project_id, line_rows(session, project_id, node_ids))
    given = [each for each in node_ids if each in views]
    if text is not None:
        return _ordered(given, lambda each: text(views[each][0]), descending=sort.descending)
    if number is None:
        return None
    return _ordered(given, lambda each: number(views[each][0]), descending=sort.descending)
