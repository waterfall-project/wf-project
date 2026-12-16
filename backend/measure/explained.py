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
from typing import TYPE_CHECKING, Any, cast

from sqlalchemy import text
from sqlalchemy.engine import URL

from measure.target import HOST, MeasureError, port_from_environment

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping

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
_MILLISECOND = 1000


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


@dataclass(slots=True)
class Explained:
    """The parts of an operation, read in the plans of its statements.

    ``statements`` by what each writes — ``insert node``, ``update estimate_line`` — or ``select``;
    ``triggers`` by trigger, a foreign key under ``fk <constraint>``, each with the table it is
    fired on (its partitions counted under it); ``selected`` the text of each ``select``, and how
    many times it was sent: what tells a reading of the operation from any other.
    """

    statements: dict[str, Part] = field(default_factory=dict[str, Part])
    triggers: dict[tuple[str, str], Part] = field(default_factory=dict[tuple[str, str], Part])
    selected: Counter[str] = field(default_factory=Counter[str])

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
            name = f"fk {constraint}" if constraint else str(trigger.get("Trigger Name"))
            table = roots.get(str(trigger.get("Relation")), str(trigger.get("Relation")))
            counted = self.triggers.setdefault((name, table), Part())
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
    explained = Explained()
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
