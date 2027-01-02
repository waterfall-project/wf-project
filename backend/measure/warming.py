# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The warming of the portfolio held off while ``make measure-core`` measures (US-5480, #7923).

The worker of the platform warms the views of the portfolio every eight to nine minutes, some twenty
seconds and tens of thousands of statements on the reference set, which any part could cross. The
day is said warmed for the whole command, whatever its parts, so that the worker deposits none.

The key is written before the first part, then again between two parts, outside what is timed or
counted, by the thread of the command alone: another thread would enter the table of the profile,
which records the calls of every thread, and its statements the counts. A command killed leaves the
day said warmed until the key expires or the set is reset, and one that crosses midnight inside a
part may be crossed by the warming of the new day.
"""

import sys
from contextlib import contextmanager
from functools import partial
from time import perf_counter, sleep
from typing import TYPE_CHECKING

from redis.exceptions import RedisError
from sqlalchemy import func, select

from measure.target import MeasureError
from waterfall.core.projects.interface import current_day
from waterfall.platform.cache import forget_warmed, keep_warmed
from waterfall.platform.database import utc_now
from waterfall.platform.locks import SCHEDULE_LOCK
from waterfall.platform.tasks import pending_task

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from redis import Redis

    from waterfall.platform.cache import IndicatorsCache
    from waterfall.platform.database import Database

# How long the key lives, in seconds: longer than the longest command.
_HELD = 4 * 3600
# How long a warming the worker had started is waited for at most, in seconds.
_WAITED = 300


def _hold(client: Redis) -> None:
    keep_warmed(client, current_day(utc_now()), _HELD)


def _hold_again(client: Redis) -> None:
    """Write the key of the current day again; a Redis that fails is said, the measure goes on."""
    try:
        _hold(client)
    except RedisError as error:
        sys.stderr.write(
            "measure: the warming of the portfolio may cross the measure, its key not written "
            f"({error.__class__.__name__})\n"
        )


def _await_started(database: Database) -> None:
    """Wait for the warming the worker deposited before the day was said warmed, if one is.

    Read under the lock of the schedule: a sweep that had judged the day cold before its key was
    written holds that lock until its task is committed.
    """
    deadline = perf_counter() + _WAITED
    while True:
        with database.transaction() as session:
            session.execute(select(func.pg_advisory_xact_lock(SCHEDULE_LOCK)))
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
def holding_the_warming(
    database: Database, cache: IndicatorsCache
) -> Generator[Callable[[], None]]:
    """Say the current day warmed while the block runs, once a warming already started has ended.

    The block is given what writes the key again, to call between two parts: it follows a change of
    date, and writes over the key of a warming that ended meanwhile. The key is deleted as the block
    ends, failed or not: the worker then warms the cache again. The time zone of the installation,
    which the day depends on, is read before.
    """
    try:
        _hold(cache.client)
    except RedisError as error:
        message = f"the Redis of the platform does not answer ({error.__class__.__name__})"
        raise MeasureError(message) from error
    try:
        _await_started(database)
        # The warming waited for wrote the key as it ended, for less long than this one.
        _hold_again(cache.client)
        yield partial(_hold_again, cache.client)
    finally:
        try:
            forget_warmed(cache.client)
        except RedisError as error:
            sys.stderr.write(
                f"measure: the day stays said warmed for {_HELD} s at most, its key not deleted "
                f"({error.__class__.__name__})\n"
            )
