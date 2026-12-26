# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tasks and the lines of a project of the set, as its events leave them: without a base.

The operations of an event change this model; the writing then reconciles a structure of the
revision in progress with it (``project_writing``). A task keeps here its state — not started,
started, completed, with its days —, and a line both what it is estimated at (``planned``) and what
is left of it to commit (``figures``), which the reviews reduce.
"""

from copy import deepcopy
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from waterfall.witness.filling import Duration, Lag

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from datetime import date

    from waterfall.core.planning.interface import DurationUnit, LagUnit
    from waterfall.demo.project_format import Change, LineSpec, TaskSpec

NOT_STARTED, STARTED, COMPLETED = "not_started", "started", "completed"
_NAMESPACE = uuid5(NAMESPACE_URL, "https://waterfall.example/demo/project")
_UNITS = ("emin", "emo", "min", "mo", "eh", "ed", "ew", "percent", "h", "d", "w")


def identifier(project: str, kind: str, *parts: object) -> UUID:
    """Give the identifier of what a project of the set names: the same on every platform."""
    return uuid5(_NAMESPACE, "/".join((project, kind, *(str(part) for part in parts))))


class UnknownKeyError(ValueError):
    """An operation names a task, a line or a risk the project does not hold."""

    def __init__(self, what: str, key: str) -> None:
        """Name what is unknown."""
        super().__init__(f"there is no {what} {key}")


def _quantified(text: str) -> tuple[Decimal, str]:
    for unit in _UNITS:
        if text.endswith(unit):
            return Decimal(text.removesuffix(unit)), unit
    message = f"{text} has no unit"
    raise ValueError(message)


def duration_of(text: str) -> Duration:
    """Read a duration such as ``20d`` or ``3w``."""
    value, unit = _quantified(text)
    return Duration(value=value, unit=cast("DurationUnit", unit))


def lag_of(text: str) -> Lag:
    """Read a lag such as ``-5d`` or ``8w``."""
    value, unit = _quantified(text)
    return Lag(value=value, unit=cast("LagUnit", unit))


@dataclass(frozen=True, slots=True)
class Figures:
    """The figures of a line: its quantity, its hours for a role, else its unit disbursement."""

    quantity: Decimal
    hours: Decimal | None
    unit_disbursement: Decimal | None

    def scaled(self, share: Decimal) -> Figures:
        """Give what is left of the figures once a share of the work is left to do."""
        if self.hours is not None:
            return replace(self, hours=(self.hours * share).quantize(Decimal("0.1")))
        disbursement = self.unit_disbursement or Decimal(0)
        return replace(self, unit_disbursement=(disbursement * share).quantize(Decimal("0.01")))

    def nought(self) -> Figures:
        """Give the figures of a line with nothing left to commit."""
        if self.hours is not None:
            return replace(self, hours=Decimal(0))
        return replace(self, quantity=Decimal(0))


@dataclass(slots=True)
class LineState:
    """A line of a task: its description, what it is estimated at, what is left of it."""

    spec: LineSpec
    planned: Figures
    figures: Figures

    @classmethod
    def of(cls, spec: LineSpec) -> LineState:
        """Give a line as it is added."""
        figures = Figures(spec.quantity, spec.hours, spec.unit_disbursement)
        return cls(spec, figures, figures)


@dataclass(slots=True)
class TaskState:
    """A task as it stands: its description, its lines by key, its state."""

    spec: TaskSpec
    lines: dict[str, LineState] = field(default_factory=dict[str, LineState])
    progress: str = NOT_STARTED
    started_on: date | None = None
    completed_on: date | None = None

    @classmethod
    def of(cls, spec: TaskSpec) -> TaskState:
        """Give a task as it is added."""
        return cls(spec, {each.key: LineState.of(each) for each in spec.lines})


@dataclass(slots=True)
class Model:
    """The tasks of a project by their key, a parent before its children, in the order added."""

    tasks: dict[str, TaskState] = field(default_factory=dict[str, TaskState])

    def copy(self) -> Model:
        """Give a model apart, which an amendment changes without changing this one."""
        return deepcopy(self)

    def task(self, key: str) -> TaskState:
        """Give a task by its key."""
        found = self.tasks.get(key)
        if found is None:
            what = "task"
            raise UnknownKeyError(what, key)
        return found

    def summaries(self) -> frozenset[str]:
        """Name the tasks that have subordinates."""
        return frozenset(
            each.spec.parent for each in self.tasks.values() if each.spec.parent is not None
        )

    def leaves(self) -> Iterator[TaskState]:
        """Give the tasks without subordinates, in their order."""
        summaries = self.summaries()
        return (each for key, each in self.tasks.items() if key not in summaries)

    def positions(self) -> dict[str, int]:
        """Give the rank of each task among its siblings, from one: the order they were added."""
        counts: dict[str | None, int] = {}
        found: dict[str, int] = {}
        for key, each in self.tasks.items():
            counts[each.spec.parent] = counts.get(each.spec.parent, 0) + 1
            found[key] = counts[each.spec.parent]
        return found

    def add(self, spec: TaskSpec) -> None:
        """Add a task, after its siblings; its parent is there already."""
        if spec.key in self.tasks:
            message = f"the task {spec.key} is there already"
            raise ValueError(message)
        if spec.parent is not None:
            self.task(spec.parent)
        self.tasks[spec.key] = TaskState.of(spec)

    def remove(self, key: str) -> None:
        """Remove a task, with its subordinates, and the links that named one of them."""
        self.task(key)
        gone = {key}
        for each, state in self.tasks.items():
            if state.spec.parent in gone:
                gone.add(each)
        for each in gone:
            del self.tasks[each]
        for state in self.tasks.values():
            kept = tuple(link for link in state.spec.links if link.after not in gone)
            if len(kept) != len(state.spec.links):
                state.spec = state.spec.model_copy(update={"links": kept})

    def apply(self, changes: Iterable[Change]) -> None:
        """Apply the operations of an event, in their order."""
        for change in changes:
            if change.op == "add":
                self.add(change.task)
            elif change.op == "remove":
                self.remove(change.task)
            elif change.op == "set":
                task = self.task(change.task)
                changed = change.model_dump(exclude={"op", "task"}, exclude_none=True)
                if change.links is not None:
                    changed["links"] = change.links
                task.spec = task.spec.model_copy(update=changed)
            elif change.op == "lines":
                task = self.task(change.task)
                task.lines = {each.key: LineState.of(each) for each in change.lines}
            else:
                line = self.task(change.task).lines.get(change.line)
                if line is None:
                    what = "line"
                    raise UnknownKeyError(what, f"{change.task}/{change.line}")
                named = change.model_dump(
                    include={"hours", "quantity", "unit_disbursement"}, exclude_none=True
                )
                line.planned = replace(line.planned, **named)
                line.figures = line.planned
