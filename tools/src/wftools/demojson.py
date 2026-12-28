# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A plan written as the operations of a project file (``waterfall.demo.project_format``)."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from wftools import demoreference

if TYPE_CHECKING:
    from wftools.demoplan import Line, Plan

_CATEGORY_OF_ROLE = {code: category for code, _label, _node, category, *_ in demoreference.ROLES}
_DEFENCE_RATES = {
    code: rates[2] for code, _label, _nature, _account, rates in demoreference.CATEGORIES if rates
}


@dataclass(frozen=True, slots=True)
class Writer:
    """Write the tasks and lines of plans, priced at the rates of one year."""

    year: int

    def rate(self, role: str) -> float:
        """Give the hourly rate of a role of the activity Defence, the year of the estimate."""
        return float(demoreference.rate(_DEFENCE_RATES[_CATEGORY_OF_ROLE[role]], self.year))

    def budget(self, plan: Plan) -> float:
        """Sum what the lines of a plan estimate."""
        return sum(
            line.hours * self.rate(line.role) if line.role else line.amount * line.quantity
            for item in plan.items.values()
            for line in item.lines
        )

    def line(self, line: Line) -> dict[str, object]:
        """Write a line: a role and its hours, or a category and its disbursement."""
        found: dict[str, object] = {"key": line.key, "label": line.label}
        if line.role is not None:
            found |= {"role": line.role, "hours": str(line.hours)}
        else:
            found |= {
                "category": line.category,
                "unit_disbursement": str(line.amount),
                "quantity": str(line.quantity),
                "payment_delay_days": line.delay,
            }
            if line.engaged_by is not None:
                found["engaged_by"] = line.engaged_by
        if line.subproject is not None:
            found["subproject"] = line.subproject
        return found

    def task(self, plan: Plan, key: str) -> dict[str, object]:
        """Write a task with all it holds."""
        item = plan.items[key]
        found: dict[str, object] = {"key": key, "label": item.label}
        if item.parent is not None:
            found["parent"] = item.parent
        description = plan.describe(key)
        if description is not None:
            found["description"] = description
        if item.milestone:
            found["milestone"] = True
        elif not item.summary:
            found["duration"] = f"{item.days}d"
        if item.after:
            found["links"] = _links(item.after)
        if item.order_item is not None:
            found["order_item"] = item.order_item
        if item.package is not None:
            found["work_package"] = item.package
        if item.timeline:
            found["inscriptions"] = [
                {"kind": "timeline", "timeline": "jalons"},
                {"kind": "milestone_tracking"},
            ]
        if item.produces:
            found["produces"] = list(item.produces)
        if item.lines:
            found["lines"] = [self.line(each) for each in item.lines]
        return found

    def add(self, plan: Plan, key: str) -> dict[str, object]:
        """Write the operation that adds a task."""
        return {"op": "add", "task": self.task(plan, key)}

    def changes(self, before: Plan, after: Plan) -> list[dict[str, object]]:
        """Write the operations that bring a plan to another: removed, added, then changed."""
        found: list[dict[str, object]] = [
            {"op": "remove", "task": key} for key in before.items if key not in after.items
        ]
        found += [self.add(after, key) for key in after.items if key not in before.items]
        for key, item in after.items.items():
            held = before.items.get(key)
            if held is None:
                continue
            change: dict[str, object] = {}
            if item.label != held.label:
                change["label"] = item.label
            described = after.describe(key)
            if described is not None and described != before.describe(key):
                change["description"] = described
            if item.days != held.days and not item.summary:
                change["duration"] = f"{item.days}d"
            if item.after != held.after:
                change["links"] = _links(item.after)
            if change:
                found.append({"op": "set", "task": key, **change})
            if item.lines != held.lines:
                lines = [self.line(each) for each in item.lines]
                found.append({"op": "lines", "task": key, "lines": lines})
        return found


def _links(after: tuple[tuple[str, int], ...]) -> list[dict[str, str]]:
    return [{"after": key, "lag": f"{lag}d"} for key, lag in after]
