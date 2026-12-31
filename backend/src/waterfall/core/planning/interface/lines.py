# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the planning tells EP-07 of the lines of a task, where a line is placed, how it is written.

A line of estimate is a node of the structure, under the task that bears it (EP-06, "Ce que le
cadrage décide"): the planning owns ``node``, and gives the estimate the lines of tasks
(``lines_of``) and the task of lines (``bearers_of``, US-1500), the lineages of lines
(``lineages_of``; ``lines_of_revision``, of the structures that hold their lineages alone), the
nodes of a structure by their lineage (``nodes_of_lineages``, the loader of the witness), the
lines of the structures of a revision, its bases' or not (``revision_lines``), those of structures
named, as a subquery (``structure_line_nodes``, #5083), those of the structure of a row, as an
array (``line_nodes_of``, US-5860), the nodes no base holds
(``outside_bases``, US-3050), the tasks of a structure that bear a line besides the provisions
(``bearing_tasks``, US-1590/L2), the structures that hold nodes (``structures_of``) and the
revisions that bear a kind of node (``revisions_bearing``). It places a line it creates
(``create_line_node``, from ``createNode``): under a task of the structure, a milestone included
(``UNKNOWN_TASK`` otherwise, WF-PLA-0050), among its lines before its subtasks, after
``after_node_id`` or after the last line — after the last line too when the sibling named is a
subtask (#1187) —; then the facet of its kind writes its own (``FacetHooks.create``). A write of
the facet of a line (``write_facet``, ``updateEstimateLine``) is framed as any write of the tree:
its revision judged, its entry of the history opened, its structure locked and read, the line at
the counter read (412); the facet writes, the node is counted, the structure redated and its lines
priced again (``writing``).

On the main structure, a line is neither created, written, deleted nor moved under a completed
task, or from it, which is first reopened from the Kanban: 409 ``STATE_FORBIDS_OPERATION``,
``task_not_completed``, after the conditions of the revision (WF-RAE-0040, WF-DEV-0050; #1767). In
a differential, it is (WF-REV-0050, EP-08). A line a move gives another task is judged by the hooks
of its kind once placed (``FacetHooks.moved``): a role that would leave the task that receives it
without an hour is refused there (WF-PLA-0010).

The estimate asks the planning, of the nodes of its lines, their revision (``node_revisions``) and
their structure with their row number in it (``node_rows``): a subproject that lines bear is named
by them (WF-DAT-0080).

An import of an estimate writes the lines it removes, moves, changes and creates in one write of
the tree (``write_lines``): a write a line at a time would pass through structures the file does
not give — two lines of a task that exchange their roles leave it, between the two writes, without
an hour —, which the engine refuses (WF-PLA-0010); and a removal a write each would replay the
engine once per line, the structure locked all along (US-3220, #4422).

Declared by US-1380/L1; filled by US-1490/L3 (EP-07, "Les points d'extension"); the deletion, the
move and the places of the lines by US-1490/L4; the counters of nodes an import reads before each
of its deletions (``node_versions``) and the write of its lines (``write_lines``) by US-1550/L3;
the lines it removes entered in that write by US-3220.

``revisions_bearing`` asks of several revisions at once, in one statement that probes each for one
node, and ``revisions_with_tasks`` answers the designation of a reference by it
(WF-CYC-0030; US-5400).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from sqlalchemy import ARRAY, ColumnElement, Uuid, exists, func, select, true, update

from waterfall.core.planning.carrying import (
    bearing,
    refuse_completed,
    refuse_completed_on,
    refuse_provision,
)
from waterfall.core.planning.interface.facets import (
    FacetCreation,
    FacetWrite,
    facets,
    refused_at,
)
from waterfall.core.planning.shaping import deleted, stamp
from waterfall.core.planning.shaping import place as put_in_place
from waterfall.core.planning.tables import Node
from waterfall.core.planning.tallying import provision_lines
from waterfall.core.planning.tree import LINE, TASK, read_tree
from waterfall.core.planning.writing import writing
from waterfall.core.revisions.interface import holds_its_lineages, in_no_base, not_a_base
from waterfall.platform.database import among, unnested
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    VALIDATION_FAILED,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping, Sequence
    from uuid import UUID

    from sqlalchemy import ColumnElement, SQLColumnExpression, Subquery
    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface.facets import FacetHooks
    from waterfall.core.planning.interface.nodes import NodeCreation
    from waterfall.core.planning.tree import NodeColumns, TaskColumns, Tree
    from waterfall.core.planning.writing import NodesWritten, Place, Write, Writer
    from waterfall.platform.audit import Act

UNKNOWN_TASK = "UNKNOWN_TASK"
NODE_NOT_SIBLING = "NODE_NOT_SIBLING"
# Which lines of a revision ``line_lineages`` gives.
type LinesHeld = Literal["main", "bases", "every"]


@dataclass(frozen=True, slots=True)
class FacetChange:
    """A write of the facet of a node: the node, the counter read, and what writes the facet.

    ``sent`` names the fields of the facet the write sends, as its body names them (``label``): a
    write that sends none but the inert fields of its kind takes the short path (US-2250).
    ``redating`` the pointers of the fields it sends that change the calendar its task and its lines
    are dated on, where a line priced past what its columns keep is refused (``refused_at``).
    """

    node_id: UUID
    lock_version: int
    apply: Callable[[FacetWrite], None]
    sent: frozenset[str]
    redating: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class LinesWrite:
    """The lines an import writes in one write of the tree (``write_lines``, US-1550).

    ``moved`` the lines given another task, by the task that receives them, in their order;
    ``changed`` the lines whose facet is written, each with what writes it; ``created`` the lines
    created, each by its task and what its facet sends (``FacetCreation.entry``), in their order;
    ``removed`` the lines deleted, none of them moved nor changed (US-3220), none by default.
    """

    moved: Mapping[UUID, tuple[UUID, ...]]
    changed: Mapping[UUID, Callable[[FacetWrite], None]]
    created: tuple[tuple[UUID, object], ...]
    removed: tuple[UUID, ...] = ()


def lines_of(
    session: Session, project_id: UUID, task_ids: Collection[UUID]
) -> dict[UUID, tuple[UUID, ...]]:
    """Give the lines each task named bears, in their order; none for a task without any."""
    found: dict[UUID, list[UUID]] = {task_id: [] for task_id in task_ids}
    if not task_ids:
        return {}
    rows = session.execute(
        select(Node.parent_id, Node.id)
        .where(Node.project_id == project_id, among(Node.parent_id, task_ids), Node.kind == LINE)
        .order_by(Node.rank)
    )
    for parent, node_id in rows:
        if parent is not None:
            found[parent].append(node_id)
    return {task_id: tuple(lines) for task_id, lines in found.items()}


def bearers_of(session: Session, project_id: UUID, node_ids: Collection[UUID]) -> dict[UUID, UUID]:
    """Give the task that bears each line named, by line; one absent is left out (US-1500)."""
    if not node_ids:
        return {}
    rows = session.execute(
        select(Node.id, Node.parent_id).where(
            Node.project_id == project_id, Node.id.in_(list(node_ids)), Node.kind == LINE
        )
    )
    return {node_id: parent for node_id, parent in rows if parent is not None}


def bearing_tasks(session: Session, project_id: UUID, structure_id: UUID) -> frozenset[UUID]:
    """Give the tasks of a structure that bear a line besides the provisions.

    A provision holds a task back from nothing, and does not send it to the entry of its remaining
    to commit (WF-PLA-0050). The judgement of ``setTaskProgress`` is the same, so that a card and
    the refusal agree (US-1590): a line is a provision by its category, as the estimate tells
    (``provision_lines``), never by the risk it came from (EP-08, "Ce qui reconnaît une ligne de
    provision"). The provisions read first — one by identified risk at most —, then the tasks, in
    one statement.
    """
    provisions = provision_lines(session, project_id, structure_id)
    parents = session.scalars(
        select(Node.parent_id)
        .where(
            Node.project_id == project_id,
            Node.structure_id == structure_id,
            Node.kind == LINE,
            Node.id.not_in(list(provisions)),
        )
        .distinct()
    )
    return frozenset(each for each in parents if each is not None)


def lineages_of(session: Session, project_id: UUID, node_ids: Collection[UUID]) -> dict[UUID, UUID]:
    """Give the lineage of each node named, by node; one absent is left out."""
    if not node_ids:
        return {}
    rows = session.execute(
        select(Node.id, Node.lineage_id).where(
            Node.project_id == project_id, Node.id.in_(list(node_ids))
        )
    )
    return dict(rows.all())


def node_versions(
    session: Session, project_id: UUID, node_ids: Collection[UUID]
) -> dict[UUID, int]:
    """Give the counter of each node named, as it is now, by node; one absent is left out.

    What an import sends to delete a line, read again before each deletion: a deletion moves the
    counters of the lines whose place it changes (US-1550).
    """
    if not node_ids:
        return {}
    rows = session.execute(
        select(Node.id, Node.lock_version).where(
            Node.project_id == project_id, Node.id.in_(list(node_ids))
        )
    )
    return dict(rows.all())


def nodes_of_lineages(
    session: Session, project_id: UUID, structure_id: UUID, lineage_ids: Collection[UUID]
) -> dict[UUID, tuple[UUID, int]]:
    """Give the node of a structure of each lineage named and its counter, by lineage.

    A lineage the structure does not hold is left out: what the loader of the witness reads of the
    own estimate of a risk before it changes or abandons a node of it, by its lineage (US-3150/L1).
    """
    if not lineage_ids:
        return {}
    rows = session.execute(
        select(Node.lineage_id, Node.id, Node.lock_version).where(
            Node.project_id == project_id,
            Node.structure_id == structure_id,
            Node.lineage_id.in_(list(lineage_ids)),
        )
    )
    return {lineage: (node_id, version) for lineage, node_id, version in rows.all()}


def structures_of(
    session: Session, project_id: UUID, node_ids: Collection[UUID]
) -> tuple[UUID, ...]:
    """Give the structures that hold nodes, in the order of their identifiers, which locks them."""
    if not node_ids:
        return ()
    return tuple(
        session.scalars(
            select(Node.structure_id)
            .where(Node.project_id == project_id, Node.id.in_(list(node_ids)))
            .distinct()
            .order_by(Node.structure_id)
        )
    )


def lines_of_revision(session: Session, project_id: UUID, revision_id: UUID) -> dict[UUID, UUID]:
    """Give the lines of a revision by their lineage: those of its main structure.

    What a reading by lineage asks — the budgeted amount of the reference, by the lineage of a
    line —: a differential and its base copy the main structure under its lineages (US-3050), and
    the main structure alone says what the revision holds of them.
    """
    rows = session.execute(
        select(Node.lineage_id, Node.id).where(*_line_criteria(project_id, revision_id, "main"))
    )
    return dict(rows.all())


def _line_criteria(
    project_id: UUID, revision_id: UUID, held: LinesHeld
) -> list[ColumnElement[bool]]:
    """Give the criteria of the lines of a revision that ``held`` says, written once.

    What ``lines_of_revision`` and ``line_lineages`` both filter ``Node`` by, and what ``_lines_of``
    starts from.
    """
    criteria = _lines_where(project_id, Node.revision_id == revision_id)
    if held == "main":
        criteria.append(holds_its_lineages(Node.structure_id, project_id, revision_id))
    elif held == "bases":
        criteria.append(~not_a_base(Node.structure_id, project_id, revision_id))
    return criteria


def _lines_where(project_id: UUID, of_revisions: ColumnElement[bool]) -> list[ColumnElement[bool]]:
    """Give the criteria of the lines of a project that ``of_revisions`` keeps, of one or more."""
    return [Node.project_id == project_id, of_revisions, Node.kind == LINE]


def line_lineages(project_id: UUID, revision_id: UUID, held: LinesHeld) -> Subquery:
    """Give lines of a revision, as a subquery of their ``node_id`` and their ``lineage_id``.

    ``held`` says which: ``main`` those of its main structure (``lines_of_revision`` in a
    statement), ``bases`` those of the bases of its differentials alone, which no operation serves,
    ``every`` all. What the estimate joins to write its lines in one statement, the lines never
    leaving the database: the copy of the lines, the budgeted amount of each taken from the line of
    its lineage in the reference (``main``) by its own lineage (``every``); the deletion of a
    subproject, the lines of the bases (``bases``). Listed in the process, the lines of a revision,
    the own estimates of the risks whole, cost these writes most of their time (US-3070/L6, #5522).
    """
    return (
        select(Node.id.label("node_id"), Node.lineage_id.label("lineage_id"))
        .where(*_line_criteria(project_id, revision_id, held))
        .subquery()
    )


def revision_lines(
    session: Session,
    project_id: UUID,
    revision_id: UUID,
    *,
    bases: bool,
    leaving: Collection[UUID] = (),
) -> dict[UUID, UUID]:
    """Give the lines of the structures of a revision, each with its lineage, by node.

    ``bases`` keeps the lines of the bases of its differentials: what prices every structure of a
    revision writes them too (US-3050). Without, what counts the lines a revision holds leaves them
    out, no operation serving a base. ``leaving`` names structures whose lines are left out, in the
    statement: the own estimates a change of the reference does not price, and their bases, each as
    large as the project (#5083).
    """
    criteria = _lines_of(project_id, revision_id, bases=bases)
    if leaving:
        criteria.append(Node.structure_id.not_in(list(leaving)))
    return dict(session.execute(select(Node.id, Node.lineage_id).where(*criteria)).all())


def structure_line_nodes(project_id: UUID, structure_ids: Collection[UUID]) -> Subquery:
    """Give the lines of structures named, as a subquery of their ``node_id`` and ``structure_id``.

    What the estimate joins to its lines to tell which of these structures bear a line it prices,
    in one statement, the nodes never leaving the database (#5083).
    """
    return (
        select(Node.id.label("node_id"), Node.structure_id.label("structure_id"))
        .where(
            Node.project_id == project_id,
            Node.structure_id.in_(list(structure_ids)),
            Node.kind == LINE,
        )
        .subquery()
    )


def _lines_of(project_id: UUID, revision_id: UUID, *, bases: bool) -> list[ColumnElement[bool]]:
    """Give the criteria that keep the lines of a revision of a project, those of bases or not.

    Without the bases, those of the differentials and of the own estimates of the risks stay:
    ``main`` of ``_line_criteria`` would leave them out.
    """
    criteria = _line_criteria(project_id, revision_id, "every")
    if not bases:
        criteria.append(not_a_base(Node.structure_id, project_id, revision_id))
    return criteria


def revision_line_nodes(project_id: UUID, revision_id: UUID) -> Subquery:
    """Give the lines of a revision but those of the bases of its differentials, as a subquery.

    Its column ``node_id``: what the estimate joins to its own lines to read what they employ, or
    when they were last written, in one statement, the nodes never leaving the database. The own
    estimates of the risks are whole in the current revision, each as large as the project: a list
    of their nodes sent back to the database cost every reading of a revision a third of a second
    on the witness (US-3070/L3b, #4912). Its lines are those ``revision_lines`` gives without the
    bases.
    """
    return (
        select(Node.id.label("node_id"))
        .where(*_lines_of(project_id, revision_id, bases=False))
        .subquery()
    )


def line_nodes_of_revisions(project_id: UUID, revision_ids: Collection[UUID]) -> Subquery:
    """Give the lines of revisions named, those of bases left out, as a subquery.

    Its columns ``node_id`` and ``revision_id``: ``revision_line_nodes`` of several revisions at
    once, which a question put to any of them joins to the lines of the estimate. Ordered by
    ``revision_id`` then ``node_id``, they may be read by the index of the revisions of the nodes,
    which alone gives that order; on a partition never analysed, the planner may sort them
    instead. A base holds nodes of its own revision: those of the whole
    project are left out.
    """
    return (
        select(Node.id.label("node_id"), Node.revision_id.label("revision_id"))
        .where(
            *_lines_where(project_id, among(Node.revision_id, revision_ids)),
            not_a_base(Node.structure_id, project_id),
        )
        .subquery()
    )


def outside_bases(
    session: Session, project_id: UUID, node_ids: Collection[UUID]
) -> frozenset[UUID]:
    """Give, of the nodes of a project named, those no base of a differential holds (US-3050).

    What a question of employment keeps of the lines it found: a base, which no operation serves,
    employs nothing.
    """
    if not node_ids:
        return frozenset()
    return frozenset(
        session.scalars(
            select(Node.id).where(
                Node.project_id == project_id,
                among(Node.id, node_ids),
                not_a_base(Node.structure_id, project_id),
            )
        )
    )


def line_outside_bases(
    project: SQLColumnExpression[UUID], node: SQLColumnExpression[UUID]
) -> ColumnElement[bool]:
    """Say of a line, by its project and its node, that no base of a differential holds its node.

    ``outside_bases`` as a condition of a statement, correlated on the line it filters: what a
    question of employment asks of every category at once, without reading the lines (US-3050,
    #4486).
    """
    return (
        exists()
        .where(
            Node.project_id == project,
            Node.id == node,
            in_no_base(Node.structure_id, project),
        )
        .correlate_except(Node)
    )


def lines_of_structure(session: Session, project_id: UUID, structure_id: UUID) -> tuple[UUID, ...]:
    """Give the estimate lines of a structure, whichever task bears them, in node order."""
    return tuple(
        session.scalars(
            select(Node.id)
            .where(
                Node.project_id == project_id,
                Node.structure_id == structure_id,
                Node.kind == LINE,
            )
            .order_by(Node.id)
        )
    )


def traced_lines(
    session: Session, project_id: UUID, structure_id: UUID, risk_id: UUID
) -> tuple[UUID, ...]:
    """Give the estimate lines of a structure that bear the trace of a risk, in node order.

    The lines its occurrence added (``origin_risk_id``, WF-RIS-0060); a line it only modified does
    not bear it.
    """
    return tuple(
        session.scalars(
            select(Node.id)
            .where(
                Node.project_id == project_id,
                Node.structure_id == structure_id,
                Node.kind == LINE,
                Node.origin_risk_id == risk_id,
            )
            .order_by(Node.id)
        )
    )


def lines_of_structures(
    session: Session, project_id: UUID, structure_ids: Collection[UUID]
) -> dict[UUID, tuple[UUID, ...]]:
    """Give the estimate lines of each structure named, in node order, in one statement."""
    held: dict[UUID, list[UUID]] = {each: [] for each in structure_ids}
    if not held:
        return {}
    rows = session.execute(
        select(Node.structure_id, Node.id)
        .where(
            Node.project_id == project_id,
            Node.structure_id.in_(list(held)),
            Node.kind == LINE,
        )
        .order_by(Node.id)
    )
    for structure_id, node_id in rows:
        held[structure_id].append(node_id)
    return {structure_id: tuple(nodes) for structure_id, nodes in held.items()}


def line_nodes_of(
    project_id: UUID, structure: SQLColumnExpression[UUID]
) -> ColumnElement[Sequence[UUID]]:
    """Give the lines of the structure of a row, as one array of nodes, correlated on that row.

    What the estimate compares its own lines to, to total them structure by structure in one
    statement (US-5860). The index of the structures must answer, whatever the statistics of the
    partition know, with no setting (``planned_with`` would add statements). The structure is
    therefore equalled and bounded on both sides, and each condition is needed in a state of the
    partition. Equalled alone, analysed with one structure, the planner expects every node to be of
    the one asked, and reads the partition in sequence. Either alone, never analysed, it reads the
    lines of the whole project by ``(project_id, id, kind)``. An array, not rows to join: joined to
    a small structure, a partition analysed with one structure gives every line of the project, and
    one never analysed its every node. One state is not held: the generic plan a connection keeps of
    a partition analysed tiny reads it in sequence, once by row of ``structure``, even once it has
    grown, until it is analysed again.
    """
    held = (
        select(Node.id)
        .where(
            Node.project_id == project_id,
            Node.structure_id == structure,
            Node.structure_id.between(structure, structure),
            Node.kind == LINE,
        )
        .correlate_except(Node)
        .scalar_subquery()
    )
    return func.array(held, type_=ARRAY(Uuid()))


def revisions_bearing(
    session: Session, project_id: UUID, revision_ids: Collection[UUID], kind: str
) -> frozenset[UUID]:
    """Give, of revisions of a project, those a structure of which holds a node of a kind (US-5400).

    A base is none of those structures (US-3050). One statement for them all, which probes each
    revision for one node and stops there: what it reads of a revision that bears the kind does not
    grow with its content, while one that does not is read whole, no index naming a kind. Each probe
    must be answered by the index of the revisions, whatever the statistics of the partition know,
    with no setting, so no statement besides (planned_with adds three for each setting). Two things
    hold it there. The revision is bounded on both sides rather than equalled: equalled, it is a
    constant, and a partition analysed with one revision is read by the key of
    ``(project_id, id, kind)``, the nodes of the whole project. And the kind is compared through an
    expression: left bare, a partition never analysed is read by that key too, every node of the
    kind. The order by revision then node changes none of the plans read; it only keeps that a
    sequential read would have to sort all it retains. The bases left out are those of the project,
    not those of each row's revision, which would correlate the exclusion and run it for every node.
    """
    asked = unnested("asked", {"revision_id": list(revision_ids)})
    probe = (
        select(true().label("held"))
        .where(
            Node.project_id == project_id,
            Node.revision_id.between(asked.c.revision_id, asked.c.revision_id),
            # No index answers an expression.
            Node.kind.concat("") == kind,
            not_a_base(Node.structure_id, project_id),
        )
        .order_by(Node.revision_id, Node.id)
        .limit(1)
        .lateral()
    )
    return frozenset(
        session.scalars(select(asked.c.revision_id).select_from(asked).join(probe, true()))
    )


def revisions_with_tasks(
    session: Session, project_id: UUID, revision_ids: Collection[UUID]
) -> frozenset[UUID]:
    """Give the revisions that bear a task: the planning's part of a designation (WF-CYC-0030)."""
    return revisions_bearing(session, project_id, revision_ids, TASK)


@dataclass(frozen=True, slots=True)
class NodeRow:
    """Where a node stands: its structure, and its row number in the whole of it (WF-PLA-0080)."""

    structure_id: UUID
    row_number: int


def node_revisions(
    session: Session, project_id: UUID, node_ids: Collection[UUID]
) -> dict[UUID, UUID]:
    """Give the revision of each node named, by node; one absent is left out."""
    if not node_ids:
        return {}
    rows = session.execute(
        select(Node.id, Node.revision_id).where(
            Node.project_id == project_id, among(Node.id, node_ids)
        )
    )
    return dict(rows.all())


def node_rows(
    session: Session, project_id: UUID, node_ids: Collection[UUID]
) -> dict[UUID, NodeRow]:
    """Give the structure and the row number of each node named; one absent is left out.

    Each structure that holds one is read whole, once: a row number counts every node above.
    """
    if not node_ids:
        return {}
    held = session.execute(
        select(Node.id, Node.structure_id).where(
            Node.project_id == project_id, Node.id.in_(list(node_ids))
        )
    ).all()
    found: dict[UUID, NodeRow] = {}
    for structure_id in sorted({structure for _, structure in held}):
        numbers = read_tree(session, project_id, structure_id).row_number
        found.update(
            {
                node_id: NodeRow(structure_id, numbers[node_id])
                for node_id, structure in held
                if structure == structure_id
            }
        )
    return found


def judge_bearer[N: NodeColumns, T: TaskColumns](tree: Tree[N, T], parent: UUID | None) -> UUID:
    """Refuse a bearer that is no task of the structure (422); give it."""
    if parent is None or parent not in tree.tasks:
        fault = FieldError("/parent_id", UNKNOWN_TASK)
        raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))
    return parent


def _judge_bearer(write: Write, parent: UUID | None) -> UUID:
    """Refuse a bearer that is no task of the structure (422), or completed on the main (409)."""
    bearer = judge_bearer(write.tree, parent)
    refuse_completed(write, (bearer,))
    return bearer


def _rank(tree: Tree, creation: NodeCreation, parent: UUID) -> int:
    """Give the rank of a line created among the lines of its task (#1183, #1187).

    After the last of them by default, and after a subtask of the same task; at their head after
    ``null``; after its sibling otherwise. Another node is refused (``NODE_NOT_SIBLING``).
    """
    siblings = tree.lines(parent)
    last = max((tree.nodes[each].rank for each in siblings), default=0) + 1
    if not creation.after_given:
        return last
    after = creation.after_node_id
    if after is None:
        return 1
    if after in siblings:
        return tree.nodes[after].rank + 1
    if after in tree.tasks and tree.nodes[after].parent_id == parent:
        return last
    raise UnprocessableError(
        VALIDATION_FAILED, fields=(FieldError("/after_node_id", NODE_NOT_SIBLING),)
    )


@dataclass(frozen=True, slots=True)
class LineJudged:
    """A node of another kind than the task to create, as judged on a tree: its place.

    ``parent_id`` the task that bears it, ``rank`` its rank among that task's lines, ``shifted`` the
    lines its rank moves down.
    """

    node_id: UUID
    kind: str
    parent_id: UUID
    rank: int
    shifted: tuple[UUID, ...]

    @property
    def touched(self) -> tuple[UUID, ...]:
        """Give the nodes its write touches: itself and the lines it moves down."""
        return (self.node_id, *self.shifted)


def judge_line_creation(tree: Tree, creation: NodeCreation, node_id: UUID) -> LineJudged:
    """Judge the place of a node of another kind to create on a tree: its bearer and its rank.

    Refused if its bearer is no task of the structure (``UNKNOWN_TASK``) or its place is no sibling
    (``NODE_NOT_SIBLING``); nothing is written. A paste calls it for the rows past the last node.
    """
    parent = judge_bearer(tree, creation.parent_id)
    rank = _rank(tree, creation, parent)
    shifted = tuple(each for each in tree.lines(parent) if tree.nodes[each].rank >= rank)
    return LineJudged(node_id, creation.kind, parent, rank, shifted)


def new_line_node(place: Place, act: Act, judged: LineJudged) -> Node:
    """Give the node of a line created, at its first version; nothing is written."""
    return Node(
        project_id=place.project_id,
        id=judged.node_id,
        revision_id=place.revision_id,
        structure_id=place.structure_id,
        lineage_id=judged.node_id,
        kind=judged.kind,
        parent_id=judged.parent_id,
        rank=judged.rank,
        origin_risk_id=None,
        lock_version=1,
        created_at=act.at,
        created_by=act.author,
        updated_at=act.at,
        updated_by=act.author,
    )


def write_line_node(write: Write, judged: LineJudged, facet: object) -> None:
    """Write a node ``judge_line_creation`` judged, then its facet by the hooks of its kind.

    The lines at its rank or after move down by one in one statement; the node is flushed before
    its facet is written. The facet refuses what it does not accept (422).
    """
    session, place, act = write.session, write.place, write.writer.act
    if judged.shifted:
        session.execute(
            update(Node)
            .where(Node.project_id == place.project_id, Node.id.in_(judged.shifted))
            .values(
                rank=Node.rank + 1,
                lock_version=Node.lock_version + 1,
                updated_at=act.at,
                updated_by=act.author,
            )
            .execution_options(synchronize_session=False)
        )
    session.add(new_line_node(place, act, judged))
    session.flush()
    bearer = bearing(
        session, place.project_id, write.tree, judged.parent_id, is_main=write.facts.is_main
    )
    made = FacetCreation(
        session, place.project_id, place.revision_id, judged.node_id, bearer, facet, act
    )
    facets()[judged.kind].create(made)


def create_line_node(
    session: Session, place: Place, creation: NodeCreation, writer: Writer
) -> NodesWritten:
    """Create a node of another kind than the task, and its facet by its hooks (``createNode``).

    Judged under the lock of the structure: its bearer (``UNKNOWN_TASK``, ``task_not_completed`` on
    the main structure), its place (``NODE_NOT_SIBLING``), then its facet, by the hooks of its kind,
    which refuse what they do not accept (422); nothing is created then. The structure is redated —
    a line of a role changes the calendar of its task (WF-PLA-0010) — and the lines of its task
    priced again. The lines it moves down are given with it, at the version that advanced theirs
    (US-3910).
    """
    node_id = new_id()
    with writing(session, place, writer, ("node_create", (node_id,))) as write:
        tree = write.tree
        refuse_completed(write, (judge_bearer(tree, creation.parent_id),))
        judged = judge_line_creation(tree, creation, node_id)
        write.before(judged.touched)
        # A line priced in a year its column does not keep is refused at the field that places it
        # under its task (``ConsumptionYearError``, US-4050); a field of the facet it carries
        # itself, as an amount, keeps its own.
        with refused_at(("/parent_id",)):
            write_line_node(write, judged, creation.facet)
        parent = judged.parent_id
        redated = write.redate((parent, tree.tasks[parent].label), None, (parent,))
        write.after(judged.touched)
        return redated.written(judged.touched)


def write_facet(
    session: Session, place: Place, change: FacetChange, writer: Writer
) -> NodesWritten:
    """Write the facet of a node of another kind, at the counter read (``updateEstimateLine``).

    Under the lock of the structure: refused if the structure holds no such node (404), at another
    version than the one read (412), under a completed task of the main structure (409
    ``task_not_completed``); then the facet writes what is sent (``change.apply``), refusing what
    it does not accept (422). The node is counted, the structure redated and the lines of its task
    priced again; or, when every field sent is inert for its kind (``FacetHooks.inert``), counted
    by the short path, the engine not replayed (``Write.count``, US-2250). The kinds for which what
    is sent is inert are known before the lock: for one at least, the structure is read as rows
    but the node written (``read_inert``, US-2250/L2); a node of another kind takes the whole path.
    """
    node_id = change.node_id
    inert = frozenset(
        kind
        for kind, hooks in facets().items()
        if {f"{kind}.{name}" for name in change.sent} <= set(hooks.inert)
    )
    written = (node_id,) if inert else ()
    with writing(session, place, writer, ("cell", (node_id,)), written) as write:
        held = write.inert
        if held is None:
            return _facet_written(write, write.tree, write.tree.nodes, change, inert)
        return _facet_written(write, held.tree, held.nodes, change, inert)


def _facet_written[N: NodeColumns, T: TaskColumns](
    write: Write,
    tree: Tree[N, T],
    nodes: Mapping[UUID, Node],
    change: FacetChange,
    inert: frozenset[str],
) -> NodesWritten:
    """Write the facet of a node on the tree its write holds, through its object in ``nodes``.

    ``inert`` the kinds for which what is sent is inert: a node of one of them is counted, another
    redated (``write_facet``).
    """
    session, place, act = write.session, write.place, write.writer.act
    node_id = change.node_id
    node = nodes.get(node_id)
    if node is None or node_id in tree.tasks or node.parent_id is None:
        raise NotFoundError(NOT_FOUND)
    if node.lock_version != change.lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": node.lock_version}
        )
    is_main = write.facts.is_main
    parent = judge_bearer(tree, node.parent_id)
    if is_main:
        refuse_completed_on(tree, (parent,))
    bearer = bearing(session, place.project_id, tree, parent, is_main=is_main)
    write.before((node_id,))
    with refused_at(change.redating):
        change.apply(FacetWrite(session, place.project_id, place.revision_id, node_id, bearer, act))
    stamp(node, act)
    redated = (
        write.count()
        if node.kind in inert
        else write.redate(
            (parent, tree.tasks[parent].label), None, (parent,), entered=change.redating
        )
    )
    write.after((node_id,))
    return redated.written((node_id,))


def write_lines(session: Session, place: Place, lines: LinesWrite, writer: Writer) -> NodesWritten:
    """Write the lines of an import, removed, moved, changed and created, in one write of the tree.

    Under the lock of the structure: a line it does not hold is not found (404), a task that is
    none refused (``UNKNOWN_TASK``), a line removed or moved from a completed task of the main
    structure, or written under one, refused (409 ``task_not_completed``), and a provision line of
    the main structure removed refused, as its deletion is (409 ``line_not_provision``, #4007).
    The lines removed go first, as their deletion takes a line (``delete_node``): their facets by
    the hooks of their kind, their nodes; a line bears no node, as the guard that refuses a task
    among them (``NOT_FOUND``) sees to, so no provision passes to another task, and no summary is
    left without subordinate. The lines moved go after those that stay
    under the task that receives them, in the order given, the lines created after them; the facet
    of each line changed, then created, writes what it sends under its task as the removals and
    the moves leave it. Nothing is judged across lines before the end — the hooks of the kind do
    not judge the lines moved (``FacetHooks.moved``) —: the caller has judged, under the lock of
    the structure, the structure the whole write leaves, which the engine replays once
    (WF-PLA-0010, US-3220). The counters are not read: the caller holds that lock since it read
    the structure. The entry of the history is named a paste, which writes several lines; an
    import keeps none (WF-IHM-0110).
    """
    hooks = facets()[LINE]
    created = [(new_id(), task_id, entry) for task_id, entry in lines.created]
    moving = [node for nodes in lines.moved.values() for node in nodes]
    removed = list(dict.fromkeys(lines.removed))
    if not {*moving, *lines.changed}.isdisjoint(removed):
        msg = "a line removed is neither moved nor changed"
        raise ValueError(msg)
    kept = tuple(dict.fromkeys((*moving, *lines.changed, *(node for node, _, _ in created))))
    named = (*removed, *kept)
    with writing(session, place, writer, ("paste", named)) as write:
        tree, act = write.tree, writer.act
        lined = [*removed, *moving, *lines.changed]
        if not all(each in tree.nodes and each not in tree.tasks for each in lined):
            raise NotFoundError(NOT_FOUND)
        former = {parent for each in lined if (parent := tree.nodes[each].parent_id) is not None}
        receiving = {*lines.moved, *(task_id for _, task_id, _ in created)}
        for task_id in receiving:
            _judge_bearer(write, task_id)
        refuse_completed(write, former)
        for each in removed:
            refuse_provision(write, each)
        gone = frozenset(removed)
        places = _places(tree, lines.moved, gone)
        ranks = {task_id: _last_rank(tree, task_id, places, gone) for task_id in receiving}
        write.before(named)
        if removed:
            deleted(session, place.project_id, tree, removed)
        put_in_place(write, places, places)
        for node_id, apply in lines.changed.items():
            parent = tree.nodes[node_id].parent_id
            if parent is None:
                raise NotFoundError(NOT_FOUND)
            bearer = bearing(session, place.project_id, tree, parent, is_main=write.facts.is_main)
            apply(FacetWrite(session, place.project_id, place.revision_id, node_id, bearer, act))
            if node_id not in places:
                stamp(tree.nodes[node_id], act)
        for node_id, task_id, entry in created:
            ranks[task_id] += 1
            _created(write, (node_id, task_id, ranks[task_id]), hooks, entry)
        redated = write.redate(None, None, (*former, *receiving))
        write.after(named)
        return redated.written(kept, former)


def _places(
    tree: Tree, moved: Mapping[UUID, tuple[UUID, ...]], removed: Collection[UUID]
) -> dict[UUID, tuple[UUID | None, int]]:
    """Give the parent and the rank of each line moved, after the lines that stay under its task.

    ``removed`` the lines the write deletes, which stay under no task.
    """
    leaving = {*removed, *(node for nodes in moved.values() for node in nodes)}
    places: dict[UUID, tuple[UUID | None, int]] = {}
    for task_id, nodes in moved.items():
        staying = [tree.nodes[each].rank for each in tree.lines(task_id) if each not in leaving]
        rank = max(staying, default=0)
        for node in nodes:
            rank += 1
            places[node] = (task_id, rank)
    return places


def _last_rank(
    tree: Tree,
    task_id: UUID,
    places: Mapping[UUID, tuple[UUID | None, int]],
    removed: Collection[UUID],
) -> int:
    """Give the last rank of the lines a task bears once the lines removed and moved have gone."""
    staying = (
        tree.nodes[each].rank
        for each in tree.lines(task_id)
        if each not in places and each not in removed
    )
    arrived = (rank for parent, rank in places.values() if parent == task_id)
    return max((*staying, *arrived), default=0)


def _created(write: Write, made: tuple[UUID, UUID, int], hooks: FacetHooks, entry: object) -> None:
    """Create a line under its task at its rank, and have the hooks of its kind write its facet."""
    session, place, tree, act = write.session, write.place, write.tree, write.writer.act
    node_id, task_id, rank = made
    session.add(
        Node(
            project_id=place.project_id,
            id=node_id,
            revision_id=place.revision_id,
            structure_id=place.structure_id,
            lineage_id=node_id,
            kind=LINE,
            parent_id=task_id,
            rank=rank,
            origin_risk_id=None,
            lock_version=1,
            created_at=act.at,
            created_by=act.author,
            updated_at=act.at,
            updated_by=act.author,
        )
    )
    session.flush()
    bearer = bearing(session, place.project_id, tree, task_id, is_main=write.facts.is_main)
    hooks.create(
        FacetCreation(session, place.project_id, place.revision_id, node_id, bearer, entry, act)
    )
