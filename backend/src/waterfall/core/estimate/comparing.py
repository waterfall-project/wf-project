# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The comparison of a revision with a marked base, private to the module (US-1530, WF-REV-0080).

The revision read, current or marked, is compared with a marked revision of its project, the base —
a revision unknown or of another project refused first (404), then a base not marked, which still
changes under its reader (409, ``revision_marked``) (EP-27, US-2320) —, their main structures read
whole: a marked one as it was marked, the lines on the amounts they keep and the labels of the
images of their revision (US-1500), nothing priced again on the reference of the day; the current
one in its state of the moment, nothing kept of a comparison. Their union (``uniting``) is read as
``listNodes`` reads a structure (#1193): the filters retain on each side what they retain of its
structure, a removed node judged on its values in the base revision; ``subtree_of`` is a window
onto the union, a removed task included; the ancestors of what is retained come with it, but under
``timeline_id``; ``difference`` keeps the nodes of the marks named, and their ancestors; the sort
orders the lines under each task, a removed one among them on its values; ``kinds`` chooses what
is returned. The totals and the meta are those of the compared revision, ``difference`` not
restricting them. The union compares every value of a node as the API writes it, which its reader
gives (``written``): the core does not know the form of a response. Under a filter of progress,
``include_differences`` retains in addition the nodes in difference the filter leaves out, judged
on every other filter (EP-27, US-2340): the revisions are read without it, and a node is kept
whose task is of a progress asked, or that is in difference; the totals of the revision read are
then those of the nodes kept, as a reading counts them.

The totals of the base (``base_totals``, US-2350) are counted on the nodes the reading retains
without ``difference``, as the base carries them: the removed ones included, the added ones left
out, a line retained by its parent in the revision read, as for the differences of amounts; their
difference with the totals of the revision read (``totals_delta``) is counted on the same nodes.

The differences of amounts are counted on the lines retained, removed ones included, whatever
``kinds`` (``amount_deltas``): each line counts its amounts in the compared revision under the
nature of its category and its subproject there, minus its amounts in the base revision under its
own there (#1751), the nature read on the images of each revision. A key whose two differences are
nought is left out; the sum by subproject is that by nature, each line counted once in each.

A comparison filtered by nothing but its kinds, its progress and its sort — what the three grids
ask (US-5430) — reads the reading kept of the base, and that of the revision read when it is marked,
its columns when it is current (EP-26, "La comparaison", US-2270, US-2220): the API gives what the
union reads of their nodes, and applies to them the place, the mark and the base of each node
returned (``compare_united``); the revisions are read and judged first (``compared_places``), as
``compare`` reads and judges them. Those three filters are judged on the values the nodes are
written with, which the union holds already: another one reads the rows (``read_whole``).
"""

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import TYPE_CHECKING

from waterfall.core.estimate.indicating import natures_of
from waterfall.core.estimate.reading import LineView, counted_hours, sort_written
from waterfall.core.estimate.uniting import (
    LINE,
    PREDECESSORS,
    TASK,
    UNCHANGED,
    LineAmounts,
    PlacedNode,
    Union,
    UnitedNode,
    unite,
)
from waterfall.core.planning.interface import (
    Amounts,
    NodeFilters,
    Place,
    StructureTotals,
    constants_of,
    read_structure,
)
from waterfall.core.projects.interface import subproject_labels
from waterfall.core.revisions.interface import (
    aimed_structure,
    branch_base,
    read_revision_for,
)
from waterfall.platform.errors import (
    NOT_FOUND,
    STATE_FORBIDS_OPERATION,
    ConflictError,
    NotFoundError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping, Sequence
    from datetime import datetime
    from typing import Any
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import LineSort, NodeView
    from waterfall.core.revisions.interface import RevisionRead

REVISION_MARKED = "revision_marked"
COST_TYPE = "cost_type"
SUBPROJECT = "subproject"
UNASSIGNED = "unassigned"
ZERO = Decimal("0.00")


@dataclass(frozen=True, slots=True)
class ComparisonAsked:
    """What a comparison asks: the base revision, the compared one, and how its tree is read.

    ``differences`` the marks ``difference`` keeps, none to keep them all; ``include_differences``
    whether the nodes in difference a filter of progress leaves out are retained too.
    """

    from_revision_id: UUID
    to_revision_id: UUID
    filters: NodeFilters
    differences: tuple[str, ...] | None = None
    include_differences: bool = False


# How the reader writes a node whole, as the API does (``Node``): what the union compares of it.
type Written = Callable[[NodeView], Mapping[str, Any]]


@dataclass(frozen=True, slots=True)
class ComparedNode:
    """A node of the comparison: as it is read, numbered in the union, its mark and its base.

    ``base`` what the base carried of the values that differ, by their name in the node, of a
    modified node present on both sides; none for any other (``PlacedNode.base``); ``deltas`` the
    differences of its dates, durations and amounts (``PlacedNode.deltas``).
    """

    view: NodeView
    difference: str
    changes: tuple[str, ...]
    base: dict[str, Any] | None
    deltas: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class CountedTotals:
    """The totals of some nodes (``NodeTotals``), or a difference of two (``NodeTotalsDelta``)."""

    task_count: int
    totals: StructureTotals


@dataclass(frozen=True, slots=True)
class AmountDelta:
    """The differences of the budgeted and re-estimated amounts of a nature or a subproject."""

    dimension: str
    key: str
    label: str | None
    budgeted: Decimal
    reestimated: Decimal


@dataclass(frozen=True, slots=True)
class Comparison:
    """A comparison of two revisions (``RevisionComparison``), the totals of the compared one.

    ``base_totals`` those of the base on the same nodes, ``totals_delta`` their difference.
    """

    from_revision_id: UUID
    to_revision_id: UUID
    items: tuple[ComparedNode, ...]
    totals: CountedTotals
    base_totals: CountedTotals
    totals_delta: CountedTotals
    summary_depth: int
    scheduled_at: datetime
    amount_deltas: tuple[AmountDelta, ...]


@dataclass(frozen=True, slots=True)
class UnitedComparison[K]:
    """A comparison of what the union reads of two structures read whole (``compare_united``).

    ``items`` the nodes returned, in their order, each placed and marked; ``totals`` those of the
    revision read, of the nodes retained, ``base_totals`` those of the base, ``totals_delta`` their
    difference.
    """

    items: tuple[PlacedNode[K], ...]
    amount_deltas: tuple[AmountDelta, ...]
    totals: CountedTotals
    base_totals: CountedTotals
    totals_delta: CountedTotals


def _revision(session: Session, project_id: UUID, revision_id: UUID) -> tuple[RevisionRead, Place]:
    """Read a revision of the project and its main structure; or refuse (404)."""
    read = read_revision_for(session, project_id, revision_id)
    structure_id = aimed_structure(session, project_id, revision_id, None)
    if structure_id is None:
        raise NotFoundError(NOT_FOUND)
    return read, Place(project_id, revision_id, structure_id)


def compared_places(
    session: Session, project_id: UUID, asked: ComparisonAsked
) -> tuple[tuple[RevisionRead, RevisionRead], tuple[Place, Place]]:
    """Read the two revisions a comparison asks and their main structures, the base one first.

    A revision unknown or of another project refused first (404), then a base not marked (409):
    the revision read may be the current one, which nothing of the comparison keeps.
    """
    base_read, base_place = _revision(session, project_id, asked.from_revision_id)
    compared_read, compared_place = _revision(session, project_id, asked.to_revision_id)
    if not base_read.marked:
        raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": REVISION_MARKED})
    return (base_read, compared_read), (base_place, compared_place)


def _retained[K](
    union: Union[K], sides: tuple[Collection[K], Collection[K]], subtree_of: K | None
) -> set[K]:
    """Give the nodes the filters retain themselves, without their ancestors nor the marks.

    ``sides`` the nodes the filters retain of each structure, the base one first.
    """
    base, compared = sides
    held = set(compared)
    held |= {each for each in union.removed if each in base}
    if subtree_of is not None:
        held &= set(union.subtree(subtree_of))
    return held


def _marked[K](union: Union[K], held: set[K], differences: tuple[str, ...] | None) -> set[K]:
    """Give the nodes retained whose mark is one ``difference`` keeps; all of them without it."""
    if differences is None:
        return held
    return {each for each in held if union.difference[each] in differences}


def _summed[K](union: Union[K], held: Collection[K], *, base: bool, tasks: bool) -> CountedTotals:
    """Count the totals of the nodes retained as one revision carries them (``NodeTotals``).

    ``base`` the base revision, its removed nodes included and the added ones left out, or the
    revision read, the reverse; ``tasks`` whether the tasks are counted, which they are not
    under a filter of the line (#2699). A node of another kind is a line counted, its figures
    summed, as a reading counts them.
    """
    task_count, line_count, amounts = 0, 0, Amounts()
    for node_id in held:
        node = union.base.get(node_id) if base else union.nodes[node_id]
        if node is None or (not base and node_id in union.removed):
            continue
        if node.kind == TASK:
            task_count += 1
            continue
        line_count += 1
        if node.line is not None:
            figures = node.line
            amounts += Amounts(figures.hours, figures.base, figures.budgeted, figures.reestimated)
    return CountedTotals(task_count if tasks else 0, StructureTotals(line_count, amounts))


def _less(read: CountedTotals, base: CountedTotals) -> CountedTotals:
    """Give the difference of two totals, field by field, the revision read less the base."""
    now, then = read.totals.amounts, base.totals.amounts
    return CountedTotals(
        read.task_count - base.task_count,
        StructureTotals(
            read.totals.line_count - base.totals.line_count,
            Amounts(
                now.hours - then.hours,
                now.base - then.base,
                now.budgeted - then.budgeted,
                now.reestimated - then.reestimated,
            ),
        ),
    )


def compared_totals[K](
    union: Union[K], sides: tuple[Collection[K], Collection[K]]
) -> tuple[CountedTotals, CountedTotals, CountedTotals]:
    """Give the totals of the revision read and of the base, and their gap.

    ``sides`` the nodes of each structure, the base one first: the nodes counted are those the
    comparison retains of them, as ``compare_united`` counts them (``_retained``, no subtree). Pure,
    the tasks counted: a removed node in the base alone, an added one in the revision read alone,
    the gap the revision read less the base (WF-IHM-0160). The numeric examples of the totals of a
    comparison replay it (US-4730).
    """
    counted = _retained(union, sides, None)
    read = _summed(union, counted, base=False, tasks=True)
    base_totals = _summed(union, counted, base=True, tasks=True)
    return read, base_totals, _less(read, base_totals)


def _ordered[K](union: Union[K], held: set[K], *, ancestors: bool) -> list[K]:
    """Give the nodes returned in the order of the union: those held, and their ancestors."""
    returned = set(held)
    if ancestors:
        returned |= {ancestor for each in held for ancestor in union.ancestors(each)}
    return [each for each in union.order if each in returned]


def _sorted[K](union: Union[K], order: list[K], sort: LineSort) -> list[K]:
    """Sort the lines under each task, a removed one on its values; the tasks keep their place.

    The lines of a task come together before its subtasks: each run of them is sorted alone.
    """
    lines = {
        each: line for each in order if (line := union.nodes[each].values.get(LINE)) is not None
    }
    ordered = sort_written(lines, sort) if lines else None
    if ordered is None:
        return order
    rank = {each: place for place, each in enumerate(ordered)}
    result: list[K] = []
    run: list[K] = []
    for each in [*order, None]:
        if each is not None and each in rank:
            run.append(each)
            continue
        result += sorted(run, key=rank.__getitem__)
        run = []
        if each is not None:
            result.append(each)
    return result


def _placed[K](
    union: Union[K], held: set[K], filters: NodeFilters, *, ancestors: bool
) -> list[PlacedNode[K]]:
    """Give the nodes returned, placed: those held and their ancestors, sorted, of the kinds."""
    order = _ordered(union, held, ancestors=ancestors)
    if filters.sort is not None:
        order = _sorted(union, order, filters.sort)
    if filters.kinds is not None:
        order = [each for each in order if union.nodes[each].kind in filters.kinds]
    return [union.placed(each) for each in order]


def _is_provision(view: NodeView) -> bool:
    """Tell whether a node read is a provision line, whose figures are computed (#4274)."""
    facet = None if view.facet is None else view.facet.view
    return isinstance(facet, LineView) and facet.is_computed


def _united(view: NodeView, written: Written) -> UnitedNode[UUID]:
    """Give what the union reads of a node as a reading of the rows gives it, and its values."""
    facet = None if view.facet is None else view.facet.view
    line = facet if isinstance(facet, LineView) else None
    return UnitedNode(
        view.node_id,
        view.lineage_id,
        view.kind,
        view.parent_id,
        tuple(each.predecessor_id for each in view.predecessors),
        written(view),
        None
        if line is None
        else LineAmounts(
            line.cost_category_id,
            line.subproject_id,
            line.budgeted_amount,
            line.reestimated_amount,
            counted_hours(line.quantity, line.hours),
            line.base_amount,
        ),
    )


def _placed_view(view: NodeView, placed: PlacedNode[UUID]) -> NodeView:
    """Give a node of a reading of the rows as the union returns it: placed, renamed, read-only."""
    predecessors = view.predecessors
    if placed.predecessors:
        predecessors = tuple(
            each
            if renamed is None
            else replace(each, predecessor_id=renamed[0], row_number=renamed[1])
            for each, renamed in zip(view.predecessors, placed.predecessors, strict=True)
        )
    return replace(
        view,
        parent_id=placed.parent_id,
        row_number=placed.row_number,
        level=placed.level,
        position=placed.position,
        predecessors=predecessors,
        editable_fields=() if placed.removed else view.editable_fields,
    )


@dataclass(slots=True)
class _Deltas:
    """The differences summed by key, each key with its label."""

    sums: dict[tuple[str, UUID | None], tuple[Decimal, Decimal]]
    labels: dict[tuple[str, UUID | None], str | None]

    def add(self, key: tuple[str, UUID | None], line: LineAmounts, sign: int) -> None:
        """Count the amounts of a line under a key, added or taken away."""
        budgeted, reestimated = self.sums.get(key, (ZERO, ZERO))
        self.sums[key] = (
            budgeted + sign * line.budgeted,
            reestimated + sign * line.reestimated,
        )


def _amount_deltas(
    session: Session,
    project_id: UUID,
    reads: tuple[RevisionRead, RevisionRead],
    sides: tuple[Sequence[LineAmounts], Sequence[LineAmounts]],
) -> tuple[AmountDelta, ...]:
    """Sum the differences of the lines, each under its key in each revision; drop the nought."""
    base_read, compared_read = reads
    before, after = sides
    deltas = _Deltas({}, {})
    for read, lines, sign in ((base_read, before, -1), (compared_read, after, 1)):
        natures = natures_of(session, project_id, read, {each.cost_category_id for each in lines})
        for line in lines:
            # Never a ``KeyError``: ``natures_of`` finds the category of every line, on the images
            # or on the reference; proved by ``test_comparison.py``,
            # ``test_a_category_a_line_bears_lacks_never_both_its_image_and_the_reference``.
            nature = natures[line.cost_category_id]
            # The label of the compared revision prevails: it is added after the base one.
            deltas.labels[(COST_TYPE, nature.cost_type_id)] = nature.label
            deltas.add((COST_TYPE, nature.cost_type_id), line, sign)
            deltas.add((SUBPROJECT, line.subproject_id), line, sign)
    named = [key for dimension, key in deltas.sums if dimension == SUBPROJECT and key is not None]
    for subproject_id, label in subproject_labels(session, project_id, named).items():
        deltas.labels[(SUBPROJECT, subproject_id)] = label
    found: list[AmountDelta] = []
    for dimension in (COST_TYPE, SUBPROJECT):
        keys = [key for held, key in deltas.sums if held == dimension]
        ordered: list[UUID | None] = [*sorted(each for each in keys if each is not None)]
        if None in keys:
            ordered.append(None)
        for key in ordered:
            budgeted, reestimated = deltas.sums[(dimension, key)]
            if budgeted == 0 and reestimated == 0:
                continue
            found.append(
                AmountDelta(
                    dimension,
                    UNASSIGNED if key is None else str(key),
                    deltas.labels.get((dimension, key)),
                    budgeted,
                    reestimated,
                )
            )
    return tuple(found)


def _counted[K](
    union: Union[K], held: Collection[K]
) -> tuple[list[LineAmounts], list[LineAmounts]]:
    """Give the lines retained as each revision has them: the base one's, the compared one's."""
    before: list[LineAmounts] = []
    after: list[LineAmounts] = []
    for node_id in held:
        node = union.nodes[node_id]
        if node.kind == TASK:
            continue
        base = union.base.get(node_id)
        if base is not None and base.line is not None:
            before.append(base.line)
        if node_id not in union.removed and node.line is not None:
            after.append(node.line)
    return before, after


def _of_progress[K](
    nodes: Mapping[K, UnitedNode[K]], node_id: K, progress: Collection[str]
) -> bool:
    """Tell whether a filter of progress retains a node: its task, or itself, is of one asked.

    ``nodes`` those of the two structures: a line by the task that bears it in its own, as a
    reading retains it.
    """
    node = nodes[node_id]
    bearer = node if node.kind == TASK or node.parent_id is None else nodes[node.parent_id]
    task = bearer.values.get(TASK)
    return task is not None and task["progress"] in progress


def _progressing[K](
    union: Union[K],
    counted: set[K],
    nodes: Mapping[K, UnitedNode[K]],
    asked: ComparisonAsked,
) -> set[K]:
    """Give the nodes counted a filter of progress retains; with it, the nodes in difference."""
    progress = asked.filters.progress or ()
    return {
        each
        for each in counted
        if (asked.include_differences and union.difference[each] != UNCHANGED)
        or _of_progress(nodes, each, progress)
    }


def compare(
    session: Session, project_id: UUID, asked: ComparisonAsked, written: Written
) -> Comparison:
    """Compare a revision with a marked base, read as ``listNodes`` reads a structure.

    ``written`` how the reader writes a node whole, whose values the union compares.
    """
    reads, places = compared_places(session, project_id, asked)
    return _compare(session, project_id, asked, _Compared(reads, places), written)


def compare_differential(
    session: Session,
    place: Place,
    filters: NodeFilters,
    differences: tuple[str, ...] | None,
    written: Written,
) -> Comparison:
    """Read a differential as a diff with its base (``listNodes``).

    As ``compare`` reads two revisions, the base being the base of the differential, in its
    revision — the copy of the main structure it keeps, and not the main structure, which may have
    moved since (US-3050) —, which the union matches by lineage (WF-REV-0100, WF-DAT-0030): a node
    of the differential that its base lacks is added, a node of the base that the differential
    lacks removed, at its place, read-only, and every other node unchanged or modified (C-361),
    with what its base carried of what differs and every change named, ``other`` included, as two
    revisions are compared (``NodeChange``, US-4920; #6457, which revisits #5761). The base holds no
    provision line, which the differential does not present removed (#4035). A differential merged
    is read so in the revision its merge marked, against the base it had. The totals are the
    differential's, the removed nodes left out of them; ``differences`` the marks ``difference``
    keeps, none to keep them all.

    The own estimate of a risk is read so while it is whole (EP-30); once pruned, by
    ``compare_pruned``.
    """
    project_id, revision_id = place.project_id, place.revision_id
    read = read_revision_for(session, project_id, revision_id)
    base_id = branch_base(session, project_id, place.structure_id)
    if base_id is None:
        raise NotFoundError(NOT_FOUND)
    asked = ComparisonAsked(revision_id, revision_id, filters, differences)
    places = (Place(project_id, revision_id, base_id), place)
    return _compare(session, project_id, asked, _Compared((read, read), places), written)


@dataclass(frozen=True, slots=True)
class PrunedAsked:
    """What the reading of an own estimate pruned asks: what it is read against, and how.

    ``against`` the revision and the structure its differences are exact against — the marked
    revision it names and its main structure, or its own revision and its base (US-4890) —;
    ``presented`` what it presents there; ``filters`` and ``differences`` as for a differential.
    """

    against: tuple[UUID, UUID]
    presented: Presented
    filters: NodeFilters
    differences: tuple[str, ...] | None


def compare_pruned(
    session: Session, place: Place, asked: PrunedAsked, written: Written
) -> Comparison:
    """Read an own estimate pruned as a diff with the structure it is exact against (``listNodes``).

    Once pruned, the own estimate of a risk holds what it designates alone, and is read against the
    structure its differences are exact against: the main structure of the marked revision it names
    (EP-30, "La lecture", US-3070/L4), or its base, pruned out of date (US-4890), in its revision as
    in a marked one. The nodes of its lineages and what it abandons are read there, each node it
    designates presented added or modified, the values of that structure in regard, what it
    abandons removed at its place, under its parent, its other nodes — the ancestors of what it
    designates, the ends of its links — unchanged, none with a base. The totals are its own, the
    removed nodes left out of them.
    """
    project_id, revision_id = place.project_id, place.revision_id
    named, main_id = asked.against
    reads = (
        read_revision_for(session, project_id, named),
        read_revision_for(session, project_id, revision_id),
    )
    compared = ComparisonAsked(named, revision_id, asked.filters, asked.differences)
    places = (Place(project_id, named, main_id), place)
    read = _Compared(reads, places, asked.presented)
    return _compare(session, project_id, compared, read, written)


@dataclass(frozen=True, slots=True)
class Presented:
    """What the reading of an own estimate pruned presents, by lineage (EP-30, "La lecture").

    ``designated`` the nodes it presents added or modified — the tasks and the lines it designates
    against the main structure it is exact against —, ``abandoned`` those it presents removed, each
    with what is under it there.
    """

    designated: frozenset[UUID]
    abandoned: frozenset[UUID]

    def retained(
        self,
        base: Sequence[UnitedNode[UUID]],
        compared: Sequence[UnitedNode[UUID]],
        provisions: Collection[UUID],
    ) -> list[UnitedNode[UUID]]:
        """Give the nodes of the main structure the reading holds, by lineage, and what it abandons.

        The nodes of the lineages the own estimate holds, and each node it abandons with what is
        under it there, in the order of the plan, a parent before its children, but its
        ``provisions``: an own estimate holds no provision line, and does not present one removed
        (#4035). Their predecessors the reading does not hold are left out: the own estimate holds
        no link to a task it does not hold.
        """
        lineages = {each.lineage_id for each in compared}
        held: dict[UUID, UnitedNode[UUID]] = {}
        gone: set[UUID] = set()
        for node in base:
            if node.node_id in provisions:
                continue
            if node.lineage_id in self.abandoned or node.parent_id in gone:
                gone.add(node.node_id)
            elif node.lineage_id not in lineages:
                continue
            held[node.node_id] = node
        return [_linked_within(each, held) for each in held.values()]

    def mark(self, union: Union[UUID]) -> None:
        """Present unchanged each node of the own estimate it does not designate: an ancestor."""
        for node_id, node in union.nodes.items():
            if node_id in union.removed or node.lineage_id in self.designated:
                continue
            union.difference[node_id], union.changes[node_id] = UNCHANGED, ()
            union.base_values.pop(node_id, None)
            union.deltas.pop(node_id, None)


def _linked_within(node: UnitedNode[UUID], held: Mapping[UUID, object]) -> UnitedNode[UUID]:
    """Give a node with the predecessors among ``held`` alone, its links and their values alike."""
    written = node.values.get(PREDECESSORS) or ()
    kept = [
        (each, link) for each, link in zip(node.predecessors, written, strict=True) if each in held
    ]
    if len(kept) == len(node.predecessors):
        return node
    return node._replace(
        predecessors=tuple(each for each, _ in kept),
        values={**node.values, PREDECESSORS: [link for _, link in kept]},
    )


@dataclass(frozen=True, slots=True)
class _Compared:
    """The two structures a comparison reads: their revisions, their places, the base one first.

    ``presented`` what an own estimate pruned presents, read against a main structure; none for
    any other comparison. A branch is compared as two revisions are, every change named
    (``NodeChange``, ``other`` included; US-4920).
    """

    reads: tuple[RevisionRead, RevisionRead]
    places: tuple[Place, Place]
    presented: Presented | None = None


def _compare(
    session: Session,
    project_id: UUID,
    asked: ComparisonAsked,
    revisions: _Compared,
    written: Written,
) -> Comparison:
    """Compare two structures read as ``listNodes`` reads them, the base one first.

    The base one may be the base of a differential, which a request never names: the places are
    the caller's, which reads the base of a differential (``compare_differential``) or the main
    structure of a revision (``compared_places``).
    """
    reads, presented = revisions.reads, revisions.presented
    base_place, compared_place = revisions.places
    filters = asked.filters
    widened = asked.include_differences and filters.progress is not None
    reading = replace(filters, progress=None) if widened else filters
    compared = read_structure(session, compared_place, reading)
    # The window is the union's: a removed node is held in the base structure whole.
    base = read_structure(session, base_place, replace(reading, subtree_of=None), base=True)
    base_nodes = [_united(each, written) for each in base.nodes]
    compared_nodes = [_united(each, written) for each in compared.nodes]
    if presented is not None:
        provisions = {each.node_id for each in base.nodes if _is_provision(each)}
        base_nodes = presented.retained(base_nodes, compared_nodes, provisions)
    union = unite(base_nodes, compared_nodes, constants_of(session))
    if presented is not None:
        presented.mark(union)
    views = {each.node_id: each for each in (*base.nodes, *compared.nodes)}
    sides = (base.kept | base.lines, compared.kept | compared.lines)
    counted = _retained(union, sides, filters.subtree_of)
    tasks = filters.lines is None
    totals = CountedTotals(compared.task_count, compared.totals)
    if widened:
        nodes = {each.node_id: each for each in (*base_nodes, *compared_nodes)}
        counted = _progressing(union, counted, nodes, asked)
        totals = _summed(union, counted, base=False, tasks=tasks)
    base_totals = _summed(union, counted, base=True, tasks=tasks)
    held = _marked(union, counted, asked.differences)
    placed = _placed(union, held, filters, ancestors=filters.timeline_id is None)
    return Comparison(
        from_revision_id=asked.from_revision_id,
        to_revision_id=asked.to_revision_id,
        items=tuple(
            ComparedNode(
                _placed_view(views[each.node_id], each),
                each.difference,
                each.changes,
                each.base,
                each.deltas,
            )
            for each in placed
        ),
        totals=totals,
        base_totals=base_totals,
        totals_delta=_less(totals, base_totals),
        summary_depth=compared.summary_depth,
        scheduled_at=compared.scheduled_at,
        amount_deltas=_amount_deltas(session, project_id, reads, _counted(union, held)),
    )


def read_whole(filters: NodeFilters) -> bool:
    """Tell whether ``compare_united`` answers these filters, of the two structures read whole.

    The kinds, the progress and the sort: each judged on what a node is written with (US-5430).
    """
    return replace(filters, kinds=None, progress=None, sort=None) == NodeFilters()


def compare_united[K](
    session: Session,
    project_id: UUID,
    reads: tuple[RevisionRead, RevisionRead],
    sides: tuple[Sequence[UnitedNode[K]], Sequence[UnitedNode[K]]],
    asked: ComparisonAsked,
) -> UnitedComparison[K]:
    """Compare two structures read whole by what the union reads of their nodes.

    What ``compare`` gives of a comparison whose filters ``read_whole`` accepts, from what the
    reader gives of each structure — the nodes of two readings kept, written as the API writes them
    (US-2270): the nodes returned, placed, marked and with their base, which the reader applies to
    what it read, the differences of amounts, and the totals of each side and their difference.
    ``reads`` the two revisions ``compared_places`` read.
    """
    base, compared = sides
    union = unite(base, compared, constants_of(session))
    every = ({each.node_id for each in base}, {each.node_id for each in compared})
    counted = _retained(union, every, None)
    if asked.filters.progress is not None:
        nodes = {each.node_id: each for each in (*base, *compared)}
        counted = _progressing(union, counted, nodes, asked)
    held = _marked(union, counted, asked.differences)
    return UnitedComparison(
        tuple(_placed(union, held, asked.filters, ancestors=True)),
        _amount_deltas(session, project_id, reads, _counted(union, held)),
        *compared_totals(union, (counted, counted - union.removed)),
    )
