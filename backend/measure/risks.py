# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The merge of a differential and the occurrence of a risk (EP-08, US-2650/L2), rolled back.

``make measure-core`` reads their duration, without an objective (the definition of done of EP-08,
decision of the author of 2026-11-17): the merge of a differential the measure opens itself, one
cell entered in it, merged by the witness loader (``load_merge``) under the version name
``measure``, without a description; the occurrence of an identified risk of the project, its own
estimate merged into the main structure in the mode occurrence (``load_occurrence``; EP-30). Each
is the loader's call, which runs the worker's own merge or occurrence with no report to confirm:
the merge marks the revision and makes it the reference as the worker does, and updates the
differential first if it is out of date. The transaction is rolled back whole: the next measure,
and the other parts, read the witness as it was. Both are broken down (``breakdown.py``, US-5780).
"""

from functools import partial
from typing import TYPE_CHECKING

from measure.breakdown import Operation, measured
from measure.target import MeasureError
from measure.writing import entered_leaf, entry
from waterfall.core.planning.interface import (
    NodeFilters,
    Place,
    Writer,
    list_nodes,
    load_merge,
    open_differential,
    rebase_differential,
    recompose_own_estimate,
    update_task_facet,
)
from waterfall.core.projects.interface import Viewer
from waterfall.core.revisions.interface import (
    OWN_ESTIMATE_UP_TO_DATE,
    OWN_ESTIMATE_WHOLE,
    own_estimate_lacks,
)
from waterfall.core.risks.interface import (
    OccurrenceLoad,
    RiskFilters,
    RiskPage,
    RiskSort,
    list_risks,
    load_occurrence,
)
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from measure.breakdown import Work
    from measure.report import Measure
    from measure.target import Target
    from waterfall.core.risks.interface import RiskView
    from waterfall.platform.database import Database

_LABEL = "measure"
_VERSION = "measure"
_BROUGHT_NOTE = (
    "the own estimate of the risk is brought whole and up to date first when it is not, untimed"
)
_PAGE = RiskPage(limit=100, offset=0)


def _merge(session: Session, *, target: Target) -> Work:
    """Open a differential and enter a duration in it; give its merge into the current one."""
    place = target.place
    act = Act(target.manager_id, utc_now())
    revision = (place.project_id, place.revision_id)
    opened = open_differential(session, revision, _LABEL, Writer(act, None))
    session.flush()
    amendment = Place(place.project_id, place.revision_id, opened)
    leaf = entered_leaf(list_nodes(session, amendment, NodeFilters(kinds=("task",))).items)
    update_task_facet(session, amendment, leaf.node_id, entry(leaf, "duration"), Writer(act, None))
    return partial(load_merge, session, amendment, (_VERSION, None), act)


def _identified(session: Session, target: Target) -> RiskView:
    viewer = Viewer(target.manager_id, ())
    found = list_risks(
        session,
        target.place.project_id,
        (RiskFilters(states=("identified",)), RiskSort(), _PAGE),
        viewer,
    )
    if not found.risks:
        message = "the project has no identified risk the occurrence can be measured on"
        raise MeasureError(message)
    return found.risks[0]


def _brought(session: Session, place: Place, writer: Writer) -> None:
    """Make an own estimate whole and up to date, as its screen does before an occurrence."""
    where = (session, place.project_id, place.structure_id)
    if OWN_ESTIMATE_WHOLE in own_estimate_lacks(*where):
        recompose_own_estimate(session, place, writer)
    if OWN_ESTIMATE_UP_TO_DATE in own_estimate_lacks(*where):
        rebase_differential(session, place, writer, None)


def _occur(session: Session, *, target: Target) -> Work:
    """Find an identified risk of the project; give its occurrence: its own estimate merged.

    An occurrence asks an own estimate whole and up to date: one that is not is brought so first,
    untimed.
    """
    risk = _identified(session, target)
    act = Act(target.manager_id, utc_now())
    project_id, revision_id = target.place.project_id, target.place.revision_id
    _brought(session, Place(project_id, revision_id, risk.structure_id), Writer(act, None))
    return partial(load_occurrence, session, project_id, OccurrenceLoad(risk.risk_id), act)


def measure_merge(
    database: Database, target: Target, runs: int, owner: Database | None = None
) -> tuple[Measure, ...]:
    """Measure the merge of a differential: opened and written in the transaction, then merged."""
    merge = Operation(
        "merge a differential", target.place.project_id, partial(_merge, target=target)
    )
    return measured(database, merge, runs, owner)


def measure_occurrence(
    database: Database, target: Target, runs: int, owner: Database | None = None
) -> tuple[Measure, ...]:
    """Measure the occurrence of an identified risk, its own estimate merged into the main one."""
    occurrence = Operation(
        "occur a risk",
        target.place.project_id,
        partial(_occur, target=target),
        (_BROUGHT_NOTE,),
    )
    return measured(database, occurrence, runs, owner)
