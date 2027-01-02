# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The marking of a revision, in the background task ``revision_mark`` (WF-REV-0020, WF-REV-0090).

``markRevision`` asks for it: under the lock of the revision, read under it, refused if unknown
(404), at another counter (412), once marked (409 ``revision_draft``, read before the lock,
US-4120), while a background task writes in its project (409 ``no_background_task_running``), or
under a name of version a marked revision of the project bears (409 ``ALREADY_EXISTS`` on
``/version_name``); otherwise its task is submitted in the transaction of the request
(``submit_marking``), and while it is queued or runs, the commands that would write in the
revision name ``no_background_task_running``.

The worker marks (``run_marking``), in the one transaction of the task, under the lock of the
revision taken ``FOR UPDATE`` (#2104): the guard of the revised tables reads the revision under
``FOR KEY SHARE``, which this lock excludes, so that no row enters a revision once it is judged
current here. The modules registered do first what they do before a marking writes
(``register_before_marking``: the risks update their own estimates, EP-30). It judges again what
the request judged — still current, its name free —, has the modules registered keep their part
of it (``register_marking``: the images and the rates of EP-07),
computes and keeps its indicators (``compute_indicators``, which EP-10 extends by
``register_indicators``), prunes its own estimates whole and up to date (``prune_own_estimates``,
EP-30, US-3070/L4), marks it with its moment and its name, takes it from its project as the
current revision, and inscribes ``revision_mark`` in the journal, its author the requester. A
refusal or a computation that raises fails the task with nothing written; a worker stopped during it
leaves the database as it was (WF-DAT-0040, WF-ARC-0090). The locks are taken in one order: the
revision, then its project.

An exit of the project that marks its current revision (``exitProject``, WF-CYC-0090, #2204) asks
the same marking, its task carrying the state aimed at and the reason (``exit_state``,
``exit_reason`` of the request): the worker, once it has marked, exits the project in the one
transaction of the task, the project having no current revision any more. A task that fails
applies neither, and the project keeps its state and its revision.

``load_marking`` marks a revision of the witness at the instant it imposes, by the same
transaction as the worker.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select

from waterfall.core.projects.interface import (
    NO_BACKGROUND_TASK_RUNNING,
    ExitRequest,
    Viewer,
    exit_project,
    lock_counter,
    lock_project,
    no_background_task_running,
    project_facts,
    set_current_revision,
    stored_lock_version,
)
from waterfall.core.revisions.commands import REVISION_DRAFT
from waterfall.core.revisions.interface.activity import keep_project_activity
from waterfall.core.revisions.interface.closing import close_revision
from waterfall.core.revisions.interface.own_estimates import BeforeMarking, before_marking
from waterfall.core.revisions.interface.pruning import prune_own_estimates
from waterfall.core.revisions.interface.shared import (
    found_revision,
    inscribe_revision,
    lock_draft,
    refuse,
)
from waterfall.core.revisions.registry import Registry
from waterfall.core.revisions.tables import (
    DRAFT,
    Revision,
)
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import (
    STALE_LOCK_VERSION,
    ConflictError,
    FieldError,
    PreconditionFailedError,
)
from waterfall.platform.tasks import PROJECT, submit

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping
    from datetime import datetime
    from typing import Any

    from sqlalchemy.orm import Session

    from waterfall.platform.queue import TaskQueue

ALREADY_EXISTS = "ALREADY_EXISTS"
VERSION_NAME = "/version_name"
# What the task of a marking carries besides its project: the revision, its name, its description.
REVISION = "revision_id"
NAME = "version_name"
DESCRIPTION = "description"
# What it carries besides when the marking is the one of an exit of the project.
EXIT_STATE = "exit_state"
EXIT_REASON = "exit_reason"
EXIT_LOCK_VERSION = "exit_lock_version"

# The key of the session telling which revision being marked is designated at the same instant.
_DESIGNATES = "waterfall.revisions.marking.designates"
# What computes and keeps the indicators of a revision being marked, in their order, given the act
# of the marking — its instant and its requester: EP-10's.
_INDICATORS: Registry[Callable[[Session, UUID, Act], None]] = Registry("revisions.indicators")
# What a module keeps of a revision being marked before its indicators, in their order: EP-07's.
_MARKINGS: Registry[Callable[[RevisionMarking], None]] = Registry("revisions.marking")


class Kept(Enum):
    """A description the marking does not send: the one kept at the creation stays (#2171)."""

    DESCRIPTION = "kept"


KEPT = Kept.DESCRIPTION


@dataclass(frozen=True, slots=True)
class RevisionMarking:
    """A revision being marked, in the transaction of its marking, judged and still current.

    ``at`` is the instant of the marking, ``author`` its requester, or the platform when null.
    """

    session: Session
    project_id: UUID
    revision_id: UUID
    at: datetime
    author: UUID | None


@dataclass(frozen=True, slots=True)
class MarkingRequest:
    """A marking asked for: which revision, under which name, at the counter read.

    ``exit_state``, ``exit_reason`` and ``exit_lock_version`` (the counter of the project the chief
    read) are those of the exit of the project that asks it, if any.
    """

    project_id: UUID
    revision_id: UUID
    version_name: str
    description: str | Kept | None
    lock_version: int
    exit_state: str | None = None
    exit_reason: str | None = None
    exit_lock_version: int | None = None


def _name_taken(revision_id: UUID) -> ConflictError:
    """Refuse a name of version a marked revision of the project bears, naming it (WF-REV-0020)."""
    params = {"conflicting_object_id": str(revision_id)}
    return ConflictError(ALREADY_EXISTS, fields=(FieldError(VERSION_NAME, ALREADY_EXISTS, params),))


def _judge_name(session: Session, revision: Revision, version_name: str) -> None:
    """Refuse a name of version another marked revision of the same project bears."""
    judge_version_name(session, revision.project_id, version_name, revision.id)


def judge_version_name(
    session: Session, project_id: UUID, version_name: str, besides: UUID | None
) -> None:
    """Refuse a name of version a marked revision of a project bears but ``besides`` (409).

    ``besides`` the revision to be marked, none for one a merge will create (US-2560/L2).
    """
    criteria = [
        Revision.project_id == project_id,
        Revision.status == "marked",
        Revision.version_name == version_name,
    ]
    if besides is not None:
        criteria.append(Revision.id != besides)
    holder = session.scalar(select(Revision.id).where(*criteria))
    if holder is not None:
        raise _name_taken(holder)


def _judge_project_counter(session: Session, project_id: UUID, read: int) -> None:
    """Refuse (412) an exit whose project was written since the chief read it (WF-IHM-0110).

    The project is locked after the revision, the order of the marking; the counter is read under
    its lock.
    """
    stored = lock_counter(session, project_id)
    if stored != read:
        raise PreconditionFailedError(STALE_LOCK_VERSION, {"expected_lock_version": stored})


def submit_marking(
    session: Session, queue: TaskQueue, request: MarkingRequest, act: Act, viewer: Viewer
) -> UUID:
    """Judge a marking asked for, then submit its task, in the transaction of the request.

    Under the lock of the revision, read under it, then the lock of the project, under which the
    requester is judged again as a project manager (#2207) — in the request, not in the worker —
    in the order of the contract: unknown (404), no project manager (403, 404), a stale counter
    (412), a marked revision (409 ``revision_draft``), a background task that writes
    in the project — another marking among them — (409 ``no_background_task_running``), a name of
    version taken (409 ``ALREADY_EXISTS``). A marked revision is refused before any lock, its
    status read first (``lock_draft``, US-4120), and so is any while a background task writes, up to
    that task (US-5410). For an exit, the counter of the project the chief read is judged last,
    under the lock of the project (412). Nothing is written then.
    """
    project_id = request.project_id
    revision = lock_draft(session, project_id, request.revision_id, request.lock_version, viewer)
    if not no_background_task_running(session, project_id):
        raise refuse(NO_BACKGROUND_TASK_RUNNING)
    _judge_name(session, revision, request.version_name)
    if request.exit_lock_version is not None:
        _judge_project_counter(session, project_id, request.exit_lock_version)
    payload: dict[str, Any] = {
        PROJECT: str(project_id),
        REVISION: str(revision.id),
        NAME: request.version_name,
    }
    # An absent description stays absent from the payload, down to the write; a null one is kept.
    if not isinstance(request.description, Kept):
        payload[DESCRIPTION] = request.description
    if request.exit_state is not None:
        payload[EXIT_STATE] = request.exit_state
        payload[EXIT_REASON] = request.exit_reason
        payload[EXIT_LOCK_VERSION] = request.exit_lock_version
    return submit(session, queue, "revision_mark", act.author, payload)


def run_marking(
    session: Session, payload: Mapping[str, Any], act: Act, task_id: UUID | None = None
) -> None:
    """Mark the revision a task of marking names, in the transaction of the task (the worker's).

    ``task_id`` the task, which what is done before the marking does not count as one that writes
    in the project (``BeforeMarking.running``).

    The instant of the marking is taken once the revision and the project are locked, not when the
    task began: a designation validated while the task waited for the project is older than the
    marking it is judged against (``reference_correctable``, WF-REV-0040).

    The exit of the project the task carries, if it does, follows the marking: refused (409), it
    fails the task and undoes the marking with it. The counter of the project the chief read is
    judged again before anything is written, under the lock of the project taken after the one of
    the revision: a project written since the request is not exited on a state the chief did not
    confirm (412, the task fails). The marking then moves the counter: the exit is judged on the
    state, as the project stands under its lock, and on no background task but this one.
    """
    # The revision is locked, then the project, and the instant of the marking is taken under the
    # two: a designation validated meanwhile is older than the marking (WF-REV-0040, #2274).
    revision = found_revision(session, UUID(payload[REVISION]), lock=True)
    lock_project(session, revision.project_id)
    act = Act(act.author, utc_now())
    exit_state = payload.get(EXIT_STATE)
    if exit_state is not None:
        _judge_project_counter(session, UUID(payload[PROJECT]), payload[EXIT_LOCK_VERSION])
    description = payload.get(DESCRIPTION, KEPT)
    _before(session, revision, act, task_id)
    mark_revision(session, UUID(payload[REVISION]), payload[NAME], description, act)
    if exit_state is not None:
        project_id = UUID(payload[PROJECT])
        counter = stored_lock_version(session, project_id)
        request = ExitRequest(exit_state, payload.get(EXIT_REASON), counter)
        # The requester was judged a project manager in the request. The worker judges the quality
        # again, under the lock, for an exit alone: a marking alone writes no project.
        exit_project(session, project_id, request, act, Viewer(UUID(str(act.author)), ()))


def _before(session: Session, revision: Revision, act: Act, task_id: UUID | None) -> None:
    """Have the modules registered do what they do before a revision still current is marked.

    The revision locked and read under its lock: one marked meanwhile is refused by the marking
    itself (``revision_draft``), nothing done before (``register_before_marking``, EP-30).
    ``task_id`` the task of the marking, none for the witness's.
    """
    if revision.status == DRAFT:
        before = BeforeMarking(session, revision.project_id, revision.id, act, running=task_id)
        before_marking(before)


def mark_revision(
    session: Session,
    revision_id: UUID,
    version_name: str,
    description: str | Kept | None,
    act: Act,
) -> None:
    """Mark the current revision of a project, in the transaction of the task.

    The description follows the rule of ``updateProject`` for ``client``: kept (``KEPT``), the one
    given at the creation stays; given, it replaces it; null, it clears it (#2171).

    Under the lock of the revision: refused if unknown (404), marked already (409
    ``revision_draft``), or under a name of version taken (409 ``ALREADY_EXISTS``): a project has
    one current revision, locked here, and a marked one never changes its name, so that no other
    marking races this one for a name — the unique index of the names is the rampart of the base.
    What the modules registered keep of it (``register_marking``, EP-07), the activity of its
    project (``keep_project_activity``, WF-REV-0030, US-4180), then its indicators, are computed
    before the revision is written: a computation that raises leaves it current. The
    modules registered close it then (``register_closing``), and its own estimates whole and up to
    date are pruned to what they designate (``prune_own_estimates``, EP-30), before it is marked.
    """
    revision = found_revision(session, revision_id, lock=True)
    if revision.status != DRAFT:
        raise refuse(REVISION_DRAFT)
    _judge_name(session, revision, version_name)
    marking = RevisionMarking(session, revision.project_id, revision_id, act.at, act.author)
    keep_marking(marking)
    keep_project_activity(marking)
    compute_indicators(session, revision_id, act)
    close_revision(session, revision.project_id, revision_id, "marked")
    prune_own_estimates(session, revision.project_id, revision_id, act)
    revision.status = "marked"
    revision.version_name = version_name
    if not isinstance(description, Kept):
        revision.description = description
    revision.marked_at = act.at
    revision.updated_at = act.at
    revision.updated_by = act.author
    revision.lock_version += 1
    session.flush()
    set_current_revision(session, revision.project_id, None, act)
    inscribe_revision(session, revision, "revision_mark", revision.version_name, act)
    session.flush()


@contextmanager
def designating(session: Session, revision_id: UUID) -> Generator[None]:
    """Tell the indicators that the revision being marked becomes the reference at the same instant.

    A merge marks and designates at once: the documents its marking keeps are drawn on it as the
    reference, its budget stepped from the one before (``designated_at_marking``, US-2630/L2).
    """
    session.info[_DESIGNATES] = revision_id
    try:
        yield
    finally:
        session.info.pop(_DESIGNATES, None)


def designated_at_marking(session: Session, revision_id: UUID) -> bool:
    """Tell whether the revision being marked is designated the reference at the same instant."""
    return session.info.get(_DESIGNATES) == revision_id


def reference_at_marking(
    session: Session, revision_id: UUID, reference: UUID | None
) -> UUID | None:
    """Give the reference of a project as the revision being marked sees it.

    ``reference`` is the one the project holds; a revision a merge marks and designates at once is
    the reference from that instant (``designated_at_marking``), the one the documents kept draw on.
    """
    return revision_id if designated_at_marking(session, revision_id) else reference


def register_marking(keep: Callable[[RevisionMarking], None]) -> Callable[[], None]:
    """Add what a module keeps of a revision being marked; give its withdrawal.

    The estimate keeps the images of the reference its lines employ, the rates it retains, the rate
    of inflation and the probability of winning of the project (EP-07, US-1500).
    """
    return _MARKINGS.register(keep)


def keep_marking(marking: RevisionMarking) -> None:
    """Have each module registered keep its part of a revision being marked: nothing until EP-07."""
    for keep in _MARKINGS.entries():
        keep(marking)


def keep_project_ratios(marking: RevisionMarking) -> None:
    """Keep on a revision being marked the rate of inflation and the probability of its project.

    Read as the project holds them in the transaction of the marking, under its lock (WF-REV-0030,
    WF-REV-0070): the revision presents them from then on, whatever its project becomes. What the
    estimate keeps at the marking asks it (``register_marking``, EP-07, US-1500).
    """
    facts = project_facts(marking.session, marking.project_id)
    revision = found_revision(marking.session, marking.revision_id, marking.project_id, lock=True)
    revision.inflation_rate = facts.inflation_rate
    revision.win_probability = facts.win_probability
    marking.session.flush()


def register_indicators(compute: Callable[[Session, UUID, Act], None]) -> Callable[[], None]:
    """Add what computes and keeps indicators of a revision being marked; give its withdrawal.

    Each receives the act of the marking: the instant the indicators are computed at, which the
    revision is marked at, and the requester (EP-10, "Ce que le cadrage décide").
    """
    return _INDICATORS.register(compute)


def compute_indicators(session: Session, revision_id: UUID, act: Act) -> None:
    """Compute and keep the indicators of a revision being marked, by each computation registered.

    Called by ``mark_revision`` with the act of the marking, before the revision is written; the
    indicators register theirs (EP-10, US-1670/L1): the documents the revision keeps.

    Nothing is caught (WF-DAT-0040, #2180): a computation that raises — a refusal, a fault of the
    data, any exception — stops the ones after it and rises to ``mark_revision``, which has written
    nothing of the revision yet, then to the worker, which fails the task ``revision_mark`` with its
    code (``BackgroundTask.problem``; the code of an internal error for an exception that bears
    none) and rolls its transaction back, the documents written before it included. The revision
    stays current; a new ``markRevision`` asks the marking again. No indicator is ever left out in
    place of one that failed.
    """
    for compute in _INDICATORS.entries():
        compute(session, revision_id, act)


def load_marking(
    session: Session, revision_id: UUID, version_name: str, description: str | None, act: Act
) -> None:
    """Mark a revision of the witness, at the instant it imposes, as the worker marks it.

    The revision locked, then its project, as ``run_marking`` locks them: what is done before the
    marking is told under the same locks.
    """
    revision = found_revision(session, revision_id, lock=True)
    lock_project(session, revision.project_id)
    _before(session, revision, act, None)
    mark_revision(session, revision_id, version_name, description, act)
