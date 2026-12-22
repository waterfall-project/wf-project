# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The lines a merge writes into the main structure, private to the module (US-2560/L2, US-3100/L1).

The estimate's part of the application of a merge (WF-REV-0050, WF-DEV-0020; EP-08, "La fusion et
la survenance"), once the planning has written the tasks; the planning writes the nodes of the
lines (``place_merged_lines``), then this module their facets:

- **A line the differential adds** is a copy of the differential's, under the node the planning
  created for it, at its first version: its figures as they are, which are also its figures of
  reference, and its budgeted amount the amount the differential prices it at — what the amendment
  notifies —; it carries neither the remaining to commit before a review nor the mark of a
  re-estimate.
- **A line of both the differential designates** takes the columns it changes. Its label, its
  category, its role, its subproject and its delay of payment are the line's own. Its figures —
  its quantity, its hours, its unit disbursement — become its figures of reference, and its
  budgeted amount the differential's, whenever the differential changes what prices it (a figure,
  its category or its role); they become its current figures too only when its task is not
  started and nobody re-estimated it (``reestimated_at``), as ``mergeCostStructure`` says.
  Otherwise the current figures stay, whatever the differential changes, its role included: a
  line re-estimated to 140 that the differential brings to 120 bears 120 budgeted and 140
  re-estimated. A role changed keeps the kind of the line — an entry never gives a role to a line
  without one, nor takes it from one (``RESOURCE_ROLE_REQUIRED``, ``FIELD_NOT_ACCEPTED``) —, so
  its current hours stay those of a labour line; the replay prices them at the rate of the role
  it now names. A line the differential only moves, or names only by its label, its subproject or
  its delay of payment, keeps its budget and its figures.
- **The lines of a started task the merge keeps and completes** are brought to a remaining of
  nought by the function of ``setLineRemaining`` (``reestimate``): their quantity nought, priced
  again, marked, the reason of a former re-estimate cleared; their budgeted amount kept — a line
  that read its budget from its re-estimated amount, the project having no reference yet, has it
  written first.
- **A provision line** keeps its figures, its risk's alone; it takes as its budgeted amount the
  provision it carries, which the reference the merge marks fixes: "le montant budgété est celui
  que la référence a fixé" (WF-DEV-0020, WF-RIS-0050; #4274). Written here, before the marking,
  after which the database refuses any write of a line of the revision; a revision opened from it
  takes it by the lineage (``copy_lines``). It never enters the reference budget, the sum of the
  budgeted amounts of the lines but the provisions (``lines_for_indicators``,
  ``reference_budgets``), nor does it advance a counter: a budgeted amount is computed.
  The designation of a marked revision by the command (``reference_correctable``) writes nothing,
  and has nothing to write: a revision it can designate was marked while the project had no
  reference, so that its provision lines bear a budgeted amount of null (``budgeted_of`` reads a
  null as the re-estimated amount, the provision, which is never projected), and the revision
  opened after it copies that null by the lineage. Only a merge, which marks a reference whose
  figures it has just changed, has a budgeted amount to fix (``_provision_budgeted``).

**The occurrence of a risk** (``OCCURRENCE_MERGE``; EP-30, "La survenance") writes the current
figures alone, and neither marks nor designates a reference:

- **A line its own estimate adds** is a copy of the own estimate's at a budgeted amount of nought —
  work the reference did not hold (WF-RIS-0060, WF-RAE-0050) —, without figures of reference;
  the planning gives its node the trace of the risk.
- **A line it designates** takes the columns it changes that are the line's own, and, when it
  changes what prices it, its figures as current figures, whatever the state of its task and its
  re-estimate (``_current``), by the function of ``setLineRemaining`` that marks it re-estimated
  (``reestimated_at``): its figures of reference and its budgeted amount stay — a line budgeted at
  100 that the own estimate brings to 130 bears 100 budgeted and 130 re-estimated, and the
  amendment after it leaves those 130 (``designated``).
- **The lines of every task it abandons** stay with the task, which the planning keeps and
  completes, and are brought to a remaining of nought as an amendment brings those of a started
  task (``_zeroed``), the task started or not.
- **A provision line** is not written: no reference is marked, and the provision is its risk's to
  withdraw.

The amounts are priced again by the replay of the dates that ends the merge; a provision line is
never priced again.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from waterfall.core.estimate.entries import LineEntry
from waterfall.core.estimate.reading import rows_of
from waterfall.core.estimate.remaining.reviewing import reestimate
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import FacetWrite, merge_bearing, place_merged_lines
from waterfall.core.revisions.interface import OCCURRENCE_MERGE
from waterfall.platform.database import REPORT_WAIT, bound_lock_waits
from waterfall.platform.errors import UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from uuid import UUID

    from waterfall.core.planning.interface import BearingTask, MergedLines
    from waterfall.core.revisions.interface import StructureMerging
    from waterfall.platform.audit import Act

NOUGHT = Decimal(0)
# The columns of a line that are its own, taken as the differential has them.
OWN = (
    ("label", "label"),
    ("cost_category", "cost_category_id"),
    ("resource_role", "resource_role_id"),
    ("subproject", "subproject_id"),
    ("payment_delay_days", "payment_delay_days"),
)
# The figures of a line, and those of its reference.
FIGURES = ("quantity", "hours", "unit_disbursement")
REFERENCE = ("reference_quantity", "reference_hours", "reference_unit_disbursement")
# What prices a line: a change of one designates its figures.
PRICING = frozenset({"quantity", "hours", "unit_disbursement", "cost_category", "resource_role"})
# What a line created does not take from the differential's: it has none of them.
CLEARED = (
    "previous_quantity",
    "previous_hours",
    "previous_unit_disbursement",
    "previous_reestimated_amount",
    "reestimated_at",
    "remaining_reason",
)


@dataclass(frozen=True, slots=True)
class LineMerged:
    """A line of the differential the merge writes: its node there, and in the main structure.

    ``held`` the node of the line of the same lineage in the main structure, none for a line the
    differential adds; ``fields`` the columns the differential changes, as the report names them;
    ``task`` the lineage of the task it stands under in the differential.
    """

    source: UUID
    held: UUID | None
    fields: frozenset[str]
    task: UUID


def _stamped(row: EstimateLine, merging: StructureMerging) -> None:
    """Count a write of a line: its version advanced, its author and its instant."""
    row.lock_version += 1
    row.updated_at, row.updated_by = merging.act.at, merging.act.author


def created_line(
    source: EstimateLine, node_id: UUID, act: Act, *, occurrence: bool
) -> EstimateLine:
    """Give the facet of a line the differential adds, under its node in the main structure.

    Its figures of reference and its budgeted amount the differential's; for an occurrence, none
    and nought (WF-RIS-0060). Pure: a numeric example of WF-RIS-0060 replays it (US-4730).
    """
    columns = {each.key: getattr(source, each.key) for each in EstimateLine.__table__.columns}
    columns.update(
        node_id=node_id,
        budgeted_amount=NOUGHT if occurrence else source.reestimated_amount,
        lock_version=1,
        created_at=act.at,
        created_by=act.author,
        updated_at=act.at,
        updated_by=act.author,
        **dict.fromkeys(CLEARED),
        **{
            reference: None if occurrence else getattr(source, figure)
            for reference, figure in zip(REFERENCE, FIGURES, strict=True)
        },
    )
    return EstimateLine(**columns)


def designated(
    row: EstimateLine, source: EstimateLine, line: LineMerged, started: Collection[UUID]
) -> None:
    """Give a line of the main structure what the differential designates of it.

    ``started`` the lineages of the tasks started or completed (``MergedLines.started``): under
    another, its current figures follow the differential's if nobody re-estimated it, whatever the
    columns the differential changes. Pure but for ``row``, which it changes: the numeric examples
    of the merge replay it (US-4730).
    """
    for name, column in OWN:
        if name in line.fields:
            setattr(row, column, getattr(source, column))
    if not line.fields & PRICING:
        return
    for reference, figure in zip(REFERENCE, FIGURES, strict=True):
        setattr(row, reference, getattr(source, figure))
    row.budgeted_amount = source.reestimated_amount
    if line.task not in started and row.reestimated_at is None:
        for figure in FIGURES:
            setattr(row, figure, getattr(source, figure))


def current_entry(row: EstimateLine, source: EstimateLine, line: LineMerged) -> LineEntry | None:
    """Give the figures an occurrence re-estimates a line at, none when it changes no price of it.

    The columns it changes that are the line's own are written on it first; its reference and its
    budgeted amount are kept — a line that read its budget from its re-estimated amount, the
    project having no reference yet, has it written, as ``_zeroed`` does. Pure but for ``row``,
    which it changes: a numeric example of WF-RIS-0060 replays it (US-4730).

    A line that changes its nature receives the hours and the unit disbursement of the source with
    its category and its role, so that a line that changes from labour to disbursement, or back,
    loses the column it no longer has; otherwise ``reestimate`` carries those the fields name. The
    guard on the category and the role only holds the category, the role, the hours and the
    disbursement together.
    """
    for name, column in OWN:
        if name in line.fields:
            setattr(row, column, getattr(source, column))
    if not line.fields & PRICING:
        return None
    if row.budgeted_amount is None:
        row.budgeted_amount = row.reestimated_amount
    # Its hours and its unit disbursement as the source has them, the column it does not have
    # null, written with its category and its role: ``reestimate`` cannot change the kind of a line,
    # and a flush between the two would break the constraints that tie them (#4591).
    # Only when the line changes its kind: otherwise the columns stay and ``reestimate`` decides
    # (#4750).
    if line.fields & {"cost_category", "resource_role"}:
        row.hours, row.unit_disbursement = source.hours, source.unit_disbursement
    # The figures the line takes, as the source has them: a labour line has its hours, a line that
    # is not its unit disbursement (``FIELD_NOT_ACCEPTED`` otherwise), both their quantity.
    sent = {"quantity"}
    sent.update(
        each for each in ("hours", "unit_disbursement") if getattr(source, each) is not None
    )
    return LineEntry(
        quantity=source.quantity,
        hours=source.hours,
        unit_disbursement=source.unit_disbursement,
        sent=frozenset(sent),
    )


def _current(
    row: EstimateLine, source: EstimateLine, line: LineMerged, merging: StructureMerging
) -> None:
    """Give a line of the main structure what an occurrence designates of it: the current alone.

    Its figures (``current_entry``) by the function of ``setLineRemaining`` (``reestimate``), as
    ``_zeroed`` brings a line to nought: the line priced again and marked (``reestimated_at``), so
    that an amendment after it takes it for a line re-estimated and leaves its current figures. The
    write is counted: ``reestimate`` counts the line it writes, a line it does not price is counted
    here. The reason of a line already re-estimated is kept.
    """
    entry = current_entry(row, source, line)
    if entry is None:
        _stamped(row, merging)
        return
    bearer = merge_bearing(merging, row.node_id)
    write = FacetWrite(
        merging.session, merging.project_id, merging.revision_id, row.node_id, bearer, merging.act
    )
    reestimate(write, entry, row.remaining_reason)


def _zeroed(row: EstimateLine, merging: StructureMerging, bearer: BearingTask) -> None:
    """Bring a line of a task the merge completes to a remaining of nought, its budget kept.

    By the function of ``setLineRemaining`` (``reestimate``), on the task that bears it, without a
    reason: the line counted, priced again and marked, as a re-estimate to nought leaves it.

    ``reestimate`` can refuse, but not here (#4249): the entry sends the quantity alone, which every
    line accepts, so that ``FIELD_NOT_ACCEPTED`` cannot be; and the line exists, its category
    rated for the year of its revision when it was written, a rate no operation takes away (the
    hourly rates are corrected at the version read and "never deleted",
    ``cost_settings/interface/hourly_rates.py``), so that ``HOURLY_RATE_MISSING`` cannot be. The
    report need not announce either. It holds for both kinds a task bears, a line of labour and one
    that is not (``labor``, ``non_labor``); a line of ``provision``, which its risk alone writes, is
    never brought to nought here.
    """
    if row.budgeted_amount is None:
        row.budgeted_amount = row.reestimated_amount
    write = FacetWrite(
        merging.session, merging.project_id, merging.revision_id, row.node_id, bearer, merging.act
    )
    reestimate(write, LineEntry(quantity=NOUGHT, sent=frozenset({"quantity"})), None)


def engine_refusals(
    merging: StructureMerging, lines: Collection[LineMerged]
) -> list[dict[str, Any]]:
    """Give what the engine refuses of the lines an occurrence designates, writing nothing (#4750).

    The report of an occurrence judges before it writes: the current figures of each line it
    designates are written as the application writes them (``_current``, by ``reestimate``), in a
    savepoint rolled back, and what the engine refuses — a category without a rate
    (``HOURLY_RATE_MISSING``), a figure out of range (``VALUE_OUT_OF_RANGE``) — is a reason of the
    report, with its code and its parameters, instead of an error that would leave ``write_lines``
    in the middle of the merge. Every line is judged, each refusal reported. Nothing for
    an amendment, whose columns are written by ``designated``, which refuses nothing; nor for a
    line that changes nothing that prices it. The wait for a lock the write takes is bounded
    (``REPORT_WAIT``), in the report, a read, and in the application as well, which judges again
    before it writes (``judge_occurrence``): a lock not obtained in time fails the task (503),
    nothing written.
    """
    if merging.mode != OCCURRENCE_MERGE:
        return []
    session, project_id = merging.session, merging.project_id
    priced = [each for each in lines if each.held is not None and each.fields & PRICING]
    if not priced:
        return []
    sources = {
        each.node_id: each
        for each in rows_of(session, project_id, [each.source for each in priced])
    }
    held = {
        each.node_id: each
        for each in rows_of(session, project_id, [each.held for each in priced if each.held])
    }
    found: list[dict[str, Any]] = []
    with session.begin_nested() as nested:
        bound_lock_waits(session, REPORT_WAIT)
        for line in priced:
            if line.held is None:
                continue
            try:
                _current(held[line.held], sources[line.source], line, merging)
            except UnprocessableError as refused:
                found.append({"code": refused.code, "params": refused.params})
        nested.rollback()
    return found


def write_lines(
    merging: StructureMerging, where: MergedLines, lines: Collection[LineMerged]
) -> None:
    """Write the lines of a merge: their nodes by the planning, then their facets.

    ``lines`` those the differential adds or designates, in its order. An occurrence writes the
    current figures of a line designated alone, and no provision line: it marks no reference.
    """
    session, project_id = merging.session, merging.project_id
    occurrence = merging.mode == OCCURRENCE_MERGE
    created = place_merged_lines(merging)
    sources = {
        each.node_id: each for each in rows_of(session, project_id, [line.source for line in lines])
    }
    held_nodes = [each.held for each in lines if each.held is not None]
    held_nodes += [
        each.node_id
        for each in where.main
        if (each.is_provision and not occurrence) or each.task_lineage_id in where.completing
    ]
    held: Mapping[UUID, EstimateLine] = {
        each.node_id: each for each in rows_of(session, project_id, held_nodes)
    }
    sent = {each.held for each in lines}
    for line in lines:
        source = sources[line.source]
        if line.held is None:
            node_id = created[line.source]
            session.add(created_line(source, node_id, merging.act, occurrence=occurrence))
            continue
        row = held[line.held]
        if line.fields - {"parent"}:
            if occurrence:
                _current(row, source, line, merging)
            else:
                designated(row, source, line, where.started)
                _stamped(row, merging)
    for each in where.main:
        completing = each.task_lineage_id in where.completing
        if each.is_provision:
            if not occurrence:
                _provision_budgeted(held[each.node_id])
        elif completing and each.node_id not in sent:
            _zeroed(held[each.node_id], merging, where.bearers[each.task_lineage_id])
    session.flush()


def _provision_budgeted(row: EstimateLine) -> None:
    """Give a provision line of the reference the merge marks its provision as its budgeted amount.

    Its re-estimated amount, which is its provision, never projected (``set_provision``); the
    amount it gives is the one the line read before, a null read as the provision.

    The write is not stamped — neither ``lock_version`` advanced nor ``updated_at`` and
    ``updated_by`` set —, as ``_stamped`` and ``_zeroed`` stamp theirs (#4406). The counter of a
    line guards an entry against a write it has not read: a provision line is closed to the entry,
    its risk alone writing it, so no entry holds its counter to lose. And the revision is marked in
    the same transaction, which freezes the line and its history whole: no later write follows
    whose author or instant this one would have to precede.
    """
    if row.budgeted_amount != row.reestimated_amount:
        row.budgeted_amount = row.reestimated_amount
