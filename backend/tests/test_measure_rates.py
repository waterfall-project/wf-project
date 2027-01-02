# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The hourly rates the measure enters before its parts, on the witness (US-5410, #7857).

The tool is no requirement's: its tests cite the story of the lot that carries it. The clock is
given, so that they hold whatever the year they run in.
"""

from contextlib import nullcontext
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Self

import pytest
from sqlalchemy import func, select

import measure.__main__
from measure.__main__ import main
from measure.rates import enter_rates_of_the_run
from measure.report import Measure
from measure.target import locate
from waterfall.core.cost_settings.interface import RateKey, set_hourly_rate
from waterfall.core.cost_settings.tables import HourlyRate
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import tzinfo
    from decimal import Decimal
    from pathlib import Path
    from uuid import UUID

    from measure.target import Target
    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5410")

# Beyond every year the witness rates.
_NEW_YEAR_EVE = datetime(2040, 12, 31, 23, 0, tzinfo=UTC)


def _not_held(_: object) -> nullcontext[Callable[[], None]]:
    """Stand for the warming held off, no Redis asked: nothing written again between two parts."""

    def written() -> None:
        return None

    return nullcontext(written)


def _rates(database: Database, year: int) -> dict[UUID, Decimal]:
    with database.transaction() as session:
        found = session.execute(
            select(HourlyRate.cost_category_id, HourlyRate.amount).where(
                HourlyRate.year == year, HourlyRate.activity_id.is_(None)
            )
        )
        return {row.cost_category_id: row.amount for row in found}


def _latest(database: Database) -> int:
    with database.transaction() as session:
        year = session.scalar(select(func.max(HourlyRate.year)))
    assert year is not None
    return year


def _author(database: Database) -> UUID:
    return locate(database).manager_id


def test_the_rates_of_the_latest_year_are_entered_for_the_year_and_the_day_after(
    witness: Database,
) -> None:
    source = _rates(witness, _latest(witness))
    author = _author(witness)
    assert source

    entered = enter_rates_of_the_run(witness, author, _NEW_YEAR_EVE)

    assert entered == 2 * len(source)
    assert _rates(witness, 2040) == source
    assert _rates(witness, 2041) == source
    assert enter_rates_of_the_run(witness, author, _NEW_YEAR_EVE) == 0


def test_on_the_first_day_of_a_year_the_year_before_is_entered_too(witness: Database) -> None:
    source = _rates(witness, _latest(witness))
    author = _author(witness)

    entered = enter_rates_of_the_run(witness, author, datetime(2041, 1, 1, 7, 0, tzinfo=UTC))

    assert entered == 2 * len(source)
    assert _rates(witness, 2040) == source
    assert _rates(witness, 2041) == source


def test_a_year_rated_already_is_left_as_it_is(witness: Database) -> None:
    source = _rates(witness, _latest(witness))
    author = _author(witness)
    category, amount = next(iter(source.items()))
    with witness.transaction() as session:
        set_hourly_rate(session, RateKey(category, 2040), amount + 1, None, Act(author, utc_now()))

    entered = enter_rates_of_the_run(witness, author, datetime(2040, 6, 1, tzinfo=UTC))

    assert entered == 0
    assert _rates(witness, 2040) == {category: amount + 1}


def test_on_a_first_of_january_the_hole_of_the_latest_year_stays(witness: Database) -> None:
    source = _rates(witness, _latest(witness))
    author = _author(witness)
    left = next(iter(source))
    rated = {category: amount + 1 for category, amount in source.items() if category != left}
    assert rated
    with witness.transaction() as session:
        for category, amount in rated.items():
            set_hourly_rate(session, RateKey(category, 2040), amount, None, Act(author, utc_now()))

    entered = enter_rates_of_the_run(witness, author, datetime(2041, 1, 1, 7, 0, tzinfo=UTC))

    assert entered == len(rated)
    assert _rates(witness, 2040) == rated
    assert _rates(witness, 2041) == rated


def test_a_year_further_ahead_than_the_run_is_not_copied(witness: Database) -> None:
    source = _rates(witness, _latest(witness))
    author = _author(witness)
    category, amount = next(iter(source.items()))
    with witness.transaction() as session:
        set_hourly_rate(session, RateKey(category, 2089), amount + 1, None, Act(author, utc_now()))

    entered = enter_rates_of_the_run(witness, author, datetime(2040, 6, 1, tzinfo=UTC))

    assert entered == len(source)
    assert _rates(witness, 2040) == source


class _MidYear(datetime):
    """The clock of the passage, in a year no set rates."""

    @classmethod
    def now(cls, tz: tzinfo | None = None) -> Self:
        return cls(2040, 6, 1, tzinfo=tz)


def test_the_passage_enters_the_rates_of_the_year_before_its_parts(
    witness: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _rates(witness, _latest(witness))
    seen: list[dict[UUID, Decimal]] = []

    def address() -> str:
        return ""

    def opened(_: str) -> Database:
        return witness

    def opening(database: Database, _: Target, *__: object) -> tuple[Measure, ...]:
        seen.append(_rates(database, 2040))
        return (Measure("revision"),)

    monkeypatch.setattr(measure.__main__, "address_from_environment", address)
    monkeypatch.setattr(measure.__main__, "database_of", opened)
    monkeypatch.setattr(measure.__main__, "datetime", _MidYear)
    monkeypatch.setattr(measure.__main__, "owner_address_from_environment", address)
    monkeypatch.setattr(measure.__main__, "measure_opening", opening)
    monkeypatch.setattr(measure.__main__, "_warming_held", _not_held)

    assert main(["--only", "revision", "--json", str(tmp_path / "report.json")]) == 0

    assert seen == [source]
