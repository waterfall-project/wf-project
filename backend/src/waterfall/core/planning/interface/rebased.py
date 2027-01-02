# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A differential updated from the main structure (``rebaseCostStructure``; US-3050/L4).

``rebase_differential`` applies the update the report presented (``getStructureRebaseReport``):
what the planning and the estimate find of it, by the same function, written under the lock of the
project and of the three structures — the revision shared first, then the project, then the main
structure, the differential and its base in the order of their identifiers, as every write that
prices the structures of a revision locks them (``revision_structures``). Refused as its report is
(404, then 409, the first condition its command ``rebase`` lacks: ``rebasing_of``), then at the
counters of the confirmation (412, the counter of the differential named, the object the path
names, even when only the main structure moved), then by the first reason of the report (422, its
code and its parameters, as an import refuses): nothing is written then, the reasons being judged
before the first write. The main structure is not written by the update itself; for the own
estimate of a risk, the replay of its dates that ends the update records its severity and writes
its provision line again (``register_own_estimate_counted``), a write that leaves every own
estimate up to date so (EP-30). The update is neither an entry of the history — an entry of the
differential made before it is undone, unless it holds a node the update wrote, which the rule of
conflict refuses by naming it (WF-IHM-0110) — nor of the journal.

``foreseen_rebase`` is the report of the update of an own estimate, computed under the same locks,
which gives besides what a caller reads once the update is applied — the severity and the provision
the risks record — in a savepoint rolled back: by the same function as the update, so that what
the report presents is what is written, nothing kept (EP-30).

``rebase_unless_signalled`` is the update of an own estimate the task of a marking or of a merge
applies without a confirmation, unless its report signals something (US-3090/L3).

``load_rebase`` is the same update without a report to confirm, for the loader of the witness: of
an amendment, or of the own estimate of a risk, the nodes it creates under the identifiers the
witness imposes (US-3150/L1).
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

from waterfall.core.planning.dating import TASK_WITHOUT_WORKING_HOURS
from waterfall.core.planning.writing import (
    Place,
    Writer,
    facts_of,
    hold_before_lock,
    judge_revision,
    refuse_before_lock,
)
from waterfall.core.projects.interface import lock_project
from waterfall.core.revisions.interface import (
    RebaseReport,
    aimed_structure,
    branch_base,
    locking_order,
    rebase_parts,
    rebasing_of,
    structure_facts,
)
from waterfall.platform.database import REPORT_WAIT, bound_lock_waits
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.revisions.interface import StructureRebasing
    from waterfall.platform.audit import Act


def _held(
    session: Session, place: Place, writer: Writer
) -> tuple[StructureRebasing, tuple[int, int]]:
    """Lock the project and the three structures of an update, then judge it under the locks.

    Gives the update and the counters of the main structure and of the differential, read under
    them.
    """
    project_id, revision_id = place.project_id, place.revision_id
    refuse_before_lock(session, project_id, revision_id, writer.running, place)
    hold_before_lock(session)
    facts = facts_of(session, place, lock=False)
    judge_revision(session, project_id, revision_id, writer.running)
    lock_project(session, project_id)
    main_id = aimed_structure(session, project_id, revision_id, None)
    if main_id is None:
        raise NotFoundError(NOT_FOUND)
    base_id = branch_base(session, project_id, place.structure_id)
    for each in locking_order(place.structure_id, base_id, main_id, own=facts.is_own_estimate):
        structure_facts(session, project_id, each, lock=True, base=True)
    asked = (project_id, revision_id, place.structure_id)
    rebasing, main, differential = rebasing_of(
        session, asked, writer.act, applying=False, running=writer.running
    )
    return rebasing, (main.lock_version, differential.lock_version)


def rebase_differential(
    session: Session, place: Place, writer: Writer, counters: tuple[int, int] | None
) -> None:
    """Update a differential from the main structure, at the counters of the report confirmed.

    ``counters`` the counter of the main structure and that of the differential the report read,
    none for the witness's, which confirms no report. Nothing is written if it is refused.
    """
    rebasing, read = _held(session, place, writer)
    if counters is not None and counters != read:
        expected = {"expected_lock_version": read[1]}
        raise PreconditionFailedError(STALE_LOCK_VERSION, expected)
    _applied(session, rebasing)


def _applied(session: Session, rebasing: StructureRebasing) -> None:
    """Apply an update judged under its locks; refuse it by the first reason of its report (422)."""
    refusals = rebase_parts(rebasing).refusals
    if refusals:
        first = refusals[0]
        params = cast("Mapping[str, Any]", first["params"])
        raise UnprocessableError(str(first["code"]), params)
    rebase_parts(replace(rebasing, applying=True))
    # The counters moved by statements: the rows the session read are read again.
    session.expire_all()


def rebase_unless_signalled(session: Session, place: Place, writer: Writer) -> bool:
    """Update an own estimate when its report signals nothing; tell whether it was updated.

    What the task of a marking or of a merge does, without a confirmation (EP-30, "Avant un
    marquage ou la fusion d'un avenant"): under the locks of the update, judged as it is (404,
    409), its report computed by the same function; one that keeps a value or that a reason
    refuses (``RebasePart.signals``) writes nothing. A reason only the application finds — a task
    without a working hour — refuses it as it refuses ``rebase_differential`` (422), for its
    caller to roll back.
    """
    rebasing, _ = _held(session, place, writer)
    if rebase_parts(rebasing).signals:
        return False
    rebase_parts(replace(rebasing, applying=True))
    # The counters moved by statements: the rows the session read are read again.
    session.expire_all()
    return True


def foreseen_rebase[T](
    session: Session, place: Place, act: Act, foresee: Callable[[], T]
) -> tuple[RebaseReport, T | None]:
    """Give the report of an update, and what ``foresee`` reads once it is applied; nothing kept.

    The severity and the provision an own estimate records come from the replay of its dates on
    the project of the day, which prices its lines and no reading can compute without writing
    them: the update is applied by the same function as the application, in a savepoint rolled
    back, so that what the report presents is what is written. The cost is that of the
    application, without its commit: the lock of the project and of the three structures, held for
    the replay, which a reading of the risks (``risks.read``) takes, as a write of the tree would.

    The conditions of the update are judged first, without a lock (``rebasing_of``; 404, 409): a
    report that refuses takes none. Then the locks, their wait bounded (``REPORT_WAIT``: beyond,
    503, the database not letting the reading through in time), the conditions judged again under
    them (``_held``), and, unless a reason refuses the update, the update applied and ``foresee``
    called on what it wrote; the savepoint is rolled back, and the locks it took with it. ``None``
    for what is foreseen when a reason refuses the update, which would write nothing.
    """
    asked = (place.project_id, place.revision_id, place.structure_id)
    rebasing_of(session, asked, act, applying=False)
    bound_lock_waits(session, REPORT_WAIT)
    with session.begin_nested() as nested:
        rebasing, read = _held(session, place, Writer(act, None))
        found = rebase_parts(rebasing)
        seen: T | None = None
        if not found.refusals:
            try:
                rebase_parts(replace(rebasing, applying=True))
            except UnprocessableError as idle:
                # A task without a labour line, on the default calendar emptied, is placed by
                # the replay of the dates only: the refusal is the one the application gives,
                # presented as a reason of the report, as for a task whose roles share no hour
                # (WF-PLA-0010, US-3090).
                if idle.code != TASK_WITHOUT_WORKING_HOURS:
                    raise
                found = replace(
                    found, refusals=(*found.refusals, {"code": idle.code, "params": idle.params})
                )
            else:
                session.expire_all()
                seen = foresee()
        report = RebaseReport(*read, found)
        nested.rollback()
    # What the savepoint wrote is gone: the rows the session read are read again.
    session.expire_all()
    return report, seen


def load_rebase(
    session: Session, place: Place, act: Act, nodes: Mapping[UUID, UUID] | None = None
) -> None:
    """Update a differential from the main structure without a report, for the witness (US-3050).

    As ``rebase_differential`` writes it, the counters not confirmed: a differential that is not
    out of date, or whose update a reason refuses, is refused. ``nodes`` the identifier the witness
    imposes on each node the update creates, by lineage; the others are drawn (US-3150/L1).
    """
    rebasing, _ = _held(session, place, Writer(act, None))
    _applied(session, replace(rebasing, imposed=nodes or {}))
