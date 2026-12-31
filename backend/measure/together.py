# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The indicators and the evolution of their indices, read cold in turn then together (US-5430).

The screen of the indicators reads ``GET …/indicators``, whose entry of the cache is that of one
scope, the project, and ``GET …/indicators/index-history``, which reads the entries of every scope,
that one included. Read one after the other, the second finds the entry the first wrote; read
together, neither finds it, and both compute it (``core/indicators/caching.py``: no lock). What the
second computation costs is measured here: the two readings in turn, then together, by two threads
of a process, then by two processes, as two requests fall on one process of the API or on two.
Every entry is deleted before each pass, and at the end.
"""

import multiprocessing
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from statistics import median
from time import perf_counter
from typing import TYPE_CHECKING

from measure.indicators import entry_keys
from measure.report import Measure, Scalar
from measure.target import cache_from_environment, database_of
from waterfall.core.costs.interface import PROJECT
from waterfall.core.indicators.interface import (
    IndicatorsReading,
    index_history,
    project_indicators,
)
from waterfall.platform.database import utc_now
from waterfall.platform.installation import TIME_ZONE, stored_in

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from concurrent.futures import Executor
    from uuid import UUID

    from waterfall.platform.cache import IndicatorsCache

_MILLISECOND = 1000
_NOTE = (
    "in turn: the evolution of the indices finds the entry of the project kept by the indicators; "
    "together: it computes that entry too. done_ms is from the first departure to the last end"
)


def _read(address: str, project_id: UUID, *, history: bool) -> tuple[float, float]:
    """Make one of the two readings, as the API does; give when it began and ended."""
    cache = cache_from_environment()
    try:
        started = perf_counter()
        with database_of(address).transaction() as session:
            if history:
                index_history(session, project_id, None, utc_now(), cache)
            else:
                project_indicators(
                    session, project_id, IndicatorsReading(PROJECT, utc_now()), cache
                )
        return started, perf_counter()
    finally:
        cache.close()


def _ready(address: str) -> None:
    """Open the database of a process, and read the time zone of the installation in it."""
    TIME_ZONE.read_from(stored_in(database_of(address)))


def _row(way: str, passes: Sequence[tuple[tuple[float, float], ...]]) -> dict[str, Scalar]:
    def of(seconds: Callable[[tuple[tuple[float, float], ...]], float]) -> list[float]:
        return [seconds(each) * _MILLISECOND for each in passes]

    done = of(lambda each: max(end for _, end in each) - min(start for start, _ in each))
    return {
        "way": way,
        "indicators_ms": round(median(of(lambda each: each[0][1] - each[0][0])), 1),
        "index_history_ms": round(median(of(lambda each: each[1][1] - each[1][0])), 1),
        "done_ms": round(median(done), 1),
        "worst_done_ms": round(max(done), 1),
    }


def measure_together(address: str, project_id: UUID, cache: IndicatorsCache, runs: int) -> Measure:
    """Measure the two readings cold, ``runs`` times each way after a pass that warms."""
    keys = entry_keys(database_of(address), project_id)

    def in_turn() -> tuple[tuple[float, float], ...]:
        return tuple(_read(address, project_id, history=history) for history in (False, True))

    def together(pools: tuple[Executor, Executor]) -> tuple[tuple[float, float], ...]:
        asked = [
            pool.submit(_read, address, project_id, history=history)
            for pool, history in zip(pools, (False, True), strict=True)
        ]
        return tuple(each.result() for each in asked)

    def cold(
        reading: Callable[[], tuple[tuple[float, float], ...]],
    ) -> list[tuple[tuple[float, float], ...]]:
        passes: list[tuple[tuple[float, float], ...]] = []
        for _ in range(runs + 1):
            cache.client.delete(*keys)
            passes.append(reading())
        return passes[1:]

    context = multiprocessing.get_context()
    try:
        rows = [_row("in turn", cold(in_turn))]
        with ThreadPoolExecutor(1) as one, ThreadPoolExecutor(1) as other:
            rows.append(_row("together, one process", cold(lambda: together((one, other)))))
        with (
            ProcessPoolExecutor(1, context, _ready, (address,)) as one,
            ProcessPoolExecutor(1, context, _ready, (address,)) as other,
        ):
            rows.append(_row("together, two processes", cold(lambda: together((one, other)))))
    finally:
        cache.client.delete(*keys)
    return Measure(
        "indicators and evolution of the indices, cold", rows=tuple(rows), notes=(_NOTE,)
    )
