# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What prices a current revision again outside a write of its tree, private to the module.

Three changes beside the tree move the amounts of the lines of a current revision (EP-07, "Le
calcul des montants"), each in its own transaction, under the lock of each structure it prices:

- the designation of a reference (``refresh_budgeted``, by ``register_designation``): the budgeted
  amount of each line of the current revision becomes that of the line of the same lineage in the
  new reference, nought without one (WF-DEV-0020, WF-REV-0070);
- a new rate of inflation of the project (``reinflate_project``, by ``register_estimate_facts``,
  ``updateProject``): its current revision is priced again (WF-PRJ-0040) — a marked one keeps the
  rate of its marking, and its amounts;
- a rate of the reference written for a category of labour and a year (``reprice_after_rate``, by
  ``register_employment``, ``setHourlyRate``, ``deleteHourlyRate``): each current revision of that
  year whose lines of the category are priced at the rate written, keeping none of its own, is
  priced again (WF-REF-0050); one that keeps a rate is not, and a marked one keeps the rates of its
  marking. The own rate of an activity set, corrected or removed prices those of the projects of the
  activity; the default rate, those of the projects without one and of the projects whose activity
  has no own rate for the category and the year (``follows_rate``, WF-REF-0210).

The last two leave the own estimates of the risks and their bases as they are: each is put out of
date, as a re-estimate of the main structure does, its severity and its provision unchanged, and
its update prices it again (``reprice_revision``, ``own_estimates``; WF-PRJ-0040, #5083).

The order of the locks, one for every write of the service, so that no two are ever awaited both
ways (#2104, #2615):

1. the lock of the natures of cost (``NATURES_LOCK``), for a rate written: ``setHourlyRate`` takes
   it before anything else, and no path that holds the lock of a revision or of a structure takes
   it after;
2. the current revision, shared (``FOR SHARE``): a rate written reads the current revisions so
   (``current_structures``), the designation, the change of the rate of inflation and the writing
   of the work breakdown share it before they lock the project (``hold_current_revision``, #3654),
   as a write of the tree does before its structure; the marking and the abandonment, which lock
   it ``FOR UPDATE``, wait for it, or are waited for;
3. the project, for the designation, the change of the rate of inflation and the writing of the
   work breakdown, after the revision — the order of the marking and of the abandonment;
4. each structure of the revision, ``FOR UPDATE``, in the order of its identifier, the revisions in
   the order of their project: the lines are read under it, then priced.

Written by US-1500/L2; the own estimates left to their update by US-3090/L4; the rates of the
activities by US-4160/L1.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.cost_settings.interface import activities_rated
from waterfall.core.estimate.keeping import reprice_revision
from waterfall.core.estimate.reading import budgeted_of, rows_of
from waterfall.core.estimate.tables import RevisionRate
from waterfall.core.estimate.writing import write_budgeted
from waterfall.core.planning.interface import lines_of_revision, refused_at, revision_lines
from waterfall.core.projects.interface import project_facts
from waterfall.core.revisions.interface import (
    current_structures,
    hold_current_revision,
    revision_structures,
    structure_facts,
)

if TYPE_CHECKING:
    from collections.abc import Collection
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.cost_settings.interface import RateWritten
    from waterfall.core.estimate.tables import EstimateLine
    from waterfall.core.revisions.interface import ReferenceDesignated

NOUGHT = Decimal("0.00")


def refresh_budgeted(designation: ReferenceDesignated) -> None:
    """Give the lines of the current revision the budgeted amount of their lineage in the reference.

    In the transaction of the designation, the current revision held before the project: its
    structures locked, its lines read under the locks, then written where the amount moves. A
    budgeted amount is computed by the server: it advances no counter. The lines of every structure
    are written, the bases of the differentials included, as the other figures of a line priced
    again (``reprice_revision``): a base left behind would make the lines of its differential read
    modified against it (US-3050). The reference is read on its main structure, which alone says
    what it holds of a lineage (``lines_of_revision``).
    """
    session, project_id = designation.session, designation.project_id
    current = project_facts(session, project_id).current_revision_id
    if current is None:
        return
    for structure_id in revision_structures(session, project_id, current):
        structure_facts(session, project_id, structure_id, lock=True, base=True)
    # Read under the locks: a line created meanwhile is there, a line deleted is not.
    lineages = revision_lines(session, project_id, current, bases=True)
    reference = lines_of_revision(session, project_id, designation.revision_id)
    budgets = {
        line.node_id: budgeted_of(line)
        for line in rows_of(session, project_id, list(reference.values()))
    }
    moved: list[tuple[EstimateLine, Decimal]] = []
    for line in rows_of(session, project_id, list(lineages)):
        node = reference.get(lineages[line.node_id])
        budgeted = NOUGHT if node is None else budgets.get(node, NOUGHT)
        if line.budgeted_amount != budgeted:
            moved.append((line, budgeted))
    write_budgeted(session, project_id, moved)
    session.flush()


def hold_revision(session: Session, project_id: UUID) -> None:
    """Share the lock of the current revision of a project, before its project is locked."""
    hold_current_revision(session, project_id)


def reinflate_project(session: Session, project_id: UUID, at: datetime) -> None:
    """Price the current revision of a project again, its rate of inflation changed (WF-PRJ-0040).

    Under the lock of the project, the revision held before it (``hold_revision``); a revision
    opened since is held here. Each structure that holds a line is replayed, its dates' instant
    moved on to ``at``.
    """
    current = hold_current_revision(session, project_id)
    if current is not None:
        with refused_at(("/inflation_rate",)):
            reprice_revision(session, (project_id, current), at, own_estimates=False)


def follows_rate(written: UUID | None, carried: UUID | None, rated: Collection[UUID]) -> bool:
    """Tell whether a project is priced at a rate just written for a category and a year.

    ``written`` is the activity whose own rate was written or removed, ``None`` for the default
    rate; ``carried`` the activity of the project, ``None`` without one; ``rated`` the activities
    that bear an own rate for the category and the year. An own rate prices the projects of its
    activity alone; the default rate, the projects without an activity and those whose activity
    bears no own rate for the category and the year (WF-REF-0210).
    """
    if written is not None:
        return carried == written
    return carried is None or carried not in rated


def reprice_after_rate(session: Session, written: RateWritten) -> None:
    """Price again the current revisions a rate of the reference just written or removed changes.

    Those of the year of the rate whose project is priced at it (``follows_rate``) and whose lines
    of the category keep no rate of their own: those of the year alone are read ``FOR SHARE`` (the
    year is judged in the query) after the lock of the natures, then priced under the lock of each
    structure. The own rates of the category and the year are read under the lock of the natures,
    which every rate written holds. The employment of the category is judged under the locks, not
    before: a line created meanwhile would escape a judgement made without them. The rates kept
    (``RevisionRate``) are read once the revision is shared: they are inserted by the copy that
    opens a revision (``keep_rates``, not seen before its commit) and by the marking, deleted at its
    abandon (``close_rates``): the last two hold it ``FOR UPDATE``, which the share waits for; the
    acceptance of a proposal changes an amount, never the presence.
    """
    rated: frozenset[UUID] = (
        activities_rated(session, written.cost_category_id, written.year)
        if written.activity_id is None
        else frozenset()
    )
    revisions: dict[UUID, UUID] = {}
    for each in current_structures(session, lock=True, reference_year=written.year):
        revisions.setdefault(each.revision_id, each.project_id)
    for revision_id, project_id in revisions.items():
        # TODO(#5806): the activity of the project, which US-4170/L1 gives the projects.
        if not follows_rate(written.activity_id, None, rated):
            continue
        kept = session.scalar(
            select(RevisionRate.id).where(
                RevisionRate.project_id == project_id,
                RevisionRate.revision_id == revision_id,
                RevisionRate.cost_category_id == written.cost_category_id,
            )
        )
        if kept is None:
            with refused_at(("/amount",)):
                reprice_revision(
                    session,
                    (project_id, revision_id),
                    written.at,
                    {written.cost_category_id},
                    own_estimates=False,
                )
