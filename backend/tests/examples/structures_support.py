# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The structures of the examples of the update, the merge and the occurrence, in memory (US-4730).

A structure holds what the base would: its nodes, its tasks and its lines. What happens to it is
asked of the functions of the core, in the order its writers call them: the plan of a merge
(``plan_of``), where its lines stand (``merged_lines``), what it writes of them (``lines_merged``,
then ``designated``, ``created_line`` and ``current_entry``), the tasks it changes and completes
(``carry_columns``, ``complete_kept``), and the price of the lines (``priced``). A node created and
a value put in its column are done here, and a re-estimate by ``Structure.reestimate``, not by that
of ``setLineRemaining``.

Left out of what the writers do: the remaining of the lines of the tasks completed brought to
nought (``_zeroed``), the budgeted amount of the provision lines (``_provision_budgeted``), the
versions and authors of the writes, the removal of the tasks of ``plan.removed`` and of the lines
no task bears any more, the reopening of the completed tasks by an occurrence (``reopening``), the
links, the moves and the ranks of the nodes, and the replay of the engine, of which only the
pricing of the lines is done.
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

from waterfall.core.estimate.costing import Basis, Figures, priced, product_of
from waterfall.core.estimate.interface import IndicatorLine, Placement
from waterfall.core.estimate.interface.merging import lines_merged
from waterfall.core.estimate.interface.rebasing import Line, carry_fields, found_lines
from waterfall.core.estimate.merged import created_line, current_entry, designated
from waterfall.core.estimate.reading import LineLabels, LineRow, budgeted_of
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import (
    BearingTask,
    IndicatorTask,
    WorkInstant,
    merged_lines,
    weekly_calendar,
)
from waterfall.core.planning.interface.merging import lines_in_order
from waterfall.core.planning.interface.rebasing import RebasedLines, RebasedTask
from waterfall.core.planning.merging import SHARED, MergePlan, plan_of
from waterfall.core.planning.merging_writing import carry_columns, complete_kept
from waterfall.core.planning.tables import Node, Task
from waterfall.core.planning.tree import NodeRow, TaskRow, Tree
from waterfall.core.revisions.interface import StructureMerging
from waterfall.platform.audit import Act

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from waterfall.core.estimate.merged import LineMerged
    from waterfall.core.planning.interface import MergedLines

type Json = dict[str, object]
DAY = date(2026, 3, 20)
ACT = Act(None, datetime(2026, 3, 20, 9, tzinfo=UTC))
START, FINISH = WorkInstant(date(2026, 3, 2)), WorkInstant(date(2026, 3, 6), Decimal(8))
WEEK = (Decimal(8),) * 5 + (Decimal(0),) * 2
RATE = Decimal("65.00")
# The functions replayed read no session: none is given.
NO_SESSION = cast("Session", None)
REVISION, CATEGORY, ROLE = uuid4(), uuid4(), uuid4()
BASIS = Basis(REVISION, 2026, Decimal("0.02"), has_reference=True, activity_id=None)


def price(line: EstimateLine) -> None:
    """Price a line on its task of a week, as the replay of the dates does."""
    figures = Figures(line.quantity, line.hours, line.unit_disbursement, CATEGORY, None)
    product = product_of(figures, RATE)
    assert product is not None
    bearer = BearingTask(
        uuid4(), REVISION, "Tâche", START, FINISH, WEEK, "not_started", is_main=True
    )
    amounts = priced(product, bearer, BASIS, None)
    line.base_amount, line.reestimated_amount = amounts.base, amounts.reestimated
    line.consumption_year = amounts.consumption_year


@dataclass(slots=True)
class Structure:
    """A structure in memory: its nodes, its tasks, its lines, and its provision lines."""

    nodes: dict[UUID, NodeRow] = field(default_factory=dict[UUID, NodeRow])
    tasks: dict[UUID, TaskRow] = field(default_factory=dict[UUID, TaskRow])
    lines: dict[UUID, EstimateLine] = field(default_factory=dict[UUID, EstimateLine])
    provisions: set[UUID] = field(default_factory=set[UUID])

    def _node(self, kind: str, parent: UUID | None, origin: UUID | None) -> UUID:
        node, rank = uuid4(), len(self.nodes) + 1
        self.nodes[node] = NodeRow(node, REVISION, uuid4(), kind, parent, rank, origin, 1)
        return node

    def task(
        self,
        label: str,
        *,
        days: str = "5",
        order_item: UUID | None = None,
        origin: UUID | None = None,
    ) -> UUID:
        """Add a task of the first level, not started; give its node."""
        node = self._node("task", None, origin)
        self.tasks[node] = TaskRow(
            label=label,
            description=None,
            scheduling_mode="automatic",
            duration_value=Decimal(days),
            duration_unit="d",
            start_date=START.day,
            start_hours=START.hours,
            finish_date=FINISH.day,
            finish_hours=FINISH.hours,
            progress="not_started",
            started_on=None,
            completed_on=None,
            external_id=None,
            order_item_id=order_item,
            work_package_id=None,
            total_float_days=None,
            is_critical=False,
        )
        return node

    def line(
        self,
        task: UUID,
        label: str,
        *,
        disbursement: str | None = None,
        hours: str | None = None,
        budgeted: str | None = None,
    ) -> EstimateLine:
        """Add a line of one unit under a task, of labour when it has hours, priced; give it."""
        node = self._node("estimate_line", task, self.nodes[task].origin_risk_id)
        line = EstimateLine(
            node_id=node,
            kind="estimate_line",
            label=label,
            cost_category_id=CATEGORY,
            resource_role_id=None if hours is None else ROLE,
            quantity=Decimal(1),
            hours=None if hours is None else Decimal(hours),
            unit_disbursement=None if disbursement is None else Decimal(disbursement),
            payment_delay_days=0,
            budgeted_amount=None if budgeted is None else Decimal(budgeted),
            lock_version=1,
        )
        price(line)
        self.lines[node] = line
        return line

    def provision(self, task: UUID, amount: Decimal) -> EstimateLine:
        """Add the provision line of a risk identified since the reference; give it."""
        line = self.line(task, "Provision", disbursement=str(amount), budgeted="0.00")
        self.provisions.add(line.node_id)
        return line

    def remove(self, node: UUID) -> None:
        """Take a node away, and the lines it bears."""
        for each in [key for key, held in self.nodes.items() if node in (key, held.parent_id)]:
            del self.nodes[each]
            self.tasks.pop(each, None)
            self.lines.pop(each, None)
            self.provisions.discard(each)

    def reestimate(self, line: EstimateLine, **figures: Decimal) -> None:
        """Re-estimate a line at these figures: priced again, and marked."""
        for name, value in figures.items():
            setattr(line, name, value)
        line.reestimated_at = ACT.at
        price(line)

    def copied(self) -> Structure:
        """Give the copy a differential opens on: the same lineages, neither attachment nor risk.

        A provision line stays out of it (#4008).
        """
        copy = Structure()
        named = {each: uuid4() for each in self.nodes if each not in self.provisions}
        for node, new in named.items():
            held = self.nodes[node]
            parent = None if held.parent_id is None else named[held.parent_id]
            copy.nodes[new] = held._replace(id=new, parent_id=parent)
            if node in self.tasks:
                task = self.tasks[node]
                copy.tasks[new] = task._replace(order_item_id=None, work_package_id=None)
            else:
                columns = {
                    each.key: getattr(self.lines[node], each.key)
                    for each in EstimateLine.__table__.columns
                }
                copy.lines[new] = EstimateLine(**{**columns, "node_id": new})
        return copy

    def of(self, line: EstimateLine) -> EstimateLine:
        """Give the line of this structure that bears the label of a line of another."""
        [found] = [each for each in self.lines.values() if each.label == line.label]
        return found

    def tree(self) -> Tree[NodeRow, TaskRow]:
        """Give the structure as a reading holds it."""
        return Tree(dict(self.nodes), dict(self.tasks), provisions=frozenset(self.provisions))

    def written(self) -> Tree:
        """Give the structure as a write holds it: its nodes and its tasks as objects."""
        return Tree(
            {key: Node(**each._asdict()) for key, each in self.nodes.items()},
            {key: Task(**each._asdict()) for key, each in self.tasks.items()},
            provisions=frozenset(self.provisions),
        )

    def take(self, tree: Tree) -> None:
        """Take the tasks as a write left them."""
        for key, task in tree.tasks.items():
            self.tasks[key] = TaskRow._make(getattr(task, name) for name in TaskRow._fields)

    def rows(self) -> dict[UUID, LineRow]:
        """Give the lines as a reading holds them, by node."""
        return {
            key: LineRow._make(getattr(each, name) for name in LineRow._fields)
            for key, each in self.lines.items()
        }

    def indicator_tasks(self) -> list[IndicatorTask]:
        """Give the tasks as the indicators read them."""
        return [
            IndicatorTask(
                node,
                self.nodes[node].lineage_id,
                task.label,
                None,
                is_summary=False,
                is_milestone=False,
                progress=task.progress,
                started_on=task.started_on,
                completed_on=task.completed_on,
                start=START,
                finish=FINISH,
                calendar_hours=WEEK,
                origin_risk_id=self.nodes[node].origin_risk_id,
            )
            for node, task in self.tasks.items()
        ]

    def indicator_lines(self) -> list[IndicatorLine]:
        """Give the lines as the indicators read them, the provisions among them."""
        found: list[IndicatorLine] = []
        for key, line in self.lines.items():
            task = self.nodes[key].parent_id
            assert task is not None
            found.append(
                IndicatorLine(
                    key,
                    task,
                    self.nodes[task].lineage_id,
                    self.nodes[task].origin_risk_id,
                    None,
                    budgeted_of(line),
                    line.reestimated_amount,
                    0,
                    Placement(weekly_calendar(WEEK), START, FINISH),
                    is_provision=key in self.provisions,
                )
            )
        return found


@dataclass(frozen=True, slots=True)
class Merge:
    """What a merge found: its plan, where the lines stand, those it writes, their differences."""

    plan: MergePlan
    where: MergedLines
    written: list[LineMerged]
    differences: list[Json]


def merge_found(main: Structure, other: Structure, risk_id: UUID | None = None) -> Merge:
    """Find what a merge writes, or the occurrence of a risk, as its report does; write nothing."""
    plan = plan_of(main.tree(), other.tree(), ([], []), START.day, risk_id)
    # The frame of a merge whose plan is built already: ``merged_lines`` reads it there.
    frame = StructureMerging(
        NO_SESSION, uuid4(), REVISION, uuid4(), uuid4(), ACT, applying=False, shared={SHARED: plan}
    )
    where = merged_lines(frame)
    written, differences = lines_merged(where, {**main.rows(), **other.rows()})
    return Merge(plan, where, written, differences)


def merge(main: Structure, other: Structure, risk_id: UUID | None = None) -> Merge:
    """Merge a differential into the main structure, or the own estimate of a risk that occurs."""
    found = merge_found(main, other, risk_id)
    plan, where = found.plan, found.where
    tree = main.written()
    carry_columns(plan, tree, ACT)
    complete_kept(plan, tree, ACT, DAY)
    main.take(tree)
    nodes = {main.nodes[each].lineage_id: each for each in main.tasks}
    # The nodes created bear the trace of the risk that occurs.
    for source in plan.sources.values():
        held = other.nodes[source]
        if held.lineage_id not in nodes:
            node = nodes[held.lineage_id] = uuid4()
            main.nodes[node] = held._replace(id=node, origin_risk_id=risk_id)
            main.tasks[node] = other.tasks[source]
    for line in found.written:
        source = other.lines[line.source]
        if line.held is None:
            node = uuid4()
            main.nodes[node] = other.nodes[line.source]._replace(
                id=node, parent_id=nodes[line.task], origin_risk_id=risk_id
            )
            main.lines[node] = created_line(source, node, ACT, occurrence=risk_id is not None)
        elif not line.fields - {"parent"}:
            continue
        elif risk_id is None:
            designated(main.lines[line.held], source, line, where.started)
        elif (entry := current_entry(main.lines[line.held], source, line)) is not None:
            figures = {name: getattr(entry, name) for name in entry.sent}
            main.reestimate(main.lines[line.held], **figures)
    for each in main.lines.values():
        price(each)
    return found


def update(base: Structure, own: Structure, main: Structure) -> list[Json]:
    """Update a differential from the main structure, every task staying; give its differences."""
    sides = (base, own, main)
    base_lines, own_lines, main_lines = (lines_in_order(each.tree()) for each in sides)
    tasks = {
        own.nodes[each].lineage_id: RebasedTask(each, task.label)
        for each, task in own.tasks.items()
    }
    where = RebasedLines(
        base_lines,
        own_lines,
        main_lines,
        tasks,
        {},
        next(iter(tasks)),
        {own.nodes[each].lineage_id: each for each in own.tasks},
        {main.nodes[each].lineage_id: each for each in main.tasks},
    )
    rows = {**base.rows(), **own.rows(), **main.rows()}
    lines = tuple(
        {
            each.lineage_id: Line(
                each.lineage_id, each.node_id, each.task_lineage_id, rows[each.node_id]
            )
            for each in side
        }
        for side in (base_lines, own_lines, main_lines)
    )
    found = found_lines(where, lines, dict.fromkeys(rows, LineLabels("Achats", None, None)))
    assert found.created == {}
    nodes = {each.lineage_id: each.node_id for each in own_lines}
    for lineage, (names, taken) in found.updates.items():
        row = own.lines[nodes[lineage]]
        carry_fields(row, main.lines[taken.node_id], names)
        price(row)
    return found.differences
