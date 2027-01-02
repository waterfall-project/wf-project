# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The views of the portfolio measured in the core (``make measure-core ONLY=portfolio``; US-5390).

The tool is no requirement's: its tests cite the story whose criterion it carries.
"""

from typing import TYPE_CHECKING, Protocol, cast

import pytest

import measure.__main__
from measure.__main__ import main
from measure.portfolio import LECTURES, VIEWS, measure_portfolio
from measure.target import MeasureError, locate
from waterfall.platform.cache import PREFIX, WARMED, IndicatorsCache
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path

    from measure.report import Measure
    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

pytestmark = pytest.mark.story("US-5390")

_OTHER_KEY = "waterfall:test:not-an-entry"
# A day, in seconds: no entry and no key expires during a test, however slow the runner.
_OUTLASTS = 86_400
_HELD_DAY = "the day the command holds"


class _Keyed(Protocol):
    """The part of the client of Redis the test reads with, which its stubs leave untyped."""

    def scan_iter(self, *, match: str) -> Iterator[str]: ...


@pytest.fixture
def cache(queue: TaskQueue) -> Iterator[IndicatorsCache]:
    opened = IndicatorsCache.of(queue, _OUTLASTS)
    yield opened
    opened.close()


def _measured(database: Database, cache: IndicatorsCache) -> tuple[Measure, ...]:
    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        return measure_portfolio(database, locate(database).manager_id, cache, 2)


@pytest.fixture
def other_key(cache: IndicatorsCache) -> Iterator[str]:
    """Give a key of the Redis that is no entry of the cache, deleted after, the test failed too."""
    cache.client.set(_OTHER_KEY, "kept", ex=_OUTLASTS)
    yield _OTHER_KEY
    cache.client.delete(_OTHER_KEY)


def test_each_view_says_its_projects_and_its_statements_cold_then_hot(
    witness: Database, cache: IndicatorsCache, other_key: str
) -> None:
    cache.client.set(WARMED, _HELD_DAY, ex=_OUTLASTS)

    views, lectures, warmed = _measured(witness, cache)

    assert [row["view"] for row in views.rows] == [operation for operation, _ in VIEWS]
    assert views.facts["states"] == "in_progress,pricing"
    rows = {str(row["view"]): row for row in views.rows}
    for row in rows.values():
        assert int(row["projects"]) > 0, row
        assert int(row["entries"]) > 0, row
        assert int(row["hot_statements"]) > 0, row
        # Cold computes what hot reads.
        assert int(row["cold_statements"]) > int(row["hot_statements"]), row
    # The performance counts the projects In progress alone, the value the offers too.
    counted = int(rows["getPortfolioPerformance"]["projects"])
    assert counted < int(rows["getPortfolioValue"]["projects"])
    assert [row["lecture"] for row in lectures.rows] == [name for name, _, _ in LECTURES]
    for row in lectures.rows:
        assert int(row["projects"]) > 0, row
        assert float(row["statements_per_project"]) > 0, row
    # Once the cache is warmed, the first read of a view costs the statements of a hot one.
    assert int(warmed.facts["projects"]) >= int(rows["getPortfolioProjects"]["projects"])
    for row in warmed.rows:
        assert row["first_statements"] == rows[str(row["view"])]["hot_statements"], row
    # The report says the count of each view, and which durations hold for the whole scope.
    said = views.notes[-1]
    for row in (*views.rows, *lectures.rows):
        assert f"{row.get('view') or row['lecture']} {row['projects']}" in said
    scope = rows["getPortfolioProjects"]["projects"]
    assert "getPortfolioPerformance" in said.split("; ")[-1]
    assert f"count fewer than {scope}: their durations do not hold for {scope} projects" in said
    # The entries of the indicators are deleted at the end, and no other key of the Redis.
    assert not list(cast("_Keyed", cache.client).scan_iter(match=f"{PREFIX}*"))
    assert cache.client.get(other_key) is not None
    # Nor is the key of the warming the part's: the command holds it (US-5480).
    assert cache.client.get(WARMED) == _HELD_DAY
    cache.client.delete(WARMED)


def _keep_nothing(_documents: Mapping[str, str]) -> None:
    """Write no entry, as a Redis that does not answer."""


def test_a_cache_that_keeps_nothing_is_said_not_measured_as_cold(
    witness: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cache, "write_many", _keep_nothing)

    with pytest.raises(MeasureError, match="left no entry"):
        _measured(witness, cache)


def test_the_portfolio_is_played_when_asked_alone_on_the_reference_set_too(
    witness: Database,
    cache: IndicatorsCache,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    address = witness.engine.url.render_as_string(hide_password=False)
    monkeypatch.setattr(measure.__main__, "address_from_environment", lambda: address)
    monkeypatch.setattr(measure.__main__, "cache_from_environment", lambda: cache)
    report = tmp_path / "portfolio.json"

    asked = ["--only", "portfolio", "--runs", "1", "--set", "reference", "--json", str(report)]
    assert main(asked) == 0

    written = report.read_text(encoding="utf-8")
    assert '"set": "reference"' in written
    assert '"project": "PRJ-001"' in written
    assert '"portfolio views"' in written
    assert "portfolio" not in measure.__main__.DEFAULT_PARTS
