# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The report of the occurrence of a risk, private to the module (``getRiskOccurrenceReport``).

A read, which writes nothing (WF-RIS-0060; ``docs/api/DECISIONS.md``, "Le compte rendu préalable
de la survenance d'un risque", #1453). It is judged in the order of the 409 of the occurrence
(``declareRiskOccurrence``): the conditions of the project — a terminal project
(``project_not_terminal``), a project without a reference (``reference_revision_designated``), a
background task that writes in it (``no_background_task_running``) —, then, the risk read (404),
those of the risk, as its command ``declare_occurrence`` names them: a risk that is not identified
(``risk_identified``), and, without a current revision, the permission to create it
(``may_create_revision``), then, last, with a current revision, what its own estimate lacks:
``own_estimate_whole`` on one a marking pruned, ``own_estimate_up_to_date`` on one out of date, the
occurrence merging what it designates only once it is recomposed and updated (WF-RIS-0070), which
the screen does first. Without a current revision, the occurrence does it itself in the revision
it opens (``prepare_own_estimate``; EP-30, "La survenance", #4587).

The report is the merge of the own estimate into the main structure, in the mode ``occurrence``,
computed without being written (``merge_parts``, EP-30, "La survenance"): what the own estimate
adds, modifies and abandons against its base, each as an ``ImportDifference``, and the reasons that
refuse it; the provision line is removed. It is judged in the current revision; without one, in the
revision the occurrence would open (``creates_current_revision``, #790), a copy of the last marked
one, its own estimate recomposed and updated there, in a savepoint rolled back. The counters read
are those of the main structure of the revision the risk is read in — the current one, or the last
marked one — and of the risk, which the confirmation sends back; the provision removed is the
amount of the line, the severity weighted by the probability.

Filled by US-2620/L1; the application, under the locks, is US-2620/L2's (``applying``); the graft
replaced by the merge by US-3070/L3, the report in the form of a merge's left to US-3100/L2.
"""

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.cost_settings.interface import share_natures
from waterfall.core.estimate.interface import provision_amount
from waterfall.core.planning.interface import Writer
from waterfall.core.projects.interface import (
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_NOT_TERMINAL,
    current_day,
    lock_project,
    no_background_task_running,
    project_facts,
)
from waterfall.core.revisions.interface import (
    OCCURRENCE_MERGE,
    StructureMerging,
    aimed_structure,
    merge_parts,
    open_revision_by_task,
    own_estimate_lacks,
    structure_facts,
)
from waterfall.core.risks.commands import (
    OCCURRED,
    PROJECT_MANAGER,
    RiskStanding,
    is_terminal,
    risk_conditions,
    state_named,
)
from waterfall.core.risks.declaring import refuse
from waterfall.core.risks.preparing import prepare_own_estimate
from waterfall.core.risks.reading import Found, evaluation_of, read_found
from waterfall.core.risks.tables import RiskEvaluation
from waterfall.platform.database import bound_lock_waits
from waterfall.platform.errors import NOT_FOUND, NotFoundError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from datetime import date
    from decimal import Decimal
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import Viewer
    from waterfall.platform.audit import Act

REFERENCE_DESIGNATED = "reference_revision_designated"
DECLARE_OCCURRENCE = "declare_occurrence"
# How long the report of an occurrence that would open the revision waits for each lock it takes
# there, a reading that holds the locks of a write: beyond, it is refused (503) rather than queued
# behind a write of the project.
REPORT_WAIT = timedelta(seconds=5)


@dataclass(frozen=True, slots=True)
class OccurrenceReport:
    """What the occurrence of a risk would do (``RiskOccurrenceReport``), and the counters read.

    ``differences`` as ``ImportDifference``, ``refusals`` as ``ReportRefusal``; the provision line
    the occurrence removes, by its amount; the planning start of the own estimate when it precedes
    the day of the read, which warns and refuses nothing (#4133); the task that bears the
    provision line when it is completed and the merge reopens it, by its node and its label: a
    warning too (#4240).
    """

    main_structure_lock_version: int
    risk_lock_version: int
    creates_current_revision: bool
    differences: tuple[Mapping[str, object], ...]
    provision_amount: Decimal
    refusals: tuple[Mapping[str, object], ...]
    own_estimate_past_planning_start_on: date | None = None
    completed_provision_task: Mapping[str, object] | None = None  # None until US-3100/L2 (#4592)


def judge_project(session: Session, project_id: UUID, besides: UUID | None = None) -> None:
    """Refuse the occurrence by the first condition of the project it lacks (409).

    ``besides`` is the task of the occurrence itself, which does not count as a task that writes.
    """
    facts = project_facts(session, project_id)
    if is_terminal(facts.state):
        raise refuse(PROJECT_NOT_TERMINAL)
    if facts.reference_revision_id is None:
        raise refuse(REFERENCE_DESIGNATED)
    if not no_background_task_running(session, project_id, besides):
        raise refuse(NO_BACKGROUND_TASK_RUNNING)


def judge_risk(session: Session, project_id: UUID, risk_id: UUID, viewer: Viewer) -> Found:
    """Read the risk (404) and refuse the occurrence by the first condition of the risk it lacks.

    After those of the project: a risk that is not identified (``risk_identified``), and, without a
    current revision, the permission to create it (``may_create_revision``), and last, with one,
    the state of its own estimate (``own_estimate_whole``, ``own_estimate_up_to_date``), which the
    occurrence that opens the revision recomposes and updates there itself. Give the risk read in
    the revision the occurrence is judged in.

    It does not judge the quality of the requester: ``kind`` is fixed to ``PROJECT_MANAGER`` for
    that reason. The report, a read open to a participant, passes here as well; the quality is
    judged by ``submit_occurrence_task``, under the lock, for the confirmation alone (WF-PRJ-0060).
    """
    found = read_found(session, project_id, risk_id, None)
    current = project_facts(session, project_id).current_revision_id is not None
    own = own_estimate_lacks(session, project_id, found.evaluation.structure_id)
    standing = RiskStanding(
        state_named(found.evaluation.state),
        cited=False,
        terminal=False,
        current=current,
        # The quality of the caller is judged apart: by the request, as a project manager, under the
        # lock (``submit_occurrence_task``); the report, a read, asks none (WF-PRJ-0060).
        kind=PROJECT_MANAGER,
        own_estimate_missing=own,
    )
    missing = risk_conditions(DECLARE_OCCURRENCE, standing, viewer.permissions)
    if missing:
        raise refuse(missing[0])
    return found


def occurrence_merging(
    session: Session, evaluation: RiskEvaluation, main: UUID, act: Act
) -> StructureMerging:
    """Give the merge of the own estimate of a risk into the main structure, in the mode occurrence.

    ``main`` the main structure of the revision of ``evaluation``; written nothing (``applying``
    false), which the application replaces.
    """
    return StructureMerging(
        session,
        evaluation.project_id,
        evaluation.revision_id,
        main,
        evaluation.structure_id,
        act,
        applying=False,
        mode=OCCURRENCE_MERGE,
    )


def report_occurrence(
    session: Session, project_id: UUID, risk_id: UUID, viewer: Viewer, act: Act
) -> OccurrenceReport:
    """Tell what the occurrence of an identified risk would do, writing nothing; or refuse.

    ``act`` the reader and the instant of the read: its day, in the time zone of the installation,
    tells an own estimate whose planning starts before it (#4133), and the merge completes on it
    the tasks the own estimate abandons. The counters are those read in the revision the risk is
    read in; without a current revision, the rest is judged in the one the occurrence would open
    (``_judged_in_opening``).
    """
    judge_project(session, project_id)
    found = judge_risk(session, project_id, risk_id, viewer)
    risk, evaluation = found.risk, found.evaluation
    current = project_facts(session, project_id).current_revision_id is not None
    main = aimed_structure(session, project_id, evaluation.revision_id, None)
    if evaluation.provision_node_id is None or main is None:
        msg = "an identified risk bears its provision line in the main structure"
        raise ValueError(msg)
    main_counter = structure_facts(session, project_id, main, lock=False).lock_version
    risk_counter = risk.lock_version
    judged = (
        _judged(session, evaluation, main, act)
        if current
        else _judged_in_opening(session, (project_id, risk_id), evaluation, act)
    )
    today = current_day(act.at)
    return OccurrenceReport(
        main_structure_lock_version=main_counter,
        risk_lock_version=risk_counter,
        creates_current_revision=not current,
        differences=judged.differences,
        provision_amount=judged.provision_amount,
        refusals=judged.refusals,
        own_estimate_past_planning_start_on=(
            judged.planning_start_on if judged.planning_start_on < today else None
        ),
    )


@dataclass(frozen=True, slots=True)
class _Judged:
    """What the merge of an own estimate would do, in the revision it is judged in.

    The differences and the reasons that refuse it, the amount of the provision line it removes,
    and the planning start of the own estimate.
    """

    differences: tuple[Mapping[str, object], ...]
    refusals: tuple[Mapping[str, object], ...]
    provision_amount: Decimal
    planning_start_on: date


def _judged(session: Session, evaluation: RiskEvaluation, main: UUID, act: Act) -> _Judged:
    """Judge the merge of the own estimate of an evaluation into the main structure named."""
    line = evaluation.provision_node_id
    if line is None:
        msg = "an identified risk bears its provision line in the main structure"
        raise ValueError(msg)
    merged = merge_parts(occurrence_merging(session, evaluation, main, act))
    project_id = evaluation.project_id
    start = structure_facts(session, project_id, evaluation.structure_id, lock=False)
    return _Judged(
        merged.differences,
        merged.refusals,
        provision_amount(session, project_id, line),
        start.planning_start_on,
    )


def _judged_in_opening(
    session: Session, risk: tuple[UUID, UUID], marked: RiskEvaluation, act: Act
) -> _Judged:
    """Judge the occurrence in the revision it would open, in a savepoint rolled back.

    ``risk`` the project and the risk, ``marked`` its evaluation in the last marked revision. The
    revision opened by copy, its own estimate recomposed and updated (``prepare_own_estimate``),
    then the merge judged there, by the same functions as the application, so that what the report
    presents is what is written (EP-30, "La survenance"); nothing kept. A refusal of the
    recomposition or of the update (422) is the occurrence's: its reason is presented, and the
    merge, which it prevents, is not judged — the provision and the start are then those of the
    marked revision. The locks are those of the application, in its order, each waited for no
    longer than ``REPORT_WAIT`` (503 beyond), and released with the savepoint.
    """
    project_id, risk_id = risk
    line = marked.provision_node_id
    if line is None:
        msg = "an identified risk bears its provision line in the main structure"
        raise ValueError(msg)
    held = _Judged(
        (),
        (),
        provision_amount(session, project_id, line),
        structure_facts(session, project_id, marked.structure_id, lock=False).planning_start_on,
    )
    bound_lock_waits(session, REPORT_WAIT)
    with session.begin_nested() as nested:
        share_natures(session)
        lock_project(session, project_id)
        revision_id = open_revision_by_task(session, project_id, act, None)
        main = aimed_structure(session, project_id, revision_id, None)
        if main is None:
            raise NotFoundError(NOT_FOUND)
        try:
            prepare_own_estimate(session, (project_id, risk_id, revision_id), Writer(act, None))
        except UnprocessableError as refused:
            judged = replace(held, refusals=({"code": refused.code, "params": refused.params},))
        else:
            again = evaluation_of(session, project_id, risk_id, revision_id)
            if again is None:
                raise NotFoundError(NOT_FOUND)
            judged = _judged(session, again, main, act)
        nested.rollback()
    # What the savepoint wrote is gone: the rows the session read are read again.
    session.expire_all()
    return judged


def occurred_among(
    session: Session, project_id: UUID, risk_ids: Collection[UUID]
) -> frozenset[UUID]:
    """Give those of the risks named that occurred, in one revision of the project or another.

    The risks the filters of the origin may name (``origin_risk_ids``, WF-RIS-0060): an occurrence
    abandoned with its revision leaves none.
    """
    if not risk_ids:
        return frozenset()
    return frozenset(
        session.scalars(
            select(RiskEvaluation.risk_id)
            .where(
                RiskEvaluation.project_id == project_id,
                RiskEvaluation.risk_id.in_(list(risk_ids)),
                RiskEvaluation.state == OCCURRED,
            )
            .distinct()
        )
    )
