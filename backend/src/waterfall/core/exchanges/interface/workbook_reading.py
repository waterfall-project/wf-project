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

A ``MemoryError`` of the process apart, its end before it has answered, or its silence past
``SILENCE`` seconds once ready, are a ``WorkbookOutOfBoundsError``, which each reader turns into
the refusal of its format (``DAMAGES``), and the process that serves goes on; the operator reads
in its log the limit that refused it. A refusal of the bounds keeps its message; any other damage
the process apart met is a ``WorkbookDamagedError``, naming what was raised. An error of the code
that reads, which no damage of a file raises, is a ``WorkbookReadingError``, which ``DAMAGES`` does
not list, as it failed in the process that serves before; so is a process apart that cannot be
started, or that ends or stays silent before it is ready: the reading never began. Whatever ends the
reading, the process apart is killed if it still runs, and waited for: none outlives its reading.

What the process apart sends back is read by an unpickler that builds no object but the values of a
cell openpyxl gives — numbers, texts, dates, times and durations —: a reading taken over by the
file it reads reaches no further than its own process.

``READ_APART`` false, the workbook is read by the process that calls instead: the tests of the
bounds change them in their own process, which a process apart would not see.
"""

import io
import os
import pickle
import resource
import socket
import subprocess
import sys
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from multiprocessing.connection import Connection
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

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
# workstation. And those it may stay silent once ready, at each step of its reading: the judgment
# of a workbook at the bound of its sizes takes some fifteen seconds (``workbooks``), the opening of
# an extraction of 18 000 lines under one.
STARTUP = 60.0
SILENCE = 120.0
# The cells sent back at once, an empty row counted as one: the process apart holds no tab whole,
# and the pickle of a chunk of numbers weighs some 600 kB.
CHUNK = 65_536
# The variable the process apart reads its limit in, and the prefix of those of the measure of the
# coverage, which runs it too: the only ones of its environment.
MEMORY = "WATERFALL_WORKBOOK_MEMORY"
_COVERAGE = "COVERAGE_"
# The classes the values of a cell are built of, beyond the builtins pickle builds itself.
_CELL_VALUES = frozenset({"date", "datetime", "time", "timedelta", "timezone"})
_STATUS = Path("/proc/self/status")
# Why a reading apart ended past its limit, as the refusal and the log say.
_SILENT = "stayed silent"
_ENDED = "ended"
_MEMORY = "needed more memory"
_KIBIBYTE = 1024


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


class _CellValues(pickle.Unpickler):
    """An unpickler that builds the values of a cell, and no other object."""

    def find_class(self, module: str, name: str) -> Any:
        if module == "datetime" and name in _CELL_VALUES:
            return super().find_class(module, name)
        msg = f"the process apart sent a {module}.{name}"
        raise WorkbookReadingError(msg)


class _Apart:
    """The process apart that reads a workbook, from the side of the process that serves.

    ``ready`` once it has set its limit, ``serving`` while it waits for what to read, ``over`` once
    it has said its last word, its peaks, or ended or stayed silent.
    """

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.peak: ReadingPeak | None = None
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
        self.connection = Connection(ours.detach())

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
        """Kill the process apart, which ended or stayed silent, and give its failure.

        A process silent may be looping on its workbook, which its limit does not bound.
        """
        self.over = True
        self.process.kill()
        return self._failed(why)

    def receive(self) -> tuple[Any, ...]:
        """Receive the next message, raising what the process apart refused or met."""
        if not self.connection.poll(SILENCE if self.ready else STARTUP):
            raise self._ended(_SILENT)
        try:
            data = self.connection.recv_bytes()
        except EOFError, OSError:
            raise self._ended(_ENDED) from None
        try:
            message: tuple[Any, ...] = _CellValues(io.BytesIO(data)).load()
        except Exception as error:
            # A pickle cut or forged raises what its opcodes meet: no value of a cell in any case.
            raise self._unexpected() from error
        match message:
            case ("memory",):
                raise self._failed(_MEMORY)
            case ("refused", str(text)):
                self.serving = False
                raise WorkbookOutOfBoundsError(text)
            case ("damaged", str(text)):
                self.serving = False
                raise WorkbookDamagedError(text)
            case ("failed", str(text)):
                self.serving = False
                self.over = True
                raise WorkbookReadingError(text)
            case ("closed", int(address_space), int(resident)):
                self.serving = False
                self.over = True
                self.peak = ReadingPeak(address_space, resident)
            case _:
                pass
        return message

    def _unexpected(self, message: tuple[Any, ...] | None = None) -> WorkbookReadingError:
        """Give the failure of a process apart that sent what was not asked, and end it."""
        self.serving = False
        self.over = True
        self.process.kill()
        what = "an object that is no value of a cell" if message is None else repr(message[0])
        return WorkbookReadingError(f"the process apart sent {what}")

    def open(self, content: bytes) -> ApartWorkbook:
        """Wait for the process apart to be ready, give it the workbook, and its tabs."""
        if self.receive() != ("ready",):
            msg = "the process apart did not say it was ready"
            raise WorkbookReadingError(msg)
        self.ready = self.serving = True
        try:
            self.connection.send_bytes(content)
        except OSError:
            raise self._ended(_ENDED) from None
        match self.receive():
            case ("titles", titles):
                return ApartWorkbook(self, [str(title) for title in titles])
            case unexpected:
                raise self._unexpected(unexpected)

    def rows(self, asked: TabRows) -> list[tuple[Any, ...]]:
        """Ask the rows of a tab, bounded by the process apart, and give them as they come."""
        if not self.serving:
            msg = "the process apart reads no more"
            raise WorkbookReadingError(msg)
        try:
            self.connection.send(
                (asked.tab, asked.min_row, asked.max_row, asked.min_col, asked.max_col)
            )
        except OSError:
            raise self._ended(_ENDED) from None
        rows: list[tuple[Any, ...]] = []
        while True:
            match self.receive():
                case ("rows", chunk):
                    rows.extend(tuple(row) for row in chunk)
                case ("end",):
                    return rows
                case unexpected:
                    raise self._unexpected(unexpected)

    def close(self) -> None:
        """End the process apart: let it close the workbook and give its peaks, or kill it.

        Whatever ends this, even an interruption, the process apart is killed if it still runs, and
        waited for.
        """
        try:
            with suppress(
                WorkbookOutOfBoundsError,
                WorkbookDamagedError,
                WorkbookReadingError,
                OSError,
                subprocess.TimeoutExpired,
            ):
                if self.serving:
                    self.connection.send(None)
                while self.ready and not self.over:
                    self.receive()
                self.process.wait(STARTUP)
        finally:
            self.process.kill()
            self.process.wait()
            self.connection.close()
        if self.peak is not None:
            logger.debug(
                "exchanges.workbook_read",
                address_space=self.peak.address_space,
                resident=self.peak.resident,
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
        tabs read in all, the process apart refuses them as the rows come (``OpenedWorkbook``).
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


def _read(connection: Connection, content: bytes) -> None:
    """Open the workbook, give its tabs, then the rows of each tab asked, until asked none.

    The rows go by chunks of ``CHUNK`` cells as openpyxl gives them, each refused as it comes: the
    process apart holds a chunk, never a tab.
    """
    with opened_here(content) as opened:
        tabs = opened.worksheets
        connection.send(("titles", [str(tab.title) for tab in tabs]))
        while (asked := connection.recv()) is not None:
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
                    connection.send(("rows", chunk))
                    chunk, cells = [], 0
            connection.send(("rows", chunk))
            connection.send(("end",))


def serve_reading(descriptor: int, limit: int) -> None:
    """Read a workbook under ``limit`` bytes of address space, for the process that started it.

    The limit is set before anything of the workbook is received. What the reading refuses or meets
    is sent back, then the peaks; an error of the code is raised once sent, its trace on the
    standard error of the process that serves.
    """
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    with Connection(descriptor) as connection:
        connection.send(("ready",))
        try:
            _read(connection, connection.recv_bytes())
        except MemoryError:
            connection.send(("memory",))
        except WorkbookOutOfBoundsError as error:
            connection.send(("refused", str(error)))
        except DAMAGES as error:
            connection.send(("damaged", f"{type(error).__name__}: {error}"))
        except Exception as error:
            connection.send(("failed", f"{type(error).__name__}: {error}"))
            raise
        connection.send(("closed", *_peaks()))
