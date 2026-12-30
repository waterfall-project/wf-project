# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The calendars a task is placed on, read from the resource settings, private to the module.

The calendar applicable to a task gives each day the fewest hours the calendars of the roles of its
labour lines grant; a task without any is on the default calendar (WF-PLA-0010). The planning reads
the calendars by the interface of the resource settings, and the calendars of the roles by the
facets a later module registers (``register_facet``, EP-07): ``calendar_of`` composes them.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.planning.scheduling import Calendar, applicable_calendar
from waterfall.core.resource_settings.interface import (
    CalendarFilters,
    CalendarSort,
    CalendarWindow,
    list_calendars,
    read_calendar,
    read_default_calendar,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.resource_settings.interface import WeeklyHours


@dataclass(frozen=True, slots=True)
class Applicable:
    """The calendar applicable to a task: its identifier — none for an intersection — and hours."""

    calendar_id: UUID | None
    calendar: Calendar


def week_of(hours: WeeklyHours) -> Calendar:
    """Give the hours of a calendar of the reference as the engine reads them, Monday first."""
    return Calendar(
        (
            hours.monday,
            hours.tuesday,
            hours.wednesday,
            hours.thursday,
            hours.friday,
            hours.saturday,
            hours.sunday,
        )
    )


def default_calendar(session: Session) -> Applicable:
    """Read the default calendar: the first in the order of ``is_default``, for it is single."""
    return named_default_calendar(session)[0]


def named_default_calendar(session: Session) -> tuple[Applicable, str]:
    """Read the default calendar and its label, as the report of an import names it (US-2000)."""
    page = list_calendars(
        session, CalendarFilters(), CalendarSort("is_default"), CalendarWindow(1, 0)
    )
    view = page.calendars[0]
    return Applicable(view.calendar_id, week_of(view.weekly_hours)), view.label


def lone_default_calendar(session: Session) -> Applicable:
    """Read the default calendar in one statement, for the short path of a write (US-5770).

    What ``default_calendar`` gives, without the count of the calendars nor whether an active role
    works to it, which the list reads with it.
    """
    view = read_default_calendar(session)
    return Applicable(view.calendar_id, week_of(view.weekly_hours))


def applicable_of(session: Session, named: Collection[UUID], default: Applicable) -> Applicable:
    """Give the calendar applicable to a task whose roles name these calendars (WF-PLA-0010).

    None named, the default; one, its own; several, their intersection, which has no identifier.
    """
    return applicable_among(named, default, weeks_of(session, named))


def weeks_of(session: Session, calendar_ids: Collection[UUID]) -> dict[UUID, Calendar]:
    """Read the hours of each calendar named, each once, however many tasks name it."""
    return {
        each: week_of(read_calendar(session, each).weekly_hours)
        for each in sorted(set(calendar_ids))
    }


def applicable_among(
    named: Collection[UUID], default: Applicable, weeks: Mapping[UUID, Calendar]
) -> Applicable:
    """Give the calendar applicable to a task, the hours of the calendars it names read already."""
    if not named:
        return default
    only = next(iter(named)) if len(set(named)) == 1 else None
    return Applicable(
        only, applicable_calendar([weeks[each] for each in sorted(named)], default.calendar)
    )


def applicable_calendars(
    session: Session, named: Mapping[UUID, Collection[UUID]], default: Applicable | None = None
) -> dict[UUID, Applicable]:
    """Give the calendar applicable to each task, from the calendars its facets name (``named``).

    The default, unless its caller gives it, and the hours of the calendars named read once;
    computed once for each set.
    """
    default = default or default_calendar(session)
    weeks = weeks_of(session, [each for held in named.values() for each in held])
    computed: dict[frozenset[UUID], Applicable] = {}
    found: dict[UUID, Applicable] = {}
    for task_id, calendars in named.items():
        held = frozenset(calendars)
        if held not in computed:
            computed[held] = applicable_among(held, default, weeks)
        found[task_id] = computed[held]
    return found
