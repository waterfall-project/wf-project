# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The pruning of the own estimates of a revision at its marking (EP-30, US-3070/L4).

A marked revision keeps of the own estimate of a risk only what it designates (decision of the
author of 2026-11-19; EP-30, "L'élagage"): each own estimate whole and up to date is reduced, in
the transaction of the marking, to the nodes it designates against its base, their ancestors and
the ends of its links, what it abandons entering the table of the abandonments; the rest of its
structure is deleted, and its base with its last branch (EP-45), and it names the revision marked,
against whose main structure its differences are exact (``CostStructure.pruned_revision_id``).

What each module keeps and deletes is its part of ``register_prune`` (``prune_parts``): the
planning its tasks and its links, then the estimate its lines, at the stage ``kept``; the planning
deletes the nodes no part kept, and those of the base it was the last branch of, at the stage
``pruned``. Here, the frame: which own estimates are pruned, their locks, what they abandon written,
the base released, the revision named.

Not pruned: an own estimate out of date — after the merge of an amendment, which writes the main
structure and marks in the same operation, every one is — stays whole, with its base, which the
next revision takes up (EP-30, "Le marquage n'élague qu'un devis propre à jour"); one already
pruned keeps the revision it names; one consumed, its risk occurred, is the occurrence's.
"""

from typing import TYPE_CHECKING

from sqlalchemy import select, update

from waterfall.core.revisions.interface.base_sharing import base_left, release_base
from waterfall.core.revisions.interface.bases import branch_base
from waterfall.core.revisions.interface.own_estimates import (
    OwnEstimatePruning,
    locking_order,
    own_estimate_states,
    prune_parts,
    record_abandonments,
)
from waterfall.core.revisions.interface.shared import MAIN
from waterfall.core.revisions.interface.structures import structure_facts
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act


def prune_own_estimates(session: Session, project_id: UUID, revision_id: UUID, act: Act) -> None:
    """Prune each own estimate of a revision being marked that is whole and up to date.

    In the transaction of the marking, the revision locked and still current, before it is marked:
    a marked revision refuses any write of its rows. Each own estimate is locked, then its base,
    then the main structure, the order of every write of its tree (``locking_order``,
    US-3070/L5); the modules registered
    keep and delete their part (``prune_parts``), what it abandons is written, its base deleted, and
    it names the revision. Its counter is left as it is: nothing writes a marked revision again, and
    its copy starts at its own.
    """
    main_id = session.scalar(
        select(CostStructure.id).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.kind == MAIN,
        )
    )
    for state in own_estimate_states(session, project_id, revision_id):
        if state.pruned or state.consumed or not state.up_to_date or main_id is None:
            continue
        base_id = branch_base(session, project_id, state.structure_id)
        if base_id is None:
            continue
        _pruned(session, (project_id, revision_id, state.structure_id), (base_id, main_id), act)
    session.flush()


def prune_consumed_own_estimate(
    session: Session, project_id: UUID, revision_id: UUID, structure_id: UUID, act: Act
) -> None:
    """Prune the own estimate of a risk that has just occurred, to what it designated.

    The occurrence consumes its own estimate in the revision it occurs in, and the revision keeps
    of it only what it designated against its base, as a marking keeps of the others (EP-30,
    "La survenance"; US-3100/L2): the same rule, whichever own estimate, whole and up to
    date as the occurrence required it. Called once the merge is written, under the locks the
    occurrence holds — the own estimate, its base, then the main structure (``locking_order``) —;
    what the merge wrote of the main structure is not read: the rule compares the own estimate to
    its base. An own estimate without a base, already pruned, is left as it is.
    """
    main_id = session.scalar(
        select(CostStructure.id).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.kind == MAIN,
        )
    )
    base_id = branch_base(session, project_id, structure_id)
    if main_id is None or base_id is None:
        return
    _pruned(session, (project_id, revision_id, structure_id), (base_id, main_id), act)
    session.flush()


def _pruned(
    session: Session, own: tuple[UUID, UUID, UUID], held: tuple[UUID, UUID], act: Act
) -> None:
    """Prune one own estimate: ``own`` its project, revision and itself, ``held`` its base and main.

    The structures locked in the order of every write of the tree, the modules registered keep and
    delete their part, what it abandons is written, and it names the revision; its base goes if it
    was its last branch, its nodes deleted by the parts — another branch keeps it (EP-45).
    """
    project_id, revision_id, structure_id = own
    base_id, main_id = held
    for each in locking_order(structure_id, base_id, main_id, own=True):
        structure_facts(session, project_id, each, lock=True, base=True)
    left = base_left(session, project_id, base_id, structure_id)
    pruning = OwnEstimatePruning(
        session, project_id, revision_id, structure_id, base_id, act, base_left=left
    )
    abandoned = prune_parts(pruning)
    record_abandonments(session, own, abandoned, act)
    # It names the revision, then no longer its base, which goes with its last branch (EP-45).
    session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == structure_id)
        .values(pruned=True, pruned_revision_id=revision_id, base_id=None)
        .execution_options(synchronize_session=False)
    )
    release_base(session, project_id, base_id)
    _forget(session, (structure_id, base_id))


def _forget(session: Session, structures: tuple[UUID, UUID]) -> None:
    """Drop from the session the rows of an own estimate pruned and of its base, now stale.

    The statements do not synchronize the session: the own estimate is read again with the revision
    it names, and the base, deleted, is not written back by a flush.
    """
    for held in tuple(session.identity_map.values()):
        if isinstance(held, CostStructure) and held.id in structures:
            session.expunge(held)
