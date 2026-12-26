# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The vocabulary the plans of the projects of the demonstration set are written in.

A plan is a list of ``Item``: a labour task, a milestone, a summary. What a task hands over is its
``produces``; what it takes in is what its predecessors produce, which the description of the task
says (``describe``). The schedule kept here counts working days only, to place the reviews and the
milestones: the dates of the loaded project are those of the engine.
"""

from dataclasses import dataclass, field, replace

# A month of work, in working days: the length of a task.
MONTH = 20
WEEK = 5


@dataclass(frozen=True, slots=True)
class Line:
    """A line of the estimate: a role and its hours, or a category and its disbursement."""

    key: str
    label: str
    role: str | None = None
    hours: int = 0
    category: str | None = None
    amount: int = 0
    quantity: int = 1
    delay: int = 0
    subproject: str | None = None
    # The task that commits a disbursement, the order of a purchase.
    engaged_by: str | None = None


@dataclass(frozen=True, slots=True)
class Item:
    """A task of a plan: a leaf of one line or more, a milestone, or a summary."""

    key: str
    label: str
    parent: str | None = None
    scope: str = ""
    produces: tuple[str, ...] = ()
    after: tuple[tuple[str, int], ...] = ()
    days: int = MONTH
    milestone: bool = False
    summary: bool = False
    lines: tuple[Line, ...] = ()
    order_item: str | None = None
    package: str | None = None
    note: str = ""
    timeline: bool = False


def links(text: str) -> tuple[tuple[str, int], ...]:
    """Read ``a b+10``: predecessors by their keys, each with its lag in working days."""
    found: list[tuple[str, int]] = []
    for each in text.split():
        key, _, lag = each.partition("+")
        found.append((key, int(lag) if lag else 0))
    return tuple(found)


@dataclass(slots=True)
class Plan:
    """The tasks of a project by key, in the order they were added."""

    items: dict[str, Item] = field(default_factory=dict[str, Item])

    def copy(self) -> Plan:
        """Give a plan apart."""
        return Plan(dict(self.items))

    def add(self, item: Item) -> Item:
        """Add a task; its key is new, its parent is there already."""
        if item.key in self.items:
            message = f"the task {item.key} is there already"
            raise ValueError(message)
        if item.parent is not None and item.parent not in self.items:
            message = f"the task {item.key} has no parent {item.parent}"
            raise ValueError(message)
        self.items[item.key] = item
        return item

    def change(self, key: str, **values: object) -> Item:
        """Replace what is named of a task."""
        self.items[key] = replace(self.items[key], **values)
        return self.items[key]

    def remove(self, key: str) -> None:
        """Remove a task and the links that name it."""
        del self.items[key]
        for name, item in self.items.items():
            kept = tuple(each for each in item.after if each[0] != key)
            if kept != item.after:
                self.items[name] = replace(item, after=kept)

    def inputs(self, key: str) -> tuple[str, ...]:
        """Give what the predecessors of a task, and of its summaries, hand over."""
        found: dict[str, None] = {}
        current: str | None = key
        while current is not None:
            item = self.items[current]
            for name, _ in item.after:
                found.update(dict.fromkeys(self._produced(name)))
            current = item.parent
        return tuple(found)

    def _produced(self, key: str) -> tuple[str, ...]:
        item = self.items[key]
        if not item.summary:
            return item.produces
        found: dict[str, None] = dict.fromkeys(item.produces)
        for child, each in self.items.items():
            if each.parent == key:
                found.update(dict.fromkeys(self._produced(child)))
        return tuple(found)

    def describe(self, key: str) -> str | None:
        """Give the description of a task: its scope, what it takes in, what it hands over."""
        item = self.items[key]
        if item.summary or item.milestone:
            return item.note or item.scope or None
        inputs = " ; ".join(self.inputs(key)) or "contrat"
        outputs = " ; ".join(item.produces)
        return f"Périmètre : {item.scope}.\nEntrées : {inputs}.\nSorties : {outputs}."

    def schedule(self) -> dict[str, tuple[int, int]]:
        """Give the first day and the day after the last of each task, in working days."""
        found: dict[str, tuple[int, int]] = {}
        children: dict[str, list[str]] = {}
        for key, item in self.items.items():
            if item.parent is not None:
                children.setdefault(item.parent, []).append(key)

        def floor(key: str) -> int:
            item = self.items[key]
            ends = [dated(name)[1] + lag for name, lag in item.after]
            if item.parent is not None:
                ends.append(floor(item.parent))
            return max(ends, default=0)

        def dated(key: str) -> tuple[int, int]:
            if key not in found:
                held = children.get(key)
                if held:
                    spans = [dated(each) for each in held]
                    found[key] = (min(s for s, _ in spans), max(f for _, f in spans))
                else:
                    item = self.items[key]
                    start = floor(key)
                    found[key] = (start, start + (0 if item.milestone else item.days))
            return found[key]

        for key in self.items:
            dated(key)
        return found
