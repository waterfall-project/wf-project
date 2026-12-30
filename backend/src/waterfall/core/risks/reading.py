# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A risk as a revision freezes it, private to the module (``getRisk``; US-2570/L1).

Its identity is the project's (``risk``), its evaluation the revision's (``risk_evaluation``): the
probability, the state, the own estimate and the provision line the revision read holds
(WF-RIS-0030). Its severity is the one its evaluation recorded in that revision: the gap of the
totals of its own estimate and of its base, written at each write of the own estimate, never
computed at the reading — and, occurred, its cost at occurrence in the revision where it occurred
and in those that follow (``recorded_severity``, WF-RIS-0010; EP-30, "La gravité et la
provision").
What is computed is computed at the reading:

- its provision: identified, the severity weighted by the probability, to the cent, never below
  nought (``provision_of``), which its line carries; occurred or dismissed, the share it held in
  the reference revision, nought without one (WF-RIS-0040, WF-RIS-0050; H-03);
- the labels of the category, of the subproject and of the task of its provision, the category
  told active when it and its nature are, and its nature of the provision kind (#747);
- its cell in the matrix of the reference settings: its probability, and its severity as a share of
  the base of the project — the lowest level on a base of nought (WF-REF-0160, #1240);
- the day of its last review, among the reviews of the revision read and of the marked revisions
  before it (EP-08, "Tables et migrations");
- its trend: the signed product of its severity recorded by its probability, against that of its
  evaluation in the marked revision that precedes the revision read (``trend_of``, WF-RIS-0040;
  EP-30, "La tendance");
- its commands for the reader (``commands``).
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from waterfall.core.cost_settings.interface import category_labels, read_reference_settings
from waterfall.core.estimate.interface import (
    lines_for_indicators,
    risk_base,
    round_to_cent,
    share_of,
)
from waterfall.core.planning.interface import bearing_of, tasks_for_indicators
from waterfall.core.projects.interface import (
    NOBODY,
    contributor_kind,
    project_facts,
    subproject_labels,
)
from waterfall.core.revisions.interface import (
    aimed_structure,
    marked_revisions_at,
    own_estimate_missing,
    own_estimate_states,
    read_revision_for,
)
from waterfall.core.risk_settings.interface import level_of, zone_of
from waterfall.core.risks.commands import (
    IDENTIFIED,
    OCCURRED,
    RiskStanding,
    is_terminal,
    risk_commands,
)
from waterfall.core.risks.tables import Risk, RiskEvaluation, RiskReferenceShare, RiskReview
from waterfall.core.risks.views import ProvisionTask, RiskMatrixCell, RiskTrend, RiskView
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from datetime import date, datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.cost_settings.interface import CategoryLabel, RiskMatrix
    from waterfall.core.estimate.interface import IndicatorLine
    from waterfall.core.planning.interface import TaskNamed
    from waterfall.core.projects.interface import ProjectFacts, Viewer
    from waterfall.core.risks.views import RiskState

PROVISION_KIND = "provision"
NOUGHT = Decimal("0.00")


def recorded_severity(evaluation: RiskEvaluation) -> Decimal:
    """Give the severity of an evaluation, signed; nought where none was recorded.

    Identified or dismissed, the one recorded at each write of the own estimate
    (``follow_own_estimate``), nought at the declaration. Occurred, its cost at occurrence: the
    own estimate it was recorded from is consumed, the revisions after the one where the risk
    occurred do not take it up, and the severity such a risk keeps is that cost, wherever it is read
    (WF-RIS-0010, #4400; EP-30, "La gravité et la provision"). One rule, for the register, its
    filter and its sort, the matrix and the share of the base.
    """
    if evaluation.occurrence_cost is not None:
        return evaluation.occurrence_cost
    return NOUGHT if evaluation.severity is None else evaluation.severity


def provision_of(severity: Decimal, probability: Decimal) -> Decimal:
    """Give the provision of a severity weighted by a probability, to the cent, never below nought.

    A negative severity, an opportunity, provisions nothing before it is realised (EP-30, "La
    gravité et la provision").
    """
    return max(NOUGHT, round_to_cent(severity * probability))


def provision_read(evaluation: RiskEvaluation, share: Decimal) -> Decimal:
    """Give the provision of a risk as an evaluation holds it, ``share`` its share of the reference.

    Identified, its severity weighted by its probability, which its line carries; occurred or
    dismissed, the share it held in the reference revision, nought without one (WF-RIS-0040,
    WF-RIS-0050; H-03). The one rule of ``getRisk`` and of the report of an update (EP-30).
    """
    if evaluation.state == IDENTIFIED:
        return provision_of(recorded_severity(evaluation), evaluation.probability)
    return share


@dataclass(frozen=True, slots=True)
class Found:
    """A risk and its evaluation in a revision, as read in the transaction."""

    risk: Risk
    evaluation: RiskEvaluation


def found_risk(session: Session, project_id: UUID, risk_id: UUID, *, lock: bool) -> Risk:
    """Read a risk of a project, locked when asked; or refuse (404)."""
    query = select(Risk).where(Risk.project_id == project_id, Risk.id == risk_id)
    if lock:
        query = query.with_for_update()
    risk = session.scalars(query.execution_options(populate_existing=True)).first()
    if risk is None:
        raise NotFoundError(NOT_FOUND)
    return risk


def evaluation_of(
    session: Session, project_id: UUID, risk_id: UUID, revision_id: UUID
) -> RiskEvaluation | None:
    """Read the evaluation of a risk in a revision, none if the revision holds none."""
    return session.scalars(
        select(RiskEvaluation)
        .where(
            RiskEvaluation.project_id == project_id,
            RiskEvaluation.risk_id == risk_id,
            RiskEvaluation.revision_id == revision_id,
        )
        .execution_options(populate_existing=True)
    ).first()


@dataclass(frozen=True, slots=True)
class ReadContext:
    """What the reading of a set of risks shares, read once for all of them (US-2600/L1).

    ``risk_view`` describes a risk from it and from nothing else the database holds, so that a
    register costs the same statements whatever the number of its risks, and ``getRisk`` is the
    register of one: the two never read a column two ways.
    """

    facts: ProjectFacts
    matrix: RiskMatrix
    cited: frozenset[UUID]
    shares: dict[UUID, Decimal]
    categories: dict[UUID, CategoryLabel]
    subprojects: dict[UUID, str]
    tasks: dict[UUID, TaskNamed]
    bases: dict[UUID, Decimal]
    reestimated: dict[UUID, dict[UUID, Decimal]]
    reviews: dict[tuple[UUID, UUID], date]
    own_estimates: dict[UUID, tuple[str, ...]]
    earlier: dict[UUID, dict[UUID, Decimal | None]]
    kind: str | None


def own_estimates_lacking(
    session: Session, project_id: UUID, evaluations: Sequence[RiskEvaluation]
) -> dict[UUID, tuple[str, ...]]:
    """Give what the own estimate of each risk identified lacks, by structure, a revision at a time.

    The state a risk read in a revision names: ``own_estimate_whole`` on a pruned own estimate,
    then ``own_estimate_up_to_date`` on one out of date (``own_estimate_missing``); only an own
    estimate that lacks something is given.
    """
    revisions = {each.revision_id for each in evaluations if each.state == IDENTIFIED}
    wanted = {each.structure_id for each in evaluations if each.state == IDENTIFIED}
    lacking: dict[UUID, tuple[str, ...]] = {}
    for revision_id in revisions:
        for state in own_estimate_states(session, project_id, revision_id):
            missing = own_estimate_missing(state)
            if missing and state.structure_id in wanted:
                lacking[state.structure_id] = missing
    return lacking


def cited_among(
    session: Session, project_id: UUID, risk_ids: Collection[UUID], marked: Collection[UUID]
) -> set[UUID]:
    """Give the risks among those named that a marked revision holds an evaluation of (WF-RIS-0020).

    ``marked`` the marked revisions of the project: a risk they cite can no longer be deleted.
    """
    if not marked or not risk_ids:
        return set()
    return set(
        session.scalars(
            select(RiskEvaluation.risk_id)
            .where(
                RiskEvaluation.project_id == project_id,
                RiskEvaluation.risk_id.in_(list(risk_ids)),
                RiskEvaluation.revision_id.in_(list(marked)),
            )
            .distinct()
        )
    )


def _shares(
    session: Session, project_id: UUID, reference_id: UUID | None, risk_ids: Collection[UUID]
) -> dict[UUID, Decimal]:
    """Give the provision each risk held in the reference revision (H-03), in one statement."""
    if reference_id is None or not risk_ids:
        return {}
    rows = session.execute(
        select(RiskReferenceShare.risk_id, RiskReferenceShare.provision_amount).where(
            RiskReferenceShare.project_id == project_id,
            RiskReferenceShare.revision_id == reference_id,
            RiskReferenceShare.risk_id.in_(list(risk_ids)),
        )
    )
    return dict(rows.all())


def reference_share(session: Session, project_id: UUID, risk_id: UUID) -> Decimal:
    """Give the provision a risk held in the reference revision of its project, nought without."""
    reference_id = project_facts(session, project_id).reference_revision_id
    return _shares(session, project_id, reference_id, [risk_id]).get(risk_id, NOUGHT)


def seen_revisions(marked: dict[UUID, datetime], revision_id: UUID) -> set[UUID]:
    """Give the revisions whose reviews a revision read presents: its own and the marked before it.

    A review is not copied: the history of a risk read in a revision is that of the revisions
    marked before it, and its own (EP-08, "Tables et migrations"); those that follow its marking
    do not belong to what it freezes (WF-RIS-0030). A revision not marked, the current one, sees
    them all.
    """
    until = marked.get(revision_id)
    return {revision for revision, at in marked.items() if until is None or at < until} | {
        revision_id
    }


def _reviews(
    session: Session,
    project_id: UUID,
    marked: dict[UUID, datetime],
    founds: Sequence[Found],
) -> dict[tuple[UUID, UUID], date]:
    """Give the day of the last review of each risk, by revision read, in one statement each.

    The reviews of the revision read and of the marked revisions marked before it: a review is not
    copied, and the history of a risk read in a revision is that of the marked ones before it and
    its own (EP-08, "Tables et migrations").
    """
    found: dict[tuple[UUID, UUID], date] = {}
    for revision_id in {each.evaluation.revision_id for each in founds}:
        seen = seen_revisions(marked, revision_id)
        risk_ids = {each.risk.id for each in founds if each.evaluation.revision_id == revision_id}
        rows = session.execute(
            select(RiskReview.risk_id, func.max(RiskReview.reviewed_on))
            .where(
                RiskReview.project_id == project_id,
                RiskReview.risk_id.in_(list(risk_ids)),
                RiskReview.revision_id.in_(list(seen)),
            )
            .group_by(RiskReview.risk_id)
        )
        found.update({(revision_id, risk): day for risk, day in rows})
    return found


def preceding_marked(marked: dict[UUID, datetime], revision_id: UUID) -> UUID | None:
    """Give the marked revision that precedes a revision read: the last one marked before it.

    A revision not marked, the current one, is preceded by the last marked revision; none when no
    revision was marked before it (WF-RIS-0040).
    """
    until = marked.get(revision_id)
    before = [
        (at, revision)
        for revision, at in marked.items()
        if revision != revision_id and (until is None or at < until)
    ]
    return max(before)[1] if before else None


def product_of(evaluation: RiskEvaluation) -> Decimal:
    """Give the signed product of the severity recorded by the probability of an evaluation.

    Exact, neither rounded nor capped: an opportunity's is negative, and the provision, capped at
    nought, does not enter (WF-RIS-0040; EP-30, "La tendance").
    """
    return recorded_severity(evaluation) * evaluation.probability


def _earlier(
    session: Session,
    project_id: UUID,
    marked: dict[UUID, datetime],
    founds: Sequence[Found],
) -> dict[UUID, dict[UUID, Decimal | None]]:
    """Give, by revision read that a marked revision precedes, the product each risk had there.

    The product of the evaluation of the preceding marked revision where the risk was identified;
    none where it held none or was not identified there. A revision read that no marked revision
    precedes is absent: its risks have no trend. Only an identified risk has a trend
    (``trend_of``): the others are not read, nor is a revision read that holds none identified
    (US-5750). One statement for each revision read that does.
    """
    earlier: dict[UUID, dict[UUID, Decimal | None]] = {}
    identified = [each for each in founds if each.evaluation.state == IDENTIFIED]
    for revision_id in {each.evaluation.revision_id for each in identified}:
        before = preceding_marked(marked, revision_id)
        if before is None:
            continue
        risk_ids = {
            each.risk.id for each in identified if each.evaluation.revision_id == revision_id
        }
        rows = session.scalars(
            select(RiskEvaluation).where(
                RiskEvaluation.project_id == project_id,
                RiskEvaluation.revision_id == before,
                RiskEvaluation.risk_id.in_(list(risk_ids)),
            )
        )
        earlier[revision_id] = dict.fromkeys(risk_ids)
        earlier[revision_id].update(
            {each.risk_id: product_of(each) for each in rows if each.state == IDENTIFIED}
        )
    return earlier


def trend_of(
    evaluation: RiskEvaluation, earlier: dict[UUID, Decimal | None] | None
) -> RiskTrend | None:
    """Give the trend of a risk against the marked revision before the one read, none without one.

    Identified only: an occurred or dismissed risk has none. ``earlier`` the products of the
    preceding marked revision, none when no revision was marked before; a risk not identified there
    is new, whatever it was, absent or dismissed (WF-RIS-0040; US-3160).
    """
    if evaluation.state != IDENTIFIED or earlier is None:
        return None
    then = earlier.get(evaluation.risk_id)
    if then is None:
        return "new"
    now = product_of(evaluation)
    return "up" if now > then else "down" if now < then else "stable"


def occurred_amounts(
    session: Session,
    project_id: UUID,
    revision_id: UUID,
    structures: Mapping[UUID, UUID | None] | None = None,
) -> dict[UUID, Decimal]:
    """Give what each risk occurred in a revision costs today: its frozen share and its added lines.

    The share the occurrence froze (``occurrence_frozen_cost``: its cost at occurrence less the
    amount of the lines it added, what it modified and abandoned having no line to follow),
    augmented by the re-estimated amount of the lines of the revision read whose task names the risk
    (``origin_risk_id``), which the occurrence added (WF-RIS-0060; EP-30, "La survenance"). The
    re-estimation of the lines it only modified changes nothing. Every occurred evaluation froze
    its share: the only writer (``applying._frozen``) writes it with the state, and the migration
    ``0062`` refuses any base that holds a structure of risk, so none written before it exists.
    ``structures`` gives the main structure of the revisions the caller has read (#5872).
    ``occurred_costs`` counts what is read here.
    """
    frozen = session.execute(
        select(RiskEvaluation.risk_id, RiskEvaluation.occurrence_frozen_cost).where(
            RiskEvaluation.project_id == project_id,
            RiskEvaluation.revision_id == revision_id,
            RiskEvaluation.state == OCCURRED,
        )
    ).all()
    tasks = tasks_for_indicators(session, project_id, revision_id, structures)
    lines = lines_for_indicators(session, project_id, revision_id, tasks)
    return occurred_costs(((risk, cost) for risk, cost in frozen), lines)


def occurred_costs(
    frozen: Iterable[tuple[UUID, Decimal | None]], lines: Iterable[IndicatorLine]
) -> dict[UUID, Decimal]:
    """Count what each risk occurred costs today, from its frozen share and the lines read.

    Pure: ``frozen`` the share each occurred risk froze (``frozen_share``), ``lines`` those of the
    revision read, of which a line whose task names a risk counts for it at its re-estimated
    amount; any other counts nowhere. The numeric examples of WF-RIS-0050 replay it (US-4730).
    """
    amounts: dict[UUID, Decimal] = {}
    for risk, cost in frozen:
        if cost is None:
            msg = "an occurred risk froze its share of the cost at its occurrence"
            raise ValueError(msg)
        amounts[risk] = cost
    for line in lines:
        origin = line.task_origin_risk_id
        if origin is not None:
            amounts[origin] = amounts.get(origin, NOUGHT) + line.reestimated_amount
    return amounts


def read_context(
    session: Session,
    project_id: UUID,
    founds: Sequence[Found],
    viewer: Viewer,
    *,
    trended: bool = False,
) -> ReadContext:
    """Read once what the description of the risks given shares, a fixed number of statements.

    What only the risks of a state have, the shares of those that left the identified state, the
    own estimates and the trend of the identified, is read for those alone, and not at all when the
    risks given hold none (US-5750).

    The quality of ``viewer`` on the project is part of it: the occurrence is reserved to the
    project managers (WF-ADM-0100). ``trended`` also reads the products of the marked revision
    before each revision read, which only the trend of the register and of the detail uses: the
    matrix and the portfolio do not.
    """
    facts = project_facts(session, project_id)
    marked = marked_revisions_at(session, project_id)
    risk_ids = [each.risk.id for each in founds]
    left = [each.risk.id for each in founds if each.evaluation.state != IDENTIFIED]
    evaluations = [each.evaluation for each in founds]
    revisions = {each.revision_id for each in evaluations}
    categories = {each.provision_cost_category_id for each in evaluations}
    subprojects = {
        each.provision_subproject_id
        for each in evaluations
        if each.provision_subproject_id is not None
    }
    lines = [each.provision_node_id for each in evaluations if each.provision_node_id is not None]
    cited = cited_among(session, project_id, risk_ids, marked)
    occurred = {each.revision_id for each in evaluations if each.state == OCCURRED}
    # The main structure of each revision read, once, for the base of the severity and the lines an
    # occurrence added, which both start from it: those of the occurred revisions here, and the
    # one of the reference as the base reads it, whichever revision asks (#5872).
    structures: dict[UUID, UUID | None] = {
        each: aimed_structure(session, project_id, each, None) for each in occurred
    }
    return ReadContext(
        facts=facts,
        matrix=read_reference_settings(session).risk_matrix,
        cited=frozenset(cited),
        # The shares are read on the reference of the project as it stands: while a merge marks its
        # revision and designates it the reference, that is still the one before. The value a
        # risk occurred or dismissed there keeps is the same on both, because ``write_shares``
        # carries ``held`` over from the previous reference to the new one for such a risk; the
        # share of an identified risk is not read here, its provision is its severity weighted. A
        # correction holds as well: the reference it replaces carried that value from the one
        # before it, which is the one ``write_shares`` carries it from again.
        shares=_shares(session, project_id, facts.reference_revision_id, left),
        categories=category_labels(session, categories),
        subprojects=subproject_labels(session, project_id, subprojects),
        tasks=bearing_of(session, project_id, lines),
        bases={each: risk_base(session, project_id, each, structures) for each in revisions},
        reestimated={
            each: occurred_amounts(session, project_id, each, structures) for each in occurred
        },
        reviews=_reviews(session, project_id, marked, founds),
        own_estimates=own_estimates_lacking(session, project_id, evaluations),
        earlier=_earlier(session, project_id, marked, founds) if trended else {},
        # Nobody is no contributor: the portfolio, which reads for none, does not ask.
        kind=None if viewer == NOBODY else contributor_kind(session, project_id, viewer.user_id),
    )


def _cell(
    context: ReadContext, revision_id: UUID, values: tuple[Decimal, Decimal]
) -> RiskMatrixCell:
    """Place a probability and a severity in the matrix of the reference settings (WF-REF-0160).

    The severity as a share of the base of the project; on a base of nought, at the lowest level.
    A negative share, an opportunity's, is under the first bound: the lowest level too, in the cell
    of its probability, where the matrix counts it (WF-RIS-0040, WF-REF-0160).
    """
    probability, severity = values
    matrix = context.matrix
    base = context.bases[revision_id]
    ratio = severity / base if base > 0 else Decimal(0)
    return RiskMatrixCell(
        level_of(probability, matrix.probability_bounds),
        level_of(ratio, matrix.severity_bounds),
        zone_of(matrix, probability, ratio),
    )


def severity_share(context: ReadContext, revision_id: UUID, severity: Decimal) -> Decimal | None:
    """Give a severity as a share of the base of the project, to four places; none on a base of 0.

    The share the matrix draws; the cell of the risk is that of the exact share (``_cell``).
    """
    base = context.bases[revision_id]
    return share_of(severity, base) if base > 0 else None


def _provision_task(context: ReadContext, evaluation: RiskEvaluation) -> ProvisionTask | None:
    """Name the task that bears the provision line of a risk, none without a line."""
    line = evaluation.provision_node_id
    task = None if line is None else context.tasks.get(line)
    return None if task is None else ProvisionTask(task.node_id, task.label)


def risk_view(
    session: Session,
    project_id: UUID,
    found: Found,
    viewer: Viewer,
    context: ReadContext | None = None,
) -> RiskView:
    """Describe a risk as the revision of its evaluation freezes it, with its commands.

    From the context of the risks read together, which a register builds once for all of its
    risks; a risk read alone is read in the context of that one.
    """
    if context is None:
        context = read_context(session, project_id, [found], viewer, trended=True)
    risk, evaluation = found.risk, found.evaluation
    revision_id = evaluation.revision_id
    facts = context.facts
    state: RiskState = (
        "identified"
        if evaluation.state == IDENTIFIED
        else "occurred"
        if evaluation.state == OCCURRED
        else "dismissed"
    )
    severity = recorded_severity(evaluation)
    provision = provision_read(evaluation, context.shares.get(risk.id, NOUGHT))
    category_id = evaluation.provision_cost_category_id
    category = context.categories[category_id]
    subproject = evaluation.provision_subproject_id
    standing = RiskStanding(
        state,
        risk.id in context.cited,
        is_terminal(facts.state),
        facts.current_revision_id is not None,
        context.kind,
        context.own_estimates.get(evaluation.structure_id, ()),
    )
    return RiskView(
        risk_id=risk.id,
        revision_id=revision_id,
        label=risk.label,
        description=risk.description,
        mitigation_notes=risk.mitigation_notes,
        probability=evaluation.probability,
        severity=severity,
        provision_amount=provision,
        occurrence_cost=evaluation.occurrence_cost,
        occurred_reestimated_amount=(
            context.reestimated[revision_id].get(risk.id, NOUGHT) if state == OCCURRED else None
        ),
        state=state,
        structure_id=evaluation.structure_id,
        provision_node_id=evaluation.provision_node_id,
        provision_cost_category_id=category_id,
        provision_cost_category_label=category.label,
        provision_cost_category_is_active=(
            category.is_active
            and category.cost_type_is_active
            and category.cost_type_kind == PROVISION_KIND
        ),
        provision_subproject_id=subproject,
        provision_subproject_label=(
            None if subproject is None else context.subprojects.get(subproject)
        ),
        provision_task=_provision_task(context, evaluation),
        matrix_cell=_cell(context, revision_id, (evaluation.probability, severity)),
        last_review_on=context.reviews.get((revision_id, risk.id)),
        trend=trend_of(evaluation, context.earlier.get(revision_id)),
        commands=risk_commands(standing, viewer.permissions),
        created_at=risk.created_at,
        created_by=risk.created_by,
        updated_at=risk.updated_at,
        updated_by=risk.updated_by,
        lock_version=risk.lock_version,
    )


def read_found(
    session: Session, project_id: UUID, risk_id: UUID, revision_id: UUID | None
) -> Found:
    """Read a risk in a revision: the one named, else the current, else the last marked; or 404.

    A revision of another project, or one that holds no evaluation of the risk, is not found.
    """
    risk = found_risk(session, project_id, risk_id, lock=False)
    read = read_revision_for(session, project_id, revision_id).revision_id
    evaluation = evaluation_of(session, project_id, risk_id, read)
    if evaluation is None:
        raise NotFoundError(NOT_FOUND)
    return Found(risk, evaluation)
