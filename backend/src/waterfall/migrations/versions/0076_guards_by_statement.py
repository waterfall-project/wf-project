# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The guards of a marked revision judge a statement, not each of its rows (EP-45, US-4900, #5714).

The guard ``<table>_refuse_marked_change`` of each revised table the copy of a revision fills — the
nodes, their tasks and links (``0022``), the lines and the images of the estimate (``0025``), the
indicators (``0032``), the evaluations and reviews of the risks (``0035``), the links in conflict
(``0044``), the abandonments (``0062``) — ran once per row, before it: about 2.4 s for the lines of
the estimate alone on an opening of 118 000 lines (#5714). It now runs once per statement, after
it, with the rows the statement wrote (its transition tables): one query judges whether a row
written belongs to a marked revision, and takes once per revision written the shared lock each row
took (``FOR KEY SHARE``), which holds the marking off a write under way (#2104). The rule and its
refusal do not change: ``a row of a marked revision is never written: <verb> refused``,
``restrict_violation``, owner included. A refusal after the writing undoes the statement, and the
transaction, as the refusal before it did.

A trigger with transition tables names a single event: each table has three, ``<table>_refuse_
marked_insert``, ``_update`` and ``_delete``, on the partitioned table, which see the rows of every
partition the statement wrote; the function keeps its name. A statement trigger of the parent is
not cloned on a partition: a statement that names a partition itself is not judged. The service
holds no right on a partition (``create_project_partitions``, the owner's), and the owner of the
tables may turn any guard off already.

A row reaches its revision as its guard read it: by its own ``revision_id``, or, for a task and a
line, through its node. A task or a line deleted by the cascade of its node finds the node gone,
which the guard of the node judged.

The guards of ``revision`` and ``cost_structure``, which see a few rows only, stay by row. No key
is changed: the design stops none on the figures of US-4870 (EP-45, "Décisions").

The triggers change under the exclusive lock of the tables, awaited ``LOCK_WAIT`` at most at a
time, in a savepoint that, refused, gives back every lock it took, and tried again after
``LOCK_RETRY_SECONDS`` (``docs/dev/sql.md``, rule 6), as ``0075`` does. The descent puts back the
guards by row, function and trigger, as their migrations wrote them. No data changes.
"""

import logging
import time
from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op
from psycopg.errors import LockNotAvailable
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

logger = logging.getLogger(__name__)

revision: str = "0076"
down_revision: str | None = "0075"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# How long the step that takes the exclusive locks of the tables waits for them, and the pause
# before it tries again; a WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at
# most. Not imported from ``0075``: a migration stays on its own.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0

# The tables whose rows name their revision, and those whose rows reach it through their node.
BY_REVISION = (
    "node",
    "task_link",
    "revision_rate",
    "revision_role",
    "revision_calendar",
    "revision_category",
    "revision_indicator",
    "risk_evaluation",
    "risk_review",
    "task_link_conflict",
    "own_estimate_abandonment",
)
BY_NODE = ("task", "estimate_line")
TABLES = (*BY_REVISION, *BY_NODE)
VERBS = ("insert", "update", "delete")

# --- By statement --------------------------------------------------------------------------------

# The revisions of the rows a statement wrote, ``<written>`` the rows: a row's own, or its node's.
REVISIONS_BY_REVISION = "SELECT written.revision_id FROM <written> AS written"
REVISIONS_BY_NODE = (
    "SELECT node.revision_id FROM public.node "
    "WHERE (node.project_id, node.id) IN "
    "(SELECT written.project_id, written.node_id FROM <written> AS written)"
)
# What each verb wrote: the rows it inserted, those it deleted, an update both their states.
WRITTEN = {
    "INSERT": "new_rows",
    "DELETE": "old_rows",
    "UPDATE": "(SELECT * FROM old_rows UNION ALL SELECT * FROM new_rows)",
}
# The revisions written, each locked once, in the order of their identifiers, then judged.
JUDGED = """
        SELECT bool_or(touched.status = 'marked') INTO marked FROM (
            SELECT revision.status FROM public.revision
            WHERE revision.id IN (<revisions>)
            ORDER BY revision.id FOR KEY SHARE
        ) AS touched;"""
BY_STATEMENT = """
CREATE OR REPLACE FUNCTION <table>_refuse_marked_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    marked boolean;
BEGIN
    IF TG_OP = 'INSERT' THEN<judged INSERT>
    ELSIF TG_OP = 'UPDATE' THEN<judged UPDATE>
    ELSE<judged DELETE>
    END IF;
    IF marked THEN
        RAISE EXCEPTION 'a row of a marked revision is never written: % refused', TG_OP
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NULL;
END
$$;
CREATE TRIGGER <table>_refuse_marked_insert AFTER INSERT ON <table>
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT EXECUTE FUNCTION <table>_refuse_marked_change();
CREATE TRIGGER <table>_refuse_marked_update AFTER UPDATE ON <table>
REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows
FOR EACH STATEMENT EXECUTE FUNCTION <table>_refuse_marked_change();
CREATE TRIGGER <table>_refuse_marked_delete AFTER DELETE ON <table>
REFERENCING OLD TABLE AS old_rows
FOR EACH STATEMENT EXECUTE FUNCTION <table>_refuse_marked_change();
"""


def by_statement(table: str) -> str:
    """Give the guard of a table by statement: its function and its three triggers."""
    revisions = REVISIONS_BY_NODE if table in BY_NODE else REVISIONS_BY_REVISION
    guard = BY_STATEMENT
    for verb, written in WRITTEN.items():
        judged = JUDGED.replace("<revisions>", revisions.replace("<written>", written))
        guard = guard.replace(f"<judged {verb}>", judged)
    return guard.replace("<table>", table)


# --- By row, as the migrations of the tables wrote them ------------------------------------------

# The form of ``0022`` and ``0025``: the reading of the revision on one line.
ROW_READING_BY_REVISION = "FROM public.revision WHERE revision.id = <row>.revision_id FOR KEY SHARE"
ROW_READING_BY_NODE = (
    "FROM public.node JOIN public.revision ON revision.id = node.revision_id "
    "WHERE node.project_id = <row>.project_id AND node.id = <row>.node_id "
    "FOR KEY SHARE OF revision"
)
# The form of ``0032``, ``0035``, ``0044`` and ``0062``: on two lines.
ROW_READING_ON_TWO_LINES = (
    "FROM public.revision\n        WHERE revision.id = <row>.revision_id FOR KEY SHARE"
)
ON_TWO_LINES = (
    "revision_indicator",
    "risk_evaluation",
    "risk_review",
    "task_link_conflict",
    "own_estimate_abandonment",
)
BY_ROW = """
CREATE OR REPLACE FUNCTION <table>_refuse_marked_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    status text;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        SELECT revision.status INTO status <revision of OLD>;
        IF status = 'marked' THEN
            RAISE EXCEPTION 'a row of a marked revision is never written: % refused', TG_OP
                USING ERRCODE = 'restrict_violation';
        END IF;
    END IF;
    IF TG_OP <> 'DELETE' THEN
        SELECT revision.status INTO status <revision of NEW>;
        IF status = 'marked' THEN
            RAISE EXCEPTION 'a row of a marked revision is never written: % refused', TG_OP
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN NEW;
    END IF;
    RETURN OLD;
END
$$;
CREATE TRIGGER <table>_refuse_marked_change BEFORE INSERT OR UPDATE OR DELETE
ON <table> FOR EACH ROW EXECUTE FUNCTION <table>_refuse_marked_change();
"""


def by_row(table: str) -> str:
    """Give the guard of a table by row, its function as its migration wrote it, and its trigger."""
    if table in BY_NODE:
        reading = ROW_READING_BY_NODE
    elif table in ON_TWO_LINES:
        reading = ROW_READING_ON_TWO_LINES
    else:
        reading = ROW_READING_BY_REVISION
    return (
        BY_ROW.replace("<revision of OLD>", reading.replace("<row>", "OLD"))
        .replace("<revision of NEW>", reading.replace("<row>", "NEW"))
        .replace("<table>", table)
    )


# --- The change, under brief locks --------------------------------------------------------------


def _to_statement() -> None:
    for table in TABLES:
        op.execute(f"DROP TRIGGER {table}_refuse_marked_change ON {table}")
        op.execute(by_statement(table))


def _to_row() -> None:
    for table in TABLES:
        for verb in VERBS:
            op.execute(f"DROP TRIGGER {table}_refuse_marked_{verb} ON {table}")
        op.execute(by_row(table))


def _locking_briefly(step: Callable[[], None], name: str) -> None:
    """Run the step on the tables, waiting ``LOCK_WAIT`` at most for their locks, until it goes."""
    bind = op.get_bind()
    before = bind.scalar(sa.text("SELECT current_setting('lock_timeout')"))
    bind.execute(sa.select(sa.func.set_config("lock_timeout", LOCK_WAIT, sa.true())))
    refused = 0
    last_logged: float | None = None
    while True:
        try:
            with bind.begin_nested():
                step()
        except OperationalError as error:
            if not isinstance(error.orig, LockNotAvailable):
                raise
            refused += 1
            now = time.monotonic()
            if last_logged is None or now - last_logged >= LOG_EVERY_SECONDS:
                logger.warning(
                    "lock refused %s time(s) since the last warning: tables %s, step %s, "
                    "trying again in %ss",
                    refused,
                    ", ".join(TABLES),
                    name,
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Turn the guards of the tables the copy fills from the row to the statement."""
    _locking_briefly(_to_statement, "guards by statement")


def downgrade() -> None:
    """Put back the guards by row, as their migrations wrote them; no data is lost."""
    _locking_briefly(_to_row, "guards by row")
