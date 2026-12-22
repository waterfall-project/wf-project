# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The part of the planning in the pruning of an own estimate, and in the reading of one pruned.

At the marking, an own estimate whole keeps only what it designates against its base (EP-30,
"L'élagage"; US-3070/L4; US-4890), by the rule of ``designated`` (US-3050/L3), by lineage:

- ``prune_tasks``, its part of ``register_prune`` at the stage ``kept``: the tasks it adds, those
  whose fields it changes, the two tasks of each link it adds, changes or removes, and the task a
  task it removes was under; what it removes is abandoned — a task, the topmost of those it
  removes, the tasks under it going with it, and a link whose two tasks it keeps; a link that goes
  with a task it removes is not;
- ``prune_nodes``, at the stage ``pruned``: the ancestors of every node a part kept are kept with
  it, and the rest of the structure deleted, its facets first; every node of the base goes, when
  the base goes with the pruning — not the base an own estimate out of date keeps (US-4890).

The estimate, whose part comes after, reads of the same structures read where each line stands
(``pruning_lines``).

The reading of an own estimate pruned (``listNodes``) compares it to the structure its differences
are exact against — the main structure of the marked revision it names, or its base, kept —:
``pruned_designations`` gives what it designates there, by the same rule — the tasks it adds or
changes, its links —, and where its lines and those of that structure stand, for the estimate to
tell the lines it designates.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.planning.interface.closing import delete_structure_nodes_but
from waterfall.core.planning.interface.merging import lines_in_order
from waterfall.core.planning.rebasing import designated, read_side
from waterfall.core.revisions.interface import Abandonment

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface.merging import MergedLine
    from waterfall.core.planning.rebasing import Pair, Side
    from waterfall.core.revisions.interface import OwnEstimatePruning

# Where the structures a pruning read are kept for the parts after the planning's.
SHARED = "planning.pruning"


@dataclass(frozen=True, slots=True)
class PrunedLines:
    """Where the lines of two structures stand, a base and the structure compared to it.

    ``base`` and ``structure`` their lines in the order of their plan, by the lineage of their task;
    ``tasks`` the node of each task of the structure, by its lineage.
    """

    base: tuple[MergedLine, ...]
    structure: tuple[MergedLine, ...]
    tasks: Mapping[UUID, UUID]


@dataclass(frozen=True, slots=True)
class PrunedDesignations:
    """What an own estimate pruned designates against the main structure of the revision it names.

    ``tasks`` the lineages of the tasks it presents added or modified: those it adds, those whose
    fields it changes, and the successor of each link it adds, changes or removes; ``lines`` where
    the lines of both stand.
    """

    tasks: frozenset[UUID]
    lines: PrunedLines


@dataclass(frozen=True, slots=True)
class _Sides:
    """The base and the structure of a pruning, read whole, by lineage."""

    base: Side
    structure: Side


def _sides(pruning: OwnEstimatePruning) -> _Sides:
    """Read the base and the structure of a pruning once, for every part of the planning."""
    held = pruning.shared.get(SHARED)
    if isinstance(held, _Sides):
        return held
    session, project_id = pruning.session, pruning.project_id
    found = _Sides(
        read_side(session, project_id, pruning.base_id),
        read_side(session, project_id, pruning.structure_id),
    )
    pruning.shared[SHARED] = found
    return found


def _links_held(pairs: Collection[Pair], structure: Side) -> list[Pair]:
    """Give the links whose two tasks the structure holds, in their order."""
    return sorted(pair for pair in pairs if all(structure.has(each) for each in pair))


def prune_tasks(pruning: OwnEstimatePruning) -> None:
    """Keep the tasks an own estimate designates and the ends of its links; tell what it abandons.

    Its part of a pruning at the stage ``kept``: what ``designated`` gives against its base.
    """
    sides = _sides(pruning)
    base, structure = sides.base, sides.structure
    gap = designated(base, structure)
    kept = set(gap.added) | set(gap.changed)
    for pair in (*gap.links_added, *gap.links_changed, *gap.links_removed):
        kept.update(each for each in pair if structure.has(each))
    topmost: list[UUID] = []
    for lineage in sorted(gap.removed):
        parent = base.parent(lineage)
        if parent in gap.removed:
            continue
        topmost.append(lineage)
        if parent is not None and structure.has(parent):
            kept.add(parent)
    pruning.kept.update(structure.tasks[each] for each in kept)
    pruning.abandoned.extend(Abandonment(each) for each in topmost)
    pruning.abandoned.extend(
        Abandonment(link=pair) for pair in _links_held(gap.links_removed, structure)
    )


def prune_nodes(pruning: OwnEstimatePruning) -> None:
    """Delete what no part kept of an own estimate, the ancestors of what they kept staying.

    Its part of a pruning at the stage ``pruned``; the nodes of the base go, all of them, when the
    base goes with the pruning (``base_left``, EP-45).
    """
    tree = _sides(pruning).structure.tree
    held: set[UUID] = set()
    for node in pruning.kept:
        current: UUID | None = node
        while current is not None and current not in held:
            held.add(current)
            current = tree.nodes[current].parent_id
    session, project_id = pruning.session, pruning.project_id
    delete_structure_nodes_but(session, project_id, pruning.structure_id, held)
    if pruning.base_left:
        delete_structure_nodes_but(session, project_id, pruning.base_id, ())


def pruning_lines(pruning: OwnEstimatePruning) -> PrunedLines:
    """Tell the estimate where the lines of the base and of the structure of a pruning stand."""
    sides = _sides(pruning)
    return _lines(sides.base, sides.structure)


def _lines(base: Side, structure: Side) -> PrunedLines:
    """Give where the lines of a base and of a structure stand, and the tasks of the structure."""
    return PrunedLines(
        lines_in_order(base.tree), lines_in_order(structure.tree), dict(structure.tasks)
    )


def pruned_designations(
    session: Session, project_id: UUID, structures: tuple[UUID, UUID]
) -> PrunedDesignations:
    """Give what an own estimate pruned designates against the main structure it is exact against.

    ``structures`` that main structure, of the marked revision the own estimate names, then the own
    estimate. Its tasks the main structure lacks are added; the others it holds are modified when
    it changes their fields, or a link of theirs as a successor — a link both of whose tasks it
    holds, the others being left out of it with the tasks they name.
    """
    main_id, structure_id = structures
    main, structure = (
        read_side(session, project_id, main_id),
        read_side(session, project_id, structure_id),
    )
    gap = designated(main, structure, partial=True)
    removed = _links_held(gap.links_removed, structure)
    successors = {after for _, after in (*gap.links_added, *gap.links_changed, *removed)}
    return PrunedDesignations(
        frozenset(gap.added) | frozenset(gap.changed) | frozenset(successors),
        _lines(main, structure),
    )
