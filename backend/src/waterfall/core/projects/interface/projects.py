# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The project: read, listed, created, changed; its commands; what the journal names it by.

Created with its creator as project manager, its default work package and order item, the
transition to ``created`` and the partitions of its revised tables, in one transaction, once the
minimal reference holds (WF-CYC-0120, WF-PRJ-0010, WF-PRJ-0080, WF-DAT-0050); locked for any
transition, any creation of a revision, any designation, exit or write of the contributors (EP-04,
"Modules"); its code and its label of the day for the journal (#927); whether a background task
that writes in its current revision is queued or running, a condition of the commands that would
write in it or freeze it.

Declared by US-0910/L1; US-0920/L1 fills the project, its list, its commands and its names for
the journal, US-0960 what the revisions read of it and its current revision, which the module of
the revisions names (``set_current_revision``), US-0970 the background task. ``load_project``
writes with the identifier and the instant the witness imposes, by the very rules of the creation
(#1402).
"""

from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ColumnElement,
    SQLColumnExpression,
    case,
    false,
    func,
    or_,
    select,
)
from sqlalchemy.exc import IntegrityError

from waterfall.core.cost_settings.interface import (
    activities_named,
    activity_fault,
    missing_prerequisites,
    provision_category_active,
    read_actual_cost_mapping,
    share_natures,
)
from waterfall.core.projects.commands import (
    BEFORE_IN_PROGRESS,
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_BEFORE_IN_PROGRESS,
    PROJECT_MANAGER,
    PROJECT_NOT_TERMINAL,
    TERMINAL,
    Running,
    commands_of,
    state_conditions,
)
from waterfall.core.projects.interface.contributors import require_project_manager, rescued_projects
from waterfall.core.projects.interface.estimate_facts import (
    ActivityShift,
    hold_estimate,
    keep_estimate_rates,
    reinflate_estimate,
    seize_estimate,
)
from waterfall.core.projects.interface.lifecycle import advance, no_background_task_running
from waterfall.core.projects.interface.partition_reserve import take_partitions
from waterfall.core.projects.interface.skeleton import opening_main_with_tasks
from waterfall.core.projects.interface.work_breakdown import BORN_LOCK_VERSION, follow_project_label
from waterfall.core.projects.tables import (
    STATES,
    Contributor,
    OrderItem,
    Project,
    ProjectStateTransition,
    Subproject,
    WorkPackage,
    ratio_between_zero_and_one,
)
from waterfall.core.resource_settings.interface import share_reference
from waterfall.core.users.interface import inscribed_actor
from waterfall.platform.audit import AuditObject, AuditProject, Inscription, record
from waterfall.platform.database import contains, unique_violated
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
from waterfall.platform.permissions import ALL_PROJECTS_READ, PROJECT_CONSULTATIONS
from waterfall.platform.tasks import projects_with_task_pending

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Generator, Iterable, Mapping
    from datetime import date, datetime

    from sqlalchemy import Select
    from sqlalchemy.orm import Session

    from waterfall.core.cost_settings.interface import ActivityNamed
    from waterfall.platform.audit import Act

# The six states of the cycle of life, as the contract says them (``ProjectState``).
type ProjectState = Literal["created", "pricing", "in_progress", "completed", "lost", "abandoned"]

VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
ALREADY_EXISTS = "ALREADY_EXISTS"
SUBPROJECT_CODE_INVALID = "SUBPROJECT_CODE_INVALID"
REFERENCE_INCOMPLETE = "REFERENCE_INCOMPLETE"
# Who may import the actual costs of a project: its mapping is read for the command (WF-REF-0190).
ACTUAL_COSTS_WRITE = "actual_costs.write"
RISKS_WRITE = "risks.write"
# The unique index of the code of a project (migration of the tables of the projects).
CODE_INDEX = "uq_project_code"
RATIOS = ("win_probability", "inflation_rate")
# Where the contract names the activity of a project created (``ProjectCreate.activity_id``).
ACTIVITY_POINTER = "/activity_id"
# The decimals the columns of the rates keep (``Numeric(5, 4)``): a value that has more would be
# rounded by the base, which WF-DAT-0100 forbids, so it is refused.
RATIO_DECIMALS = 4
# The columns a change may write: the attributes the creator or a manager enters, and no other
# (neither the state nor the counter, which only the module itself moves).
MODIFIABLE = (
    "label",
    "description",
    "client",
    "code",
    "inflation_rate",
    "win_probability",
    "order_received_on",
    "activity_id",
)

# The states a list keeps unless it names some: the projects in progress alone.
DEFAULT_STATES: frozenset[str] = frozenset({"in_progress"})

type ProjectColumn = Literal["label", "code", "state", "updated_at"]


@dataclass(frozen=True, slots=True)
class Viewer:
    """Who reads a project: an account and the permissions it holds (WF-ADM-0110).

    The module of the permissions gives them to the API, which hands them over; the commands a
    project lists and the projects a list keeps depend on them. ``opens`` is the one rule of who
    opens a project, which the list, the evaluation of an action on a project and the portfolio
    (``can_open``) read alike (US-3520, #4131).
    """

    user_id: UUID
    permissions: Collection[str]

    @property
    def sees_all(self) -> bool:
        """Whether every project that exists is open to the reader (``all_projects_read``)."""
        return ALL_PROJECTS_READ in self.permissions

    @property
    def consults(self) -> bool:
        """Whether the reader holds one at least of the permissions to consult a function of one."""
        return any(permission in self.permissions for permission in PROJECT_CONSULTATIONS)

    def opens(self, *, contributor: bool) -> bool:
        """Whether a project is open to the reader, given whether the reader contributes to it.

        One of the nine permissions to consult a function of a project (FBS-4.1 to FBS-4.9), and
        its contributor or ``all_projects_read`` besides (WF-ADM-0110): without any of the nine,
        no project is open, even to its contributor; with them, the reader of them all opens
        every one. Each function still asks for its own permission.
        """
        return self.consults and (contributor or self.sees_all)


# Who reads for a computation that is no one's: no account, no permission. The reader of the
# commands of a project, of a revision or of a risk the computation does not return (#4295).
NOBODY = Viewer(UUID(int=0), frozenset())


@dataclass(frozen=True, slots=True)
class CommandAvailability:
    """A command of a project and what it lacks: nothing if available."""

    command: str
    missing_conditions: tuple[str, ...] = ()

    @property
    def is_available(self) -> bool:
        """Whether nothing is lacking."""
        return not self.missing_conditions


@dataclass(frozen=True, slots=True)
class ProjectFilters:
    """What the list keeps; a filter absent keeps everything of what the caller may open.

    ``states`` absent are the default ones. ``since`` is included, ``until`` excluded.
    """

    search: str | None = None
    states: frozenset[str] | None = None
    contributor_only: bool = False
    since: datetime | None = None
    until: datetime | None = None


@dataclass(frozen=True, slots=True)
class ProjectSort:
    """The column of the sort and its direction; no column, the projects changed last first."""

    key: ProjectColumn | None = None
    descending: bool = False


@dataclass(frozen=True, slots=True)
class ProjectPage:
    """Which projects of the order are read: ``limit`` of them, after the first ``offset``."""

    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class ProjectView:
    """A project as it is read: its attributes, its commands for the reader, its audit columns.

    The authors are the identifiers of accounts, or ``None`` for the platform: the API names them.
    """

    project_id: UUID
    label: str
    description: str | None
    client: str | None
    code: str | None
    state: str
    inflation_rate: Decimal
    win_probability: Decimal
    order_received_on: date | None
    reference_revision_id: UUID | None
    current_revision_id: UUID | None
    commands: tuple[CommandAvailability, ...]
    # Its activity, deactivated included, ``None`` without one (WF-PRJ-0100, WF-REF-0200).
    activity: ActivityNamed | None
    created_at: datetime
    created_by: UUID | None
    updated_at: datetime
    updated_by: UUID | None
    lock_version: int


@dataclass(frozen=True, slots=True)
class ProjectFacts:
    """What the revisions read of a project: its state, its current revision, its rates.

    The rates are those a current revision follows until its marking (``Revision.inflation_rate``,
    ``Revision.win_probability``), and so is its activity, whose hourly rates price its labour
    lines, the default ones without one (WF-PRJ-0100, WF-REF-0210).

    No field has a default: a fact left out would read as « no activity » without a word.
    """

    state: str
    current_revision_id: UUID | None
    inflation_rate: Decimal
    win_probability: Decimal
    reference_revision_id: UUID | None
    activity_id: UUID | None


def _facts(project: Project) -> ProjectFacts:
    return ProjectFacts(
        project.state,
        project.current_revision_id,
        project.inflation_rate,
        project.win_probability,
        project.reference_revision_id,
        project.activity_id,
    )


@dataclass(frozen=True, slots=True)
class ProjectDraft:
    """What a project is created with: a label, and what the creator knows already."""

    label: str
    description: str | None = None
    client: str | None = None
    code: str | None = None
    activity_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class ProjectLoad:
    """A project of the witness: the identifier it imposes, and its draft."""

    project_id: UUID
    draft: ProjectDraft


@dataclass(frozen=True, slots=True)
class ProjectChange:
    """The columns a change carries by name, at the version read; a column absent keeps its value.

    ``client``, ``description``, ``code`` and ``order_received_on`` carried as ``None`` are
    emptied, ``activity_id`` withdrawn; the others are never null. A name outside ``MODIFIABLE``
    is a programming error (``ValueError``): a change cannot write the state, the counter or a
    column that does not exist.
    """

    values: Mapping[str, object]
    lock_version: int

    def __post_init__(self) -> None:
        """Refuse a column no change may write."""
        unknown = sorted(set(self.values) - set(MODIFIABLE))
        if unknown:
            message = f"a change cannot write {', '.join(unknown)}"
            raise ValueError(message)


@dataclass(frozen=True, slots=True)
class ProjectList:
    """A page of the list, the number of projects kept, and the states it kept."""

    projects: list[ProjectView]
    total: int
    states: tuple[str, ...]


def retained_states(filters: ProjectFilters) -> tuple[str, ...]:
    """Name the states a list keeps, in the order of the cycle of life."""
    kept = DEFAULT_STATES if filters.states is None else filters.states
    return tuple(state for state in STATES if state in kept)


def _criteria(viewer: Viewer, filters: ProjectFilters) -> list[ColumnElement[bool]]:
    criteria: list[ColumnElement[bool]] = [Project.state.in_(retained_states(filters))]
    # The projects the caller opens (``Viewer.opens``): none to whom opens none, even its own; every
    # one to whom opens those it does not contribute to; its own to any other.
    if not viewer.opens(contributor=True):
        criteria.append(false())
    elif filters.contributor_only or not viewer.opens(contributor=False):
        criteria.append(
            Project.id.in_(
                select(Contributor.project_id).where(Contributor.user_account_id == viewer.user_id)
            )
        )
    if filters.search is not None:
        criteria.append(
            or_(contains(Project.label, filters.search), contains(Project.code, filters.search))
        )
    if filters.since is not None:
        criteria.append(Project.updated_at >= filters.since)
    if filters.until is not None:
        criteria.append(Project.updated_at < filters.until)
    return criteria


def _key(column: ProjectColumn) -> SQLColumnExpression[object]:
    if column == "state":
        return case({state: rank for rank, state in enumerate(STATES)}, value=Project.state)
    return getattr(Project, column)


def _find_projects(
    session: Session, viewer: Viewer, filters: ProjectFilters, sort: ProjectSort, page: ProjectPage
) -> tuple[list[Project], int]:
    """Read a page of the projects the caller may open and the filters keep, and count them all.

    A page beyond the last one is empty, and counts the same.
    """
    criteria = _criteria(viewer, filters)
    total = session.scalars(select(func.count()).select_from(Project).where(*criteria)).one()
    order: list[SQLColumnExpression[object]] = []
    if sort.key is not None:
        key = _key(sort.key)
        order.append(key.desc() if sort.descending else key)
    order += [Project.updated_at.desc(), Project.id]
    rows = session.scalars(
        select(Project).where(*criteria).order_by(*order).limit(page.limit).offset(page.offset)
    ).all()
    return list(rows), total


def _kinds(session: Session, user_id: UUID, project_ids: Collection[UUID]) -> dict[UUID, str]:
    """Read the kind of the account on each of the projects it contributes to."""
    rows = session.execute(
        select(Contributor.project_id, Contributor.kind).where(
            Contributor.user_account_id == user_id, Contributor.project_id.in_(project_ids)
        )
    )
    return {row[0]: row[1] for row in rows}


def _views(session: Session, projects: Iterable[Project], viewer: Viewer) -> list[ProjectView]:
    rows = list(projects)
    kinds = _kinds(session, viewer.user_id, [row.id for row in rows])
    busy = projects_with_task_pending(session, [row.id for row in rows])
    # The projects the reader rescues, no contributor of them (WF-PRJ-0060); a terminal one is not
    # rescued, as the write refuses it: ``commands_of`` leaves the rescue unread there.
    rescued = rescued_projects(session, viewer, [row.id for row in rows], kinds)
    # Only a project without a current revision judges the skeleton, and the declaration of a risk,
    # on the revision it would open.
    asking = (
        [row.id for row in rows if row.current_revision_id is None and row.state not in TERMINAL]
        if "planning.write" in viewer.permissions or RISKS_WRITE in viewer.permissions
        else []
    )
    opening_main: frozenset[UUID] = (
        opening_main_with_tasks(session, asking) if asking else frozenset()
    )
    # The mapping of the installation is read once, for who may import the actual costs of a
    # project that lists its commands (WF-REF-0190).
    mapping_complete = (
        read_actual_cost_mapping(session).is_complete
        if ACTUAL_COSTS_WRITE in viewer.permissions
        and any(row.state not in TERMINAL for row in rows)
        else True
    )
    # The activities the projects carry, named in one read (WF-PRJ-0100).
    activities = activities_named(
        session, {row.activity_id for row in rows if row.activity_id is not None}
    )
    # The category of provision the declaration of a risk asks, read once (WF-RIS-0010).
    provision_active = (
        provision_category_active(session)
        if RISKS_WRITE in viewer.permissions and any(row.state not in TERMINAL for row in rows)
        else True
    )
    return [
        ProjectView(
            project_id=row.id,
            label=row.label,
            description=row.description,
            client=row.client,
            code=row.code,
            state=row.state,
            inflation_rate=row.inflation_rate,
            win_probability=row.win_probability,
            order_received_on=row.order_received_on,
            reference_revision_id=row.reference_revision_id,
            current_revision_id=row.current_revision_id,
            activity=None if row.activity_id is None else activities.get(row.activity_id),
            commands=tuple(
                CommandAvailability(command, missing)
                for command, missing in commands_of(
                    viewer.permissions,
                    kinds.get(row.id),
                    row.state,
                    row.current_revision_id,
                    running=Running(
                        no_task_running=row.id not in busy,
                        opening_has_main_task=row.id in opening_main,
                        mapping_complete=mapping_complete,
                        provision_category_active=provision_active,
                        rescue=row.id in rescued,
                    ),
                )
            ),
            created_at=row.created_at,
            created_by=row.created_by,
            updated_at=row.updated_at,
            updated_by=row.updated_by,
            lock_version=row.lock_version,
        )
        for row in rows
    ]


def _locked(session: Session, project_id: UUID) -> Project:
    """Lock the row of a project, then read it under the lock; or refuse (404)."""
    project = session.scalars(
        select(Project)
        .where(Project.id == project_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if project is None:
        raise NotFoundError(NOT_FOUND)
    return project


def read_project(session: Session, project_id: UUID, viewer: Viewer) -> ProjectView:
    """Read a project and the commands it lists to the reader (``getProject``); or refuse (404)."""
    project = session.get(Project, project_id)
    if project is None:
        raise NotFoundError(NOT_FOUND)
    return _views(session, [project], viewer)[0]


def list_projects(
    session: Session, viewer: Viewer, filters: ProjectFilters, sort: ProjectSort, page: ProjectPage
) -> ProjectList:
    """List the projects the reader may open, filtered, sorted, by pages (``listProjects``)."""
    rows, total = _find_projects(session, viewer, filters, sort, page)
    return ProjectList(_views(session, rows, viewer), total, retained_states(filters))


def lock_project(session: Session, project_id: UUID) -> ProjectFacts:
    """Lock the row of a project for the transaction, then read it under the lock; or 404.

    ``FOR UPDATE``: the creation of a revision decides on the state and the current revision read
    here (EP-04, "Modules").
    """
    return _facts(_locked(session, project_id))


def project_facts(session: Session, project_id: UUID) -> ProjectFacts:
    """Read what the revisions read of a project, without a lock; or refuse (404)."""
    project = session.get(Project, project_id)
    if project is None:
        raise NotFoundError(NOT_FOUND)
    return _facts(project)


def ratio_bound(column: str) -> CheckConstraint:
    """Give the check that bounds a ratio of a project, from 0 to 1, as its table does.

    What a revision keeps of its project — the rate of inflation, the probability of winning — is
    bounded by this one rule, written once with the project (US-4470/L2, #6516).
    """
    return ratio_between_zero_and_one(column)


def rate_followers(written: UUID | None, rated: Collection[UUID]) -> Select[UUID] | None:
    """Give the query of the projects priced at a rate of the reference just written or removed.

    ``written`` is the activity whose own rate it is, ``None`` for the default rate; ``rated`` the
    activities that bear an own rate for its category and its year. An own rate prices the projects
    of its activity alone; the default rate, the projects without an activity and those whose
    activity bears no own rate for the category and the year (WF-REF-0210) — every project when no
    activity bears one, ``None`` then: there is nothing to keep out.

    The rule of the rate that prices a project is written twice, here for the projects it reaches
    and in ``cost_settings.interface.hourly_rates.resolved_rates`` for the rate a project reads: the
    layers forbid one module to hold both, so that they change together.

    The activity of a project is read here without its lock: a rate is written under the lock of
    the natures of cost, which a change of the activity shares before anything else
    (``update_project``, #6095), so that the activity read is never one a change is replacing.
    """
    if written is not None:
        return select(Project.id).where(Project.activity_id == written)
    if not rated:
        return None
    return select(Project.id).where(
        or_(Project.activity_id.is_(None), Project.activity_id.not_in(rated))
    )


def set_current_revision(
    session: Session, project_id: UUID, revision_id: UUID | None, act: Act
) -> None:
    """Name the current revision of a project, ``None`` for none (WF-REV-0010); or 404.

    The project is locked first, if its caller has not done so: the abandonment of a revision
    and its marking hold the lock of the revision, then this one. The row of the project is
    written, its counter and its audit with it, so that a screen that read it reads it again.
    """
    project = _locked(session, project_id)
    if project.current_revision_id == revision_id:
        return
    project.current_revision_id = revision_id
    project.updated_at = act.at
    project.updated_by = act.author
    project.lock_version += 1


def project_commands(
    session: Session, project_id: UUID, viewer: Viewer
) -> tuple[CommandAvailability, ...]:
    """Give the commands of a project to its reader and the conditions each lacks (WF-IHM-0090)."""
    return read_project(session, project_id, viewer).commands


def project_label(session: Session, project_id: UUID) -> str | None:
    """Give the label of the day of a project, ``None`` if there is none (#927)."""
    return session.scalar(select(Project.label).where(Project.id == project_id))


def project_code(session: Session, project_id: UUID) -> str | None:
    """Give the code of the day of a project, ``None`` if it has none (#927)."""
    return session.scalar(select(Project.code).where(Project.id == project_id))


def projects_named(
    session: Session, project_ids: Collection[UUID]
) -> dict[UUID, tuple[str | None, str]]:
    """Give the code and the label of the day of each of these projects that exists, in one read.

    The code is ``None`` for a project that has none; an identifier of no project is absent from
    the result (#927, #2165).
    """
    if not project_ids:
        return {}
    rows = session.execute(
        select(Project.id, Project.code, Project.label).where(Project.id.in_(project_ids))
    )
    return {project_id: (code, label) for project_id, code, label in rows}


def projects_present(session: Session, project_ids: Collection[UUID]) -> frozenset[UUID]:
    """Keep, of the identifiers given, those of the projects that exist: the witness's question."""
    if not project_ids:
        return frozenset()
    return frozenset(session.scalars(select(Project.id).where(Project.id.in_(project_ids))))


def first_project(session: Session) -> UUID | None:
    """Give a project of the installation, the first by identifier; none, ``None`` (#2556).

    The witness's question too: its calendars are loaded before any project, which the default
    one would judge and redate.
    """
    return session.scalars(select(Project.id).order_by(Project.id).limit(1)).first()


def _code_taken(session: Session, code: str, own: UUID) -> ConflictError:
    """Refuse a code another project bears, naming that project (409, WF-PRJ-0010)."""
    holder = session.execute(
        select(Project.id, Project.label).where(Project.code == code, Project.id != own)
    ).first()
    params: dict[str, str] = {}
    if holder is not None:
        params = {"conflicting_object_id": str(holder[0]), "conflicting_object_label": holder[1]}
    return ConflictError(ALREADY_EXISTS, fields=(FieldError("/code", ALREADY_EXISTS, params),))


@contextmanager
def _unique_code(session: Session, project_id: UUID, code: str | None) -> Generator[None]:
    """Run a write that gives a project its code, refused if another project bears it (409).

    The unique index decides, whichever wrote first: a write that breaks it is undone alone, in a
    savepoint, and refused with the project that holds the code — by then committed, since the
    index made the write wait for it.
    """
    try:
        with session.begin_nested():
            yield
            session.flush()
    except IntegrityError as error:
        if unique_violated(error) != CODE_INDEX or code is None:
            raise
        raise _code_taken(session, code, project_id) from None


def _inscribe_creation(session: Session, project: Project, act: Act) -> None:
    """Inscribe the creation in the journal, the project named by its label and its code, if any."""
    audited = AuditObject("project", project.id, project.label)
    # A project without code is named all the same, its code null (#2166).
    named = AuditProject(project.id, project.code, project.label)
    actor = inscribed_actor(session, act.author)
    record(session, Inscription("project_create", actor, audited, act.at, project=named))


def _create(
    session: Session,
    draft: ProjectDraft,
    act: Act,
    partitioned_id: UUID | None,
    when_taken: Callable[[], None] | None = None,
) -> Project:
    """Create a project and what is born with it, once the minimal reference holds.

    The lock of the reference is shared before the four questions are asked, and held until the
    commit: a write that could empty the reference waits for the project, or is waited for (#2154).
    A project the service creates takes a set of partitions of the reserve, with no DDL, and its
    identifier; ``when_taken`` is called once it is written, which asks the worker for another
    (#4801). With the reserve empty, the partitions are created right after, before any write of
    the transaction: their function waits for no lock while it holds one, and the transaction holds
    none yet that a writer or another creation waits for (#2603, #2667) — but it waits for a
    marking that runs, or gives up. A project ``partitioned_id`` has the identifier given: the
    witness has created its partitions at the start of its transaction, before its first write
    (``load_project``). That is a precondition of the caller, not checked here: without them the
    first insertion of the project fails on its partitioned tables, with no cause named.
    """
    share_reference(session)
    taken: UUID | None = None
    if partitioned_id is not None:
        identifier = partitioned_id
    else:
        taken = take_partitions(session)
        if taken is not None:
            identifier = taken
        else:
            identifier = new_id()
            session.execute(select(func.create_project_partitions(identifier)))
    missing = missing_prerequisites(session)
    if missing:
        raise ConflictError(REFERENCE_INCOMPLETE, {"missing_prerequisites": list(missing)})
    if draft.activity_id is not None:
        fault = activity_fault(session, draft.activity_id, ACTIVITY_POINTER)
        if fault is not None:
            raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))
    stamp = {
        "created_at": act.at,
        "created_by": act.author,
        "updated_at": act.at,
        "updated_by": act.author,
    }
    project = Project(
        id=identifier,
        label=draft.label,
        description=draft.description,
        client=draft.client,
        code=draft.code,
        state="created",
        lock_version=BORN_LOCK_VERSION,
        work_breakdown_lock_version=BORN_LOCK_VERSION,
        inflation_rate=Decimal(0),
        win_probability=Decimal(0),
        activity_id=draft.activity_id,
        **stamp,
    )
    with _unique_code(session, identifier, draft.code):
        session.add(project)
    package = WorkPackage(
        id=new_id(), project_id=project.id, label=draft.label, position=0, **stamp
    )
    session.add_all(
        [
            ProjectStateTransition(
                id=new_id(),
                project_id=project.id,
                from_state=None,
                to_state="created",
                occurred_at=act.at,
                actor_user_id=act.author,
            ),
            package,
        ]
    )
    if act.author is not None:
        session.add(
            Contributor(
                project_id=project.id,
                user_account_id=act.author,
                kind=PROJECT_MANAGER,
                **stamp,
            )
        )
    session.flush()
    session.add(
        OrderItem(
            id=new_id(),
            project_id=project.id,
            work_package_id=package.id,
            label=draft.label,
            position=0,
            **stamp,
        )
    )
    session.flush()
    _inscribe_creation(session, project, act)
    if taken is not None and when_taken is not None:
        when_taken()
    return project


def create_project(
    session: Session,
    draft: ProjectDraft,
    act: Act,
    viewer: Viewer,
    *,
    when_taken: Callable[[], None] | None = None,
) -> ProjectView:
    """Create a project, and what is born with it (``createProject``).

    Refused while the minimal reference misses a prerequisite, each named (409
    ``REFERENCE_INCOMPLETE``), if its activity is unknown or deactivated (422 at
    ``/activity_id``, WF-PRJ-0100), and if the code is borne by another project (409
    ``ALREADY_EXISTS``). The creator is inscribed project manager; the default work package and
    order item bear the label of the project; the project is born ``created``, its transition
    written from no state; the creation is inscribed in the journal (WF-SEC-0030). Its partitions
    are a set of the reserve when one is free, ``when_taken`` called once the project is written
    (#4801).

    The minimal reference is read under the shared lock of the reference, held to the commit: no
    deactivation can empty it between the reading and the commit (#2154).
    """
    created = _create(session, draft, act, None, when_taken)
    return _views(session, [created], viewer)[0]


def load_project(session: Session, load: ProjectLoad, act: Act) -> None:
    """Write a project of the witness, with the identifier and the instant it imposes.

    By the very rules of the creation, the minimal reference included (#1402, #2155): a platform
    whose reference lacks a prerequisite refuses the witness, and the command stops. But for its
    partitions, which the witness creates before any write of its transaction
    (``create_project_partitions`` of the revisions), as a creation of the service does: created
    here, after the reference and the accounts the witness writes first, they met an autovacuum
    those writes held up, and gave up (#2937).
    """
    _create(session, load.draft, act, load.project_id)


def compared_code(code: str) -> str:
    """Give a code as the WBS element of a line of cost is compared to it: without its blanks.

    The element of a file is read without the blanks at its ends; a code is compared to it, and to
    the other codes of its project, so too, so that a code that bears some is reached by the
    element written without them, and two codes that differ by them alone never name one element
    (WF-CRE-0020, WF-PRJ-0050; #3966). The code stored is the one sent.
    """
    return code.strip()


def code_of_project_refused() -> UnprocessableError:
    """Give the refusal of a subproject and its project that would share a code (422, ``/code``).

    Without a parameter, whichever of the two is written: the WBS element of a line of cost is
    compared whole to both, without their blanks at the ends, and would name the two (WF-PRJ-0050,
    WF-CRE-0020; #3966).
    """
    return UnprocessableError(
        VALIDATION_FAILED, fields=(FieldError("/code", SUBPROJECT_CODE_INVALID),)
    )


def _refuse_code_of_subproject(session: Session, project_id: UUID, code: str | None) -> None:
    """Refuse to a project the code one of its subprojects bears, compared whole (422).

    Without their blanks at the ends (``compared_code``); read under the lock of the project, which
    every write of a subproject holds.
    """
    if code is None:
        return
    held = session.scalars(select(Subproject.code).where(Subproject.project_id == project_id))
    if compared_code(code) in {compared_code(each) for each in held}:
        raise code_of_project_refused()


def _written_code(changed: Mapping[str, object]) -> str | None:
    """Give the code a change writes, ``None`` if it writes none."""
    code = changed.get("code")
    return code if isinstance(code, str) else None


def _ratio_faults(values: Mapping[str, object]) -> list[FieldError]:
    """Point at a rate or a probability out of the range 0 to 1, naming the bound crossed.

    A value in range that has more decimals than the column keeps is refused too (the base would
    round it), as a plain validation failure of its field.
    """
    faults: list[FieldError] = []
    for name in RATIOS:
        value = values.get(name)
        if not isinstance(value, Decimal):
            continue
        if not Decimal(0) <= value <= Decimal(1):
            bound = {"minimum": "0"} if value < 0 else {"maximum": "1"}
            faults.append(FieldError(f"/{name}", VALUE_OUT_OF_RANGE, bound))
        elif _decimals(value) > RATIO_DECIMALS:
            faults.append(FieldError(f"/{name}", VALIDATION_FAILED))
    return faults


def _decimals(value: Decimal) -> int:
    """Count the decimals a value needs, a useless zero not counted: ``0.0350`` needs three."""
    exponent = value.normalize().as_tuple().exponent
    return max(0, -exponent) if isinstance(exponent, int) else 0


def _hold_followers(
    session: Session, project_id: UUID, values: Mapping[str, object], viewer: Viewer
) -> None:
    """Take, before the project, the locks of what follows a new activity or rate of inflation.

    A new activity takes those of a rate written (``setHourlyRate``), in its order: the natures of
    cost shared, then the current revision seized, which a write of its lines or of a rate shares
    and waits for (#6095). A new rate of inflation shares the current revision, which it prices
    again. Each before the project, the order of the marking.

    The locks are taken for a project manager only, and only if the activity or the rate sent
    differs from the one read: whoever may not write waits for no write of a rate or of a line
    before its refusal, and a value sent unchanged waits for none (the seizure of the revision
    of a new activity holds the share of a new rate as well). The activity is read again
    under the lock of the project, which decides (``update_project``): an activity changed in
    between has raised the version, and the write is refused at 412 before it keeps any rate.
    """
    if "activity_id" not in values and "inflation_rate" not in values:
        return
    read = session.execute(
        select(Project.activity_id, Project.inflation_rate).where(Project.id == project_id)
    ).one_or_none()
    if read is None:
        raise NotFoundError(NOT_FOUND)
    require_project_manager(session, project_id, viewer)
    if "activity_id" in values and read[0] != values["activity_id"]:
        share_natures(session)
        seize_estimate(session, project_id)
    elif "inflation_rate" in values and read[1] != values["inflation_rate"]:
        hold_estimate(session, project_id)


def _judge_followed(session: Session, project_id: UUID, changed: Mapping[str, object]) -> None:
    """Refuse a new activity unknown or deactivated (422), then a change a task would race (409).

    The activity the project carries, deactivated since, is not changed, and not judged. A new rate
    or activity, read under the lock of the project while a background task targets it, is refused
    for the time of the task: the rate would price the current revision again, and the activity
    keep its rates, under the task that writes in it (WF-PRJ-0040, WF-PRJ-0100, WF-ARC-0100,
    US-4110).
    """
    taken = changed.get("activity_id")
    if isinstance(taken, UUID):
        fault = activity_fault(session, taken, ACTIVITY_POINTER)
        if fault is not None:
            raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))
    following = {"inflation_rate", "activity_id"} & changed.keys()
    if following and not no_background_task_running(session, project_id):
        raise ConflictError(
            STATE_FORBIDS_OPERATION, {"missing_condition": NO_BACKGROUND_TASK_RUNNING}
        )


def update_project(
    session: Session, project_id: UUID, change: ProjectChange, act: Act, viewer: Viewer
) -> ProjectView:
    """Change the attributes of a project at the version read (``updateProject``).

    The values are judged first: a rate or a probability out of 0 to 1, or that has more than four
    decimals, is refused field by field (422). Then the project is locked and read under the
    lock: refused if unknown (404), if the writer is no project manager of it any more (403, 404;
    ``require_project_manager``), at another version (412), if the probability is sent to a
    project that has reached In progress (409, ``project_before_in_progress``, which its command
    says first), if it is terminal (409, ``project_not_terminal``), if its new code is that of one
    of its subprojects (422 ``SUBPROJECT_CODE_INVALID``, #3966), or if it is borne by another
    project (409). A change that changes nothing writes nothing. On a terminal project the
    probability is refused for ``project_before_in_progress``, not ``project_not_terminal``: a
    terminal project has reached In progress, and the condition of the probability is the one its
    own command names, where a terminal project lists no command but ``manage_contributors``. A
    code entered calls ``advance`` under the lock, which moves a Pricing project to In progress
    when the reference is designated already (WF-PRJ-0010, WF-CYC-0030). A new rate of inflation
    prices the current revision again (WF-PRJ-0040, US-1500): its lock is shared before the
    project is locked, the order of the marking, and its lines priced under the lock of each
    structure; a marked revision keeps the rate of its marking. A code sent null to a project In
    progress is refused (409, ``project_before_in_progress``), and a rate that differs from the
    project's while a background task targets it (409, ``no_background_task_running``): nothing
    is written, and the same request goes through once the task has ended (US-4110).

    A new activity, or none, changes the activity of the project (WF-PRJ-0100, US-4180): unknown
    or deactivated, it is refused at ``/activity_id`` (422), but the one the project carries, sent
    unchanged; while a background task targets the project, refused as the rate (409). The
    current revision keeps the rates it is priced at (``keep_estimate_rates``), then the activity
    is written: nothing is priced again. The locks are those of a rate written, in its order: the
    natures of cost shared, the current revision seized ``FOR UPDATE``, then the project (#6095),
    for a project manager only, and an activity or a rate that differs from the one read; the
    shared lock of the rate is taken after the right, and only if the rate changes.
    """
    values = change.values
    faults = _ratio_faults(values)
    if faults:
        raise UnprocessableError(VALIDATION_FAILED, fields=tuple(faults))
    _hold_followers(session, project_id, values, viewer)
    project = _locked(session, project_id)
    require_project_manager(session, project_id, viewer)
    if project.lock_version != change.lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": project.lock_version}
        )
    if "win_probability" in values:
        lacking = state_conditions(
            "update_win_probability",
            project.state,
            project.current_revision_id,
            no_task_running=True,
        )
        if lacking:
            raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": lacking[0]})
    if project.state in TERMINAL:
        raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": PROJECT_NOT_TERMINAL})
    if "code" in values and values["code"] is None and project.state not in BEFORE_IN_PROGRESS:
        # The code of a project In progress is corrected, not cleared: the import of the actual
        # costs finds the project by it (WF-PRJ-0010, US-4110).
        raise ConflictError(
            STATE_FORBIDS_OPERATION, {"missing_condition": PROJECT_BEFORE_IN_PROGRESS}
        )
    changed = {name: value for name, value in values.items() if getattr(project, name) != value}
    _judge_followed(session, project.id, changed)
    _refuse_code_of_subproject(session, project.id, _written_code(changed))
    if "activity_id" in changed:
        sent = changed["activity_id"]
        taken = sent if isinstance(sent, UUID) else None
        keep_estimate_rates(session, project.id, ActivityShift(project.activity_id, taken))
    if changed:
        with _unique_code(session, project.id, _written_code(changed)):
            for name, value in changed.items():
                setattr(project, name, value)
            project.updated_at = act.at
            project.updated_by = act.author
            project.lock_version += 1
        if "label" in changed:
            follow_project_label(session, project, project.label, act)
        if changed.get("code") is not None:
            advance(session, project.id, "reference_designated_and_code_set", act)
        if "inflation_rate" in changed:
            reinflate_estimate(session, project.id, act.at)
    return _views(session, [project], viewer)[0]
