# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The indicators and the evolution of their indices, read cold in turn then together (US-5430).

The screen of the indicators reads ``GET …/indicators``, whose entry of the cache is that of one
scope, the project, and ``GET …/indicators/index-history``, which reads the entries of every scope,
that one included. Read one after the other, the second finds the entry the first wrote; read
together, neither finds it, and both compute it (``core/indicators/caching.py``: no lock). What the
second computation costs is measured here: the two readings in turn, then together, by one process
of two threads, then by two processes, as two requests fall on one process of the API or on two.
Every process is the measure's own, started for it: none carries what the parts before left.
Every entry is deleted before each pass, and at the end.
"""

import multiprocessing
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import partial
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
    from uuid import UUID

    from waterfall.platform.cache import IndicatorsCache

# When each of the two readings began and ended, the indicators first.
type Pass = tuple[tuple[float, float], tuple[float, float]]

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


def _both(address: str, project_id: UUID, *, at_once: bool) -> Pass:
    """Make the two readings in this process, in turn or by two threads."""
    with ThreadPoolExecutor(2 if at_once else 1) as pool:
        asked = [
            pool.submit(_read, address, project_id, history=history) for history in (False, True)
        ]
        return asked[0].result(), asked[1].result()


def _passed(
    pools: Sequence[ProcessPoolExecutor], asked: tuple[str, UUID], *, at_once: bool
) -> Pass:
    """Make the two readings by the one process given, or each by its own."""
    if len(pools) == 1:
        return pools[0].submit(_both, *asked, at_once=at_once).result()
    first = pools[0].submit(_read, *asked, history=False)
    if not at_once:
        first.result()
    second = pools[1].submit(_read, *asked, history=True)
    return first.result(), second.result()


def _row(way: str, passes: Sequence[Pass]) -> dict[str, Scalar]:
    def of(seconds: Callable[[Pass], float]) -> list[float]:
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

    def cold(reading: Callable[[], Pass]) -> list[Pass]:
        passes: list[Pass] = []
        for _ in range(runs + 1):
            cache.client.delete(*keys)
            passes.append(reading())
        return passes[1:]

    rows: list[dict[str, Scalar]] = []
    try:
        for workers, processes in ((1, "one process"), (2, "two processes")):
            pools = [
                ProcessPoolExecutor(1, multiprocessing.get_context(), _ready, (address,))
                for _ in range(workers)
            ]
            try:
                for at_once, way in ((False, "in turn"), (True, "together")):
                    jobs = partial(_passed, pools, (address, project_id), at_once=at_once)
                    rows.append(_row(f"{way}, {processes}", cold(jobs)))
            finally:
                for pool in pools:
                    pool.shutdown()
    finally:
        cache.client.delete(*keys)
    return Measure(
        "indicators and evolution of the indices, cold", rows=tuple(rows), notes=(_NOTE,)
    )
