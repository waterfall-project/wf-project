# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A workbook deposited is read in a process apart, under a limit of its memory (US-5100).

The opener of the exchanges has each workbook read by a process of its own, which sets
``RLIMIT_AS`` on itself to ``WATERFALL_WORKBOOK_MEMORY`` before it receives the file (EP-39, "La
lecture d'un classeur sous limite"). A workbook within the bounds of US-3190 whose reading passes
that limit is refused as the format of its import, by each of the three readers, and the process
that serves reads the next; the workbooks the measure reads at the bounds, and those of the
witness, are read under the limit by default. The end of the process apart, its silence, or what
it sends that is no value of a cell are tried by a process apart that stands in for it: whatever
ends a reading, its process apart is ended with it, and none reads the variables of the service.
"""

import ast
import json
import select
import subprocess
import sys
import time
import tracemalloc
from datetime import datetime, timedelta
from datetime import time as time_of_day
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest
from openpyxl import Workbook
from structlog.testing import capture_logs
from test_workbook_bounds import READINGS, UNREADABLE
from workbook_bombs import shared_strings

from measure.workbooks import AT_THE_BOUNDS, BOOKS, CHECKED, EXTRACTION, READ_BY, VECTORS
from measure.workbooks import read_apart as read_apart_measured
from waterfall.core.estimate.excel.reader import load_sheets
from waterfall.core.exchanges.interface import (
    DAMAGES,
    MOST_CELLS,
    MOST_COLUMNS,
    MOST_STRINGS,
    ApartWorkbook,
    WorkbookOutOfBoundsError,
    WorkbookReadingError,
    opened_workbook,
    workbook_reading,
)
from waterfall.platform.errors import UnprocessableError
from waterfall.platform.settings import (
    LEAST_WORKBOOK_MEMORY,
    MEBIBYTE,
    WORKBOOK_MEMORY,
    SettingsError,
    load_workbook_settings,
)

if TYPE_CHECKING:
    from collections.abc import Callable

MEMORY = "WATERFALL_WORKBOOK_MEMORY"
# The workbooks of the measure refused by their bounds, not by the limit: the 28 000 ``<b/>`` of 52
# attributes, past the count of the elements, and every vector at once, past the cells in cumul.
REFUSED_BY_THE_BOUNDS = frozenset({"b-of-52-attributes-in-a-font-28000", "combined"})
# The vector whose rows weigh most in the process that serves, read by a test of its own.
NUMBERS = "numbers-500-columns"
# What its rows may still grow by under the default limit, explicit: half the step of 64 MiB the
# default is rounded up by, some 3 bytes a cell of the ten million — a Python whose numbers, tuples
# or blocks grew would add as much —, so that this test says so before a workbook at the bounds is
# refused. 57.6 MiB on 2026-12-19, the rows weighing 390.4 under 448.
MARGIN = 32 * MEBIBYTE
# What the resident size of the process that serves may rise by past what its rows weigh: the
# message in flight, built, and what the allocators keep of it. The rows weighed 5.7 MiB over their
# rise on 2026-12-19, as a block counts its share of its pool to the byte above.
IN_FLIGHT = 16 * MEBIBYTE
# A process apart that stands in for the reader, on its socket as its standard input: it says it is
# ready, takes the workbook, then does what its argument says. Before all that, once started, it
# says so on its standard output, to the test that waits for it (``_starting``).
STAND_IN = """
import json, os, struct, sys, time
from multiprocessing.connection import Connection
behaviour = sys.argv[1]
connection = Connection(0)
os.write(1, b".")
def say(*message):
    connection.send_bytes(json.dumps(list(message)).encode())
match behaviour:
    case "dies-before-ready":
        sys.exit(3)
    case "sleeps-before-ready":
        time.sleep(60)
    case "says-its-tabs-first":
        say("titles", [])
        time.sleep(60)
    case "reads-nothing":
        say("ready")
        time.sleep(60)
say("ready")
connection.recv_bytes()
match behaviour:
    case "dies":
        sys.exit(3)
    case "sleeps":
        time.sleep(60)
    case "drips-a-length":
        os.write(0, b"\\x00\\x00")
        time.sleep(60)
    case "drips-a-message":
        os.write(0, struct.pack("!i", 600))
        for _ in range(600):
            os.write(0, b" ")
            time.sleep(0.1)
    case "says-it-sends-2-gib":
        os.write(0, struct.pack("!i", 2**31 - 1))
        time.sleep(60)
    case "cuts-its-message":
        connection.send_bytes(b'["titl')
    case "sends-an-int":
        connection.send_bytes(b"5")
    case "sends-empty":
        connection.send_bytes(b"[]")
    case "sends-a-pickle":
        # A memo at the index 2**28, which an unpickler would ask four GiB for.
        connection.send_bytes(b"\\x80\\x04Nr" + struct.pack("<I", 2**28) + b".")
    case "tells-its-environment":
        say("titles", sorted(os.environ))
        connection.recv_bytes()
        say("closed", 1, 1)
    case "sends-an-object":
        say("titles", ["Extraction"])
        connection.recv_bytes()
        say("rows", [[{"function": "sys.exit"}]])
    case "sends-titles-of-numbers":
        say("titles", [1])
    case "fails":
        say("failed", "KeyError: 'a bug of the reader'")
    case "sends-rows-first":
        say("rows", [])
    case "refuses-rows":
        say("titles", ["Extraction"])
        connection.recv_bytes()
        say("refused", "a row past a bound")
        say("closed", 1, 1)
    case "gives-rows-without-end":
        say("titles", ["Extraction"])
        connection.recv_bytes()
        chunk = json.dumps(["rows", [[0.5] * 500] * 131]).encode()
        while True:
            connection.send_bytes(chunk)
    case "gives-empty-rows-forever":
        say("titles", ["Extraction"])
        connection.recv_bytes()
        while True:
            say("rows", [])
    case "says-end-forever":
        say("titles", ["Extraction"])
        connection.recv_bytes()
        say("end")
        connection.recv_bytes()
        while True:
            say("end")
"""


@pytest.fixture(autouse=True)
def default_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read under the limit by default, whatever the environment of the tests says."""
    monkeypatch.delenv(MEMORY, raising=False)


def _starting(
    monkeypatch: pytest.MonkeyPatch,
    command: list[str] | None = None,
    asked: list[tuple[list[str], dict[str, str]]] | None = None,
    began: list[float] | None = None,
) -> list[subprocess.Popen[bytes]]:
    """Have the opener start its processes apart as ``command`` says, or as it does; give them.

    What the opener asks to start, its command and its environment, goes to ``asked``. With
    ``began``, ``command`` is the stand-in: it is waited for until it has started, and that moment
    goes to ``began``, where a test starts its clock. What it bounds is what the opener waits
    for from there, not the preparation of its workbook, nor the start of an interpreter, which the
    load and the measure of the coverage stretch (#7486).
    """
    processes: list[subprocess.Popen[bytes]] = []

    def popen(
        args: list[str], *, stdin: int, stdout: int, env: dict[str, str]
    ) -> subprocess.Popen[bytes]:
        if asked is not None:
            asked.append((args, env))
        process = subprocess.Popen(
            command or args,
            stdin=stdin,
            stdout=stdout if began is None else subprocess.PIPE,
            env=env,
        )
        processes.append(process)
        if began is not None:
            assert process.stdout is not None
            with process.stdout as said:
                # A guard against a stand-in that hangs, not a bound the tests try.
                if not select.select([said], [], [], 60)[0] or said.read(1) != b".":
                    process.kill()
                    process.wait()
                    pytest.fail("the stand-in did not start: it hung for 60 s or ended first")
            began.append(time.monotonic())
        return process

    starting = SimpleNamespace(
        Popen=popen, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired
    )
    monkeypatch.setattr(workbook_reading, "subprocess", starting)
    return processes


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[subprocess.Popen[bytes]]:
    """Give the processes apart the opener starts, as it starts them."""
    return _starting(monkeypatch)


def _stand_in(
    monkeypatch: pytest.MonkeyPatch, behaviour: str, began: list[float] | None = None
) -> list[subprocess.Popen[bytes]]:
    """Have the opener start the stand-in, behaving as ``behaviour`` says; give what it starts.

    With ``began``, the moment it has started goes there (``_starting``).
    """
    command = [sys.executable, "-c", STAND_IN, behaviour]
    return _starting(monkeypatch, command, began=began)


def _resident() -> int:
    """Give the resident size of this process, in bytes."""
    for line in Path("/proc/self/status").read_text(encoding="ascii").splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) * 1024
    msg = "no resident size in /proc/self/status"
    raise AssertionError(msg)


def _refusal(call: Callable[[bytes], Any], content: bytes) -> UnprocessableError:
    with pytest.raises(UnprocessableError) as raised:
        call(content)
    return raised.value


@pytest.mark.story("US-5100")
@pytest.mark.parametrize("name", list(READINGS))
def test_a_workbook_within_the_bounds_past_the_limit_is_refused_and_the_next_is_read(
    name: str, monkeypatch: pytest.MonkeyPatch, started: list[subprocess.Popen[bytes]]
) -> None:
    # « un classeur qui passe les bornes d'US-3190 et dépasse la limite est refusé ainsi », « son
    # dépassement rend le refus du format de l'import, et le processus qui sert continue » : a
    # million shared strings, at their bound, some 175 MiB of address space to the process apart,
    # refused under the least limit and read under the default.
    reading = READINGS[name]
    swollen = shared_strings(reading.base(), MOST_STRINGS)
    monkeypatch.setenv(MEMORY, str(LEAST_WORKBOOK_MEMORY))
    with capture_logs() as logs:
        refused = _refusal(reading.whole, swollen)
    assert (refused.code, dict(refused.params)) == (UNREADABLE, reading.params)
    assert isinstance(refused.__cause__, WorkbookOutOfBoundsError)
    assert f"under a limit of {LEAST_WORKBOOK_MEMORY} bytes" in str(refused.__cause__)
    assert [
        entry["limit"] for entry in logs if entry["event"] == "exchanges.workbook_memory_exceeded"
    ] == [LEAST_WORKBOOK_MEMORY]
    reading.whole(reading.base())
    monkeypatch.delenv(MEMORY)
    reading.whole(swollen)
    # None of the processes apart, refused or read, outlives its reading.
    assert len(started) >= 3
    assert all(process.poll() is not None for process in started)


@pytest.mark.story("US-5100")
@pytest.mark.parametrize("name", list(BOOKS))
def test_the_workbooks_of_the_witness_are_read_apart_under_the_default_limit(name: str) -> None:
    # « … et les classeurs du témoin et ceux de la mesure aux bornes passent » : the prototypes, the
    # exports and the extractions the measure reads, each by its reader.
    found = read_apart_measured(READ_BY[name], BOOKS[name]())
    assert found["outcome"] == "read"
    assert found["readings"] == 1


@pytest.mark.story("US-5100")
@pytest.mark.parametrize("name", [name for name in CHECKED if name not in REFUSED_BY_THE_BOUNDS])
def test_the_workbooks_the_measure_checks_at_the_bounds_are_read_under_the_default_limit(
    name: str,
) -> None:
    # The lists of ``styles.xml`` at their bounds, alone and together (``q1``, the heaviest, some
    # 292 MiB of address space), and the elements at a million.
    found = read_apart_measured("estimate", CHECKED[name]())
    assert found["outcome"] == "read"
    assert isinstance(found["address_space_mib"], float)
    assert found["address_space_mib"] * 1024 * 1024 < WORKBOOK_MEMORY


@pytest.mark.story("US-5100")
@pytest.mark.parametrize(
    "vector",
    [vector for vector in AT_THE_BOUNDS if vector not in REFUSED_BY_THE_BOUNDS | {NUMBERS}],
)
def test_each_vector_the_measure_swells_at_its_bound_is_read_under_the_default_limit(
    vector: str,
) -> None:
    # The rows and cells among them: empty ones, ten million at their bound in cumul, which the
    # process apart sends on by chunks and never holds whole.
    found = read_apart_measured("estimate", VECTORS[vector](AT_THE_BOUNDS[vector]))
    assert found["outcome"] == "read"
    assert isinstance(found["address_space_mib"], float)
    assert found["address_space_mib"] * 1024 * 1024 < WORKBOOK_MEMORY


@pytest.mark.heavy
@pytest.mark.story("US-5100")
def test_ten_million_numbers_are_read_under_the_limit_in_both_processes() -> None:
    # The heaviest rows of the measure at the bounds of US-3190: numbers on their 500 columns, up to
    # their ten million cells with those of the base. The process apart sends them by chunks; the
    # process that serves holds them whole, as the reader keeps its tabs, which ``RLIMIT_AS`` does
    # not see: weighed at what they occupy (#6832), 390.4 MiB, under the limit by ``MARGIN`` at
    # least, and its resident size rises by no more than they weigh and ``IN_FLIGHT``. Some 45 s on
    # a workstation beside the other tests of its file: heavy, so that it ends no part of the chain.
    content = VECTORS[NUMBERS](AT_THE_BOUNDS[NUMBERS])
    before = _resident()
    with capture_logs() as logs:
        sheets = load_sheets(content)
    risen = _resident() - before
    (read,) = [entry for entry in logs if entry["event"] == "exchanges.workbook_read"]
    assert sum(len(row) for _, rows in sheets for row in rows) > AT_THE_BOUNDS[NUMBERS]
    assert AT_THE_BOUNDS[NUMBERS] + 100 * MOST_COLUMNS == MOST_CELLS
    assert read["address_space"] < WORKBOOK_MEMORY
    assert risen <= read["rows"] + IN_FLIGHT
    assert read["rows"] + MARGIN <= WORKBOOK_MEMORY


def _weighed(rows: list[list[object]]) -> int:
    """Give the bytes the process that serves weighs ``rows`` at, read apart from a workbook."""
    sheet = (book := Workbook()).active
    assert sheet is not None
    for row in rows:
        sheet.append(row)
    saved = BytesIO()
    book.save(saved)
    with capture_logs() as logs, opened_workbook(saved.getvalue()) as opened:
        assert opened.bounded_rows(opened.worksheets[0].iter_rows(values_only=True))
    (read,) = [entry for entry in logs if entry["event"] == "exchanges.workbook_read"]
    return read["rows"]


@pytest.mark.story("US-5100")
def test_the_rows_given_are_weighed_at_what_they_occupy_not_what_they_ask() -> None:
    # « son dépassement rend le refus du format » holds for the memory of the container only if
    # the rows are weighed at what they occupy (#6832): a number asks 24 bytes and takes a block
    # of 32; a row of 500, 4 048 bytes and a chunk of 4 064; a text past 128 KiB, 131 144 bytes
    # for 32 767 characters past the first plane, and 33 pages, mapped. Weighed as asked, the
    # numbers were 2.1 MB.
    numbers = _weighed([[0.5 + column for column in range(500)] for _ in range(131)])
    assert numbers >= 131 * 500 * 32 + 131 * 4064
    assert _weighed([["😀" * 32_767]]) >= 33 * 4096


@pytest.mark.story("US-5100")
def test_rows_heavier_than_the_limit_are_refused_by_the_process_that_serves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # « son dépassement rend le refus du format » : past the limit in the rows it holds, the
    # process that serves refuses the reading, kills the process apart, and has held no more than
    # the limit and the chunk past it, some 3 MiB.
    processes = _stand_in(monkeypatch, "gives-rows-without-end")
    monkeypatch.setenv(MEMORY, str(LEAST_WORKBOOK_MEMORY))
    tracemalloc.start()
    try:
        with capture_logs() as logs, opened_workbook(b"PK") as opened:
            rows = opened.worksheets[0].iter_rows(values_only=True)
            with pytest.raises(WorkbookOutOfBoundsError, match="gave rows heavier than the limit"):
                opened.bounded_rows(rows)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < LEAST_WORKBOOK_MEMORY + 8 * MEBIBYTE
    assert [entry["why"] for entry in logs if entry["log_level"] == "warning"] == [
        "gave rows heavier than the limit"
    ]
    assert [process.poll() is not None for process in processes] == [True]


@pytest.mark.story("US-5100")
def test_the_dates_times_and_durations_of_a_tab_come_back_as_they_were() -> None:
    # The process apart sends JSON, which holds no date: each comes tagged, and is built again.
    sheet = (book := Workbook()).active
    assert sheet is not None
    # Naive, as a workbook holds a date: openpyxl writes none with its zone.
    instant = datetime.fromisoformat("2026-12-19T08:30:00")
    written = (instant, time_of_day(8, 30, 15), timedelta(days=1, hours=2))
    sheet.append([*written, None, True, 2, 2.5, "a"])
    sheet["C1"].number_format = "[h]:mm:ss"
    saved = BytesIO()
    book.save(saved)
    with opened_workbook(saved.getvalue()) as opened:
        rows = opened.bounded_rows(opened.worksheets[0].iter_rows(values_only=True))
    assert rows == [(*written, None, True, 2, 2.5, "a")]


def _row_of_texts(characters: int) -> bytes:
    """Give a workbook of one row, ``characters`` characters not ASCII in a hundred cells.

    Each under the 32 767 characters a cell holds, past which openpyxl cuts the text it writes.
    """
    sheet = (book := Workbook()).active
    assert sheet is not None
    sheet.append(["漢" * (characters // 100)] * 100)
    saved = BytesIO()
    book.save(saved)
    return saved.getvalue()


@pytest.mark.story("US-5100")
def test_a_row_of_texts_not_ascii_is_sent_in_utf_8_and_one_past_the_share_refused() -> None:
    # The process apart sends its rows in UTF-8 (#6833): under the default limit, a 64th of it is
    # 7 MiB, which 1.8 million characters not ASCII fit in at three bytes each, not at the six of
    # their escape. A row that weighs more than the share is refused by the process apart, out of
    # any use the formats read have.
    share = WORKBOOK_MEMORY // workbook_reading.SHARE
    with opened_workbook(_row_of_texts(share // 4)) as opened:
        (row,) = opened.bounded_rows(opened.worksheets[0].iter_rows(values_only=True))
    assert row == ("漢" * (share // 4 // 100),) * 100
    assert len(json.dumps(row)) > share > len(json.dumps(row, ensure_ascii=False).encode())
    with opened_workbook(_row_of_texts(share // 3 + 50_000)) as opened:
        rows = opened.worksheets[0].iter_rows(values_only=True)
        with pytest.raises(WorkbookOutOfBoundsError, match=f"a {workbook_reading.SHARE}th of"):
            opened.bounded_rows(rows)


@pytest.mark.story("US-5100")
def test_a_message_past_its_share_of_the_limit_is_refused_unread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A process apart taken over that says it sends 2 GiB is refused on its word, not read.
    began: list[float] = []
    processes = _stand_in(monkeypatch, "says-it-sends-2-gib", began)
    with (
        pytest.raises(WorkbookOutOfBoundsError, match=f"than a {workbook_reading.SHARE}th of"),
        opened_workbook(b"PK"),
    ):
        pass
    assert time.monotonic() - began[0] < 10
    assert [process.poll() is not None for process in processes] == [True]


@pytest.mark.story("US-5100")
def test_a_workbook_past_a_bound_is_refused_apart_with_the_refusal_of_the_bound() -> None:
    # The bounds stay, a defence in depth: the process apart refuses before the opening, and says
    # which bound.
    reading = READINGS["estimate"]
    refused = _refusal(reading.whole, shared_strings(reading.base(), MOST_STRINGS + 1))
    assert isinstance(refused.__cause__, WorkbookOutOfBoundsError)
    assert f"holds more than {MOST_STRINGS} shared strings" in str(refused.__cause__)


@pytest.mark.story("US-5100")
def test_a_process_apart_silent_past_the_delay_is_a_refusal_of_the_format(
    monkeypatch: pytest.MonkeyPatch, started: list[subprocess.Popen[bytes]]
) -> None:
    # « … sa mort ou son silence au-delà d'un délai sont un `WorkbookOutOfBoundsError` » : the
    # extraction of 18 000 lines takes the process apart some 800 ms to judge, past a delay of 50.
    monkeypatch.setattr(workbook_reading, "SILENCE", 0.05)
    with capture_logs() as logs:
        refused = _refusal(READINGS["actual_costs"].whole, BOOKS[EXTRACTION]())
    assert (refused.code, dict(refused.params)) == (UNREADABLE, READINGS["actual_costs"].params)
    assert "stayed silent" in str(refused.__cause__)
    assert [entry["why"] for entry in logs if entry["log_level"] == "warning"] == ["stayed silent"]
    assert [process.poll() is not None for process in started] == [True]


@pytest.mark.story("US-5100")
@pytest.mark.parametrize(
    ("behaviour", "delay", "raised"),
    [
        ("sleeps", "SILENCE", WorkbookOutOfBoundsError),
        ("sleeps-before-ready", "STARTUP", WorkbookReadingError),
        ("drips-a-length", "SILENCE", WorkbookOutOfBoundsError),
        ("drips-a-message", "SILENCE", WorkbookOutOfBoundsError),
        ("reads-nothing", "SILENCE", WorkbookOutOfBoundsError),
    ],
)
def test_a_process_apart_silent_is_killed_at_once_and_not_waited_for(
    behaviour: str, delay: str, raised: type[Exception], monkeypatch: pytest.MonkeyPatch
) -> None:
    # A process apart that loops on its workbook, which its limit does not bound, holds the process
    # that serves no longer than its delay: killed then, not waited for. So is one that sends a
    # message a byte at a time, or reads none of the workbook it is given, past its delay whole.
    began: list[float] = []
    processes = _stand_in(monkeypatch, behaviour, began)
    monkeypatch.setattr(workbook_reading, delay, 0.5)
    with pytest.raises(raised, match="silent"), opened_workbook(b"PK" + bytes(16 * MEBIBYTE)):
        pass
    assert time.monotonic() - began[0] < 10
    assert [process.poll() is not None for process in processes] == [True]


@pytest.mark.story("US-5100")
def test_a_reading_past_its_delay_whole_is_refused_and_its_process_apart_killed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A process apart that answers each message in time, by chunks of no rows that weigh nothing,
    # holds the process that serves no longer than the delay of the reading whole: refused then,
    # as one silent, and killed.
    began: list[float] = []
    processes = _stand_in(monkeypatch, "gives-empty-rows-forever", began)
    monkeypatch.setattr(workbook_reading, "READING", 1.0)
    with capture_logs() as logs, opened_workbook(b"PK") as opened:
        rows = opened.worksheets[0].iter_rows(values_only=True)
        with pytest.raises(WorkbookOutOfBoundsError, match="the reading lasted past its delay"):
            opened.bounded_rows(rows)
    assert time.monotonic() - began[0] < 10
    assert [entry["why"] for entry in logs if entry["log_level"] == "warning"] == [
        "lasted past its delay"
    ]
    assert [process.poll() is not None for process in processes] == [True]


@pytest.mark.story("US-5100")
def test_a_reading_that_gave_its_rows_is_no_overrun_when_closed_past_its_delay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #6850: the delay of the reading whole is spent once the rows are given (the reader's own time
    # in its ``with`` counts): the reading succeeds, its peaks are kept, no overrun is logged.
    monkeypatch.setattr(workbook_reading, "READING", 1.0)
    reading = READINGS["actual_costs"]
    with capture_logs() as logs, opened_workbook(reading.base()) as opened:
        assert isinstance(opened, ApartWorkbook)
        rows = opened.bounded_rows(opened.worksheets[0].iter_rows(values_only=True))
        time.sleep(1.2)  # the reader works on its rows: READING is spent when it closes
    assert rows
    assert opened.peak is not None
    assert [entry for entry in logs if entry["log_level"] == "warning"] == []


@pytest.mark.story("US-5100")
def test_a_process_apart_that_answers_no_peaks_when_closed_is_killed_at_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Asked its peaks, a process apart that says the end of rows again and again is answered by its
    # end at the first: no peaks, and the process that serves is held no longer, whatever the delay.
    began: list[float] = []
    processes = _stand_in(monkeypatch, "says-end-forever", began)
    with opened_workbook(b"PK") as opened:
        assert isinstance(opened, ApartWorkbook)
        assert opened.bounded_rows(opened.worksheets[0].iter_rows(values_only=True)) == []
    assert time.monotonic() - began[0] < 10
    assert opened.peak is None
    assert [process.poll() is not None for process in processes] == [True]


@pytest.mark.story("US-5100")
@pytest.mark.parametrize("name", list(READINGS))
def test_a_process_apart_that_ends_once_ready_is_a_refusal_of_the_format(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    processes = _stand_in(monkeypatch, "dies")
    reading = READINGS[name]
    refused = _refusal(reading.whole, reading.base())
    assert (refused.code, dict(refused.params)) == (UNREADABLE, reading.params)
    assert "the reading ended" in str(refused.__cause__)
    assert [process.poll() is not None for process in processes] == [True]


@pytest.mark.story("US-5100")
@pytest.mark.parametrize(
    ("behaviour", "said"),
    [
        ("dies-before-ready", "the process apart ended before it was ready"),
        ("sends-an-object", "the process apart sent a row that is no values of cells"),
        ("cuts-its-message", "the process apart sent what is no message"),
        ("sends-a-pickle", "the process apart sent what is no message"),
        ("sends-an-int", "the process apart sent 5"),
        ("sends-empty", "the process apart sent []"),
        ("sends-titles-of-numbers", "the process apart sent ['titles', [1]]"),
        ("fails", "a bug of the reader"),
        ("says-its-tabs-first", "the process apart did not say it was ready"),
        ("sends-rows-first", "the process apart sent ['rows', []]"),
    ],
)
def test_a_process_apart_that_cannot_read_is_a_failure_and_no_refusal(
    behaviour: str, said: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A process apart that never got ready, sends back an object that is no value of a cell, or
    # meets an error of the code that reads: no damage of the file, which the readers would refuse
    # as one, but a failure, as it was in the process that serves. A pickle is no message: its
    # unpickler would build a memo of four GiB on nine bytes.
    began: list[float] = []
    processes = _stand_in(monkeypatch, behaviour, began)
    with pytest.raises(WorkbookReadingError) as raised:
        READINGS["estimate"].whole(READINGS["estimate"].base())
    assert said in str(raised.value)
    assert not isinstance(raised.value, DAMAGES)
    # Whatever it sent, it is killed and waited for: at once, even one that never said it was
    # ready, which the delay of its start would otherwise hold.
    assert time.monotonic() - began[0] < 10
    assert [process.poll() is not None for process in processes] == [True]


@pytest.mark.story("US-5100")
def test_the_process_apart_reads_none_of_the_variables_of_the_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # It parses a file deposited: its environment is its limit, and none of the secrets of the
    # service, whose settings are in ``WATERFALL_…`` variables.
    monkeypatch.setenv("WATERFALL_DATABASE_PASSWORD", "a secret of the service")
    monkeypatch.setenv("PYTHONPATH", "/a/folder/of/the/service")
    _stand_in(monkeypatch, "tells-its-environment")
    with opened_workbook(b"PK") as opened:
        names = {tab.title for tab in opened.worksheets}
    assert {name for name in names if name.startswith(("WATERFALL_", "PYTHON"))} == {MEMORY}


@pytest.mark.story("US-5100")
def test_the_process_apart_imports_the_opener_alone_and_says_it_is_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The process apart registers the package of the interface bare, and loads the files it reads
    # by from their folder (``workbook_child``): a file among them that imported the package whole
    # would fail it before it is ready, or bring the database and the formats, some 100 MiB more
    # than the 83 it holds ready. Its command is constant, this interpreter isolated, and its
    # environment its limit, and the measure of the coverage alone.
    monkeypatch.setenv("WATERFALL_DATABASE_PASSWORD", "a secret of the service")
    asked: list[tuple[list[str], dict[str, str]]] = []
    started = _starting(monkeypatch, asked=asked)
    with opened_workbook(READINGS["actual_costs"].base()) as opened:
        assert isinstance(opened, ApartWorkbook)
    assert [process.poll() for process in started] == [0]
    ((command, environment),) = asked
    assert command == [sys.executable, "-I", "-m", "waterfall.core.exchanges.workbook_child"]
    assert {name for name in environment if not name.startswith("COVERAGE_")} == {MEMORY}
    assert environment[MEMORY] == str(WORKBOOK_MEMORY)
    assert opened.peak is not None
    assert opened.peak.address_space < LEAST_WORKBOOK_MEMORY


@pytest.mark.story("US-5100")
def test_the_rows_of_a_workbook_read_apart_are_asked_of_its_tabs() -> None:
    # The header of a tab, its rows bounded as openpyxl's ``iter_rows`` bounds them; the peaks of
    # the process apart once closed, under the limit.
    with opened_workbook(READINGS["estimate"].base()) as opened:
        assert isinstance(opened, ApartWorkbook)
        first = opened.worksheets[0]
        header = opened.bounded_rows(first.iter_rows(max_row=2, max_col=2, values_only=True))
        with pytest.raises(TypeError):
            opened.bounded_rows(iter([("Format", "Devis")]))
    assert header == [("Format", "Devis"), ("Version", 1)]
    assert opened.peak is not None
    assert 0 < opened.peak.resident < opened.peak.address_space < WORKBOOK_MEMORY


@pytest.mark.story("US-5100")
def test_the_limit_is_a_setting_of_the_services_not_below_the_least(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # « La limite est un réglage, `WATERFALL_WORKBOOK_MEMORY` » : its default the measured one, a
    # value below the least refused by name.
    assert load_workbook_settings().workbook_memory == WORKBOOK_MEMORY == 448 * MEBIBYTE
    monkeypatch.setenv(MEMORY, str(LEAST_WORKBOOK_MEMORY - 1))
    with pytest.raises(SettingsError, match=MEMORY):
        load_workbook_settings()


@pytest.mark.story("US-5100")
def test_a_process_apart_that_cannot_start_is_a_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    _starting(monkeypatch, ["/nonexistent/waterfall-python"])
    with pytest.raises(WorkbookReadingError, match="cannot start"):
        READINGS["actual_costs"].whole(READINGS["actual_costs"].base())


@pytest.mark.story("US-5100")
def test_a_workbook_refused_amid_its_rows_is_read_no_further(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A tab refused as its rows come: the bound's refusal, then nothing more to ask of it.
    _stand_in(monkeypatch, "refuses-rows")
    with opened_workbook(b"PK") as opened:
        rows = opened.worksheets[0].iter_rows(values_only=True)
        with pytest.raises(WorkbookOutOfBoundsError, match="a row past a bound"):
            opened.bounded_rows(rows)
        with pytest.raises(WorkbookReadingError, match="reads no more"):
            opened.bounded_rows(rows)
    assert isinstance(opened, ApartWorkbook)
    assert opened.peak is not None
    assert (opened.peak.address_space, opened.peak.resident) == (1, 1)


@pytest.mark.story("US-5100")
def test_no_module_but_the_reading_apart_opens_a_workbook_in_its_own_process() -> None:
    # « `interface/workbooks.py` reste le seul lieu où un classeur s'ouvre » : the opening in the
    # calling process, ``opened_here``, offered by the interface as each function of its files is,
    # is called by the reading apart alone; every reader goes through ``opened_workbook``.
    source = Path(workbook_reading.__file__).parents[3]
    calling = {
        str(path.relative_to(source))
        for path in source.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Name | ast.Attribute)
        and (node.id if isinstance(node, ast.Name) else node.attr) == "opened_here"
    }
    assert calling == {"core/exchanges/interface/workbook_reading.py"}
