# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How long the marking holds the rows of the tasks and of the nodes (US-4870/L2, #6753).

A marking is one transaction of the worker (``run_marking``): its locks are taken as it goes and
let go together, at its end. The write of another request that meets a row held waits for it, to
the lock timeout of the API (10 s, US-5080); the figure that says whether the marking can make it
wait that long is the time between the first statement that writes or locks a row of a task or of
a node, and the end of the transaction — never the whole duration of the marking, which also reads.

``holding`` reads it in the transaction of a run: the first statement sent that inserts, updates or
deletes a row of ``task`` or of ``node``, or selects one ``FOR UPDATE``, to the end of the block,
then of the statements deferred to the commit, made immediate there (``SET CONSTRAINTS ALL
IMMEDIATE``): a transaction rolled back never fires them, and the commit of the service does.
The lock of the revision, taken first, is held for the whole block.

The window of the rows is a lower bound of what a write waits: the marking first locks the cost
structures (``locking_order``, ``own_estimates.py``), which a write of the tree takes first as
well, so the wait of a write lies between the window of the rows and the lock of the revision. The
statement that opens the window may also be a false positive: ``FOR UPDATE OF revision`` joined to
``node`` matches as a lock of a row of a node although it locks the revision alone.
"""

import re
from contextlib import contextmanager
from dataclasses import dataclass
from time import perf_counter
from typing import TYPE_CHECKING

from sqlalchemy import event, text

if TYPE_CHECKING:
    from collections.abc import Generator

    from sqlalchemy.orm import Session

# A write of a row of a task or of a node, or a lock taken on one by a reading: the tables named
# whole (``task_link`` is no task), in the statement, wherever a common table expression puts it.
_WRITES = re.compile(r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+\"?(?:node|task)\"?(?![\w\"])")
_LOCKS = re.compile(r"\bFOR\s+(?:NO\s+KEY\s+)?UPDATE\b")
_READS = re.compile(r"\b(?:FROM|JOIN)\s+\"?(?:node|task)\"?(?![\w\"])")


@dataclass(slots=True)
class Hold:
    """The seconds a block held its locks: the revision's from its start, the rows' from the first.

    ``rows`` is none when no statement of the block wrote or locked a row of a task or of a node.
    """

    revision: float = 0.0
    rows: float | None = None


def takes_rows(statement: str) -> bool:
    """Tell whether a statement writes or locks a row of a task or of a node."""
    return _WRITES.search(statement) is not None or (
        _LOCKS.search(statement) is not None and _READS.search(statement) is not None
    )


@contextmanager
def holding(session: Session) -> Generator[Hold]:
    """Read, in the block, how long the transaction holds the revision and the rows of the plan.

    The block ends with a flush and the constraints deferred made immediate, inside what is timed;
    nothing is committed: the caller rolls the transaction back.
    """
    connection = session.connection()
    first: list[float] = []
    held = Hold()

    def watch(_connection: object, _cursor: object, statement: str, *_rest: object) -> None:
        if not first and takes_rows(statement):
            first.append(perf_counter())

    started = perf_counter()
    event.listen(connection, "before_cursor_execute", watch)
    try:
        yield held
        session.flush()
        connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
        ended = perf_counter()
    finally:
        event.remove(connection, "before_cursor_execute", watch)
    held.revision = ended - started
    held.rows = ended - first[0] if first else None
