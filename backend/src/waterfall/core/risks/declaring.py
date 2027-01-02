# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A risk declared, and its identity changed, private to the module (US-2570/L1).

The declaration (``createRisk``) is an entry of the current revision, under ``edit_risks``, judged
in the order the command ``declare_risk`` lists its conditions (409 ``STATE_FORBIDS_OPERATION``): a
terminal project (``project_not_terminal``), a background task that writes in the project
(``no_background_task_running``), a project without a current revision (``current_revision_exists``:
the declaration opens none, WF-RIS-0010, #7054), refused before any lock and whatever the
permissions of the caller, a main structure without a task (``at_least_one_task``), no active
category of the provision kind (``active_provision_category``). Then the designations of its
provision, each refused on its field (422) with a probability out of 0 to 1: a category omitted
among several (``VALUE_REQUIRED``), unknown, of another kind than the provision
(``PROVISION_CATEGORY_REQUIRED``) or deactivated; a subproject the project does not have; a node
that is no task of the main structure (``UNKNOWN_TASK``). Nothing is written then.

It creates, in that order, the risk, its own estimate (E-09) — whole, the main structure
copied twice under its lock, into the own estimate and into its base, as a differential opens: it
designates nothing (EP-30, "La recomposition, la mise à jour et l'élagage") —, its provision line
under the task designated or the first of the first level, of nought while its own estimate
designates nothing, and its evaluation in the revision — its probability, the state identified,
its severity recorded — at nought, or the one the first line gives, below — its own estimate, its
line, the category, the subproject and the lineage of the task it designates — with a first review
dated of the day (WF-RIS-0010). A cost line it is declared with (``RiskEntry.first_line``, US-4990)
is written last under its task of the own estimate (``first_lines``), as a line of the grid is: the
write of the own estimate records the severity and the provision it gives the risk. The
natures of cost are shared first, then the revision is held ``FOR SHARE``, as any write of the tree
takes them; the entry of the history of the writer (``risk_create``, US-2590/L2) is opened once the
revision is known, which locks the stack, and its main structure is locked by the opening of the
own estimate, before the write of the line.

The identity (``updateRisk``) is a datum of the project (H-02, #1783): the label, the description
and the notes of mitigation, refused on a terminal project, then on a project without a current
revision (409, #7609), before any lock, then written at the counter of the risk read (412), refused
on a risk occurred in the current revision (409), without entering the history: no abandonment
undoes it. The current revision is held ``FOR SHARE``, then the project locked, as the marking and
the abandonment take them (#7657), then the own estimate, then the risk.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from waterfall.core.cost_settings.interface import (
    categories_of_kind,
    category_labels,
    provision_category_active,
    share_natures,
)
from waterfall.core.estimate.interface import ProvisionEntry, rename_provision
from waterfall.core.history.interface import carry_everywhere
from waterfall.core.planning.interface import (
    OwnEstimateOpening,
    Place,
    create_borne_line,
    first_task,
    open_own_estimate,
    recreate_borne_line,
    task_of,
)
from waterfall.core.projects.interface import (
    ACTIVE_PROVISION_CATEGORY,
    AT_LEAST_ONE_TASK,
    CURRENT_REVISION_EXISTS,
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_NOT_TERMINAL,
    current_day,
    lock_project,
    no_background_task_running,
    project_facts,
    refuse_while_task_runs,
    subproject_labels,
)
from waterfall.core.revisions.interface import (
    OwnEstimateKept,
    aimed_structure,
    hold_current_revision,
    main_structure_has_task,
    rename_own_estimate,
    revision_draft,
    structure_facts,
)
from waterfall.core.risks.commands import (
    IDENTIFIED,
    OCCURRED,
    RISK_NOT_OCCURRED,
    is_terminal,
)
from waterfall.core.risks.first_lines import line_task, write_first_line
from waterfall.core.risks.reading import (
    NOUGHT,
    PROVISION_KIND,
    evaluation_of,
    found_risk,
)
from waterfall.core.risks.recording import recorded
from waterfall.core.risks.tables import PROBABILITY_SCALE, Risk, RiskEvaluation, RiskReview
from waterfall.core.risks.views import Omitted, RiskEntry, RiskLoad
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    STATE_FORBIDS_OPERATION,
    VALIDATION_FAILED,
    ConflictError,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import TaskNamed, Writer
    from waterfall.core.projects.interface import ProjectFacts
    from waterfall.core.risks.views import RiskIdentityChange
    from waterfall.platform.audit import Act

VALUE_REQUIRED = "VALUE_REQUIRED"
UNKNOWN_COST_CATEGORY = "UNKNOWN_COST_CATEGORY"
INACTIVE_REFERENCE_OBJECT = "INACTIVE_REFERENCE_OBJECT"
PROVISION_CATEGORY_REQUIRED = "PROVISION_CATEGORY_REQUIRED"
UNKNOWN_SUBPROJECT = "UNKNOWN_SUBPROJECT"
UNKNOWN_TASK = "UNKNOWN_TASK"
VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
PROBABILITY = "/probability"
# The pointers of the designations of a declaration (``RiskWrite``).
CATEGORY, SUBPROJECT, TASK = (
    "/provision_cost_category_id",
    "/provision_subproject_id",
    "/provision_task_id",
)


def refuse(condition: str) -> ConflictError:
    """Give the refusal of a write a condition of the state lacks (409)."""
    return ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": condition})


def _judge_current(session: Session, project_id: UUID, running: UUID | None) -> UUID:
    """Give the current revision of a project an entry of a risk writes in, without any lock.

    Or refuse (409): a terminal project (``project_not_terminal``), then, without a current
    revision, a background task that writes in the project (``no_background_task_running``), then
    the revision it lacks (``current_revision_exists``). With one, the background task is judged
    once the revision is held (``entered_revision``).
    """
    facts = project_facts(session, project_id)
    if is_terminal(facts.state):
        raise refuse(PROJECT_NOT_TERMINAL)
    if facts.current_revision_id is None:
        if not no_background_task_running(session, project_id, running):
            raise refuse(NO_BACKGROUND_TASK_RUNNING)
        raise refuse(CURRENT_REVISION_EXISTS)
    return facts.current_revision_id


def entered_revision(session: Session, project_id: UUID, running: UUID | None) -> UUID:
    """Give the current revision an entry of a risk writes in, shared until the commit; or refuse.

    The state of the project first (409), read of its facts before any lock is asked: an entry on a
    project without a current revision waits for nobody, and opens none (WF-RIS-0010; #7054,
    #7611); nor does one while a background task writes (US-5410), a marking holding the locks that
    follow. Then the natures of cost are shared, first of the locks as every write of the tree
    takes them (#2615), then the revision, and the background task is judged again under it.
    ``running`` the background task that enters, which suspends no write of its own.

    A revision marked or abandoned while the entry waited has the project judged again: the
    refusal names the condition it lacks now, as if the entry had come after.
    """
    revision_id = _judge_current(session, project_id, running)
    refuse_while_task_runs(session, project_id, running)
    share_natures(session)
    try:
        revision_draft(session, project_id, revision_id)
    except ConflictError, NotFoundError:
        session.expire_all()
        _judge_current(session, project_id, running)
        raise
    if not no_background_task_running(session, project_id, running):
        raise refuse(NO_BACKGROUND_TASK_RUNNING)
    return revision_id


def probability_faults(probability: Decimal) -> list[FieldError]:
    """Refuse a probability out of 0 to 1, naming the bound crossed, or more precise than kept.

    A ratio (WF-RIS-0010); one of more decimals than the column keeps, which the base would round,
    is a plain failure of its field, as the probability of winning of a project is.
    """
    if not Decimal(0) <= probability <= Decimal(1):
        bound = {"minimum": "0"} if probability < 0 else {"maximum": "1"}
        return [FieldError(PROBABILITY, VALUE_OUT_OF_RANGE, bound)]
    exponent = probability.normalize().as_tuple().exponent
    if isinstance(exponent, int) and -exponent > PROBABILITY_SCALE:
        return [FieldError(PROBABILITY, VALIDATION_FAILED)]
    return []


def designated_category(
    session: Session, category_id: UUID | None, faults: list[FieldError]
) -> UUID | None:
    """Judge the category of a provision: the only active one of the kind when none is named.

    The natures are shared first (``category_labels``, ``locked``): a deactivation waits for the
    declaration, or is waited for.
    """
    if category_id is None:
        provisions = category_labels(
            session, categories_of_kind(session, PROVISION_KIND), locked=True
        )
        active = [
            each.cost_category_id
            for each in provisions.values()
            if each.is_active and each.cost_type_is_active
        ]
        if len(active) == 1:
            return active[0]
        faults.append(FieldError(CATEGORY, VALUE_REQUIRED))
        return None
    category = category_labels(session, [category_id], locked=True).get(category_id)
    if category is None:
        faults.append(FieldError(CATEGORY, UNKNOWN_COST_CATEGORY))
    elif category.cost_type_kind != PROVISION_KIND:
        faults.append(FieldError(CATEGORY, PROVISION_CATEGORY_REQUIRED))
    elif not (category.is_active and category.cost_type_is_active):
        faults.append(FieldError(CATEGORY, INACTIVE_REFERENCE_OBJECT))
    else:
        return category_id
    return None


def _designated(
    session: Session, place: Place, entry: RiskEntry
) -> tuple[UUID, UUID | None, TaskNamed, TaskNamed]:
    """Judge what a declaration designates; give the category, subproject, task and line's task.

    ``place`` the main structure of the revision written in; the task of the line of cost it is
    declared with is the one it names, else the task of the provision. Every field refused is named
    at once (422); nothing is written.
    """
    project_id = place.project_id
    faults = probability_faults(entry.probability)
    category = designated_category(session, entry.provision_cost_category_id, faults)
    subproject = entry.provision_subproject_id
    if subproject is not None and not subproject_labels(
        session, project_id, [subproject], held=True
    ):
        faults.append(FieldError(SUBPROJECT, UNKNOWN_SUBPROJECT))
    designated = entry.provision_task_id
    task = (
        first_task(session, project_id, place.structure_id)
        if designated is None
        else task_of(session, project_id, place.structure_id, designated)
    )
    if task is None:
        faults.append(FieldError(TASK, UNKNOWN_TASK))
    bearer = line_task(session, place, entry.first_line, faults) or task
    if faults or category is None or task is None or bearer is None:
        raise UnprocessableError(VALIDATION_FAILED, fields=tuple(faults))
    return category, subproject, task, bearer


def declare(
    session: Session, project_id: UUID, entry: RiskEntry | RiskLoad, writer: Writer
) -> tuple[UUID, UUID]:
    """Declare a risk in the current revision; give the risk and the revision.

    Refused by the conditions of ``declare_risk`` (409), the project without a current revision
    before any lock. An entry of the history of its writer (``risk_create``, US-2590/L2), opened
    once the revision is known and before the main structure is locked, whose undoing takes the
    risk away. A risk of the witness (``RiskLoad``) is declared under the identifiers it imposes
    (US-2650/L1).
    """
    revision_id = entered_revision(session, project_id, writer.running)
    if not main_structure_has_task(session, project_id, revision_id):
        raise refuse(AT_LEAST_ONE_TASK)
    if not provision_category_active(session):
        raise refuse(ACTIVE_PROVISION_CATEGORY)
    with recorded(session, project_id, writer, "risk_create") as recording:
        recording.open(revision_id)
        recording.before(None)
        risk_id = _declared(session, (project_id, revision_id), entry, writer)
        recording.after(risk_id, whole=True)
    return risk_id, revision_id


def _declared(
    session: Session, revision: tuple[UUID, UUID], asked: RiskEntry | RiskLoad, writer: Writer
) -> UUID:
    """Write a risk declared in a revision: its row, its own estimate, its line, its evaluation.

    Under the identifiers a risk of the witness imposes, drawn otherwise.
    """
    act = writer.act
    project_id, revision_id = revision
    main = aimed_structure(session, project_id, revision_id, None)
    if main is None:
        raise refuse(AT_LEAST_ONE_TASK)
    place = Place(project_id, revision_id, main)
    entry = asked if isinstance(asked, RiskEntry) else asked.entry
    category, subproject, task, bearer = _designated(session, place, entry)
    imposed = None if isinstance(asked, RiskEntry) else asked
    risk_id = new_id() if imposed is None else imposed.risk_id
    session.add(
        Risk(
            id=risk_id,
            project_id=project_id,
            label=entry.label,
            description=entry.description,
            mitigation_notes=entry.mitigation_notes,
            lock_version=1,
            **_stamp(act),
        )
    )
    session.flush()
    kept = None if imposed is None else OwnEstimateKept(imposed.structure_id)
    opening = OwnEstimateOpening(
        risk_id, entry.label, kept, None if imposed is None else imposed.nodes
    )
    structure_id = open_own_estimate(session, place, opening, act).structure_id
    provision = ProvisionEntry(entry.label, category, subproject, NOUGHT)
    if imposed is None:
        line = create_borne_line(session, place, task.node_id, provision, writer)
    else:
        borne = (task.node_id, imposed.provision_node_id)
        line = recreate_borne_line(session, place, borne, provision, writer)
    evaluation = RiskEvaluation(
        project_id=project_id,
        risk_id=risk_id,
        revision_id=revision_id,
        probability=entry.probability,
        state=IDENTIFIED,
        structure_id=structure_id,
        provision_node_id=line,
        provision_cost_category_id=category,
        provision_subproject_id=subproject,
        provision_task_lineage_id=None if entry.provision_task_id is None else task.lineage_id,
        occurrence_cost=None,
        severity=NOUGHT,
        **_stamp(act),
    )
    session.add(evaluation)
    session.flush()
    if entry.first_line is not None:
        # The write of the own estimate records the severity and the provision it gives the risk.
        write_first_line(
            session, Place(project_id, revision_id, structure_id), entry.first_line, bearer, writer
        )
    session.add(
        RiskReview(
            project_id=project_id,
            id=new_id(),
            risk_id=risk_id,
            revision_id=revision_id,
            reviewed_on=current_day(act.at),
            probability=entry.probability,
            severity=evaluation.severity,
            state=IDENTIFIED,
            created_at=act.at,
            created_by=act.author,
        )
    )
    session.flush()
    return risk_id


def _identity_revision(facts: ProjectFacts) -> UUID:
    """Give the current revision a change of identity is judged in; or refuse (409).

    A terminal project, then one without a current revision. The background task is not judged: the
    identity, a datum of the project, does not wait for its end (``updateRisk``, #7609).
    """
    if is_terminal(facts.state):
        raise refuse(PROJECT_NOT_TERMINAL)
    if facts.current_revision_id is None:
        raise refuse(CURRENT_REVISION_EXISTS)
    return facts.current_revision_id


def change_identity(
    session: Session, project_id: UUID, change: RiskIdentityChange, act: Act
) -> None:
    """Write the identity of a risk at the counter read, a datum of the project (H-02, #1783).

    Refused on a terminal project, then on a project without a current revision (409), read of its
    facts before any lock and judged again under the lock of the project; then if the risk is
    unknown or not evaluated in the current revision (404), at another version (412), then occurred
    there (409). A change that changes nothing writes nothing; a description or notes not sent stay
    the risk's.

    A new label renames the own estimate and the provision line of the risk in the current
    revision, as the declaration named them: outside the history, like the identity (H-02), the
    revisions marked keeping the names they were marked with (#3980). The own estimate is locked
    before the risk, as every write of its tree locks them. The current revision is held before the
    project: the guard of its tables shares its lock when the label is written, and an abandonment
    or a marking holds the revision while it waits for the project (#7657). Nothing is decided on
    the revision held: the project, read under its lock, names the current one, or none.
    """
    _identity_revision(project_facts(session, project_id))
    hold_current_revision(session, project_id)
    revision_id = _identity_revision(lock_project(session, project_id))
    pending = evaluation_of(session, project_id, change.risk_id, revision_id)
    if pending is not None:
        structure_facts(session, project_id, pending.structure_id, lock=True)
    risk = found_risk(session, project_id, change.risk_id, lock=True)
    # The entries of the risk judge its evaluation under its lock, not under that of the project,
    # so the one read before the locks may be stale: it is read again, under the lock of the risk,
    # which every write of its state holds.
    evaluation = evaluation_of(session, project_id, change.risk_id, revision_id)
    if evaluation is None:
        raise NotFoundError(NOT_FOUND)
    if risk.lock_version != change.lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": risk.lock_version}
        )
    if evaluation.state == OCCURRED:
        raise refuse(RISK_NOT_OCCURRED)
    written = (
        change.label,
        risk.description if isinstance(change.description, Omitted) else change.description,
        (
            risk.mitigation_notes
            if isinstance(change.mitigation_notes, Omitted)
            else change.mitigation_notes
        ),
    )
    if written == (risk.label, risk.description, risk.mitigation_notes):
        return
    renamed = written[0] != risk.label
    risk.label, risk.description, risk.mitigation_notes = written
    risk.updated_at, risk.updated_by = act.at, act.author
    before = risk.lock_version
    risk.lock_version += 1
    session.flush()
    # The identity is no entry of the history and no entry restores it: its counter, which the
    # entries of the risk are judged on, is carried to them, so that it is no conflict (US-2590/L2).
    carry_everywhere(session, project_id, {risk.id: (before, risk.lock_version)})
    if renamed:
        _rename_in_revision(session, (project_id, evaluation), written[0], act)


def _rename_in_revision(
    session: Session, held: tuple[UUID, RiskEvaluation], label: str, act: Act
) -> None:
    """Name the own estimate and the provision line an evaluation holds by the label of its risk."""
    project_id, evaluation = held
    rename_own_estimate(session, project_id, evaluation.structure_id, label, act)
    line = evaluation.provision_node_id
    main = aimed_structure(session, project_id, evaluation.revision_id, None)
    if line is not None and main is not None:
        rename_provision(session, Place(project_id, evaluation.revision_id, main), line, label, act)


def _stamp(act: Act) -> dict[str, object]:
    """Give the audit columns of a row the act writes (WF-DAT-0070)."""
    return {
        "created_at": act.at,
        "created_by": act.author,
        "updated_at": act.at,
        "updated_by": act.author,
    }
