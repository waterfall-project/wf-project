# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The own estimates brought up to date before a marking or a merge, private to the module.

A marked revision no longer changes, and its reserve is frozen when it becomes the reference: the
marking of a revision and the merge of an amendment wait for the own estimate of each risk
identified to be up to date (WF-RIS-0070; EP-30, "Avant un marquage ou la fusion d'un avenant").
The revisions tell the risks so before either writes (``register_before_marking``), in the
transaction of its task, the project locked and the revision current; this module answers.

In the order of the list of the risks (their declaration), for each risk of the revision:

- **identified**: its own estimate pruned and out of date is recomposed
  (``recompose_own_estimate``), then, out of date, updated without a confirmation when its report
  signals nothing (``rebase_unless_signalled``); one whose update keeps a value against the project
  or is refused is named. One up to date, pruned or whole, is not touched.
- **dismissed**: its own estimate whole and out of date is updated as a matter of course, what it
  keeps not presented (``rebase_differential``); refused, it stays out of date, and the marking
  prunes it against its base, as any other out of date (US-4890). A pruned one is not touched: its
  return to the state identified recomposes it.
- **occurred**: its own estimate, consumed, does not count.

Each risk in a savepoint of its own: what an update named, or refused for a dismissed risk, wrote is
taken back, and the next risk is judged on the structures as the others left them. The risks named,
the task fails, ``OWN_ESTIMATES_OUT_OF_DATE`` (409), ``params.risks`` naming each by its identifier
and its label: its transaction takes back every update made before (``BackgroundTaskRef.problem``).
The updates write the provision lines of the main structure, as the screen's do, and leave every
other own estimate up to date as it was (``provision_written``).
"""

from functools import partial
from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.planning.interface import (
    Place,
    Writer,
    rebase_differential,
    rebase_unless_signalled,
    recompose_own_estimate,
)
from waterfall.core.revisions.interface import (
    OWN_ESTIMATE_UP_TO_DATE,
    OWN_ESTIMATE_WHOLE,
    own_estimate_lacks,
)
from waterfall.core.risks.commands import DISMISSED, IDENTIFIED
from waterfall.core.risks.tables import Risk, RiskEvaluation
from waterfall.platform.errors import ConflictError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.orm import Session

    from waterfall.core.revisions.interface import BeforeMarking

OWN_ESTIMATES_OUT_OF_DATE = "OWN_ESTIMATES_OUT_OF_DATE"


def update_own_estimates(before: BeforeMarking) -> None:
    """Bring up to date the own estimates of a revision about to be marked; or refuse (409).

    Refused, ``OWN_ESTIMATES_OUT_OF_DATE``, the risks identified whose update keeps a value or is
    refused named in the order of the list of the risks; the transaction of the task takes back
    what was written.
    """
    session, project_id, revision_id = before.session, before.project_id, before.revision_id
    writer = Writer(before.act, None, before.running)
    held = session.execute(
        select(Risk.id, Risk.label, RiskEvaluation.state, RiskEvaluation.structure_id)
        .join(
            RiskEvaluation,
            (RiskEvaluation.project_id == Risk.project_id) & (RiskEvaluation.risk_id == Risk.id),
        )
        .where(Risk.project_id == project_id, RiskEvaluation.revision_id == revision_id)
        .order_by(Risk.created_at, Risk.id)
    ).all()
    named: list[dict[str, str]] = []
    for risk_id, label, state, structure_id in held:
        place = Place(project_id, revision_id, structure_id)
        if state == IDENTIFIED and not _apart(session, partial(_brought, session, place, writer)):
            named.append({"risk_id": str(risk_id), "label": label})
        elif state == DISMISSED and _lacks(session, place) == (OWN_ESTIMATE_UP_TO_DATE,):
            _apart(session, partial(_forced, session, place, writer))
    if named:
        raise ConflictError(OWN_ESTIMATES_OUT_OF_DATE, {"risks": named})


def _lacks(session: Session, place: Place) -> tuple[str, ...]:
    """Name what the own estimate lacks: whole, then up to date; nothing for one consumed."""
    return own_estimate_lacks(session, place.project_id, place.structure_id)


def _brought(session: Session, place: Place, writer: Writer) -> bool:
    """Make the own estimate of a risk identified up to date; tell whether it is.

    Recomposed when it is pruned and out of date, then updated when it is still out of date and
    its report signals nothing; pruned and up to date, or whole and up to date, it is as it is.
    """
    lacks = _lacks(session, place)
    if OWN_ESTIMATE_UP_TO_DATE not in lacks:
        return True
    if OWN_ESTIMATE_WHOLE in lacks:
        recompose_own_estimate(session, place, writer)
        if OWN_ESTIMATE_UP_TO_DATE not in _lacks(session, place):
            return True
    return rebase_unless_signalled(session, place, writer)


def _forced(session: Session, place: Place, writer: Writer) -> bool:
    """Update the own estimate whole of a risk dismissed, what it keeps not presented."""
    rebase_differential(session, place, writer, None)
    return True


def _apart(session: Session, step: Callable[[], bool]) -> bool:
    """Run a step in a savepoint; keep what it wrote when it tells so, else take it back.

    A reason of the update (422) is a step that tells no: its savepoint is rolled back. Only the
    422 are caught, the 404 and the 409 of ``_held`` are not, on purpose: the project is locked and
    the task of the marking is not counted among those that write (``running``), so none of them
    comes from a step here; one that did would be a defect, not a refusal to name.
    """
    savepoint = session.begin_nested()
    try:
        done = step()
    except UnprocessableError:
        done = False
    if done:
        savepoint.commit()
    else:
        savepoint.rollback()
    # What the savepoint wrote, or took back, moved rows by statements: they are read again.
    session.expire_all()
    return done
