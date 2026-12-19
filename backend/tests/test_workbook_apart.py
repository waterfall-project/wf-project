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
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest
from structlog.testing import capture_logs
from test_workbook_bounds import READINGS, UNREADABLE
from workbook_bombs import shared_strings

from measure.workbooks import AT_THE_BOUNDS, BOOKS, CHECKED, EXTRACTION, READ_BY, VECTORS
from measure.workbooks import read_apart as read_apart_measured
from waterfall.core.exchanges.interface import (
    DAMAGES,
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
# A process apart that stands in for the reader, on its socket as its standard input: it says it is
# ready, takes the workbook, then does what its argument says.
STAND_IN = """
import os, pickle, sys, time
from multiprocessing.connection import Connection
behaviour = sys.argv[1]
connection = Connection(0)
match behaviour:
    case "dies-before-ready":
        sys.exit(3)
    case "sleeps-before-ready":
        time.sleep(60)
    case "says-its-tabs-first":
        connection.send(("titles", []))
        sys.exit(0)
connection.send(("ready",))
connection.recv_bytes()
match behaviour:
    case "dies":
        sys.exit(3)
    case "sleeps":
        time.sleep(60)
    case "cuts-its-pickle":
        connection.send_bytes(b"")
    case "tells-its-environment":
        connection.send(("titles", sorted(os.environ)))
        connection.recv()
        connection.send(("closed", 1, 1))
    case "sends-an-object":
        connection.send_bytes(pickle.dumps(("titles", [sys.exit])))
    case "fails":
        connection.send(("failed", "KeyError: 'a bug of the reader'"))
    case "sends-rows-first":
        connection.send(("rows", []))
    case "refuses-rows":
        connection.send(("titles", ["Extraction"]))
        connection.recv()
        connection.send(("refused", "a row past a bound"))
        connection.send(("closed", 1, 1))
"""


@pytest.fixture(autouse=True)
def default_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read under the limit by default, whatever the environment of the tests says."""
    monkeypatch.delenv(MEMORY, raising=False)


def _starting(
    monkeypatch: pytest.MonkeyPatch, command: list[str] | None = None
) -> list[subprocess.Popen[bytes]]:
    """Have the opener start its processes apart as ``command`` says, or as it does; give them."""
    processes: list[subprocess.Popen[bytes]] = []

    def popen(
        args: list[str], *, stdin: int, stdout: int, env: dict[str, str]
    ) -> subprocess.Popen[bytes]:
        processes.append(subprocess.Popen(command or args, stdin=stdin, stdout=stdout, env=env))
        return processes[-1]

    starting = SimpleNamespace(
        Popen=popen, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired
    )
    monkeypatch.setattr(workbook_reading, "subprocess", starting)
    return processes


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[subprocess.Popen[bytes]]:
    """Give the processes apart the opener starts, as it starts them."""
    return _starting(monkeypatch)


def _stand_in(monkeypatch: pytest.MonkeyPatch, behaviour: str) -> list[subprocess.Popen[bytes]]:
    """Have the opener start the stand-in, behaving as ``behaviour`` says; give what it starts."""
    return _starting(monkeypatch, [sys.executable, "-c", STAND_IN, behaviour])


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
    "vector", [vector for vector in AT_THE_BOUNDS if vector not in REFUSED_BY_THE_BOUNDS]
)
def test_each_vector_the_measure_swells_at_its_bound_is_read_under_the_default_limit(
    vector: str,
) -> None:
    # The rows and cells among them: empty, and peopled with numbers, ten million at their bound in
    # cumul, which the process apart sends on by chunks and never holds whole.
    found = read_apart_measured("estimate", VECTORS[vector](AT_THE_BOUNDS[vector]))
    assert found["outcome"] == "read"
    assert isinstance(found["address_space_mib"], float)
    assert found["address_space_mib"] * 1024 * 1024 < WORKBOOK_MEMORY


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
    ],
)
def test_a_process_apart_silent_is_killed_at_once_and_not_waited_for(
    behaviour: str, delay: str, raised: type[Exception], monkeypatch: pytest.MonkeyPatch
) -> None:
    # A process apart that loops on its workbook, which its limit does not bound, holds the process
    # that serves no longer than its delay: killed then, not waited for.
    processes = _stand_in(monkeypatch, behaviour)
    monkeypatch.setattr(workbook_reading, delay, 0.5)
    began = time.monotonic()
    with pytest.raises(raised, match="silent"), opened_workbook(b"PK"):
        pass
    assert time.monotonic() - began < 10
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
        ("sends-an-object", "sent an object that is no value of a cell"),
        ("cuts-its-pickle", "sent an object that is no value of a cell"),
        ("fails", "a bug of the reader"),
        ("says-its-tabs-first", "the process apart did not say it was ready"),
        ("sends-rows-first", "the process apart sent 'rows'"),
    ],
)
def test_a_process_apart_that_cannot_read_is_a_failure_and_no_refusal(
    behaviour: str, said: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A process apart that never got ready, sends back an object that is no value of a cell, or
    # meets an error of the code that reads: no damage of the file, which the readers would refuse
    # as one, but a failure, as it was in the process that serves.
    processes = _stand_in(monkeypatch, behaviour)
    with pytest.raises(WorkbookReadingError) as raised:
        READINGS["estimate"].whole(READINGS["estimate"].base())
    assert said in str(raised.value)
    assert not isinstance(raised.value, DAMAGES)
    # Whatever it sent, a pickle cut short included, it is killed and waited for.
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
    started: list[subprocess.Popen[bytes]],
) -> None:
    # The process apart registers the package of the interface bare, and loads the files it reads
    # by from their folder (``workbook_child``): a file among them that imported the package whole
    # would fail it before it is ready, or bring the database and the formats, some 100 MiB more
    # than the 83 it holds ready.
    with opened_workbook(READINGS["actual_costs"].base()) as opened:
        assert isinstance(opened, ApartWorkbook)
    assert [process.poll() for process in started] == [0]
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
    assert load_workbook_settings().workbook_memory == WORKBOOK_MEMORY == 320 * 1024 * 1024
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
