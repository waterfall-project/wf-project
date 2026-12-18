# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The base the branches born of one state of the main structure share: its birth, its death.

Born, never written for one branch, dead with its last branch (EP-45, "Le modèle des branches").

A base is the state of the main structure of its revision at a counter, without its provision
lines (#4008): it bears that counter (``main_lock_version``), and a revision holds one base by
counter at most (``uq_cost_structure_base_counter``, migration ``0078``). Three rules:

- *to be born*: a branch born — a differential opened, the own estimate of a risk declared —,
  updated or recomposed names the base of the counter of its state if the revision has one, and
  else creates it empty, for its caller to copy the main structure into (``shared_base``). A base
  of no counter the main structure bears (``NEVER_BORNE``: the base of an own estimate created again
  out of date, or recomposed out of date) is never shared: it is born each time;
- *never to be written for one branch*: the update of a branch no longer writes its base again, it
  names the base of the counter of the main structure (``rebased_structure``);
- *to die*: a base no branch names any more is deleted in the operation that takes its last branch
  from it (``release_base``) — the abandonment of a differential, the deletion of a risk, the
  pruning of an own estimate, the update —, its nodes deleted before by the planning, which asks
  first whether the branch leaving it is its last (``base_left``). The merge of a differential
  and the occurrence of a risk leave theirs in the revision they mark, which the next one takes up
  only with a branch that names it (``copy_structures``); the abandonment of a revision takes its
  bases with it (``delete_structures``).

The base found is read ``FOR KEY SHARE``, the lock the key of the branch that names it takes: a
release that holds it ``FOR UPDATE`` either judged before and deletes it — the base is then not
found, and is born again — or waits for the birth, and finds the new branch naming it.

Written by US-4880/L2.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import delete, exists, select
from sqlalchemy.orm import aliased

from waterfall.core.revisions.interface.shared import (
    AMENDMENT,
    BASE,
    FIRST_VERSION,
    NEVER_BORNE,
    RISK,
)
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from datetime import date, datetime
    from uuid import UUID

    from sqlalchemy import Exists
    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act


@dataclass(frozen=True, slots=True)
class BaseState:
    """The state of the main structure a base is: its counter, its start, the instant of its dates.

    ``counter`` the counter of the main structure, ``NEVER_BORNE`` for a state it no longer bears;
    ``planning_start_on`` the start the main structure holds, null for a row ``0023`` left so.
    """

    counter: int
    planning_start_on: date | None
    scheduled_at: datetime | None


@dataclass(frozen=True, slots=True)
class SharedBase:
    """The base a branch names: found, or ``born`` empty, for the caller to copy into."""

    base_id: UUID
    born: bool


def shared_base(
    session: Session,
    revision: tuple[UUID, UUID],
    state: BaseState,
    named: tuple[str, Act],
    imposed: UUID | None = None,
) -> SharedBase:
    """Give the base of a state of the main structure of a revision: found, or created empty.

    ``revision`` the project and the revision; ``named`` the label the base takes if it is born —
    its first branch's, which nothing reads — and the act of the birth; ``imposed`` the identifier
    it is born under, drawn without one. To be called under the lock of the main structure, which
    every birth, update and recomposition takes: two of them do not create a base each for one
    counter.
    """
    project_id, revision_id = revision
    if state.counter != NEVER_BORNE:
        found = session.scalar(
            select(CostStructure.id)
            .where(
                CostStructure.project_id == project_id,
                CostStructure.revision_id == revision_id,
                CostStructure.kind == BASE,
                CostStructure.main_lock_version == state.counter,
            )
            .with_for_update(read=True, key_share=True)
        )
        if found is not None:
            return SharedBase(found, born=False)
    label, act = named
    base_id = imposed or new_id()
    session.add(
        CostStructure(
            project_id=project_id,
            id=base_id,
            revision_id=revision_id,
            kind=BASE,
            label=label,
            is_merged=False,
            lineage_id=base_id,
            main_lock_version=state.counter,
            planning_start_on=state.planning_start_on,
            scheduled_at=state.scheduled_at,
            lock_version=FIRST_VERSION,
            created_at=act.at,
            created_by=act.author,
            updated_at=act.at,
            updated_by=act.author,
        )
    )
    # The branch names its base, which is written first.
    session.flush()
    return SharedBase(base_id, born=True)


def _named_by(project_id: UUID, base_id: UUID, but: UUID | None = None) -> Exists:
    """Say that a branch names a base, but the one given."""
    branch = aliased(CostStructure)
    criteria = [
        branch.project_id == project_id,
        branch.base_id == base_id,
        branch.kind.in_((AMENDMENT, RISK)),
    ]
    if but is not None:
        criteria.append(branch.id != but)
    return exists().where(*criteria)


def base_left(session: Session, project_id: UUID, base_id: UUID, branch_id: UUID) -> bool:
    """Tell whether a branch is the last that names a base, which goes when the branch leaves it.

    To be called under the lock of the base, ``FOR UPDATE``: a branch born meanwhile, which names it
    ``FOR KEY SHARE``, is seen.
    """
    return not session.scalar(select(_named_by(project_id, base_id, branch_id)))


def release_base(session: Session, project_id: UUID, base_id: UUID | None) -> None:
    """Delete a base no branch names any more, its nodes deleted; leave one still named.

    Once the branch that left it is deleted or names another base: its last branch gone, the base
    goes in the same operation (EP-45, "mourir"). The rows the session holds of it are dropped.
    """
    if base_id is None:
        return
    gone = session.scalar(
        delete(CostStructure)
        .where(
            CostStructure.project_id == project_id,
            CostStructure.id == base_id,
            CostStructure.kind == BASE,
            ~_named_by(project_id, base_id),
        )
        .returning(CostStructure.id)
        .execution_options(synchronize_session=False)
    )
    if gone is None:
        return
    for held in tuple(session.identity_map.values()):
        if isinstance(held, CostStructure) and held.id == base_id:
            session.expunge(held)
