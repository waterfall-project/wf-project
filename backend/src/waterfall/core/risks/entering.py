# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The entry of a risk in the current revision, private to the module (US-2580/L1; US-2590/L1).

What the three writes of a risk in the revision share — the change of its provision, its review,
its deletion — judged in the order of the contract (409 ``STATE_FORBIDS_OPERATION``, H-09): a
terminal project (``project_not_terminal``), a background task that writes in the project
(``no_background_task_running``), a project without a current revision
(``current_revision_exists``: an entry opens none, WF-RIS-0010, #7054, #7611), refused before any
lock and whatever the permissions of the caller (``entered_revision``); then, the risk read in the
revision and the counter it was read at (404, 412), what the command judges of the risk (``Judge``:
its state, its citation, the structure that would bear its line, its own estimate). The
designations, refused on their fields (422), come after, in the write itself: nothing is written
then.

The order of the locks, which every write that touches a risk and its line follows (a deletion, an
import, a write of the own estimate; see ``follow_own_estimate``): the lock of the natures of cost
first, as every write of the tree does (#2615); the revision; the stack of the history of the
writer, which the entry opens (``Held.opened``, US-2590/L2); the own estimate of the risk, for a
write that deletes it; the main structure that bears the line; then the risk, whose counter
advances under it. The counter and the state of the risk are judged under its lock.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.planning.interface import Place
from waterfall.core.revisions.interface import aimed_structure, structure_facts
from waterfall.core.risks.declaring import entered_revision
from waterfall.core.risks.reading import evaluation_of, found_risk
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    NotFoundError,
    PreconditionFailedError,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import Writer
    from waterfall.core.risks.tables import Risk, RiskEvaluation

# What a command judges of the risk, under its lock: the evaluation read, and the revision written
# in. It raises the refusal (409) of the first condition that lacks.
type Judge = Callable[[RiskEvaluation, UUID], None]


@dataclass(frozen=True, slots=True)
class Entered:
    """A risk entered, under its lock: the revision written in, its main structure, the rows."""

    revision_id: UUID
    place: Place
    risk: Risk
    evaluation: RiskEvaluation


@dataclass(frozen=True, slots=True)
class Held:
    """A risk to enter at the counter its caller read, and what the command judges of it.

    ``lock_own_estimate`` takes the own estimate of the risk before the main structure, for the
    write that deletes it. ``opened`` is told the revision written in once it is known and before
    any structure is locked: the entry of the history opens there, which locks the stack of the
    writer between the revision and the structures (US-2590/L2).
    """

    risk_id: UUID
    lock_version: int
    judge: Judge
    lock_own_estimate: bool = False
    opened: Callable[[UUID], None] | None = None


def _judge_held(risk: Risk, lock_version: int) -> None:
    """Judge the counter of the risk read under its lock (412)."""
    if risk.lock_version != lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": risk.lock_version}
        )


def enter(session: Session, project_id: UUID, held: Held, writer: Writer) -> Entered:
    """Enter a risk at the counter read in the current revision of its project, or refuse.

    Every refusal is raised before anything is written; that of a project without a current
    revision, before any lock (``entered_revision``).
    """
    risk_id = held.risk_id
    revision_id = entered_revision(session, project_id, writer.running)
    if held.opened is not None:
        held.opened(revision_id)
    if held.lock_own_estimate:
        # The structure of an evaluation never changes: read before the lock, it is the one the
        # evaluation read under the lock of the risk names.
        pending = evaluation_of(session, project_id, risk_id, revision_id)
        if pending is None:
            raise NotFoundError(NOT_FOUND)
        structure_facts(session, project_id, pending.structure_id, lock=True)
    main = aimed_structure(session, project_id, revision_id, None)
    if main is None:
        raise NotFoundError(NOT_FOUND)
    structure_facts(session, project_id, main, lock=True)
    risk = found_risk(session, project_id, risk_id, lock=True)
    evaluation = evaluation_of(session, project_id, risk_id, revision_id)
    if evaluation is None:
        raise NotFoundError(NOT_FOUND)
    _judge_held(risk, held.lock_version)
    held.judge(evaluation, revision_id)
    return Entered(revision_id, Place(project_id, revision_id, main), risk, evaluation)
