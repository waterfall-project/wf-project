# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reference revision of a project: its designation, and what it asks of the revision.

A marked revision is designated reference while the project has neither an actual cost
(``project_has_actual_costs``, US-4070) nor a revision marked since the last designation
(``reference_correctable``, WF-REV-0040); it must bear tasks and lines
(``revision_has_tasks_and_lines``, WF-CYC-0030), two questions this module asks of the planning
(``tasks``, EP-06) and of the estimate (``lines``, EP-07), which each registers under its part
(``register_tasks_and_lines``): false while a part has no question, so that a revision with tasks
but no line is refused until EP-07 answers for the lines.

The moment of the last designation is the one of its last inscription in the journal, taken under
the lock of the project, so that a marking validated meanwhile is judged against it.

The designation shares the lock of the current revision of the project first, if it has one
(``hold_current_revision``), then locks the project, then reads and writes the revisions it names,
all marked: the marking and the abandonment lock a current revision, then the project, and never a
marked revision, so that no two locks are taken in opposite orders — what follows the designation
writes in the current revision (US-1500). It judges under the lock, in the
order of the contract: the revision unknown (404), the counter of the project read (412), a
terminal project (409 ``project_not_terminal``), then the first condition the command
``designate_reference`` lacks (409). It writes ``is_reference`` of the previous reference and of
the new one, the project, and ``reference_designate`` in the journal; the project moves to In
progress if its code is entered (``set_reference_revision``). The modules registered then do their
part (``register_designation``: the budgeted amounts of EP-07, the reserve for risks of EP-08), in
the same transaction.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Literal

from sqlalchemy import func, select

from waterfall.core.projects.interface import (
    PROJECT_NOT_TERMINAL,
    TERMINAL,
    DesignationFacts,
    lock_for_designation,
    no_background_task_running,
    project_facts,
    project_has_actual_costs,
    refuse_while_task_runs,
    require_project_manager,
    set_reference_revision,
    stored_lock_version,
)
from waterfall.core.revisions.commands import (
    RevisionState,
    revision_conditions,
)
from waterfall.core.revisions.interface.shared import (
    MAIN,
    found_revision,
    hold_current_revision,
    inscribe_revision,
    refuse,
)
from waterfall.core.revisions.registry import Registry
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act, AuditEntry
from waterfall.platform.database import utc_now
from waterfall.platform.errors import STALE_LOCK_VERSION, PreconditionFailedError

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import Viewer

# The two parts of what a designated revision bears: its tasks (EP-06), its lines (EP-07).
type RevisionPart = Literal["tasks", "lines"]
REVISION_PARTS: frozenset[RevisionPart] = frozenset(("tasks", "lines"))
# A question on rows of a project — its revisions, or structures of theirs —, asked of several at
# once so that a list sends one statement and not one for each (US-5400): it gives, of those named,
# the ones that answer yes.
type RowsQuestion = Callable[[Session, UUID, Collection[UUID]], frozenset[UUID]]
# The questions a revision answers to bear tasks and lines, each under its part.
_TASKS_AND_LINES: Registry[tuple[RevisionPart, RowsQuestion]] = Registry(
    "revisions.tasks_and_lines"
)
# What a module does once a reference is designated, in the order of registration: EP-07's.
_DESIGNATIONS: Registry[Callable[[ReferenceDesignated], None]] = Registry("revisions.designation")
# The questions on the main structures of revisions: which bear a task, by the planning.
_MAIN_TASK: Registry[RowsQuestion] = Registry("revisions.main_task")


def reference_correctable(session: Session, project_id: UUID) -> bool:
    """Tell whether the reference of a project is still correctable (WF-REV-0040).

    It is while the project has none, or while no revision was marked since the last designation,
    the moment of which is the last inscription ``reference_designate`` of the journal for the
    project (the revision it names is one of the project's; a project without a code is not named
    by the journal). A revision marked at that very moment closes it too: the merge of a
    differential marks a revision and makes it the reference in one act (US-2560/L2), and its
    reference is no longer correctable (WF-REV-0040); a designation by the command is never at the
    instant of a marking, each taken under its own locks. An actual cost closes it too, for good: a
    line of cost imputed to the project or to one of its subprojects, excluded from the scope
    tracked or not (WF-REV-0040-A; US-4070). The import of the actual costs locks the project, as
    the designation does, so that the two never cross. ``correctable`` judges what is read here.
    """
    if project_has_actual_costs(session, project_id):
        return correctable(None, None, has_actual_costs=True)
    designated_at = session.scalar(
        select(func.max(AuditEntry.occurred_at)).where(
            AuditEntry.action == "reference_designate",
            AuditEntry.object_id.in_(select(Revision.id).where(Revision.project_id == project_id)),
        )
    )
    if designated_at is None:
        return correctable(None, None, has_actual_costs=False)
    last_marked_at = session.scalar(
        select(func.max(Revision.marked_at)).where(
            Revision.project_id == project_id, Revision.status == "marked"
        )
    )
    return correctable(designated_at, last_marked_at, has_actual_costs=False)


def correctable(
    designated_at: datetime | None, last_marked_at: datetime | None, *, has_actual_costs: bool
) -> bool:
    """Judge whether a reference is still correctable, from what the project holds (WF-REV-0040).

    Pure: ``designated_at`` the moment of the last designation, none without one, and
    ``last_marked_at`` that of the last marking, none without one: a revision marked at the very
    moment of the designation closes it, as one marked after does. The numeric example of
    WF-REV-0040 replays it (US-4730).
    """
    if has_actual_costs:
        return False
    return designated_at is None or last_marked_at is None or last_marked_at < designated_at


def reference_history(session: Session, project_id: UUID) -> list[tuple[UUID, datetime]]:
    """Give the references the project had, in the order designated, each with its marking.

    The journal says which revision was designated and in what order, by designation or by merge
    (``reference_designate``); the revision says when it was marked, the instant from which it
    stands as the reference (WF-IND-0100-A, US-2630/L2). The last is the reference of the project
    now; none for a project that never designated one.

    A designation that corrects the one before it is not a reference the project had: a revision
    marked before the designation that precedes it was designated while no revision was marked
    since (``reference_correctable``, WF-REV-0040), which a merge — marking and designating at
    once — never is (WF-IND-0100-A, #4815). It leaves the history, read from the journal and the
    markings, nothing written.
    """
    rows = session.execute(
        select(Revision.id, Revision.marked_at, AuditEntry.occurred_at)
        .join(AuditEntry, AuditEntry.object_id == Revision.id)
        .where(
            Revision.project_id == project_id,
            Revision.marked_at.is_not(None),
            AuditEntry.action == "reference_designate",
        )
        .order_by(AuditEntry.occurred_at, AuditEntry.id)
    ).all()
    return references_in_force(rows)


def references_in_force(
    designations: Iterable[tuple[UUID, datetime | None, datetime]],
) -> list[tuple[UUID, datetime]]:
    """Give the references in force from the designations, each ``(revision, marked, designated)``.

    The designations come in the order they were made. One whose revision was marked before the
    designation that precedes it corrects that one (WF-IND-0100-A, #4815): it replaces it in the
    history, which is what ``reference_history`` reads from the journal. A revision not marked is
    no reference, and is left aside.
    """
    history: list[tuple[UUID, datetime]] = []
    designated_before: datetime | None = None
    for revision_id, marked_at, designated_at in designations:
        if marked_at is None:
            continue
        if designated_before is not None and marked_at < designated_before:
            history.pop()
        history.append((revision_id, marked_at))
        designated_before = designated_at
    return history


def _write(revision: Revision, *, reference: bool, act: Act) -> None:
    revision.is_reference = reference
    revision.updated_at = act.at
    revision.updated_by = act.author
    revision.lock_version += 1


@dataclass(frozen=True, slots=True)
class ReferenceDesignated:
    """A reference just designated, in the transaction of its designation, under its locks.

    ``at`` is the instant of the designation, ``author`` who designated it; ``previous_id`` the
    revision that was the reference before, none for a first designation, and ``corrects`` whether
    the designation corrects that one (``reference_correctable``, WF-REV-0040) rather than follows
    it with a new reference of the project.
    """

    session: Session
    project_id: UUID
    revision_id: UUID
    at: datetime
    author: UUID | None
    previous_id: UUID | None = None
    corrects: bool = False


@dataclass(frozen=True, slots=True)
class ReferenceToDesignate:
    """The revision a designation names, and the counter of the project its caller read.

    ``at`` is the instant the loader of the witness imposes (WF-CYC-0130); none for a request,
    whose designation takes the moment under the lock.
    """

    revision_id: UUID
    lock_version: int
    at: datetime | None = None


def designate_reference(
    session: Session, project_id: UUID, designated: ReferenceToDesignate, act: Act, viewer: Viewer
) -> None:
    """Designate a marked revision reference of its project (``designateReferenceRevision``).

    Judged under the lock of the project, where the writer is judged again as a project manager of
    it (403, 404; #2207), then at the counter read; nothing is written if refused. The
    revision that is the reference already is designated again without a write: no counter, no
    inscription, no transition. The moment of the designation is taken under the lock, unless the
    witness imposes it. While a background task writes in the project, a marking holds its current
    revision and itself: the same is judged without those locks, which are not asked
    (``refuse_while_task_runs``, US-5410).
    """

    def earlier() -> None:
        state = project_facts(session, project_id).state
        read = DesignationFacts(state, stored_lock_version(session, project_id))
        _judge_designation(session, project_id, read, designated, viewer)

    refuse_while_task_runs(session, project_id, earlier=earlier)
    hold_current_revision(session, project_id)
    project = lock_for_designation(session, project_id)
    act = replace(act, at=utc_now() if designated.at is None else designated.at)
    target = _judge_designation(session, project_id, project, designated, viewer)
    if target.is_reference:
        return
    # Judged correctable above: the designation corrects the one before it.
    _refer(session, (project_id, target.id), act, corrects=True)


def _judge_designation(
    session: Session,
    project_id: UUID,
    project: DesignationFacts,
    designated: ReferenceToDesignate,
    viewer: Viewer,
) -> Revision:
    """Refuse a designation in the order of the contract, or give the revision it names.

    ``project`` the facts of the project, read under its lock, or without it for a refusal that
    awaits nobody. The writer no project manager any more (403, 404), the revision unknown (404),
    another counter (412), a terminal project, then the first condition the command lacks (409).
    """
    require_project_manager(session, project_id, viewer)
    revision_id = designated.revision_id
    target = found_revision(session, revision_id, project_id, lock=False)
    if project.lock_version != designated.lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": project.lock_version}
        )
    if project.state in TERMINAL:
        raise refuse(PROJECT_NOT_TERMINAL)
    state = RevisionState(
        marked=target.status == "marked",
        no_task_running=no_background_task_running(session, project_id),
        has_tasks_and_lines=revision_has_tasks_and_lines(session, project_id, revision_id),
        reference_correctable=reference_correctable(session, project_id),
    )
    lacking = revision_conditions("designate_reference", state)
    if lacking:
        raise refuse(lacking[0])
    return target


def _refer(session: Session, revision: tuple[UUID, UUID], act: Act, *, corrects: bool) -> None:
    """Make a marked revision the reference, its project locked; tell the followers; inscribe it.

    ``revision`` its project and itself; ``corrects`` whether the designation corrects the
    previous one rather than follows it. The followers are told of the reference replaced
    (``previous_id``), then ``reference_designate`` is inscribed after them.
    """
    project_id, revision_id = revision
    # Marked, both: nothing but their designation writes them, and no marking locks them.
    previous = session.scalars(
        select(Revision)
        .where(
            Revision.project_id == project_id,
            Revision.is_reference.is_(True),
            Revision.id != revision_id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if previous is not None:
        _write(previous, reference=False, act=act)
        # The index admits one reference per project: the old one leaves before the new one comes.
        session.flush()
    designated = found_revision(session, revision_id, project_id, lock=True)
    _write(designated, reference=True, act=act)
    session.flush()
    set_reference_revision(session, project_id, revision_id, act)
    designation = ReferenceDesignated(
        session,
        project_id,
        revision_id,
        act.at,
        act.author,
        None if previous is None else previous.id,
        corrects=corrects,
    )
    # The current revision, opened or marked since it was held, is held under the lock now.
    hold_current_revision(session, project_id)
    for follow in _DESIGNATIONS.entries():
        follow(designation)
    inscribe_revision(session, designated, "reference_designate", designated.version_name, act)


def refer_after_merge(session: Session, project_id: UUID, revision_id: UUID, act: Act) -> None:
    """Make the revision a merge has just marked the reference of its project (WF-REV-0040).

    By the way of the designation, without its command (EP-08, "La fusion et la survenance"): in
    the transaction of the merge, the project and the revision locked already, at the instant of
    the merge. The followers of a designation are told the reference replaced (``previous_id``),
    the merge following it rather than correcting it (``corrects`` false, #4175), and
    ``reference_designate`` is inscribed in the journal after them, as the command does. The
    reference is no longer correctable then: a revision was marked at the moment of its
    designation (``reference_correctable``).
    """
    _refer(session, (project_id, revision_id), act, corrects=False)


def register_designation(follow: Callable[[ReferenceDesignated], None]) -> Callable[[], None]:
    """Add what a module does once a reference is designated; give its withdrawal.

    The estimate refreshes the budgeted amounts of the lines of the current revision by their
    lineage (EP-07, US-1500). Nothing runs for a revision designated again, which writes nothing.
    """
    return _DESIGNATIONS.register(follow)


def register_tasks_and_lines(part: RevisionPart, question: RowsQuestion) -> Callable[[], None]:
    """Add a question a revision must answer yes for one part it bears; give its withdrawal.

    The planning registers its tasks (``tasks``), the estimate its lines (``lines``). The question
    is given revisions of a project, and gives those that bear the part.
    """
    return _TASKS_AND_LINES.register((part, question))


def _answering_all(
    session: Session, project_id: UUID, rows: Collection[UUID], questions: Iterable[RowsQuestion]
) -> frozenset[UUID]:
    """Give the rows every question retains, each asked of those the previous ones retained."""
    retained = frozenset(rows)
    for question in questions:
        if not retained:
            break
        retained &= question(session, project_id, retained)
    return retained


def revisions_with_tasks_and_lines(
    session: Session, project_id: UUID, revision_ids: Collection[UUID]
) -> frozenset[UUID]:
    """Give, of revisions of a project, those that bear tasks and lines of estimate (WF-CYC-0030).

    Each part — the tasks, the lines — must have a question registered, and every question
    registered must say yes: a part without one is a part no revision bears, so that the tasks
    alone never make a designation pass before EP-07 registers the lines. One statement for each
    question, however many the revisions.
    """
    questions = _TASKS_AND_LINES.entries()
    if not {part for part, _ in questions} >= REVISION_PARTS:
        return frozenset()
    return _answering_all(session, project_id, revision_ids, [each for _, each in questions])


def revision_has_tasks_and_lines(session: Session, project_id: UUID, revision_id: UUID) -> bool:
    """Tell whether a revision bears tasks and lines of estimate (WF-CYC-0030)."""
    return revision_id in revisions_with_tasks_and_lines(session, project_id, (revision_id,))


def register_main_task_question(question: RowsQuestion) -> Callable[[], None]:
    """Add a question on the main structures of revisions: which of them have a task.

    The planning registers it. Give its withdrawal.
    """
    return _MAIN_TASK.register(question)


def revisions_with_main_task(
    session: Session, project_id: UUID, revision_ids: Collection[UUID]
) -> frozenset[UUID]:
    """Give, of revisions of a project, those whose main structure bears a task.

    By the questions registered, every one of which must say yes; none while no question is
    registered. One statement for the main structures, one for each question, however many the
    revisions.
    """
    questions = _MAIN_TASK.entries()
    if not questions:
        return frozenset()
    rows = session.execute(
        select(CostStructure.id, CostStructure.revision_id).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id.in_(revision_ids),
            CostStructure.kind == MAIN,
        )
    )
    mains = {row[0]: row[1] for row in rows}
    return frozenset(mains[each] for each in _answering_all(session, project_id, mains, questions))


def main_structure_has_task(session: Session, project_id: UUID, revision_id: UUID) -> bool:
    """Tell whether the main structure of a revision bears a task, by the questions registered.

    What the declaration of a risk (WF-RIS-0010) and the generation of the planning skeleton
    (WF-PRJ-0030, #2541) ask of the revision: a task of the main structure alone, whichever tasks
    the differentials bear; false while no question is registered.
    """
    return revision_id in revisions_with_main_task(session, project_id, (revision_id,))
