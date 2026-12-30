# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A task and a line of the estimate bear their revision: the column, filled by the base (US-5760).

The guards of a marked revision reach the revision of a task and of a line through ``node``
(``0076``): under the generic plan a connection keeps, that join prepares every partition of
``node``, and a write costs more with each project of the platform. The two tables receive
``revision_id``, which their guard reads on the row itself.

The column accepts its absence here (``docs/dev/sql.md``, rule 1): ``0082`` fills the rows already
written, ``0083`` puts the keys that hold it to the revision of the node.

A row inserted without its revision receives it from the base: ``<table>_fill_revision``, before
each row inserted, gives a task the revision of its structure and a line that of its node. The code
of before inserts so during an update and after a return to it (WF-DAT-0140). A row that brings its
revision pays the condition of the trigger alone (``WHEN``): nothing is read. A trigger by row of a
partitioned table is cloned by PostgreSQL on each of its partitions, those that exist and those
attached later: ``create_project_partitions`` (``0076``) is left as it is, and a statement that
names a partition fills its rows too. It runs before the row is written, and the guards after the
statement: they judge the row filled.

A row follows what its revision is read from (author's decisions of 2026-12-30, #7582): a line moved
to another node, or a task to another structure, by a statement that gives it no other revision,
receives that of its new node or structure, from the same function, by a second trigger,
``estimate_line_follow_node`` and ``task_follow_structure`` — the condition of an insertion cannot
read ``OLD``. The guard then sees the revision the row leaves and the one it enters, and refuses a
marked one, whether ``0082`` has filled the row or not; the key of ``0083`` finds the two agree. An
update that does not name ``node_id`` for a line, ``structure_id`` for a task, pays nothing. The
node of a task changed alone is refused by its key to it, which bears its structure.

The guards keep their name, their triggers and their refusal; their function alone is replaced. It
has two branches until every row is filled: the rows that bear their revision are judged by it,
those ``0082`` has not reached yet through their node, as before.

One limit until the keys of ``0083``: a row that names a node of a marked revision and is given
explicitly another revision is judged by the one it is given, and the guard does not see it. No code
writes such a row; ``0082`` then fails on it, and the keys refuse it.

The tables change under their exclusive lock and that of their partitions, awaited ``LOCK_WAIT`` at
most at a time, in a savepoint that, refused, gives back every lock it took, and tried again after
``LOCK_RETRY_SECONDS`` (``docs/dev/sql.md``, rule 6), as ``0076`` does. The descent puts back the
functions of ``0076`` and drops the triggers and the column, whose values the node still tells.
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

revision: str = "0081"
down_revision: str | None = "0080"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# How long the step waits for the exclusive locks of the tables, and the pause before it tries
# again; a WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most. Not imported
# from ``0076``: a migration stays on its own.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
LOG_EVERY_SECONDS = 10.0

TABLES = ("task", "estimate_line")

# --- The guards ----------------------------------------------------------------------------------

# The revisions of the rows a statement wrote, ``<written>`` the rows: through their node, as
# ``0076`` wrote it; or their own, and through their node for those that bear none yet.
BY_NODE = (
    "SELECT node.revision_id FROM public.node "
    "WHERE (node.project_id, node.id) IN "
    "(SELECT written.project_id, written.node_id FROM <written> AS written)"
)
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

# Where the revision of a row is read: the structure of a task, the node of a line.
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
FILL = """
CREATE FUNCTION <table>_fill_revision() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    SELECT bearer.revision_id INTO NEW.revision_id
    <revision>;
    RETURN NEW;
END
$$;
CREATE TRIGGER <table>_fill_revision BEFORE INSERT ON <table>
FOR EACH ROW WHEN (NEW.revision_id IS NULL) EXECUTE FUNCTION <table>_fill_revision();
"""
# What a row follows, whose column ``REVISION_OF`` reads: changed by a statement that gives the row
# no other revision, the row takes that of its new one.
FOLLOWED = {"task": "structure", "estimate_line": "node"}
FOLLOW = """
CREATE TRIGGER <table>_follow_<followed> BEFORE UPDATE OF <followed>_id ON <table>
FOR EACH ROW WHEN (
    NEW.<followed>_id IS DISTINCT FROM OLD.<followed>_id
    AND NEW.revision_id IS NOT DISTINCT FROM OLD.revision_id
) EXECUTE FUNCTION <table>_fill_revision();
"""


def filling(table: str) -> str:
    """Give the function and the trigger that give a row its revision when it brings none."""
    return FILL.replace("<revision>", REVISION_OF[table]).replace("<table>", table)


def following(table: str) -> str:
    """Give the trigger that gives a row the revision of the structure or node it is moved to."""
    return FOLLOW.replace("<followed>", FOLLOWED[table]).replace("<table>", table)


# --- The change, under brief locks ---------------------------------------------------------------


def _add() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("revision_id", sa.Uuid(), nullable=True))
        op.execute(filling(table))
        op.execute(following(table))
        op.execute(guard(table, BY_COLUMN_THEN_NODE))


def _remove() -> None:
    for table in TABLES:
        op.execute(guard(table, BY_NODE))
        op.execute(f"DROP TRIGGER {table}_follow_{FOLLOWED[table]} ON {table}")
        op.execute(f"DROP TRIGGER {table}_fill_revision ON {table}")
        op.execute(f"DROP FUNCTION {table}_fill_revision()")
        op.drop_column(table, "revision_id")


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
    """Add the column, have the base fill it and keep it as a row moves, and judge a row by it."""
    _locking_briefly(_add, "add the revision")


def downgrade() -> None:
    """Judge a row through its node again, and drop the triggers and the column.

    The revisions the rows bear are lost: each is that of the node of the row, which stays.
    """
    _locking_briefly(_remove, "drop the revision")
