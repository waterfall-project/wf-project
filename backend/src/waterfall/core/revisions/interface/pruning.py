# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The pruning of the own estimates of a revision at its marking (EP-30, US-3070/L4; EP-45).

A marked revision keeps of the own estimate of a risk only what it designates (decision of the
author of 2026-11-19; EP-30, "L'élagage"): each own estimate whole is reduced, in the transaction
of the marking, to the nodes it designates against its base, their ancestors and the ends of its
links, what it abandons entering the table of the abandonments; the rest of its structure is
deleted. It then names what its differences are exact against (EP-45, "Le modèle des branches"):

- **up to date**, the revision marked, against whose main structure they are exact
  (``CostStructure.pruned_revision_id``): its base no longer named, deleted with its last branch;
- **out of date** — after the merge of an amendment, which writes the main structure and marks in
  the same operation, every one is —, its base, which it keeps and against which alone they are
  exact, the main structure having moved since (US-4890). The next revision takes the base up
  once, with every own estimate that names it, instead of each whole (#6404).

What each module keeps and deletes is its part of ``register_prune`` (``prune_parts``): the
planning its tasks and its links, then the estimate its lines, at the stage ``kept``; the planning
deletes the nodes no part kept, and those of the base it was the last branch of, at the stage
``pruned``. Here, the frame: which own estimates are pruned, their locks, what they abandon written,
the base released or kept, what they are exact against named.

Not pruned: one already pruned keeps what it names; one consumed, its risk occurred, is the
occurrence's.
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
    """Prune each own estimate whole of a revision being marked: up to date or out of date.

    In the transaction of the marking, the revision locked and still current, before it is marked:
    a marked revision refuses any write of its rows. Each own estimate is locked, then its base,
    then the main structure, the order of every write of its tree (``locking_order``,
    US-3070/L5); the modules registered keep and delete their part (``prune_parts``), what it
    abandons is written, and it names the revision, its base deleted with its last branch, when it
    was up to date; out of date, it keeps its base and names it (EP-45). Its counter is left as it
    is: nothing writes a marked revision again, and its copy starts at its own, out of date as it
    was (``keep_differential_states``).
    """
    main_id = session.scalar(
        select(CostStructure.id).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.kind == MAIN,
        )
    )
    for state in own_estimate_states(session, project_id, revision_id):
        if state.pruned or state.consumed or main_id is None:
            continue
        base_id = branch_base(session, project_id, state.structure_id)
        if base_id is None:
            continue
        own = (project_id, revision_id, state.structure_id)
        _pruned(session, own, (base_id, main_id), act, against_base=not state.up_to_date)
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
    session: Session,
    own: tuple[UUID, UUID, UUID],
    held: tuple[UUID, UUID],
    act: Act,
    *,
    against_base: bool = False,
) -> None:
    """Prune one own estimate: ``own`` its project, revision and itself, ``held`` its base and main.

    The structures locked in the order of every write of the tree, the modules registered keep and
    delete their part, what it abandons is written. Up to date, it names the revision, and its base
    goes if it was its last branch, its nodes deleted by the parts — another branch keeps it
    (EP-45). ``against_base``, out of date: it keeps its base, which it names still, the base
    deleted by no part.
    """
    project_id, revision_id, structure_id = own
    base_id, main_id = held
    for each in locking_order(structure_id, base_id, main_id, own=True):
        structure_facts(session, project_id, each, lock=True, base=True)
    left = not against_base and base_left(session, project_id, base_id, structure_id)
    pruning = OwnEstimatePruning(
        session, project_id, revision_id, structure_id, base_id, act, base_left=left
    )
    abandoned = prune_parts(pruning)
    record_abandonments(session, own, abandoned, act)
    named = (
        {"pruned_revision_id": None}
        if against_base
        else {"pruned_revision_id": revision_id, "base_id": None}
    )
    session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == structure_id)
        .values(pruned=True, **named)
        .execution_options(synchronize_session=False)
    )
    if not against_base:
        # It names the revision, then no longer its base, which goes with its last branch (EP-45).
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
