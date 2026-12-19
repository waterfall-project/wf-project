# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The recomposition of the own estimate of a risk pruned, as the revisions frame it (US-3070/L5).

A marking prunes an own estimate whole and up to date to what it designates, and the next revision
takes it up so (US-3070/L4). The recomposition makes it whole again in the current revision (EP-30,
"La recomposition, la mise à jour et l'élagage"; ``recomposeCostStructure``): its base and its
structure are copied from the main structure of the marked revision it names, priced and dated
again in the current revision; what it designates is laid on its structure by the lineage, and the
engine replayed once. One pruned against its base, out of date at the marking (US-4890), has its
structure copied from that base, which it keeps. Its differences being exact against what it is
copied from, it meets no conflict and changes nothing of what it designates; it enters neither the
undoable history nor the journal.

Here, what the revisions do of it — the rest being the parts of the planning and of the estimate
(``register_compose``), which this module does not import:

- ``recomposition_judged``: the conditions of the command ``recompose``, in its order
  (``recompose_conditions``; 404, then 409), judged before the locks and again under them;
- ``open_recomposition``: under the lock of the own estimate, its base: that of the counter the own
  estimate retains — the counter of the opening of the revision, up to date at it — if another
  branch made it, else created empty, of the start and of the dates' instant of the main structure
  of the current revision, as its birth creates it (``create_own_estimate``, ``shared_base``,
  EP-45); the own estimate whole
  again, naming its base — the marked revision it named cleared —,
  of the start of that main structure, which is its own (WF-RIS-0030); what it abandoned read and
  deleted, the copy leaving it. Its counter of the main structure is left as it is: up to date
  while the main structure of the current revision has not changed since the marked revision, out
  of date otherwise, as the copy of the revision left it (``keep_differential_states``).

The locks are the caller's (``core/planning``), in the order of every write of the tree of an own
estimate: the own estimate, then its base, then the main structure (``locking_order``).

``structure_counter_kept`` gives the loader of the witness the counter of an own estimate back as
it was before its recomposition, which the examples do not count (US-4890/L1).
"""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from sqlalchemy import delete, select, update

from waterfall.core.revisions.commands import recompose_conditions
from waterfall.core.revisions.interface.base_sharing import BaseState, SharedBase, shared_base
from waterfall.core.revisions.interface.own_estimates import (
    OwnEstimateComposing,
    abandonments_of,
    pruned_against,
)
from waterfall.core.revisions.interface.rebasing import judged_structure
from waterfall.core.revisions.interface.shared import MAIN, NEVER_BORNE, refuse
from waterfall.core.revisions.interface.structures import structure_facts
from waterfall.core.revisions.tables import CostStructure, OwnEstimateAbandonment
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from collections.abc import Generator
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act


def recomposition_judged(
    session: Session, structure: tuple[UUID, UUID, UUID], running: UUID | None = None
) -> None:
    """Refuse the recomposition of a structure by the first condition its command lacks.

    ``structure`` is the project, the revision and the structure the path names: 404 for a revision
    or a structure that is not of them, a base included; then 409, ``recompose_conditions``. Only
    the own estimate of a risk not occurred, pruned, in the current revision is recomposed.
    ``running`` the background task that recomposes it, which is not counted: the occurrence that
    opens the revision (EP-30, "La survenance").
    """
    state, _, _ = judged_structure(session, structure, running)
    missing = recompose_conditions(state)
    if missing:
        raise refuse(missing[0])


def open_recomposition(
    session: Session, structure: tuple[UUID, UUID, UUID], act: Act, running: UUID | None = None
) -> OwnEstimateComposing:
    """Judge the recomposition again, give the own estimate its base, make it whole; give it.

    To be called under the lock of the own estimate. The base is found, or created empty for the
    parts to copy into (``OwnEstimateComposing.base_born``); the own estimate no longer names the
    marked revision, and takes the start of the main structure of the current revision; what it
    abandoned is handed to the parts, and deleted. Pruned against its base (US-4890), it keeps it,
    which the parts copy into its structure and do not write.
    """
    project_id, revision_id, structure_id = structure
    recomposition_judged(session, structure, running)
    source = pruned_against(session, project_id, structure_id)
    own = session.scalars(
        select(CostStructure).where(
            CostStructure.project_id == project_id, CostStructure.id == structure_id
        )
    ).one()
    main = _main_of(session, project_id, revision_id)
    if source is None or main is None:
        raise NotFoundError(NOT_FOUND)
    # The start of the main structure as it reads, derived when its column is null: the own
    # estimate's, and its base's, as its birth writes them (``create_own_estimate``).
    start = structure_facts(session, project_id, main.id, lock=False).planning_start_on
    if own.base_id is not None and source[1] == own.base_id:
        # Pruned against its base, which it kept: the copy is of it, and it names it still.
        base = SharedBase(own.base_id, born=False)
    else:
        counter = own.main_lock_version
        # The base of the counter the own estimate retains, if another branch made it (EP-45).
        state = BaseState(NEVER_BORNE if counter is None else counter, start, main.scheduled_at)
        base = shared_base(session, (project_id, revision_id), state, (own.label, act))
    base_id = base.base_id
    session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == structure_id)
        .values(
            pruned=False,
            pruned_revision_id=None,
            base_id=base_id,
            planning_start_on=start,
            updated_at=act.at,
            updated_by=act.author,
        )
        .execution_options(synchronize_session=False)
    )
    abandoned = abandonments_of(session, project_id, structure_id)
    session.execute(
        delete(OwnEstimateAbandonment)
        .where(
            OwnEstimateAbandonment.project_id == project_id,
            OwnEstimateAbandonment.structure_id == structure_id,
        )
        .execution_options(synchronize_session=False)
    )
    # The statements do not synchronize the session: the own estimate is read again, whole.
    session.expire(own)
    return OwnEstimateComposing(
        session, project_id, revision_id, structure_id, base_id, source, abandoned, act, base.born
    )


def _main_of(session: Session, project_id: UUID, revision_id: UUID) -> CostStructure | None:
    """Read the main structure of a revision."""
    return session.scalars(
        select(CostStructure).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.kind == MAIN,
        )
    ).first()


@contextmanager
def structure_counter_kept(
    session: Session, project_id: UUID, structure_id: UUID
) -> Generator[None]:
    """Give the counter of a structure of the witness back as it was before the block (its loader).

    The recomposition of an own estimate pruned against its base by the marking of a merge, which
    the screen makes as it opens its grid, advances it; the examples, which tell the update that
    follows and not the recomposition, do not count it (US-4890/L1).

    Only the loader of the witness uses it: the counter is not given back if the block raises,
    the loader failing then.
    """
    where = (CostStructure.project_id == project_id, CostStructure.id == structure_id)
    counter = session.scalar(select(CostStructure.lock_version).where(*where))
    yield
    if counter is not None:
        session.execute(
            update(CostStructure)
            .where(*where)
            .values(lock_version=counter)
            .execution_options(synchronize_session=False)
        )
        session.expire_all()
