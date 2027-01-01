# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The lines of an estimate: a line changed, the question the designation asks, the witness's.

``update_line`` writes what is sent of a line at the counter read, in the frame of a write of the
planning — its revision judged, its entry of the history, the lock of its structure (409
``task_not_completed`` on the main structure under a completed task, #1767) — and prices it again
in its transaction (``updateEstimateLine``, US-1490/L3); EP-09 extends it for the remaining to
commit (``setLineRemaining``). ``revisions_with_lines`` answers the designation of a reference,
which revisions bear a line (``register_tasks_and_lines``, ``lines``, WF-CYC-0030);
``load_lines`` writes the lines of a revision of the witness at the identifiers and the instant it
imposes (US-1570); ``create_declared_line`` the line a risk is declared with, under a task of its
own estimate, as a line of the grid is created and outside the history (US-4990).
"""

from typing import TYPE_CHECKING

from waterfall.core.estimate import loading
from waterfall.core.estimate.writing import change_line
from waterfall.core.planning.interface import (
    FacetChange,
    NodeCreation,
    Writer,
    create_line_node,
    revisions_bearing,
    write_facet,
)

if TYPE_CHECKING:
    from collections.abc import Collection
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.entries import LineEntry
    from waterfall.core.estimate.loading import LineLoad
    from waterfall.core.planning.interface import NodesWritten, Place
    from waterfall.platform.audit import Act

LINE = "estimate_line"


def update_line(
    session: Session, place: Place, node_id: UUID, entry: LineEntry, writer: Writer
) -> NodesWritten:
    """Write what is sent of a line at the counter read, priced again (``updateEstimateLine``).

    Refused as a write of the tree is (404, 409, 412), then as the line judges what is sent (422,
    ``entries``), a role changed judged on the hours of its task (``TASK_WITHOUT_WORKING_HOURS``)
    and its rate found (``HOURLY_RATE_MISSING``); nothing is written then. A role changed changes
    the calendar of the task, which is redated with its successors (``rescheduled``), and the lines
    whose amounts move are given back (``reinflated``).
    """
    if entry.lock_version is None:
        msg = "a modification carries the counter it read"
        raise ValueError(msg)
    # The calendar of its role shares a line among the years: that field carries a refusal of the
    # year of consumption (``ConsumptionYearError``, US-4050).
    redating = ("/resource_role_id",) if "resource_role_id" in entry.sent else ()
    change = FacetChange(
        node_id, entry.lock_version, lambda write: change_line(write, entry), entry.sent, redating
    )
    return write_facet(session, place, change, writer)


def create_declared_line(
    session: Session, place: Place, task_id: UUID, entry: LineEntry, writer: Writer
) -> UUID:
    """Create the line a risk is declared with, last under a task of its own estimate; give it.

    An ordinary line of the estimate (``createNode``): judged by the same rules, framed as a write
    of the tree — the structure locked, redated, the lines of its task priced again — and refused
    with the pointers of ``createNode`` (``/estimate_line/…``; ``/parent_id`` for the task, or a
    year its column does not keep), nothing being written then. No entry of the history is kept:
    the declaration of the risk keeps its own, whose undoing takes the line away (US-4990).
    """
    creation = NodeCreation(task_id, None, after_given=False, kind=LINE, facet=entry)
    unrecorded = Writer(writer.act, None, writer.running, holds_revision=True)
    return create_line_node(session, place, creation, unrecorded).nodes[0].node_id


def revisions_with_lines(
    session: Session, project_id: UUID, revision_ids: Collection[UUID]
) -> frozenset[UUID]:
    """Give, of revisions of a project, those that bear a line of estimate (WF-CYC-0030)."""
    return revisions_bearing(session, project_id, revision_ids, LINE)


def load_lines(
    session: Session,
    place: Place,
    lines: tuple[LineLoad, ...],
    act: Act,
    *,
    additive: bool = False,
) -> None:
    """Reconcile a revision just opened with the lines the witness describes, by lineage (US-1570).

    Lines deleted, changed and created at the identifiers and the instant the witness imposes
    (``Act.at``), priced at the rates of the revision on the dates the engine computes.
    ``additive`` adds them to what the structure holds: the own estimate of a risk (US-3070/L3).
    """
    loading.load_lines(session, place, lines, act, additive=additive)
