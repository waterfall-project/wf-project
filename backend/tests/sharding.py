# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the chain spreads the tests of the back over its parts, and the order each part runs them in.

A part is the i-th of N of the tests, one in N in the order of their collection, each kind counted
apart (``--shard i/N``, back.yml): the tests on the witness, and the heavy ones off it and on it,
are spread over all the parts to within one. A test marked ``heavy`` loads a platform of its own,
two to five minutes on a runner of the chain, or reads a workbook at the bounds whole, near a
minute. pytest-xdist (``--dist worksteal``) hands each of its W processes a contiguous slice of the
part, cut as it cuts them (``slices``), and steals from the tail of the longest, never its head. A
heavy test off the witness takes the head of a slice, from the first: it starts at once, while the
template of the witness loads. A heavy test on the witness takes the middle of a slice, from the
last: it waits for the template before it loads its own platform, and its timeout counts the wait;
at the middle, half a part in, the template has loaded (two to five minutes) and the test, early
enough, leaves the other processes the tail of its slice to steal. So, with no more heavy tests than
processes, each process holds one at most, and none of them ends a part.

Placed at the heads, the heavy tests on the witness waited there for the template, loading beside
the others: four of them passed their eight minutes in a run of the chain (run 46180950686). Left
where their files put them, the heavy tests ended a part, two minutes alone with the other
processes idle (#5155). W is the count each process of pytest-xdist is handed (``processes``), once
``--maxprocesses`` is applied. The other tests keep the order of the collection, those on the
witness last, while it loads.
"""

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Sequence

    import pytest

# The fixtures whose tests are given a copy of the template.
ON_THE_WITNESS = ("witness", "witness_logged")
# The fixture whose tests load the witness in the test itself, over two minutes (#6530).
LOADS_THE_WITNESS = "witness_loaded"


def heavy(item: pytest.Item) -> bool:
    """Tell whether a test is heavy: marked so, or loading the witness itself (``witness_loaded``).

    It loads a platform of its own, over a minute, or reads a workbook at the bounds whole, near a
    minute (the two uses of the mark, as in pyproject.toml). A test that asks for
    ``witness_loaded`` is heavy marked or not: a migration test that forgot the mark ended a part
    past its delay (#6530).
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
    W - 1 - k modulo W; the next ones in a slice the places that follow. The others keep the order
    of the collection, those off the witness before those on it. The result depends on the items
    and ``workers`` alone: every process of pytest-xdist computes the same one.
    """
    workers = max(1, workers)
    cut = slices(len(items), workers)
    off = [item for item in items if heavy(item) and not on_the_witness(item)]
    on = [item for item in items if heavy(item) and on_the_witness(item)]
    heads = [cut[rank % workers].start + rank // workers for rank in range(len(off))]
    middles = [
        cut[workers - 1 - rank % workers].start
        + len(cut[workers - 1 - rank % workers]) // 2
        + rank // workers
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
