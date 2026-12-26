# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What follows from the dates the engine gives: states, remaining to commit, actual costs. Pure.

At the day of a review, a task whose computed finish is past is completed, one whose computed start
is past is started; the state a task reached is kept, whatever the dates become. The remaining of a
line of a started task is its planned figures less the share of the working days of its task gone
by; that of a completed task is nought. The actual cost of a line is what was consumed of its
estimated amount and not booked yet, at the factor of the review and a dispersion of its own,
drawn from the seed; a factor changed by a later review changes nothing of what is booked. A cost
bears the date it is committed on: that of the order for a disbursement, the weeks worked for
labour.
"""

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from hashlib import sha256
from typing import TYPE_CHECKING

from waterfall.demo.project_model import COMPLETED, NOT_STARTED, STARTED

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import date
    from uuid import UUID

    from waterfall.demo.project_model import LineState, TaskState

NOUGHT, ONE = Decimal(0), Decimal(1)
CENT = Decimal("0.01")
# The least share of its figures a started task keeps to commit.
LEAST_LEFT = Decimal("0.05")
# The dispersion of the actual cost of a line about its estimate, in hundredths.
LOWEST, HIGHEST = 92, 108
SATURDAY = 5


def working_days(start: date, finish: date) -> int:
    """Count the days of the week worked from one day to another, both included."""
    days = (start + timedelta(days=each) for each in range((finish - start).days + 1))
    return sum(1 for each in days if each.weekday() < SATURDAY)


def done_share(start: date, finish: date, day: date) -> Decimal:
    """Give the share of a task gone by at the end of a day: nought before it, one from its end."""
    if day < start:
        return NOUGHT
    if day >= finish:
        return ONE
    total = working_days(start, finish)
    return Decimal(working_days(start, day)) / Decimal(total) if total else ONE


def lay_state(task: TaskState, start: date, finish: date, day: date) -> bool:
    """Lay the state a task has reached at a day; tell whether it changed."""
    if task.progress == COMPLETED:
        return False
    if finish <= day:
        task.started_on = finish if task.spec.milestone else task.started_on or start
        task.progress, task.completed_on = COMPLETED, finish
        return True
    if task.progress == NOT_STARTED and start <= day and not task.spec.milestone:
        task.progress, task.started_on = STARTED, start
        return True
    return False


def left_of(task: TaskState, line: LineState, finish: date, day: date) -> None:
    """Set the figures of a line to what is left of it to commit at a day."""
    if task.progress == COMPLETED:
        line.figures = line.planned.nought()
    elif task.progress == STARTED and task.started_on is not None:
        share = ONE - done_share(task.started_on, finish, day)
        line.figures = line.planned.scaled(max(share, LEAST_LEFT).quantize(CENT))
    else:
        line.figures = line.planned


def dispersion(seed: int, lineage_id: UUID) -> Decimal:
    """Draw the dispersion of the actual cost of a line, from the seed alone."""
    digest = sha256(f"{seed}/{lineage_id}".encode()).digest()
    return Decimal(LOWEST + int.from_bytes(digest[:8]) % (HIGHEST - LOWEST + 1)) / Decimal(100)


def weekly(first: date, last: date, amount: Decimal) -> list[tuple[date, Decimal]]:
    """Spread an amount over the days worked from a day to another: a piece a week of a month.

    Each piece bears the last day worked of its week, or of the part of its week in its month, and
    its share of the amount by its days; the last one takes what the rounding leaves. A span without
    a day worked gives one piece, on its last day.
    """
    days = [first + timedelta(days=each) for each in range((last - first).days + 1)]
    worked = [each for each in days if each.weekday() < SATURDAY]
    if not worked:
        return [(last, amount)]
    weeks: dict[tuple[int, int, int], list[date]] = {}
    for each in worked:
        weeks.setdefault((each.year, each.month, each.isocalendar().week), []).append(each)
    pieces: list[tuple[date, Decimal]] = []
    left = amount
    for rank, held in enumerate(weeks.values(), start=1):
        share = left if rank == len(weeks) else (amount * len(held) / len(worked)).quantize(CENT)
        pieces.append((held[-1], share))
        left -= share
    return pieces


@dataclass(slots=True)
class Spending:
    """The estimated amount of each line at its planned figures, and what was booked of it."""

    seed: int
    estimated: dict[UUID, Decimal] = field(default_factory=dict["UUID", Decimal])
    booked: dict[UUID, Decimal] = field(default_factory=dict["UUID", Decimal])

    def due(self, shares: Mapping[UUID, Decimal], factor: Decimal) -> dict[UUID, Decimal]:
        """Give what is spent and not booked yet of each line, its share gone by; and book it.

        What is booked is held at the estimate, so that the factor and the dispersion bear on what a
        review books alone.
        """
        found: dict[UUID, Decimal] = {}
        for lineage_id, share in shares.items():
            amount = self.estimated.get(lineage_id, NOUGHT)
            consumed = amount * share
            delta = consumed - self.booked.get(lineage_id, NOUGHT)
            spent = (delta * factor * dispersion(self.seed, lineage_id)).quantize(CENT)
            if spent > NOUGHT:
                found[lineage_id] = spent
                self.booked[lineage_id] = consumed
        return found
