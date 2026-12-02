# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The writes of the reference that redate or price the current revision again, rolled back.

``make measure-core ONLY=reference`` reads their duration, without an objective (US-3090/L4,
#5085): the units of duration written, the hours of a day moved by half an hour, which redates the
structures of every current revision (``setDurationUnits``); and a rate of the year of the current
revision of the project measured raised by a cent, for a category of labour its lines employ that
it keeps no rate of, which prices them again (``setHourlyRate``). Each is the call of its route,
with the counter read, its transaction rolled back whole: the next measure, and the other parts,
read the witness as it was. The own estimates of the risks are not replayed by them: they are put
out of date, and their update prices them (#5083).
"""

from decimal import Decimal
from functools import partial
from time import perf_counter
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from measure.figures import summarise
from measure.report import Measure
from measure.target import MeasureError
from waterfall.core.cost_settings.interface import list_hourly_rates, set_hourly_rate
from waterfall.core.cost_settings.tables import HourlyRate
from waterfall.core.estimate.tables import EstimateLine, RevisionRate
from waterfall.core.planning.interface import revision_line_nodes
from waterfall.core.resource_settings.interface import (
    Units,
    get_duration_units,
    set_duration_units,
)
from waterfall.core.revisions.interface import reference_year_of
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from measure.target import Target
    from waterfall.platform.database import Database

_HALF_AN_HOUR = Decimal("0.5")
_CENT = Decimal("0.01")


def _rolled_back(database: Database, once: Callable[[Session], float]) -> float:
    with Session(database.engine) as session:
        try:
            return once(session)
        finally:
            session.rollback()


def _measured(
    name: str, database: Database, once: Callable[[Session], float], runs: int
) -> Measure:
    """Play the write once to warm it, not counted, then ``runs`` times, each rolled back."""
    _rolled_back(database, once)
    return Measure(
        name=name, summary=summarise([_rolled_back(database, once) for _ in range(runs)])
    )


def _units(session: Session, *, target: Target) -> float:
    """Time the units of duration written, the hours of a day and of a week moved."""
    read = get_duration_units(session)
    held = read.units
    units = Units(
        held.hours_per_day + _HALF_AN_HOUR,
        held.hours_per_week + _HALF_AN_HOUR * 5,
        held.days_per_month,
    )
    act = Act(target.manager_id, utc_now())
    started = perf_counter()
    set_duration_units(session, units, read.lock_version, act)
    session.flush()
    return perf_counter() - started


def priced_category(session: Session, target: Target) -> UUID:
    """Give a category of labour the current revision prices at the rate of its year.

    The first, in the order of the identifiers, that has a rate for the year of reference of the
    revision, that the revision keeps no rate of, and that a line of the revision employs.
    """
    place = target.place
    year = reference_year_of(session, place.revision_id)
    kept = select(RevisionRate.cost_category_id).where(
        RevisionRate.project_id == place.project_id,
        RevisionRate.revision_id == place.revision_id,
    )
    lines = revision_line_nodes(place.project_id, place.revision_id)
    employed = (
        select(EstimateLine.cost_category_id)
        .join(lines, lines.c.node_id == EstimateLine.node_id)
        .where(
            EstimateLine.project_id == place.project_id,
            EstimateLine.resource_role_id.is_not(None),
        )
    )
    found = session.scalar(
        select(HourlyRate.cost_category_id)
        .where(
            HourlyRate.year == year,
            HourlyRate.cost_category_id.not_in(kept),
            HourlyRate.cost_category_id.in_(employed),
        )
        .order_by(HourlyRate.cost_category_id)
        .limit(1)
    )
    if found is None:
        message = (
            f"the current revision prices no line of labour at a rate of its year {year}: a rate "
            "written would price nothing again"
        )
        raise MeasureError(message)
    return found


def _rate(session: Session, *, target: Target, category: UUID) -> float:
    """Time a rate of the year of the current revision raised by a cent, at its counter."""
    year = reference_year_of(session, target.place.revision_id)
    rate = next(each for each in list_hourly_rates(session, category) if each.year == year)
    act = Act(target.manager_id, utc_now())
    started = perf_counter()
    set_hourly_rate(session, (category, year), rate.amount + _CENT, rate.audit.lock_version, act)
    session.flush()
    return perf_counter() - started


def measure_reference(database: Database, target: Target, runs: int) -> tuple[Measure, ...]:
    """Measure the units of duration written, then a rate of the year of the current revision."""
    with database.transaction() as session:
        category = priced_category(session, target)
    return (
        _measured("write the units of duration", database, partial(_units, target=target), runs),
        _measured(
            "write a rate of the year",
            database,
            partial(_rate, target=target, category=category),
            runs,
        ),
    )
