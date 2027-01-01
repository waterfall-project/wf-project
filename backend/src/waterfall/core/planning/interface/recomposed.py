# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The own estimate of a risk pruned, recomposed (``recomposeCostStructure``; US-3070/L5).

``recompose_own_estimate`` makes it whole again in the current revision (EP-30, "La recomposition,
la mise à jour et l'élagage"), under the lock of the project and of its three structures — the
revision shared first, then the project, then the own estimate, its base and the main structure,
the order of every write of its tree (``locking_order``), its base created under the lock of the
own estimate. Refused (404, then 409, the first condition its command ``recompose`` lacks:
``recomposition_judged``) before the locks and again under them: nothing is written then. The
revisions open it — its base, the own estimate whole again, what it abandoned read —, then the
planning and the estimate do their parts (``register_compose``). It takes no report, no
confirmation and no body; it enters neither the undoable history nor the journal. The main
structure is written only by the replay of its dates, which records its severity and writes its
provision line again (``register_own_estimate_counted``), as any write of it does.

``load_recomposition`` is the same, for the loader of the witness.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

from waterfall.core.planning.writing import (
    Place,
    Writer,
    facts_of,
    hold_before_lock,
    judge_revision,
)
from waterfall.core.projects.interface import lock_project
from waterfall.core.revisions.interface import (
    aimed_structure,
    compose_parts,
    locking_order,
    open_recomposition,
    recomposition_judged,
    structure_facts,
)
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act


def recompose_own_estimate(
    session: Session, place: Place, writer: Writer, nodes: Mapping[UUID, UUID] | None = None
) -> None:
    """Recompose the own estimate of a risk pruned, in the current revision; or refuse.

    Nothing is written if it is refused (404, 409). ``nodes`` the identifier the loader of the
    witness imposes on each node the copy brings into the structure, by lineage; none for the
    service.
    """
    project_id, revision_id, structure_id = place.project_id, place.revision_id, place.structure_id
    asked = (project_id, revision_id, structure_id)
    # Judged before any lock, the background task with it: a marking holds them (US-5410). Judged
    # again under them (``open_recomposition``).
    facts_of(session, place, lock=False)
    recomposition_judged(session, asked, writer.running)
    hold_before_lock(session)
    judge_revision(session, project_id, revision_id, writer.running)
    lock_project(session, project_id)
    main_id = aimed_structure(session, project_id, revision_id, None)
    if main_id is None:
        raise NotFoundError(NOT_FOUND)
    structure_facts(session, project_id, structure_id, lock=True)
    composing = open_recomposition(session, asked, writer.act, writer.running)
    if nodes:
        composing = replace(composing, imposed=nodes)
    for each in locking_order(structure_id, composing.base_id, main_id, own=True):
        structure_facts(session, project_id, each, lock=True, base=True)
    compose_parts(composing)
    # The structures moved by statements: the rows the session read are read again.
    session.expire_all()


def load_recomposition(
    session: Session, place: Place, act: Act, nodes: Mapping[UUID, UUID] | None = None
) -> None:
    """Recompose an own estimate of the witness as ``recompose_own_estimate`` does (US-3070/L5).

    ``nodes`` the identifier the witness imposes on each node the copy brings into the structure,
    by lineage; the others are drawn (US-4890).
    """
    recompose_own_estimate(session, place, Writer(act, None), nodes)
