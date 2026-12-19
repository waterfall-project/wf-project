# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The parts of the tests of the back and the order each runs them in (#5155, back.yml).

No requirement of the specification speaks of how the chain cuts its tests or how long they take:
these tests cite the story of the lot that tuned them, US-3460 (US-3460b).
"""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, NamedTuple, cast

import pytest
from sharding import heavy as is_heavy
from sharding import in_order, part_of, processes, reports_of, slices, slow_warnings
from witness_template import TEST_DATABASE_VARIABLE
from xdist.scheduler.worksteal import WorkStealingScheduling

if TYPE_CHECKING:
    from xdist.workermanage import WorkerController

pytestmark = pytest.mark.story("US-3460")

BACK = Path(__file__).parent.parent
PARTS = 7
WORKERS = 4
# The seconds a collection of the real tests may take: some ten seconds on a workstation.
COLLECTION_TIMEOUT = 180


class Item(NamedTuple):
    """A test as the order sees it: its name, whether it is heavy, whether it is on the witness."""

    name: str
    heavy: bool = False
    witnessed: bool = False


def on_the_witness(item: Item) -> bool:
    return item.witnessed


def heavy(item: Item) -> bool:
    return item.heavy


def kind(item: Item) -> tuple[bool, bool]:
    return item.heavy, item.witnessed


def names(items: list[Item]) -> list[str]:
    return [item.name for item in items]


def test_the_parts_are_one_test_in_n_and_hold_every_test_once() -> None:
    items = [f"t{number}" for number in range(11)]
    taken = [part_of(items, part, 4) for part in range(1, 5)]
    assert taken[1][0] == ["t1", "t5", "t9"]
    assert sorted(name for kept, _ in taken for name in kept) == sorted(items)
    assert all(sorted(kept + left) == sorted(items) for kept, left in taken)
    assert part_of([], 1, 4) == ([], [])


def test_each_kind_is_counted_apart_and_spread_to_within_one() -> None:
    items = [
        Item(f"t{number}", heavy=number < 7, witnessed=number in {1, 3, 5, 8, 9})
        for number in range(20)
    ]
    taken = [part_of(items, part, 3, kind)[0] for part in range(1, 4)]
    for each in ((True, False), (True, True), (False, True), (False, False)):
        counts = [sum(kind(item) == each for item in kept) for kept in taken]
        assert max(counts) - min(counts) <= 1
    # Seven heavy tests, three of them on the witness: one on it in each part.
    assert [sum(item.heavy and item.witnessed for item in kept) for kept in taken] == [1, 1, 1]
    assert sorted(names([item for kept in taken for item in kept])) == sorted(names(items))
    assert names(taken[0]) == sorted(names(taken[0]), key=lambda name: int(name[1:]))


class Node:
    """A process of pytest-xdist as its scheduler sees it: the tests sent to it, then stolen."""

    def __init__(self, name: str) -> None:
        self.gateway = SimpleNamespace(id=name)
        self.shutting_down = False
        self.sent: list[int] = []
        self.stolen: list[int] = []

    def send_runtest_some(self, indices: list[int]) -> None:
        self.sent += indices

    def send_steal(self, indices: list[int]) -> None:
        self.stolen = indices

    def shutdown(self) -> None:
        self.shutting_down = True


def test_the_slices_are_those_pytest_xdist_hands_its_processes_at_the_start() -> None:
    for count, workers in ((10, 4), (1239, 4), (7, 3), (3, 4), (16, 8)):
        config = SimpleNamespace(getvalue={"tx": [f"{workers}*popen"]}.get)
        scheduler = WorkStealingScheduling(cast("pytest.Config", config))
        nodes = [Node(f"gw{rank}") for rank in range(workers)]
        for node in nodes:
            scheduler.add_node(cast("WorkerController", node))
            scheduler.add_node_collection(
                cast("WorkerController", node), [f"t{index}" for index in range(count)]
            )
        scheduler.schedule()
        assert [node.sent for node in nodes] == [list(each) for each in slices(count, workers)]


def test_the_heavy_tests_take_the_heads_and_the_middles_of_the_slices() -> None:
    items = [Item(f"t{number}") for number in range(16)]
    items[5] = Item("h1", heavy=True)
    items[11] = Item("w1", heavy=True, witnessed=True)
    items[7] = Item("h2", heavy=True)
    items[2] = Item("w2", heavy=True, witnessed=True)
    ordered = names(in_order(items, on_the_witness, heavy, 4))
    # Four processes, slices of four tests: the heavy tests off the witness at the heads of the
    # first slices, in the order of the collection, those on it at the middles of the last ones.
    assert [ordered[0], ordered[4], ordered[14], ordered[10]] == ["h1", "h2", "w2", "w1"]
    assert [ordered.index(name) // 4 for name in ("h1", "h2", "w1", "w2")] == [0, 1, 2, 3]


def test_the_other_tests_keep_their_order_those_on_the_witness_last() -> None:
    items = [
        Item("w1", witnessed=True),
        Item("a"),
        Item("hw", heavy=True, witnessed=True),
        Item("b"),
        Item("c"),
    ]
    assert names(in_order(items, on_the_witness, heavy, 1)) == ["a", "b", "hw", "c", "w1"]


def test_the_order_loses_and_adds_no_test_whatever_the_processes() -> None:
    items = [
        Item(f"t{number}", heavy=number % 3 == 0, witnessed=number % 4 == 0) for number in range(23)
    ]
    for workers in (0, 1, 2, 5, 23, 40):
        assert sorted(names(in_order(items, on_the_witness, heavy, workers))) == sorted(
            names(items)
        )
    assert in_order([], on_the_witness, heavy, 3) == []


def test_more_heavy_tests_than_places_still_lose_none() -> None:
    items = [Item(f"h{number}", heavy=True, witnessed=number % 2 == 0) for number in range(5)]
    assert sorted(names(in_order(items, on_the_witness, heavy, 4))) == sorted(names(items))


def run_environment(order: Path) -> dict[str, str]:
    """Give the environment of a run of the real tests: ``PYTHONPATH`` extended, not replaced."""
    environment = dict(os.environ)
    environment.pop(TEST_DATABASE_VARIABLE, None)
    given = environment.get("PYTHONPATH")
    return environment | {
        "PYTHONPATH": os.pathsep.join([str(BACK / "tests"), *([given] if given else [])]),
        "WATERFALL_ORDER_FILE": str(order),
    }


def pytest_run(*arguments: str, order: Path) -> subprocess.CompletedProcess[str]:
    """Run pytest on the tests of the back with ``order_report``, which writes to ``order``.

    Without the database of the tests: the run loads no template of the witness, and runs nothing.
    """
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-p",
            "order_report",
            *arguments,
        ],
        cwd=BACK,
        capture_output=True,
        text=True,
        timeout=COLLECTION_TIMEOUT,
        check=False,
        env=run_environment(order),
    )


def test_a_test_that_loads_the_witness_itself_is_heavy_marked_or_not() -> None:
    # #6530: a migration test on the loaded witness took 160 seconds of setup in a part unmarked.
    def test(fixtures: list[str], marked: bool) -> pytest.Item:
        def marker(_name: str) -> object | None:
            return object() if marked else None

        return cast(
            "pytest.Item",
            SimpleNamespace(fixturenames=fixtures, get_closest_marker=marker),
        )

    assert is_heavy(test(["database", "witness_loaded"], marked=False))
    assert is_heavy(test(["database"], marked=True))
    assert not is_heavy(test(["database", "witness"], marked=False))


def test_the_parts_of_the_real_list_hold_every_test_once_and_place_the_heavy_ones(
    tmp_path: Path,
) -> None:
    """Collect the real tests once, then cut the seven parts and order each for four processes.

    One part is run under pytest-xdist besides, by two processes: the order its first process
    computed, with the count the controller handed it, is the one computed here (#5155).
    """
    listed, ordered = tmp_path / "listed", tmp_path / "ordered"
    collection = pytest_run("--collect-only", order=listed)
    assert collection.returncode == 0, collection.stdout[-2000:]
    complete = [line for line in collection.stdout.splitlines() if "::" in line]
    # The list is written before any test is deselected: those the run collected, in its order.
    kept = set(complete)
    items = [
        Item(name, heavy=marked == "1", witnessed=witnessed == "1")
        for name, marked, witnessed in (
            line.split("\t") for line in listed.read_text(encoding="utf-8").splitlines()
        )
        if name in kept
    ]
    assert sorted(names(items)) == sorted(complete)
    parts = [part_of(items, part, PARTS, kind)[0] for part in range(1, PARTS + 1)]
    union = [name for part in parts for name in names(part)]
    assert sorted(union) == sorted(complete)
    for each in ((True, False), (True, True)):
        counts = [sum(kind(item) == each for item in part) for part in parts]
        assert sum(counts) > 0
        assert max(counts) - min(counts) <= 1
    for part in parts:
        order = in_order(part, on_the_witness, heavy, WORKERS)
        cut = slices(len(order), WORKERS)
        off = [place for place, item in enumerate(order) if kind(item) == (True, False)]
        on = [place for place, item in enumerate(order) if kind(item) == (True, True)]
        assert len(off) + len(on) <= WORKERS
        assert off == [cut[rank].start for rank in range(len(off))]
        # After half a part (template loaded): at the middle of a slice of the second half.
        assert all(place >= len(order) // 2 for place in on)
        assert all(
            any(place == each.start + len(each) // 2 for each in cut[WORKERS // 2 :])
            for place in on
        )
    run = pytest_run("-n", "2", "--shard", f"1/{PARTS}", order=ordered)
    # Exit code 5: no test was run, as ``order_report`` leaves none.
    assert run.returncode == 5, run.stdout[-2000:]
    assert ordered.read_text(encoding="utf-8").splitlines() == names(
        in_order(parts[0], on_the_witness, heavy, 2)
    )


def test_the_processes_are_counted_as_the_controller_handed_them_to_the_one_that_collects() -> None:
    """Under pytest-xdist only a process collects, and its ``-n`` is reset: read ``workercount``."""

    class Configured:
        def __init__(self, **given: object) -> None:
            self.option = SimpleNamespace(numprocesses=None)
            for name, value in given.items():
                setattr(self, name, value)

    assert processes(cast("pytest.Config", Configured(workerinput={"workercount": 4}))) == 4
    assert processes(cast("pytest.Config", Configured())) == 1
    assert processes(cast("pytest.Config", Configured(workerinput={}))) == 1
    assert processes(cast("pytest.Config", Configured(workerinput={"workercount": 0}))) == 1


def test_the_heavy_tests_off_the_witness_start_the_slices_cut_as_pytest_xdist_cuts_them() -> None:
    """With L not a multiple of W the slices differ in size: the k-th heavy test starts slice k."""
    for count, workers in ((18, 4), (23, 4), (10, 3), (1239, 4), (30, 8)):
        items = [Item(f"t{number}", heavy=number < workers) for number in range(count)]
        ordered = in_order(items, on_the_witness, heavy, workers)
        starts = [each.start for each in slices(count, workers)]
        assert [place for place, item in enumerate(ordered) if item.heavy] == starts


def test_the_heavy_tests_on_the_witness_start_after_half_a_part_whatever_their_rank() -> None:
    """Bound the place of each, for the first as for the fourth, over parts of every length."""
    for count, workers in (
        (18, 4),
        (23, 4),
        (100, 4),
        (40, 2),
        (17, 1),
        (30, 8),
        (10, 3),
        (200, 3),
        (23, 5),
        (18, 5),
        (30, 6),
    ):
        for heavies in range(1, min(workers, 4) + 1):
            items = [
                Item(f"t{number}", heavy=number < heavies, witnessed=True)
                for number in range(count)
            ]
            ordered = in_order(items, on_the_witness, heavy, workers)
            places = [place for place, item in enumerate(ordered) if item.heavy]
            assert len(places) == heavies
            assert min(places) >= count // 2
            # One per slice of the second half while it has the slices for them.
            late = (workers + 1) // 2
            if heavies <= late:
                cut = slices(count, workers)[workers - late :]
                held = [
                    next(rank for rank, each in enumerate(cut) if place in each) for place in places
                ]
                assert len(set(held)) == heavies
            else:
                # More than the last half has slices: it holds them all, one at least each.
                cut = slices(count, workers)[workers - late :]
                held = {rank for place in places for rank, each in enumerate(cut) if place in each}
                assert len(held) == late


def test_the_heavy_tests_of_the_real_list_start_after_the_template_whatever_the_part() -> None:
    """Over the real heavy tests, spread as the parts spread them: none starts in the first half."""
    heavies = [Item(f"h{number}", heavy=True, witnessed=number % 2 == 0) for number in range(17)]
    for part in range(1, PARTS + 1):
        kept = part_of(heavies, part, PARTS, kind)[0]
        items = [*kept, *(Item(f"t{number}") for number in range(200))]
        for workers in (WORKERS, 3, 5, 6):
            ordered = in_order(items, on_the_witness, heavy, workers)
            assert all(
                place >= len(ordered) // 2
                for place, item in enumerate(ordered)
                if item.heavy and item.witnessed
            )


FAKE_TESTS = """\
import time

import pytest


def test_slow_unmarked():
    time.sleep(0.3)


@pytest.mark.heavy
def test_slow_marked():
    time.sleep(0.3)


def test_quick():
    pass


@pytest.fixture
def loaded():
    time.sleep(0.12)


def test_slow_between_setup_and_call(loaded):
    time.sleep(0.12)
"""

FAKE_CONFTEST = """\
from sharding import reports_of, slow_warnings


def pytest_configure(config):
    config.addinivalue_line("markers", "heavy: slow")


def pytest_terminal_summary(terminalreporter):
    for line in slow_warnings(reports_of(terminalreporter.stats), 0.2):
        terminalreporter.write_line(line)
"""


def test_the_name_of_a_slow_test_is_escaped_for_a_workflow_command() -> None:
    """``%``, CR and LF would end or cut the annotation of GitHub: they are escaped."""
    report = SimpleNamespace(nodeid="t.py::t[a%b\r\nc]", duration=5.0, keywords={})
    (line,) = slow_warnings(cast("list[pytest.TestReport]", [report]), 1)
    assert "t.py::t[a%25b%0D%0Ac]" in line
    assert "\n" not in line
    assert "\r" not in line


def test_the_reports_are_those_of_tests_with_a_duration() -> None:
    """The real hook picks them with ``reports_of``: a report without ``when`` is left out."""
    test = SimpleNamespace(when="call", duration=1.0)
    stats = {"passed": [test, SimpleNamespace(duration=1.0)], "": [SimpleNamespace(when="x")]}
    assert reports_of(stats) == [test]


def test_a_slow_test_not_marked_heavy_is_annotated_and_the_run_still_passes(tmp_path: Path) -> None:
    (tmp_path / "test_fake.py").write_text(FAKE_TESTS, encoding="utf-8")
    (tmp_path / "conftest.py").write_text(FAKE_CONFTEST, encoding="utf-8")
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--rootdir",
            str(tmp_path),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=COLLECTION_TIMEOUT,
        check=False,
        env=dict(os.environ) | {"PYTHONPATH": str(BACK / "tests")},
    )
    assert run.returncode == 0, run.stdout[-2000:]
    warnings = [line for line in run.stdout.splitlines() if line.startswith("::warning")]
    assert len(warnings) == 2
    assert "test_fake.py::test_slow_unmarked" in warnings[0]
    assert "test_fake.py::test_slow_between_setup_and_call" in warnings[1]
    assert "test_slow_marked" not in run.stdout.replace("test_fake.py::test_slow_marked", "")


def test_a_pythonpath_already_set_is_extended_not_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run of the real tests keeps the ``PYTHONPATH`` the environment gave it (#5218)."""
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    paths = run_environment(tmp_path / "order")["PYTHONPATH"].split(os.pathsep)
    assert paths == [str(BACK / "tests"), str(tmp_path)]
    monkeypatch.delenv("PYTHONPATH")
    assert run_environment(tmp_path / "order")["PYTHONPATH"] == str(BACK / "tests")
