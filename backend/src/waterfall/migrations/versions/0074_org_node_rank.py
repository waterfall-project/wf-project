# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The place of a node of the organisation among its siblings (EP-38, US-4590/L1, #6259).

``org_node.rank``, an integer, required, at least 1 (``ck_org_node_rank_positive``), unique under a
parent, the roots among themselves included (``uq_org_node_parent_id``, ``NULLS NOT DISTINCT``):
the tree is read in the order of the ranks (``listOrgNodes``), and no longer by label. The key is
checked at the end of each statement (``DEFERRABLE INITIALLY IMMEDIATE``), as that of the nodes of a
structure: the service shifts in one statement the siblings a node is placed before, a statement
whose rows a key checked row by row could refuse half way. A key of one index for the roots and the
children alike, rather than a partial index for the roots beside it: an index is never deferrable.

Each node that exists takes its rank in the order the tree was read in until now — the label,
compared in the order of the code points (the collation ``C`` of the column), then the identifier
—: no tree changes its look. Every row gets one: no row stops the migration.

The code before this migration writes no rank (WF-DAT-0140): it creates a node without one, and
moves a node under another parent keeping the rank it had. A trigger gives such a node the rank
after the last of its new siblings, as the code after it does for a place it is not told
(``org_node_rank_of_a_writer_without_it``); that code always writes a rank, and moves a node by
another rank first, so that the trigger never acts for it. Both versions write the tree under the
same advisory lock, which serialises the readings of the last rank. The trigger only serves the
version in place during an update (WF-DAT-0140): a migration of a later version, once no code before
this one runs, drops it, and with it the function. Until then the tests do not lean on it: they
write a rank (``tests/org_node_rows.py``), so that a rank the service forgets is not hidden.

No lock that stops the writes is held while it is awaited (``docs/dev/sql.md``, rule 6): the column,
its ranks, its key and its trigger are written in one step under the exclusive lock of the table,
awaited ``LOCK_WAIT`` at most at a time, in a savepoint that, refused, gives back every lock it
took, and tried again after ``LOCK_RETRY_SECONDS``, as ``0073`` does. The tree is reference data, a
few hundred nodes: its key is built in that step, not ``CONCURRENTLY``. The check is posed ``NOT
VALID`` there, then validated out of the transaction (``autocommit_block``).

The descent drops the trigger, its function, the key, the check and the column: the ranks are lost,
the tree read by label again.
"""

import logging
import time
from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op
from psycopg.errors import LockNotAvailable
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from collections.abc import Sequence

logger = logging.getLogger(__name__)

revision: str = "0074"
down_revision: str | None = "0073"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "org_node"
CHECK = "ck_org_node_rank_positive"
KEY = "uq_org_node_parent_id"
TRIGGER = "org_node_rank_of_a_writer_without_it"
# How long the step that takes the exclusive lock of the table waits for it, the readings and
# writings queued behind it all the while; and the pause before it tries again.
LOCK_WAIT = "500ms"
LOCK_RETRY_SECONDS = 1.0
# A WARNING at the first refusal, then one every ``LOG_EVERY_SECONDS`` at most; not imported from
# ``0073``, a migration stays on its own.
LOG_EVERY_SECONDS = 10.0

# Each node's rank among its siblings, the roots among themselves, in the order of the reading
# before the rank: the label in the order of the code points, then the identifier.
RANKED = """
UPDATE org_node AS node SET rank = ordered.rank
FROM (
    SELECT id, row_number() OVER (
        PARTITION BY parent_id ORDER BY label COLLATE "C", id
    ) AS rank
    FROM org_node
) AS ordered
WHERE ordered.id = node.id
"""
# The rank of a node the code before the rank writes: created without one, or moved under another
# parent with the one it had; after the last of its new siblings.
FUNCTION = """
CREATE FUNCTION org_node_rank_of_a_writer_without_it() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NEW.rank IS NULL
        OR (TG_OP = 'UPDATE' AND NEW.parent_id IS DISTINCT FROM OLD.parent_id
            AND NEW.rank = OLD.rank) THEN
        SELECT coalesce(max(sibling.rank), 0) + 1 INTO NEW.rank
        FROM public.org_node AS sibling
        WHERE sibling.parent_id IS NOT DISTINCT FROM NEW.parent_id AND sibling.id <> NEW.id;
    END IF;
    RETURN NEW;
END
$$
"""
CREATE_TRIGGER = (
    f"CREATE TRIGGER {TRIGGER} BEFORE INSERT OR UPDATE OF parent_id, rank ON {TABLE} "
    f"FOR EACH ROW EXECUTE FUNCTION {TRIGGER}()"
)


def _rank() -> None:
    """Add the rank, give each node its own, then require it, key it, check it and guard it."""
    op.execute(f"LOCK TABLE {TABLE} IN ACCESS EXCLUSIVE MODE")
    op.execute(f"DROP TRIGGER IF EXISTS {TRIGGER} ON {TABLE}")
    op.execute(f"DROP FUNCTION IF EXISTS {TRIGGER}()")
    op.execute(f"ALTER TABLE {TABLE} DROP COLUMN IF EXISTS rank")
    op.add_column(TABLE, sa.Column("rank", sa.Integer(), nullable=True))
    op.execute(RANKED)
    op.alter_column(TABLE, "rank", nullable=False)
    op.execute(
        f"ALTER TABLE {TABLE} ADD CONSTRAINT {KEY} UNIQUE NULLS NOT DISTINCT (parent_id, rank) "
        "DEFERRABLE INITIALLY IMMEDIATE"
    )
    op.create_check_constraint(op.f(CHECK), TABLE, "rank >= 1", postgresql_not_valid=True)
    op.execute(FUNCTION)
    op.execute(CREATE_TRIGGER)


def _locking_briefly() -> None:
    """Run the step on the table, waiting ``LOCK_WAIT`` at most for its lock, until it goes.

    Refused, the step is rolled back to its savepoint, which gives back every lock it took, and
    tried again after a pause, a WARNING naming the table written at the first refusal, then every
    ``LOG_EVERY_SECONDS`` at most with the count since the last; the ``lock_timeout`` of the
    transaction is given back after it.
    """
    bind = op.get_bind()
    before = bind.scalar(sa.text("SELECT current_setting('lock_timeout')"))
    bind.execute(sa.select(sa.func.set_config("lock_timeout", LOCK_WAIT, sa.true())))
    refused = 0
    last_logged: float | None = None
    while True:
        try:
            with bind.begin_nested():
                _rank()
        except OperationalError as error:
            if not isinstance(error.orig, LockNotAvailable):
                raise
            refused += 1
            now = time.monotonic()
            if last_logged is None or now - last_logged >= LOG_EVERY_SECONDS:
                logger.warning(
                    "lock refused %s time(s) since the last warning: table %s, step %s, "
                    "trying again in %ss",
                    refused,
                    TABLE,
                    "rank the nodes",
                    LOCK_RETRY_SECONDS,
                )
                refused, last_logged = 0, now
            time.sleep(LOCK_RETRY_SECONDS)
        else:
            break
    bind.execute(sa.select(sa.func.set_config("lock_timeout", before, sa.true())))


def upgrade() -> None:
    """Rank the nodes in the order of today under a brief lock, then validate the check apart."""
    _locking_briefly()
    with op.get_context().autocommit_block():
        op.execute(f"ALTER TABLE {TABLE} VALIDATE CONSTRAINT {CHECK}")


def downgrade() -> None:
    """Drop the trigger, its function, the key, the check and the column; the ranks are lost."""
    op.execute(f"DROP TRIGGER {TRIGGER} ON {TABLE}")
    op.execute(f"DROP FUNCTION {TRIGGER}()")
    op.drop_constraint(op.f(KEY), TABLE, type_="unique")
    op.drop_constraint(op.f(CHECK), TABLE, type_="check")
    op.drop_column(TABLE, "rank")
