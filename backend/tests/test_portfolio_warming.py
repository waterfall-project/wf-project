# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The cache of the views of the portfolio, warmed by a task of the worker (US-5390/L2, #5164).

On the projects of the fabrics (``portfolio_support``): what the first opening of each view costs
once the day is warmed, what a view opened during the warming gives, and when the schedule deposits
the task. The views are those the measure reads, as their routes call the core.
"""

from datetime import UTC, date, datetime, timedelta
from functools import partial
from itertools import pairwise
from typing import TYPE_CHECKING, Any, Literal, Protocol, cast
from uuid import uuid4

import pytest
from installed_reference import install
from portfolio_support import Portfolio, portfolio
from projects_support import scene as make_scene
from pydantic import SecretStr
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import update
from task_handlers import deposit
from test_restore_service import RESTORES, Service, asked, read_task, served, taken

from measure.portfolio import VIEWS
from measure.reading import counting_statements
from waterfall.core.portfolio.interface import (
    PortfolioAsked,
    PortfolioReading,
    warm_day,
    warming,
)
from waterfall.core.projects.interface import Viewer, current_day
from waterfall.platform.cache import (
    PREFIX,
    WARMED,
    IndicatorsCache,
    RefreshingCache,
    forget_warmed,
    is_warmed,
    keep_warmed,
)
from waterfall.platform.database import create_database_engine, utc_now
from waterfall.platform.installation import TIME_ZONE
from waterfall.platform.logs import logging_context
from waterfall.platform.maintenance import MaintenanceHeldError, Restoring
from waterfall.platform.permissions import ALL_PROJECTS_READ, PROJECT_CONSULTATIONS
from waterfall.platform.tasks import BackgroundTask, pending_task
from waterfall.worker import portfolio_warm, runner, schedule
from waterfall.worker.portfolio_warm import LEAST, MARGIN, WarmTask
from waterfall.worker.runner import Timing, Worker
from waterfall.worker.schedule import deposit_due, deposit_warming, portfolio_cold

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from uuid import UUID

    from installations import Installation, Take
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.core.projects.interface import ProjectState
    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

pytestmark = pytest.mark.story("US-5390")

# The current day of the tests, after the whole chronology of the fabrics.
NOW = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)
TODAY = date(2026, 11, 19)
# How long an entry lives: no entry expires during a test, however slow the runner.
TTL = 3600
STATES: tuple[ProjectState, ...] = ("in_progress", "pricing", "completed")
KIND = "portfolio_warm"
# The kinds whose end the delay after a failed warming reads.
type Ended = Literal["portfolio_warm", "restore"]


@pytest.fixture
def fabrics(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Portfolio:
    """Give the four projects of the fabrics, on the platform of a scene."""
    return portfolio(api, make_scene(api, owner, database, realm))


class _Keyed(Protocol):
    """The part of the client of Redis the tests list keys with, which its stubs leave untyped."""

    def scan_iter(self, *, match: str) -> Iterator[str]: ...


def entries(client: Redis) -> dict[str, int]:
    """Give the entries of the cache of the indicators, with the seconds each has left."""
    keys = cast("_Keyed", client).scan_iter(match=f"{PREFIX}*")
    return {key: client.ttl(key) for key in keys}


def emptied(client: Redis) -> None:
    """Delete the entries of the cache of the indicators and the key of the day warmed."""
    client.delete(WARMED, *entries(client))


@pytest.fixture
def cache(queue: TaskQueue) -> Iterator[IndicatorsCache]:
    """Give the cache beside the queue, empty, and the key of the day absent; emptied after."""
    opened = IndicatorsCache.of(queue, TTL)
    emptied(queue.client)
    yield opened
    emptied(queue.client)
    opened.close()


@pytest.fixture
def task(redis_url: str, monkeypatch: pytest.MonkeyPatch) -> WarmTask:
    """Give the task as the worker makes it, on the day of the tests."""
    monkeypatch.setattr(portfolio_warm, "utc_now", lambda: NOW)
    return WarmTask(SecretStr(redis_url), TTL)


@pytest.fixture
def service(
    installation: Installation,
    queue: TaskQueue,
    installation_api: ContractClient,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Service]:
    """Run the service of the restoration on an installation (``test_restore_service``)."""
    yield from served(installation, queue, installation_api, realm, monkeypatch)


def opened(fabrics: Portfolio, cache: IndicatorsCache | None) -> dict[str, Any]:
    """Open each view once, in every state it counts; give its answer and its statements."""
    database = fabrics.stage.database
    viewer = Viewer(fabrics.stage.manager.user_id, (*PROJECT_CONSULTATIONS, ALL_PROJECTS_READ))
    found: dict[str, Any] = {}
    for operation, view in VIEWS:
        with counting_statements(database) as statements, database.transaction() as session:
            reading = PortfolioReading(NOW, cache)
            answer = view(session, PortfolioAsked(states=STATES), reading, viewer)
        found[operation] = (answer, statements.count)
    return found


def worked(
    database: Database, queue: TaskQueue, task: WarmTask
) -> tuple[str, Mapping[str, Any] | None, Mapping[str, Any] | None]:
    """Deposit the warming and have the worker run it; give its status, result and problem."""
    queue.prepare()
    task_id: UUID = deposit(database, queue, KIND)
    assert Worker(database, queue, {KIND: task}, "warming", Timing(0, 0.1)).step()
    with database.transaction() as session:
        row = session.get_one(BackgroundTask, task_id)
        return row.status, row.result, row.problem


def due(database: Database, client: Redis, at: datetime = NOW) -> bool:
    """Tell whether the schedule would deposit the warming at an instant."""
    with database.transaction() as session:
        return portfolio_cold(client)(session, at)


# --- What the views find -------------------------------------------------------------------------


def test_once_the_day_is_warmed_the_first_opening_of_a_view_reads_what_a_hot_one_reads(
    fabrics: Portfolio, cache: IndicatorsCache
) -> None:
    # « la première ouverture d'une vue après un démarrage du service ou une restauration tient
    # l'objectif » : nothing is left to compute, whatever the view and the state asked.
    database = fabrics.stage.database
    with database.transaction() as session:
        assert warm_day(session, cache, NOW) == 3
    written = set(entries(cache.client))
    first = opened(fabrics, cache)
    hot = opened(fabrics, cache)
    assert first == hot
    assert set(entries(cache.client)) == written
    # Each view finds there something it would otherwise compute, and gives the same answer.
    cold = opened(fabrics, None)
    for operation, (answer, statements) in cold.items():
        assert first[operation][0] == answer, operation
        assert first[operation][1] < statements, operation


def test_a_view_opened_before_the_end_of_the_warming_is_computed_for_its_reader(
    fabrics: Portfolio,
    cache: IndicatorsCache,
    queue: TaskQueue,
    task: WarmTask,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # « un utilisateur qui ouvre une vue avant la fin du préchauffage reçoit la vue, calculée pour
    # lui, sans erreur » : the eight views are opened while the worker holds its transactions open,
    # a part of the entries alone written; none waits for it, a wait would never end here.
    expected = {operation: answer for operation, (answer, _) in opened(fabrics, None).items()}
    during: list[dict[str, Any]] = []
    compute = warming.day_indicators

    def interrupted(*arguments: Any) -> Any:
        if not during:
            during.append({name: answer for name, (answer, _) in opened(fabrics, cache).items()})
            assert not is_warmed(queue.client, TODAY)
        return compute(*arguments)

    monkeypatch.setattr(warming, "day_indicators", interrupted)
    status, result, _ = worked(fabrics.stage.database, queue, task)
    assert during == [expected]
    assert (status, result) == ("succeeded", {"projects": 3})
    assert is_warmed(queue.client, TODAY)


# --- The task and its key ------------------------------------------------------------------------


def test_the_key_of_the_day_expires_before_every_entry_even_one_written_before(
    fabrics: Portfolio, cache: IndicatorsCache, queue: TaskQueue, task: WarmTask
) -> None:
    # « sans intervalle froid en régime établi » : the entries a view had written, soon to expire,
    # are written again for the whole period, without which they would expire before the key.
    old = IndicatorsCache(cache.client, MARGIN * 4)
    opened(fabrics, old)
    before = entries(cache.client)
    assert before
    assert worked(fabrics.stage.database, queue, task)[0] == "succeeded"
    after = entries(cache.client)
    assert before.keys() <= after.keys()
    left = queue.client.ttl(WARMED)
    assert MARGIN * 4 < left <= min(after.values()) - MARGIN + 1


def test_a_validity_of_some_seconds_does_not_have_the_worker_warm_without_end(
    fabrics: Portfolio, cache: IndicatorsCache, queue: TaskQueue, task: WarmTask
) -> None:
    short = WarmTask(task.redis_url, MARGIN)
    assert worked(fabrics.stage.database, queue, short)[0] == "succeeded"
    assert entries(cache.client)
    assert MARGIN < queue.client.ttl(WARMED) <= LEAST


@pytest.mark.usefixtures("cache")
def test_a_warming_redis_does_not_take_to_its_end_fails_and_says_no_day(
    fabrics: Portfolio, queue: TaskQueue, task: WarmTask, monkeypatch: pytest.MonkeyPatch
) -> None:
    write = RefreshingCache.write
    written: list[str] = []

    def refused(self: RefreshingCache, key: str, document: str) -> None:
        if written:
            message = "OOM command not allowed"
            raise RedisError(message)
        written.append(key)
        write(self, key, document)

    monkeypatch.setattr(RefreshingCache, "write", refused)
    status, _, problem = worked(fabrics.stage.database, queue, task)
    assert status == "failed"
    assert problem is not None
    assert (problem["code"], problem["params"]) == ("COMPONENT_UNAVAILABLE", {"component": "cache"})
    assert written
    assert queue.client.exists(WARMED) == 0


@pytest.mark.usefixtures("cache")
def test_a_warming_that_fails_before_its_end_says_no_day(
    fabrics: Portfolio, queue: TaskQueue, task: WarmTask, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(*_: Any) -> Any:
        message = "a fault of the computation"
        raise ValueError(message)

    monkeypatch.setattr(warming, "day_indicators", failing)
    assert worked(fabrics.stage.database, queue, task)[0] == "failed"
    assert queue.client.exists(WARMED) == 0


def test_a_restoration_beside_a_redis_still_warm_has_the_portfolio_warmed_again(
    installation: Installation, take: Take, service: Service, queue: TaskQueue
) -> None:
    # « la première ouverture d'une vue après […] une restauration » : the entries of the cache are
    # those of the projects replaced; the key that says the day warmed goes, in a Redis that the
    # restoration leaves in place, and the sweep of the worker deposits the warming, without the
    # planned command.
    today = current_day(utc_now())
    keep_warmed(queue.client, today, 600)
    take()
    backup = taken(installation)
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert answer.status_code == 202
    assert service.restorer.step()
    assert read_task(installation, answer.json()["task_id"]).status == "succeeded"
    assert not is_warmed(queue.client, today)
    owner = create_database_engine(installation.owner["waterfall"])
    install(owner)
    owner.dispose()
    worker = Worker(installation.database, queue, {}, "warming", Timing(0, 0.1))
    worker.at_sweep = partial(deposit_warming, installation.database, queue)
    worker.redeposit()
    with installation.database.transaction() as session:
        assert pending_task(session, KIND) in queue.waiting()


# --- The loop of the worker ----------------------------------------------------------------------


class _Clock:
    """A clock the test moves, in place of that of the loop, of the task and of the key."""

    def __init__(self) -> None:
        self.elapsed = 0.0

    def monotonic(self) -> float:
        return self.elapsed

    def perf_counter(self) -> float:
        return self.elapsed

    def now(self) -> datetime:
        return NOW + timedelta(seconds=self.elapsed)


def test_the_loop_of_the_worker_warms_again_before_the_first_entry_expires(
    owner: Engine,
    database: Database,
    queue: TaskQueue,
    redis_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # « sans intervalle froid en régime établi » : the loop of the worker over an hour, its reads of
    # an empty queue taking their time on the clock, a warming twenty seconds, as on the reference
    # set. Each warming ends before the first entry of the one before expires, ``ttl`` seconds after
    # it was written.
    install(owner)
    queue.prepare()
    clock = _Clock()
    ttl, duration = 600, 20
    started: list[float] = []
    kept: dict[date, float] = {}

    def warm_day(*_: Any) -> int:
        started.append(clock.elapsed)
        clock.elapsed += duration
        return 0

    def keep(_client: Redis, day: date, seconds: int) -> None:
        kept[day] = clock.elapsed + seconds

    read = queue.read

    def timed(consumer: str, block: int) -> Any:
        if clock.elapsed > 3600:
            raise KeyboardInterrupt
        entries = read(consumer, 1)
        if not entries:
            clock.elapsed += block / 1000
        return entries

    monkeypatch.setattr(queue, "read", timed)
    monkeypatch.setattr(runner, "time", clock)
    monkeypatch.setattr(portfolio_warm, "time", clock)
    monkeypatch.setattr(portfolio_warm, "utc_now", clock.now)
    monkeypatch.setattr(portfolio_warm, "keep_warmed", keep)
    monkeypatch.setattr(portfolio_warm.portfolio_interface, "warm_day", warm_day)
    monkeypatch.setattr(schedule, "utc_now", clock.now)

    def warmed(_client: Redis, day: date) -> bool:
        return clock.elapsed < kept.get(day, 0)

    monkeypatch.setattr(schedule, "is_warmed", warmed)
    worker = Worker(database, queue, {KIND: WarmTask(SecretStr(redis_url), ttl)}, "warming")
    worker.at_sweep = partial(deposit_warming, database, queue)
    with pytest.raises(KeyboardInterrupt):
        worker.run()
    assert len(started) > 3600 // ttl
    for before, after in pairwise(started):
        assert after + duration < before + ttl, started


def test_the_worker_sweeps_as_soon_as_it_sees_a_maintenance_lifted(
    database: Database, queue: TaskQueue, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « Le préchauffage part […] à la fin d'une restauration » : without waiting for the minute.
    # The maintenance is held through the first two reads, then lifted.
    worker = Worker(database, queue, {}, "warming", Timing(0, 0.1, redeposit_every=3600))
    steps: list[bool] = []
    swept: list[int] = []
    held = Restoring(uuid4(), {}, None, "restoration", 1)

    def step() -> bool:
        if len(steps) == 4:
            raise KeyboardInterrupt
        steps.append(len(steps) < 2)
        return False

    monkeypatch.setattr(worker, "step", step)
    monkeypatch.setattr(worker, "restoring", lambda: held if steps and steps[-1] else None)
    worker.at_sweep = lambda: swept.append(len(steps))
    with pytest.raises(KeyboardInterrupt):
        worker.run()
    # At its start, then after the third read, the first to find the maintenance lifted.
    assert swept == [0, 3]


# --- When it is due ------------------------------------------------------------------------------


def ended(
    database: Database, queue: TaskQueue, kind: Ended, at: datetime, code: str | None
) -> None:
    """Write a task of a kind ended at an instant: failed with a code, succeeded without one."""
    queue.prepare()
    task_id = deposit(database, queue, kind)
    values: dict[str, Any] = {"status": "succeeded", "progress": 100, "finished_at": at}
    if code is not None:
        values |= {"status": "failed", "problem": {"code": code}}
    with database.transaction() as session:
        session.execute(update(BackgroundTask).where(BackgroundTask.id == task_id).values(values))


@pytest.mark.usefixtures("cache", "fabrics")
def test_a_warming_that_failed_is_deposited_again_after_its_delay_alone(
    database: Database, queue: TaskQueue, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A warming that fails writes no key: deposited at each sweep, it would never end.
    ended(database, queue, KIND, NOW, "COMPONENT_UNAVAILABLE")

    def swept(after: int) -> bool:
        monkeypatch.setattr(schedule, "utc_now", lambda: NOW + timedelta(seconds=after))
        deposit_warming(database, queue)
        with database.transaction() as session:
            return pending_task(session, KIND) is not None

    assert not swept(60)
    assert not swept(LEAST - 1)
    assert swept(LEAST)


@pytest.mark.parametrize("kind", [KIND, "restore"])
@pytest.mark.usefixtures("cache", "fabrics")
def test_a_success_or_a_restoration_since_a_failed_warming_lifts_its_delay(
    database: Database, queue: TaskQueue, kind: Ended
) -> None:
    ended(database, queue, KIND, NOW, "INTERNAL_ERROR")
    assert not due(database, queue.client)
    ended(database, queue, kind, NOW + timedelta(seconds=1), None)
    assert due(database, queue.client, NOW + timedelta(seconds=2))


@pytest.mark.usefixtures("cache", "fabrics")
def test_a_warming_a_restoration_interrupted_does_not_delay_the_next(
    database: Database, queue: TaskQueue
) -> None:
    ended(database, queue, KIND, NOW, "TASK_INTERRUPTED_BY_RESTORE")
    assert due(database, queue.client)


@pytest.mark.usefixtures("cache", "fabrics")
def test_the_schedule_deposits_the_warming_while_the_day_is_not_warmed_and_one_at_a_time(
    database: Database, queue: TaskQueue, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(schedule, "utc_now", lambda: NOW)
    plan = (schedule.warming(queue.client),)

    def scheduled() -> list[str]:
        with logging_context(correlation_id="schedule"):
            return deposit_due(database, queue, plan)

    assert scheduled() == [KIND]
    # Queued, it is not deposited again.
    assert scheduled() == []
    with database.transaction() as session:
        ended = {"status": "succeeded", "progress": 100, "finished_at": NOW}
        session.execute(update(BackgroundTask).where(BackgroundTask.kind == KIND).values(ended))
    # Ended without a key — Redis emptied since —, it is due again; with it, a start of the
    # platform beside a Redis still warm has nothing to compute.
    assert scheduled() == [KIND]
    with database.transaction() as session:
        session.execute(update(BackgroundTask).where(BackgroundTask.kind == KIND).values(ended))
    keep_warmed(queue.client, TODAY, TTL)
    assert scheduled() == []


@pytest.mark.usefixtures("cache", "fabrics")
def test_the_worker_deposits_the_warming_at_its_sweeps_and_leaves_it_while_a_maintenance_is_held(
    database: Database, queue: TaskQueue, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A maintenance held between the sweep and the deposit refuses the write: the worker goes on.
    def held(*_: Any) -> Any:
        raise MaintenanceHeldError

    with monkeypatch.context() as patched:
        patched.setattr(schedule, "submit", held)
        deposit_warming(database, queue)
    with database.transaction() as session:
        assert pending_task(session, KIND) is None
    deposit_warming(database, queue)
    with database.transaction() as session:
        assert pending_task(session, KIND) is not None


@pytest.mark.usefixtures("cache", "fabrics")
def test_the_day_warmed_is_that_of_the_time_zone_of_the_installation(
    database: Database, queue: TaskQueue
) -> None:
    keep_warmed(queue.client, TODAY, TTL)
    evening = NOW.replace(hour=23, minute=30)
    assert not due(database, queue.client, evening)
    assert due(database, queue.client, evening + timedelta(hours=1))
    # At 23:30 in universal time, an installation in Paris is already on the next day.
    TIME_ZONE.read_from(lambda: "Europe/Paris")
    assert due(database, queue.client, evening)


@pytest.mark.usefixtures("cache")
def test_nothing_is_due_before_the_bootstrap_nor_while_redis_does_not_answer(
    database: Database, queue: TaskQueue, request: pytest.FixtureRequest
) -> None:
    assert not due(database, queue.client)
    request.getfixturevalue("fabrics")
    assert due(database, queue.client)
    # Nothing listens on the port 9: what else the schedule deposits is not held back.
    unreachable = Redis(host="127.0.0.1", port=9, socket_connect_timeout=1)
    assert not due(database, unreachable)
    unreachable.close()


@pytest.mark.usefixtures("cache")
def test_a_day_forgotten_is_warmed_no_longer(queue: TaskQueue) -> None:
    keep_warmed(queue.client, TODAY, TTL)
    assert is_warmed(queue.client, TODAY)
    forget_warmed(queue.client)
    assert not is_warmed(queue.client, TODAY)


def test_what_warms_the_cache_is_given_no_entry_and_writes_each(cache: IndicatorsCache) -> None:
    refreshing = RefreshingCache(cache.client, TTL)
    cache.write("warming-test", "before")
    assert refreshing.lookup("warming-test") is None
    assert refreshing.lookup_many(["warming-test", "other"]) == [None, None]
    refreshing.write_many({"warming-test": "after"})
    assert cache.read("warming-test") == "after"
