# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of a statement held to its index by its writing share (sql.md, « Le test »).

They play again the statements the service sends on the nodes and on the lines, under ``EXPLAIN
(ANALYZE)``, on its connection, each planned with its values or as the generic plan a connection
keeps, and count the rows read of a partition: no duration.
"""

import json
import re
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

import psycopg
import pytest
from sqlalchemy import event, text

if TYPE_CHECKING:
    from collections.abc import Generator

    from sqlalchemy import Connection

PLANS = ("force_custom_plan", "force_generic_plan")
each_plan = pytest.mark.parametrize("plan_mode", PLANS, ids=["custom", "generic"])
PARAMETER = re.compile(r"%\((\w+)\)s")

# The nodes of a structure, lines all.
WRITE_NODES = text(
    "INSERT INTO node (project_id, id, revision_id, structure_id, lineage_id, kind, rank,"
    " created_at, updated_at) SELECT :project, uuidv7(), :revision, :structure, uuidv7(),"
    " 'estimate_line', number, now(), now() FROM generate_series(1, :lines) AS number"
)


def explained(cursor: Any, statement: str, parameters: Any, plan_mode: str) -> dict[str, Any]:
    """Run a statement as prepared, under a mode of the plan cache, and give its plan."""
    connection: psycopg.Connection[Any] = cursor.connection
    names = list(dict.fromkeys(PARAMETER.findall(statement)))
    numbered = PARAMETER.sub(lambda found: f"${1 + names.index(found[1])}", statement)
    connection.execute(f"SET LOCAL plan_cache_mode = {plan_mode}".encode())
    connection.execute(f"PREPARE played AS {numbered}".encode())
    given = f" ({', '.join(['%s'] * len(names))})" if names else ""
    # The values of ``EXECUTE`` are written in its text: a utility takes no parameter.
    row = (
        psycopg.ClientCursor(connection)
        .execute(
            f"EXPLAIN (ANALYZE, FORMAT JSON) EXECUTE played{given}".encode(),
            [parameters[each] for each in names],
        )
        .fetchone()
    )
    assert row is not None
    held = row[0]
    connection.execute("DEALLOCATE played")
    return (json.loads(held) if isinstance(held, str) else held)[0]["Plan"]


@contextmanager
def played(connection: Connection, plan_mode: str) -> Generator[list[dict[str, Any]]]:
    """Collect the plan of each statement on the lines or the nodes, run as the service sends it."""
    plans: list[dict[str, Any]] = []

    def hear(_connection: Any, cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        if "FROM node" in statement or "FROM estimate_line" in statement:
            plans.append(explained(cursor, statement, parameters, plan_mode))

    event.listen(connection, "before_cursor_execute", hear)
    try:
        yield plans
    finally:
        event.remove(connection, "before_cursor_execute", hear)


def rows_read(plan: dict[str, Any], partition: str) -> int:
    """Count the rows a plan reads of a partition, kept or not, in its whole tree.

    With the entries a bitmap lists of its primary key, which no row of the table shows.
    """
    own = 0
    if plan.get("Index Name") == f"{partition}_pkey" and plan["Node Type"] == "Bitmap Index Scan":
        own = round(plan["Actual Rows"] * plan["Actual Loops"])
    if plan.get("Relation Name") == partition:
        each = plan["Actual Rows"] + plan.get("Rows Removed by Filter", 0)
        own = round(each * plan["Actual Loops"])
    return own + sum(rows_read(child, partition) for child in plan.get("Plans", ()))
