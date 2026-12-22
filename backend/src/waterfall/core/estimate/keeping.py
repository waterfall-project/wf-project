# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The rates a revision keeps, their proposal and their update, private to the module (US-1500).

A current revision follows the reference for its roles, its calendars and its categories, and
keeps its rates alone (``revision_rate``; EP-07, "L'instantané et les taux"). The first revision of
a project keeps none: its lines are priced at the rates of the reference for its year. A revision
opened from a marked one keeps, for each category of labour the lines of its source employ, the rate
its source was priced at — kept, or that of the reference for the year of the source —: copied at
an equal year (``reference``), projected by the rate of inflation of the project up to its own year
otherwise (``projected``), and replaced by the rate of the reference for its year for each category
that has one when its creation accepts the update (``RevisionCreate.apply_rate_update``); its lines
are then priced again (WF-REV-0010, WF-REV-0060).

The proposal of a current revision (``getRateUpdateProposal``) lists each category of labour its
lines employ whose rate is projected: the rate projected, beside the rate of the reference for the
year of the revision (``reference_rate``) or, without one, the rate projected again
(``inflated_previous``). The update (``applyRateUpdate``) keeps the rate of the reference for each
category accepted that has one (``reference_rate``), as of the reference, and prices again the
lines that employ it; a category accepted without one keeps its rate projected, and stays proposed,
so that the rate of the year, once entered in the reference, is proposed still (#2619, option 2); a
category the proposal does not present is refused (422 ``UNKNOWN_COST_CATEGORY`` on its rank,
#1756). A marked revision
proposes nothing: it keeps the rates it was priced at (WF-REF-0130).

A rate projected is rounded to the cent, a half going away from zero, as the contract rounds every
amount the server computes, a projected amount included (``Money``).

The unit disbursement of a line is projected as a rate kept is (``projected_rate``), when the
revision opened moves the year of reference: with the copy of the lines, which knows them
(``copying``, US-4060).

A change of the activity of a project prices nothing again (WF-PRJ-0100, US-4180): the current
revision keeps, for each category of labour its lines employ, the rate it is priced at
(``keep_left_rates``) — a rate kept as of the reference, and the rate of the activity left for each
category it kept none of, as ``previous_activity`` —, and keeps the activity left beside them
(``Revision.activity_*``, written by the first change and left by the next ones while such a rate
stays, #6028). The proposal presents these rates as the projected ones, against the rates of the
activity of the project for the year of the revision — one presentation when the year moves too —,
a category without one keeping its rate unlisted; it names the activity left and the new one
(``ActivityChange``) while one of them is presented and the activity of the project is not the one
left. A revision opened from a marked one copies, at an equal year, the rates of a source that
keeps another activity than its project's as ``previous_activity``, and the activity with them.
The activity kept is cleared once no rate is kept from it: its last category accepted.
"""

from dataclasses import dataclass
from decimal import Decimal, localcontext
from typing import TYPE_CHECKING

from sqlalchemy import delete, insert, select

from waterfall.core.cost_settings.interface import category_labels, resolved_rates
from waterfall.core.estimate.costing import held_rates
from waterfall.core.estimate.pricing import inflation_factor, round_to_cent
from waterfall.core.estimate.tables import EstimateLine, RevisionRate
from waterfall.core.planning.interface import (
    Holding,
    refused_at,
    reschedule,
    revision_line_nodes,
    revision_lines,
    split_shared_bases,
    structure_line_nodes,
    structures_of,
)
from waterfall.core.projects.interface import project_facts
from waterfall.core.revisions.interface import (
    RatesToUpdate,
    bases_to_split,
    keep_activity,
    kept_activity,
    left_to_update_in,
    named_activity,
    put_out_of_date,
    reference_year_of,
    revision_rating,
    revision_structures,
    seize_current_revision,
    structure_facts,
    update_rates,
)
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, UnprocessableError
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import ActivityShift
    from waterfall.core.revisions.interface import (
        KeptActivity,
        RevisionClosing,
        RevisionCopy,
        RevisionRating,
    )
    from waterfall.platform.audit import Act

REFERENCE = "reference"
PROJECTED = "projected"
PREVIOUS_ACTIVITY = "previous_activity"
# The origins of the rates a proposal presents: projected from the year of the source, or kept from
# an activity the project left.
PROPOSED = (PROJECTED, PREVIOUS_ACTIVITY)
REFERENCE_RATE = "reference_rate"
INFLATED_PREVIOUS = "inflated_previous"
UNKNOWN_COST_CATEGORY = "UNKNOWN_COST_CATEGORY"
# The field of ``applyRateUpdate`` that names the categories accepted.
CATEGORIES = "/cost_category_ids"
# The precision a projection is computed at, before its rounding to the cent.
PRECISION = 60


@dataclass(frozen=True, slots=True)
class ProposedRate:
    """A category the proposal presents: its rate projected, the rate proposed and where it is from.

    ``source`` is ``reference_rate`` when the reference rates the category for the year of the
    revision, ``inflated_previous`` otherwise, the rate proposed being then the rate projected.
    """

    cost_category_id: UUID
    label: str
    previous_amount: Decimal
    proposed_amount: Decimal
    source: str


@dataclass(frozen=True, slots=True)
class ActivityChange:
    """The activity a proposal follows the change of: the one left and the project's, none for none.

    Never both none: a proposal that follows no change names none (``RateProposal``).
    """

    previous: KeptActivity | None
    current: KeptActivity | None


@dataclass(frozen=True, slots=True)
class RateProposal:
    """The proposal of the rates of a revision: its year of reference, and the categories shown.

    ``activity_change`` the change of activity it follows, none for a change of year alone.
    """

    target_year: int
    categories: tuple[ProposedRate, ...]
    activity_change: ActivityChange | None = None


@dataclass(frozen=True, slots=True)
class RateUpdate:
    """An update of the rates sent: the revision, the counter read, the categories accepted."""

    revision_id: UUID
    lock_version: int
    cost_category_ids: tuple[UUID, ...]


def projected_rate(amount: Decimal, inflation_rate: Decimal, years: tuple[int, int]) -> Decimal:
    """Project a rate from a year to another, once a year elapsed; rounded to the cent (Money).

    ``years`` is the year of the rate and the year it is projected to.
    """
    with localcontext() as context:
        context.prec = PRECISION
        projected = amount * inflation_factor(inflation_rate, *years)
        return round_to_cent(projected)


def labour_categories(session: Session, project_id: UUID, revision_id: UUID) -> frozenset[UUID]:
    """Give the categories the labour lines of a revision employ, its bases left out (US-3050).

    One statement, which joins the lines of the revision (``revision_line_nodes``): their nodes
    listed and sent back cost each reading of a revision a third of a second on the witness, its
    own estimates whole (US-3070/L3b, #4912).
    """
    held = revision_line_nodes(project_id, revision_id)
    return frozenset(
        session.scalars(
            select(EstimateLine.cost_category_id)
            .join(held, held.c.node_id == EstimateLine.node_id)
            .where(
                EstimateLine.project_id == project_id,
                EstimateLine.resource_role_id.is_not(None),
            )
            .distinct()
        )
    )


def reprice_revision(
    session: Session,
    revision: tuple[UUID, UUID],
    at: datetime,
    categories: Collection[UUID] | None = None,
    *,
    own_estimates: bool = True,
) -> None:
    """Price again the lines of a revision, of the categories named or all; each structure locked.

    ``revision`` is its project and itself. Each structure is replayed in the order of its
    identifier, its dates' instant moved on to ``at``, the lines named priced again on the dates of
    their tasks, whether these moved or not (``Holding.repriced``), as a write of the tree does.
    Only the structures that hold such a line are replayed: another keeps its counter and dates.
    Every structure of the revision is locked first, in the order of its identifier, and the lines
    are read under the locks: a line a write of the tree created meanwhile, under a task that had
    none of the category, is priced again with the others. The structures are read again after the
    locks, and those a ``createCostStructure`` (which holds the revision ``FOR SHARE`` alone) added
    meanwhile locked in their turn, until the list and the structures that bear the lines read are
    all held: ``reschedule`` locks the structures of the lines, but after they are read. A structure
    of a line that the list lacks is locked too, so that each pass progresses or stops. The order of
    the identifiers holds within a pass only: a structure created between two passes may bear a
    lower identifier than one held, so a deadlock is possible only with a writer that locks several
    structures, and PostgreSQL detects it.

    The lines of every structure are priced, the bases of the differentials included (US-3050): a
    base that did not follow the rates and the inflation would make the lines of its differential,
    priced again, read modified against it. But, ``own_estimates`` false — a change of the rates or
    of the inflation —, the own estimates of the risks and their bases, locked with the others, are
    not priced: each that bears a line priced is put out of date, as a re-estimate of the main
    structure does, its severity and its provision unchanged, and its update prices it
    (WF-PRJ-0040, WF-RIS-0070, #5083). The main structure priced puts them all out of date by its
    counter; one that is not, the line of a category the own estimate alone employs, would not. A
    base an amendment shares with an own estimate is split first, under the locks: the own
    estimates keep it, the amendments name a copy, which is priced with them (#6737); the copy,
    born in this transaction, is locked at the next pass; a base not held yet waits for it. Only a
    base the change prices is split: one that bears no line of the categories named stays shared,
    as it is, the change leaving it unchanged.
    """
    project_id, revision_id = revision
    held_structures: set[UUID] = set()
    while True:
        missing = [
            each
            for each in revision_structures(session, project_id, revision_id)
            if each not in held_structures
        ]
        for structure_id in missing:
            structure_facts(session, project_id, structure_id, lock=True, base=True)
            held_structures.add(structure_id)
        if not own_estimates:
            shared = bases_to_split(session, revision) & held_structures
            priced = _priced(session, project_id, shared, categories)
            split_shared_bases(session, revision, at, priced)
        # Read under the locks, as the lines: an own estimate a risk declared meanwhile is left too.
        left = {} if own_estimates else left_to_update_in(session, project_id, revision_id)
        nodes = list(revision_lines(session, project_id, revision_id, bases=True, leaving=left))
        strangers = sorted(set(structures_of(session, project_id, nodes)) - held_structures)
        for structure_id in strangers:
            structure_facts(session, project_id, structure_id, lock=True, base=True)
            held_structures.add(structure_id)
        if not missing and not strangers:
            break
    put_out_of_date(session, project_id, _bearing(session, project_id, left, categories))
    if nodes and categories is not None:
        nodes = list(
            session.scalars(
                select(EstimateLine.node_id).where(
                    EstimateLine.project_id == project_id,
                    EstimateLine.node_id.in_(nodes),
                    EstimateLine.cost_category_id.in_(list(categories)),
                )
            )
        )
    if not nodes:
        return
    held = Holding(repriced=tuple(nodes))
    for structure_id in structures_of(session, project_id, nodes):
        reschedule(session, project_id, structure_id, at, held)


def _bearing(
    session: Session,
    project_id: UUID,
    left: Mapping[UUID, frozenset[UUID]],
    categories: Collection[UUID] | None,
) -> frozenset[UUID]:
    """Give the own estimates whose structure or base bears a line of the categories, or any.

    ``left`` maps each structure a change of the reference leaves to its own estimates, those that
    share a base all named (``left_to_update_in``). One statement: the lines of an own estimate
    whole, as many as the project's, never leave the database (#4912).
    """
    bearing = _bearing_lines(session, project_id, left, categories)
    return frozenset(own for each in bearing for own in left[each])


def _priced(
    session: Session,
    project_id: UUID,
    bases: frozenset[UUID],
    categories: Collection[UUID] | None,
) -> frozenset[UUID]:
    """Give the bases to split a change of the reference prices: all, or those of its categories.

    A base that bears no line of the categories named is left as it is by the change: split, its
    copy would be the same, written for nothing (#6737). One statement, for the bases to split
    alone: none, and nothing is read.
    """
    if categories is None or not bases:
        return bases
    return _bearing_lines(session, project_id, bases, categories)


def _bearing_lines(
    session: Session,
    project_id: UUID,
    structures: Collection[UUID],
    categories: Collection[UUID] | None,
) -> frozenset[UUID]:
    """Give the structures, among those named, that bear a line of the categories, or any.

    One statement: their lines never leave the database (#4912).
    """
    if not structures:
        return frozenset()
    held = structure_line_nodes(project_id, structures)
    query = select(held.c.structure_id).distinct()
    if categories is not None:
        query = query.join(EstimateLine, EstimateLine.node_id == held.c.node_id).where(
            EstimateLine.project_id == project_id,
            EstimateLine.cost_category_id.in_(list(categories)),
        )
    return frozenset(session.scalars(query))


def keep_rates(copy: RevisionCopy) -> None:
    """Keep in the revision opened the rates its source was priced at, projected if the year moves.

    Written with the copy of the lines (``copy_lines``), before the planning redates the copy and
    prices every line of it at these rates (``redate_copy``, US-3070/L6); the unit disbursements are
    projected apart, whether or not the source has labour rates (``copying``, US-4060). At an equal
    year, a source that keeps another activity than its project's gives its rates as kept from it,
    with the activity (US-4180); the update accepted at the opening takes the rates of the
    activity of the project for the year, as when the year moves.
    """
    session, project_id = copy.session, copy.project_id
    categories = labour_categories(session, project_id, copy.source)
    if not categories:
        return
    source_year = reference_year_of(session, copy.source)
    target_year = reference_year_of(session, copy.target)
    facts = project_facts(session, project_id)
    held = held_rates(
        session,
        (project_id, copy.source, source_year),
        categories,
        activity_id=facts.activity_id,
    )
    # The activity the source keeps, against its project's: another one, and the rates copied at an
    # equal year are kept from it, proposed against those of the project's (US-4180).
    left = kept_activity(session, project_id, copy.source)
    moved = (None if left is None else left.activity_id) != facts.activity_id
    kept: dict[UUID, tuple[Decimal, str]]
    if source_year == target_year:
        copied = PREVIOUS_ACTIVITY if moved else REFERENCE
        kept = {category: (amount, copied) for category, amount in held.items()}
    else:
        years = (source_year, target_year)
        kept = {
            category: (projected_rate(amount, facts.inflation_rate, years), PROJECTED)
            for category, amount in held.items()
        }
    if copy.apply_rate_update and (moved or source_year != target_year):
        proposed = resolved_rates(session, kept, target_year, activity_id=facts.activity_id)
        for category, amount in proposed.items():
            kept[category] = (amount, REFERENCE)
    if kept:
        session.execute(
            insert(RevisionRate),
            [
                {
                    "project_id": project_id,
                    "id": new_id(),
                    "revision_id": copy.target,
                    "cost_category_id": category,
                    "amount": amount,
                    "origin": origin,
                }
                for category, (amount, origin) in sorted(kept.items())
            ],
        )
    if any(origin == PREVIOUS_ACTIVITY for _, origin in kept.values()):
        keep_activity(session, project_id, copy.target, left)


def close_rates(closing: RevisionClosing) -> None:
    """Delete the rates of a revision abandoned, which would hold it; a marked one keeps them."""
    if closing.kind != "abandoned":
        return
    closing.session.execute(
        delete(RevisionRate)
        .where(
            RevisionRate.project_id == closing.project_id,
            RevisionRate.revision_id == closing.revision_id,
        )
        .execution_options(synchronize_session=False)
    )


def _kept(
    session: Session, project_id: UUID, revision_id: UUID, origins: tuple[str, ...] | None = None
) -> dict[UUID, RevisionRate]:
    """Give the rates a revision keeps, of the origins named or all, by category, read as now."""
    query = select(RevisionRate).where(
        RevisionRate.project_id == project_id, RevisionRate.revision_id == revision_id
    )
    if origins is not None:
        query = query.where(RevisionRate.origin.in_(origins))
    return {
        row.cost_category_id: row
        for row in session.scalars(query.execution_options(populate_existing=True))
    }


def seize_revision(session: Session, project_id: UUID) -> None:
    """Lock the current revision of a project ``FOR UPDATE``, before a change of its activity.

    Before the project is locked, the order of the marking: the writes of its lines, the pricing
    again and the rates written, which share it first, wait for the change (#6095).
    """
    seize_current_revision(session, project_id)


def keep_left_rates(session: Session, project_id: UUID, shift: ActivityShift) -> None:
    """Keep in the current revision the rates it is priced at, its project leaving its activity.

    In the transaction of ``updateProject``, under the lock of the project, the revision seized
    before it (``seize_revision``); one opened since is seized here. Its rates kept as of the
    reference become kept from the activity left (``previous_activity``), and each category of
    labour its lines employ that it keeps no rate of keeps the rate of the activity left for its
    year — a category without one has no amount, and nothing to keep. A projected rate stays as
    it is: proposed already, against the rates of the new activity. Nothing is priced again: the
    amounts are those before (WF-PRJ-0100). The first change keeps the activity left beside these
    rates; a next one leaves it while a rate kept from it stays (#6028).

    Two limits, put to the author with #6028 and fixed by tests: an A → B → A keeps the columns
    reading A until no rate kept from A remains; and, a rate of B accepted while another rate stays
    kept from A, a B → C turns the rate of B into one kept ``previous_activity`` under the name of
    A, as the categories employed since and without a rate are frozen at the rate of B.
    """
    current = seize_current_revision(session, project_id)
    if current is None:
        return
    rows = _kept(session, project_id, current)
    already = any(row.origin == PREVIOUS_ACTIVITY for row in rows.values())
    for row in rows.values():
        if row.origin == REFERENCE:
            row.origin = PREVIOUS_ACTIVITY
    employed = labour_categories(session, project_id, current)
    year = reference_year_of(session, current)
    held = resolved_rates(session, employed - rows.keys(), year, activity_id=shift.left)
    if held:
        session.execute(
            insert(RevisionRate),
            [
                {
                    "project_id": project_id,
                    "id": new_id(),
                    "revision_id": current,
                    "cost_category_id": category,
                    "amount": amount,
                    "origin": PREVIOUS_ACTIVITY,
                }
                for category, amount in sorted(held.items())
            ],
        )
    session.flush()
    if not already and (held or any(row.origin == PREVIOUS_ACTIVITY for row in rows.values())):
        keep_activity(session, project_id, current, named_activity(session, shift.left))


def proposal_of(session: Session, rating: RevisionRating) -> RateProposal:
    """Give the proposal of the rates of a revision, by the label of its categories, then by them.

    Empty for a marked revision, and for a current one whose lines employ no rate projected or kept
    from an activity left. Each against the rate of the activity of the project for the year of the
    revision (``resolved_rates``), the rate projected again without one; a rate kept from an
    activity left without one is not presented: it keeps its rate (WF-REV-0060).
    """
    year = rating.reference_year
    if not rating.draft:
        return RateProposal(year, ())
    held = _kept(session, rating.project_id, rating.revision_id, PROPOSED)
    employed = labour_categories(session, rating.project_id, rating.revision_id)
    shown = employed & held.keys()
    if not shown:
        return RateProposal(year, ())
    activity_id = project_facts(session, rating.project_id).activity_id
    reference = resolved_rates(session, shown, year, activity_id=activity_id)
    shown = {each for each in shown if each in reference or held[each].origin == PROJECTED}
    labels = category_labels(session, shown)
    categories = [
        ProposedRate(
            category,
            labels[category].label,
            held[category].amount,
            reference.get(category, held[category].amount),
            REFERENCE_RATE if category in reference else INFLATED_PREVIOUS,
        )
        for category in shown
        if category in labels
    ]
    categories.sort(key=lambda each: (each.label, each.cost_category_id))
    left = any(held[each.cost_category_id].origin == PREVIOUS_ACTIVITY for each in categories)
    change = _activity_change(session, rating, activity_id) if left else None
    return RateProposal(year, tuple(categories), change)


def _activity_change(
    session: Session, rating: RevisionRating, activity_id: UUID | None
) -> ActivityChange | None:
    """Name the activity a revision keeps rates of and its project's, none when they are the same.

    The activity left is the one the revision keeps beside these rates, as it was kept: it holds
    after the change, through any restart (#6028). A project back to it, the rates kept are
    proposed against its own, and no change is named.
    """
    left = kept_activity(session, rating.project_id, rating.revision_id)
    if (None if left is None else left.activity_id) == activity_id:
        return None
    return ActivityChange(left, named_activity(session, activity_id))


def rate_proposal(session: Session, project_id: UUID, revision_id: UUID) -> RateProposal:
    """Give the proposal of the rates of a revision of a project (``getRateUpdateProposal``)."""
    return proposal_of(session, revision_rating(session, project_id, revision_id))


def rate_update_offered(session: Session, project_id: UUID, revision_id: UUID) -> bool:
    """Tell whether the proposal of a current revision presents a category (#1351).

    The question is the proposal's own, so that the command and the proposal never diverge.
    """
    return bool(rate_proposal(session, project_id, revision_id).categories)


def _faults(sent: tuple[UUID, ...], proposal: RateProposal) -> list[FieldError]:
    """Name the categories sent the proposal does not present, by their rank, and a repeated one."""
    shown = {each.cost_category_id for each in proposal.categories}
    faults: list[FieldError] = []
    seen: set[UUID] = set()
    for rank, category in enumerate(sent):
        pointer = f"{CATEGORIES}/{rank}"
        if category not in shown:
            faults.append(FieldError(pointer, UNKNOWN_COST_CATEGORY))
        elif category in seen:
            # The contract asks the categories once each (``uniqueItems``).
            faults.append(FieldError(pointer, VALIDATION_FAILED))
        seen.add(category)
    return faults


def apply_update(session: Session, project_id: UUID, update: RateUpdate, act: Act) -> None:
    """Keep the rate of the reference for each category accepted, and price again its lines.

    Framed by the revision (``update_rates``): 404, 412, 409 first; then a category the proposal
    does not present is refused (422), nothing written; the contract asks one at least. A category
    accepted whose rate proposed is the rate projected (``inflated_previous``) is left as it is:
    projected, and proposed still (#2619). A line priced again past the digits of its amounts is
    refused at the categories accepted, which carry the change (422, ``/cost_category_ids``,
    #3401), nothing written.

    The own estimates not consumed are priced again at once, their severity and their provision
    with them, not put out of date as a write of the reference puts them (US-3090/L4): the
    acceptance of a proposal is the project manager's on his revision, and extending the rule to it
    awaits the decision of the author (US-3090/L3 and the examples of the witness).
    """

    def write(rating: RevisionRating) -> None:
        proposal = proposal_of(session, rating)
        faults = _faults(update.cost_category_ids, proposal)
        if faults:
            raise UnprocessableError(VALIDATION_FAILED, fields=tuple(faults))
        accepted = set(update.cost_category_ids)
        proposed = {
            each.cost_category_id: each.proposed_amount
            for each in proposal.categories
            if each.source == REFERENCE_RATE and each.cost_category_id in accepted
        }
        rows = _kept(session, project_id, rating.revision_id, PROPOSED)
        for category, row in rows.items():
            if category in proposed:
                row.amount, row.origin = proposed[category], REFERENCE
        session.flush()
        if not any(row.origin == PREVIOUS_ACTIVITY for row in rows.values()):
            # No rate is kept from the activity left any more: the revision keeps it no longer.
            # A limit case: the rows ``previous_activity`` of a category the new activity gives no
            # rate are not listed in the proposal, so they cannot be accepted and keep the columns.
            keep_activity(session, project_id, rating.revision_id, None)
        with refused_at((CATEGORIES,)):
            reprice_revision(session, (project_id, rating.revision_id), act.at, frozenset(proposed))

    update_rates(
        session, project_id, RatesToUpdate(update.revision_id, update.lock_version), act, write
    )
