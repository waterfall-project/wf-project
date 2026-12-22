# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The update of a differential from the main structure: what each module finds and writes of it.

Three structures play in it (EP-08, "La base d'un différentiel et sa mise à jour"): the main
structure, a differential, and its base — the main structure as it was when the differential copied
it, or at its last update. What a structure designates is its gap to its base, by the lineage; the
update carries into the differential what the main structure has received since the base — its own
gap to the same base —, without changing what the differential designates, and signals what it
keeps against it (``kept``, four rules).

Two registries of this module, on the model of the merge (``merging``), that the planning and the
estimate fill at the import of their interface, the planning first: the revisions do not read the
nodes nor the lines of a structure. Each module gives its part of what the update carries and keeps
— the planning its tasks and links, the estimate its lines —, by one function
(``register_rebase``): called while the report is computed (``StructureRebasing.applying`` false),
it writes nothing; called by the application (``rebaseCostStructure``, US-3050/L4), under the lock
of the project and of the three structures, it writes what the very same computation finds, so that
what the report presented is what is written. Then, once every part has given its own
(``register_rebase_end``), what is judged once on the differential the update leaves: the engine of
the dates replayed, the loops, the links forbidden, the horizon (WF-PLA-0030, WF-PLA-0150). A part
may hand what it computed to those after it and to the end (``StructureRebasing.shared``). The
parts are in the forms of the contract (``ImportDifference``, ``ReportRefusal``): the API validates
them against its models.

Neither the parts of the update nor what a structure designates name the nature of the
differential: the own estimate of a risk whole, which has its base, takes them up as they are
(EP-30, "La recomposition, la mise à jour et l'élagage"). Only its conditions differ: the own
estimate of a risk occurred, consumed, is not updated, nor a pruned one before its recomposition
(``rebase_conditions``). What the update records besides of a risk — its severity and its
provision — is the risks' (``core/risks``), which depend on this module and not the reverse.

``rebase_report`` gives the report before an update (``getStructureRebaseReport``): the structure
judged as its update is (``rebase_conditions``), the parts asked, writing nothing, and the counters
of the two structures read, which the confirmation sends back.

``rebased_structure`` is what the application leaves of the structures themselves, once the nodes
are written: the differential bears the counter of the main structure, which it is up to date at,
and names the base of that counter, shared with the branches up to date (EP-45); an own estimate
takes the start of the main structure too, as at its birth (EP-30, "Tables et migrations").

``is_own_estimate`` tells the API which permission guards the update of a structure: that of the
entry of the risks for an own estimate, that of the opening of a differential otherwise (EP-30).

Written by US-3050/L3; the application by US-3050/L4; extended to the own estimate by US-3090/L1.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select, update

from waterfall.core.projects.interface import (
    TERMINAL,
    no_background_task_running,
    project_facts,
)
from waterfall.core.revisions.commands import RebaseState, rebase_conditions
from waterfall.core.revisions.interface.base_sharing import BaseState, SharedBase, shared_base
from waterfall.core.revisions.interface.bases import branch_base
from waterfall.core.revisions.interface.merging import by_change
from waterfall.core.revisions.interface.own_estimates import own_estimate_state_of
from waterfall.core.revisions.interface.shared import RISK, bears_main_counter, refuse
from waterfall.core.revisions.interface.structures import AMENDMENT, BASE, MAIN, structure_facts
from waterfall.core.revisions.registry import Registry
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act


@dataclass(frozen=True, slots=True)
class StructureRebasing:
    """An update of a differential from the main structure of its revision, in its transaction.

    ``structure_id`` the differential updated, ``base_id`` its base; ``applying`` tells the
    application, which writes, from the report, which writes nothing. ``shared`` what a part
    computes once for the parts after it and the end, under a key of its own. ``imposed`` the
    identifier of each node the update creates in the differential, by lineage: those the witness
    imposes (US-3150/L1); a node not named is drawn.
    """

    session: Session
    project_id: UUID
    revision_id: UUID
    main_structure_id: UUID
    structure_id: UUID
    base_id: UUID
    act: Act
    applying: bool
    shared: dict[str, object] = field(default_factory=dict[str, object])
    imposed: Mapping[UUID, UUID] = field(default_factory=dict[UUID, UUID])


@dataclass(frozen=True, slots=True)
class RebasePart:
    """What a module finds of an update, each in the form of the contract, empty when nothing.

    ``differences`` as ``ImportDifference`` — what the update carries, ``added``, ``updated``,
    ``removed``, and what the differential keeps, ``kept`` —, ``refusals`` as ``ReportRefusal``.
    """

    differences: tuple[Mapping[str, object], ...] = ()
    refusals: tuple[Mapping[str, object], ...] = ()

    @property
    def signals(self) -> bool:
        """Tell whether the update must be presented before it is applied (WF-RIS-0070).

        It signals when it keeps a value against the project (``kept``) or a reason refuses it;
        what it carries alone, and the severity it computes again, are no signal (EP-30, decision
        of the author of 2026-11-21).
        """
        return bool(self.refusals) or any(each["change"] == "kept" for each in self.differences)


@dataclass(frozen=True, slots=True)
class RebaseReport:
    """The report before the update of a differential (``StructureRebaseReport``).

    The counters of the main structure and of the differential read, and what the modules find.
    """

    main_structure_lock_version: int
    structure_lock_version: int
    found: RebasePart


# What each module finds and writes of an update, in the order of registration: the planning
# before the estimate, whose lines name its tasks.
_REBASES: Registry[Callable[[StructureRebasing], RebasePart]] = Registry("revisions.rebase")
# What is judged once every part has given its own, in the order of registration.
_ENDS: Registry[Callable[[StructureRebasing], RebasePart]] = Registry("revisions.rebase_end")


def register_rebase(part: Callable[[StructureRebasing], RebasePart]) -> Callable[[], None]:
    """Add the part a module takes of an update after those registered; give its withdrawal.

    A module registers at the import of its interface, which imports this one first.
    """
    return _REBASES.register(part)


def register_rebase_end(end: Callable[[StructureRebasing], RebasePart]) -> Callable[[], None]:
    """Add what a module judges once all the parts of an update are given; give its withdrawal.

    Called once per update, after every part registered by ``register_rebase``, whatever the
    order of the imports.
    """
    return _ENDS.register(end)


def rebase_parts(rebasing: StructureRebasing) -> RebasePart:
    """Give what every module registered finds of an update, the parts then the ends; empty if none.

    The differences in the order of their change — added, updated, removed, kept —, each in the
    order of the parts; the refusals in the order of the parts. A difference of a change unknown
    is a defect of the module that gave it (``MergePartError``).
    """
    found = [part(rebasing) for part in _REBASES.entries()]
    found += [end(rebasing) for end in _ENDS.entries()]
    return RebasePart(
        differences=by_change([each for part in found for each in part.differences], "rebase"),
        refusals=tuple(each for part in found for each in part.refusals),
    )


def rebasing_of(
    session: Session,
    structure: tuple[UUID, UUID, UUID],
    act: Act,
    *,
    applying: bool,
    running: UUID | None = None,
) -> tuple[StructureRebasing, CostStructure, CostStructure]:
    """Judge the update of a structure and give it, with the rows of the main and the differential.

    ``structure`` is the project, the revision and the structure the path names; 404 for a
    revision or a structure that is not of them, a base included, which no operation serves. Then
    refused by the first condition the command ``rebase`` lacks (409, ``rebase_conditions``): only
    a differential not merged of the current revision, out of date, is updated, and the own
    estimate of a risk not occurred, whole and out of date (EP-30). The rows are read as they are:
    the application locks them before (US-3050/L4). ``running`` the background task that updates
    it, which is not counted: the occurrence that opens the revision (EP-30, "La survenance").
    """
    project_id, revision_id, structure_id = structure
    state, main, differential = judged_structure(session, structure, running)
    missing = rebase_conditions(state)
    if missing:
        raise refuse(missing[0])
    base_id = branch_base(session, project_id, structure_id)
    if base_id is None:
        raise NotFoundError(NOT_FOUND)
    rebasing = StructureRebasing(
        session, project_id, revision_id, main.id, structure_id, base_id, act, applying=applying
    )
    return rebasing, main, differential


def judged_structure(
    session: Session, structure: tuple[UUID, UUID, UUID], running: UUID | None = None
) -> tuple[RebaseState, CostStructure, CostStructure]:
    """Read what the update or the recomposition of a structure judges; the main row, its row.

    ``structure`` is the project, the revision and the structure the path names; 404 for a
    revision or a structure that is not of them, a base included, which no operation serves. The
    rows are read as they are, the caller's locks taken or not (US-3050/L4, US-3070/L5).
    ``running`` the background task that writes, which is not counted.
    """
    project_id, revision_id, structure_id = structure
    status = session.scalar(
        select(Revision.status).where(Revision.project_id == project_id, Revision.id == revision_id)
    )
    rows = session.scalars(
        select(CostStructure).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.kind != BASE,
        )
    )
    held = {row.id: row for row in rows}
    if status is None or structure_id not in held:
        raise NotFoundError(NOT_FOUND)
    project = project_facts(session, project_id)
    [main] = [row for row in held.values() if row.kind == MAIN]
    differential = held[structure_id]
    own = (
        own_estimate_state_of(differential, main.lock_version)
        if differential.kind == RISK
        else None
    )
    state = RebaseState(
        terminal=project.state in TERMINAL,
        current=project.current_revision_id == revision_id,
        no_task_running=no_background_task_running(session, project_id, running),
        differential=differential.kind == AMENDMENT and not differential.is_merged,
        out_of_date=not bears_main_counter(differential, main.lock_version),
        own_estimate=own is not None,
        consumed=own is not None and own.consumed,
        pruned=own is not None and own.pruned,
    )
    return state, main, differential


def rebase_report(session: Session, structure: tuple[UUID, UUID, UUID], act: Act) -> RebaseReport:
    """Give what the update of a differential would do (``getStructureRebaseReport``).

    Writes nothing; judged as the update is (``rebasing_of``), the parts asked, the counters read.
    """
    rebasing, main, differential = rebasing_of(session, structure, act, applying=False)
    return RebaseReport(
        main_structure_lock_version=main.lock_version,
        structure_lock_version=differential.lock_version,
        found=rebase_parts(rebasing),
    )


def rebased_structure(rebasing: StructureRebasing) -> SharedBase:
    """Make a differential up to date, naming the base of the main structure as it stands; give it.

    To be called under the lock of the three structures, once the nodes are written: the
    differential bears the counter the main structure bears now (``main_lock_version``), and is
    out of date since no instant any more (``out_of_date_since``, US-4230); it names the base of
    that counter — another branch's already up to date, or one born empty, which the caller fills
    with the nodes of the main structure (``shared_base``) —, the base it named left as it is, for
    the caller to release if it was its last branch: no base is written for one branch (EP-45). An
    own estimate takes the start of the main structure too, which it is born with and which it does
    not enter (EP-30). The counter of the differential advances with the replay of its dates, not
    here; the main structure is not written. Written by statements: the caller gives up the rows it
    read.
    """
    session, project_id = rebasing.session, rebasing.project_id
    main = structure_facts(session, project_id, rebasing.main_structure_id, lock=False)
    label = structure_facts(session, project_id, rebasing.structure_id, lock=False).label
    # The column as the main structure holds it, null if it is: ``main.planning_start_on`` is
    # derived when the column is null, a value the main structure does not bear.
    start = session.scalar(
        select(CostStructure.planning_start_on).where(
            CostStructure.project_id == project_id, CostStructure.id == rebasing.main_structure_id
        )
    )
    state = BaseState(main.lock_version, start, main.scheduled_at)
    base = shared_base(session, (project_id, rebasing.revision_id), state, (label, rebasing.act))
    session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == rebasing.structure_id)
        .values(
            main_lock_version=main.lock_version,
            out_of_date_since=None,
            base_id=base.base_id,
            updated_at=rebasing.act.at,
            updated_by=rebasing.act.author,
        )
        .execution_options(synchronize_session=False)
    )
    # An own estimate starts on the day the main structure does, as its birth writes it
    # (``own_estimate_birth``).
    session.execute(
        update(CostStructure)
        .where(
            CostStructure.project_id == project_id,
            CostStructure.id == rebasing.structure_id,
            CostStructure.kind == RISK,
        )
        .values(planning_start_on=main.planning_start_on)
        .execution_options(synchronize_session=False)
    )
    session.flush()
    return base


def is_own_estimate(
    session: Session, project_id: UUID, revision_id: UUID, structure_id: UUID
) -> bool:
    """Tell whether a structure of a revision is the own estimate of a risk; false for any other.

    False too for a structure that is not of the revision, which the update refuses as unknown
    (404). The kind of a structure never changes: it may be read before the update takes its locks.
    """
    kind = session.scalar(
        select(CostStructure.kind).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.id == structure_id,
        )
    )
    return kind == RISK
