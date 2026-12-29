# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The copy of the nodes of a revision opened from a marked one: nodes, tasks, links, conflicts.

Registered after the copy of the structures (``register_copy``), whose copies it finds in
``RevisionCopy.identifiers``. Each table is copied by one ``INSERT … SELECT``, joined to the
identifiers and those of their copies (``unnested``): the rows never leave the database. Sent one by
one, a thousand tasks and five thousand lines cost the opening of a revision most of its ten
seconds (US-2240, #3102). Moved out of ``nodes`` by US-2240/L2. Each is sent under
``KEYS_WITHOUT_VALUES`` (``_write``), for the checks of its references to the nodes copied.
"""

from typing import TYPE_CHECKING

from sqlalchemy import Integer, Uuid, case, insert, literal, null, select

from waterfall.core.planning.interface.facets import facets
from waterfall.core.planning.tables import Node, Task, TaskLink, TaskLinkConflict
from waterfall.core.planning.tallying import provision_lines
from waterfall.core.projects.interface import work_breakdown_items
from waterfall.platform.database import (
    KEYS_WITHOUT_VALUES,
    Base,
    UtcDateTime,
    among,
    copied_columns,
    planned_with,
    unnested,
)
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from typing import Any
    from uuid import UUID

    from sqlalchemy import ColumnElement, TableValuedAlias
    from sqlalchemy.orm import Session
    from sqlalchemy.sql.dml import Insert

    from waterfall.core.revisions.interface import RevisionCopy

NODE = Base.metadata.tables[Node.__tablename__]
TASK = Base.metadata.tables[Task.__tablename__]
LINK = Base.metadata.tables[TaskLink.__tablename__]
CONFLICT = Base.metadata.tables[TaskLinkConflict.__tablename__]


def _stamp(copy: RevisionCopy) -> dict[str, ColumnElement[Any]]:
    """Give the stamp of the copies: the creation of the revision, its instant and its author."""
    at, author = literal(copy.at, UtcDateTime()), literal(copy.author, Uuid())
    return {"created_at": at, "created_by": author, "updated_at": at, "updated_by": author}


def _write(session: Session, statement: Insert) -> None:
    """Send the copy of a table, its references to the nodes copied checked by their key (#7517)."""
    with planned_with(session, KEYS_WITHOUT_VALUES):
        session.execute(statement)


def _copy_tasks(copy: RevisionCopy, node: TableValuedAlias, *, attached: bool) -> None:
    """Copy the facet task of the nodes copied, its attachment to an element deleted left null.

    A task copied unattached bears none: the work breakdown is the main structure's alone.
    """
    session = copy.session
    gone = [
        item.item_id
        for item in work_breakdown_items(session, copy.project_id).values()
        if item.deleted
    ]
    kept = (
        {
            "work_package_id": case(
                (among(TASK.c.work_package_id, gone), None), else_=TASK.c.work_package_id
            ),
            "order_item_id": case(
                (among(TASK.c.order_item_id, gone), None), else_=TASK.c.order_item_id
            ),
        }
        if attached
        else {"work_package_id": null(), "order_item_id": null()}
    )
    names, columns = copied_columns(
        TASK,
        {
            "node_id": node.c.copy,
            # Not the source's: the base gives a task that of its structure (migration 0081).
            "revision_id": null(),
            "structure_id": node.c.structure,
            **kept,
        },
    )
    rows = (
        select(*columns)
        .select_from(TASK)
        .join(node, node.c.source == TASK.c.node_id)
        .where(TASK.c.project_id == copy.project_id)
    )
    _write(session, insert(TASK).from_select(names, rows))


def copy_links(copy: RevisionCopy, nodes: dict[UUID, UUID], structures: dict[UUID, UUID]) -> None:
    """Copy the links of the structures copied, each under an identifier of its own.

    The copies of a link's structure and of its two tasks are found here, by the link: joined in
    the statement to the copies of every node of the revision — tens of thousands once the own
    estimates of the risks are born whole —, the copy took 0.2 to 39 seconds by the plan the server
    chose (EP-30, US-3070/L3). It joins the links alone.
    """
    session = copy.session
    found = session.execute(
        select(TaskLink.id, TaskLink.structure_id, TaskLink.predecessor_id, TaskLink.successor_id)
        .where(
            TaskLink.project_id == copy.project_id,
            TaskLink.revision_id == copy.source,
            among(TaskLink.structure_id, structures),
        )
        # In the order of the identifiers: the copies are drawn in this order (WF-QUA-0040-A).
        .order_by(TaskLink.id)
    ).all()
    # A link keeps its two tasks in its own structure (``_in_structure``), and every node of a
    # structure copied is copied above, but those left out, which no link names.
    kept = [
        (each, structure_id, predecessor_id, successor_id)
        for each, structure_id, predecessor_id, successor_id in found
        if predecessor_id in nodes and successor_id in nodes
    ]
    if not kept:
        return
    link_sources = [each for each, _, _, _ in kept]
    link_copies = [new_id() for _ in kept]
    link = unnested(
        "copied_link",
        {
            "source": link_sources,
            "copy": link_copies,
            "structure": [structures[structure_id] for _, structure_id, _, _ in kept],
            "predecessor": [nodes[predecessor_id] for _, _, predecessor_id, _ in kept],
            "successor": [nodes[successor_id] for _, _, _, successor_id in kept],
        },
    )
    names, columns = copied_columns(
        LINK,
        {
            "id": link.c.copy,
            "revision_id": literal(copy.target, Uuid()),
            "structure_id": link.c.structure,
            "predecessor_id": link.c.predecessor,
            "successor_id": link.c.successor,
        },
    )
    rows = (
        select(*columns)
        .select_from(LINK)
        .join(link, link.c.source == LINK.c.id)
        .where(LINK.c.project_id == copy.project_id)
    )
    _write(session, insert(LINK).from_select(names, rows))
    links = dict(zip(link_sources, link_copies, strict=True))
    _copy_conflicts(copy, links, nodes, structures)


def _copy_conflicts(
    copy: RevisionCopy,
    links: dict[UUID, UUID],
    nodes: dict[UUID, UUID],
    structures: dict[UUID, UUID],
) -> None:
    """Copy the tasks in manual mode the links copied in conflict cannot satisfy (#3984).

    With their links, as each link keeps ``in_conflict``: the replay of the copy that follows
    (``redate_copy``) writes them again, as any replay does. Found by the links copied, as the links
    are (``copy_links``), and their copies given: not joined to the copies of every node.
    """
    session = copy.session
    found = session.execute(
        select(
            TaskLinkConflict.link_id, TaskLinkConflict.node_id, TaskLinkConflict.structure_id
        ).where(
            TaskLinkConflict.project_id == copy.project_id,
            TaskLinkConflict.revision_id == copy.source,
            among(TaskLinkConflict.link_id, links),
        )
    ).all()
    kept = [
        (link_id, node_id, structure_id)
        for link_id, node_id, structure_id in found
        if node_id in nodes and structure_id in structures
    ]
    if not kept:
        return
    conflict = unnested(
        "copied_conflict",
        {
            "link": [link_id for link_id, _, _ in kept],
            "node": [node_id for _, node_id, _ in kept],
            "link_copy": [links[link_id] for link_id, _, _ in kept],
            "node_copy": [nodes[node_id] for _, node_id, _ in kept],
            "structure_copy": [structures[structure_id] for _, _, structure_id in kept],
        },
    )
    names, columns = copied_columns(
        CONFLICT,
        {
            "link_id": conflict.c.link_copy,
            "node_id": conflict.c.node_copy,
            "revision_id": literal(copy.target, Uuid()),
            "structure_id": conflict.c.structure_copy,
        },
    )
    rows = (
        select(*columns)
        .select_from(CONFLICT)
        .join(
            conflict,
            (conflict.c.link == CONFLICT.c.link_id) & (conflict.c.node == CONFLICT.c.node_id),
        )
        .where(CONFLICT.c.project_id == copy.project_id)
    )
    _write(session, insert(CONFLICT).from_select(names, rows))


def _copy(copy: RevisionCopy, *, attached: bool, left_out: frozenset[UUID] = frozenset()) -> None:
    """Copy the nodes of the source, their facet task and their links (WF-DAT-0010).

    The nodes of each structure copied, under identifiers of their own — those the witness imposes
    (``RevisionCopy.imposed``, US-2650/L1), else drawn — and their lineage, at their
    place, at their first version, their dates as computed, their attachment to the work breakdown
    but to an element marked deleted, which the revision opened does not take up (WF-PLA-0170); the
    facets the later modules register after them (``register_facet``). The inscriptions follow the
    lineage, and stay. The nodes ``left_out`` are not copied: leaves, no node names them.
    """
    session, ids = copy.session, copy.identifiers
    sources = session.execute(
        select(Node.id, Node.structure_id, Node.lineage_id, Node.parent_id)
        .where(Node.project_id == copy.project_id, Node.revision_id == copy.source)
        # In the order of the identifiers, not of the pages: the copies are drawn in this order, and
        # two openings of one revision give the same identifiers (WF-QUA-0040-A).
        .order_by(Node.id)
    ).all()
    nodes = {
        each: copy.imposed.node(ids[structure_id], lineage_id) or new_id()
        for each, structure_id, lineage_id, _ in sources
        if structure_id in ids and each not in left_out
    }
    if not nodes:
        return
    copied = [
        (each, structure_id, parent_id)
        for each, structure_id, _, parent_id in sources
        if each in nodes
    ]
    structures = {structure_id: ids[structure_id] for _, structure_id, _ in copied}
    ids.update(nodes)
    # The copies of the parent and of the structure beside that of the node: joined apart, two more
    # tables of the size of the copy, which a plan that does not know their length may cross.
    node = unnested(
        "copied_node",
        {
            "source": [each for each, _, _ in copied],
            "copy": [nodes[each] for each, _, _ in copied],
            "structure": [structures[structure_id] for _, structure_id, _ in copied],
            "parent": [
                None if parent_id is None else nodes.get(parent_id) for _, _, parent_id in copied
            ],
        },
    )
    names, columns = copied_columns(
        NODE,
        {
            "id": node.c.copy,
            "revision_id": literal(copy.target, Uuid()),
            "structure_id": node.c.structure,
            "parent_id": node.c.parent,
            "lock_version": literal(1, Integer()),
            **_stamp(copy),
        },
    )
    # One statement: the reference of a node to its parent is checked once it ends, whatever the
    # order the rows are written in.
    rows = (
        select(*columns)
        .select_from(NODE)
        .join(node, node.c.source == NODE.c.id)
        .where(NODE.c.project_id == copy.project_id)
    )
    _write(session, insert(NODE).from_select(names, rows))
    _copy_tasks(copy, node, attached=attached)
    copy_links(copy, nodes, structures)
    for hooks in facets().values():
        hooks.copy(copy)


def copy_nodes(copy: RevisionCopy) -> None:
    """Copy the nodes of a revision opened from a marked one, attachments kept (WF-DAT-0010)."""
    _copy(copy, attached=True)


def copy_structure_nodes(copy: RevisionCopy) -> None:
    """Copy the nodes of a structure into another of the same revision, a differential's.

    As the copy of a revision does, the source being the revision itself (``source`` and ``target``
    are one): the nodes keep their lineage, and the facets their figures as they are — a line its
    budgeted amount, not the reference's again. The tasks copied bear no attachment to the work
    breakdown, which the main structure alone carries (WF-PLA-0170), and the lines of provision are
    left out: a risk alone writes them, on the main structure, and a differential that held one
    would present it, stale, to its merge (#4008). The recomposition of an own estimate pruned
    copies so the main structure of a marked revision into the current one (US-3070/L5), its lines
    then taking their figures as the opening of a revision does (``within_revision`` false).
    """
    provisions = frozenset(
        each
        for structure_id in list(copy.identifiers)
        for each in provision_lines(copy.session, copy.project_id, structure_id)
    )
    _copy(copy, attached=False, left_out=provisions)
