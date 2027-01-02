# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a long write costs its transaction, read while it runs and then rolled back (US-5420).

``watching`` runs a block in the transaction of a session and reads: its duration, its statements,
the longest of them — what the bound of a statement of the API is held against (30 s, US-5080) —,
and how long its locks are held — what the bound of a wait is held against (10 s): from the first
statement that takes one to the end of the transaction (``locked``), and from the first statement
that writes or locks a row of a task or of a node (``rows``, ``measure.locks``). The block ends as
the commit of the service does, its flush and its deferred constraints inside what is timed; the
commit itself is not measured, and nothing is committed: the caller rolls the transaction back.

A statement sent with many rows of parameters is one here, timed whole: its duration is an upper
bound of each statement the server bounds. ``counting`` counts the calls of functions of the
service, by ``sys.monitoring`` on their code alone, and the seconds inside them.
"""

import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass, field
from time import perf_counter
from typing import TYPE_CHECKING, Any

from sqlalchemy import event

from measure.locks import holding

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from types import CodeType

    from sqlalchemy.orm import Session

# A statement that takes a lock held to the end of the transaction: a row locked by a reading or
# by a write, or an advisory lock of the transaction.
_LOCKS = re.compile(
    r"\bFOR\s+(?:NO\s+KEY\s+UPDATE|UPDATE|KEY\s+SHARE|SHARE)\b"
    r"|\bpg_advisory_xact_lock"
    r"|\b(?:INSERT\s+INTO|DELETE\s+FROM)\b"
    r"|(?<!FOR )(?<!KEY )\bUPDATE\s"
)
_SHOWN = 160
_TOOL = 4


@dataclass(slots=True)
class Watched:
    """What a block cost its transaction, in seconds and statements."""

    seconds: float = 0.0
    statements: int = 0
    longest: float = 0.0
    longest_statement: str = ""
    locked: float = 0.0
    rows: float = 0.0


def takes_lock(statement: str) -> bool:
    """Tell whether a statement takes a lock its transaction holds to its end."""
    return _LOCKS.search(statement) is not None


@contextmanager
def watching(session: Session) -> Generator[Watched]:
    """Read what the block costs the transaction of ``session``, which the caller rolls back."""
    connection = session.connection()
    watched = Watched()
    first_lock: list[float] = []
    sent: list[float] = []

    def before(_connection: object, _cursor: object, statement: str, *_rest: object) -> None:
        now = perf_counter()
        sent.append(now)
        if not first_lock and takes_lock(statement):
            first_lock.append(now)

    def after(_connection: object, _cursor: object, statement: str, *_rest: object) -> None:
        taken = perf_counter() - sent.pop()
        watched.statements += 1
        if taken > watched.longest:
            watched.longest = taken
            watched.longest_statement = " ".join(statement.split())[:_SHOWN]

    event.listen(connection, "before_cursor_execute", before)
    event.listen(connection, "after_cursor_execute", after)
    try:
        started = perf_counter()
        with holding(session) as held:
            yield watched
        ended = perf_counter()
    finally:
        event.remove(connection, "before_cursor_execute", before)
        event.remove(connection, "after_cursor_execute", after)
    watched.seconds = ended - started
    watched.locked = ended - first_lock[0] if first_lock else 0.0
    watched.rows = held.rows or 0.0


@dataclass(slots=True)
class Calls:
    """The calls of one function during a block, and the seconds spent inside them."""

    count: int = 0
    seconds: float = 0.0
    entered: list[float] = field(default_factory=list[float])


@contextmanager
def counting(*functions: Callable[..., Any]) -> Generator[tuple[Calls, ...]]:
    """Count the calls of each function during the block, in the order given.

    Only the code of these functions is instrumented. A call an exception leaves is counted, its
    seconds not: the block of a measure fails with it.
    """
    calls = tuple(Calls() for _ in functions)
    codes: dict[CodeType, Calls] = {
        function.__code__: each for function, each in zip(functions, calls, strict=True)
    }

    def started(code: CodeType, _offset: int) -> None:
        each = codes[code]
        each.count += 1
        each.entered.append(perf_counter())

    def returned(code: CodeType, _offset: int, _value: object) -> None:
        each = codes[code]
        each.seconds += perf_counter() - each.entered.pop()

    monitoring = sys.monitoring
    events = monitoring.events
    monitoring.use_tool_id(_TOOL, "measure")
    try:
        monitoring.register_callback(_TOOL, events.PY_START, started)
        monitoring.register_callback(_TOOL, events.PY_RETURN, returned)
        for code in codes:
            monitoring.set_local_events(_TOOL, code, events.PY_START | events.PY_RETURN)
        yield calls
    finally:
        for code in codes:
            monitoring.set_local_events(_TOOL, code, 0)
        monitoring.register_callback(_TOOL, events.PY_START, None)
        monitoring.register_callback(_TOOL, events.PY_RETURN, None)
        monitoring.free_tool_id(_TOOL)
