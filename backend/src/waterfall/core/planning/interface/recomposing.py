# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The part of the planning in the recomposition of an own estimate pruned (US-3070/L5).

The recomposition makes an own estimate pruned whole again (EP-30, "La recomposition, la mise à
jour et l'élagage"): its base and its structure copied from the main structure of the marked
revision it names, priced and dated again in the current revision, what it designates laid on its
structure by the lineage, the engine replayed once. Its parts of ``register_compose``:

- ``compose_tasks``, at the stage ``nodes``: the main structure of the marked revision copied into
  the base and into the structure, as the opening of a revision copies a structure — its lines
  taking the budgeted amount of the reference, the provision lines left out (#4008) —, the nodes the
  own estimate held set aside first; each task it holds replaces the copy of its lineage, whose
  children pass under it, and whose links name it, but a link of the same two lineages it holds,
  whose type and lag it keeps, and a link it abandons; each task it abandons leaves the copy with
  what is under it. Its tasks the copy lacks — those it adds — complete it as they are;
- the estimate does the same of the lines, after it (``composed_lines``, ``drop_composed``);
- ``compose_end``, at the stage ``end``: each node of the structure at its place among its
  siblings — those of the copy at the rank the main structure gave them, those the own estimate
  held at theirs, a task it adds after what preceded it there —, then the base and the structure
  replayed once, every line priced again on the dates of its task, in the current revision.

The base is that of the counter the own estimate retains if another branch made it, which the parts
neither copy into nor replay (EP-45); or, pruned out of date, the base it kept, which they copy from
instead of the main structure of a marked revision, and neither write nor replay (US-4890).

What the parts keep for those after them is under ``SHARED`` (``_Laid``).
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

from sqlalchemy import ARRAY, Integer, Uuid, bindparam, column, delete, func, select, update

from waterfall.core.planning.interface.closing import delete_structure_nodes_among
from waterfall.core.planning.interface.copying import copy_structure_nodes
from waterfall.core.planning.rescheduling import Holding, replayed
from waterfall.core.planning.shaping import PARKED
from waterfall.core.planning.tables import Node, TaskLink
from waterfall.core.planning.tree import LINE, TASK
from waterfall.core.revisions.interface import CopyImposed, RevisionCopy
from waterfall.platform.database import among, copies, unnested

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.revisions.interface import OwnEstimateComposing

# Where the parts of the planning keep what they read for the estimate's and for the end.
SHARED = "planning.recomposition"


class _Row(NamedTuple):
    """A node of a structure as the recomposition places it."""

    lineage_id: UUID
    kind: str
    parent_id: UUID | None
    rank: int


@dataclass(frozen=True, slots=True)
class _Laid:
    """What the recomposition read of the structure, around the copy.

    ``own`` the nodes the own estimate held, as they were before the copy, by node; ``copied`` the
    node of each lineage the copy brought into the structure; ``places`` the place the main
    structure gave each of them: the lineage of its parent, none at the first level, and its rank.
    """

    own: Mapping[UUID, _Row]
    copied: Mapping[UUID, UUID]
    places: Mapping[UUID, tuple[UUID | None, int]]


@dataclass(frozen=True, slots=True)
class ComposedLines:
    """The lines of the structure of a recomposition, once the copy is laid, for the estimate.

    ``copied`` the node of each line the copy brought, by its lineage; ``held`` the lineages of the
    lines the own estimate held, which replace those of the copy.
    """

    copied: Mapping[UUID, UUID]
    held: frozenset[UUID]


def _rows(session: Session, project_id: UUID, structure_id: UUID) -> dict[UUID, _Row]:
    """Read the nodes of a structure, their lineage, their kind and their place, by node."""
    found = session.execute(
        select(Node.id, Node.lineage_id, Node.kind, Node.parent_id, Node.rank).where(
            Node.project_id == project_id, Node.structure_id == structure_id
        )
    ).all()
    return {each.id: _Row(each.lineage_id, each.kind, each.parent_id, each.rank) for each in found}


def _laid(composing: OwnEstimateComposing) -> _Laid:
    """Give what the part of the nodes read, for the estimate and the end."""
    held = composing.shared.get(SHARED)
    if not isinstance(held, _Laid):
        msg = "the planning lays the copy before the other parts of a recomposition"
        raise TypeError(msg)
    return held


def _copy(composing: OwnEstimateComposing, held: Collection[UUID]) -> None:
    """Copy the main structure of the marked revision named into the base and the structure.

    Into the base when it is born with the recomposition: another branch's is left as it is (EP-45).
    The base an own estimate pruned out of date kept, of its own revision, is copied into its
    structure alone, its lines as they are, as a differential opened copies (US-4890). The copy
    into the structure takes the identifiers the witness imposes (``imposed``), but on the lineages
    ``held``, which the nodes the own estimate holds bear already.
    """
    named, main_id = composing.source
    nodes = {lineage: node for lineage, node in composing.imposed.items() if lineage not in held}
    imposed = CopyImposed(nodes={composing.structure_id: nodes})
    for target in _born(composing, composing.base_id, composing.structure_id):
        copy = RevisionCopy(
            composing.session,
            composing.project_id,
            named,
            composing.revision_id,
            composing.act.at,
            composing.act.author,
            {main_id: target},
            within_revision=named == composing.revision_id,
            imposed=imposed,
        )
        copy_structure_nodes(copy)


def _born(composing: OwnEstimateComposing, *structures: UUID) -> list[UUID]:
    """Give the structures a recomposition writes: all but the base another branch holds (EP-45)."""
    return [each for each in structures if composing.base_born or each != composing.base_id]


def compose_tasks(composing: OwnEstimateComposing) -> None:
    """Copy the main structure into the base and the structure, and lay the tasks held on it.

    Its part of a recomposition at the stage ``nodes``. The nodes the own estimate held are set
    aside first — their ranks parked —, so that the copy enters beside them.
    """
    session, project_id = composing.session, composing.project_id
    structure_id = composing.structure_id
    own = _rows(session, project_id, structure_id)
    own_links = frozenset(
        session.scalars(
            select(TaskLink.id).where(
                TaskLink.project_id == project_id, TaskLink.structure_id == structure_id
            )
        )
    )
    if own:
        session.execute(
            update(Node)
            .where(Node.project_id == project_id, Node.structure_id == structure_id)
            .values(rank=Node.rank + PARKED)
            .execution_options(synchronize_session=False)
        )
    _copy(composing, {row.lineage_id for row in own.values()})
    rows = _rows(session, project_id, structure_id)
    copied = {row.lineage_id: node for node, row in rows.items() if node not in own}
    lineages = {node: row.lineage_id for node, row in rows.items()}
    places = {
        row.lineage_id: (None if row.parent_id is None else lineages[row.parent_id], row.rank)
        for node, row in rows.items()
        if node not in own
    }
    composing.shared[SHARED] = _Laid(own, copied, places)
    replaced = {
        copied[row.lineage_id]: node
        for node, row in own.items()
        if row.kind == TASK and row.lineage_id in copied
    }
    _relink(composing, rows, replaced, own_links)
    if replaced:
        moved = copies(replaced, "replaced")
        session.execute(
            update(Node)
            .where(
                Node.project_id == project_id,
                Node.structure_id == structure_id,
                Node.parent_id == moved.c.source,
            )
            .values(parent_id=moved.c.copy)
            .execution_options(synchronize_session=False)
        )
        delete_structure_nodes_among(session, project_id, structure_id, list(replaced))
    abandoned = {each.lineage_id for each in composing.abandoned if each.lineage_id is not None}
    tops = [
        node
        for lineage, node in copied.items()
        if lineage in abandoned and node not in replaced and rows[node].kind == TASK
    ]
    _delete_subtrees(composing, tops)


def _relink(
    composing: OwnEstimateComposing,
    rows: Mapping[UUID, _Row],
    replaced: Mapping[UUID, UUID],
    own_links: Collection[UUID],
) -> None:
    """Make the links of the copy name the tasks held in place of their copies.

    A link of the copy whose two lineages a link of the own estimate joins goes — the own
    estimate's keeps its type and its lag —, as does a link it abandons; a link to a task it
    abandons goes with the task.
    """
    session, project_id = composing.session, composing.project_id
    links = session.execute(
        select(TaskLink.id, TaskLink.predecessor_id, TaskLink.successor_id).where(
            TaskLink.project_id == project_id, TaskLink.structure_id == composing.structure_id
        )
    ).all()
    held = {
        (rows[each.predecessor_id].lineage_id, rows[each.successor_id].lineage_id)
        for each in links
        if each.id in own_links
    }
    held |= {each.link for each in composing.abandoned if each.link is not None}
    gone: list[UUID] = []
    moved: list[tuple[UUID, UUID, UUID]] = []
    for each in links:
        if each.id in own_links:
            continue
        pair = (rows[each.predecessor_id].lineage_id, rows[each.successor_id].lineage_id)
        if pair in held:
            gone.append(each.id)
            continue
        before = replaced.get(each.predecessor_id, each.predecessor_id)
        after = replaced.get(each.successor_id, each.successor_id)
        if (before, after) != (each.predecessor_id, each.successor_id):
            moved.append((each.id, before, after))
    if gone:
        session.execute(
            delete(TaskLink)
            .where(TaskLink.project_id == project_id, among(TaskLink.id, gone))
            .execution_options(synchronize_session=False)
        )
    if moved:
        relinked = unnested(
            "relinked",
            {
                "link": [link for link, _, _ in moved],
                "predecessor": [before for _, before, _ in moved],
                "successor": [after for _, _, after in moved],
            },
        )
        session.execute(
            update(TaskLink)
            .where(TaskLink.project_id == project_id, TaskLink.id == relinked.c.link)
            .values(predecessor_id=relinked.c.predecessor, successor_id=relinked.c.successor)
            .execution_options(synchronize_session=False)
        )


def _delete_subtrees(composing: OwnEstimateComposing, tops: Collection[UUID]) -> None:
    """Delete nodes of the structure and every node under them, their facets first."""
    if not tops:
        return
    session, project_id = composing.session, composing.project_id
    rows = _rows(session, project_id, composing.structure_id)
    children: dict[UUID, list[UUID]] = defaultdict(list)
    for node, row in rows.items():
        if row.parent_id is not None:
            children[row.parent_id].append(node)
    held: list[UUID] = []
    waiting = [each for each in tops if each in rows]
    while waiting:
        node = waiting.pop()
        held.append(node)
        waiting.extend(children[node])
    delete_structure_nodes_among(session, project_id, composing.structure_id, held)


def composed_lines(composing: OwnEstimateComposing) -> ComposedLines:
    """Tell the estimate the lines the copy brought into the structure, and those held."""
    laid = _laid(composing)
    rows = _rows(composing.session, composing.project_id, composing.structure_id)
    return ComposedLines(
        {
            lineage: node
            for lineage, node in laid.copied.items()
            if node in rows and rows[node].kind == LINE
        },
        frozenset(row.lineage_id for row in laid.own.values() if row.kind == LINE),
    )


def drop_composed(composing: OwnEstimateComposing, nodes: Collection[UUID]) -> None:
    """Delete lines of the copy the own estimate replaces or abandons, their facets first."""
    session, project_id = composing.session, composing.project_id
    delete_structure_nodes_among(session, project_id, composing.structure_id, list(nodes))


def compose_end(composing: OwnEstimateComposing) -> None:
    """Place every node of the structure among its siblings, then replay the base and it once.

    Its part of a recomposition at the stage ``end``, once every part has laid its nodes: the
    replay prices every line again on the dates of its task, in the current revision, the base
    first, against which the own estimate is read.
    """
    session, project_id = composing.session, composing.project_id
    laid = _laid(composing)
    rows = _rows(session, project_id, composing.structure_id)
    _ranked(session, project_id, _places(laid, rows))
    for structure_id in _born(composing, composing.base_id, composing.structure_id):
        tasks = session.scalars(
            select(Node.id).where(
                Node.project_id == project_id,
                Node.structure_id == structure_id,
                Node.kind == TASK,
            )
        ).all()
        replayed(session, project_id, structure_id, composing.act.at, Holding(repriced=tasks))


def _places(laid: _Laid, rows: Mapping[UUID, _Row]) -> dict[UUID, int]:
    """Give the rank each node of the structure takes among its siblings of its kind.

    The siblings the main structure placed under the same parent — the copies, and the nodes held
    it held there — keep the order of its ranks; each node held is put after those that preceded
    it there, the nodes the main structure lacks, or held under another parent, after what came
    before them in the own estimate: a run of them goes where its first node's rank falls among
    the copies.
    """
    groups: dict[tuple[UUID | None, str], list[UUID]] = defaultdict(list)
    for node, row in rows.items():
        groups[(row.parent_id, row.kind)].append(node)
    ranks: dict[UUID, int] = {}
    for (parent, _), nodes in groups.items():
        lineage = None if parent is None else rows[parent].lineage_id
        ordered = _ordered(laid, rows, lineage, nodes)
        ranks.update({node: rank for rank, node in enumerate(ordered, start=1)})
    return ranks


def _ordered(
    laid: _Laid, rows: Mapping[UUID, _Row], parent: UUID | None, nodes: Collection[UUID]
) -> list[UUID]:
    """Order the siblings of a parent of the given lineage: the main structure's, the own's."""
    places = laid.places
    placed = sorted(
        (
            node
            for node in nodes
            if node not in laid.own
            or (rows[node].lineage_id in places and places[rows[node].lineage_id][0] == parent)
        ),
        key=lambda node: places[rows[node].lineage_id][1],
    )
    known = set(placed)
    held = sorted((node for node in nodes if node in laid.own), key=lambda n: laid.own[n].rank)
    result: list[UUID] = []
    done: set[UUID] = set()
    at = 0
    threshold: int | None = None
    for node in held:
        if node in known:
            threshold = None
            while at < len(placed) and node not in done:
                each = placed[at]
                at += 1
                if each not in done:
                    result.append(each)
                    done.add(each)
            continue
        if threshold is None:
            threshold = laid.own[node].rank
        while (
            at < len(placed)
            and placed[at] not in laid.own
            and laid.places[rows[placed[at]].lineage_id][1] < threshold
        ):
            result.append(placed[at])
            done.add(placed[at])
            at += 1
        result.append(node)
        done.add(node)
    result += [each for each in placed[at:] if each not in done]
    return result


def _ranked(session: Session, project_id: UUID, ranks: Mapping[UUID, int]) -> None:
    """Write the ranks of nodes in one statement: the order is checked once it ends."""
    if not ranks:
        return
    given = (
        func.unnest(
            bindparam(None, list(ranks), type_=ARRAY(Uuid())),
            bindparam(None, list(ranks.values()), type_=ARRAY(Integer())),
        )
        .table_valued(column("node_id", Uuid()), column("rank", Integer()))
        .render_derived(name="ranked")
    )
    session.execute(
        update(Node)
        .where(Node.project_id == project_id, Node.id == given.c.node_id)
        .values(rank=given.c.rank)
        .execution_options(synchronize_session=False)
    )
