# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The own estimate of a risk made whole and up to date in the revision a write opens (US-3070/L5).

The occurrence of a risk, and its review that leaves it identified, ask for an own estimate whole
and up to date (WF-RIS-0070); the screen recomposes and updates it first. Without a current
revision, it cannot: the own estimate of the last marked revision is pruned by its marking, or out
of date, and the recomposition is refused on a marked revision (``revision_draft``). The write that
opens the revision by copy makes it so itself, in the revision it opens, before it writes (EP-30,
"La survenance", decision of the author of 2026-12-03 on #4587): the own estimate recomposed if it
is pruned (``recompose_own_estimate``), then updated if it is out of date (``rebase_differential``,
no report confirmed). A refusal of either — a reason of the update (422), a condition (409) — is
the write's: it fails whole, and its transaction takes back the revision it opened with the rest.
"""

from typing import TYPE_CHECKING

from waterfall.core.planning.interface import Place, rebase_differential, recompose_own_estimate
from waterfall.core.revisions.interface import (
    OWN_ESTIMATE_UP_TO_DATE,
    OWN_ESTIMATE_WHOLE,
    own_estimate_lacks,
)
from waterfall.core.risks.reading import evaluation_of
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import Writer


def prepare_own_estimate(session: Session, risk: tuple[UUID, UUID, UUID], writer: Writer) -> None:
    """Recompose, then update, the own estimate of a risk in the revision just opened by copy.

    ``risk`` the project, the risk and the revision opened. Each step only if the own estimate
    lacks it; nothing for one whole and up to date. Under the locks each step takes, in the order
    of every write of the tree of an own estimate (``locking_order``).
    """
    project_id, risk_id, revision_id = risk
    opened = evaluation_of(session, project_id, risk_id, revision_id)
    if opened is None:
        raise NotFoundError(NOT_FOUND)
    structure_id = opened.structure_id
    held = Place(project_id, revision_id, structure_id)
    if OWN_ESTIMATE_WHOLE in own_estimate_lacks(session, project_id, structure_id):
        recompose_own_estimate(session, held, writer)
    if OWN_ESTIMATE_UP_TO_DATE in own_estimate_lacks(session, project_id, structure_id):
        rebase_differential(session, held, writer, None)
