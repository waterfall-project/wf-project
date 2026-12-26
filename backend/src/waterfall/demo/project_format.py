# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A project of the demonstration set as its file describes it (``projects/<key>.json``).

A file holds, in the envelope of the other files of the set (``value``), a project — its
attributes, its contributors, its subprojects, its work breakdown, its timelines — and its story:
events in the order of their instants, each dated relatively to the month the set is anchored at
(``When``), so that the last review of a project in progress falls on the current month. The
tasks and the lines are described once, then changed by the operations of each event: an offer, a
review, an amendment, a draft. The computed is not described: the dates are those the engine gives,
and from them the states of the tasks, what is left to commit and the actual costs follow
(``project_tracking``).

The models are strict: a key they do not name stops the loading, nothing written.
"""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from waterfall.witness.filling import Strict

# The day a month is anchored at is the first Monday of it: the day of a monthly review.
FIRST_MONDAY = "first_monday"
MONTHS = 12


class Anchor(Strict):
    """The month the relative dates of the set are counted from."""

    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=MONTHS)

    @classmethod
    def parse(cls, text: str) -> Anchor:
        """Read ``YYYY-MM``; anything else raises ``ValueError``."""
        year, _, month = text.partition("-")
        if len(year) != len("YYYY") or not year.isdecimal() or not month.isdecimal():
            message = f"{text} is no month, YYYY-MM"
            raise ValueError(message)
        return cls(year=int(year), month=int(month))

    @classmethod
    def of(cls, today: date) -> Anchor:
        """Give the month of the last first Monday a day has seen: the last review due."""
        if first_monday(today.year, today.month) <= today:
            return cls(year=today.year, month=today.month)
        before = today.replace(day=1) - timedelta(days=1)
        return cls(year=before.year, month=before.month)

    def shifted(self, months: int) -> tuple[int, int]:
        """Give the year and the month so many months after the anchor, before it if negative."""
        count = self.year * MONTHS + self.month - 1 + months
        return count // MONTHS, count % MONTHS + 1


def first_monday(year: int, month: int) -> date:
    """Give the first Monday of a month."""
    first = date(year, month, 1)
    return first + timedelta(days=(7 - first.weekday()) % 7)


class When(Strict):
    """A day relative to the anchor: so many months from it, on a day of the month."""

    month: int
    day: Annotated[int, Field(ge=1, le=28)] | Literal["first_monday"] = FIRST_MONDAY
    hour: int = Field(default=9, ge=0, le=23)

    def on(self, anchor: Anchor) -> date:
        """Give the day for an anchor."""
        year, month = anchor.shifted(self.month)
        return (
            first_monday(year, month) if self.day == FIRST_MONDAY else date(year, month, self.day)
        )

    def at(self, anchor: Anchor) -> datetime:
        """Give the instant for an anchor, in universal time."""
        return datetime.combine(self.on(anchor), time(self.hour), tzinfo=UTC)


class LinkSpec(Strict):
    """A link to a predecessor, by its key."""

    after: str
    type: Literal["FS", "SS", "FF", "SF"] = "FS"
    lag: str = "0d"


class InscriptionSpec(Strict):
    """An inscription of a task on the timeline of the project, or as a milestone of a kind."""

    kind: Literal["timeline", "milestone_tracking"]
    timeline: str | None = None


class LineSpec(Strict):
    """A line of the estimate on a task: a role and hours, or a category and a disbursement."""

    key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    category: str | None = None
    role: str | None = None
    quantity: Decimal = Decimal(1)
    hours: Decimal | None = None
    unit_disbursement: Decimal | None = None
    payment_delay_days: int = Field(default=0, ge=0)
    subproject: str | None = None
    # The task that commits a disbursement, the order of a purchase: the cost is booked once it is
    # completed, at its date, and nothing of the line is left to commit from then on. Without one,
    # the task of the line commits it, a milestone of a supplier.
    engaged_by: str | None = None

    @model_validator(mode="after")
    def _figures(self) -> Self:
        labour = self.role is not None
        if labour == (self.category is not None):
            message = f"the line {self.key} names a role or a category, one of them alone"
            raise ValueError(message)
        if labour != (self.hours is not None) or labour == (self.unit_disbursement is not None):
            message = f"the line {self.key} has hours for a role, a disbursement for a category"
            raise ValueError(message)
        if labour and self.engaged_by is not None:
            message = f"the line {self.key} of a role is committed by the work of its task alone"
            raise ValueError(message)
        return self


class TaskSpec(Strict):
    """A task: its place, its planning, its lines; ``produces`` is what its work hands over."""

    key: str = Field(min_length=1)
    parent: str | None = None
    label: str = Field(min_length=1)
    description: str | None = None
    milestone: bool = False
    mode: Literal["automatic", "manual"] = "automatic"
    duration: str = "0d"
    start: When | None = None
    finish: When | None = None
    links: tuple[LinkSpec, ...] = ()
    work_package: str | None = None
    order_item: str | None = None
    inscriptions: tuple[InscriptionSpec, ...] = ()
    produces: tuple[str, ...] = ()
    lines: tuple[LineSpec, ...] = ()

    @model_validator(mode="after")
    def _attached_once(self) -> Self:
        # A task is attached to a work package or to an order item of one, never to both.
        if self.work_package is not None and self.order_item is not None:
            message = f"the task {self.key} names a work package and an order item"
            raise ValueError(message)
        return self


class AddTask(Strict):
    """A task added, after its siblings."""

    op: Literal["add"]
    task: TaskSpec


class RemoveTask(Strict):
    """A task removed, with what it holds, and the links that named it."""

    op: Literal["remove"]
    task: str


class SetTask(Strict):
    """A task changed: what is named is replaced, the rest is kept."""

    op: Literal["set"]
    task: str
    label: str | None = None
    description: str | None = None
    duration: str | None = None
    links: tuple[LinkSpec, ...] | None = None


class SetLines(Strict):
    """The lines of a task replaced."""

    op: Literal["lines"]
    task: str
    lines: tuple[LineSpec, ...]


class Estimate(Strict):
    """A line reestimated: its planned figures from now on, and why.

    Once the project is in progress, this is the remaining to commit of the review.
    """

    op: Literal["estimate"]
    task: str
    line: str
    hours: Decimal | None = None
    quantity: Decimal | None = None
    unit_disbursement: Decimal | None = None
    reason: str = Field(min_length=1)


type Change = Annotated[
    AddTask | RemoveTask | SetTask | SetLines | Estimate, Field(discriminator="op")
]


class Declare(Strict):
    """A risk declared, with its own estimate: the tasks and lines it would add."""

    op: Literal["declare"]
    key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    description: str
    mitigation: str
    probability: Decimal = Field(ge=0, le=1)
    provision_task: str
    subproject: str | None = None
    tasks: tuple[TaskSpec, ...] = Field(min_length=1)


class Review(Strict):
    """A risk reviewed: its probability, and whether it is still possible."""

    op: Literal["review"]
    key: str
    probability: Decimal = Field(ge=0, le=1)
    state: Literal["identified", "dismissed"] = "identified"


class Occur(Strict):
    """A risk that happens: its own estimate merged into the project."""

    op: Literal["occur"]
    key: str


type RiskChange = Annotated[Declare | Review | Occur, Field(discriminator="op")]


class Offer(Strict):
    """A round of the offer: a revision opened, changed, marked."""

    type: Literal["offer"]
    at: When
    changes: tuple[Change, ...] = ()
    risks: tuple[RiskChange, ...] = ()
    name: str = Field(min_length=1)
    description: str


class Order(Strict):
    """The order received: the last marked offer the reference, the project in progress."""

    type: Literal["order"]
    at: When


class Monthly(Strict):
    """A monthly review: the states, the remaining, the actual costs, the risks, then the mark.

    ``cost_factor`` what was spent against what was estimated for the work done so far.
    """

    type: Literal["review"]
    at: When
    changes: tuple[Change, ...] = ()
    risks: tuple[RiskChange, ...] = ()
    cost_factor: Decimal = Field(default=Decimal(1), gt=0)
    name: str = Field(min_length=1)
    description: str


class Amendment(Strict):
    """An amendment: a differential opened, filled, merged; the reference moves."""

    type: Literal["amendment"]
    at: When
    label: str = Field(min_length=1)
    changes: tuple[Change, ...]
    name: str = Field(min_length=1)
    description: str


class Draft(Strict):
    """A revision opened and left open."""

    type: Literal["draft"]
    at: When
    changes: tuple[Change, ...] = ()
    risks: tuple[RiskChange, ...] = ()


class Exit(Strict):
    """The project leaves its cycle."""

    type: Literal["exit"]
    at: When
    state: Literal["completed", "lost", "abandoned"]
    reason: str


type Event = Annotated[
    Offer | Order | Monthly | Amendment | Draft | Exit, Field(discriminator="type")
]


class Deliverable(Strict):
    """An order item of a work package, and the deliverables it hands over."""

    key: str
    label: str
    deliverables: tuple[str, ...] = ()


class WorkPackage(Strict):
    """A work package of the breakdown."""

    key: str
    label: str
    order_items: tuple[Deliverable, ...] = Field(min_length=1)


class Timeline(Strict):
    """A timeline of the project."""

    key: str
    label: str


class Subproject(Strict):
    """A subproject: its code is that of the project, a slash, its key."""

    key: str = Field(min_length=1)
    label: str


class Contributor(Strict):
    """An account of the set that contributes to the project, by its address."""

    email: str
    kind: Literal["project_manager", "contributor"]


class Identity(Strict):
    """The attributes of the project.

    ``code_at`` when the code is entered: at its creation, or with the order.
    """

    label: str
    client: str
    description: str
    activity: str
    code: str
    code_at: Literal["creation", "order"]
    inflation_rate: Decimal = Field(ge=0, le=1)
    win_probability: Decimal = Field(ge=0, le=1)


class ProjectFile(Strict):
    """A project of the demonstration set.

    ``seed`` draws the dispersion of the actual costs; ``planning_start`` the day the planning of
    its structures starts on, that of the order.
    """

    key: str = Field(min_length=1, pattern=r"^[a-z0-9-]+$")
    seed: int
    project: Identity
    created: When
    planning_start: When
    contributors: tuple[Contributor, ...] = Field(min_length=1)
    subprojects: tuple[Subproject, ...] = ()
    work_packages: tuple[WorkPackage, ...] = ()
    timelines: tuple[Timeline, ...] = ()
    events: tuple[Event, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        # Judged on one anchor: the order of relative instants is the same on every anchor.
        anchor = Anchor(year=2001, month=1)
        instants = [self.created.at(anchor), *(each.at.at(anchor) for each in self.events)]
        if any(later <= earlier for earlier, later in pairwise(instants)):
            message = f"the events of {self.key} are not in the order of their instants"
            raise ValueError(message)
        if not any(each.kind == "project_manager" for each in self.contributors):
            message = f"{self.key} names no project manager"
            raise ValueError(message)
        return self
