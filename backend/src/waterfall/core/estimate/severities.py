# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the risks read of the estimate, private to the module (EP-08, US-2570/L1).

The gap of the totals of the own estimate of a risk and of its base, the severity of its risk
(``own_estimate_gap``, WF-RIS-0010; EP-30, US-3070/L3); and the base of the project the matrix
relates a severity to (``risk_base``, WF-REF-0160).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from waterfall.core.cost_settings.interface import category_labels, cost_type_codes
from waterfall.core.estimate.indicating import PROVISION, natures_of
from waterfall.core.estimate.provisioning import NOUGHT
from waterfall.core.estimate.reading import budgeted_of, rows_of
from waterfall.core.estimate.remaining.reviewing import provisions_of
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import line_nodes_of, lines_of_structure
from waterfall.core.projects.interface import project_facts
from waterfall.core.revisions.interface import (
    aimed_structure,
    branch_base,
    read_revision_for,
    reference_at_marking,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, MutableMapping
    from decimal import Decimal
    from uuid import UUID

    from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class TypeGap:
    """The signed gap of one cost type: its identifier, its label, its amount (US-4940)."""

    cost_type_id: UUID
    label: str
    amount: Decimal


@dataclass(frozen=True, slots=True)
class BranchAmount:
    """The amount of a differential: the signed total, and its gap by cost type (US-4940)."""

    total: Decimal
    by_cost_type: tuple[TypeGap, ...]


def _category_gaps(
    session: Session, project_id: UUID, bases: Mapping[UUID, UUID]
) -> dict[UUID, dict[UUID, Decimal]]:
    """Give, of each structure named, its gap to its base by category: the two totals, one read.

    The re-estimated amounts, inflation included, of the lines of the structure less those of the
    lines of its base, the lines of a category summed; a category whose gap is nought is kept.
    Every structure and every base of the call is read in one statement: the structures hold the
    project several times over.
    """
    session.flush()
    held = line_nodes_of(project_id, {*bases.keys(), *bases.values()})
    rows = session.execute(
        select(
            held.c.structure_id,
            EstimateLine.cost_category_id,
            func.sum(EstimateLine.reestimated_amount),
        )
        .join(EstimateLine, EstimateLine.node_id == held.c.node_id)
        .where(EstimateLine.project_id == project_id)
        .group_by(held.c.structure_id, EstimateLine.cost_category_id)
    )
    totals: dict[UUID, dict[UUID, Decimal]] = {}
    for structure_id, category_id, amount in rows:
        totals.setdefault(structure_id, {})[category_id] = amount
    gaps: dict[UUID, dict[UUID, Decimal]] = {}
    for structure_id, base_id in bases.items():
        own, base = totals.get(structure_id, {}), totals.get(base_id, {})
        gaps[structure_id] = {
            category: own.get(category, NOUGHT) - base.get(category, NOUGHT)
            for category in own.keys() | base.keys()
        }
    return gaps


def own_estimate_gap(session: Session, project_id: UUID, structure_id: UUID) -> Decimal | None:
    """Give the gap of the totals of a branch whole and of its base; none without a base.

    The severity of a risk, signed (EP-30, "La gravité et la provision"): the re-estimated amount
    of the project with the risk, the main structure as the own estimate carries it, less that of
    the project without it, its base; the lines of a provision category left out, the very rule of
    the amount of a differential (``amendment_amounts``, EP-45, US-4940). An own estimate without
    a base — pruned, or consumed and taken up empty — has none to give.
    """
    base_id = branch_base(session, project_id, structure_id)
    if base_id is None:
        return None
    gaps = _category_gaps(session, project_id, {structure_id: base_id})[structure_id]
    labels = category_labels(session, set(gaps))
    return sum(
        (
            gap
            for category, gap in gaps.items()
            if category in labels and labels[category].cost_type_kind != PROVISION
        ),
        NOUGHT,
    )


def amendment_amounts(
    session: Session, project_id: UUID, revision_id: UUID, structure_ids: Collection[UUID]
) -> dict[UUID, BranchAmount]:
    """Give the amount of each differential named, against its base, by cost type (US-4940).

    The gap of the re-estimated totals of the differential and of its base, provisions left out,
    which is the gap the severity of a risk is, by the same rule. A line counts under the cost
    type of its category on each side; a cost type whose gap is nought is left out; the types go in
    the order of their codes, named by their labels as the indicators of the revision name them
    (the images of a marked revision, else the reference). A structure that names no base is left
    out. Every differential of the call is read at once, whatever their number: a handful of
    statements, none per line.
    """
    bases = {
        structure_id: base_id
        for structure_id in structure_ids
        if (base_id := branch_base(session, project_id, structure_id)) is not None
    }
    if not bases:
        return {}
    gaps = _category_gaps(session, project_id, bases)
    read = read_revision_for(session, project_id, revision_id)
    categories = {category for each in gaps.values() for category in each}
    natures = natures_of(session, project_id, read, categories)
    codes = cost_type_codes(session, {each.cost_type_id for each in natures.values()})
    labels = {each.cost_type_id: each.label for each in natures.values()}
    amounts: dict[UUID, BranchAmount] = {}
    for structure_id, by_category in gaps.items():
        by_type: dict[UUID, Decimal] = {}
        for category, gap in by_category.items():
            nature = natures.get(category)
            if nature is not None and nature.kind != PROVISION:
                by_type[nature.cost_type_id] = by_type.get(nature.cost_type_id, NOUGHT) + gap
        held = tuple(
            TypeGap(type_id, labels[type_id], gap)
            for type_id, gap in sorted(by_type.items(), key=lambda each: codes.get(each[0], ""))
            if gap != 0
        )
        amounts[structure_id] = BranchAmount(sum((each.amount for each in held), NOUGHT), held)
    return amounts


def risk_base(
    session: Session,
    project_id: UUID,
    revision_id: UUID,
    structures: MutableMapping[UUID, UUID | None] | None = None,
) -> Decimal:
    """Give the base the severity of a risk is related to, in the matrix (WF-REF-0160).

    The budget of the reference of the project, the budgeted amounts of the lines of its main
    structure, provisions left out; before a reference, the total of the main structure of the
    revision read, provisions left out. A revision a merge marks and designates at once is the
    reference from that instant (``designated_at_marking``): what its marking keeps is related to
    its own budget (US-2680/L3). ``structures`` holds the main structure of the revisions the
    caller has read already, and takes the one read here — the reference's, which the caller does
    not know before the revision is judged —, so that a reading of many reads each once (#5872).
    """
    reference = reference_at_marking(
        session, revision_id, project_facts(session, project_id).reference_revision_id
    )
    read = revision_id if reference is None else reference
    if structures is not None and read in structures:
        structure_id = structures[read]
    else:
        structure_id = aimed_structure(session, project_id, read, None)
        if structures is not None:
            structures[read] = structure_id
    if structure_id is None:
        return NOUGHT
    lines = rows_of(session, project_id, lines_of_structure(session, project_id, structure_id))
    provisions = provisions_of(session, lines)
    kept = [line for line in lines if line.node_id not in provisions]
    if reference is None:
        return sum((line.reestimated_amount for line in kept), NOUGHT)
    return sum((budgeted_of(line) for line in kept), NOUGHT)
