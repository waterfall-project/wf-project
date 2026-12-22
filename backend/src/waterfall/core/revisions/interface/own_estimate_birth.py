# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The own estimate of a risk born whole, naming its base.

The declaration of a risk creates its own estimate as a differential of the main structure (EP-30,
"La recomposition, la mise à jour et l'élagage"): the structure, of the start and of the dates of
the main structure, keeping the counter of the main structure read, and naming the base of that
counter, shared with the branches born of the same state (``create_own_estimate``, EP-45); the
planning copies the main structure into it, and into its base if it is born with it
(``open_own_estimate``). The loader of the witness brings it up to date by its update, as the
service does (US-3150/L1).

Written by US-3070/L3; moved out of ``structures``, which a source file of a thousand lines stops.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.revisions.interface.base_sharing import BaseState, SharedBase, shared_base
from waterfall.core.revisions.interface.shared import BASE, FIRST_VERSION, NEVER_BORNE, RISK
from waterfall.core.revisions.interface.structures import OpenedDifferential
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from datetime import date
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.revisions.interface.structures import StructureFacts
    from waterfall.platform.audit import Act


@dataclass(frozen=True, slots=True)
class OwnEstimateKept:
    """An own estimate created under an identifier given: the witness's, or one created again.

    ``structure_id`` its identifier; ``planning_start_on`` and ``main_lock_version`` the start and
    the counter of the main structure it kept, which the undoing of the deletion of its risk, or
    the redoing of its declaration, gives back (US-2590/L2), none to take the main structure's;
    ``base_id`` the identifier of its base, which the nodes kept of it name, none to draw it.
    """

    structure_id: UUID
    planning_start_on: date | None = None
    main_lock_version: int | None = None
    base_id: UUID | None = None


def create_own_estimate(
    session: Session,
    revision: tuple[UUID, UUID],
    risk: tuple[UUID, str],
    born: tuple[StructureFacts, OwnEstimateKept | None],
    act: Act,
) -> OpenedDifferential:
    """Create the structure of the own estimate of a risk, naming its base, without nodes (EP-30).

    ``revision`` is the project and its current revision, ``risk`` the risk and its label, ``born``
    the facts of the main structure, read under its lock, and what the creation keeps. The own
    estimate is born whole, a differential of the main structure (EP-30, "Les états d'un devis
    propre"): the planning copies the nodes of the main structure into it, and into its base if the
    base is born with it, once they exist (``open_own_estimate``). It starts its planning on the day
    the main structure does (WF-RIS-0030), and holds its dates as it computed them; it keeps the
    counter of the main structure read, up to date while the main structure bears it, and names the
    base of that counter, another branch's or born with it (``shared_base``, EP-45).

    ``kept`` the identifier of an own estimate the witness imposes, or of one deleted with its risk,
    which the undoing of the deletion, or the redoing of the declaration, creates again
    (US-2590/L2), its start and its counter with it. Its base, if another branch still names it, is
    named again as it is; else the base of its counter, born under its identifier if the revision
    has none — out of date, a base of its own, born again.
    """
    (project_id, revision_id), (risk_id, label), (main, kept) = revision, risk, born
    structure_id = new_id() if kept is None else kept.structure_id
    start = main.planning_start_on
    counter = main.lock_version
    if kept is not None:
        start = kept.planning_start_on or start
        counter = counter if kept.main_lock_version is None else kept.main_lock_version
    imposed = None if kept is None else kept.base_id
    held = None if imposed is None else _held_base(session, (project_id, revision_id), imposed)
    if held is not None:
        base = SharedBase(held, born=False)
    else:
        state = BaseState(
            counter if counter == main.lock_version else NEVER_BORNE, start, main.scheduled_at
        )
        base = shared_base(session, (project_id, revision_id), state, (label, act), imposed)
    session.add(
        CostStructure(
            project_id=project_id,
            id=structure_id,
            revision_id=revision_id,
            kind=RISK,
            label=label,
            is_merged=False,
            lineage_id=structure_id,
            risk_id=risk_id,
            base_id=base.base_id,
            main_lock_version=counter,
            planning_start_on=start,
            scheduled_at=main.scheduled_at,
            lock_version=FIRST_VERSION,
            created_at=act.at,
            created_by=act.author,
            updated_at=act.at,
            updated_by=act.author,
        )
    )
    session.flush()
    return OpenedDifferential(structure_id, base.base_id, base.born)


def _held_base(session: Session, revision: tuple[UUID, UUID], base_id: UUID) -> UUID | None:
    """Give a base of a revision that still exists, read ``FOR KEY SHARE`` as in ``shared_base``."""
    project_id, revision_id = revision
    return session.scalar(
        select(CostStructure.id)
        .where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.id == base_id,
            CostStructure.kind == BASE,
        )
        .with_for_update(read=True, key_share=True)
    )
