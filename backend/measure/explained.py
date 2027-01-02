# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The part of each trigger and of each foreign key in an operation, from the plans it executes.

The measure of the branches (US-4870, EP-45, #5714) decomposes the opening of a revision: what each
trigger costs, and each foreign key of the nodes and of the lines, whose checks are triggers of the
server PostgreSQL times with the others. ``auto_explain`` writes the plan of every statement the
operation sends, executed and timed, with the time and the calls of each trigger it fired — those of
the foreign keys under the name of their constraint (``Trigger for constraint``) —, and the server
hands each plan to the session as a notice, which the probe reads (``explaining``).

The module is loaded and its settings laid by the owner of the tables, a superuser on the platform
of the workstation (``POSTGRES_USER``, ``deploy/compose/compose.service.yaml``): the measure opens a
session as that owner, then takes the role of the service (``SET LOCAL ROLE``), under which the
operation runs as the API runs it; the probe leaves the role to lay its settings and takes it again.
Every setting is local to the transaction, which the measure rolls back. A trigger deferred to the
commit (``revision_indicator_refuse_outside_marking``, migration ``0032``) is never fired there,
and is not counted.
"""

import json
import os
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from statistics import median
from typing import TYPE_CHECKING, Any, cast

from sqlalchemy import text
from sqlalchemy.engine import URL

from measure.figures import ratio, summarise
from measure.report import Measure
from measure.target import HOST, MeasureError, port_from_environment

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping, Sequence

    from psycopg import Connection
    from psycopg.errors import Diagnostic
    from sqlalchemy.orm import Session

OWNER = "waterfall"
"""The owner of the tables on the platform of the workstation, its superuser."""

_LOAD = "LOAD 'auto_explain'"
_SETTINGS = (
    "SET LOCAL auto_explain.log_analyze = on",
    "SET LOCAL auto_explain.log_triggers = on",
    "SET LOCAL auto_explain.log_timing = on",
    "SET LOCAL auto_explain.log_format = json",
    "SET LOCAL auto_explain.log_nested_statements = off",
    # A notice reaches the session and stays out of the log of the server.
    "SET LOCAL auto_explain.log_level = notice",
    "SET LOCAL client_min_messages = notice",
)
_ON = "SET LOCAL auto_explain.log_min_duration = 0"
_OFF = "SET LOCAL auto_explain.log_min_duration = -1"
_RESET = "RESET ROLE"
_PLAN = "plan:"
_ROOTS = text(
    """
    SELECT c.relname::text, coalesce(pg_partition_root(c.oid)::regclass::text, c.relname::text)
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = current_schema()
    WHERE c.relkind IN ('r', 'p')
    """
)
# Every foreign key, under each name it bears: that of its table, and that a partition, of its table
# or of the table it references, gives its own; with the table it references.
_KEYS = text(
    """
    WITH RECURSIVE held AS (
        SELECT oid, oid AS root FROM pg_constraint WHERE contype = 'f' AND conparentid = 0
        UNION ALL
        SELECT part.oid, held.root FROM pg_constraint part JOIN held ON part.conparentid = held.oid
    )
    SELECT DISTINCT part.conname::text, root.conname::text, referenced.relname::text,
           referenced.relkind = 'p'
    FROM held
    JOIN pg_constraint part ON part.oid = held.oid
    JOIN pg_constraint root ON root.oid = held.root
    JOIN pg_class referenced ON referenced.oid = root.confrelid
    JOIN pg_namespace n ON n.oid = root.connamespace AND n.nspname = current_schema()
    """
)
# How a foreign key is named among the triggers of a plan (``Explained``).
_FOREIGN_KEY = "fk "
_MICROSECOND = 1000


def owner_address_from_environment() -> str:
    """Give the address of the database of the platform as its owner, from the environment.

    The password is the platform's (``WATERFALL_POSTGRES_PASSWORD``), the port the slot's.
    """
    password = os.environ.get("WATERFALL_POSTGRES_PASSWORD")
    if not password:
        message = "WATERFALL_POSTGRES_PASSWORD is not set: the guide, 'Commandes'"
        raise MeasureError(message)
    url = URL.create(
        "postgresql",
        username=OWNER,
        password=password,
        host=HOST,
        port=port_from_environment(),
        database="waterfall",
    )
    return url.render_as_string(hide_password=False)


@dataclass(slots=True)
class Part:
    """What a statement or a trigger took over an operation: milliseconds, and how many times."""

    milliseconds: float = 0.0
    calls: int = 0


@dataclass(frozen=True, slots=True)
class Key:
    """A foreign key: its name on its table, the table it references, partitioned or not."""

    name: str
    references: str
    partitioned: bool


@dataclass(slots=True)
class Explained:
    """The parts of an operation, read in the plans of its statements.

    ``statements`` by what each writes — ``insert node``, ``update estimate_line`` — or ``select``;
    ``triggers`` by trigger, a foreign key under ``fk <constraint>``, each with the table it is
    fired on (its partitions counted under it); ``selected`` the text of each ``select``, and how
    many times it was sent: what tells a reading of the operation from any other.

    ``keys`` the foreign keys by every name they bear; ``referenced`` their triggers, by whether the
    table referenced is partitioned, then whether the statement deleted — what follows the key, the
    rows of the cascade with what they fire in their turn — or wrote a row the key checks.
    """

    statements: dict[str, Part] = field(default_factory=dict[str, Part])
    triggers: dict[tuple[str, str], Part] = field(default_factory=dict[tuple[str, str], Part])
    selected: Counter[str] = field(default_factory=Counter[str])
    keys: Mapping[str, Key] = field(default_factory=dict[str, Key])
    referenced: dict[tuple[bool, bool], Part] = field(default_factory=dict[tuple[bool, bool], Part])

    def add_plan(self, plan: Mapping[str, Any], roots: Mapping[str, str]) -> None:
        """Count one plan: its duration under what it writes, then each trigger it fired."""
        top = plan.get("Plan", {})
        operation = top.get("Operation")
        relation = top.get("Relation Name")
        kind = "select" if operation is None else f"{str(operation).lower()} {relation}"
        part = self.statements.setdefault(kind, Part())
        part.milliseconds += float(top.get("Actual Total Time", 0.0))
        part.calls += 1
        if operation is None:
            self.selected[str(plan.get("Query Text", ""))] += 1
        for trigger in plan.get("Triggers", ()):
            constraint = trigger.get("Constraint Name")
            key = self.keys.get(str(constraint)) if constraint else None
            named = constraint if key is None else key.name
            name = f"{_FOREIGN_KEY}{named}" if constraint else str(trigger.get("Trigger Name"))
            table = roots.get(str(trigger.get("Relation")), str(trigger.get("Relation")))
            parts = [self.triggers.setdefault((name, table), Part())]
            if key is not None:
                under = (key.partitioned, operation == "Delete")
                parts.append(self.referenced.setdefault(under, Part()))
            for counted in parts:
                counted.milliseconds += float(trigger.get("Time", 0.0))
                counted.calls += int(trigger.get("Calls", 0))


def parse_notice(message: str) -> dict[str, Any] | None:
    """Give the plan a notice of ``auto_explain`` carries, ``None`` for any other notice."""
    head, separator, body = message.partition(_PLAN)
    if not separator or not head.startswith("duration:"):
        return None
    plan: object = json.loads(body)
    return cast("dict[str, Any]", plan) if isinstance(plan, dict) else None


def _execute(session: Session, statements: tuple[str, ...]) -> None:
    for statement in statements:
        session.execute(text(statement))


def _taking(role: str) -> str:
    """Give the statement that takes a role for the rest of the transaction, its name quoted."""
    quoted = role.replace('"', '""')
    return f'SET LOCAL ROLE "{quoted}"'


def as_service(session: Session, role: str) -> None:
    """Load the probe in the owner's session, then take ``role``, the service's, in it."""
    _execute(session, (_LOAD, *_SETTINGS, _taking(role)))


@contextmanager
def explaining(session: Session, role: str) -> Generator[Explained]:
    """Read the plans of the statements the block sends, in a session ``as_service`` made.

    ``role`` the role of the service the session took.

    The role is left to lay the duration from which a plan is written, then taken again; the same
    after the block, when it ends normally: an error leaves the transaction aborted, which takes no
    statement any more and which the measure rolls back, the error raised as it is. The notices
    that are no plan are left aside.
    """
    roots = {str(name): str(root) for name, root in session.execute(_ROOTS).all()}
    keys = {
        str(name): Key(str(key), str(table), bool(partitioned))
        for name, key, table, partitioned in session.execute(_KEYS).all()
    }
    explained = Explained(keys=keys)
    connection = cast("Connection[Any]", session.connection().connection.driver_connection)

    def heard(diagnostic: Diagnostic) -> None:
        plan = parse_notice(diagnostic.message_primary or "")
        if plan is not None:
            explained.add_plan(plan, roots)

    _execute(session, (_RESET, _ON, _taking(role)))
    connection.add_notice_handler(heard)
    try:
        yield explained
    finally:
        connection.remove_notice_handler(heard)
    # Not on an error: the transaction is aborted then, and the measure rolls it back whole.
    _execute(session, (_RESET, _OFF, _taking(role)))


_NOTES = (
    (
        "passes as the owner of the tables, each statement of the operation explained and timed "
        "node by node: its parts are read against the total of these passes, slower than the timed "
        "runs"
    ),
    "a trigger deferred to the commit is never fired in a transaction rolled back",
    (
        "keys checked: a row written whose reference is looked up; keys followed: a row deleted "
        "whose references are, the cascade included with what it fires"
    ),
)


def _medians[K](passes: Sequence[Mapping[K, Part]]) -> list[tuple[K, float, int]]:
    """Give the parts of the passes, the longest first: the median of each, and its last calls."""
    calls = {key: part.calls for each in passes for key, part in each.items()}
    none = Part()
    return sorted(
        (
            (key, median(each.get(key, none).milliseconds for each in passes), count)
            for key, count in calls.items()
        ),
        key=lambda item: -item[1],
    )


def _key_facts(passes: Sequence[Explained]) -> dict[str, float]:
    """Give what the keys cost, to a partitioned table and to a plain one, in all and by call."""
    facts: dict[str, float] = {}
    for (partitioned, followed), milliseconds, calls in sorted(
        _medians([each.referenced for each in passes]), key=lambda item: item[0], reverse=True
    ):
        to = "partitioned" if partitioned else "plain"
        name = f"keys_to_{to}_{'followed' if followed else 'checked'}"
        facts[f"{name}_median_ms"] = round(milliseconds, 1)
        facts[f"{name}_calls"] = calls
        facts[f"{name}_us_per_call"] = round(ratio(milliseconds, calls) * _MICROSECOND, 1)
    return facts


def decomposition(name: str, explained: Sequence[Explained], seconds: Sequence[float]) -> Measure:
    """Give the parts of an operation read in its plans: the median of each over the passes."""
    trigger_parts = _medians([each.triggers for each in explained])
    statement_parts = _medians([each.statements for each in explained])
    by_table: dict[str, float] = {}
    for (key, table), value, _ in trigger_parts:
        if key.startswith(_FOREIGN_KEY):
            by_table[table] = by_table.get(table, 0.0) + value
    user = sum(value for (key, _), value, _ in trigger_parts if not key.startswith(_FOREIGN_KEY))
    return Measure(
        name=name,
        summary=summarise(list(seconds)),
        facts={
            "triggers_median_ms": round(user, 1),
            "foreign_keys_median_ms": round(sum(by_table.values()), 1),
            "statements_median_ms": round(sum(value for _, value, _ in statement_parts), 1),
            **_key_facts(explained),
            **{
                f"foreign_keys_on_{table}_median_ms": round(value, 1)
                for table, value in sorted(by_table.items(), key=lambda item: -item[1])
            },
        },
        rows=(
            *(
                {"trigger": key, "table": table, "median_ms": round(value, 1), "calls": calls}
                for (key, table), value, calls in trigger_parts
            ),
            *(
                {"statement": kind, "median_ms": round(value, 1), "count": calls}
                for kind, value, calls in statement_parts
            ),
        ),
        notes=_NOTES,
    )
