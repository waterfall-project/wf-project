# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The writes of each column a grid accepts on the witness, shared by the tests of the short path.

The structure read whole before a write (``Read``, ``read_of``), a write for each column a grid
accepts, ``COLUMNS``, and the columns that are inert (``INERT``, EP-26, US-2250), which the tests
of ``test_inert_writes.py``, ``test_inert_reading.py`` and ``test_inert_statements.py`` enter.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from test_witness_projects import PRJ_001, REVISION_102
from test_witness_tasks import structure_of

from measure.writing import entered_leaf
from waterfall.core.estimate.interface import (
    LineEntry,
    LineRemaining,
    LineView,
    set_line_remaining,
    update_line,
)
from waterfall.core.estimate.interface.facet import LINE_INERT
from waterfall.core.planning.entries import INERT_TASK_FIELDS
from waterfall.core.planning.interface import (
    Duration,
    InstantSent,
    NodeFilters,
    Place,
    PredecessorSent,
    PredecessorsEntry,
    ProgressEntry,
    TaskEntry,
    TrackingChange,
    Writer,
    list_nodes,
    set_node_tracking,
    set_predecessors,
    set_task_progress,
    update_task_facet,
)
from waterfall.core.projects.interface import work_breakdown_items

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import NodeList, NodesWritten, NodeView
    from waterfall.platform.database import Database

LINE = "estimate_line"
INERT = INERT_TASK_FIELDS | set(LINE_INERT)


@dataclass(frozen=True, slots=True)
class Read:
    """The structure as it stands before a write: its place, its nodes read whole."""

    place: Place
    listed: NodeList

    @property
    def nodes(self) -> tuple[NodeView, ...]:
        return self.listed.items

    def first(self, keep: Callable[[NodeView], bool]) -> NodeView:
        """Give the first node in the order of the plan that ``keep`` retains."""
        return next(each for each in self.nodes if keep(each))

    def line(
        self, field: str, keep: Callable[[LineView], bool] = lambda _: True
    ) -> tuple[NodeView, LineView]:
        """Give the first line whose grid accepts ``field`` and whose facet ``keep`` retains."""
        node = self.first(
            lambda each: each.kind == LINE and field in each.editable_fields and keep(view_of(each))
        )
        return node, view_of(node)

    def leaf(self) -> NodeView:
        """Give the leaf the measure enters a cell in: scheduled in days, followed by many."""
        return entered_leaf(tuple(each for each in self.nodes if each.task is not None))


type Writing = Callable[[Session, Read, Writer], NodesWritten]


def view_of(node: NodeView) -> LineView:
    """Give the facet of a line as the estimate reads it."""
    assert node.facet is not None
    view = node.facet.view
    assert isinstance(view, LineView)
    return view


def _task(
    session: Session, read: Read, node: NodeView, writer: Writer, **sent: Any
) -> NodesWritten:
    entry = TaskEntry(**sent, sent=frozenset(sent), lock_version=node.lock_version)
    return update_task_facet(session, read.place, node.node_id, entry, writer)


def line_entered(
    session: Session, read: Read, node: NodeView, writer: Writer, **sent: Any
) -> NodesWritten:
    entry = LineEntry(**sent, sent=frozenset(sent), lock_version=node.lock_version)
    return update_line(session, read.place, node.node_id, entry, writer)


def label(session: Session, read: Read, writer: Writer) -> NodesWritten:
    leaf = read.leaf()
    assert leaf.task is not None
    return _task(session, read, leaf, writer, label=f"{leaf.task.label} x")


def description(session: Session, read: Read, writer: Writer) -> NodesWritten:
    return _task(session, read, read.leaf(), writer, description="noted")


def _package(read: Read) -> NodeView:
    """Give the task that bears a work package: on the witness, a summary."""
    return read.first(lambda each: each.task is not None and each.task.work_package_id is not None)


def order_item_chosen(session: Session, read: Read) -> Writing:
    """Choose an order item and the leaf to give it to, and give the write that attaches it.

    An order item of the work package a summary bears, given to a leaf under that summary.
    """
    package = _package(read)
    assert package.task is not None
    items = work_breakdown_items(session, read.place.project_id).values()
    item = min(
        each.item_id
        for each in items
        if each.work_package_id == package.task.work_package_id and not each.deleted
    )
    parents = {each.node_id: each.parent_id for each in read.nodes}

    def under(node_id: UUID) -> bool:
        above = parents[node_id]
        while above is not None and above != package.node_id:
            above = parents[above]
        return above == package.node_id

    leaf = read.first(
        lambda each: (
            each.task is not None
            and not each.task.is_summary
            and "task.order_item_id" in each.editable_fields
            and under(each.node_id)
        )
    )

    def entered(session: Session, read: Read, writer: Writer) -> NodesWritten:
        return _task(session, read, leaf, writer, order_item_id=item)

    return entered


def order_item(session: Session, read: Read, writer: Writer) -> NodesWritten:
    return order_item_chosen(session, read)(session, read, writer)


def work_package(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The work package taken from the summary that bears it.
    return _task(session, read, _package(read), writer, work_package_id=None)


def summary_package(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The one work package of the witness posed on another summary, once ``work_package`` took it
    # from the one that bears it.
    bearer = _package(read)
    assert bearer.task is not None
    summary = read.first(
        lambda each: (
            each.task is not None
            and each.task.is_summary
            and each.node_id != bearer.node_id
            and "task.work_package_id" in each.editable_fields
        )
    )
    package = bearer.task.work_package_id
    return _task(session, read, summary, writer, work_package_id=package)


def tracking(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The inscriptions of a task withdrawn.
    node = read.first(lambda each: each.task is not None and bool(each.task.tracking))
    change = TrackingChange((), node.lock_version)
    return set_node_tracking(session, read.place, node.node_id, change, writer)


def scheduling_mode(session: Session, read: Read, writer: Writer) -> NodesWritten:
    return _task(session, read, read.leaf(), writer, scheduling_mode="manual")


def duration(session: Session, read: Read, writer: Writer) -> NodesWritten:
    leaf = read.leaf()
    assert leaf.task is not None
    longer = Duration(leaf.task.duration_value + 3, "d")
    return _task(session, read, leaf, writer, duration=longer)


def start(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The dates of a task are entered in manual mode: the leaf is made manual by the same write.
    leaf = read.leaf()
    assert leaf.task is not None
    day = InstantSent(leaf.task.start.day)
    return _task(session, read, leaf, writer, scheduling_mode="manual", start=day)


def finish(session: Session, read: Read, writer: Writer) -> NodesWritten:
    leaf = read.leaf()
    assert leaf.task is not None
    day = InstantSent(leaf.task.finish.day)
    return _task(session, read, leaf, writer, scheduling_mode="manual", finish=day)


def progress(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A leaf not started, no milestone, started on its first day.
    leaf = read.first(
        lambda each: (
            each.task is not None
            and each.task.progress == "not_started"
            and not each.task.is_milestone
            and "task.progress" in each.editable_fields
        )
    )
    assert leaf.task is not None
    entry = ProgressEntry("started", leaf.lock_version, leaf.task.start.day)
    return set_task_progress(session, read.place, leaf.node_id, entry, writer)


def predecessors(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The predecessors of a task sent again as they are.
    node = read.first(lambda each: each.task is not None and bool(each.predecessors))
    sent = tuple(
        PredecessorSent(each.predecessor_id, each.link_type, each.lag_value, each.lag_unit)
        for each in node.predecessors
    )
    entry = PredecessorsEntry(sent, node.lock_version)
    return set_predecessors(session, read.place, node.node_id, entry, writer)


def line_label(session: Session, read: Read, writer: Writer) -> NodesWritten:
    node, _ = read.line(f"{LINE}.label")
    return line_entered(session, read, node, writer, label="entered")


def payment_delay(session: Session, read: Read, writer: Writer) -> NodesWritten:
    node, view = read.line(f"{LINE}.payment_delay_days")
    # A line that accepts a payment delay carries one: a provision line alone has none (#4274).
    held = view.payment_delay_days
    assert held is not None
    later = held + 30
    return line_entered(session, read, node, writer, payment_delay_days=later)


def subproject(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A line taken from its subproject.
    node, _ = read.line(f"{LINE}.subproject_id", lambda view: view.subproject_id is not None)
    return line_entered(session, read, node, writer, subproject_id=None)


def quantity(session: Session, read: Read, writer: Writer) -> NodesWritten:
    node, view = read.line(f"{LINE}.quantity")
    return line_entered(session, read, node, writer, quantity=view.quantity + 1)


def hours(session: Session, read: Read, writer: Writer) -> NodesWritten:
    node, view = read.line(f"{LINE}.hours")
    assert view.hours is not None
    return line_entered(session, read, node, writer, hours=view.hours + 1)


def disbursement(session: Session, read: Read, writer: Writer) -> NodesWritten:
    node, view = read.line(f"{LINE}.unit_disbursement")
    assert view.unit_disbursement is not None
    more = view.unit_disbursement + 1
    return line_entered(session, read, node, writer, unit_disbursement=more)


def category(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The category of a line sent again as it is: a category is priced, inert or not.
    node, view = read.line(f"{LINE}.cost_category_id")
    return line_entered(session, read, node, writer, cost_category_id=view.cost_category_id)


def role(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # The role of a line sent again as it is: a role names a calendar, inert or not.
    node, view = read.line(f"{LINE}.resource_role_id")
    return line_entered(session, read, node, writer, resource_role_id=view.resource_role_id)


def remaining(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A re-estimate (``setLineRemaining``), which no grid names a field of: never inert.
    node, view = read.line(f"{LINE}.quantity")
    figures = LineEntry(
        quantity=view.quantity + 1,
        sent=frozenset({"quantity"}),
        lock_version=node.lock_version,
    )
    entry = LineRemaining(figures, "entered", None)
    return set_line_remaining(session, read.place, node.node_id, entry, writer)


# Each column a grid accepts, with a write of it on the witness; ``True`` for one whose write moves
# a date or an amount there, which shows why it is not inert, ``None`` for one sent as it is.
COLUMNS: dict[str, tuple[Writing, bool | None]] = {
    "task.label": (label, False),
    "task.description": (description, False),
    "task.order_item_id": (order_item, False),
    "task.work_package_id": (work_package, False),
    "task.tracking": (tracking, False),
    "task.scheduling_mode": (scheduling_mode, None),
    "task.duration": (duration, True),
    "task.start": (start, None),
    "task.finish": (finish, None),
    "task.progress": (progress, None),
    "task.predecessors": (predecessors, None),
    f"{LINE}.label": (line_label, False),
    f"{LINE}.payment_delay_days": (payment_delay, False),
    f"{LINE}.subproject_id": (subproject, False),
    f"{LINE}.quantity": (quantity, True),
    f"{LINE}.hours": (hours, True),
    f"{LINE}.unit_disbursement": (disbursement, True),
    f"{LINE}.cost_category_id": (category, None),
    f"{LINE}.resource_role_id": (role, None),
}


def read_of(witness: Database) -> Read:
    """Read the main structure of the current revision of PRJ-001 whole."""
    with witness.transaction() as session:
        place = Place(PRJ_001, REVISION_102, structure_of(session, REVISION_102))
        return Read(place, list_nodes(session, place, NodeFilters()))


def both(session: Session, read: Read, writer: Writer) -> NodesWritten:
    # A label sent with a quantity: one field that is not inert is enough for the whole path.
    node, view = read.line(f"{LINE}.quantity")
    more = view.quantity + Decimal(1)
    return line_entered(session, read, node, writer, label="entered", quantity=more)
