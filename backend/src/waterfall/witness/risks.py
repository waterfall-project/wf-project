# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The risks of the witness: declared, reviewed, occurred, at the instants of the chronology.

``witness_risks.json`` (``wftools.mockwitnessrisksfile``) describes the three risks of PRJ-001; the
chronology says when each is declared, reviewed and occurs (``risk_declared``, ``risk_reviewed``,
``risk_occurred``; EP-08, "Le chargeur du témoin", US-2650/L1). Each write is made through the
interface of the risks, by the rules of the API, by the project manager of the witness at the
instant of its event:

- **the declaration** (``load_risk``) in the revision in progress, under the identifiers the
  witness imposes — the risk, its own estimate, its provision line, whose lineage is that
  identifier —, its provision under the task the description names by its lineage; its own
  estimate born whole, the copy of the main structure, then what the revision gives it entered
  (``enter_estimate``): a declaration keeps the severity of an own estimate that designates
  nothing, the review that follows it in the chronology the one so entered (WF-RIS-0010);
- **a review** (``review_risk``) at the counter of the risk read, which may dismiss it, the own
  estimate of a risk that stays identified brought up to date first;
- **the occurrence** (``load_occurrence``), its own estimate brought up to date, then merged into
  the main structure under the identifiers the examples read, then the states the description of
  the revision in progress gives the nodes merged laid.

The own estimate of a risk is a differential of the main structure (EP-30, "Le chargeur du
témoin"): what a revision gives it is entered through the interfaces of the tree — the tasks and
the lines it adds, the predecessors of a task and the line it changes, the task it abandons. It is
brought up to date by the function of the update, without a report, as an amendment is before its
merge (``bring_up_to_date``): before each marking and each merge of the chronology, and before a
write that waits for it — the entry of the revision opened, a review, the occurrence —, the nodes
it receives under the identifiers the examples read them by.
"""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import NAMESPACE_URL, UUID, uuid5

from waterfall.core.estimate.interface import LineEntry, update_line
from waterfall.core.planning.interface import (
    Place,
    PredecessorSent,
    PredecessorsEntry,
    ProgressLoad,
    Writer,
    delete_node,
    load_progress,
    load_rebase,
    load_recomposition,
    nodes_of_lineages,
    set_predecessors,
    task_of_lineage,
)
from waterfall.core.revisions.interface import (
    OWN_ESTIMATE_UP_TO_DATE,
    OWN_ESTIMATE_WHOLE,
    aimed_structure,
    own_estimate_lacks,
    structure_counter_kept,
)
from waterfall.core.risks.interface import (
    OccurrenceLoad,
    RiskEntry,
    RiskLoad,
    RiskReviewEntry,
    load_occurrence,
    load_risk,
    read_risk,
    review_risk,
    risk_counter_kept,
)
from waterfall.platform.logs import get_logger
from waterfall.witness.estimate_lines import ENTERED, write_lines
from waterfall.witness.filling import LineRow, Strict, TaskRow, node_identifier
from waterfall.witness.tasks import add_tasks

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import Viewer
    from waterfall.platform.audit import Act
    from waterfall.witness.description import Witness
    from waterfall.witness.timeline import RiskDeclared, RiskOccurred, RiskReviewed

logger = get_logger(__name__)

RISKS_FILE = "witness_risks.json"
NOT_STARTED = "not_started"
IDENTIFIED = "identified"
# The namespace the nodes of an own estimate are derived in, in a revision the examples do not read
# them in.
_NODE_NAMESPACE = uuid5(NAMESPACE_URL, "https://waterfall.example/witness/own_estimate_node")


class _Structure(Strict):
    """The own estimate of a risk in a revision."""

    revision: int
    structure_id: UUID


class _Named(Strict):
    """A node the examples name: its lineage and its identifier."""

    lineage_id: UUID
    node_id: UUID


class _Estimate(Strict):
    """What a revision enters into the own estimate of a risk, and the nodes the examples name.

    ``tasks`` and ``lines`` it adds or changes, by lineage — a task it changes by its predecessors
    —, ``removed_lineage_ids`` the tasks it abandons; ``node_ids`` the identifier of each node of
    the own estimate the examples name in ``read_in``, by lineage, which the copy and the update
    impose there, the others drawn.
    """

    revision: int
    read_in: int
    planning_start_on: date
    tasks: list[TaskRow]
    lines: list[LineRow]
    removed_lineage_ids: list[UUID]
    node_ids: list[_Named]

    def named(self, revision: int) -> dict[UUID, UUID]:
        """Give the identifiers the examples name in a revision, by lineage: none in another."""
        if revision != self.read_in:
            return {}
        return {each.lineage_id: each.node_id for each in self.node_ids}


class RiskRow(Strict):
    """A risk of the witness, as ``witness_risks.json`` describes it.

    ``merged`` the identifier of each node its occurrence merges into the main structure, by the
    lineage it has in the own estimate, which the merge keeps; empty for a risk that does not occur.
    """

    risk_id: UUID
    label: str
    description: str | None
    mitigation_notes: str | None
    probability: Decimal
    provision_task_lineage_id: UUID
    provision_cost_category_id: UUID
    provision_subproject_id: UUID | None
    provision_lineage_id: UUID
    provision_node_id: UUID
    structures: list[_Structure]
    estimates: list[_Estimate]
    merged: list[_Named]

    def structure_in(self, revision: int) -> UUID | None:
        """Give the own estimate of the risk in a revision, if the witness names it."""
        found = [each.structure_id for each in self.structures if each.revision == revision]
        return found[0] if found else None

    def estimate_in(self, revision: int) -> _Estimate | None:
        """Give what a revision enters into its own estimate, if it enters anything."""
        found = [each for each in self.estimates if each.revision == revision]
        return found[0] if found else None

    def named_in(self, revision: int) -> dict[UUID, UUID]:
        """Give the identifiers of the nodes of its own estimate the examples name in a revision."""
        return {
            lineage: node
            for each in self.estimates
            for lineage, node in each.named(revision).items()
        }


class Risks(Strict):
    """The risks of the witness, in the order of their declaration."""

    risks: list[RiskRow]

    def named(self, risk_id: UUID) -> RiskRow:
        """Give a risk the chronology names; or refuse the file."""
        for each in self.risks:
            if each.risk_id == risk_id:
                return each
        message = f"the chronology names a risk {risk_id} that {RISKS_FILE} does not"
        raise ValueError(message)

    def merged(self) -> frozenset[UUID]:
        """Give the lineages of the nodes the occurrences merge into the main structure."""
        return frozenset(node.lineage_id for risk in self.risks for node in risk.merged)

    @classmethod
    def read(cls, witness: Witness) -> Risks:
        """Read the risks of the witness; a file that strays raises."""
        return witness.read(RISKS_FILE, cls)


@dataclass(frozen=True, slots=True)
class RiskWrite:
    """Where and by whom a write of a risk is made.

    The project, its revision in progress and its number, the project manager, and the instant of
    the event.
    """

    project_id: UUID
    revision: tuple[UUID, int]
    manager: Viewer
    at: Act

    @property
    def writer(self) -> Writer:
        """Give the writer of the write: the project manager, at the instant of the event."""
        return Writer(replace(self.at, author=self.manager.user_id), None)


def declare(session: Session, risks: Risks, write: RiskDeclared, made: RiskWrite) -> None:
    """Declare a risk in the revision in progress, enter its own estimate, review it as entered."""
    risk = risks.named(write.risk_id)
    revision_id, number = made.revision
    project_id = made.project_id
    main = aimed_structure(session, project_id, revision_id, None)
    task = (
        None
        if main is None
        else task_of_lineage(session, project_id, main, risk.provision_task_lineage_id)
    )
    structure_id = risk.structure_in(number)
    if task is None or structure_id is None:
        message = f"the risk {risk.label} names no task or no own estimate in revision {number}"
        raise ValueError(message)
    entry = RiskEntry(
        label=risk.label,
        probability=risk.probability,
        description=risk.description,
        mitigation_notes=risk.mitigation_notes,
        provision_cost_category_id=risk.provision_cost_category_id,
        provision_subproject_id=risk.provision_subproject_id,
        provision_task_id=task.node_id,
    )
    load = RiskLoad(
        entry, risk.risk_id, structure_id, risk.provision_lineage_id, risk.named_in(number)
    )
    load_risk(session, project_id, load, made.writer, made.manager)
    enter_estimate(session, risk, made)


def review(session: Session, risks: Risks, write: RiskReviewed, made: RiskWrite) -> None:
    """Review a risk at the counter read, by the probability and the state of the chronology.

    The own estimate of a risk that stays identified is brought up to date first, as the screen
    does before the review: the service refuses the review of one out of date (WF-RIS-0070).
    """
    if write.state == IDENTIFIED:
        bring_up_to_date(session, risks.named(write.risk_id), made)
    read = read_risk(session, made.project_id, write.risk_id, made.revision[0], made.manager)
    entry = RiskReviewEntry(write.risk_id, write.probability, write.state, read.lock_version)
    review_risk(session, made.project_id, entry, made.writer, made.manager)


def bring_up_to_date(session: Session, risk: RiskRow, made: RiskWrite) -> bool:
    """Update the own estimate of a risk in the revision in progress if it is out of date.

    By the function of the update, without a report, as an amendment is before its merge
    (``load_rebase``): what the main structure received since is carried into it, the nodes it
    creates under the identifiers the examples name there, the others drawn; its severity and its
    provision recorded on the project of the day. Tells whether it was updated; a risk without an
    own estimate there, or one up to date, is left as it is.
    """
    revision_id, number = made.revision
    structure_id = risk.structure_in(number)
    if structure_id is None:
        return False
    lacks = own_estimate_lacks(session, made.project_id, structure_id)
    if OWN_ESTIMATE_UP_TO_DATE not in lacks:
        return False
    place = Place(made.project_id, revision_id, structure_id)
    named = risk.named_in(number)
    if OWN_ESTIMATE_WHOLE in lacks:
        # Pruned against its base by the marking of a merge (US-4890): recomposed first, as the
        # screen does when it opens its grid, the copy under the identifiers the examples name, the
        # counters of the risk and of its own estimate as the examples count them, without it.
        with (
            risk_counter_kept(session, made.project_id, risk.risk_id),
            structure_counter_kept(session, made.project_id, structure_id),
        ):
            load_recomposition(session, place, made.writer.act, named)
    load_rebase(session, place, made.writer.act, named)
    # Counted: the record of the loading tells where the loader updated an own estimate.
    logger.info("witness.own_estimate_updated", risk=str(risk.risk_id), revision=number)
    return True


def bring_all_up_to_date(
    session: Session, risks: Risks, made: RiskWrite, declared: Mapping[UUID, Collection[UUID]]
) -> None:
    """Update the own estimates of the risks the project declared that are out of date, in order.

    What the loader does before a marking or the merge of an amendment, without a report (EP-30,
    "Le chargeur du témoin"): the task of the service would refuse one whose update keeps a value,
    the witness keeps it. ``declared`` the risks declared by each project: those of the project of
    the write alone, not another's (#5760).
    """
    own = declared.get(made.project_id, ())
    for risk in risks.risks:
        if risk.risk_id in own:
            bring_up_to_date(session, risk, made)


def occur(
    session: Session, risks: Risks, write: RiskOccurred, made: RiskWrite, tasks: Iterable[TaskRow]
) -> None:
    """Declare the occurrence of a risk, then lay the states of the tasks it merged.

    Its own estimate brought up to date first, as the occurrence requires (WF-RIS-0070); the merge
    creates the nodes it adds under the identifiers ``merged`` names, by their lineage, and their
    states are laid as ``tasks`` — those the description gives the revision in progress — gives
    them (US-3150/L1).
    """
    risk = risks.named(write.risk_id)
    bring_up_to_date(session, risk, made)
    merged = {each.lineage_id: each.node_id for each in risk.merged}
    load_occurrence(session, made.project_id, OccurrenceLoad(risk.risk_id, merged), made.writer.act)
    project_id, revision_id = made.project_id, made.revision[0]
    main = aimed_structure(session, project_id, revision_id, None)
    rows = [task for task in tasks if task.lineage_id in merged]
    summaries = {task.parent_lineage_id for task in rows}
    for task in rows:
        if task.lineage_id in summaries or task.progress == NOT_STARTED or main is None:
            continue
        held = task_of_lineage(session, project_id, main, task.lineage_id)
        if held is None:
            continue
        state = ProgressLoad(held.node_id, task.progress, task.started_on, task.completed_on)
        load_progress(session, project_id, state, made.writer.act)


def enter_estimate(session: Session, risk: RiskRow, made: RiskWrite) -> bool:
    """Enter into the own estimate of a risk what the revision in progress gives it; tell if it did.

    Through the interfaces of the tree, its own estimate brought up to date first: the tasks then
    the lines it adds, after their siblings, under the identifiers the examples read them by in the
    revision they name, derived from those in another; the predecessors of each task it changes,
    each line it changes; then each task it abandons, deleted with what it holds.
    """
    revision_id, number = made.revision
    estimate = risk.estimate_in(number)
    structure_id = risk.structure_in(number)
    if estimate is None or structure_id is None:
        return False
    bring_up_to_date(session, risk, made)
    project_id = made.project_id
    place = Place(project_id, revision_id, structure_id)
    named = estimate.named(number)
    where = f"the own estimate of the risk {risk.label} in revision {number}"

    def identified(row: TaskRow | LineRow) -> UUID:
        found = named.get(row.lineage_id)
        if found is not None:
            return found
        return node_identifier(_NODE_NAMESPACE, number, row.node_id, estimate.read_in)

    lineages = [each.lineage_id for each in (*estimate.tasks, *estimate.lines)]
    held = nodes_of_lineages(session, project_id, structure_id, lineages)
    tasks = [each for each in estimate.tasks if each.lineage_id not in held]
    lines = [each for each in estimate.lines if each.lineage_id not in held]
    if tasks:
        add_tasks(session, place, (estimate.planning_start_on, tasks), identified, made.at)
    if lines:
        write_lines(session, place, (lines, identified), made.at, additive=True)
    writer = made.writer
    for task in estimate.tasks:
        if task.lineage_id in held:
            _linked(session, place, task, (writer, where))
    for line in estimate.lines:
        if line.lineage_id in held:
            _changed(session, place, line, writer)
    for lineage in estimate.removed_lineage_ids:
        found = nodes_of_lineages(session, project_id, structure_id, [lineage]).get(lineage)
        if found is None:
            message = f"{where} abandons the task {lineage}, which it does not hold"
            raise ValueError(message)
        delete_node(session, place, found[0], found[1], writer)
    return True


def _linked(session: Session, place: Place, task: TaskRow, by: tuple[Writer, str]) -> None:
    """Replace the predecessors of a task of the own estimate by those described, at its counter.

    ``by`` the writer, and the words that name the own estimate where a node is not held.
    """
    writer, where = by
    ends = [task.lineage_id, *(each.predecessor_lineage_id for each in task.predecessors)]
    held = nodes_of_lineages(session, place.project_id, place.structure_id, ends)
    missing = [each for each in ends if each not in held]
    if missing:
        message = (
            f"{where} links the task {task.lineage_id} to {missing[0]}, which it does not hold"
        )
        raise ValueError(message)
    node_id, version = held[task.lineage_id]
    sent = tuple(
        PredecessorSent(
            held[each.predecessor_lineage_id][0], each.link_type, each.lag.value, each.lag.unit
        )
        for each in task.predecessors
    )
    set_predecessors(session, place, node_id, PredecessorsEntry(sent, version), writer)


def _changed(session: Session, place: Place, line: LineRow, writer: Writer) -> None:
    """Write a line of the own estimate as described, at its counter (``updateEstimateLine``)."""
    found = nodes_of_lineages(session, place.project_id, place.structure_id, [line.lineage_id])
    node_id, version = found[line.lineage_id]
    entry = LineEntry(
        label=line.label,
        cost_category_id=line.cost_category_id,
        quantity=line.quantity,
        resource_role_id=line.resource_role_id,
        hours=line.hours,
        unit_disbursement=line.unit_disbursement,
        payment_delay_days=line.payment_delay_days,
        subproject_id=line.subproject_id,
        sent=ENTERED,
        lock_version=version,
    )
    update_line(session, place, node_id, entry, writer)


def copied_nodes(risks: Risks, revision: int) -> dict[UUID, dict[UUID, UUID]]:
    """Give the identifiers the copy into a revision imposes on the nodes of the own estimates.

    Those the examples name there, by their lineage, by own estimate; the others are drawn.
    """
    nodes: dict[UUID, dict[UUID, UUID]] = {}
    for risk in risks.risks:
        structure_id = risk.structure_in(revision)
        named = risk.named_in(revision)
        if structure_id is not None and named:
            nodes[structure_id] = named
    return nodes


def provision_copies(risks: Risks) -> dict[UUID, UUID]:
    """Give the identifier of the copy of each provision line in the revision 102, by lineage."""
    return {risk.provision_lineage_id: risk.provision_node_id for risk in risks.risks}


def structure_copies(risks: Risks, revision: int, source: int) -> dict[UUID, UUID]:
    """Give the own estimate of each risk in a revision, by its identifier in ``source``."""
    return {
        each: found
        for risk in risks.risks
        if (each := risk.structure_in(source)) is not None
        and (found := risk.structure_in(revision)) is not None
    }
