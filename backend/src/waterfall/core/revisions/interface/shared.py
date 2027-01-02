# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the modules of this package share: the lock of a revision, its refusals, its inscription.

The opening, the abandonment and the marking of a revision each lock the revision, judge it, and
inscribe what they did in the journal; this module holds the one lock, the one refusal and the one
inscription, so that they cannot drift apart. It holds likewise the one rule by which a differential
or an own estimate is up to date (``bears_main_counter``), the counter of the main structure it
is judged against (``main_counter``), and the dating of those a write of the main structure puts out
of date (``date_out_of_date``, US-4230).

The current revision of a project is held, besides, before its project is locked (US-1500/L2,
``hold_current_revision``). A write that holds the lock of a project and then writes in its current
revision — the designation of a reference, which refreshes the budgeted amounts of its lines, and
the change of the rate of inflation of the project, which prices them again (EP-07, "Le calcul des
montants") — would take the two locks in the order the marking and the abandonment never take
them: they lock the revision, then the project. Such a write shares the lock of the current
revision first (``FOR SHARE``, which the guard of the revised tables, ``FOR KEY SHARE``, and the
writes of the tree, ``FOR SHARE``, both admit, and which a marking or an abandonment, ``FOR
UPDATE``, waits for), then locks the project: no two locks are ever awaited both ways.

The current revision is read before the project is locked, and read again under its lock. A
revision held by the first call is held again by the second at once (a share taken twice does not
wait). A revision opened between the two reads (``createRevision`` committed after the first read
found no current revision, or a current one marked or abandoned since) is shared only under the
lock of the project, which is the order the marking never takes: a ``markRevision`` that locked
that revision meanwhile waits for the project while this write waits for the revision, and
PostgreSQL aborts one of the two as a deadlock. The window is the time between two reads of one
transaction and needs an opening committed in it. It stays open: a third lock would be one more
order for each caller to keep. The deadlock is refused by its name instead (US-4120): the request
aborted is answered 503 ``WRITE_INTERRUPTED`` (``is_deadlock``, ``api/problems.py``), nothing
written and nothing replayed, the same request sent again going through; a task aborted so is taken
again by the worker (``worker/runner.py``).

The marking and the abandonment read the status of the revision they name before they lock it
(``lock_draft``, US-4120): a marked revision, which a designation locks after the project, is
refused without a lock, and only a draft is locked, then the project, and judged again under both.
"""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from sqlalchemy import select, update

from waterfall.core.projects.interface import (
    lock_project,
    project_code,
    project_facts,
    project_label,
    refuse_while_task_runs,
    require_project_manager,
)
from waterfall.core.revisions.commands import REVISION_DRAFT
from waterfall.core.revisions.tables import DRAFT, STRUCTURE_KINDS, CostStructure, Revision
from waterfall.core.users.interface import inscribed_actor
from waterfall.platform.audit import (
    AuditObject,
    AuditProject,
    AuditRevision,
    Inscription,
    record,
)
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    STATE_FORBIDS_OPERATION,
    ConflictError,
    NotFoundError,
    PreconditionFailedError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import Viewer
    from waterfall.core.revisions.interface.structures import StructureFacts
    from waterfall.platform.audit import Act, AuditAction


# The kind of the main structure of a revision (``StructureKind``), read by the modules of this
# package that cannot import ``structures``, which imports them (#4003); the kinds all derive from
# ``STRUCTURE_KINDS``, the list the table constrains, so that no declaration can drift (#4033).
MAIN, AMENDMENT, RISK, BASE = STRUCTURE_KINDS
# The counter of the main structure a differential copied out of date keeps, and an own estimate
# a change of the reference puts out of date (``put_out_of_date``): below the first version of a
# structure, the main structure never bears it (US-3050).
NEVER_BORNE = 0
# The counter of a structure at its creation, its own or a copy's: every resource is born at 1
# (``LockVersion`` of the contract; E-16, #2542).
FIRST_VERSION = 1
# The key of the session telling that the writes of the main structure under way are those of a
# provision line (``provision_written``).
_PROVISION_WRITTEN = "waterfall.revisions.provision_written"


@contextmanager
def provision_written(session: Session) -> Generator[None]:
    """Tell the counters of the main structure that what is written is a provision line (EP-30).

    Each time the counter of the main structure advances within, the own estimates of the risks of
    its revision that were up to date retain the new counter, in the same statement's transaction:
    the provision line does not change the project the severity is computed on, and the update of a
    risk, which writes its provision again, would otherwise put every other out of date (EP-30, "La
    recomposition, la mise à jour et l'élagage"). Only the write of a provision line is so framed:
    the planning writes its node, the estimate its figures.
    """
    held = session.info.get(_PROVISION_WRITTEN, False)
    session.info[_PROVISION_WRITTEN] = True
    try:
        yield
    finally:
        session.info[_PROVISION_WRITTEN] = held


def writing_provision(session: Session) -> bool:
    """Tell whether what is written of the main structure now is a provision line."""
    return bool(session.info.get(_PROVISION_WRITTEN, False))


def bears_main_counter(row: CostStructure, counter: int | None) -> bool:
    """Tell whether a differential or an own estimate is up to date: the one rule, every reading's.

    Up to date while the main structure of its revision, whose counter is ``counter``, bears
    the counter it retained (``main_lock_version``; US-3050, EP-30).
    """
    return row.main_lock_version == counter


def date_out_of_date(
    session: Session, revision: tuple[UUID, UUID], counter: int, at: datetime
) -> None:
    """Date the structures of a revision that the write of its main structure puts out of date.

    ``revision`` the project and the revision, ``counter`` the counter the main structure has just
    taken, ``at`` the instant of the write. Those not merged that bore the counter before were up
    to date until this write, its first one they do not receive (US-4230): a differential always;
    an own estimate unless the write is a provision line, which carries it over to the new counter
    (``provision_written``). At the writes that follow, none bears ``counter - 1`` any more, and
    the date stays that of the first; the index of the revision's structures serves the statement.
    Called by the one place the counter of a main structure advances (``structures._counted``):
    the only write of the date but the update, which clears it (``rebased_structure``), and the
    copy of a revision, which takes it up (``copy_structures``).
    """
    project_id, revision_id = revision
    kinds = (AMENDMENT,) if writing_provision(session) else (AMENDMENT, RISK)
    session.execute(
        update(CostStructure)
        .where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.kind.in_(kinds),
            CostStructure.is_merged.is_(False),
            CostStructure.main_lock_version == counter - 1,
        )
        .values(out_of_date_since=at)
        .execution_options(synchronize_session=False)
    )
    # The statement does not synchronize the session: a structure of the revision it holds reads
    # its date again, the others being left as they are.
    for held in tuple(session.identity_map.values()):
        if (
            isinstance(held, CostStructure)
            and (held.project_id, held.revision_id) == revision
            and held.kind in kinds
        ):
            session.expire(held, ["out_of_date_since"])


def main_counter(session: Session, project_id: UUID, revision_id: UUID) -> int | None:
    """Give the counter of the main structure of a revision."""
    return session.scalar(
        select(CostStructure.lock_version).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.kind == MAIN,
        )
    )


def refuse(condition: str) -> ConflictError:
    """Refuse an operation a condition forbids (409 ``STATE_FORBIDS_OPERATION``)."""
    return ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": condition})


def found_revision(
    session: Session, revision_id: UUID, project_id: UUID | None = None, *, lock: bool
) -> Revision:
    """Read a revision, of a project if one is named; or refuse (404).

    ``lock`` reads it under the lock, taken ``FOR UPDATE``, not the ``FOR NO KEY UPDATE`` of an
    ``UPDATE`` alone: it excludes the ``FOR KEY SHARE`` under which the guard of a revised table
    reads the revision (#2104). The marking and the abandonment both take it.
    """
    query = select(Revision).where(Revision.id == revision_id)
    if project_id is not None:
        query = query.where(Revision.project_id == project_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    revision = session.scalars(query).first()
    if revision is None:
        raise NotFoundError(NOT_FOUND)
    return revision


def lock_draft(
    session: Session, project_id: UUID, revision_id: UUID, lock_version: int, viewer: Viewer
) -> Revision:
    """Lock the revision a marking or an abandonment names, then its project; judge them; give it.

    In the order of the contract: unknown (404), the writer no project manager of the project any
    more (403, 404), at another counter (412), marked (409 ``revision_draft``). The status is read
    before the revision is locked (US-4120): a marked revision is refused as it was read, without a
    lock, for the designation locks the project, then the marked revisions, and a marking or an
    abandonment that locked one first, then waited for the project, deadlocked with it. Nothing is
    written then, and the refusal is that of a revision read once its designation commits, or
    before. A draft is locked, then its project, and judged again under the two.

    While a background task writes in the project, a marking holds the two: the same is judged
    without a lock, then the task named, neither being asked (``refuse_while_task_runs``, US-5410).
    """

    def earlier() -> None:
        read = found_revision(session, revision_id, project_id, lock=False)
        _judge_draft(session, read, lock_version, viewer)

    refuse_while_task_runs(session, project_id, earlier=earlier)
    return lock_draft_judged(
        session,
        project_id,
        revision_id,
        lambda revision: _judge_draft(session, revision, lock_version, viewer),
    )


def lock_draft_judged(
    session: Session,
    project_id: UUID,
    revision_id: UUID,
    judge: Callable[[Revision], None],
) -> Revision:
    """Lock a draft, then its project, the judgment of the writer being the caller's; give it.

    The status is read first, without a lock (US-4120). ``judge`` refuses what the writer asks of
    a revision, in the order of the contract, and ends by refusing a marked one (409
    ``revision_draft``): it is called on the revision as read, whose refusal, if it is marked, is
    final and takes no lock, then on the draft locked, under the lock of its project.
    """
    read = found_revision(session, revision_id, project_id, lock=False)
    if read.status != DRAFT:
        judge(read)
    revision = found_revision(session, revision_id, project_id, lock=True)
    lock_project(session, project_id)
    judge(revision)
    return revision


def _judge_draft(session: Session, revision: Revision, lock_version: int, viewer: Viewer) -> None:
    """Refuse a revision to mark or to abandon: its writer, then its counter, then its status."""
    require_project_manager(session, revision.project_id, viewer)
    if revision.lock_version != lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": revision.lock_version}
        )
    if revision.status != DRAFT:
        raise refuse(REVISION_DRAFT)


def inscribe_revision(
    session: Session, revision: Revision, action: AuditAction, name: str | None, act: Act
) -> None:
    """Inscribe in the journal what was done to a revision: it, by its name, and its project."""
    code = project_code(session, revision.project_id)
    label = project_label(session, revision.project_id)
    # The journal names a project by its label, and by its code once it has one (#927, #2166).
    named = None if label is None else AuditProject(revision.project_id, code, label)
    audited = AuditObject("revision", revision.id, name)
    actor = inscribed_actor(session, act.author)
    record(session, Inscription(action, actor, audited, act.at, project=named))


def inscribe_structure(
    session: Session,
    project_id: UUID,
    structure: StructureFacts,
    act: Act,
    merged: tuple[UUID, str] | None = None,
) -> None:
    """Inscribe the abandonment of a differential, or its merge: it, its revision, its project.

    ``merged`` the revision a merge marks and the name it marks it under (US-2560/L2): the merge
    is inscribed then (``structure_merge``), the abandonment otherwise, its revision unnamed.
    """
    code = project_code(session, project_id)
    label = project_label(session, project_id)
    named = None if label is None else AuditProject(project_id, code, label)
    revision = AuditRevision(*(merged or (structure.revision_id, None)))
    audited = AuditObject("cost_structure", structure.structure_id, structure.label, revision)
    actor = inscribed_actor(session, act.author)
    action: AuditAction = "structure_abandon" if merged is None else "structure_merge"
    record(session, Inscription(action, actor, audited, act.at, project=named))


def hold_current_revision(session: Session, project_id: UUID) -> UUID | None:
    """Share the lock of the current revision of a project; give it, ``None`` without one; or 404.

    Read again under the lock: a revision marked or abandoned meanwhile is current no more, and
    none is given.
    """
    current = project_facts(session, project_id).current_revision_id
    if current is None:
        return None
    return session.scalar(
        select(Revision.id)
        .where(
            Revision.project_id == project_id,
            Revision.id == current,
            Revision.status == DRAFT,
        )
        .with_for_update(read=True)
    )
