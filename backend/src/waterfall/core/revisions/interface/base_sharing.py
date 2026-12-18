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

A base an amendment and an own estimate share splits before a change of the reference replays it
(``split_base``, #6737): the change replays the amendments and their base, and leaves the own
estimates and theirs to their update (``left_to_update``, #5083). The own estimates keep the base as
it is, at a counter the main structure never bears, and the amendments name a copy of it, born at
its counter, which the change replays with them.

Written by US-4880/L2.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import delete, exists, select, update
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

    from sqlalchemy import ColumnElement, Exists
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


# --- The base an amendment and an own estimate share, split before a change of the reference ------


def named_by_amendment(base: type[CostStructure]) -> ColumnElement[bool]:
    """Say of a base that an amendment not merged names it: a change of the reference replays it.

    ``base`` the entity, or an alias of it, the condition is written on.
    """
    amendment = aliased(CostStructure)
    return (
        select(amendment.id)
        .where(
            amendment.project_id == base.project_id,
            amendment.base_id == base.id,
            amendment.kind == AMENDMENT,
            amendment.is_merged.is_(False),
        )
        .exists()
    )


def bases_to_split(session: Session, revision: tuple[UUID, UUID] | None) -> frozenset[UUID]:
    """Give the bases an amendment not merged and an own estimate not consumed both name.

    Those of a revision, its project and itself; or of every revision, ``revision`` none: what a
    change of the reference that sweeps the current revisions splits as it reaches them.
    """
    own = aliased(CostStructure)
    query = select(CostStructure.id).where(
        CostStructure.kind == BASE,
        named_by_amendment(CostStructure),
        select(own.id)
        .where(
            own.project_id == CostStructure.project_id,
            own.base_id == CostStructure.id,
            own.kind == RISK,
            own.is_merged.is_(False),
        )
        .exists(),
    )
    if revision is not None:
        query = query.where(
            CostStructure.project_id == revision[0], CostStructure.revision_id == revision[1]
        )
    return frozenset(session.scalars(query))


@dataclass(frozen=True, slots=True)
class BaseNamers:
    """Who names a base: an amendment not merged, an own estimate not consumed."""

    amendment: bool
    own_estimate: bool

    @property
    def to_split(self) -> bool:
        """Tell whether a change of the reference splits the base before it replays it (#6737)."""
        return self.amendment and self.own_estimate

    @property
    def left(self) -> bool:
        """Tell whether a change of the reference leaves the base to the update (#5083)."""
        return self.own_estimate and not self.amendment


def base_namers(session: Session, project_id: UUID, base_id: UUID) -> BaseNamers:
    """Tell who names a base, read under its lock: what a sweep of the current revisions judges.

    The sweep lists its structures before it locks them (``current_structures``): a base it listed
    is judged again once locked, a branch born or gone meanwhile seen (``split_base``).
    """
    kinds = frozenset(
        session.scalars(
            select(CostStructure.kind)
            .where(
                CostStructure.project_id == project_id,
                CostStructure.base_id == base_id,
                CostStructure.kind.in_((AMENDMENT, RISK)),
                CostStructure.is_merged.is_(False),
            )
            .distinct()
        )
    )
    return BaseNamers(AMENDMENT in kinds, RISK in kinds)


@dataclass(frozen=True, slots=True)
class SplitBase:
    """A base split: ``kept`` the own estimates', ``copy`` born empty for the amendments to name.

    ``revision`` the project and the revision of both, for the planning to copy ``kept`` into
    ``copy``.
    """

    revision: tuple[UUID, UUID]
    kept: UUID
    copy: UUID


def split_base(session: Session, project_id: UUID, base_id: UUID, at: datetime) -> SplitBase:
    """Split a base an amendment and an own estimate share; give the copy, for the planning to fill.

    Before a change of the reference — a rate, the rate of inflation, the units of duration, a
    calendar — replays the base for its amendments, which would leave the own estimates naming it
    read against a base their update did not price (#6737, #5083). The own estimates keep the base,
    its counter ``NEVER_BORNE``: no branch born later takes it, as a base an own estimate put out of
    date names (``put_out_of_date``). The amendments name a copy, born under the counter, the start
    and the instant of its dates, which the change replays with them. To be called under the lock of
    the base, ``FOR UPDATE``: a branch born meanwhile names it ``FOR KEY SHARE``, and the counter is
    freed before the copy takes it (``uq_cost_structure_base_counter``).
    """
    base = session.execute(
        select(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == base_id)
        .execution_options(populate_existing=True)
    ).scalar_one()
    revision_id, counter, label = base.revision_id, base.main_lock_version, base.label
    start, scheduled_at = base.planning_start_on, base.scheduled_at
    session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == base_id)
        .values(main_lock_version=NEVER_BORNE)
        .execution_options(synchronize_session=False)
    )
    session.expire(base, ["main_lock_version"])
    copy_id = new_id()
    session.add(
        CostStructure(
            project_id=project_id,
            id=copy_id,
            revision_id=revision_id,
            kind=BASE,
            label=label,
            is_merged=False,
            lineage_id=copy_id,
            main_lock_version=counter,
            planning_start_on=start,
            scheduled_at=scheduled_at,
            lock_version=FIRST_VERSION,
            created_at=at,
            created_by=None,
            updated_at=at,
            updated_by=None,
        )
    )
    # The amendments name the copy, which is written first.
    session.flush()
    session.execute(
        update(CostStructure)
        .where(
            CostStructure.project_id == project_id,
            CostStructure.base_id == base_id,
            CostStructure.kind == AMENDMENT,
            CostStructure.is_merged.is_(False),
        )
        .values(base_id=copy_id)
        .execution_options(synchronize_session=False)
    )
    # The statement does not synchronize the session: an amendment it holds reads its base again.
    for held in tuple(session.identity_map.values()):
        if isinstance(held, CostStructure) and held.kind == AMENDMENT:
            session.expire(held, ["base_id"])
    return SplitBase((project_id, revision_id), base_id, copy_id)
