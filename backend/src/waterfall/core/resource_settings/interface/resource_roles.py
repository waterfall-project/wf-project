# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The roles of resources and their capacity.

Read, listed, created, changed, deactivated and reactivated (WF-REF-0080, 0090, 0100); the
questions the categories of cost ask (``category_has_roles``, ``roles_of_categories``), the
minimal reference (``active_role_exists``) and the planning (``role_calendars``, EP-06).

A role hangs under a node fixed at its creation, is attached to a category of labour and to a
calendar, and carries one capacity, without a date: its headcount, from which its hours a month
follow, calculated as it is read (``monthly_hours``, US-2410). Its code is
unique among the roles, deactivated ones included. It is created active, under an active node,
and reactivated only under one: its creation and its activation run under the lock of the tree,
which the cascade of a node holds too (``org_nodes``), so that no role stays active under a node
closed meanwhile.

This module does not read the cost settings, which read it (``category_has_roles``): what a role
is told of its category — whether it is one of labour, whether it is active — is given by its
caller, who asks the cost settings (``CategoryAdmission``), and so is the label a list sorts the
categories by (``LabelOf``). The views name the category by its identifier; the API names it.
Nothing is deleted, and no write is inscribed in the journal of audit (EP-05, "Ce que le cadrage
décide").
"""

from contextlib import contextmanager
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from typing import TYPE_CHECKING, Any, Literal

from sqlalchemy import (
    ColumnElement,
    SQLColumnExpression,
    func,
    insert,
    or_,
    select,
    true,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Bundle

from waterfall.core.resource_settings.interface.extensions import (
    CalendarChange,
    projects_left_idle,
    recalculate,
)
from waterfall.core.resource_settings.interface.org_nodes import lock_tree, within_node
from waterfall.core.resource_settings.interface.readiness import lock_reference
from waterfall.core.resource_settings.tables import DAYS, Calendar, OrgNode, ResourceRole
from waterfall.platform.database import contains, unique_violated
from waterfall.platform.decimals import exceeds_precision
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    STATE_FORBIDS_OPERATION,
    VALIDATION_FAILED,
    ConflictError,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Generator, Iterable, Sequence
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy import Select
    from sqlalchemy.engine import Row
    from sqlalchemy.orm import Session

    from waterfall.core.resource_settings.interface.extensions import IdleProject
    from waterfall.platform.audit import Act

ALREADY_EXISTS = "ALREADY_EXISTS"
VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
FIELD_READ_ONLY = "FIELD_READ_ONLY"
UNKNOWN_ORG_NODE = "UNKNOWN_ORG_NODE"
UNKNOWN_COST_CATEGORY = "UNKNOWN_COST_CATEGORY"
UNKNOWN_CALENDAR = "UNKNOWN_CALENDAR"
LABOUR_CATEGORY_REQUIRED = "LABOUR_CATEGORY_REQUIRED"
INACTIVE_REFERENCE_OBJECT = "INACTIVE_REFERENCE_OBJECT"
TASK_WITHOUT_WORKING_HOURS = "TASK_WITHOUT_WORKING_HOURS"
# What the reactivation of a role lacks while its node is deactivated (WF-REF-0080).
NODE_ACTIVE_CONDITION = "org_node_active"
# The least a headcount holds (WF-REF-0100).
LEAST_CAPACITY = Decimal(0)
# The decimals a headcount keeps: its columns are ``numeric(12, 2)``, ten digits before the point
# (BRC-06). A final zero counts for nothing: ``0.250`` is ``0.25``.
HEADCOUNT_DECIMALS = 2
# The hours a month of a role are its weekly hours times 52, divided by 12 (WF-REF-0100), to the
# hundredth.
WEEKS_A_YEAR = 52
MONTHS_A_YEAR = 12
HUNDREDTH = Decimal("0.01")
# The unique index of the code, named as the naming convention names it.
CODE_INDEX = "uq_resource_role_code"
# The first version of a role, as the examples of the contract have it.
FIRST_VERSION = 1

# ``monthly_hours`` stays a key of the sort, as the contract keeps it: it is no column any more, it
# is calculated (the function ``monthly_hours``).
type RoleColumn = Literal[
    "label",
    "code",
    "org_node",
    "cost_category",
    "calendar",
    "monthly_hours",
    "headcount",
    "is_active",
]
# Of a column that holds categories, the label of the category held: what the cost settings give.
type LabelOf = Callable[[SQLColumnExpression[UUID]], SQLColumnExpression[str | None]]


@dataclass(frozen=True, slots=True)
class Capacity:
    """The single capacity of a role, without a date, as it is read (WF-REF-0100).

    Its headcount is the one value written; its hours a month are calculated from it and from the
    calendar of the role (the function ``monthly_hours``).
    """

    monthly_hours: Decimal
    headcount: Decimal


@dataclass(frozen=True, slots=True)
class CategoryAdmission:
    """What a role is told of the category it is given, by the cost settings (WF-REF-0090).

    Whether the nature of the category is of labour, and whether the category is active; a
    category the reference does not have is told by none at all.
    """

    is_labour: bool
    is_active: bool


@dataclass(frozen=True, slots=True)
class RoleDraft:
    """What a role is created with: its three attachments and its capacity, its headcount.

    ``category`` is what the cost settings tell of the category given (``CategoryAdmission``).
    """

    code: str
    label: str
    org_node_id: UUID
    cost_category_id: UUID
    category: CategoryAdmission | None
    calendar_id: UUID
    headcount: Decimal


@dataclass(frozen=True, slots=True)
class RoleChange:
    """What a role is changed with; the node, sent or not, never changes (WF-REF-0090).

    ``category`` is what the cost settings tell of the category given (``CategoryAdmission``).
    """

    code: str
    label: str
    org_node_id: UUID | None
    cost_category_id: UUID
    category: CategoryAdmission | None
    calendar_id: UUID
    headcount: Decimal


@dataclass(frozen=True, slots=True)
class RoleCommand:
    """The command that changes the state of a role, and what it lacks: nothing if available."""

    command: Literal["deactivate", "reactivate"]
    missing_conditions: tuple[str, ...] = ()

    @property
    def is_available(self) -> bool:
        """Whether nothing is lacking."""
        return not self.missing_conditions


@dataclass(frozen=True, slots=True)
class RoleView:
    """A role as it is read: its node and its calendar named, its category by its identifier.

    The authors are the identifiers of accounts, or ``None`` for the platform: the API names them,
    and the category.
    """

    resource_role_id: UUID
    code: str
    label: str
    org_node_id: UUID
    org_node_label: str
    cost_category_id: UUID
    calendar_id: UUID
    calendar_label: str
    capacity: Capacity
    is_active: bool
    commands: tuple[RoleCommand, ...]
    created_at: datetime
    created_by: UUID | None
    updated_at: datetime
    updated_by: UUID | None
    lock_version: int


@dataclass(frozen=True, slots=True)
class RoleFilters:
    """What the table of the roles keeps; a filter absent keeps everything (WF-IHM-0130).

    ``org_node_id`` keeps the roles of the node and of its descendants; ``states`` the values of
    ``is_active`` kept; the bounds of the capacity are inclusive.
    """

    search: str | None = None
    code: str | None = None
    org_node_id: UUID | None = None
    cost_category_id: UUID | None = None
    calendar_id: UUID | None = None
    states: frozenset[bool] = frozenset({True})
    monthly_hours_min: Decimal | None = None
    monthly_hours_max: Decimal | None = None
    headcount_min: Decimal | None = None
    headcount_max: Decimal | None = None


@dataclass(frozen=True, slots=True)
class RoleSort:
    """The column of the sort and its direction; the label unless said otherwise (WF-IHM-0060).

    The node, the category and the calendar sort by their labels — the category by
    ``category_label``, which the cost settings give —; the deactivated roles come after the active
    in the ascending order of ``is_active``. Equals come by label, then identifier.
    """

    category_label: LabelOf
    column: RoleColumn = "label"
    descending: bool = False


@dataclass(frozen=True, slots=True)
class RoleWindow:
    """Which roles of the order are read: ``limit`` of them, after the first ``offset``."""

    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class RolePage:
    """A page of the roles the filters keep, and how many they keep."""

    roles: list[RoleView]
    total: int


def _command(*, is_active: bool, node_is_active: bool) -> RoleCommand:
    """Give the command of a role: its reactivation lacks an active node (WF-REF-0080)."""
    if is_active:
        return RoleCommand("deactivate")
    return RoleCommand("reactivate", () if node_is_active else (NODE_ACTIVE_CONDITION,))


def monthly_hours(headcount: Decimal, week: Iterable[Decimal]) -> Decimal:
    """Give the hours a month of a role, from its headcount and the hours of its calendar's days.

    Its headcount times its weekly hours — the sum of the seven days — times 52, divided by 12, to
    the hundredth, a half to the even as the hours of the workload (``docs/api/DECISIONS.md``, "La
    capacité d'un rôle"). Nothing else calculates them: the view of a role, its bounds and its sort
    read this value, and the workload and the images of a marked revision read the view. The
    division comes last and once, so that no fraction is cut short: the product is exact, its
    columns holding nineteen digits at most. Pure: the numeric examples replay it (WF-REF-0100).
    """
    hours = headcount * sum(week, Decimal(0)) * WEEKS_A_YEAR / MONTHS_A_YEAR
    return hours.quantize(HUNDREDTH, rounding=ROUND_HALF_EVEN)


def _view(
    row: Row[ResourceRole, str, bool, str, Sequence[Decimal]], *, may_change: bool
) -> RoleView:
    role, node_label, node_is_active, calendar_label, week = row
    commands = (
        (_command(is_active=role.is_active, node_is_active=node_is_active),) if may_change else ()
    )
    return RoleView(
        resource_role_id=role.id,
        code=role.code,
        label=role.label,
        org_node_id=role.org_node_id,
        org_node_label=node_label,
        cost_category_id=role.cost_category_id,
        calendar_id=role.calendar_id,
        calendar_label=calendar_label,
        capacity=Capacity(monthly_hours(role.headcount, week), role.headcount),
        is_active=role.is_active,
        commands=commands,
        created_at=role.created_at,
        created_by=role.created_by,
        updated_at=role.updated_at,
        updated_by=role.updated_by,
        lock_version=role.lock_version,
    )


def _described() -> Select[ResourceRole, str, bool, str, Sequence[Decimal]]:
    """Select a role with its node's label and state, its calendar's label and its seven days."""
    week: Bundle[Sequence[Decimal]] = Bundle("week", *(getattr(Calendar, day) for day in DAYS))
    return (
        select(ResourceRole, OrgNode.label, OrgNode.is_active, Calendar.label, week)
        .join(OrgNode, OrgNode.id == ResourceRole.org_node_id)
        .join(Calendar, Calendar.id == ResourceRole.calendar_id)
        .execution_options(populate_existing=True)
    )


def read_roles(session: Session, role_ids: Collection[UUID], *, may_change: bool) -> list[RoleView]:
    """Read the roles given, deactivated or not, by label then identifier; an unknown is left out.

    ``may_change`` gives each the command of its state, which a caller who may not change the
    resource settings is not offered.
    """
    if not role_ids:
        return []
    rows = session.execute(
        _described()
        .where(ResourceRole.id.in_(role_ids))
        .order_by(ResourceRole.label, ResourceRole.id)
    )
    return [_view(row, may_change=may_change) for row in rows]


def roles_labelled(session: Session) -> list[tuple[str, UUID]]:
    """Give each role, deactivated ones too, as its label and its identifier, by code.

    What a cell pasted into the estimate names its role by (EP-07, US-1560); two roles may bear one
    label, which the caller refuses as unknown. The labels are given as stored: the caller compares
    them in Python (``cell_reading.label_key``), as ``lower()`` of the database folds the ASCII
    alone under the collation ``"C"`` (US-3960).
    """
    rows = session.execute(select(ResourceRole.label, ResourceRole.id).order_by(ResourceRole.code))
    return [(label, role_id) for label, role_id in rows]


def read_role(session: Session, role_id: UUID, *, may_change: bool) -> RoleView:
    """Read a role, deactivated or not, or refuse (404)."""
    found = read_roles(session, [role_id], may_change=may_change)
    if not found:
        raise NotFoundError(NOT_FOUND)
    return found[0]


def _criteria(filters: RoleFilters) -> list[ColumnElement[bool]]:
    """Keep what the filters keep, but the bounds of the hours a month (``_within_hours``)."""
    criteria: list[ColumnElement[bool]] = [ResourceRole.is_active.in_(filters.states)]
    if filters.search is not None:
        criteria.append(
            or_(
                contains(ResourceRole.label, filters.search),
                contains(ResourceRole.code, filters.search),
            )
        )
    if filters.code is not None:
        criteria.append(contains(ResourceRole.code, filters.code))
    if filters.org_node_id is not None:
        criteria.append(within_node(filters.org_node_id, ResourceRole.org_node_id))
    if filters.cost_category_id is not None:
        criteria.append(ResourceRole.cost_category_id == filters.cost_category_id)
    if filters.calendar_id is not None:
        criteria.append(ResourceRole.calendar_id == filters.calendar_id)
    if filters.headcount_min is not None:
        criteria.append(ResourceRole.headcount >= filters.headcount_min)
    if filters.headcount_max is not None:
        criteria.append(ResourceRole.headcount <= filters.headcount_max)
    return criteria


def _within_hours(view: RoleView, filters: RoleFilters) -> bool:
    """Tell whether the hours a month of a role are within the bounds asked, each included."""
    low, high = filters.monthly_hours_min, filters.monthly_hours_max
    hours = view.capacity.monthly_hours
    return (low is None or hours >= low) and (high is None or hours <= high)


def list_roles(
    session: Session,
    filters: RoleFilters,
    sort: RoleSort,
    window: RoleWindow,
    *,
    may_change: bool,
) -> RolePage:
    """Read a page of the roles the filters keep, in the order of the sort, and count them all.

    The hours a month are calculated in Python alone (``monthly_hours``): their bounds, their sort
    and the page, which follows both, are made there, on every role the other filters keep — 150 at
    most (US-4730). The database keeps the order of the columns it holds, the equals by label then
    identifier; the sort by the hours, stable in both directions, keeps that order for its equals.
    """
    keys: dict[RoleColumn, SQLColumnExpression[Any]] = {
        "label": ResourceRole.label,
        "code": ResourceRole.code,
        "org_node": OrgNode.label,
        "cost_category": sort.category_label(ResourceRole.cost_category_id),
        "calendar": Calendar.label,
        "headcount": ResourceRole.headcount,
        # False sorts first: the active, then the deactivated, in the ascending order.
        "is_active": ~ResourceRole.is_active,
    }
    order: list[SQLColumnExpression[Any]] = [ResourceRole.label, ResourceRole.id]
    if sort.column != "monthly_hours":
        key = keys[sort.column]
        order.insert(0, key.desc() if sort.descending else key)
    rows = session.execute(_described().where(*_criteria(filters)).order_by(*order))
    views = [_view(row, may_change=may_change) for row in rows]
    kept = [each for each in views if _within_hours(each, filters)]
    if sort.column == "monthly_hours":
        kept.sort(key=lambda each: each.capacity.monthly_hours, reverse=sort.descending)
    return RolePage(kept[window.offset : window.offset + window.limit], len(kept))


def _too_precise(headcount: Decimal) -> bool:
    """Tell a headcount of more digits before the point, or of more decimals, than its column keeps.

    The precision shared by the decimals of the service is judged first, so that a value of twenty
    thousand decimals is not normalised; then the decimals of the value, a final zero dropped.
    """
    if exceeds_precision(headcount):
        return True
    exponent = headcount.normalize().as_tuple().exponent
    return isinstance(exponent, int) and -exponent > HEADCOUNT_DECIMALS


def _capacity_fault(headcount: Decimal) -> FieldError | None:
    """Name a headcount the column cannot keep, or under the least admitted (WF-REF-0100).

    One of more than two decimals or ten digits before the point is a ``VALIDATION_FAILED``, as
    the pattern of the contract says it: never a failure of the database (BRC-06).
    """
    if _too_precise(headcount):
        return FieldError("/capacity/headcount", VALIDATION_FAILED)
    if headcount >= LEAST_CAPACITY:
        return None
    return FieldError("/capacity/headcount", VALUE_OUT_OF_RANGE, {"minimum": str(LEAST_CAPACITY)})


def _node_fault(session: Session, node_id: UUID) -> FieldError | None:
    """Name the fault of the node a role is created under: unknown, or deactivated (422).

    Read under the lock of the tree, which every write of the nodes takes.
    """
    is_active = session.scalars(select(OrgNode.is_active).where(OrgNode.id == node_id)).first()
    if is_active is None:
        return FieldError("/org_node_id", UNKNOWN_ORG_NODE)
    return None if is_active else FieldError("/org_node_id", INACTIVE_REFERENCE_OBJECT)


def _category_fault(category: CategoryAdmission | None) -> FieldError | None:
    """Name the one fault of a category: unknown, out of labour, then deactivated (422).

    Out of labour before deactivated: its reactivation would not lift that (contract).
    """
    if category is None:
        return FieldError("/cost_category_id", UNKNOWN_COST_CATEGORY)
    if not category.is_labour:
        return FieldError("/cost_category_id", LABOUR_CATEGORY_REQUIRED)
    if not category.is_active:
        return FieldError("/cost_category_id", INACTIVE_REFERENCE_OBJECT)
    return None


def _calendar_fault(session: Session, calendar_id: UUID) -> FieldError | None:
    """Name the fault of a calendar given a role: unknown, or deactivated (422).

    Read under a share lock of the row, which the deactivation of the calendar (``FOR UPDATE``)
    waits for, then reads the active roles that work to it: a role attached meanwhile is not
    missed by the refusal (``calendar_without_active_role``, US-4100). Read without it, a
    deactivation that came just after would leave an active role on a deactivated calendar. The
    calendar is never deleted (WF-DAT-0080).
    """
    is_active = session.scalars(
        select(Calendar.is_active).where(Calendar.id == calendar_id).with_for_update(read=True)
    ).first()
    if is_active is None:
        return FieldError("/calendar_id", UNKNOWN_CALENDAR)
    return None if is_active else FieldError("/calendar_id", INACTIVE_REFERENCE_OBJECT)


def _refuse(faults: Sequence[FieldError | None]) -> None:
    """Refuse a role at every field at fault, all named at once, in the order given (422)."""
    named = tuple(fault for fault in faults if fault is not None)
    if named:
        raise UnprocessableError(VALIDATION_FAILED, fields=named)


@contextmanager
def _unique_code(session: Session, code: str) -> Generator[None]:
    """Run a write that gives a role ``code``, refused if another role holds it (409).

    The unique index decides, whatever wrote first: a write that breaks it is undone alone, in a
    savepoint, and refused naming the role that holds the code, deactivated or not.
    """
    try:
        with session.begin_nested():
            yield
    except IntegrityError as error:
        if unique_violated(error) != CODE_INDEX:
            raise
        raise _code_held(session, code) from None


def _code_held(session: Session, code: str) -> ConflictError:
    """Build the refusal of a code another role holds, naming that role if it is still there."""
    holder = session.execute(
        select(ResourceRole.id, ResourceRole.label).where(ResourceRole.code == code)
    ).first()
    params = (
        {}
        if holder is None
        else {"conflicting_object_id": str(holder.id), "conflicting_object_label": holder.label}
    )
    return ConflictError(ALREADY_EXISTS, fields=(FieldError("/code", ALREADY_EXISTS, params),))


def create_role(
    session: Session, draft: RoleDraft, act: Act, *, identifier: UUID | None = None
) -> RoleView:
    """Create an active role, under the lock of the tree, and read it back.

    Refused at each attachment unknown, deactivated, or — the category — out of labour, and at a
    negative capacity (422, one reason a field); then if another role holds its code (409).
    ``identifier`` is imposed by the loader of the witness alone: the API never passes one.
    """
    lock_tree(session)
    _refuse(
        [
            _node_fault(session, draft.org_node_id),
            _category_fault(draft.category),
            _calendar_fault(session, draft.calendar_id),
            _capacity_fault(draft.headcount),
        ]
    )
    role_id = new_id() if identifier is None else identifier
    with _unique_code(session, draft.code):
        session.execute(
            insert(ResourceRole).values(
                id=role_id,
                code=draft.code,
                label=draft.label,
                org_node_id=draft.org_node_id,
                cost_category_id=draft.cost_category_id,
                calendar_id=draft.calendar_id,
                headcount=draft.headcount,
                is_active=True,
                lock_version=FIRST_VERSION,
                created_at=act.at,
                created_by=act.author,
                updated_at=act.at,
                updated_by=act.author,
            )
        )
    return read_role(session, role_id, may_change=True)


def _lock_role(
    session: Session, role_id: UUID, lock_version: int, *, key_share: bool = False
) -> ResourceRole:
    """Lock a role, then read it under the lock, at the version read; or refuse (404, 412).

    ``key_share`` locks it ``FOR NO KEY UPDATE``, which a line that names the role leaves free
    (its foreign key takes ``FOR KEY SHARE``): what a change that then waits for the structures
    takes, so that a write of a structure that adds a line of the role, which holds the structure,
    is not waited for both ways.
    """
    role = session.scalars(
        select(ResourceRole)
        .where(ResourceRole.id == role_id)
        .with_for_update(key_share=key_share)
        .execution_options(populate_existing=True)
    ).first()
    if role is None:
        raise NotFoundError(NOT_FOUND)
    if role.lock_version != lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": role.lock_version}
        )
    return role


def _write(session: Session, role: ResourceRole, act: Act, **values: object) -> None:
    """Write a locked role, its version advanced and its author the actor's."""
    session.execute(
        update(ResourceRole)
        .where(ResourceRole.id == role.id, ResourceRole.lock_version == role.lock_version)
        .values(
            **values,
            lock_version=ResourceRole.lock_version + 1,
            updated_at=act.at,
            updated_by=act.author,
        )
    )


def idle_tasks_refused(session: Session, idle: Sequence[IdleProject]) -> UnprocessableError:
    """Refuse a change that leaves tasks without an hour: the roles concerned, then the projects.

    The roles by their identifier, their code and their label, active or deactivated, by label
    (``params.resource_roles``), none when tasks without a labour line alone lose their hours; each
    project once, by its label and its code, in the order of its label (``params.projects``,
    WF-PLA-0010, WF-ADM-0110).
    """
    role_ids = {role for project in idle for role in project.resource_role_ids}
    roles = [
        {"resource_role_id": str(role.resource_role_id), "code": role.code, "label": role.label}
        for role in read_roles(session, role_ids, may_change=False)
    ]
    named = sorted({(project.label, project.code) for project in idle}, key=_by_label)
    projects = [{"project_label": label, "project_code": code} for label, code in named]
    return UnprocessableError(
        TASK_WITHOUT_WORKING_HOURS, {"resource_roles": roles, "projects": projects}
    )


def _by_label(named: tuple[str, str | None]) -> tuple[str, str]:
    label, code = named
    return (label, code or "")


def _role_left_idle(session: Session, role_id: UUID, calendar_id: UUID) -> tuple[IdleProject, ...]:
    """Name the projects a role given a calendar would leave with a task without an hour."""
    calendar = session.scalars(
        select(Calendar).where(Calendar.id == calendar_id).execution_options(populate_existing=True)
    ).first()
    if calendar is None:
        return ()
    hours = {day: getattr(calendar, day) for day in DAYS}
    # The role does not make its calendar the default: a task without a labour line is not on it.
    return projects_left_idle(
        session, CalendarChange(calendar_id, hours, default=False, resource_role_id=role_id)
    )


def role_calendar_change_is_admissible(session: Session, role_id: UUID, calendar_id: UUID) -> bool:
    """Tell whether the role may take this calendar without a task left without an hour.

    The estimate answers, by the guard it registers (``register_idle_task_guard``, WF-PLA-0010,
    US-1500): the calendars of the roles of the labour lines of each task of a current revision
    the role works, the role on this one, must still meet on a day.
    """
    return not _role_left_idle(session, role_id, calendar_id)


def update_role(
    session: Session, role_id: UUID, change: RoleChange, lock_version: int, act: Act
) -> RoleView:
    """Change a role whose version is the one read; its node never changes (WF-REF-0090).

    Refused if unknown (404), at another version (412); at a node sent other than its own
    (``FIELD_READ_ONLY``), at a category or a calendar it is given that is unknown, out of labour
    or deactivated — those it keeps, deactivated since, are not judged —, at a negative capacity
    (422, one reason a field); at a calendar that would leave a task of a current revision without
    an hour (422 ``TASK_WITHOUT_WORKING_HOURS``, the roles and the projects named; US-1500); then
    if another role holds its code (409).

    A role given another calendar redates and prices again the structures of the current
    revisions in the transaction, once it is written (``recalculate``), as a change of the hours of
    a calendar does (WF-PLA-0010, US-3320): beyond fifteen years, refused naming the projects (422
    ``PROJECT_HORIZON_EXCEEDED``), and a line priced past its column at ``/calendar_id`` (#3401),
    nothing written. A role given another category prices them again too, at the rate of the new
    category (WF-REF-0090, #4788), a line priced past its column refused at ``/cost_category_id``
    and, as for the calendar, a horizon beyond fifteen years refused (422
    ``PROJECT_HORIZON_EXCEEDED``);
    a category without a rate changes no amount. A role that keeps both redates nothing. The
    reference is locked first, whatever changes — the effect of the write is only known under the
    lock —, then the role, then the structures, by the recalculation: the order of EP-06. The role
    is locked ``FOR NO KEY UPDATE`` (``key_share``): a write of the planning that holds a
    structure and adds a line of the role is not waited for while the change waits for that
    structure. A code changed with the calendar is written last, once the structures are held: a
    write of a unique column takes the role ``FOR UPDATE``, which such a line would wait for while
    the change waits for its structure.
    A code another role holds is refused (409) before the recalculation, as the refusals come in
    the order above; the unique index still decides a race, at that last write.
    """
    lock_reference(session)
    role = _lock_role(session, role_id, lock_version, key_share=True)
    moved = change.org_node_id is not None and change.org_node_id != role.org_node_id
    recalendared = change.calendar_id != role.calendar_id
    recategorised = change.cost_category_id != role.cost_category_id
    _refuse(
        [
            FieldError("/org_node_id", FIELD_READ_ONLY) if moved else None,
            (_category_fault(change.category) if recategorised else None),
            _calendar_fault(session, change.calendar_id) if recalendared else None,
            _capacity_fault(change.headcount),
        ]
    )
    if recalendared:
        idle = _role_left_idle(session, role_id, change.calendar_id)
        if idle:
            raise idle_tasks_refused(session, idle)
    code_changed = change.code != role.code
    if code_changed and session.scalar(
        select(ResourceRole.id).where(ResourceRole.code == change.code, ResourceRole.id != role_id)
    ):
        raise _code_held(session, change.code)
    _write(
        session,
        role,
        act,
        label=change.label,
        cost_category_id=change.cost_category_id,
        calendar_id=change.calendar_id,
        headcount=change.headcount,
    )
    if recalendared or recategorised:
        # The rate of the line follows the category (WF-REF-0090, #4788), its dates the calendar.
        carried = (("/calendar_id",) if recalendared else ()) + (
            ("/cost_category_id",) if recategorised else ()
        )
        recalculate(session, act.at, carried)
    if code_changed:
        # Last: a write of a unique column takes the role ``FOR UPDATE``, which a line naming the
        # role, holding a structure, would wait for while this change waits for that structure.
        with _unique_code(session, change.code):
            session.execute(
                update(ResourceRole).where(ResourceRole.id == role_id).values(code=change.code)
            )
    return read_role(session, role_id, may_change=True)


def set_role_activation(
    session: Session, role_id: UUID, *, is_active: bool, lock_version: int, act: Act
) -> RoleView:
    """Deactivate or reactivate a role, under the lock of the tree, at the version read.

    Refused if unknown (404), at another version (412), or — to reactivate — while its node is
    deactivated (409, ``org_node_active``, the node named), as its command says in advance; its
    category and its calendar may stay deactivated. A role already in the state asked for is
    answered as it is, nothing written.
    """
    if not is_active:
        lock_reference(session)
    lock_tree(session)
    role = _lock_role(session, role_id, lock_version)
    if role.is_active != is_active:
        node = session.get_one(OrgNode, role.org_node_id, populate_existing=True)
        command = _command(is_active=False, node_is_active=node.is_active)
        if is_active and not command.is_available:
            raise ConflictError(
                STATE_FORBIDS_OPERATION,
                {
                    "missing_condition": command.missing_conditions[0],
                    "conflicting_object_id": str(node.id),
                },
            )
        _write(session, role, act, is_active=is_active)
    return read_role(session, role_id, may_change=True)


def roles_present(session: Session, role_ids: Collection[UUID]) -> frozenset[UUID]:
    """Keep, of these identifiers, those a role bears: what the loader of the witness asks."""
    found = session.scalars(select(ResourceRole.id).where(ResourceRole.id.in_(role_ids)))
    return frozenset(found)


def active_role_exists(session: Session) -> bool:
    """Tell whether an active role of resources exists: a question of the minimal reference."""
    active = select(ResourceRole.id).where(ResourceRole.is_active).exists()
    return bool(session.scalar(select(active)))


def role_calendars(session: Session, role_ids: Collection[UUID]) -> dict[UUID, UUID]:
    """Give the calendar of each role given, deactivated or not: what a task's hours follow (EP-06).

    An identifier no role bears is left out.
    """
    if not role_ids:
        return {}
    rows = session.execute(
        select(ResourceRole.id, ResourceRole.calendar_id).where(ResourceRole.id.in_(role_ids))
    )
    return dict(rows.all())


def role_categories(session: Session, role_ids: Collection[UUID]) -> dict[UUID, UUID]:
    """Give the category of each role given, deactivated or not: what a labour line follows.

    The category of a labour line is its role's (WF-REF-0090, #4788). An identifier no role bears
    is left out.
    """
    if not role_ids:
        return {}
    rows = session.execute(
        select(ResourceRole.id, ResourceRole.cost_category_id).where(ResourceRole.id.in_(role_ids))
    )
    return dict(rows.all())


@dataclass(frozen=True, slots=True)
class RolesStamp:
    """The roles, then the calendars: their number, the sum of their counters, the last write."""

    count: int
    versions: int
    updated_at: datetime | None
    calendar_count: int
    calendar_versions: int
    calendar_updated_at: datetime | None


def roles_stamp(session: Session) -> RolesStamp:
    """Give the stamp of every role and every calendar, deactivated ones too (EP-11, #4158).

    What a key of a cache reads when what it keeps spreads hours over the roles: the workload of
    the portfolio spreads each line over the hours of the calendar of its role (``role_weeks``),
    so a calendar changed — its hours, which ``update_calendar`` writes without touching a role —
    moves the stamp as a role changed does (WF-DAT-0130-A). Each write of a role (``_write``, its
    creation, the deactivation of its node) and of a calendar (``_write``, ``_retire_default``, its
    creation) advances its counter and its instant; none is deleted. The node of a role is in its
    row, but the contribution of the portfolio does not read it: the views group the roles by their
    current node when they read them. One statement.
    """
    roles = select(
        func.count().label("roles"),
        func.coalesce(func.sum(ResourceRole.lock_version), 0).label("role_versions"),
        func.max(ResourceRole.updated_at).label("role_written"),
    ).subquery()
    calendars = select(
        func.count().label("calendars"),
        func.coalesce(func.sum(Calendar.lock_version), 0).label("calendar_versions"),
        func.max(Calendar.updated_at).label("calendar_written"),
    ).subquery()
    # One row each: joined on nothing, they give one row of six columns.
    row = session.execute(select(roles, calendars).join_from(roles, calendars, true())).one()
    return RolesStamp(row[0], int(row[1]), row[2], row[3], int(row[4]), row[5])


@dataclass(frozen=True, slots=True)
class RoleOfCategory:
    """A role attached to a category, as a refusal names it: active or not (WF-IHM-0090)."""

    resource_role_id: UUID
    code: str
    label: str


def category_has_roles(
    session: Session, category_ids: Collection[UUID], *, active_only: bool = False
) -> frozenset[UUID]:
    """Give, of the categories given, those a role of resources is attached to, deactivated or not.

    What binds a category to labour, and its nature with it (WF-REF-0030, WF-REF-0040). A role
    created or moved to a category meanwhile shares the lock of the natures, which a change of the
    category or of its nature takes first, and waits for (``category_labels``). ``active_only``
    keeps the categories an active role is attached to: what binds the deactivation of a category,
    which a deactivated role does not (WF-REF-0010, US-4100).
    """
    if not category_ids:
        return frozenset()
    attached = select(ResourceRole.cost_category_id).where(
        ResourceRole.cost_category_id.in_(category_ids)
    )
    if active_only:
        attached = attached.where(ResourceRole.is_active)
    return frozenset(session.scalars(attached.distinct()))


def roles_of_categories(
    session: Session, category_ids: Collection[UUID], *, active_only: bool = False
) -> list[RoleOfCategory]:
    """Give the roles attached to the categories given, deactivated ones too, in the order of code.

    The roles a refusal to change the kind of a nature or of a category names (WF-REF-0030,
    WF-REF-0040). ``active_only`` leaves the deactivated ones out: those a refused deactivation
    names (WF-REF-0010, US-4100).
    """
    if not category_ids:
        return []
    roles = select(ResourceRole.id, ResourceRole.code, ResourceRole.label).where(
        ResourceRole.cost_category_id.in_(category_ids)
    )
    if active_only:
        roles = roles.where(ResourceRole.is_active)
    rows = session.execute(roles.order_by(ResourceRole.code, ResourceRole.id))
    return [RoleOfCategory(role_id, code, label) for role_id, code, label in rows]


def roles_of_calendar(session: Session, calendar_id: UUID) -> list[RoleOfCategory]:
    """Give the active roles that work to a calendar, in the order of code.

    Those a refused deactivation of the calendar names (WF-REF-0010, US-4100).
    """
    rows = session.execute(
        select(ResourceRole.id, ResourceRole.code, ResourceRole.label)
        .where(ResourceRole.calendar_id == calendar_id, ResourceRole.is_active)
        .order_by(ResourceRole.code, ResourceRole.id)
    )
    return [RoleOfCategory(role_id, code, label) for role_id, code, label in rows]


def named_roles(roles: Sequence[RoleOfCategory]) -> list[dict[str, str]]:
    """Name the roles of a refusal as its ``params.resource_roles`` give them (WF-IHM-0090)."""
    return [
        {"resource_role_id": str(role.resource_role_id), "code": role.code, "label": role.label}
        for role in roles
    ]
