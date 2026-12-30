# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the short path of a write reads of the structure it leaves, private to the module (US-5770).

A write that can move no date nor change an amount (``Write.count``, US-2250) gives back the views
any write gives (``Reading``), of the nodes it wrote and of their ancestors alone. It asks the
database only what it does not hold already under the lock of its structure.
"""

from typing import TYPE_CHECKING

from waterfall.core.planning.tree import NodeColumns, TaskColumns
from waterfall.core.planning.views import Reading

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence
    from datetime import datetime
    from decimal import Decimal
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.calendars import Applicable
    from waterfall.core.planning.tree import Conflict, LinkColumns, Tree
    from waterfall.core.planning.writing import Place
    from waterfall.core.projects.interface import WorkBreakdownItem


class CountedReading[N: NodeColumns, T: TaskColumns](Reading[N, T]):
    """What the short path of a write derives of the structure it leaves (``Write.count``, US-5770).

    The same views as any write gives, of the nodes written and of their ancestors alone, and
    nothing read again of what the write holds under the lock of its structure. The links in
    conflict are those it read there: it writes no link, moves no date, and whatever writes a
    conflict holds that lock. The work breakdown is the one the judgement of an attachment read
    under that lock, if it read it: every element a task bears then was committed before the lock
    was taken, or is one the judgement shares. The inscriptions and the element of the work
    breakdown are read of the tasks it gives, which are those whose calendar it is handed. The
    budgeted amounts the physical progress weighs are summed from the figures of the lines, read
    for the totals, and from the provisions the tree tells, as ``Tally.earnable`` counts them.
    """

    def __init__(
        self,
        session: Session,
        structure: tuple[Place, datetime, bool],
        read: tuple[Tree[N, T], Sequence[LinkColumns], frozenset[Conflict]],
        calendars: dict[UUID, Applicable],
        items: Mapping[UUID, WorkBreakdownItem] | None = None,
    ) -> None:
        """Derive the states and the sums of the tasks, on the conflicts the write read."""
        tree, links, conflicts = read
        self._held_conflicts = conflicts
        self._held_items = items
        super().__init__(session, structure, tree, links, calendars)

    def _told(self) -> Collection[UUID]:
        """Give the tasks it gives back: those whose calendar the write read."""
        return self.calendars

    def _work_breakdown(self) -> Mapping[UUID, WorkBreakdownItem]:
        """Give the work breakdown the write read, or read it if it judged no attachment."""
        if self._held_items is None:
            return super()._work_breakdown()
        return self._held_items

    def _stored_conflicts(self) -> frozenset[Conflict]:
        """Give the links in conflict the write read under the lock of its structure."""
        return self._held_conflicts

    def earnable(self) -> Mapping[UUID, Decimal]:
        """Sum the budgeted amounts of the lines each task bears, the provisions left out."""
        found: dict[UUID, Decimal] = {}
        for task_id in self.tree.tasks:
            own = self.tree.own_lines(task_id)
            if own:
                found[task_id] = self.totals(own).budgeted
        return found
