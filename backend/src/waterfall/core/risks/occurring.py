# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The report of the occurrence of a risk, private to the module (``getRiskOccurrenceReport``).

A read, which writes nothing (WF-RIS-0060; ``docs/api/DECISIONS.md``, "Le compte rendu préalable
de la survenance d'un risque", #1453). It is judged in the order of the 409 of the occurrence
(``declareRiskOccurrence``): the conditions of the project — a terminal project
(``project_not_terminal``), a project without a reference (``reference_revision_designated``), a
background task that writes in it (``no_background_task_running``), a project without a current
revision (``current_revision_exists``), which no occurrence opens (#7054, #7611) —, then, the risk
read (404), those of the risk, as its command ``declare_occurrence`` names them: a risk that is not
identified (``risk_identified``), then, last, what its own estimate lacks:
``own_estimate_whole`` on one a marking pruned, ``own_estimate_up_to_date`` on one out of date, the
occurrence merging what it designates only once it is recomposed and updated (WF-RIS-0070), which
the screen does first.

The report is the merge of the own estimate into the main structure, in the mode ``occurrence``,
computed without being written (``merge_parts``, EP-30, "La survenance"): what the own estimate
adds, modifies and abandons against its base, each as an ``ImportDifference``, and the reasons that
refuse it; the provision line is removed. It is judged in the current revision, no
copy made; a project without one is refused at once, without waiting for a lock (#5666). The
counters read are those of its main structure and of the risk, which the confirmation sends back;
the provision removed is the amount of the line, the severity weighted by the probability.

Its form is that of the report of a merge (EP-30, "La survenance"; US-3100/L2): beside the
differences — the provision line removed last —, the tasks it abandons and completes
(``completed_tasks``), the completed tasks it reopens (``reopened_tasks``, by their lineage, the
carrying task of the provision among them, ``completed_provision_task``), the earned value it brings
and withdraws, which the budgeted amounts of those tasks give, the reasons that refuse it — those
of a merge, and what the engine refuses of a line it designates, read before anything is written
(#4750) —, and the counters.

Filled by US-2620/L1; the application, under the locks, is US-2620/L2's (``applying``); the graft
replaced by the merge by US-3070/L3, the report in the form of a merge's by US-3100/L2, the graft
withdrawn by US-3100/L3 with the start date of the own estimate past (#4133, #4134).
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select

from waterfall.core.estimate.interface import (
    lines_for_indicators,
    provision_amount,
    provision_label,
)
from waterfall.core.planning.interface import bearers_of, lineages_of
from waterfall.core.projects.interface import (
    CURRENT_REVISION_EXISTS,
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_MANAGER,
    PROJECT_NOT_TERMINAL,
    no_background_task_running,
    project_facts,
)
from waterfall.core.revisions.interface import (
    OCCURRENCE_MERGE,
    MergePart,
    StructureMerging,
    aimed_structure,
    current_revision,
    merge_parts,
    own_estimate_lacks,
    structure_facts,
)
from waterfall.core.risks.commands import (
    OCCURRED,
    RiskStanding,
    is_terminal,
    risk_conditions,
    state_named,
)
from waterfall.core.risks.declaring import refuse
from waterfall.core.risks.reading import Found, read_found
from waterfall.core.risks.tables import RiskEvaluation
from waterfall.platform.errors import NotFoundError

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.interface import IndicatorLine
    from waterfall.platform.audit import Act

NOUGHT = Decimal(0)
REFERENCE_DESIGNATED = "reference_revision_designated"
DECLARE_OCCURRENCE = "declare_occurrence"


@dataclass(frozen=True, slots=True)
class OccurrenceReport:
    """What the occurrence of a risk would do (``RiskOccurrenceReport``), and the counters read.

    ``differences`` as ``ImportDifference``, the provision line the occurrence removes last;
    ``completed_tasks`` as ``ImportCompletedTask``, the tasks it abandons and completes;
    ``reopened_tasks`` the completed tasks it reopens, by their lineage and their label;
    ``earned_value_added`` the budgeted amount of the first and ``earned_value_removed`` that of
    the second, what they had acquired; ``refusals`` as ``ReportRefusal``; the provision line the
    occurrence removes, by its amount; the task that bears the provision line when it is completed
    and the merge reopens it, by its node and its label: a warning, which refuses nothing (#4240),
    and which ``reopened_tasks`` extends to every task it reopens. The planning start of the own
    estimate past is no longer told, nor the tasks the engine redates: the grid of the own estimate,
    up to date, shows the planning the occurrence leaves (#4133, #4134; US-3100/L3).
    """

    main_structure_lock_version: int
    risk_lock_version: int
    differences: tuple[Mapping[str, object], ...]
    provision_amount: Decimal
    refusals: tuple[Mapping[str, object], ...]
    completed_tasks: tuple[Mapping[str, object], ...] = ()
    reopened_tasks: tuple[Mapping[str, object], ...] = ()
    earned_value_added: Decimal = NOUGHT
    earned_value_removed: Decimal = NOUGHT
    completed_provision_task: Mapping[str, object] | None = None


def judge_project(session: Session, project_id: UUID, besides: UUID | None = None) -> UUID:
    """Give the current revision a risk would occur in, or refuse by the first condition (409).

    Those of the project, then the current revision it lacks (``current_revision_exists``): no
    occurrence opens one (WF-RIS-0060; #7054, #7611). Read without any lock, before the risk.
    ``besides`` is the task of the occurrence itself, which does not count as a task that writes.
    """
    facts = project_facts(session, project_id)
    if is_terminal(facts.state):
        raise refuse(PROJECT_NOT_TERMINAL)
    if facts.reference_revision_id is None:
        raise refuse(REFERENCE_DESIGNATED)
    if not no_background_task_running(session, project_id, besides):
        raise refuse(NO_BACKGROUND_TASK_RUNNING)
    if facts.current_revision_id is None:
        raise refuse(CURRENT_REVISION_EXISTS)
    return facts.current_revision_id


def _judge_still_current(session: Session, project_id: UUID, revision_id: UUID) -> None:
    """Refuse (409 ``current_revision_exists``) once the revision judged is no longer the current one.

    A read takes no lock: the revision may be marked or abandoned between two of its statements,
    and a marked one is still read by its identifier.
    """
    if current_revision(session, project_id) != revision_id:
        raise refuse(CURRENT_REVISION_EXISTS)


def judge_risk(session: Session, project_id: UUID, risk_id: UUID, revision_id: UUID) -> Found:
    """Read the risk (404) and refuse the occurrence by the first condition of the risk it lacks.

    After those of the project (``judge_project``): a risk that is not identified
    (``risk_identified``), and last the state of its own estimate (``own_estimate_whole``,
    ``own_estimate_up_to_date``). Give the risk read in the revision ``judge_project`` gave, and
    refuse as it does when that one is no longer current once read, before any condition of the risk.

    It does not judge the quality of the requester: ``kind`` is fixed to ``PROJECT_MANAGER`` for
    that reason. The report, a read open to a participant, passes here as well; the quality is
    judged by ``submit_occurrence_task``, under the lock, for the confirmation alone (WF-PRJ-0060).
    """
    try:
        found = read_found(session, project_id, risk_id, revision_id)
    except NotFoundError:
        # An abandoned revision takes its evaluations with it: the revision lacking is named first.
        _judge_still_current(session, project_id, revision_id)
        raise
    own = own_estimate_lacks(session, project_id, found.evaluation.structure_id)
    _judge_still_current(session, project_id, revision_id)
    standing = RiskStanding(
        state_named(found.evaluation.state),
        cited=False,
        terminal=False,
        current=True,
        # The quality of the caller is judged apart: by the request, as a project manager, under the
        # lock (``submit_occurrence_task``); the report, a read, asks none (WF-PRJ-0060).
        kind=PROJECT_MANAGER,
        own_estimate_missing=own,
    )
    missing = risk_conditions(DECLARE_OCCURRENCE, standing)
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
    session: Session, project_id: UUID, risk_id: UUID, act: Act
) -> OccurrenceReport:
    """Tell what the occurrence of an identified risk would do, writing nothing; or refuse.

    ``act`` the reader and the instant of the read: the merge completes on its day, in the time
    zone of the installation, the tasks the own estimate abandons. Judged in the current revision,
    whose counters it gives; a project without one is refused as its facts are read (409
    ``current_revision_exists``), no lock asked and nothing copied (#5666). So is one whose revision
    is marked or abandoned while it is read: the revision is judged again once all is computed.
    """
    revision_id = judge_project(session, project_id)
    found = judge_risk(session, project_id, risk_id, revision_id)
    evaluation = found.evaluation
    main = aimed_structure(session, project_id, evaluation.revision_id, None)
    if evaluation.provision_node_id is None or main is None:
        msg = "an identified risk bears its provision line in the main structure"
        raise ValueError(msg)
    main_counter = structure_facts(session, project_id, main, lock=False).lock_version
    risk_counter = found.risk.lock_version
    judged = judge_occurrence(session, evaluation, main, act)
    _judge_still_current(session, project_id, revision_id)
    return OccurrenceReport(
        main_structure_lock_version=main_counter,
        risk_lock_version=risk_counter,
        differences=judged.differences,
        provision_amount=judged.provision_amount,
        refusals=judged.refusals,
        completed_tasks=judged.completed_tasks,
        reopened_tasks=judged.reopened_tasks,
        earned_value_added=judged.earned_value_added,
        earned_value_removed=judged.earned_value_removed,
        completed_provision_task=judged.completed_provision_task,
    )


@dataclass(frozen=True, slots=True)
class Judged:
    """What the merge of an own estimate would do, in the revision it is judged in.

    The differences — the provision line removed last — and the reasons that refuse it, the amount
    of the provision line it removes; the tasks it completes, those it reopens by their lineage,
    and the earned value it brings and withdraws; ``completed_provision_task`` the task that
    carries the provision line when the merge reopens it.
    """

    differences: tuple[Mapping[str, object], ...]
    refusals: tuple[Mapping[str, object], ...]
    provision_amount: Decimal
    completed_tasks: tuple[Mapping[str, object], ...] = ()
    reopened_tasks: tuple[Mapping[str, object], ...] = ()
    earned_value_added: Decimal = NOUGHT
    earned_value_removed: Decimal = NOUGHT
    completed_provision_task: Mapping[str, object] | None = None
    earned_by_task: Mapping[str, Decimal] = field(default_factory=dict[str, Decimal])

    @property
    def earned_value(self) -> Decimal:
        """Give the earned value the occurrence brings, signed: what it adds less it removes."""
        return self.earned_value_added - self.earned_value_removed


def judge_occurrence(session: Session, evaluation: RiskEvaluation, main: UUID, act: Act) -> Judged:
    """Judge the merge of the own estimate of an evaluation into the main structure named.

    The report and the application read the same: ``merge_parts`` in the mode occurrence, written
    nothing, then what the report adds of its own — the provision line removed, the tasks reopened
    by their lineage, the earned value they bring and withdraw (``_earned_value``).
    """
    line = evaluation.provision_node_id
    if line is None:
        msg = "an identified risk bears its provision line in the main structure"
        raise ValueError(msg)
    found = merge_parts(occurrence_merging(session, evaluation, main, act))
    project_id = evaluation.project_id
    reopened = _reopened(session, project_id, found.reopened_tasks)
    added, removed, by_task = _earned_value(session, evaluation, found, reopened)
    return Judged(
        (*found.differences, _provision_removed(session, project_id, line)),
        found.refusals,
        provision_amount(session, project_id, line),
        found.completed_tasks,
        reopened,
        added,
        removed,
        _carrying(session, project_id, line, found.reopened_tasks),
        by_task,
    )


def _provision_removed(session: Session, project_id: UUID, line: UUID) -> Mapping[str, object]:
    """Give the difference of the provision line the occurrence removes (``ImportDifference``)."""
    lineage = lineages_of(session, project_id, [line])[line]
    return {
        "change": "removed",
        "target": "estimate_line",
        "lineage_id": str(lineage),
        "label": provision_label(session, project_id, line),
        "predecessor_label": None,
        "fields": [],
    }


def _reopened(
    session: Session, project_id: UUID, named: tuple[Mapping[str, object], ...]
) -> tuple[Mapping[str, object], ...]:
    """Give the tasks a merge reopens by their lineage and their label, as the contract names them.

    ``named`` as the merge gives them, by their node in the main structure.
    """
    lineages = lineages_of(session, project_id, [UUID(str(each["node_id"])) for each in named])
    return tuple(
        {"lineage_id": str(lineages[UUID(str(each["node_id"]))]), "label": each["label"]}
        for each in named
    )


def _carrying(
    session: Session, project_id: UUID, line: UUID, reopened: tuple[Mapping[str, object], ...]
) -> Mapping[str, object] | None:
    """Give the task that bears the provision line when the merge reopens it, by node and label.

    Completed, since only a completed task is reopened; the warning of an occurrence that reopens
    the task its risk designated (#4240, #4822), which ``reopened_tasks`` extends to every task.
    """
    bearer = bearers_of(session, project_id, [line]).get(line)
    return next((dict(each) for each in reopened if each["node_id"] == str(bearer)), None)


def _earned_value(
    session: Session,
    evaluation: RiskEvaluation,
    found: MergePart,
    reopened: tuple[Mapping[str, object], ...],
) -> tuple[Decimal, Decimal, Mapping[str, Decimal]]:
    """Give the earned value a merge brings, the one it withdraws and their detail by task.

    The budgeted amount of the lines of the tasks it completes, and of those it reopens, which had
    acquired it (WF-IND-0030): the lines of the revision as the indicators read them, provisions
    left out, those of a task a risk created excluded as the indicators exclude them. Both nought
    when it completes and reopens none, without reading the lines. The detail is signed, by the
    lineage of each task whose lines carry a budgeted amount: plus for a task completed, minus for
    a task reopened; a lineage in both nets the two.
    """
    completing = {str(each["lineage_id"]) for each in found.completed_tasks}
    reopening = {str(each["lineage_id"]) for each in reopened}
    if not completing and not reopening:
        return NOUGHT, NOUGHT, {}
    lines = lines_for_indicators(session, evaluation.project_id, evaluation.revision_id)
    return earned_by(lines, completing, reopening)


def earned_by(
    lines: Iterable[IndicatorLine], completing: Collection[str], reopening: Collection[str]
) -> tuple[Decimal, Decimal, Mapping[str, Decimal]]:
    """Give the earned value the tasks completed bring, the one the reopened withdraw, the detail.

    Pure: ``lines`` those of the revision, provisions left out, ``completing`` and ``reopening`` the
    tasks by their lineage; a line of a task a risk created earns nothing. The numeric examples of
    WF-RIS-0060 replay it (US-4730).
    """
    by_task: dict[str, Decimal] = {}
    added = removed = NOUGHT
    for each in lines:
        if each.task_origin_risk_id is not None:
            continue
        lineage = str(each.task_lineage_id)
        if lineage in completing:
            added += each.budgeted_amount
            by_task[lineage] = by_task.get(lineage, NOUGHT) + each.budgeted_amount
        if lineage in reopening:
            removed += each.budgeted_amount
            by_task[lineage] = by_task.get(lineage, NOUGHT) - each.budgeted_amount
    return added, removed, by_task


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
