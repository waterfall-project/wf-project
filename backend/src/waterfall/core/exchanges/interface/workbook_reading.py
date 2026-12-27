# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reading of a workbook deposited, in a process apart, under a limit of its memory (US-5100).

The bounds of the opener (``workbooks``, US-3190) refuse the vectors a workbook amplifies by that
are known, each held by a count ahead; a vector still unknown would be stopped only by the limit of
the container, which kills the service whole (#4946). So ``opened_workbook``, the only way a reader
opens a workbook, has it read by a process of its own (EP-39, "La lecture d'un classeur sous
limite"): a fresh interpreter, spawned — not a fork of the service, of its threads and of its
connections —, ``python -I -m waterfall.core.exchanges.workbook_child``, which sets ``RLIMIT_AS`` on
itself, to ``WATERFALL_WORKBOOK_MEMORY`` (``WorkbookSettings``), says it is ready, and only then
receives the file, judges and opens it (``opened_here``), and gives back the rows of each tab it is
asked, within the bounds of ``bounded_rows``, as values of cells, by chunks as they come. Its
command is constant: the socket it talks by is its standard input, its limit in its environment,
which holds nothing of the service's (``_environment``): no secret reaches a process that parses a
file deposited. Not the start method ``spawn`` of the standard library's ``Process``: it runs
again, in each process it starts, the main module of the service, the API whole for
``waterfall-api`` — 1.6 s and 253 MiB of address space, the worker 1.0 s and 207, measured on
2026-12-19, against 0.2 s and 83 MiB —, and the limit would hold that besides the reading.

The rows a reader asks are held by the process that serves, which ``RLIMIT_AS`` does not bound: a
reader keeps them whole, as its contract gives them, a list. So that process weighs each value as it
receives it, and refuses the reading once the rows given weigh more than the limit itself. Each at
what it occupies, not the bytes ``getsizeof`` says it asks (#6832): its block of pymalloc, a
multiple of 16 bytes, with its share of its pool, or its chunk of malloc; and the slots the list of
the rows allocates ahead. Ten million cells of numbers, at the bound of the cells, weigh 390.4 MiB
so, under the 448 of the default, and hold 384.7 MiB of resident size in the process that serves
(measured on 2026-12-19): the bound holds for the memory of the container, not only as
``tracemalloc`` counts, which sees what is asked, 305 MiB. A reading costs the service its limit
twice at most, once in the process apart and once in its rows, and the message it reads: some
11 MiB more of resident size for a chunk of dates, the heaviest measured.

What the process apart sends back is JSON, in UTF-8 (#6833) — a character not ASCII two to four
bytes, not the six to twelve of its escape —, each message a 64th of the limit at most, and the
process that serves builds of it the values of a cell alone — numbers, texts, dates, times and
durations —: a reading taken over by the file it reads reaches no further than its own process.
Not a pickle, which its unpickler builds memos of by the index it reads: nine bytes, an index of
2**28, ask four GiB of the process that serves. JSON builds some forty bytes a byte it reads at
most — an object of one member nested in another, five bytes for 184 —, so a message read holds
under the limit once built; a chunk of numbers is some 260 kB of it, and the process apart splits a
chunk heavier, and refuses a row that is, 7 MiB at the default. Such a row is out of any use the
bounds of US-3190 leave: they hold a row to 500 columns, but the texts of the shared strings to 32
Mi characters, which one row could hold; the rows of the formats read are labels and figures, 449
bytes at most in the workbooks of the witness. Each message is read within its delay whole, not its
first byte alone: a process apart that sends it a byte at a time is killed as a silent one. And the
rows whole, from the process apart ready to the rows given, within ``READING`` seconds: one that
answers each message in time, by chunks of no rows, would otherwise hold the process that serves
without end. The ask of its peaks, which follows, is held by ``SILENCE`` alone: any other message
than its peaks is no answer, and ends it.

A ``MemoryError`` of the process apart, its end before it has answered, its silence past
``SILENCE`` seconds once ready, its rows not all given within ``READING`` seconds, a message
past its share of the limit, or rows heavier than it, are
a ``WorkbookOutOfBoundsError``, which each reader turns into the refusal of its format
(``DAMAGES``), and the process that serves goes on; the operator reads in its log the limit that
refused it. A refusal of the bounds keeps its message; any other damage the process apart met is a
``WorkbookDamagedError``, naming what was raised. An error of the code that reads, which no damage
of a file raises, is a ``WorkbookReadingError``, which ``DAMAGES`` does not list, as it failed in
the process that serves before; so is a process apart that cannot be started, or that ends or stays
silent before it is ready: the reading never began. Whatever ends the reading, the process apart is
killed if it still runs, and waited for: none outlives its reading.

``READ_APART`` false, the workbook is read by the process that calls instead: the tests of the
bounds change them in their own process, which a process apart would not see.
"""

import json
import math
import os
import resource
import socket
import struct
import subprocess
import sys
import time
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from datetime import time as time_of_day
from multiprocessing.connection import Connection
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast

from waterfall.core.exchanges.interface.damages import DAMAGES
from waterfall.core.exchanges.interface.workbooks import (
    OpenedWorkbook,
    WorkbookDamagedError,
    WorkbookOutOfBoundsError,
    opened_here,
)
from waterfall.platform.logs import get_logger
from waterfall.platform.settings import load_workbook_settings

if TYPE_CHECKING:
    from collections.abc import Generator

logger = get_logger(__name__)

READ_APART = True
# The seconds a process apart has to start, import the opener and set its limit: some 0.2 s on a
# workstation. And those it may take for each message once ready, at each step of its reading: the
# judgment of a workbook at the bound of its sizes takes some fifteen seconds (``workbooks``), the
# opening of an extraction of 18 000 lines under one.
STARTUP = 60.0
SILENCE = 120.0
# The seconds the rows of a reading may take whole, from the process apart ready to the rows
# given; the ask of its peaks, after them, is held by ``SILENCE``. The longest of those the measure
# reads at the bounds, ten million numbers on 500 columns, takes some 28 s
# (``numbers-500-columns``), 46 s on a workstation loaded by other tests, header and rows read
# together (measured on 2026-12-19); the others, 6 s at most. Ten times the measure, six times the
# loaded workstation, as ``SILENCE`` is some eight times the judgment. It counts the time the reader
# takes in its ``with`` too, between two asks of rows, not the process apart's alone: a reader
# slower than this is refused though its process apart is sound. Once the rows are given it counts
# no more (``close``).
READING = 300.0
# The cells sent back at once, an empty row counted as one: the process apart holds no tab whole.
CHUNK = 65_536
# The part of the limit a message may weigh, at most.
SHARE = 64
# The variable the process apart reads its limit in, and the prefix of those of the measure of the
# coverage, which runs it too: the only ones of its environment.
MEMORY = "WATERFALL_WORKBOOK_MEMORY"
_COVERAGE = "COVERAGE_"
# The length before each message, as the standard library's ``Connection`` frames it, which the
# process apart speaks: four bytes, or ``-1`` and eight for a message past 2 GiB.
_LENGTH = struct.Struct("!i")
_LONG_LENGTH = struct.Struct("!Q")
_LONGEST_SHORT = 0x7FFFFFFF
# The types of the values of a cell JSON gives as they are; the others come tagged.
_PLAIN = frozenset({str, int, float, bool, type(None)})
# What an object occupies, not what it asks (``getsizeof``, #6832): pymalloc serves the requests of
# ``_SMALL`` bytes and under in blocks of a multiple of ``_ALIGNMENT``, by pools of ``_POOL``
# bytes, ``_POOL_HEADER`` of them its header; malloc the others, ``_CHUNK_HEADER`` bytes more a
# chunk, a multiple of ``_ALIGNMENT`` too, by pages once mapped, past ``_MAPPED``, with twice the
# header.
_SMALL = 512
_ALIGNMENT = 16
_POOL = 16 * 1024
_POOL_HEADER = 48
_CHUNK_HEADER = 8
_LEAST_CHUNK = 32
_MAPPED = 128 * 1024
_PAGE = 4096
# The characters of a message, or of what is said of one, kept: a refusal is no place for a page.
_SHOWN = 80
_TOLD = 2_000
_STATUS = Path("/proc/self/status")
# Why a reading apart ended past its limit, as the refusal and the log say.
_SILENT = "stayed silent"
_LASTED = "lasted past its delay"
_ENDED = "ended"
_MEMORY = "needed more memory"
_HEAVY = f"sent more at once than a {SHARE}th of the limit"
_ROWS = "gave rows heavier than the limit"
_KIBIBYTE = 1024
# What a process apart sent that the process that serves does not read, as its failure says.
_NO_MESSAGE = "what is no message"
_NO_CELL = "a row that is no values of cells"


class WorkbookReadingError(Exception):
    """The reading apart failed by no fault of the workbook: refused as an error of the service."""


@dataclass(frozen=True, slots=True)
class ReadingPeak:
    """The peaks of the process apart, in bytes.

    Its address space (``VmPeak``), which ``RLIMIT_AS`` bounds, and its resident size (``VmHWM``).
    """

    address_space: int
    resident: int


@dataclass(frozen=True, slots=True)
class TabRows:
    """The rows of a tab a reader asks of the process apart.

    Its rank, and the bounds openpyxl's ``iter_rows`` takes, in values.
    """

    tab: int
    min_row: int | None = None
    max_row: int | None = None
    min_col: int | None = None
    max_col: int | None = None


@dataclass(frozen=True, slots=True)
class Tab:
    """A tab of a workbook read apart: its title, and its rows to ask, as openpyxl's tab gives."""

    rank: int
    title: str

    def iter_rows(
        self,
        *,
        min_row: int | None = None,
        max_row: int | None = None,
        min_col: int | None = None,
        max_col: int | None = None,
        values_only: Literal[True],
    ) -> TabRows:
        """Give the rows to ask, in values: ``bounded_rows`` reads them."""
        del values_only
        return TabRows(self.rank, min_row, max_row, min_col, max_col)


def _environment(limit: int) -> dict[str, str]:
    """Give the environment of the process apart: its limit, and the measure of the coverage alone.

    Not the service's, whose secrets a reading taken over by its file would read.
    """
    kept = {name: value for name, value in os.environ.items() if name.startswith(_COVERAGE)}
    return {**kept, MEMORY: str(limit)}


def _framed(data: bytes) -> bytes:
    """Give ``data`` after its length, as the ``Connection`` of the process apart reads one."""
    if len(data) <= _LONGEST_SHORT:
        return _LENGTH.pack(len(data)) + data
    return _LENGTH.pack(-1) + _LONG_LENGTH.pack(len(data)) + data


def _encoded(message: object) -> bytes:
    """Give a message as JSON in UTF-8, its dates, times and durations tagged.

    A lone surrogate passes, as ``json.loads`` decodes it.
    """
    text = json.dumps(message, default=_tagged, ensure_ascii=False, separators=(",", ":"))
    return text.encode("utf-8", "surrogatepass")


def _tagged(value: object) -> dict[str, object]:
    """Give a value of a cell JSON does not hold as an object of one member, its type."""
    if isinstance(value, datetime):
        return {"datetime": value.isoformat()}
    if isinstance(value, date):
        return {"date": value.isoformat()}
    if isinstance(value, time_of_day):
        return {"time": value.isoformat()}
    if isinstance(value, timedelta):
        return {"timedelta": [value.days, value.seconds, value.microseconds]}
    msg = f"a cell holds a {type(value).__name__}"
    raise TypeError(msg)


def _value(tagged: object) -> object:
    """Give the date, time or duration a tagged value of a cell stands for; nothing else."""
    members = cast("dict[object, object]", tagged) if isinstance(tagged, dict) else {}
    if len(members) == 1:
        ((kind, held),) = members.items()
        match kind, held:
            case "datetime", str(text):
                return datetime.fromisoformat(text)
            case "date", str(text):
                return date.fromisoformat(text)
            case "time", str(text):
                return time_of_day.fromisoformat(text)
            case "timedelta", [int(days), int(seconds), int(microseconds)]:
                return timedelta(days, seconds, microseconds)
            case _:
                pass
    msg = f"no value of a cell: {_shown(cast('object', tagged))}"
    raise TypeError(msg)


def _shown(message: object) -> str:
    """Give what a message is, cut short: a process apart taken over may send anything."""
    return repr(message)[:_SHOWN]


def _listed(value: object) -> list[object]:
    """Give a list JSON gave, or refuse what is none."""
    if not isinstance(value, list):
        msg = f"no list: {_shown(value)}"
        raise TypeError(msg)
    return cast("list[object]", value)


def _texts(value: object) -> list[str] | None:
    """Give the texts of a list JSON gave, or ``None`` if it is no list of texts."""
    if not isinstance(value, list):
        return None
    listed = cast("list[object]", value)
    texts = [text for text in listed if isinstance(text, str)]
    return texts if len(texts) == len(listed) else None


def _rounded(size: int, step: int) -> int:
    """Give ``size`` rounded up to a multiple of ``step``."""
    return -(-size // step) * step


def _occupied(size: int) -> int:
    """Give the bytes an object that asks ``size`` occupies, its block or its chunk.

    A block of pymalloc counts its share of its pool's header and of what the pool cannot cut, to
    the byte above: a block of 32 bytes, a number's, 33 for some 32.1.
    """
    if size <= _SMALL:
        block = _rounded(max(size, 1), _ALIGNMENT)
        return -(-_POOL // ((_POOL - _POOL_HEADER) // block))
    if size < _MAPPED:
        return max(_LEAST_CHUNK, _rounded(size + _CHUNK_HEADER, _ALIGNMENT))
    return _rounded(size + 2 * _CHUNK_HEADER, _PAGE)


def _list_occupied(rows: list[tuple[Any, ...]]) -> int:
    """Give the bytes a list occupies: its object, and the slots it has allocated, used or not."""
    empty = sys.getsizeof([])
    slots = sys.getsizeof(rows) - empty
    return _occupied(empty) + (_occupied(slots) if slots else 0)


def _cells(chunk: object) -> tuple[list[tuple[Any, ...]], int]:
    """Give the rows of a chunk as tuples of values of cells, and the bytes they occupy held.

    A value is weighed once in the chunk: ``None``, the booleans and the small integers are shared
    by every row that holds them. Each at what it occupies (``_occupied``), not what it asks.
    """
    rows: list[tuple[Any, ...]] = []
    weight = 0
    weighed: set[int] = set()
    for row in _listed(chunk):
        values = tuple(
            [value if type(value) in _PLAIN else _value(value) for value in _listed(row)]
        )
        weight += _occupied(sys.getsizeof(values))
        for value in values:
            if id(value) not in weighed:
                weighed.add(id(value))
                weight += _occupied(sys.getsizeof(value))
        rows.append(values)
    return rows, weight


class _Apart:
    """The process apart that reads a workbook, from the side of the process that serves.

    ``ready`` once it has set its limit, ``serving`` while it waits for what to read, ``over`` once
    it has said its last word, its peaks, or ended or stayed silent; ``held`` the bytes the rows it
    gave weigh; ``until`` the moment its reading must be over by, once ready.
    """

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.most = limit // SHARE
        self.held = 0
        self.peak: ReadingPeak | None = None
        self.until = math.inf
        self.ready = self.serving = self.over = self.logged = False
        ours, theirs = socket.socketpair()
        try:
            # This interpreter, isolated — neither the folder it runs in nor the variables
            # ``PYTHON…`` reach its path —, on the module of the process apart, its socket as its
            # standard input: a command of constants alone.
            with theirs:
                self.process = subprocess.Popen(
                    [sys.executable, "-I", "-m", "waterfall.core.exchanges.workbook_child"],
                    stdin=theirs.fileno(),
                    stdout=subprocess.DEVNULL,
                    env=_environment(limit),
                )
        except OSError as error:
            ours.close()
            msg = f"the process apart cannot start: {error}"
            raise WorkbookReadingError(msg) from error
        self.socket = ours

    def _failed(self, why: str) -> Exception:
        """Give the failure of a process apart that ended, stayed silent or lacked memory.

        Once ready, the refusal of the workbook, the limit logged once; before, a failure.
        """
        self.serving = False
        if not self.ready:
            return WorkbookReadingError(f"the process apart {why} before it was ready")
        if not self.logged:
            self.logged = True
            logger.warning("exchanges.workbook_memory_exceeded", limit=self.limit, why=why)
        return WorkbookOutOfBoundsError(f"the reading {why}, under a limit of {self.limit} bytes")

    def _ended(self, why: str) -> Exception:
        """Kill the process apart, which ended, stayed silent or went past the limit; its failure.

        A process silent may be looping on its workbook, which its limit does not bound.
        """
        self.over = True
        self.process.kill()
        return self._failed(why)

    def _deadline(self) -> tuple[float, str]:
        """Give the moment the next message must be through by, and why the reading ends past it.

        Its delay, or the end of the reading whole if that comes first.
        """
        step = time.monotonic() + (SILENCE if self.ready else STARTUP)
        if self.until < step:
            return self.until, _LASTED
        return step, _SILENT

    def _left(self, deadline: float, why: str) -> float:
        """Give the seconds left before ``deadline``; past it, end the process apart."""
        left = deadline - time.monotonic()
        if left <= 0:
            raise self._ended(why)
        return left

    def _send(self, data: bytes) -> None:
        """Send a message, within the delay: a process apart that reads none is a silent one."""
        deadline, why = self._deadline()
        self.socket.settimeout(self._left(deadline, why))
        try:
            self.socket.sendall(_framed(data))
        except TimeoutError:
            raise self._ended(why) from None
        except OSError:
            raise self._ended(_ENDED) from None

    def _exactly(self, size: int, deadline: float, why: str) -> bytearray:
        """Receive ``size`` bytes before ``deadline``, however the process apart sends them."""
        received = bytearray(size)
        got = 0
        with memoryview(received) as view:
            while got < size:
                self.socket.settimeout(self._left(deadline, why))
                try:
                    count = self.socket.recv_into(view[got:])
                except TimeoutError:
                    raise self._ended(why) from None
                except OSError:
                    raise self._ended(_ENDED) from None
                if not count:
                    raise self._ended(_ENDED)
                got += count
        return received

    def _received(self) -> bytearray:
        """Receive the next message whole within the delay, refused past a share of the limit."""
        deadline, why = self._deadline()
        (size,) = _LENGTH.unpack(self._exactly(_LENGTH.size, deadline, why))
        if size == -1:
            (size,) = _LONG_LENGTH.unpack(self._exactly(_LONG_LENGTH.size, deadline, why))
        if not 0 <= size <= self.most:
            raise self._ended(_HEAVY)
        return self._exactly(size, deadline, why)

    def receive(self) -> list[object]:
        """Receive the next message, raising what the process apart refused or met."""
        data = self._received()
        try:
            decoded: object = json.loads(data)
        except Exception as error:
            # Whatever JSON cut or forged raises: no message in any case.
            raise self._unexpected(_NO_MESSAGE) from error
        if not isinstance(decoded, list):
            raise self._unexpected(_shown(decoded))
        message = cast("list[object]", decoded)
        match message:
            case ["memory"]:
                raise self._failed(_MEMORY)
            case ["refused", str(text)]:
                self.serving = False
                raise WorkbookOutOfBoundsError(text)
            case ["damaged", str(text)]:
                self.serving = False
                raise WorkbookDamagedError(text)
            case ["failed", str(text)]:
                self.serving = False
                self.over = True
                raise WorkbookReadingError(text)
            case ["closed", int(address_space), int(resident)]:
                self.serving = False
                self.over = True
                self.peak = ReadingPeak(address_space, resident)
            case _:
                pass
        return message

    def _unexpected(self, what: str) -> WorkbookReadingError:
        """Give the failure of a process apart that sent ``what``, which was not asked; end it."""
        self.serving = False
        self.over = True
        self.process.kill()
        return WorkbookReadingError(f"the process apart sent {what}")

    def open(self, content: bytes) -> ApartWorkbook:
        """Wait for the process apart to be ready, give it the workbook, and its tabs."""
        if self.receive() != ["ready"]:
            msg = "the process apart did not say it was ready"
            raise WorkbookReadingError(msg)
        self.ready = self.serving = True
        self.until = time.monotonic() + READING
        self._send(content)
        match self.receive():
            case ["titles", titles] if (names := _texts(titles)) is not None:
                return ApartWorkbook(self, names)
            case unexpected:
                raise self._unexpected(_shown(unexpected))

    def rows(self, asked: TabRows) -> list[tuple[Any, ...]]:
        """Ask the rows of a tab, bounded by the process apart, and give them, weighed, whole.

        Past the limit in all the rows given, the reading is refused, as the process apart would
        refuse it past its own.
        """
        if not self.serving:
            msg = "the process apart reads no more"
            raise WorkbookReadingError(msg)
        self._send(
            _encoded([asked.tab, asked.min_row, asked.max_row, asked.min_col, asked.max_col])
        )
        rows: list[tuple[Any, ...]] = []
        self.held += _list_occupied(rows)
        while True:
            match self.receive():
                case ["rows", chunk]:
                    try:
                        cells, weight = _cells(chunk)
                    except Exception as error:
                        # A value forged, or a date that is none: no value of a cell.
                        raise self._unexpected(_NO_CELL) from error
                    # The slots the list of the rows allocates ahead, by an eighth, counted too.
                    grown = -_list_occupied(rows)
                    rows.extend(cells)
                    self.held += weight + grown + _list_occupied(rows)
                    if self.held > self.limit:
                        raise self._ended(_ROWS)
                case ["end"]:
                    return rows
                case unexpected:
                    raise self._unexpected(_shown(unexpected))

    def close(self) -> None:
        """End the process apart: let it close the workbook and give its peaks, or kill it.

        One that never said it was ready is killed at once, and one that answers anything but its
        peaks. Whatever ends this, even an interruption, the process apart is killed if it still
        runs, and waited for. The delay of the reading whole is over by then, whatever the moment:
        the rows are given, and a reading that ends past it is no overrun to log (#6850).
        """
        self.until = math.inf
        try:
            with suppress(
                WorkbookOutOfBoundsError,
                WorkbookDamagedError,
                WorkbookReadingError,
                OSError,
                subprocess.TimeoutExpired,
            ):
                if self.ready:
                    if self.serving:
                        self._send(b"null")
                    if not self.over:
                        answer = self.receive()
                        if not self.over:
                            raise self._unexpected(_shown(answer))
                    self.process.wait(STARTUP)
        finally:
            self.process.kill()
            self.process.wait()
            self.socket.close()
        if self.peak is not None:
            logger.debug(
                "exchanges.workbook_read",
                address_space=self.peak.address_space,
                resident=self.peak.resident,
                rows=self.held,
                limit=self.limit,
            )


class ApartWorkbook:
    """A workbook read apart: its tabs, and the rows of those a reader asks, already bounded.

    ``peak`` is that of the process apart, once the workbook is closed, if it could give it.
    """

    def __init__(self, apart: _Apart, titles: list[str]) -> None:
        self._apart = apart
        self._tabs = [Tab(rank, title) for rank, title in enumerate(titles)]

    @property
    def worksheets(self) -> list[Any]:
        """Give the tabs of the workbook, in their order: ``Tab``, which give their rows to ask."""
        return list(self._tabs)

    @property
    def peak(self) -> ReadingPeak | None:
        """Give the peaks of the process apart, once closed."""
        return self._apart.peak

    def bounded_rows(self, rows: object) -> list[tuple[Any, ...]]:
        """Give the rows a ``Tab`` of this workbook asks, bounded by the process apart.

        Past ``MOST_COLUMNS`` columns in a row, or ``MOST_ROWS`` rows or ``MOST_CELLS`` cells in the
        tabs read in all, the process apart refuses them as the rows come (``OpenedWorkbook``);
        past the limit of the reading in the bytes all the rows given weigh, the process that
        serves refuses them.
        """
        if not isinstance(rows, TabRows):
            msg = "the rows of a workbook read apart are asked of one of its tabs"
            raise TypeError(msg)
        return self._apart.rows(rows)


@contextmanager
def opened_workbook(content: bytes) -> Generator[ApartWorkbook | OpenedWorkbook]:
    """Open a workbook deposited, in a process apart under the limit of its memory; close it.

    Whatever the reading raises is the caller's to turn into its refusal, by ``DAMAGES``, but a
    ``WorkbookReadingError``; the rows of a tab, asked by ``bounded_rows``, belong inside the
    ``with``, which ends the process apart.
    """
    if not READ_APART:
        with opened_here(content) as opened:
            yield opened
        return
    apart = _Apart(load_workbook_settings().workbook_memory)
    try:
        yield apart.open(content)
    finally:
        apart.close()


# --- The process apart ---------------------------------------------------------------------------


def _peaks() -> tuple[int, int]:
    """Give the peak address space and resident size of this process, in bytes."""
    found: dict[str, int] = {}
    for line in _STATUS.read_text(encoding="ascii").splitlines():
        key, _, value = line.partition(":")
        if key in {"VmPeak", "VmHWM"}:
            found[key] = int(value.split()[0]) * _KIBIBYTE
    return found["VmPeak"], found["VmHWM"]


def _say(connection: Connection, *message: object) -> None:
    connection.send_bytes(_encoded(list(message)))


def _sent(connection: Connection, rows: list[tuple[Any, ...]], most: int) -> None:
    """Send rows within ``most`` bytes a message, halved until they fit; refuse a row that does not.

    The process that serves reads no message heavier: a row that heavy is out of use.
    """
    data = _encoded(["rows", rows])
    if len(data) <= most:
        connection.send_bytes(data)
    elif len(rows) == 1:
        msg = f"a row weighs more than {most} bytes sent at once, a {SHARE}th of the limit"
        raise WorkbookOutOfBoundsError(msg)
    else:
        half = len(rows) // 2
        _sent(connection, rows[:half], most)
        _sent(connection, rows[half:], most)


def _read(connection: Connection, content: bytes, most: int) -> None:
    """Open the workbook, give its tabs, then the rows of each tab asked, until asked none.

    The rows go by chunks of ``CHUNK`` cells as openpyxl gives them, each refused as it comes: the
    process apart holds a chunk, never a tab.
    """
    with opened_here(content) as opened:
        tabs = opened.worksheets
        _say(connection, "titles", [str(tab.title) for tab in tabs])
        while (asked := json.loads(connection.recv_bytes())) is not None:
            rank, min_row, max_row, min_col, max_col = asked
            rows = tabs[rank].iter_rows(
                min_row=min_row, max_row=max_row, min_col=min_col, max_col=max_col, values_only=True
            )
            chunk: list[tuple[Any, ...]] = []
            cells = 0
            for row in opened.bounded(rows):
                chunk.append(row)
                cells += max(1, len(row))
                if cells >= CHUNK:
                    _sent(connection, chunk, most)
                    chunk, cells = [], 0
            if chunk:
                _sent(connection, chunk, most)
            _say(connection, "end")


def serve_reading(descriptor: int, limit: int) -> None:
    """Read a workbook under ``limit`` bytes of address space, for the process that started it.

    The limit is set before anything of the workbook is received. What the reading refuses or meets
    is sent back, then the peaks; an error of the code is raised once sent, its trace on the
    standard error of the process that serves.
    """
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    with Connection(descriptor) as connection:
        _say(connection, "ready")
        try:
            _read(connection, connection.recv_bytes(), limit // SHARE)
        except MemoryError:
            _say(connection, "memory")
        except WorkbookOutOfBoundsError as error:
            _say(connection, "refused", str(error)[:_TOLD])
        except DAMAGES as error:
            _say(connection, "damaged", f"{type(error).__name__}: {error}"[:_TOLD])
        except Exception as error:
            _say(connection, "failed", f"{type(error).__name__}: {error}"[:_TOLD])
            raise
        _say(connection, "closed", *_peaks())
