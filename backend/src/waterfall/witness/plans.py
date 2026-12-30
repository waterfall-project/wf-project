# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The plan of the guard of the lines, taken anew as the loading of the witness grows (US-5370).

The guard ``estimate_line_refuse_marked_change`` (migration ``0076``) judged what a statement wrote
by a query that joined ``node`` to it, until ``0084``, since which it reads the revision each line
bears. The query has no parameter: PostgreSQL plans it once in a session and keeps the plan. The
loading is one transaction, which first writes lines when the partition of ``node`` of its project
holds a few rows: the plan taken then read the partition whole, and nothing made it stale while the
partition grew to tens of thousands of rows. The core updates lines row by row, a batch at a time:
each row then read them all, over half of the time of the loading
(docs/measures/branches/witness-loading-cause.json).

``DISCARD PLANS`` before each batch makes the guard plan again on the partition as it stands. It
writes nothing, changes no rule, and leaves the statements the driver prepared in place. It is set
on the engine of the loading of the witness alone, never on that of the service, whose own case is
#7631. The guard without that join (``0084``, US-5760) should make it useless: this module goes once
the loading is measured without it.
"""

from typing import TYPE_CHECKING

from sqlalchemy import event

if TYPE_CHECKING:
    from sqlalchemy import Connection, Engine

# How the core's updates of the lines of an estimate begin, as SQLAlchemy writes them.
_UPDATE_OF_LINES = "UPDATE estimate_line "


def _discard(connection: Connection, _cursor: object, statement: str, *rest: object) -> None:
    """Drop the plans the session keeps, before a batch of updates of lines.

    The listener's last argument tells a batch (``executemany``) from a statement alone.
    """
    if rest[-1] and statement.startswith(_UPDATE_OF_LINES):
        connection.exec_driver_sql("DISCARD PLANS")


def replan_guard_of_lines(engine: Engine) -> None:
    """Have the sessions of an engine plan the guard of the lines again before each batch."""
    event.listen(engine, "before_cursor_execute", _discard)
