# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the chain spreads the tests of the back over its parts, and the order each part runs them in.

A part is the i-th of N of the tests, one in N in the order of their collection, each kind counted
apart (``--shard i/N``, back.yml): the tests on the witness, and the heavy ones off it and on it,
are spread over all the parts to within one. A test marked ``heavy`` loads a platform of its own,
two to five minutes on a runner of the chain, or reads a workbook at the bounds whole, near a
minute, or takes more than a minute, the threshold of the warning below (#5166). pytest-xdist
(``--dist worksteal``) hands each of its W processes a contiguous slice of the part, cut as it cuts
them (``slices``: each in turn takes the tests left divided by the processes left, so the slices do
not shrink and L, not a multiple of W, leaves the longest at the end), and steals from the tail of
the longest, never its head.

The rule: a heavy test off the witness takes the head of a slice, the k-th that of slice k modulo W,
from the first: it starts at once, while the template of the witness loads. A heavy test on the
witness waits for the template before its own work, such as loading its own platform, and its
timeout counts the wait (two to five minutes): it takes the middle of a slice of the second half of
the part only, the last ceil(W/2) slices, the k-th the one of slice W - 1 - k modulo ceil(W/2)
counted from the last; so it never starts before half a part in, whatever its rank (#5232), and,
early enough in its slice, leaves the other processes the tail to steal. The middle is never before
the middle of the part (``len(items) // 2``), whatever W. Off the witness, with no more heavy tests
than processes, each process holds one at most; on it, up to ceil(W/2) heavy tests, each in a slice
of its own. None of them ends a part.

Placed at the heads, the heavy tests on the witness waited there for the template, loading beside
the others: four of them passed their eight minutes in a run of the chain (run 46180950686). Left
where their files put them, the heavy tests ended a part, two minutes alone with the other
processes idle (#5155). W is the count each process of pytest-xdist is handed (``processes``), once
``--maxprocesses`` is applied. The other tests keep the order of the collection, those on the
witness last, while it loads.

In a part of the chain only the first process starts before the template is loaded
(``pytest_runtestloop``, conftest.py, US-5370): the heavy test at the head of its slice runs beside
the loading, those of the others after it.

A test of more than a minute that is not marked ``heavy`` is told at the end of the run
(``slow_unmarked``, #5166): the mark is read by a person, not set from a fixture.
"""

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Mapping, Sequence

    import pytest

# The fixtures whose tests are given a copy of the template.
ON_THE_WITNESS = ("witness", "witness_logged")
# The fixture whose tests load the witness in the test itself, over two minutes (#6530).
LOADS_THE_WITNESS = "witness_loaded"


def heavy(item: pytest.Item) -> bool:
    """Tell whether a test is heavy: marked so, or loading the witness itself (``witness_loaded``).

    It loads a platform of its own, over a minute, or reads a workbook at the bounds whole, near a
    minute, or takes more than a minute (``SLOW_SECONDS``, #5166): the three uses of the mark, as
    in pyproject.toml. A test that asks for ``witness_loaded`` is heavy marked or not: a migration
    test that forgot the mark ended a part past its delay (#6530).
    """
    names = cast("list[str]", getattr(item, "fixturenames", []))
    return item.get_closest_marker("heavy") is not None or LOADS_THE_WITNESS in names


def on_the_witness(item: pytest.Item) -> bool:
    """Tell whether a test is given a copy of the template of the witness."""
    names = cast("list[str]", getattr(item, "fixturenames", []))
    return any(name in names for name in ON_THE_WITNESS)


def kind(item: pytest.Item) -> tuple[bool, bool]:
    """Give the kind a test is counted by when the parts are cut: heavy, on the witness."""
    return heavy(item), on_the_witness(item)


def part_of[T](
    items: Sequence[T], part: int, parts: int, kind: Callable[[T], Hashable] = lambda _: None
) -> tuple[list[T], list[T]]:
    """Split the items into those of the part ``part`` of ``parts``, and the rest.

    One item in N of each kind, in the order of the collection: the heavy tests, few, are spread
    evenly over the parts, which one in N of all the items would not do. Both lists keep the order
    of the collection.
    """
    seen: dict[Hashable, int] = {}
    kept: list[T] = []
    left: list[T] = []
    for item in items:
        key = kind(item)
        (kept if seen.get(key, 0) % parts == part - 1 else left).append(item)
        seen[key] = seen.get(key, 0) + 1
    return kept, left


def processes(config: object) -> int:
    """Count the processes of pytest-xdist this run spreads its tests over: 1 without it.

    Only its processes collect, and each reads the count the controller handed it
    (``workerinput["workercount"]``), once ``--maxprocesses`` and ``auto`` are applied: ``-n`` is
    reset to nothing in them, so it says nothing there. Every process computes the same order.
    """
    given = cast("dict[str, object] | None", getattr(config, "workerinput", None))
    count = given.get("workercount") if given is not None else None
    return count if isinstance(count, int) and count > 0 else 1


def slices(count: int, workers: int) -> list[range]:
    """Cut ``count`` tests into the slices pytest-xdist hands ``workers`` processes at the start.

    As ``WorkStealingScheduling.check_schedule`` does: each in turn takes the tests left, divided
    by the processes left.
    """
    workers = max(1, workers)
    cut: list[range] = []
    start = 0
    for rank in range(workers):
        size = (count - start) // (workers - rank)
        cut.append(range(start, start + size))
        start += size
    return cut


def in_order[T](
    items: Sequence[T],
    on_the_witness: Callable[[T], bool],
    heavy: Callable[[T], bool],
    workers: int = 1,
) -> list[T]:
    """Put the heavy tests in the slices of ``workers`` processes, the others around them.

    Off the witness, the k-th takes the head of the slice k modulo W; on it, the middle of the slice
    W - 1 - k modulo ceil(W/2), among the last ceil(W/2) slices, but never before the middle of the
    part; the next ones in a slice the places that follow (module docstring). The others keep the
    order of the collection, those off the witness before those on it. The result depends on the
    items and ``workers`` alone: every process of pytest-xdist computes the same one.
    """
    workers = max(1, workers)
    cut = slices(len(items), workers)
    off = [item for item in items if heavy(item) and not on_the_witness(item)]
    on = [item for item in items if heavy(item) and on_the_witness(item)]
    late = (workers + 1) // 2
    heads = [cut[rank % workers].start + rank // workers for rank in range(len(off))]
    middles = [
        max(
            cut[workers - 1 - rank % late].start + len(cut[workers - 1 - rank % late]) // 2,
            len(items) // 2,
        )
        + rank // late
        for rank in range(len(on))
    ]
    light = [item for item in items if not heavy(item)]
    ordered = [item for item in light if not on_the_witness(item)] + [
        item for item in light if on_the_witness(item)
    ]
    placed: dict[int, T] = {}
    for position, item in zip(heads + middles, off + on, strict=True):
        place = position % len(items)
        while place in placed:
            place = (place + 1) % len(items)
        placed[place] = item
    rest = iter(ordered)
    return [placed[index] if index in placed else next(rest) for index in range(len(items))]


SLOW_SECONDS = 60


def slow_unmarked(
    reports: Sequence[pytest.TestReport], limit: float = SLOW_SECONDS
) -> list[tuple[str, float]]:
    """Give the tests not marked ``heavy`` that took more than ``limit`` seconds, longest first.

    A test takes its setup, its call and its teardown together: loading a platform is mostly setup.
    """
    seconds: dict[str, float] = {}
    marked: set[str] = set()
    for report in reports:
        seconds[report.nodeid] = seconds.get(report.nodeid, 0.0) + report.duration
        if "heavy" in report.keywords:
            marked.add(report.nodeid)
    slow = [(name, took) for name, took in seconds.items() if took > limit and name not in marked]
    return sorted(slow, key=lambda each: (-each[1], each[0]))


def reports_of(stats: Mapping[str, Sequence[object]]) -> list[pytest.TestReport]:
    """Pick the reports of tests, with a duration, out of the ``stats`` of the terminal reporter."""
    return [
        cast("pytest.TestReport", report)
        for each in stats.values()
        for report in each
        if hasattr(report, "when") and hasattr(report, "duration")
    ]


def escaped(name: str) -> str:
    """Escape a text for the message of a workflow command of GitHub (``%``, CR, LF)."""
    return name.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def slow_warnings(reports: Sequence[pytest.TestReport], limit: float = SLOW_SECONDS) -> list[str]:
    """Write a ``::warning`` annotation of GitHub for each slow test not marked ``heavy``."""
    return [
        f"::warning title=Slow test not marked heavy::{escaped(name)} took {seconds:.0f} s "
        f"(over {limit:g} s): mark it @pytest.mark.heavy"
        for name, seconds in slow_unmarked(reports, limit)
    ]
