# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``make measure-core ONLY=portfolio``: each view of the portfolio on the current day (US-5390).

The eight views, read by the core as their routes read them, without a parameter but the states:
``in_progress`` and ``pricing``, those that keep three hundred projects of the reference set (an
offer submitted is a marked project in pricing); a view that does not count a state ignores it, and
the report says how many projects each one counts. Each view is read cold — the entries of the
cache of the indicators deleted before each read, in the Redis of the platform of the slot, and no
other key —, then hot, the entries the last cold read left, each ``runs`` times after one read that
warms the statements and the connections and is not counted. A read is timed from the opening of
its transaction to the document of its view, the guards, the query, the render and the transfer
left out, and its statements are counted on the engine.

The three lectures made project by project that L3 judges by the rule of the threshold are read
apart, hot, on the same scope, with the statements each costs per project: the fingerprint of the
day of the contributions (#4165), the indicators of the day of the performance (#4177) and the
coverage of the risks, which no cache holds (#4313). The first is timed with the read of the entry
it names: the exchange with Redis and the parsing of its JSON are in its duration.

The warming is measured last (US-5390/L2): the entries deleted, ``warm_day`` is timed as the task of
the worker runs it, then each view is read once, for the first time since, as a user would. While
the part plays, the day is said warmed: the worker of the platform, which would
warm the cache every eight minutes, writes no entry in the middle of a cold read.
"""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from functools import partial
from time import perf_counter, sleep
from typing import TYPE_CHECKING, Protocol, cast

from measure.figures import summarise
from measure.reading import counting_statements
from measure.report import Measure, Scalar
from measure.target import MeasureError
from waterfall.api.portfolio_projects import DEFAULT_LIMIT
from waterfall.api.portfolio_workload import DEFAULT_THRESHOLD
from waterfall.api.queries import DEFAULT_HORIZON
from waterfall.core.costs.interface import PROJECT
from waterfall.core.indicators.interface import day_indicators, day_reading_of
from waterfall.core.portfolio.documents import documents_of
from waterfall.core.portfolio.interface import (
    PortfolioAsked,
    PortfolioListing,
    PortfolioReading,
    read_pilot_health,
    read_portfolio_cost_curve,
    read_portfolio_cost_structure,
    read_portfolio_performance,
    read_portfolio_projects,
    read_portfolio_risks,
    read_portfolio_value,
    read_portfolio_workload,
    resolve_scope,
    warm_day,
)
from waterfall.core.portfolio.risking import coverages_of
from waterfall.core.projects.interface import Viewer, current_day
from waterfall.platform.cache import PREFIX, RefreshingCache, forget_warmed, keep_warmed
from waterfall.platform.database import frozen_reading, utc_now
from waterfall.platform.permissions import ALL_PROJECTS_READ, PROJECT_CONSULTATIONS
from waterfall.platform.tasks import pending_task

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.indicators.interface import Document
    from waterfall.core.portfolio.interface import ResolvedScope
    from waterfall.platform.cache import IndicatorsCache
    from waterfall.platform.database import Database

STATES = ("in_progress", "pricing")
"""The states asked of every view: those the list counts three hundred projects with."""
_MILLISECOND = 1000
_SCANNED = 1000
# How long the day is said warmed, in seconds: longer than the part plays.
_HELD = 14_400
# How long a warming the worker had started is waited for at most, in seconds.
_WAITED = 300

type View = Callable[[Session, PortfolioAsked, PortfolioReading, Viewer], Document]


def _projects(
    session: Session, asked: PortfolioAsked, reading: PortfolioReading, viewer: Viewer
) -> Document:
    listing = PortfolioListing(limit=DEFAULT_LIMIT, offset=0)
    return read_portfolio_projects(session, asked, listing, reading, viewer)


def _value(
    session: Session, asked: PortfolioAsked, reading: PortfolioReading, _viewer: Viewer
) -> Document:
    return read_portfolio_value(session, asked, reading)


def _workload(
    session: Session, asked: PortfolioAsked, reading: PortfolioReading, _viewer: Viewer
) -> Document:
    return read_portfolio_workload(
        session,
        asked,
        reading,
        horizon_months=DEFAULT_HORIZON,
        under_load_threshold=Decimal(DEFAULT_THRESHOLD),
    )


def _performance(
    session: Session, asked: PortfolioAsked, reading: PortfolioReading, _viewer: Viewer
) -> Document:
    return read_portfolio_performance(session, asked, reading)


def _cost_structure(
    session: Session, asked: PortfolioAsked, reading: PortfolioReading, _viewer: Viewer
) -> Document:
    return read_portfolio_cost_structure(session, asked, reading)


def _cost_curve(
    session: Session, asked: PortfolioAsked, reading: PortfolioReading, _viewer: Viewer
) -> Document:
    return read_portfolio_cost_curve(
        session, asked, reading, horizon_months=DEFAULT_HORIZON, payment_delays=False
    )


VIEWS: tuple[tuple[str, View], ...] = (
    ("getPortfolioProjects", _projects),
    ("getPortfolioValue", _value),
    ("getPortfolioWorkload", _workload),
    ("getPortfolioPerformance", _performance),
    ("getPortfolioCostStructure", _cost_structure),
    ("getPortfolioRisks", read_portfolio_risks),
    ("getPortfolioCostCurve", _cost_curve),
    ("getPortfolioPilotHealth", read_pilot_health),
)
"""The eight views, by their operation, each as its route calls the core."""


@dataclass(frozen=True, slots=True)
class Read:
    """One read: its duration, in seconds, its statements and the projects it counts."""

    seconds: float
    statements: int
    projects: int


class _Keyed(Protocol):
    """The part of the client of Redis that lists keys, which its stubs leave untyped."""

    def scan_iter(self, *, match: str, count: int) -> Iterator[bytes | str]: ...


def _keys(cache: IndicatorsCache) -> list[bytes | str]:
    """Give the keys of the entries of the cache of the indicators, and no other of its Redis."""
    return list(cast("_Keyed", cache.client).scan_iter(match=f"{PREFIX}*", count=_SCANNED))


def _clear(cache: IndicatorsCache) -> None:
    keys = _keys(cache)
    if keys:
        cache.client.delete(*keys)


def _read(database: Database, view: View, viewer: Viewer, cache: IndicatorsCache) -> Read:
    with counting_statements(database) as statements:
        started = perf_counter()
        with database.transaction() as session:
            reading = PortfolioReading(utc_now(), cache)
            answer = view(session, PortfolioAsked(states=STATES), reading, viewer)
        seconds = perf_counter() - started
    return Read(seconds, statements.count, answer["scope"]["project_count"])


def _figures(heat: str, reads: Sequence[Read]) -> dict[str, Scalar]:
    summary = summarise([each.seconds for each in reads])
    return {
        f"{heat}_ms": round(summary.median * _MILLISECOND, 1),
        f"{heat}_worst_ms": round(summary.worst * _MILLISECOND, 1),
        f"{heat}_statements": max(each.statements for each in reads),
    }


@dataclass(frozen=True, slots=True)
class Bench:
    """What every measure of the part plays on: the set, who reads, the cache, the runs."""

    database: Database
    viewer: Viewer
    cache: IndicatorsCache
    runs: int


def _view_row(bench: Bench, operation: str, view: View) -> dict[str, Scalar]:
    once = partial(_read, bench.database, view, bench.viewer, bench.cache)
    _clear(bench.cache)
    once()
    cold: list[Read] = []
    for _ in range(bench.runs):
        _clear(bench.cache)
        cold.append(once())
    entries = len(_keys(bench.cache))
    if cold[0].projects and not entries:
        message = f"{operation} left no entry in the cache: does the Redis of the platform answer?"
        raise MeasureError(message)
    hot = [once() for _ in range(bench.runs)]
    return {
        "view": operation,
        "projects": cold[0].projects,
        "entries": entries,
        **_figures("cold", cold),
        **_figures("hot", hot),
    }


type Lecture = Callable[[Session, ResolvedScope, PortfolioReading], None]


def _fingerprints(session: Session, resolved: ResolvedScope, reading: PortfolioReading) -> None:
    documents_of(session, resolved, reading)


def _indicators(session: Session, resolved: ResolvedScope, reading: PortfolioReading) -> None:
    for project_id, retained in resolved.projects.items():
        if retained.revision_id is not None and retained.state == "in_progress":
            day = day_reading_of(session, project_id, retained.revision_id, reading.at)
            day_indicators(session, day, (PROJECT,), reading.cache)


def _coverage(session: Session, resolved: ResolvedScope, _reading: PortfolioReading) -> None:
    coverages_of(session, resolved, {})


def _contributing(project_states: Sequence[str], resolved: ResolvedScope) -> list[UUID]:
    return [
        project_id
        for project_id, each in resolved.projects.items()
        if each.revision_id is not None and each.state in project_states
    ]


LECTURES: tuple[tuple[str, Lecture, tuple[str, ...]], ...] = (
    ("fingerprint and cached documents of the contributions (#4165)", _fingerprints, STATES),
    ("indicators of the performance (#4177)", _indicators, ("in_progress",)),
    ("coverage of the risks (#4313)", _coverage, ("in_progress",)),
)
"""The lectures made project by project, each with the states of the projects it reads."""


def _lecture_row(
    bench: Bench, name: str, lecture: Lecture, states: Sequence[str]
) -> dict[str, Scalar]:
    """Time a lecture over the projects of the scope, the scope resolved apart, its entries hot."""
    reads: list[Read] = []
    # The first pass keeps the entries and warms the statements: it is not counted.
    for _ in range(bench.runs + 1):
        with bench.database.transaction() as session:
            reading = PortfolioReading(utc_now(), bench.cache)
            resolved = resolve_scope(
                session,
                PortfolioAsked(states=STATES),
                reading.at,
                counted=frozenset(STATES),
                period=None,
            )
            with counting_statements(bench.database) as statements:
                started = perf_counter()
                lecture(session, resolved, reading)
                seconds = perf_counter() - started
        projects = len(_contributing(states, resolved))
        reads.append(Read(seconds, statements.count, projects))
    counted = reads[1:]
    projects = counted[0].projects
    statements_read = max(each.statements for each in counted)
    return {
        "lecture": name,
        "projects": projects,
        **_figures("hot", counted),
        "statements_per_project": round(statements_read / projects, 2) if projects else 0.0,
    }


_VIEW_NOTE = (
    "each view read by the core, without the guards, the query, the render and the transfer"
)
_CACHE_NOTE = (
    "cold: the entries of the cache of the indicators deleted before each read; hot: kept. The "
    "cache of PostgreSQL is warm in both"
)
_LECTURE_NOTE = (
    "each lecture alone, hot, the scope resolved apart; its statements include those a reading "
    "makes once, whatever its projects"
)
_FINGERPRINT_NOTE = (
    "the duration of #4165 holds the fingerprint, the exchange with Redis and the parsing of the "
    "JSON of the documents it reads"
)

_WARMING_NOTE = (
    "the entries deleted, then written by warm_day, in every state a view counts, then each view "
    "read once, in this order; without the queue, nor the wait for the worker"
)


def _hold_the_warming(database: Database, cache: IndicatorsCache) -> None:
    """Say the day warmed, so that the worker deposits no warming while the part plays.

    One it started before — at its own start, the set just restored — writes its key as it ends:
    it is waited for, then the day said warmed again.
    """
    day = current_day(utc_now())
    keep_warmed(cache.client, day, _HELD)
    deadline = perf_counter() + _WAITED
    while perf_counter() < deadline:
        with database.transaction() as session:
            if pending_task(session, "portfolio_warm") is None:
                break
        sleep(1)
    keep_warmed(cache.client, day, _HELD)


def _warming(bench: Bench) -> Measure:
    """Time the warming on an empty cache, then the first read of each view after it.

    ``runs`` times after one pass that is not counted, as the other reads.
    """
    warmings: list[Read] = []
    firsts: dict[str, list[Read]] = {operation: [] for operation, _ in VIEWS}
    refreshing = RefreshingCache(bench.cache.client, bench.cache.ttl)
    for _ in range(bench.runs + 1):
        _clear(bench.cache)
        with counting_statements(bench.database) as statements:
            started = perf_counter()
            with (
                bench.database.transaction() as session,
                frozen_reading(session) as frozen,
            ):
                projects = warm_day(frozen, refreshing, utc_now())
            seconds = perf_counter() - started
        warmings.append(Read(seconds, statements.count, projects))
        for operation, view in VIEWS:
            firsts[operation].append(_read(bench.database, view, bench.viewer, bench.cache))
    facts: dict[str, Scalar] = {
        "projects": warmings[0].projects,
        **_figures("warming", warmings[1:]),
    }
    rows = tuple(
        {"view": operation, "projects": reads[0].projects, **_figures("first", reads[1:])}
        for operation, reads in firsts.items()
    )
    return Measure("portfolio warmed", facts=facts, rows=rows, notes=(_WARMING_NOTE,))


def _counts_note(views: Sequence[dict[str, Scalar]], lectures: Sequence[dict[str, Scalar]]) -> str:
    """Say how many projects each view and lecture counts, which its duration holds for."""
    counts = [(str(row["view"]), int(row["projects"] or 0)) for row in views]
    counts += [(str(row["lecture"]), int(row["projects"] or 0)) for row in lectures]
    scope = max(count for _, count in counts)
    said = ", ".join(f"{name} {count}" for name, count in counts)
    short = [name for name, count in counts if count < scope]
    held = (
        f"those of {', '.join(short)} count fewer than {scope}: their durations do not hold for "
        f"{scope} projects"
        if short
        else f"all count {scope}"
    )
    return f"projects counted: {said}; {held}"


def measure_portfolio(
    database: Database, manager_id: UUID, cache: IndicatorsCache, runs: int
) -> tuple[Measure, ...]:
    """Measure the eight views, cold and hot, the lectures made project by project, the warming."""
    # An account that opens every project, so that the list and the signals name them as they do
    # for a manager of the portfolio.
    viewer = Viewer(manager_id, (*PROJECT_CONSULTATIONS, ALL_PROJECTS_READ))
    bench = Bench(database, viewer, cache, runs)
    _hold_the_warming(database, cache)
    try:
        views = tuple(_view_row(bench, operation, view) for operation, view in VIEWS)
        lectures = tuple(
            _lecture_row(bench, name, lecture, states) for name, lecture, states in LECTURES
        )
        warming = _warming(bench)
    finally:
        _clear(cache)
        forget_warmed(cache.client)
    facts: dict[str, Scalar] = {"states": ",".join(STATES), "runs": runs}
    counts = _counts_note(views, lectures)
    return (
        Measure(
            "portfolio views", facts=facts, rows=views, notes=(_VIEW_NOTE, _CACHE_NOTE, counts)
        ),
        Measure(
            "portfolio lectures by project",
            rows=lectures,
            notes=(_LECTURE_NOTE, _FINGERPRINT_NOTE),
        ),
        warming,
    )
