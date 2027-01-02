# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The warming of the portfolio held off for the whole of ``make measure-core`` (US-5480, #7923).

The tool is no requirement's: its tests cite the story whose lot carries it.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event, Thread
from threading import enumerate as enumerate_threads
from time import monotonic, sleep
from types import SimpleNamespace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy import text

import measure.__main__
import measure.warming
from measure.__main__ import PARTS, main
from measure.target import MeasureError
from measure.warming import holding_the_warming
from waterfall.core.projects.interface import current_day
from waterfall.platform.cache import WARMED, IndicatorsCache, is_warmed, keep_warmed
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import utc_now
from waterfall.platform.locks import SCHEDULE_LOCK
from waterfall.platform.logs import PLATFORM, logging_context
from waterfall.worker.schedule import Planned, deposit_due

if TYPE_CHECKING:
    from collections.abc import Iterator

    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

pytestmark = pytest.mark.story("US-5480")

_PART_FUNCTIONS = tuple(name for name in dir(measure.__main__) if name.startswith("measure_"))
# A day, in seconds: no entry expires during a test, however slow the runner.
_OUTLASTS = 86_400
# How long a test waits for another thread, in seconds.
_PATIENCE = 30.0


@pytest.fixture
def cache(queue: TaskQueue) -> Iterator[IndicatorsCache]:
    opened = IndicatorsCache.of(queue, _OUTLASTS)
    opened.client.delete(WARMED)
    yield opened
    opened.client.delete(WARMED)
    opened.close()


def _today(cache: IndicatorsCache) -> bool:
    return is_warmed(cache.client, current_day(utc_now()))


def _command(
    monkeypatch: pytest.MonkeyPatch,
    database: Database,
    cache: IndicatorsCache,
    failure: Exception | None = None,
) -> list[tuple[str, bool]]:
    """Replace the platform and every part by what records whether the day is said warmed."""
    seen: list[tuple[str, bool]] = []

    def part(name: str) -> object:
        def measured(*_: object) -> tuple[()]:
            seen.append((name, _today(cache)))
            if failure is not None:
                raise failure
            return ()

        return measured

    def address() -> str:
        return ""

    def opened(_: str) -> Database:
        return database

    def located(*_: object) -> SimpleNamespace:
        place = SimpleNamespace(project_id=None)
        return SimpleNamespace(place=place, manager_id=None, code="PRJ-001")

    def cached() -> IndicatorsCache:
        return cache

    def unwritten(*_: object) -> str:
        return ""

    for name in _PART_FUNCTIONS:
        monkeypatch.setattr(measure.__main__, name, part(name))
    monkeypatch.setattr(measure.__main__, "address_from_environment", address)
    monkeypatch.setattr(measure.__main__, "owner_address_from_environment", address)
    monkeypatch.setattr(measure.__main__, "database_of", opened)
    # The time zone stays that of the test, universal: the database is not bootstrapped.
    monkeypatch.setattr(measure.__main__, "TIME_ZONE", SimpleNamespace(read_from=unwritten))
    monkeypatch.setattr(measure.__main__, "locate", located)
    monkeypatch.setattr(measure.__main__, "cache_from_environment", cached)
    monkeypatch.setattr(measure.__main__, "enter_rates_of_the_run", part("rates"))
    monkeypatch.setattr(measure.__main__, "render_text", unwritten)
    return seen


def test_the_day_is_said_warmed_before_the_first_part_and_for_each_of_them(
    database: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = _command(monkeypatch, database, cache)

    assert main([argument for each in PARTS for argument in ("--only", each)]) == 0

    assert seen[0] == ("rates", True)
    assert {name for name, _ in seen} == {"rates", *_PART_FUNCTIONS}
    assert all(warmed for _, warmed in seen), seen
    assert cache.client.get(WARMED) is None


@pytest.mark.parametrize("part", PARTS)
def test_any_part_played_alone_has_the_day_said_warmed(
    part: str, database: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = _command(monkeypatch, database, cache)

    assert main(["--only", part]) == 0

    assert len(seen) > 1
    assert all(warmed for _, warmed in seen), seen
    assert cache.client.get(WARMED) is None


def test_the_key_is_deleted_when_a_part_fails(
    database: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    held: list[bool] = []

    def failing(*_: object) -> None:
        held.append(_today(cache))
        message = "the part failed"
        raise MeasureError(message)

    _command(monkeypatch, database, cache)
    monkeypatch.setattr(measure.__main__, "measure_writes", failing)

    assert main(["--only", "write"]) == 1

    assert held == [True]
    assert cache.client.get(WARMED) is None


def test_the_key_is_deleted_when_the_passage_breaks(
    database: Database, cache: IndicatorsCache
) -> None:
    def broken() -> None:
        with holding_the_warming(database, cache):
            message = "broken"
            raise RuntimeError(message)

    with pytest.raises(RuntimeError, match="broken"):
        broken()

    assert cache.client.get(WARMED) is None


def test_a_warming_already_started_is_waited_for_and_its_key_written_over(
    database: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    pending = [uuid4(), uuid4(), None]
    asked: list[str] = []

    def task(_session: object, kind: str) -> object:
        asked.append(kind)
        found = pending.pop(0)
        if found is None:
            # The warming ends: it writes its own key, which lives less long.
            keep_warmed(cache.client, current_day(utc_now()), 1)
        return found

    def no_wait(_seconds: float) -> None:
        assert _today(cache)

    monkeypatch.setattr(measure.warming, "pending_task", task)
    monkeypatch.setattr(measure.warming, "sleep", no_wait)

    with holding_the_warming(database, cache):
        assert asked == ["portfolio_warm"] * 3
        assert cache.client.ttl(WARMED) > 1


def test_a_warming_that_never_ends_is_said_and_the_measure_goes_on(
    database: Database,
    cache: IndicatorsCache,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def task(*_: object) -> object:
        return uuid4()

    monkeypatch.setattr(measure.warming, "pending_task", task)
    monkeypatch.setattr(measure.warming, "_WAITED", 0)

    with holding_the_warming(database, cache):
        assert _today(cache)

    assert "still pending" in capsys.readouterr().err


def test_no_thread_of_the_command_lives_during_a_part(
    database: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A thread waking during the profiled reading enters its table (cProfile records every thread).
    _command(monkeypatch, database, cache)
    before = set(enumerate_threads())
    started: list[set[Thread]] = []

    def part(*_: object) -> tuple[()]:
        started.append(set(enumerate_threads()) - before)
        return ()

    for name in _PART_FUNCTIONS:
        monkeypatch.setattr(measure.__main__, name, part)

    assert main([argument for each in PARTS for argument in ("--only", each)]) == 0

    assert len(started) > len(PARTS)
    assert not any(started), started


def test_the_key_is_written_again_between_two_parts_at_the_day_reached(
    database: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [datetime(2040, 6, 1, 12, tzinfo=UTC)]
    held: list[tuple[bool, int]] = []

    def clock() -> datetime:
        return now[0]

    def crossing(*_: object) -> tuple[()]:
        now[0] += timedelta(days=1)
        # As a warming ending during the part does, with its shorter life.
        keep_warmed(cache.client, current_day(now[0]) - timedelta(days=1), 1)
        return ()

    def following(*_: object) -> tuple[()]:
        warmed = is_warmed(cache.client, current_day(now[0]))
        held.append((warmed, cache.client.ttl(WARMED)))
        return ()

    _command(monkeypatch, database, cache)
    monkeypatch.setattr(measure.warming, "utc_now", clock)
    monkeypatch.setattr(measure.__main__, "measure_writes", crossing)
    monkeypatch.setattr(measure.__main__, "measure_opening", following)

    assert main(["--only", "write", "--only", "revision"]) == 0

    [(warmed, lasting)] = held
    assert warmed
    # Longer than the longest command: hours, not minutes.
    assert lasting > 3 * 3600
    assert cache.client.get(WARMED) is None


def test_a_redis_that_fails_between_two_parts_is_said_and_the_measure_goes_on(
    database: Database,
    cache: IndicatorsCache,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def unreachable(*_: object) -> None:
        raise RedisConnectionError

    with holding_the_warming(database, cache) as hold:
        monkeypatch.setattr(measure.warming, "keep_warmed", unreachable)
        hold()

    assert "its key not written" in capsys.readouterr().err


_WAITING_FOR_THE_SCHEDULE = text(
    "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted AND objid = :key "
    "AND database = (SELECT oid FROM pg_database WHERE datname = current_database())"
)


def test_a_sweep_that_judged_the_day_cold_before_the_key_is_waited_for(
    database: Database,
    queue: TaskQueue,
    cache: IndicatorsCache,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    judging = Event()

    def due(session: Session, _now: datetime) -> bool:
        # The day judged cold, the task is committed only once the command waits for the sweep.
        judging.set()
        deadline = monotonic() + _PATIENCE
        while monotonic() < deadline:
            if session.scalar(_WAITING_FOR_THE_SCHEDULE, {"key": SCHEDULE_LOCK}):
                break
            sleep(0.01)
        return True

    def swept() -> list[str]:
        with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
            return deposit_due(database, queue, (Planned("portfolio_warm", due),))

    monkeypatch.setattr(measure.warming, "_WAITED", 0)
    with ThreadPoolExecutor(1) as pool:
        sweep = pool.submit(swept)
        assert judging.wait(_PATIENCE)
        with holding_the_warming(database, cache):
            pass

    assert sweep.result() == ["portfolio_warm"]
    # Seen pending, no worker of the test running it.
    assert "still pending" in capsys.readouterr().err


def test_a_redis_that_does_not_answer_refuses_the_measure(
    database: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unreachable(*_: object) -> None:
        raise RedisConnectionError

    monkeypatch.setattr(measure.warming, "keep_warmed", unreachable)

    with pytest.raises(MeasureError, match="does not answer"), holding_the_warming(database, cache):
        pytest.fail("the block ran")
