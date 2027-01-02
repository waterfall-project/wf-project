# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the risks read of the estimate, private to the module (EP-08, US-2570/L1).

The gap of the totals of the own estimate of a risk and of its base, the severity of its risk
(``own_estimate_gap``, WF-RIS-0010; EP-30, US-3070/L3); and the base of the project the matrix
relates a severity to (``risk_base``, WF-REF-0160).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import any_, func, select, true

from waterfall.core.cost_settings.interface import cost_type_codes
from waterfall.core.estimate.indicating import PROVISION, Nature, natures_of
from waterfall.core.estimate.provisioning import NOUGHT
from waterfall.core.estimate.reading import budgeted_of, rows_of
from waterfall.core.estimate.remaining.reviewing import provisions_of
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import line_nodes_of, lines_of_structure
from waterfall.core.projects.interface import project_facts
from waterfall.core.revisions.interface import (
    aimed_structure,
    branch_bases,
    read_revision_for,
    reference_at_marking,
    structure_facts,
    whole_base,
)
from waterfall.platform.database import unnested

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


def _category_totals(
    session: Session, project_id: UUID, structure_ids: Collection[UUID]
) -> dict[UUID, dict[UUID, Decimal]]:
    """Give the total of each category of each structure named, one read; an empty one is left out.

    The re-estimated amounts, inflation included, of the lines of a category, summed by the
    database. Every structure of the call is read in one statement: the structures hold the project
    several times over. Each is totalled apart, its lines read by their key from the array of its
    nodes (``line_nodes_of``): what is read is the lines of the structures named, whatever the
    number of revisions of the project, by the plan of the values and by the generic plan a
    connection keeps alike (US-5860). Only a partition of a few pages is read in sequence. One state
    is not held: the generic plan a connection keeps of a partition analysed tiny reads it in
    sequence, once by structure, even once it has grown, until it is analysed again.
    """
    session.flush()
    asked = unnested("asked", {"structure_id": list(structure_ids)})
    total = (
        select(
            EstimateLine.cost_category_id,
            func.sum(EstimateLine.reestimated_amount).label("amount"),
        )
        .where(
            EstimateLine.project_id == project_id,
            EstimateLine.node_id == any_(line_nodes_of(project_id, asked.c.structure_id)),
        )
        .group_by(EstimateLine.cost_category_id)
        .lateral("total")
    )
    rows = session.execute(
        select(asked.c.structure_id, total.c.cost_category_id, total.c.amount)
        .select_from(asked)
        .join(total, true())
    )
    totals: dict[UUID, dict[UUID, Decimal]] = {}
    for structure_id, category_id, amount in rows:
        totals.setdefault(structure_id, {})[category_id] = amount
    return totals


def _gaps_between(own: Mapping[UUID, Decimal], base: Mapping[UUID, Decimal]) -> dict[UUID, Decimal]:
    """Give the gap of a structure to its base by category, from the totals of each.

    A category one side alone holds counts for nought on the other; one whose gap is nought is kept.
    """
    return {
        category: own.get(category, NOUGHT) - base.get(category, NOUGHT)
        for category in own.keys() | base.keys()
    }


def severity_of(
    own: Mapping[UUID, Decimal], base: Mapping[UUID, Decimal], counted: Collection[UUID]
) -> Decimal:
    """Give the severity of a risk, signed: the gap of its own estimate and of its base (0080).

    ``own`` and ``base`` are the totals of each by category, re-estimated, inflation included;
    ``counted`` the categories that count, those of a provision left out (``_counted_natures``).
    Negative for an opportunity. Pure: the numeric examples replay it (WF-RIS-0080, WF-RIS-0050).
    """
    gaps = _gaps_between(own, base)
    return sum((gap for category, gap in gaps.items() if category in counted), NOUGHT)


def _counted_natures(
    session: Session, project_id: UUID, revision_id: UUID, categories: Collection[UUID]
) -> dict[UUID, Nature]:
    """Give the nature of each category that counts in a gap: the one rule of both readings.

    A category counts when it has a nature and that nature is not a provision, the nature read as
    the indicators of the revision read it (the images of a marked revision, else the reference):
    the severity of a risk and the amount of a differential leave out the same lines. A category
    that has no nature — or none any longer — counts in neither.
    """
    read = read_revision_for(session, project_id, revision_id)
    return {
        category: nature
        for category, nature in natures_of(session, project_id, read, categories).items()
        if nature.kind != PROVISION
    }


def own_estimate_gap(session: Session, project_id: UUID, structure_id: UUID) -> Decimal | None:
    """Give the gap of the totals of a branch whole and of its base; none without a base.

    The severity of a risk, signed (EP-30, "La gravité et la provision"): the re-estimated amount
    of the project with the risk, the main structure as the own estimate carries it, less that of
    the project without it, its base; the lines of a provision category left out, by the very rule
    of the amount of a differential (``amendment_amounts``, EP-45, US-4940), the revision being
    the structure's own. An own estimate without a base — pruned against a marked revision, or
    consumed and taken up empty — has none to give, nor one pruned against its base, which holds
    what it designates alone (US-4890): its severity stays the one its last update or entry
    recorded, through the copy and the replay of its base.
    """
    base_id = whole_base(session, project_id, structure_id)
    if base_id is None:
        return None
    totals = _category_totals(session, project_id, {structure_id, base_id})
    own, base = totals.get(structure_id, {}), totals.get(base_id, {})
    revision_id = structure_facts(session, project_id, structure_id, lock=False).revision_id
    counted = _counted_natures(session, project_id, revision_id, own.keys() | base.keys())
    return severity_of(own, base, counted)


def amount_between(
    own: Mapping[UUID, Decimal],
    base: Mapping[UUID, Decimal],
    natures: Mapping[UUID, Nature],
    codes: Mapping[UUID, str],
) -> BranchAmount:
    """Give the amount of a differential, signed, in total and by cost type (US-4940).

    ``own`` and ``base`` are the totals of the differential and of its base by category,
    re-estimated, inflation included; ``natures`` the nature of each category that counts, those of
    a provision left out (``_counted_natures``); ``codes`` the code of each cost type, by which they
    are ordered. Pure: the numeric examples replay it (WF-REV-0100).
    """
    labels = {each.cost_type_id: each.label for each in natures.values()}
    by_type: dict[UUID, Decimal] = {}
    for category, gap in _gaps_between(own, base).items():
        if (nature := natures.get(category)) is not None:
            by_type[nature.cost_type_id] = by_type.get(nature.cost_type_id, NOUGHT) + gap
    held = tuple(
        TypeGap(type_id, labels[type_id], gap)
        for type_id, gap in sorted(
            by_type.items(),
            key=lambda each: (each[0] not in codes, codes.get(each[0], ""), each[0]),
        )
        if gap != 0
    )
    return BranchAmount(sum((each.amount for each in held), NOUGHT), held)


def amendment_amounts(
    session: Session, project_id: UUID, revision_id: UUID, structure_ids: Collection[UUID]
) -> dict[UUID, BranchAmount]:
    """Give the amount of each differential named, against its base, by cost type (US-4940).

    The gap of the re-estimated totals of the differential and of its base, provisions left out,
    which is the gap the severity of a risk is, by the same rule (``_counted_natures``). A line
    counts under the cost type of its category on each side; a cost type whose gap is nought is
    left out; the types go in the order of their codes, then of their identifiers, a type whose
    code is unknown last, named by their labels as the indicators of the revision name them.
    A structure that names no base — a differential not merged always does — is left out: its
    amount is null. Every differential of the call is read at once, whatever their number: a
    constant number of statements, none per differential, none per line.
    """
    bases = branch_bases(session, project_id, structure_ids)
    if not bases:
        return {}
    totals = _category_totals(session, project_id, {*bases.keys(), *bases.values()})
    sides = {
        structure_id: (totals.get(structure_id, {}), totals.get(base_id, {}))
        for structure_id, base_id in bases.items()
    }
    categories = {category for own, base in sides.values() for category in own.keys() | base.keys()}
    natures = _counted_natures(session, project_id, revision_id, categories)
    codes = cost_type_codes(session, {each.cost_type_id for each in natures.values()})
    return {
        structure_id: amount_between(own, base, natures, codes)
        for structure_id, (own, base) in sides.items()
    }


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
