# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The warming of the portfolio held off while ``make measure-core`` measures (US-5480, #7923).

The worker of the platform warms the views of the portfolio every eight to nine minutes, some twenty
seconds and tens of thousands of statements on the reference set, which any part could cross. The
day is said warmed for the whole command, whatever its parts, so that the worker deposits none.

The key is written again every few seconds: a warming the worker had started overwrites it as it
ends, and a command that crosses midnight holds the day it has reached, the worker being able to
deposit a warming only if one of its sweeps, a minute apart, falls between midnight and the next
renewal. It lives ten minutes, so that a command killed does not leave the day said warmed for long.
"""

import sys
from contextlib import contextmanager
from threading import Event, Thread
from time import perf_counter, sleep
from typing import TYPE_CHECKING

from redis.exceptions import RedisError

from measure.target import MeasureError
from waterfall.core.projects.interface import current_day
from waterfall.platform.cache import forget_warmed, keep_warmed
from waterfall.platform.database import utc_now
from waterfall.platform.tasks import pending_task

if TYPE_CHECKING:
    from collections.abc import Generator

    from redis import Redis

    from waterfall.platform.cache import IndicatorsCache
    from waterfall.platform.database import Database

# How long the key lives, and how often it is written again, in seconds.
_HELD = 600
_RENEWED = 5.0
# How long a warming the worker had started is waited for at most, in seconds.
_WAITED = 300


def _hold(client: Redis) -> None:
    keep_warmed(client, current_day(utc_now()), _HELD)


def _renew(client: Redis, stop: Event) -> None:
    """Write the key of the current day until told to stop; say a Redis that fails, once."""
    said = False
    while not stop.wait(_RENEWED):
        try:
            _hold(client)
        except RedisError as error:
            if not said:
                said = True
                sys.stderr.write(
                    f"measure: the warming of the portfolio may cross the measure, its key not "
                    f"written ({error.__class__.__name__})\n"
                )


def _await_started(database: Database) -> None:
    """Wait for the warming the worker deposited before the day was said warmed, if one is."""
    deadline = perf_counter() + _WAITED
    while True:
        with database.transaction() as session:
            if pending_task(session, "portfolio_warm") is None:
                return
        if perf_counter() >= deadline:
            sys.stderr.write(
                f"measure: a warming of the portfolio is still pending after {_WAITED} s: it may "
                "cross the measure\n"
            )
            return
        sleep(1)


@contextmanager
def holding_the_warming(database: Database, cache: IndicatorsCache) -> Generator[None]:
    """Say the current day warmed while the block runs, once a warming already started has ended.

    The key is deleted as the block ends, failed or not: the worker then warms the cache again. The
    time zone of the installation, which the day depends on, is read before.
    """
    try:
        _hold(cache.client)
    except RedisError as error:
        message = f"the Redis of the platform does not answer ({error.__class__.__name__})"
        raise MeasureError(message) from error
    stop = Event()
    renewal = Thread(target=_renew, args=(cache.client, stop), daemon=True)
    renewal.start()
    try:
        _await_started(database)
        # The warming waited for wrote the key as it ended, for less long than this one.
        _hold(cache.client)
        yield
    finally:
        stop.set()
        renewal.join()
        try:
            forget_warmed(cache.client)
        except RedisError as error:
            sys.stderr.write(
                f"measure: the day stays said warmed for {_HELD} s at most, its key not deleted "
                f"({error.__class__.__name__})\n"
            )
