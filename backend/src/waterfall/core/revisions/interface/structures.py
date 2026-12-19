# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The cost structures of a revision: its main one here (WF-REV-0100), and their commands.

The main structure is created with the first revision of a project, and is its only one; a
revision created from a marked one takes up its structures but the merged ones (``is_merged``: an
amendment consumed by its merge, the own estimate of a risk that occurred), each under an
identifier of its own and the lineage of the one it copies (WF-DAT-0030, #1759). The amendments
and the risks' own come with EP-08, which adds their kinds.

The date a structure's planning starts on is the day of its first creation by default, which a
copy keeps (``CostStructure.planning_start_on``), and the instant its dates were computed is that
of its creation until EP-06 schedules it (``scheduled_at``): both are written at the creation and
taken up by the copy (#2170). A row the migration ``0023`` did not fill reads them as they were
derived before: the day of the creation of the origin of its lineage, which is always there — the
revision it was created in was marked, since a copy takes up only a marked revision's —, or, were
it missing, the day of its own creation rather than vanish from its list.

What the planning asks of a structure (EP-06, "Modules"): its facts, read or under its lock
(``structure_facts``), which every write of its nodes takes, and the instant of its dates moved on
with its counter (``structure_rescheduled``), at each write that redates it (US-1380/L2), or its
counter alone (``structure_counted``), at a write that can move no date (US-2250); the
condition of the phase an entry lacks, by the rule its commands state
(``structure_phase_conditions``, US-1380/L4); its start and its label written
(``write_structure``, ``updateCostStructure``), and the structures of the current revisions,
their revisions read ``FOR SHARE`` (``current_structures``), which a change of the reference
redates (US-1390/L2).

A differential is born with its base (US-3050/L2): the copy of the main structure it is read
against, which no operation serves — neither listed, nor read by its identifier (``structure_facts``
refuses it as an unknown structure, but for what sweeps every structure of a revision), nor counted
by what reads the structures of a revision —, which the branches born of the same state share, which
goes with the last of them (``base_sharing``, EP-45) and which the copy of a revision takes up with
a differential not merged, its state with it (``bases``). A
differential keeps the counter the main structure bore when its base was taken: it is up to date
while the main structure bears it (``CostStructure.is_up_to_date``), and lists its update
(``rebase``) available once out of date.

The own estimate of a risk is born with its risk, in the current revision (``create_own_estimate``,
E-09; US-2570/L1), labelled as its risk, and with its base, as a differential is (EP-30,
US-3070/L3): both copies of the main structure, whose start is its own and whose counter it keeps.
Its counter is the risk's too: each time it advances — whatever writes the tree, once the write has
priced its lines —, or its base's, the modules registered follow it
(``register_own_estimate_counted``): the risks advance the counter of the risk and record its
severity, the gap of the totals of the own estimate and of its base (#1453, WF-RIS-0010).

Filled by US-0960. The witness loads no structure of its own: the main one is born with its
revision, the others are EP-06's and EP-07's.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import case, delete, func, select, update
from sqlalchemy.orm import aliased

from waterfall.core.projects.interface import (
    CommandAvailability,
    contributor_kind,
    current_day,
    project_facts,
)
from waterfall.core.revisions.commands import (
    DIFFERENTIAL_NATURE,
    MAIN_NATURE,
    UP_TO_DATE_NATURE,
    OwnEstimateUpdate,
    StructureNature,
    phase_conditions,
    structure_commands_of,
)
from waterfall.core.revisions.interface.base_sharing import (
    BaseState,
    release_base,
    shared_base,
)
from waterfall.core.revisions.interface.own_estimates import left_to_update, own_estimate_state_of
from waterfall.core.revisions.interface.shared import (
    AMENDMENT,
    BASE,
    FIRST_VERSION,
    MAIN,
    NEVER_BORNE,
    RISK,
    bears_main_counter,
    date_out_of_date,
    inscribe_structure,
    writing_provision,
)
from waterfall.core.revisions.registry import Registry
from waterfall.core.revisions.states import revision_state
from waterfall.core.revisions.tables import CostStructure, OwnEstimateAbandonment, Revision
from waterfall.platform.errors import NOT_FOUND, NotFoundError
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterator
    from datetime import date, datetime
    from uuid import UUID

    from sqlalchemy import ColumnElement, Select
    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import Viewer
    from waterfall.core.revisions.interface.revisions import RevisionCopy
    from waterfall.platform.audit import Act

# The kind of a differential, the amendment a negotiation prepares (``StructureKind``), is
# ``AMENDMENT``, which ``shared`` holds for the modules that cannot import this one.
# The kind of the own estimate of a risk, and that of the base of a differential, which no
# operation serves (US-3050), are ``RISK`` and ``BASE``, which ``shared`` derives from the kinds
# the table constrains.
# The label of the main structure at its creation, as the examples of the contract name it.
MAIN_LABEL = "Structure principale"


@dataclass(frozen=True, slots=True)
class StructureView:
    """A cost structure as it is read: its attributes and its commands for the reader."""

    structure_id: UUID
    revision_id: UUID
    kind: str
    label: str
    planning_start_on: date
    is_merged: bool
    commands: tuple[CommandAvailability, ...]
    lock_version: int
    risk_id: UUID | None = None
    # Whether a differential not merged, or an own estimate not consumed, is up to date; ``None``
    # for any other structure (US-3050, EP-30).
    is_up_to_date: bool | None = None
    # Whether the own estimate of a risk is pruned; ``None`` for any other structure (EP-30).
    is_pruned: bool | None = None
    # The instant since which a differential or an own estimate is out of date; ``None`` while it
    # is up to date, merged or consumed, and for one out of date since before the service kept it
    # (US-4230).
    out_of_date_since: datetime | None = None


@dataclass(frozen=True, slots=True)
class DifferentialName:
    """What names the differential to create: its label, and the identifier the witness imposes.

    The identifier is none for the service, which draws it (US-2650/L1).
    """

    label: str
    imposed: UUID | None = None


@dataclass(frozen=True, slots=True)
class OpenedDifferential:
    """A branch just created, and its base: born with it, or another branch's of the same state.

    The caller copies the main structure into the branch, and into its base when it is
    ``base_born`` (EP-45).
    """

    structure_id: UUID
    base_id: UUID
    base_born: bool = True


@dataclass(frozen=True, slots=True)
class OwnEstimateCounted:
    """The own estimate of a risk whose counter just advanced, in the transaction of the write.

    Under the lock of the structure, once the write has written and priced its lines, made at
    ``at``: what the followers write of the main structure is of that write (US-4230). ``base``
    tells that the structure written is its base, priced again or redated (EP-30): what the risk
    designates does not change.
    """

    session: Session
    project_id: UUID
    revision_id: UUID
    structure_id: UUID
    risk_id: UUID
    at: datetime
    base: bool = False


# What follows the counter of the own estimate of a risk, in the order of registration.
_OWN_ESTIMATES: Registry[Callable[[OwnEstimateCounted], None]] = Registry(
    "revisions.own_estimate_counted"
)


def register_own_estimate_counted(
    follower: Callable[[OwnEstimateCounted], None],
) -> Callable[[], None]:
    """Add what follows the counter of the own estimate of a risk; give its withdrawal.

    The risks register at the import of their interface (EP-08, US-2570/L1).
    """
    return _OWN_ESTIMATES.register(follower)


def _counted(
    session: Session, place: tuple[UUID, UUID], at: datetime, values: dict[str, object]
) -> int:
    """Advance the counter of a structure with the values given; give it, its followers told.

    ``place`` the project and the structure, ``at`` the instant of the write. The own estimate of a
    risk tells what follows it (``register_own_estimate_counted``). The main structure, written for
    a provision line (``provision_written``), carries the own estimates of its revision that were up
    to date over to its new counter: the counter advances by one under the lock of the structure, so
    those that bore the one before were up to date until now (EP-30). A consumed own estimate, which
    its risk's occurrence merged, has no update left and is not carried over, as
    ``keep_differential_states`` leaves it. The base of the counter before takes the new one: it
    holds no provision line, and is the state of the main structure still (EP-45). Those the write
    puts out of date are dated by it (``date_out_of_date``).
    """
    project_id, structure_id = place
    row = session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == structure_id)
        .values(lock_version=CostStructure.lock_version + 1, **values)
        .returning(
            CostStructure.lock_version,
            CostStructure.revision_id,
            CostStructure.risk_id,
            CostStructure.kind,
        )
        .execution_options(synchronize_session=False)
    ).first()
    if row is None:
        raise NotFoundError(NOT_FOUND)
    counter, revision_id, risk_id, kind = row
    if kind == MAIN:
        date_out_of_date(session, (project_id, revision_id), counter, at)
    if kind == MAIN and writing_provision(session):
        session.execute(
            update(CostStructure)
            .where(
                CostStructure.project_id == project_id,
                CostStructure.revision_id == revision_id,
                CostStructure.kind.in_((RISK, BASE)),
                CostStructure.is_merged.is_(False),
                CostStructure.main_lock_version == counter - 1,
            )
            .values(main_lock_version=counter)
            .execution_options(synchronize_session=False)
        )
        # The statement does not synchronize the session: an own estimate or a base it holds reads
        # its counter again, as ``rename_own_estimates`` does of a label (#4041).
        for held in tuple(session.identity_map.values()):
            if isinstance(held, CostStructure) and held.kind in (RISK, BASE):
                session.expire(held, ["main_lock_version"])
    followed = [(structure_id, risk_id)]
    if kind == BASE:
        # The base of an own estimate written — priced again, redated at the opening of a revision
        # — changes the gap its severity is (EP-30, "La gravité et la provision"): the followers of
        # each own estimate that names it are told, as for a write of the own estimate (EP-45).
        followed = session.execute(
            select(CostStructure.id, CostStructure.risk_id)
            .where(CostStructure.project_id == project_id, CostStructure.base_id == structure_id)
            .order_by(CostStructure.id)
        ).all()
    for own, risk in followed:
        if risk is not None:
            counted = OwnEstimateCounted(
                session, project_id, revision_id, own, risk, at, base=kind == BASE
            )
            for follower in _OWN_ESTIMATES.entries():
                follower(counted)
    return counter


def create_main_structure(session: Session, project_id: UUID, revision_id: UUID, act: Act) -> UUID:
    """Create the main structure of the first revision of a project, its only one (WF-REV-0100)."""
    structure_id = new_id()
    session.add(
        CostStructure(
            project_id=project_id,
            id=structure_id,
            revision_id=revision_id,
            kind=MAIN,
            label=MAIN_LABEL,
            is_merged=False,
            lineage_id=structure_id,
            planning_start_on=current_day(act.at),
            scheduled_at=act.at,
            lock_version=FIRST_VERSION,
            created_at=act.at,
            created_by=act.author,
            updated_at=act.at,
            updated_by=act.author,
        )
    )
    session.flush()
    return structure_id


def delete_own_estimate(session: Session, project_id: UUID, structure_id: UUID) -> None:
    """Delete the own estimate of a risk deleted with it, its nodes already deleted (US-2590/L1).

    The structure is locked by the caller, which has deleted the evaluation that names it and the
    nodes it holds, and those of its base if it was its last branch; what it abandons goes with it,
    then its base after it, which it names, if no other branch names it (EP-30, EP-45).
    """
    _delete_abandonments(session, project_id, OwnEstimateAbandonment.structure_id == structure_id)
    own = session.scalars(
        select(CostStructure).where(
            CostStructure.project_id == project_id,
            CostStructure.id == structure_id,
            CostStructure.kind == RISK,
        )
    ).one()
    base_id = own.base_id
    session.delete(own)
    session.flush()
    release_base(session, project_id, base_id)


def consume_own_estimate(session: Session, project_id: UUID, structure_id: UUID) -> None:
    """Mark the own estimate of a risk occurred merged, its counter advanced (WF-RIS-0060).

    The occurrence consumes it: it is read ``is_merged`` in the revision it occurred in, and the
    next revision does not take its content up (``copy_structures``, ``copy_consumed_estimate``).
    Under the lock of the structure, which the caller holds; the followers of an own estimate
    counted (``register_own_estimate_counted``) are not told, the risk being written by the caller.
    """
    session.execute(
        update(CostStructure)
        .where(
            CostStructure.project_id == project_id,
            CostStructure.id == structure_id,
            CostStructure.kind == RISK,
        )
        .values(is_merged=True, lock_version=CostStructure.lock_version + 1)
        .execution_options(synchronize_session=False)
    )


def copy_consumed_estimate(copy: RevisionCopy, structure_id: UUID) -> UUID:
    """Copy the own estimate of a risk occurred into the revision opened, empty; give its copy.

    The evaluation of a risk occurred is taken up by the next revision, with its cost at occurrence,
    and it names a structure of its own revision and of its risk: the structure is copied as the
    row it is — merged, its lineage and its start kept — but not its content, which the occurrence
    consumed and which is read in the revision it occurred in (WF-REV-0100, WF-RIS-0060). Its nodes,
    its lines and its images are not taken up: ``copy_structures`` leaves it out of the identifiers
    the copies of the planning and of the estimate follow. Empty, it holds no difference to be exact
    against a marked revision: a pruned one's copy names none (``pruned_revision_id`` null).
    """
    row = copy.session.scalars(
        select(CostStructure).where(
            CostStructure.project_id == copy.project_id, CostStructure.id == structure_id
        )
    ).one()
    copied = new_id()
    copy.session.add(
        CostStructure(
            project_id=copy.project_id,
            id=copied,
            revision_id=copy.target,
            kind=row.kind,
            label=row.label,
            is_merged=True,
            lineage_id=row.lineage_id,
            risk_id=row.risk_id,
            main_lock_version=NEVER_BORNE,
            pruned_revision_id=None,
            planning_start_on=row.planning_start_on,
            scheduled_at=row.scheduled_at or row.created_at,
            lock_version=FIRST_VERSION,
            created_at=copy.at,
            created_by=copy.author,
            updated_at=copy.at,
            updated_by=copy.author,
        )
    )
    copy.session.flush()
    return copied


def create_differential(
    session: Session,
    revision: tuple[UUID, UUID],
    main: StructureFacts,
    named: DifferentialName,
    act: Act,
) -> OpenedDifferential:
    """Create a differential in a revision, naming the base of its state; give them.

    ``revision`` is the project and the revision, ``main`` the facts of its main structure, read
    under its lock. The differential starts its planning the day the main structure does and holds
    its dates as it computed them (``scheduled_at``); its nodes are copied after it
    (``open_differential``). It keeps the counter of the main structure read: it is up to date while
    the main structure bears it (US-3050). Its base is that of the counter, which another branch
    born of the same state made, or which is born empty with it (``shared_base``, EP-45). The
    lineage of each structure is its own: the next revision copies them under it (WF-REV-0100,
    WF-DAT-0030). The label is not unique: several differentials coexist. ``named`` the label, and
    the identifier the witness imposes on the differential, none for the service (US-2650/L1); the
    base is drawn.
    """
    project_id, revision_id = revision
    structure_id = named.imposed or new_id()
    state = BaseState(main.lock_version, main.planning_start_on, main.scheduled_at)
    base = shared_base(session, revision, state, (named.label, act))
    session.add(
        CostStructure(
            project_id=project_id,
            id=structure_id,
            revision_id=revision_id,
            kind=AMENDMENT,
            label=named.label,
            is_merged=False,
            lineage_id=structure_id,
            base_id=base.base_id,
            main_lock_version=main.lock_version,
            planning_start_on=main.planning_start_on,
            scheduled_at=main.scheduled_at,
            lock_version=FIRST_VERSION,
            created_at=act.at,
            created_by=act.author,
            updated_at=act.at,
            updated_by=act.author,
        )
    )
    session.flush()
    return OpenedDifferential(structure_id, base.base_id, base.born)


def copy_structures(copy: RevisionCopy) -> None:
    """Copy the structures of the source but the merged ones, each keeping its lineage (#1759).

    The own estimate of a risk keeps its risk (``risk_id``, EP-08), which is not revised. A base
    that a branch copied names is copied once, before the branches, each naming its copy; that of
    a merged differential alone is not copied, as its differential is not (US-3050, WF-REV-0100,
    EP-45). An own estimate pruned is copied pruned, naming what it is exact against: the marked
    revision, or the copy of its base, which its update reads (US-4890). A differential's counter
    of the main
    structure is ``NEVER_BORNE`` here, the main structure of the copy never bearing it: the state of
    each differential is given once every table is copied and the main structure redated
    (``keep_differential_states``).

    Each is copied under an identifier of its own, the one the witness imposes if it does
    (``RevisionCopy.imposed``, US-2650/L1). Each keeps the date its planning starts on and the
    instant its dates were computed (#2170): a
    null date stays null, read by the lineage the copy keeps; a null instant is the creation of the
    structure copied. The planning then redates, at the opening, those that hold a node, with the
    reference of the day (``redate_copy``, EP-06).
    """
    rows = copy.session.scalars(
        select(CostStructure)
        .where(
            CostStructure.project_id == copy.project_id,
            CostStructure.revision_id == copy.source,
            CostStructure.is_merged.is_(False),
        )
        .order_by(CostStructure.id)
    ).all()
    named = {row.base_id for row in rows if row.base_id is not None}
    # The bases before the branches, which name their copies.
    for row in sorted(rows, key=lambda row: row.kind != BASE):
        if row.kind == BASE and row.id not in named:
            continue
        copied = copy.imposed.structure(row.kind, row.lineage_id) or new_id()
        copy.identifiers[row.id] = copied
        copy.session.add(
            CostStructure(
                project_id=copy.project_id,
                id=copied,
                revision_id=copy.target,
                kind=row.kind,
                label=row.label,
                is_merged=False,
                lineage_id=row.lineage_id,
                risk_id=row.risk_id,
                base_id=None if row.base_id is None else copy.identifiers[row.base_id],
                main_lock_version=None if row.main_lock_version is None else NEVER_BORNE,
                pruned=row.pruned,
                pruned_revision_id=row.pruned_revision_id,
                # Taken up with its state (``keep_differential_states``): one out of date stays so
                # since the same write (US-4230).
                out_of_date_since=row.out_of_date_since,
                planning_start_on=row.planning_start_on,
                scheduled_at=row.scheduled_at or row.created_at,
                lock_version=FIRST_VERSION,
                created_at=copy.at,
                created_by=copy.author,
                updated_at=copy.at,
                updated_by=copy.author,
            )
        )
    copy.session.flush()


def delete_structures(session: Session, project_id: UUID, revision_id: UUID) -> None:
    """Delete the structures of a revision being abandoned, row by row (WF-DAT-0010).

    What the own estimates abandon first, then the branches, which name their bases, then the
    bases (US-3050, EP-30, EP-45).
    """
    _delete_abandonments(session, project_id, OwnEstimateAbandonment.revision_id == revision_id)
    rows = session.scalars(
        select(CostStructure).where(
            CostStructure.project_id == project_id, CostStructure.revision_id == revision_id
        )
    ).all()
    for row in sorted(rows, key=lambda row: row.kind == BASE):
        if row.kind == BASE:
            session.flush()
        session.delete(row)
    session.flush()


def _delete_abandonments(
    session: Session, project_id: UUID, criterion: ColumnElement[bool]
) -> None:
    """Delete what own estimates abandon, of a project, as the criterion retains (EP-30)."""
    session.execute(
        delete(OwnEstimateAbandonment)
        .where(OwnEstimateAbandonment.project_id == project_id, criterion)
        .execution_options(synchronize_session=False)
    )


def _structures(
    session: Session, project_id: UUID, revision_id: UUID
) -> list[tuple[CostStructure, datetime]]:
    """Read the structures of a revision, the main one first, with the birth of their lineage.

    A structure whose lineage lost its origin is born with itself: it is listed all the same. The
    bases are not read (US-3050).
    """
    origin = aliased(CostStructure)
    rows = session.execute(
        select(CostStructure, func.coalesce(origin.created_at, CostStructure.created_at))
        .outerjoin(
            origin,
            (origin.project_id == CostStructure.project_id)
            & (origin.id == CostStructure.lineage_id),
        )
        .where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.kind != BASE,
        )
        .order_by((CostStructure.kind != MAIN), CostStructure.label, CostStructure.id)
    ).all()
    return [(row[0], row[1]) for row in rows]


def revision_structures(session: Session, project_id: UUID, revision_id: UUID) -> tuple[UUID, ...]:
    """Give the structures of a revision, in the order of their identifiers, unlocked.

    The caller locks them (``structure_facts``, ``lock=True``, ``base=True``), in that order. The
    bases come with the others: what prices or redates every structure of a revision writes them
    too, so that a differential and its base are read alike (US-3050).
    """
    return tuple(
        session.scalars(
            select(CostStructure.id)
            .where(CostStructure.project_id == project_id, CostStructure.revision_id == revision_id)
            .order_by(CostStructure.id)
        )
    )


def structure_counters(
    session: Session, project_id: UUID, revision_id: UUID
) -> tuple[tuple[UUID, int], ...]:
    """Give the counter of every structure of a revision, by identifier, bases and estimates too.

    What the key of the cache of the indicators reads: every write of a structure advances its
    counter under its lock, a differential or the own estimate of a risk as the main structure
    (``structure_counted``), and one that opens or ends moves the list (US-2630/L1, #3629).
    """
    return tuple(
        (row[0], row[1])
        for row in session.execute(
            select(CostStructure.id, CostStructure.lock_version)
            .where(CostStructure.project_id == project_id, CostStructure.revision_id == revision_id)
            .order_by(CostStructure.id)
        )
    )


@contextmanager
def structure_counter_kept(
    session: Session, project_id: UUID, structure_id: UUID
) -> Iterator[None]:
    """Give the counter of a structure of the witness back as it was before the block (its loader).

    The recomposition of an own estimate pruned against its base by the marking of a merge, which
    the screen makes as it opens its grid, advances it; the examples, which tell the update that
    follows and not the recomposition, do not count it (US-4890/L1).
    """
    where = (CostStructure.project_id == project_id, CostStructure.id == structure_id)
    counter = session.scalar(select(CostStructure.lock_version).where(*where))
    yield
    if counter is not None:
        session.execute(
            update(CostStructure)
            .where(*where)
            .values(lock_version=counter)
            .execution_options(synchronize_session=False)
        )
        session.expire_all()


def _up_to_date(row: CostStructure, main_counter: int | None) -> bool | None:
    """Tell whether a differential, or an own estimate, is up to date; ``None`` for another.

    Up to date while the main structure bears the counter its base was taken at (US-3050), the own
    estimate of a risk alike, whole or pruned (EP-30); a merged differential, or a consumed own
    estimate, has no update left, and says nothing of it.
    """
    if row.kind not in (AMENDMENT, RISK) or row.is_merged:
        return None
    return bears_main_counter(row, main_counter)


def _out_of_date_since(row: CostStructure, main_counter: int | None) -> datetime | None:
    """Give the instant since which a structure is out of date, as its reading says it (US-4230).

    The column, for a differential or an own estimate out of date; ``None`` for any other
    structure, the main one, one up to date, merged or consumed, as the contract says it: the row
    of a structure merged or consumed out of date keeps the date it had, which nothing clears.
    """
    return row.out_of_date_since if _up_to_date(row, main_counter) is False else None


def _nature(row: CostStructure, main_counter: int | None) -> StructureNature | OwnEstimateUpdate:
    """Tell what the commands of a structure read of it: the main one, a differential not merged.

    ``main_counter`` that of the main structure of its revision: a differential up to date has
    nothing to carry over (US-3050). Of the own estimate of a risk not consumed, whether it is
    pruned and up to date, which its update reads; that of a risk occurred, consumed, has no
    update left (EP-30).
    """
    if row.kind == MAIN:
        return MAIN_NATURE
    if row.kind == AMENDMENT:
        if row.is_merged:
            return "amendment"
        return UP_TO_DATE_NATURE if _up_to_date(row, main_counter) else DIFFERENTIAL_NATURE
    if row.kind == RISK and not row.is_merged:
        state = own_estimate_state_of(row, main_counter)
        return OwnEstimateUpdate(pruned=state.pruned, up_to_date=state.up_to_date)
    return "risk"


def list_cost_structures(
    session: Session, project_id: UUID, revision_id: UUID, viewer: Viewer
) -> list[StructureView]:
    """List the structures of a revision, with their commands (``listCostStructures``); or 404.

    The bases are not listed (US-3050).
    """
    revision = revision_state(session, project_id, revision_id)
    state = project_facts(session, project_id).state
    kind = contributor_kind(session, project_id, viewer.user_id)
    rows = _structures(session, project_id, revision_id)
    main_counter = next((row.lock_version for row, _ in rows if row.kind == MAIN), None)
    return [
        StructureView(
            structure_id=row.id,
            revision_id=row.revision_id,
            kind=row.kind,
            label=row.label,
            planning_start_on=row.planning_start_on or born.date(),
            is_merged=row.is_merged,
            commands=tuple(
                CommandAvailability(command, missing)
                for command, missing in structure_commands_of(
                    viewer.permissions,
                    kind,
                    state,
                    revision,
                    nature=_nature(row, main_counter),
                )
            ),
            lock_version=row.lock_version,
            risk_id=row.risk_id,
            is_up_to_date=_up_to_date(row, main_counter),
            is_pruned=None if row.kind != RISK else row.pruned,
            out_of_date_since=_out_of_date_since(row, main_counter),
        )
        for row, born in rows
    ]


def aimed_structure(
    session: Session, project_id: UUID, revision_id: UUID, structure_id: UUID | None
) -> UUID | None:
    """Give the structure of a revision an import aims at: the one named, or the main one.

    ``None`` when the structure named is not one of the revision — unknown, of another revision or
    of another project, or a base (US-3050) —, which the opening of an import refuses (404, EP-06).
    """
    criteria = [
        CostStructure.project_id == project_id,
        CostStructure.revision_id == revision_id,
        CostStructure.kind != BASE,
    ]
    if structure_id is None:
        criteria.append(CostStructure.kind == MAIN)
    else:
        criteria.append(CostStructure.id == structure_id)
    return session.scalar(select(CostStructure.id).where(*criteria))


def main_structures_of(
    session: Session, project_ids: Collection[UUID], revision_ids: Collection[UUID]
) -> dict[UUID, UUID]:
    """Give the main structure of each of the revisions that has one, in one statement.

    The revisions are those of the projects named, whose partitions alone are read (WF-DAT-0050).
    """
    rows = session.execute(
        select(CostStructure.revision_id, CostStructure.id).where(
            CostStructure.project_id.in_(project_ids),
            CostStructure.revision_id.in_(revision_ids),
            CostStructure.kind == MAIN,
        )
    )
    return {row[0]: row[1] for row in rows}


def structure_in_revision(
    session: Session, project_id: UUID, structure_id: UUID, revision_id: UUID
) -> UUID | None:
    """Give the structure of a revision that is ``structure_id``, or the copy of its lineage.

    An import analysed on a structure of the last marked revision applies to the copy the current
    revision holds of it (WF-INTF-0090, EP-06); ``None`` when the revision holds none, and for a
    base, which no import aims at (US-3050).
    """
    lineage = session.scalar(
        select(CostStructure.lineage_id).where(
            CostStructure.project_id == project_id,
            CostStructure.id == structure_id,
            CostStructure.kind != BASE,
        )
    )
    if lineage is None:
        return None
    return session.scalar(
        select(CostStructure.id).where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id == revision_id,
            CostStructure.lineage_id == lineage,
        )
    )


def read_cost_structure(
    session: Session, project_id: UUID, revision_id: UUID, structure_id: UUID, viewer: Viewer
) -> StructureView:
    """Read a structure of a revision as the list gives it, with its commands; or 404."""
    for view in list_cost_structures(session, project_id, revision_id, viewer):
        if view.structure_id == structure_id:
            return view
    raise NotFoundError(NOT_FOUND)


def structure_commands(
    session: Session, project_id: UUID, revision_id: UUID, structure_id: UUID, viewer: Viewer
) -> tuple[CommandAvailability, ...]:
    """Give the commands of a structure of a revision and the conditions each lacks; or 404."""
    return read_cost_structure(session, project_id, revision_id, structure_id, viewer).commands


def structure_phase_conditions(command: str, state: str, *, main: bool) -> tuple[str, ...]:
    """Name the condition of the phase of the project an entry of a structure lacks, if any.

    The rule the commands of a structure state in advance (``structure_commands``), for an entry
    sent in spite of them: on the main structure, ``project_before_in_progress`` for the estimate
    and ``project_in_progress`` for the remaining to commit; nothing for the planning, nor on
    another structure (WF-DEV-0050, WF-RAE-0040; #2494). A terminal project is judged before.
    """
    return tuple(phase_conditions(command, state, main=main))


def abandon_structure(
    session: Session, project_id: UUID, structure: StructureFacts, act: Act
) -> None:
    """Delete the row of a differential and inscribe its abandonment (``structure_abandon``).

    To be called under the lock of the structure, once the modules that hold rows of its own
    (``abandon_differential``: the history, the nodes and their facets, its base's too if it was its
    last branch) have deleted them; its base goes after it, which it names, if no other branch
    names it (US-3050, EP-45). The inscription names
    the structure by its label of the moment, in its revision, which is current and bears no name
    yet (WF-SEC-0030).
    """
    inscribe_structure(session, project_id, structure, act)
    base_id = session.scalar(
        delete(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == structure.structure_id)
        .returning(CostStructure.base_id)
        .execution_options(synchronize_session=False)
    )
    release_base(session, project_id, base_id)
    session.flush()


@dataclass(frozen=True, slots=True)
class StructureFacts:
    """What the planning reads of a structure: its revision, its kind, its start, its instant.

    ``planning_start_on`` and ``scheduled_at`` are derived as the list reads them when the
    migration left them null (#2170); ``lock_version`` is the counter of its writes, ``kind`` its
    nature; ``risk_id`` the risk whose own estimate it is, none for another kind (EP-30).
    """

    structure_id: UUID
    revision_id: UUID
    is_main: bool
    planning_start_on: date
    scheduled_at: datetime
    lock_version: int
    label: str
    kind: str = MAIN
    is_merged: bool = False
    risk_id: UUID | None = None

    @property
    def is_differential(self) -> bool:
        """Tell whether the structure is a differential, read against the main one (WF-REV-0100)."""
        return self.kind == AMENDMENT

    @property
    def is_own_estimate(self) -> bool:
        """Tell whether the structure is the own estimate of a risk (WF-RIS-0030)."""
        return self.kind == RISK

    @property
    def is_base(self) -> bool:
        """Tell whether the structure is a base, the state of the main one its branches name."""
        return self.kind == BASE


def structure_facts(
    session: Session, project_id: UUID, structure_id: UUID, *, lock: bool, base: bool = False
) -> StructureFacts:
    """Read a structure of a project; or refuse (404).

    ``lock`` takes it ``FOR UPDATE`` and reads it under the lock: every write of its nodes does,
    after the revision and the stack of the history (EP-06, "L'historique annulable"). The base of
    a differential is refused as an unknown structure, no operation serving it, unless ``base``
    asks it: what sweeps every structure of a revision to price or redate it, and the reading of a
    differential against its base (US-3050).
    """
    query = select(CostStructure).where(
        CostStructure.project_id == project_id, CostStructure.id == structure_id
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    row = session.scalars(query).first()
    if row is None or (row.kind == BASE and not base):
        raise NotFoundError(NOT_FOUND)
    start, at = row.planning_start_on, row.scheduled_at or row.created_at
    if start is None:
        origin = session.scalar(
            select(CostStructure.created_at).where(
                CostStructure.project_id == project_id, CostStructure.id == row.lineage_id
            )
        )
        start = (origin or row.created_at).date()
    return StructureFacts(
        row.id,
        row.revision_id,
        row.kind == MAIN,
        start,
        at,
        row.lock_version,
        row.label,
        row.kind,
        row.is_merged,
        row.risk_id,
    )


def structure_rescheduled(
    session: Session, project_id: UUID, structure_id: UUID, at: datetime
) -> int:
    """Move the instant of the dates of a structure on to ``at``, advance its counter; give it.

    To be called under the lock of the structure (``structure_facts``), by a write that redates it,
    once it has priced its lines: the own estimate of a risk tells what follows it.
    """
    return _counted(session, (project_id, structure_id), at, {"scheduled_at": at})


def structure_counted(session: Session, project_id: UUID, structure_id: UUID, at: datetime) -> int:
    """Advance the counter of a structure, the instant of its dates left as it is; give it.

    To be called under the lock of the structure (``structure_facts``), by a write that can move
    no date (US-2250), made at ``at``: the front leans every write on the counter, and
    ``scheduled_at`` is the instant of the last write that redated the structure, which this one
    does not. The own estimate of a risk tells what follows it; a write of the main structure dates
    the structures it puts out of date (US-4230).
    """
    return _counted(session, (project_id, structure_id), at, {})


def write_structure(
    session: Session,
    project_id: UUID,
    structure_id: UUID,
    change: tuple[date | None, str | None],
    act: Act,
) -> None:
    """Write the start and the label of a structure, each when given (``updateCostStructure``).

    To be called under the lock of the structure (``structure_facts``); its counter advances with
    the redating that follows (``structure_rescheduled``), once per write.
    """
    planning_start_on, label = change
    values: dict[str, object] = {"updated_at": act.at, "updated_by": act.author}
    if planning_start_on is not None:
        values["planning_start_on"] = planning_start_on
    if label is not None:
        values["label"] = label
    session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == structure_id)
        .values(**values)
        .execution_options(synchronize_session=False)
    )


def rename_own_estimate(
    session: Session, project_id: UUID, structure_id: UUID, label: str, act: Act
) -> None:
    """Write the label of the own estimate of a risk, its counter advancing; tell no follower.

    The risks rename it with their risk (``updateRisk``, #3980), and advance the counter of the
    risk themselves, so that the followers of the own estimate (``register_own_estimate_counted``)
    are not told a second time. To be called under the lock of the structure (``structure_facts``).
    """
    session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id == structure_id)
        .values(
            label=label,
            lock_version=CostStructure.lock_version + 1,
            updated_at=act.at,
            updated_by=act.author,
        )
        .execution_options(synchronize_session=False)
    )


def rename_own_estimates(session: Session, project_id: UUID, labels: dict[UUID, str]) -> None:
    """Label the own estimates of a revision opened by their risks' labels, in one statement.

    ``labels`` maps each own estimate to the label of its risk: the copy of a revision names them
    from the risk, not from the structures it copies (#3980). They are new, at their first version.

    The copy added their objects to the session with the label it copied, and the statement does not
    synchronize the session: the label of each object the session holds is expired, so that a
    reading by the ORM in the same transaction gives the new one (#4041).
    """
    if not labels:
        return
    session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == project_id, CostStructure.id.in_(labels))
        .values(label=case(labels, value=CostStructure.id))
        .execution_options(synchronize_session=False)
    )
    for held in tuple(session.identity_map.values()):
        if isinstance(held, CostStructure) and held.id in labels:
            session.expire(held, ["label"])


@dataclass(frozen=True, slots=True)
class CurrentStructure:
    """A structure of a current revision: its project, its revision, itself."""

    project_id: UUID
    revision_id: UUID
    structure_id: UUID


def current_structures(
    session: Session,
    *,
    lock: bool,
    reference_year: int | None = None,
    own_estimates: bool = True,
    projects: Select[UUID] | None = None,
) -> tuple[CurrentStructure, ...]:
    """Give the structures of the current revisions, in the order of (``project_id``, ``id``).

    ``reference_year`` keeps the revisions of that year of reference alone, before the lock: the
    others are not shared (US-1500/L2); ``projects``, the query of the projects whose revisions are
    kept, likewise those of these projects alone (``rate_followers``, US-4170). ``own_estimates``
    false leaves out the own estimates their update prices and their bases (``left_to_update``),
    which a change of the reference does not replay (#5083).

    ``lock`` reads their revisions ``FOR SHARE``: a revision marked or abandoned meanwhile is left
    out, and none is until the transaction ends — what a change of the reference takes before it
    locks each structure in this order to redate it (EP-06, "Ce que le cadrage décide").
    """
    query = (
        select(CostStructure.project_id, CostStructure.revision_id, CostStructure.id)
        .join(
            Revision,
            (Revision.project_id == CostStructure.project_id)
            & (Revision.id == CostStructure.revision_id),
        )
        .where(Revision.status == "draft")
        .order_by(CostStructure.project_id, CostStructure.id)
    )
    if reference_year is not None:
        query = query.where(Revision.reference_year == reference_year)
    if projects is not None:
        query = query.where(Revision.project_id.in_(projects))
    if not own_estimates:
        query = query.where(~left_to_update())
    if lock:
        query = query.with_for_update(read=True, of=Revision)
    return tuple(CurrentStructure(*row) for row in session.execute(query))
