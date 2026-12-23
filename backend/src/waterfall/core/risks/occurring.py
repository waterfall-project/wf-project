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
one, its own estimate recomposed and updated there, in a savepoint rolled back, which holds the lock
of the project no longer than ``REPORT_HOLD`` (503 beyond; up to twice that, see
``_bounded_hold``). The counters read are those of the main structure of the revision the risk is
read in — the current one, or the last marked one — and of the risk, which the confirmation sends
back; the provision removed is the amount of the line, the severity weighted by the probability.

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

from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import timedelta
from decimal import Decimal
from time import monotonic
from typing import TYPE_CHECKING
from uuid import UUID

from psycopg.errors import QueryCanceled
from sqlalchemy import event, func, select, true
from sqlalchemy.exc import OperationalError

from waterfall.core.cost_settings.interface import share_natures
from waterfall.core.estimate.interface import (
    lines_for_indicators,
    provision_amount,
    provision_label,
)
from waterfall.core.planning.interface import Writer, bearers_of, lineages_of
from waterfall.core.projects.interface import (
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_MANAGER,
    PROJECT_NOT_TERMINAL,
    lock_project,
    no_background_task_running,
    project_facts,
)
from waterfall.core.revisions.interface import (
    OCCURRENCE_MERGE,
    MergePart,
    StructureMerging,
    aimed_structure,
    merge_parts,
    open_revision_by_task,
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
from waterfall.core.risks.preparing import prepare_own_estimate
from waterfall.core.risks.reading import Found, evaluation_of, read_found
from waterfall.core.risks.tables import RiskEvaluation
from waterfall.platform.database import REPORT_WAIT, bound_lock_waits
from waterfall.platform.errors import (
    NOT_FOUND,
    NotFoundError,
    UnavailableError,
    UnprocessableError,
)
from waterfall.platform.installation import COMPONENT_UNAVAILABLE

if TYPE_CHECKING:
    from collections.abc import Collection, Generator, Iterable, Mapping

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.interface import IndicatorLine
    from waterfall.core.projects.interface import Viewer
    from waterfall.platform.audit import Act

NOUGHT = Decimal(0)
REFERENCE_DESIGNATED = "reference_revision_designated"
DECLARE_OCCURRENCE = "declare_occurrence"
# How long the report of an occurrence that opens the revision holds the lock of the project, a
# read, which a writer of the project waits for: beyond, it is refused (503); the hold may reach
# twice this bound (``_bounded_hold``). Ten seconds, the
# opening of a revision the measure keeps under (#4693: the copy of the project of the witness
# lasts about 18 s, so such a project without a current revision is always refused here); a larger
# project is reported once a revision is opened, without this copy.
REPORT_HOLD = timedelta(seconds=10)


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
    creates_current_revision: bool
    differences: tuple[Mapping[str, object], ...]
    provision_amount: Decimal
    refusals: tuple[Mapping[str, object], ...]
    completed_tasks: tuple[Mapping[str, object], ...] = ()
    reopened_tasks: tuple[Mapping[str, object], ...] = ()
    earned_value_added: Decimal = NOUGHT
    earned_value_removed: Decimal = NOUGHT
    completed_provision_task: Mapping[str, object] | None = None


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

    A current revision opened between the read of the facts and the lock of the project, which
    ``_judged_in_opening`` reads again under it, has the report judged again, in that revision, by
    the conditions of a report with a current revision; once: a second one, after an abandonment
    in between, is refused as the opening refuses it (409 ``no_current_revision``).
    """
    reported = _reported(session, (project_id, risk_id), viewer, act, recheck=True)
    if reported is None:
        reported = _reported(session, (project_id, risk_id), viewer, act, recheck=False)
    if reported is None:
        msg = "the opening refuses a current revision born under the lock"
        raise ValueError(msg)
    return reported


def _reported(
    session: Session, risk: tuple[UUID, UUID], viewer: Viewer, act: Act, *, recheck: bool
) -> OccurrenceReport | None:
    """Give the report of ``report_occurrence``; ``None`` if a current revision was born.

    ``recheck`` whether a current revision found under the lock of the project gives ``None``,
    rather than the refusal of the opening (``_judged_in_opening``).
    """
    project_id, risk_id = risk
    judge_project(session, project_id)
    found = judge_risk(session, project_id, risk_id, viewer)
    evaluation = found.evaluation
    current = project_facts(session, project_id).current_revision_id is not None
    main = aimed_structure(session, project_id, evaluation.revision_id, None)
    if evaluation.provision_node_id is None or main is None:
        msg = "an identified risk bears its provision line in the main structure"
        raise ValueError(msg)
    main_counter = structure_facts(session, project_id, main, lock=False).lock_version
    risk_counter = found.risk.lock_version
    judged = (
        judge_occurrence(session, evaluation, main, act)
        if current
        else _judged_in_opening(session, risk, evaluation, act, recheck=recheck)
    )
    if judged is None:
        return None
    return OccurrenceReport(
        main_structure_lock_version=main_counter,
        risk_lock_version=risk_counter,
        creates_current_revision=not current,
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


def _judged_in_opening(
    session: Session, risk: tuple[UUID, UUID], marked: RiskEvaluation, act: Act, *, recheck: bool
) -> Judged | None:
    """Judge the occurrence in the revision it would open, in a savepoint rolled back.

    ``risk`` the project and the risk, ``marked`` its evaluation in the last marked revision. The
    revision opened by copy, its own estimate recomposed and updated (``prepare_own_estimate``),
    then the merge judged there, by the same functions as the application, so that what the report
    presents is what is written (EP-30, "La survenance"); nothing kept. A refusal of the
    recomposition or of the update (422) is the occurrence's: its reason is presented, and the
    merge, which it prevents, is not judged — the provision and the start are then those of the
    marked revision.

    The locks are those of the application, in its order, released with the savepoint. A read
    that holds the lock of the project for the copy of a revision: each lock is waited for no
    longer than ``REPORT_WAIT`` (five seconds, which the deadline of ``REPORT_HOLD`` counts too:
    the wait for the lock of the project is inside the block), and the work holds them no longer
    than ``REPORT_HOLD`` (``_bounded_hold``, up to twice that), 503 beyond, so that a writer of
    the project waits for the report a bounded time. Both bounds are set in the savepoint, local to
    the transaction: its rollback lifts them, and the rest of the request waits as it did. The
    facts of the project are read again under its lock: a current revision born since the read
    gives ``None`` when ``recheck``, which ``report_occurrence`` judges again; otherwise the
    opening refuses it.
    """
    line = marked.provision_node_id
    if line is None:
        msg = "an identified risk bears its provision line in the main structure"
        raise ValueError(msg)
    project_id = risk[0]
    held = Judged((), (), provision_amount(session, project_id, line))
    judged: Judged | None
    with session.begin_nested() as nested:
        with _bounded_hold(session, REPORT_HOLD):
            bound_lock_waits(session, REPORT_WAIT)
            share_natures(session)
            born = lock_project(session, project_id).current_revision_id is not None
            judged = None if born and recheck else _judged_opened(session, risk, act, held)
        nested.rollback()
    # What the savepoint wrote is gone: the rows the session read are read again. The counters of
    # the report (``main_counter``, ``risk_counter`` of ``_reported``) must be read before this
    # call, from the marked revision: expired, the objects would be read again from the database.
    session.expire_all()
    return judged


def _judged_opened(session: Session, risk: tuple[UUID, UUID], act: Act, held: Judged) -> Judged:
    """Open the revision, recompose and update the own estimate there, and judge the merge.

    ``held`` the provision of the marked revision, given with the reason when the
    recomposition or the update is refused.
    """
    project_id, risk_id = risk
    revision_id = open_revision_by_task(session, project_id, act, None)
    main = aimed_structure(session, project_id, revision_id, None)
    if main is None:
        raise NotFoundError(NOT_FOUND)
    try:
        prepare_own_estimate(session, (project_id, risk_id, revision_id), Writer(act, None))
    except UnprocessableError as refused:
        return replace(held, refusals=({"code": refused.code, "params": refused.params},))
    again = evaluation_of(session, project_id, risk_id, revision_id)
    if again is None:
        raise NotFoundError(NOT_FOUND)
    return judge_occurrence(session, again, main, act)


@contextmanager
def _bounded_hold(session: Session, held: timedelta) -> Generator[None]:
    """Refuse (503) the work of the block once it has lasted ``held``, and release what it holds.

    Each statement is cut at ``held`` (``statement_timeout``, local to the transaction, set where
    the block opens: in a savepoint, its rollback lifts it), and none starts once ``held`` has
    passed since the block opened. The two checks are independent, the timeout being fixed at the
    opening and not set again to the time left: a statement started just before the deadline may
    last ``held`` more, so the block holds its locks up to twice ``held``, and the computation
    between two statements comes on top. Beyond, the database not letting the read through in time,
    ``COMPONENT_UNAVAILABLE``, as for a lock not obtained (``bound_lock_waits``). The check is
    removed before the block is left, so that the rollback of the savepoint always passes.
    """
    milliseconds = max(1, round(held.total_seconds() * 1000))
    session.execute(select(func.set_config("statement_timeout", f"{milliseconds}ms", true())))
    connection = session.connection()
    deadline = monotonic() + held.total_seconds()

    def in_time(*_: object) -> None:
        if monotonic() > deadline:
            raise UnavailableError(COMPONENT_UNAVAILABLE, {"component": "database"})

    event.listen(connection, "before_cursor_execute", in_time)
    try:
        yield
    except OperationalError as error:
        if not isinstance(error.orig, QueryCanceled):
            raise
        raise UnavailableError(COMPONENT_UNAVAILABLE, {"component": "database"}) from None
    finally:
        event.remove(connection, "before_cursor_execute", in_time)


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
