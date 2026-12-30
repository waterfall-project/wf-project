# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The revision of a task and of a line is required, and their guard reads it alone (US-5760).

``0082`` filled the rows written before ``0081``, whose triggers fill those written since: the
column is now ``NOT NULL``, and the guard of a marked revision loses the branch that reached the
revision of a row through ``node``. A row inserted without its revision still receives it, before
the constraint judges it: the code of before inserts as it did (WF-DAT-0140).

The order keeps every write of a marked revision refused. The constraint is posed first, ``NOT
VALID``, which reads no row and refuses from then on any row written without a revision; it is then
validated, which fails if a row without one is left; the function of the guards is replaced last,
once no row can escape the column. Failed or stopped before that, the migration leaves the guard of
``0081``, which judges by its node a row without a revision. The descent goes the other way: the
guard of ``0081`` put back and the constraint dropped, in one transaction.

A row whose structure or node does not exist finds no revision to take. The key that names it
refused it until now; the constraint, which is judged first, would refuse it in its place, without a
name. The function that fills a row therefore refuses it itself, as that key did (``23503``, by its
name), which the code of before is tested on. It is replaced in the transaction that poses the
constraint, both seen at once, and put back by the descent.

PostgreSQL 18 takes a ``NOT NULL`` constraint ``NOT VALID`` on a partitioned table, and poses it so
on each of its partitions: no ``CHECK`` is needed. A partition made later, by
``create_project_partitions`` as it is, copies it validated (``LIKE``). The constraint bears the
name PostgreSQL gives that of a column declared ``NOT NULL``.

Each constraint is posed in a transaction of its own, whose exclusive locks — the table, its
partitions, then the function that fills its rows — are awaited ``LOCK_WAIT`` at most at a time,
given back when one is refused, and asked again after ``LOCK_RETRY_SECONDS``, as in ``0083``: beyond
``deadlock_timeout``, so that an autovacuum gives way, the step then taken as refused when it is the
victim of a deadlock. The function comes after the table, both in the step tried again, so that a
refusal gives back both: held through a retry, the lock of the function would deadlock the creation
of a project, whose partitions clone the trigger that calls it. The descent drops both constraints
before it replaces any function, for the same reason. The guards are replaced in such a step too,
which first takes both tables ``SHARE UPDATE EXCLUSIVE``, reads and writes let go: a creation of a
project takes its tables before any function (``0076``), so it is held back while the step holds
them, and the step waits for one that has them while holding no function. The validation, out of any
transaction, goes partition by partition, then marks that of the table: each reads under a lock that
lets the writes go. Stopped, the migration is run again: a constraint already posed is kept, a
partition already validated is passed.
"""

import logging
import time
from functools import partial
from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op
from psycopg.errors import DeadlockDetected, LockNotAvailable
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

logger = logging.getLogger(__name__)

revision: str = "0084"
down_revision: str | None = "0083"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# How long a step waits for a lock — beyond ``deadlock_timeout``, so that an autovacuum gives way —,
# and the pause before it tries again; a WARNING at the first refusal, then one every
# ``LOG_EVERY_SECONDS`` at most. A migration stays on its own.
LOCK_WAIT = "1500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0

TABLES = ("task", "estimate_line")

# --- The guards ----------------------------------------------------------------------------------

# The revisions of the rows a statement wrote, ``<written>`` the rows: their own; or, as ``0081``
# wrote it, their own, and through their node for those that bear none.
BY_COLUMN = "SELECT written.revision_id FROM <written> AS written"
BY_COLUMN_THEN_NODE = (
    "SELECT written.revision_id FROM <written> AS written "
    "WHERE written.revision_id IS NOT NULL "
    "UNION ALL SELECT node.revision_id FROM public.node "
    "WHERE (node.project_id, node.id) IN "
    "(SELECT written.project_id, written.node_id FROM <written> AS written "
    "WHERE written.revision_id IS NULL)"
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
GUARD = """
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
"""


def guard(table: str, revisions: str) -> str:
    """Give the function of the guard of a table, which finds the revisions written as told."""
    function = GUARD
    for verb, written in WRITTEN.items():
        judged = JUDGED.replace("<revisions>", revisions.replace("<written>", written))
        function = function.replace(f"<judged {verb}>", judged)
    return function.replace("<table>", table)


# --- The revision of a row that brings none ------------------------------------------------------

# Where the revision of a row is read, as in ``0081``: the structure of a task, the node of a line;
# and the key that refuses the row when it is not there.
REVISION_OF = {
    "task": (
        "FROM public.cost_structure AS bearer "
        "WHERE bearer.project_id = NEW.project_id AND bearer.id = NEW.structure_id"
    ),
    "estimate_line": (
        "FROM public.node AS bearer "
        "WHERE bearer.project_id = NEW.project_id AND bearer.id = NEW.node_id"
    ),
}
KEY_TO_NODE = {
    "task": "fk_task_node_id_node",
    "estimate_line": "fk_estimate_line_project_id_node",
}
FILL = """
CREATE OR REPLACE FUNCTION <table>_fill_revision() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    SELECT bearer.revision_id INTO NEW.revision_id
    <revision>;<unknown>
    RETURN NEW;
END
$$;
"""
UNKNOWN = """
    IF NOT FOUND THEN
        RAISE EXCEPTION 'a row of <table> names a structure or a node that does not exist'
            USING ERRCODE = 'foreign_key_violation', SCHEMA = TG_TABLE_SCHEMA,
            TABLE = TG_TABLE_NAME, CONSTRAINT = '<key>';
    END IF;"""


def filling(table: str, unknown: str) -> str:
    """Give the function that gives a row its revision, and what it does when it finds none."""
    function = FILL.replace("<unknown>", unknown).replace("<revision>", REVISION_OF[table])
    return function.replace("<table>", table).replace("<key>", KEY_TO_NODE[table])


# --- The constraint ------------------------------------------------------------------------------

POSED = "SELECT count(*) FROM pg_constraint WHERE conrelid = to_regclass(:table) AND conname = :own"
# The partitions of the table whose constraint is not validated, and its name there.
NOT_VALIDATED = """
SELECT quote_ident(partition.relname), quote_ident(own.conname) FROM pg_inherits
JOIN pg_class AS partition ON partition.oid = pg_inherits.inhrelid
JOIN pg_attribute AS held ON held.attrelid = partition.oid AND held.attname = 'revision_id'
JOIN pg_constraint AS own ON own.conrelid = partition.oid AND own.contype = 'n'
    AND own.conkey = ARRAY[held.attnum]
WHERE pg_inherits.inhparent = to_regclass(:table) AND NOT own.convalidated
ORDER BY partition.relname
"""


def _name(table: str) -> str:
    return f"{table}_revision_id_not_null"


def _pose(table: str) -> None:
    op.execute(
        f"ALTER TABLE public.{table} ADD CONSTRAINT {_name(table)} NOT NULL revision_id NOT VALID"
    )


def _require(table: str) -> None:
    """Pose the constraint of a table, then let the function that fills its rows refuse for it."""
    _pose(table)
    op.execute(filling(table, UNKNOWN))


def _validate(table: str) -> None:
    """Validate the constraint on each partition of a table, then on the table."""
    named = {"table": f"public.{table}"}
    for partition, own in op.get_bind().execute(sa.text(NOT_VALIDATED), named).all():
        op.execute(f"ALTER TABLE public.{partition} VALIDATE CONSTRAINT {own}")
    op.execute(f"ALTER TABLE public.{table} VALIDATE CONSTRAINT {_name(table)}")


def _judge_by_column() -> None:
    """Replace the guards, once no creation of a project can come between their functions."""
    op.execute("LOCK TABLE ONLY public.estimate_line, public.task IN SHARE UPDATE EXCLUSIVE MODE")
    for table in TABLES:
        op.execute(guard(table, BY_COLUMN))


def _release() -> None:
    """Let a row without a revision be written, and judge it again by its node.

    One transaction: no other session sees the constraints gone before the functions are back, and
    the tables, held from their ``DROP`` on, take no write until both are.
    """
    for table in TABLES:
        op.execute(f"ALTER TABLE public.{table} DROP CONSTRAINT {_name(table)}")
    for table in TABLES:
        op.execute(guard(table, BY_COLUMN_THEN_NODE))
        op.execute(filling(table, ""))


def _locking_briefly(step: Callable[[], None], tables: Sequence[str], name: str) -> None:
    """Run a step on tables, waiting ``LOCK_WAIT`` at most for its locks, until it goes."""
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
            if not isinstance(error.orig, DeadlockDetected | LockNotAvailable):
                raise
            refused += 1
            now = time.monotonic()
            if last_logged is None or now - last_logged >= LOG_EVERY_SECONDS:
                logger.warning(
                    "lock refused %s time(s) since the last warning: tables %s, step %s, "
                    "trying again in %ss",
                    refused,
                    ", ".join(tables),
                    name,
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Require the revision of every row, validated, then judge a row by it alone."""
    context = op.get_context()
    for table in TABLES:
        posed = {"table": f"public.{table}", "own": _name(table)}
        if not op.get_bind().scalar(sa.text(POSED), posed):
            _locking_briefly(partial(_require, table), (table,), "require the revision")
        # Leaving the transaction commits the constraint, and gives back its locks.
        with context.autocommit_block():
            _validate(table)
    _locking_briefly(_judge_by_column, TABLES, "judge by the column")


def downgrade() -> None:
    """Put back the functions of ``0081`` and drop the constraint; no data is lost."""
    _locking_briefly(_release, TABLES, "release the revision")
