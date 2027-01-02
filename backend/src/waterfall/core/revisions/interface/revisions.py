# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The revisions of a project: the history, a revision read, opened, abandoned; the partitions.

A project bears at most one current revision (WF-REV-0010). It is opened under the lock of the
project, refused while another is current (409 ``no_current_revision``, #1797) — the unique
partial index on ``draft`` is the second rampart, which decides between two openings the lock
would not have kept apart —, and on a terminal project (``project_not_terminal``). It retains the
current year for its reference year — the year of the current day of the installation, in its time
zone (``current_day``, US-4060) —, and is the copy of the last marked revision of the project
(``_copy_revision(session, source, opening)``), which each epic extends table by table by
``register_copy``: the structures here, EP-06 the tasks, EP-07 the lines and the images, EP-08 the
structures it adds; the first revision of a project copies nothing, and is born with its main
structure alone (WF-REV-0100). Its opening is the fact that moves the project from Created to
Pricing (``advance``, US-0980/L1).

A current revision is abandoned under its own lock, at the counter read (412), refused once marked
(409 ``revision_draft``): the project names no current revision any more, the revision and its
rows are deleted (WF-DAT-0010), and ``revision_abandon`` is inscribed in the journal
(WF-SEC-0030). A write in a revision is refused once it is marked (``revision_draft``). The locks
are taken in one order: the revision, then its project — never the project before the revision.

The partitions of the revised tables are created in the transaction of the creation of the
project, by the function of the owner of the tables (``create_project_partitions``, WF-DAT-0050):
the role of the service may execute it, and holds no other right of DDL. The function takes the
advisory lock ``PARTITIONS_LOCK``, then every lock it needs at once, without waiting, and tries
again a little later while one is held elsewhere (migration ``0026``, #2603, #2667): called before
any write of its transaction, it never waits while its transaction holds a lock another waits for.

The service opens a revision in the background (WF-ARC-0090, EP-45, US-4910/L2):
``request_revision`` judges the opening under the lock of the project, as the opening judges it,
and queues the task ``revision_open``, which names the project, the description and whether the
new rates are accepted; while it is queued or runs, the project names
``no_background_task_running``, a second opening among the writes it refuses. The worker opens
(``run_opening``), in the one transaction of the task, judging again — the task apart —; its
progress moves one step for each table copied (``report_progress``), and its result is the revision
opened. What opens a revision within a task of its own (``open_revision_by_task``) queues none.

Declared by US-0910/L1, which fills the partitions; US-0960 fills the rest. ``load_revision``
opens a revision of the witness under the identifier it imposes, by the very rules of the opening
(#1402), at the instant of the act it is given: the chronology's, for the witness; and the copies
of its structures and of their nodes under those it imposes too, where the examples name them
(``CopyImposed``, US-2650/L1), the others drawn.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.exc import IntegrityError

from waterfall.core.projects.interface import (
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_NOT_TERMINAL,
    TERMINAL,
    CommandAvailability,
    advance,
    contributor_kind,
    current_day,
    lock_project,
    no_background_task_running,
    project_facts,
    refuse_while_task_runs,
    set_current_revision,
)
from waterfall.core.resource_settings.interface import share_reference
from waterfall.core.revisions.commands import NO_CURRENT_REVISION, REVISION_DRAFT, revision_commands
from waterfall.core.revisions.interface.activity import KeptActivity, kept_in, named_activity
from waterfall.core.revisions.interface.bases import keep_differential_states
from waterfall.core.revisions.interface.closing import close_revision
from waterfall.core.revisions.interface.courses import differential_courses
from waterfall.core.revisions.interface.own_estimates import copy_abandonments
from waterfall.core.revisions.interface.shared import (
    found_revision,
    inscribe_revision,
    lock_draft,
    lock_draft_judged,
    refuse,
)
from waterfall.core.revisions.interface.structures import (
    copy_structures,
    create_main_structure,
    delete_structures,
)
from waterfall.core.revisions.registry import Registry
from waterfall.core.revisions.states import last_marked, revision_states
from waterfall.core.revisions.tables import DRAFT, Revision
from waterfall.platform.database import contains, unique_violated
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    NotFoundError,
    PreconditionFailedError,
)
from waterfall.platform.identifiers import new_id
from waterfall.platform.tasks import PROJECT, report_progress, submit

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping
    from datetime import datetime
    from decimal import Decimal
    from typing import Any

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import ProjectFacts, Viewer
    from waterfall.core.revisions.interface.courses import DifferentialCourse
    from waterfall.platform.audit import Act
    from waterfall.platform.queue import TaskQueue

# The two statuses of a revision, as the contract says them (``RevisionStatus``).
type RevisionStatus = Literal["draft", "marked"]

# The unique partial index of the current revision of a project (migration of its tables).
DRAFT_INDEX = "uq_revision_draft"
# The kind of the task of an opening, and what it carries besides its project (US-4910/L2).
OPENING_KIND = "revision_open"
DESCRIPTION = "description"
APPLY_RATE_UPDATE = "apply_rate_update"
# What the result of an opening names: the revision opened, read by ``getRevision``.
OPENED = "revision_id"

# What a copy says of its progress: the steps done, of how many (``_copy_revision``).
type CopyProgress = Callable[[int, int], None]


@dataclass(frozen=True, slots=True)
class RevisionView:
    """A revision as it is read: its attributes, its commands for the reader, its audit columns.

    The rates are those of the project, which a current revision follows until its marking; a
    marked one keeps those of its marking once EP-07 keeps them (WF-REV-0030). The authors are the
    identifiers of accounts, or ``None`` for the platform: the API names them. ``differentials``
    the course of the differentials it carries or names abandoned (``differential_courses``,
    US-4250).
    """

    revision_id: UUID
    project_id: UUID
    status: str
    version_name: str | None
    description: str | None
    marked_at: datetime | None
    reference_year: int
    is_reference: bool
    inflation_rate: Decimal
    win_probability: Decimal
    # The activity it keeps once marked, its project's while current; none without one (US-4180).
    activity: KeptActivity | None
    source_revision_id: UUID | None
    source_version_name: str | None
    commands: tuple[CommandAvailability, ...]
    differentials: tuple[DifferentialCourse, ...]
    created_at: datetime
    created_by: UUID | None
    updated_at: datetime
    updated_by: UUID | None
    lock_version: int


@dataclass(frozen=True, slots=True)
class RevisionFilters:
    """What the history keeps: the statuses named, and a text its names or descriptions hold."""

    statuses: frozenset[str] | None = None
    search: str | None = None


@dataclass(frozen=True, slots=True)
class RevisionRead:
    """What an indicator reads of a revision: its status, its year, and the revisions to compare.

    ``reference_revision_id`` is the reference of the project, none without one;
    ``previous_marked_id`` the marked revision before this one, none without one.
    """

    revision_id: UUID
    marked: bool
    reference_year: int
    reference_revision_id: UUID | None
    previous_marked_id: UUID | None


@dataclass(frozen=True, slots=True)
class RevisionPage:
    """Which revisions of the history are read: ``limit`` of them, after the first ``offset``."""

    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class RevisionList:
    """A page of the history, and the number of revisions the filters keep."""

    revisions: list[RevisionView]
    total: int


@dataclass(frozen=True, slots=True)
class RevisionAsked:
    """What a creation of a revision asks: its description, and whether it accepts the new rates."""

    description: str | None = None
    apply_rate_update: bool = False


@dataclass(frozen=True, slots=True)
class RevisionDescribed:
    """What a modification of a revision writes: its description, at the counter its caller read."""

    description: str | None
    lock_version: int


@dataclass(frozen=True, slots=True)
class RevisionToAbandon:
    """The revision an abandonment names, and the counter its caller read."""

    revision_id: UUID
    lock_version: int


def _no_structure() -> dict[UUID, UUID]:
    """Give a copy of a revision no identifier imposed on its structures."""
    return {}


def _no_node() -> dict[UUID, Mapping[UUID, UUID]]:
    """Give a copy of a revision no identifier imposed on its nodes."""
    return {}


@dataclass(frozen=True, slots=True)
class CopyImposed:
    """The identifiers the loader of the witness imposes on the copies of a revision (US-2650/L1).

    ``main`` the copy of the main structure; ``structures`` the copy of another structure, by its
    lineage — a base is never named: it is drawn —; ``nodes`` the copy of a node, by the identifier
    of the structure it is copied into, then by its lineage. What is not named is drawn.
    """

    main: UUID | None = None
    structures: Mapping[UUID, UUID] = field(default_factory=_no_structure)
    nodes: Mapping[UUID, Mapping[UUID, UUID]] = field(default_factory=_no_node)

    def structure(self, kind: str, lineage_id: UUID) -> UUID | None:
        """Give the identifier imposed on the copy of a structure, by kind and lineage, if any."""
        if kind == "main":
            return self.main
        if kind == "base":
            return None
        return self.structures.get(lineage_id)

    def node(self, structure_id: UUID, lineage_id: UUID) -> UUID | None:
        """Give the identifier imposed on the copy of a node into a structure, by its lineage."""
        return self.nodes.get(structure_id, {}).get(lineage_id)


NOTHING_IMPOSED = CopyImposed()
"""The copy of a revision the service opens: every identifier drawn."""


@dataclass(frozen=True, slots=True)
class RevisionCopy:
    """A copy of a marked revision into the new current one, in the transaction of its creation.

    ``identifiers`` maps the identifier of each row copied to that of its copy, table after
    table: a table copied later finds there the copy of the row it names (a task, its structure).
    The copies bear the stamp of the creation of the revision, its author and its instant.
    ``apply_rate_update`` tells whether the creation accepts the update of the rates the proposal
    would present at the rate of the reference (``RevisionCreate.apply_rate_update``, WF-REV-0060).
    ``within_revision`` tells that the copy is of one structure into another of the same revision
    (a differential opened, ``source`` and ``target`` then being that revision), the figures of the
    rows kept as they are and not drawn again from the reference. ``imposed`` the identifiers the
    loader of the witness imposes on the copies, none for the service. ``opening`` tells that the
    copy opens ``target`` (``_copy_revision``): the facet of the lines keeps then the rates its
    source was priced at, before the planning redates the copy and prices every line once
    (US-3070/L6); a copy into a revision already open — a differential opened, an own estimate
    recomposed — keeps none.
    """

    session: Session
    project_id: UUID
    source: UUID
    target: UUID
    at: datetime
    author: UUID | None
    identifiers: dict[UUID, UUID]
    apply_rate_update: bool = False
    within_revision: bool = False
    imposed: CopyImposed = NOTHING_IMPOSED
    opening: bool = False


# The copies a revision opened from a marked one makes, table after table, in the order of their
# registration: a module registers its copy after those of the tables its rows name, whose copies it
# finds in ``RevisionCopy.identifiers`` (EP-04, "Modules").
_COPIES: Registry[Callable[[RevisionCopy], None]] = Registry("revisions.copy")


def register_copy(copier: Callable[[RevisionCopy], None]) -> Callable[[], None]:
    """Add the copy of a table after those registered, and give its withdrawal; refused if held.

    A module registers its copy at the import of its interface, which imports this one first: it
    comes after the structures', and after the copies of the modules it imports.
    """
    return _COPIES.register(copier)


register_copy(copy_structures)


# What acts once every table is copied, in the order of registration: the redating of the copy,
# which prices the structures again in the revision opened (EP-06; ``redate_copy``). After the
# copies, the evaluations of the risks among them: an own estimate replayed follows its gap into the
# severity and the provision of its risk, in a revision of another year as a pricing does (US-4060).
_COPY_ENDS: Registry[Callable[[RevisionCopy], None]] = Registry("revisions.copy_end")


def register_copy_end(end: Callable[[RevisionCopy], None]) -> Callable[[], None]:
    """Add what acts once every table of a revision opened is copied; give its withdrawal."""
    return _COPY_ENDS.register(end)


# The key of the advisory lock of the transaction under which the function of the database creates
# the partitions of a project (migration ``0026``), distinct from the other keys of the service.
PARTITIONS_LOCK = 4_100_010


def create_project_partitions(session: Session, project_id: UUID) -> None:
    """Create the partitions of a project in each revised table, in the transaction of ``session``.

    Called before any write of the transaction (``docs/dev/sql.md``, "Verrous"). A project that has
    them already is refused by the database, which raises; a lock held elsewhere for about ten
    seconds too (``lock_not_available``).
    """
    session.execute(select(func.create_project_partitions(project_id)))


def current_revision(session: Session, project_id: UUID) -> UUID | None:
    """Give the current revision of a project, ``None`` if it has none (WF-REV-0010)."""
    return session.scalar(
        select(Revision.id).where(Revision.project_id == project_id, Revision.status == DRAFT)
    )


def reference_year_of(session: Session, revision_id: UUID) -> int:
    """Give the year of reference a revision prices its lines at (WF-DEV-0030); or 404."""
    year = session.scalar(select(Revision.reference_year).where(Revision.id == revision_id))
    if year is None:
        raise NotFoundError(NOT_FOUND)
    return year


def inflation_rate_kept(session: Session, revision_id: UUID) -> Decimal | None:
    """Give the inflation rate a revision kept at its marking, none for one not marked (#5788).

    A current revision follows the rate of its project until its marking writes it.
    """
    return session.scalar(select(Revision.inflation_rate).where(Revision.id == revision_id))


def revisions_present(session: Session, revision_ids: Collection[UUID]) -> frozenset[UUID]:
    """Keep, of the identifiers given, those of the revisions that exist: the witness's question."""
    if not revision_ids:
        return frozenset()
    return frozenset(session.scalars(select(Revision.id).where(Revision.id.in_(revision_ids))))


def _criteria(project_id: UUID, filters: RevisionFilters) -> list[ColumnElement[bool]]:
    criteria: list[ColumnElement[bool]] = [Revision.project_id == project_id]
    if filters.statuses is not None:
        criteria.append(Revision.status.in_(filters.statuses))
    if filters.search is not None:
        criteria.append(
            or_(
                contains(Revision.version_name, filters.search),
                contains(Revision.description, filters.search),
            )
        )
    return criteria


def _views(
    session: Session, rows: list[Revision], project_id: UUID, viewer: Viewer
) -> list[RevisionView]:
    """Describe revisions of a project: their source's name, their commands, their differentials.

    Nothing is read revision by revision: the statements sent do not depend on how many there are
    (US-5400).
    """
    project = project_facts(session, project_id)
    states = revision_states(session, project_id, {row.id: row.status for row in rows}, project)
    kind = contributor_kind(session, project_id, viewer.user_id)
    courses = differential_courses(session, project_id)
    sources = {row.source_revision_id for row in rows if row.source_revision_id is not None}
    names: dict[UUID, str | None] = {
        row[0]: row[1]
        for row in session.execute(
            select(Revision.id, Revision.version_name).where(Revision.id.in_(sources))
        )
    }
    # The current revision follows the activity of its project; its columns name the activity of
    # the rates it keeps from before a change, which its proposal alone reads (#6028).
    followed = named_activity(session, project.activity_id)
    return [
        RevisionView(
            revision_id=row.id,
            project_id=row.project_id,
            status=row.status,
            version_name=row.version_name,
            description=row.description,
            marked_at=row.marked_at,
            reference_year=row.reference_year,
            is_reference=row.is_reference,
            inflation_rate=(
                project.inflation_rate if row.inflation_rate is None else row.inflation_rate
            ),
            win_probability=(
                project.win_probability if row.win_probability is None else row.win_probability
            ),
            activity=followed if row.status == DRAFT else kept_in(row),
            source_revision_id=row.source_revision_id,
            source_version_name=(
                None if row.source_revision_id is None else names.get(row.source_revision_id)
            ),
            commands=tuple(
                CommandAvailability(command, missing)
                for command, missing in revision_commands(
                    viewer.permissions,
                    kind,
                    project.state,
                    states[row.id],
                )
            ),
            differentials=courses.get(row.id, ()),
            created_at=row.created_at,
            created_by=row.created_by,
            updated_at=row.updated_at,
            updated_by=row.updated_by,
            lock_version=row.lock_version,
        )
        for row in rows
    ]


def list_revisions(
    session: Session,
    project_id: UUID,
    viewer: Viewer,
    filters: RevisionFilters,
    page: RevisionPage,
) -> RevisionList:
    """List the revisions of a project, the latest first, filtered (``listRevisions``, WF-REV-0070).

    Each with the attributes of WF-REV-0090 and the marked revision it is the copy of.
    """
    criteria = _criteria(project_id, filters)
    total = session.scalars(select(func.count()).select_from(Revision).where(*criteria)).one()
    rows = session.scalars(
        select(Revision)
        .where(*criteria)
        .order_by(Revision.created_at.desc(), Revision.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return RevisionList(_views(session, list(rows), project_id, viewer), total)


def read_revision(
    session: Session, project_id: UUID, revision_id: UUID, viewer: Viewer
) -> RevisionView:
    """Read a revision of a project, with its commands for the reader (``getRevision``); or 404."""
    revision = found_revision(session, revision_id, project_id, lock=False)
    return _views(session, [revision], project_id, viewer)[0]


def read_revision_for(session: Session, project_id: UUID, revision_id: UUID | None) -> RevisionRead:
    """Read the revision named, else the current one, else the last one marked; or refuse (404).

    What the indicators of an estimate read (EP-07, US-1510): its year of reference, whether it is
    marked, the reference of its project, and the marked revision before it.
    """
    if revision_id is None:
        revision_id = current_revision(session, project_id) or last_marked(session, project_id)
        if revision_id is None:
            raise NotFoundError(NOT_FOUND)
    revision = found_revision(session, revision_id, project_id, lock=False)
    earlier = select(Revision.id).where(
        Revision.project_id == project_id, Revision.status == "marked"
    )
    if revision.marked_at is not None:
        earlier = earlier.where(
            or_(
                Revision.marked_at < revision.marked_at,
                and_(Revision.marked_at == revision.marked_at, Revision.id < revision.id),
            )
        )
    previous = session.scalar(
        earlier.order_by(Revision.marked_at.desc(), Revision.id.desc()).limit(1)
    )
    return RevisionRead(
        revision.id,
        revision.status == "marked",
        revision.reference_year,
        project_facts(session, project_id).reference_revision_id,
        previous,
    )


def _judge_opening(
    session: Session, project_id: UUID, project: ProjectFacts, running: UUID | None = None
) -> None:
    """Refuse the opening of a revision as the state of the project, read under its lock, does.

    In the order of the contract: a terminal project, then a current revision, then a background
    task that would create the current revision itself — but the task ``running``, which opens it.
    """
    if project.state in TERMINAL:
        raise refuse(PROJECT_NOT_TERMINAL)
    if project.current_revision_id is not None:
        raise refuse(NO_CURRENT_REVISION)
    if not no_background_task_running(session, project_id, running):
        raise refuse(NO_BACKGROUND_TASK_RUNNING)


def last_marked_revision(session: Session, project_id: UUID) -> UUID | None:
    """Give the last marked revision of a project, which the next current one copies, if any."""
    return last_marked(session, project_id)


def revision_project(session: Session, revision_id: UUID) -> UUID:
    """Give the project of a revision; or 404 (US-1670/L1).

    What the indicators read of a revision being marked, which their entry of
    ``register_indicators`` receives alone (EP-10, "La conservation au marquage").
    """
    project_id = session.scalar(select(Revision.project_id).where(Revision.id == revision_id))
    if project_id is None:
        raise NotFoundError(NOT_FOUND)
    return project_id


def revision_marked_at(session: Session, revision_id: UUID) -> datetime | None:
    """Give the instant a revision was marked at, none for one not marked (US-1580/L2).

    What the copy of the remaining to commit before the review compares with the passage of its
    project to In progress (EP-09, "Ce que le cadrage décide").
    """
    return session.scalar(select(Revision.marked_at).where(Revision.id == revision_id))


def marked_revisions(session: Session, project_id: UUID) -> frozenset[UUID]:
    """Give the marked revisions of a project (WF-CYC-0050)."""
    return frozenset(
        session.scalars(
            select(Revision.id).where(
                Revision.project_id == project_id, Revision.status == "marked"
            )
        )
    )


def marked_revisions_at(session: Session, project_id: UUID) -> dict[UUID, datetime]:
    """Give the instant each marked revision of a project was marked at, in one statement."""
    rows = session.execute(
        select(Revision.id, Revision.marked_at).where(
            Revision.project_id == project_id, Revision.status == "marked"
        )
    )
    return {identifier: at for identifier, at in rows if at is not None}


def revision_version_names(session: Session, revision_ids: Collection[UUID]) -> dict[UUID, str]:
    """Give the version name of each of the revisions named that has one, in one statement."""
    if not revision_ids:
        return {}
    rows = session.execute(
        select(Revision.id, Revision.version_name).where(Revision.id.in_(revision_ids))
    )
    return {identifier: name for identifier, name in rows if name is not None}


def last_marked_revisions(session: Session, project_ids: Collection[UUID]) -> dict[UUID, UUID]:
    """Give the last marked revision of each of the projects that has one, in one statement."""
    rows = session.execute(
        select(Revision.project_id, Revision.id)
        .where(Revision.project_id.in_(project_ids), Revision.status == "marked")
        .order_by(Revision.marked_at.asc(), Revision.id.asc())
    )
    # Ascending: the last row of a project is its latest.
    return {row[0]: row[1] for row in rows}


def _no_progress(_done: int, _of: int) -> None:
    """Say nothing of the progress of a copy: the service's outside a task, the witness's."""


@dataclass(frozen=True, slots=True)
class _Opening:
    """A revision to open: its identifier, its description, and the task that opens it, if one.

    ``apply_rate_update`` whether its creation accepts the update of the rates (WF-REV-0060);
    ``imposed`` the identifiers of its copies the witness imposes (US-2650/L1); ``progress`` what
    the copy tells of its steps, the task of an opening's (US-4910/L2).
    """

    revision_id: UUID
    description: str | None = None
    running: UUID | None = None
    apply_rate_update: bool = False
    imposed: CopyImposed = NOTHING_IMPOSED
    progress: CopyProgress = _no_progress


def _open(session: Session, project_id: UUID, act: Act, opening: _Opening) -> Revision:
    """Open the current revision of a project, under the lock of the project the caller takes.

    The lock of the reference is shared first, and held until the commit: a change of the units
    of duration or of a calendar, which redates the structures of the current revisions, waits for
    the opening, and sees the revision it opens, or is waited for, and the copy is dated with what
    it wrote (WF-PLA-0160). No holder of the reference waits for the lock of a project. Its year of
    reference is that of the current day of the installation (``current_day``): at 23:30 in
    universal time on the 31st of December, an installation in Paris opens it on the next year
    (WF-REV-0060, US-4060).
    """
    revision_id, description = opening.revision_id, opening.description
    share_reference(session)
    project = lock_project(session, project_id)
    _judge_opening(session, project_id, project, opening.running)
    source = last_marked(session, project_id)
    revision = Revision(
        id=revision_id,
        project_id=project_id,
        status=DRAFT,
        description=description,
        reference_year=current_day(act.at).year,
        is_reference=False,
        lineage_id=revision_id,
        source_revision_id=source,
        created_at=act.at,
        created_by=act.author,
        updated_at=act.at,
        updated_by=act.author,
    )
    # The index decides when the lock did not: a draft written by a transaction that did not take
    # the lock of the project is the current revision this one would duplicate.
    try:
        with session.begin_nested():
            session.add(revision)
            session.flush()
    except IntegrityError as error:
        if unique_violated(error) != DRAFT_INDEX:
            raise
        raise refuse(NO_CURRENT_REVISION) from None
    if source is None:
        create_main_structure(session, project_id, revision_id, act)
    else:
        _copy_revision(session, source, opening)
    set_current_revision(session, project_id, revision_id, act)
    advance(session, project_id, "first_revision_created", act)
    return revision


def create_revision(
    session: Session,
    project_id: UUID,
    act: Act,
    viewer: Viewer,
    asked: RevisionAsked | None = None,
) -> RevisionView:
    """Open the current revision of a project, a copy of its last marked (``createRevision``).

    The description asked is kept on the current revision, which its marking takes up (#2171);
    ``asked.apply_rate_update`` accepts the update of the rates the proposal would present at the
    rate of the reference, its copy of the rates told so (WF-REV-0060, #1764).
    Refused, nothing written, on a terminal project (409 ``project_not_terminal``), while a
    current revision exists (409 ``no_current_revision``), and while a background task would
    create it itself (409 ``no_background_task_running``).
    """
    asked = asked or RevisionAsked()
    opening = _Opening(new_id(), asked.description, apply_rate_update=asked.apply_rate_update)
    revision = _open(session, project_id, act, opening)
    return _views(session, [revision], project_id, viewer)[0]


def request_revision(
    session: Session, queue: TaskQueue, project_id: UUID, act: Act, asked: RevisionAsked
) -> UUID:
    """Judge the opening of a revision, then queue its task, in the transaction of the request.

    Under the lock of the project, read under it, in the order of the contract: a terminal project
    (409 ``project_not_terminal``), a current revision (409 ``no_current_revision``), a background
    task that writes in the project — another opening among them — (409
    ``no_background_task_running``); nothing is written then, and no task queued. While such a task
    runs, which may hold the project, the same is judged without its lock
    (``refuse_while_task_runs``, US-5410). The task carries the description and
    ``apply_rate_update`` asked (``createRevision``, WF-REV-0010, WF-ARC-0090).
    """
    refuse_while_task_runs(
        session,
        project_id,
        earlier=lambda: _judge_opening(session, project_id, project_facts(session, project_id)),
    )
    _judge_opening(session, project_id, lock_project(session, project_id))
    payload: dict[str, Any] = {
        PROJECT: str(project_id),
        DESCRIPTION: asked.description,
        APPLY_RATE_UPDATE: asked.apply_rate_update,
    }
    return submit(session, queue, OPENING_KIND, act.author, payload)


def run_opening(
    session: Session, payload: Mapping[str, Any], act: Act, task_id: UUID
) -> dict[str, str]:
    """Open the revision a task of opening asks for, in the transaction of the task (the worker's).

    By the rules of the opening, judged again under the lock of the project, the task itself
    apart: a refusal fails the task with its code, nothing created. The copy says its progress,
    one step for each table, in a transaction beside the task's (``report_progress``). Give the
    result of the task: the revision opened.
    """
    project_id = UUID(payload[PROJECT])

    def progress(done: int, of: int) -> None:
        report_progress(session, task_id, done * 100 // (of + 1))

    # A task taken up again starts its progress over, as its copy does: what the attempt that was
    # interrupted had reported is not the progress of this one.
    report_progress(session, task_id, 0)
    opening = _Opening(
        new_id(),
        payload.get(DESCRIPTION),
        running=task_id,
        apply_rate_update=bool(payload.get(APPLY_RATE_UPDATE)),
        progress=progress,
    )
    revision = _open(session, project_id, act, opening)
    return {PROJECT: str(project_id), OPENED: str(revision.id)}


def open_revision_by_task(
    session: Session, project_id: UUID, act: Act, running: UUID | None
) -> UUID:
    """Open the current revision of a project for the task ``running``, which writes in it.

    By the rules of ``create_revision``, the task that asks apart: the application of an import on
    a project without a current revision creates it (WF-INTF-0090, EP-06), which no other task
    may then be writing in. ``running`` none for the loader of the witness, which runs no task
    (``load_merge``, US-2560/L2).
    """
    return _open(session, project_id, act, _Opening(new_id(), running=running)).id


def _copy_revision(session: Session, source: UUID, opening: _Opening) -> None:
    """Copy what a marked revision holds into the new current one, table after table (WF-DAT-0010).

    The structures here, but the merged ones, each under an identifier of its own and the lineage
    of the one it copies (#1759); the copies bear the stamp of the creation of ``target``, which is
    written already. Each epic adds its tables by ``register_copy``, then what acts on the copy
    whole by ``register_copy_end`` — the redating of the copy, once the evaluations of the risks are
    taken up (US-4060) —; ``opening.apply_rate_update`` tells the copy of the rates whether the
    update is accepted (EP-07). Once every table is copied, each
    differential taken up is given the state it had, up to date or out of date (US-3050), and so is
    each own estimate, with what it abandons (EP-30). ``opening.imposed`` the identifiers the
    witness imposes on the copies, none for the service. ``opening.progress`` is told each step
    done, a table copied or what acts on the copy whole, and how many there are (US-4910/L2).
    """
    target = opening.revision_id
    revision = session.get_one(Revision, target)
    copy = RevisionCopy(
        session=session,
        project_id=revision.project_id,
        source=source,
        target=target,
        at=revision.created_at,
        author=revision.created_by,
        identifiers={},
        apply_rate_update=opening.apply_rate_update,
        imposed=opening.imposed,
        opening=True,
    )
    steps = [*_COPIES.entries(), *_COPY_ENDS.entries(), copy_abandonments, keep_differential_states]
    for done, step in enumerate(steps, start=1):
        step(copy)
        opening.progress(done, len(steps))


def abandon_revision(
    session: Session, project_id: UUID, abandoned: RevisionToAbandon, act: Act, viewer: Viewer
) -> None:
    """Abandon the current revision of a project, its rows deleted (``abandonRevision``).

    Under the lock of the revision, read under it, then the lock of the project: refused if
    unknown (404), if the writer is no project manager of the project any more (403, 404), at
    another version (412), once marked (409 ``revision_draft``), or while a background task writes
    in it (409 ``no_background_task_running``). A marked revision is refused before any lock, its
    status read first, and so is any while that task runs (``lock_draft``, US-4120, US-5410). The
    modules registered close it (``register_closing``), the project names no current revision any
    more, then the structures and the revision are deleted, and the abandonment is inscribed in the
    journal. A terminal project's revisions are all marked: ``revision_draft`` refuses there too.
    """
    revision_id, lock_version = abandoned.revision_id, abandoned.lock_version
    # A draft is locked first, the project next, as everywhere; the writer is judged under the lock
    # of the project, before any other refusal: he may be no project manager any more.
    revision = lock_draft(session, project_id, revision_id, lock_version, viewer)
    if not no_background_task_running(session, project_id):
        raise refuse(NO_BACKGROUND_TASK_RUNNING)
    close_revision(session, project_id, revision_id, "abandoned")
    set_current_revision(session, project_id, None, act)
    delete_structures(session, project_id, revision_id)
    inscribe_revision(session, revision, "revision_abandon", None, act)
    session.delete(revision)
    session.flush()


def update_revision_description(
    session: Session,
    project_id: UUID,
    revision_id: UUID,
    written: RevisionDescribed,
    act: Act,
) -> None:
    """Write the description of the current revision, and nothing else (``updateRevision``).

    Unknown (404), a terminal project (409 ``project_not_terminal``), another counter (412), a
    marked revision (409 ``revision_draft``, WF-REV-0020), in that order. A marked revision is
    refused as it was read, without a lock, and only a draft is locked, then its project, and
    judged again under both (``lock_draft_judged``, US-4120). The counter advances; the marking
    that receives a description replaces it (WF-REV-0090). The write is in neither the journal nor
    the undoable history.
    """

    def judge(revision: Revision) -> None:
        if project_facts(session, project_id).state in TERMINAL:
            raise refuse(PROJECT_NOT_TERMINAL)
        if revision.lock_version != written.lock_version:
            raise PreconditionFailedError(
                STALE_LOCK_VERSION, {"expected_lock_version": revision.lock_version}
            )
        if revision.status != DRAFT:
            raise refuse(REVISION_DRAFT)

    revision = lock_draft_judged(session, project_id, revision_id, judge)
    revision.description = written.description
    revision.updated_at = act.at
    revision.updated_by = act.author
    revision.lock_version += 1
    session.flush()


def revision_draft(
    session: Session, project_id: UUID, revision_id: UUID, *, lock: bool = True
) -> None:
    """Refuse a write in a revision of a project that is marked (409, ``revision_draft``); or 404.

    Only a revision of the project is read, and locked: that of another project is absent, as an
    unknown one is (404), and no lock is taken on it (``WF-ADM-0110-A``, US-3610). The revision is
    read under ``FOR SHARE``: its marking and its abandonment, which lock it,
    wait for the write that judged it current. The locks are taken in one order, the revision then
    its project, never the project before the revision: the marking and the abandonment lock the
    revision, then the project they write (``set_current_revision``), and a write that locks the
    project as well calls this first. The opening, which locks the project, locks no revision.
    ``lock`` false reads it as it stands, for a refusal that awaits nobody: what it lets through is
    judged again under the lock (US-5410).
    """
    query = select(Revision.status).where(
        Revision.id == revision_id, Revision.project_id == project_id
    )
    status = session.scalar(query.with_for_update(read=True) if lock else query)
    if status is None:
        raise NotFoundError(NOT_FOUND)
    if status != DRAFT:
        raise refuse(REVISION_DRAFT)


def load_revision(
    session: Session,
    project_id: UUID,
    revision_id: UUID,
    act: Act,
    imposed: CopyImposed = NOTHING_IMPOSED,
) -> None:
    """Open a revision of the witness under the identifier it imposes, by the rules of opening.

    ``imposed`` the identifiers of the copies of its structures and of their nodes the witness
    imposes, where its examples name them (US-2650/L1); the others are drawn.
    """
    _open(session, project_id, act, _Opening(revision_id, imposed=imposed))
