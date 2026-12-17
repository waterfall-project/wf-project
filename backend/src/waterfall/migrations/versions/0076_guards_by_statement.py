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
not cloned on a partition, as the row trigger was: the three are put on each partition too, as the
trigger that refuses a truncation is, so that a statement that names a partition itself is judged,
owner included. One of a partition runs for a statement that names it alone, never for one that
names the parent: no statement is judged twice. The partitions that exist receive them here;
``create_project_partitions`` (``0026``) and ``reserve_project_partitions`` (``0055``), replaced
(``CREATE OR REPLACE``, their owner and their grants kept), put them on each partition they make,
read in the catalogue from the parent's, as the tables are.

A row reaches its revision as its guard read it: by its own ``revision_id``, or, for a task and a
line, through its node. A task or a line deleted by the cascade of its node finds the node gone,
which the guard of the node judged.

The guards of ``revision`` and ``cost_structure``, which see a few rows only, stay by row. No key
is changed: the design stops none on the figures of US-4870 (EP-45, "Décisions").

The triggers change under the exclusive lock of the tables, awaited ``LOCK_WAIT`` at most at a
time, in a savepoint that, refused, gives back every lock it took, and tried again after
``LOCK_RETRY_SECONDS`` (``docs/dev/sql.md``, rule 6), as ``0075`` does. The descent puts back the
guards by row, function and trigger, as their migrations wrote them, takes the guards off the
partitions, and puts back the two functions that make partitions as ``0026`` and ``0055`` wrote
them. No data changes.
"""

import logging
import textwrap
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
"""
# The three triggers of the guard of ``<table>`` on ``<on>``, the table or one of its partitions.
TRIGGERS = """
CREATE TRIGGER <table>_refuse_marked_insert AFTER INSERT ON <on>
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT EXECUTE FUNCTION <table>_refuse_marked_change();
CREATE TRIGGER <table>_refuse_marked_update AFTER UPDATE ON <on>
REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows
FOR EACH STATEMENT EXECUTE FUNCTION <table>_refuse_marked_change();
CREATE TRIGGER <table>_refuse_marked_delete AFTER DELETE ON <on>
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
    return (guard + TRIGGERS.replace("<on>", table)).replace("<table>", table)


def on_partition(table: str, partition: str) -> str:
    """Give the three triggers of the guard of a table on one of its partitions."""
    return TRIGGERS.replace("<on>", partition).replace("<table>", table)


# --- On the partitions ---------------------------------------------------------------------------

# The three triggers of each guarded table, put on each of its partitions as on itself: a statement
# trigger of a partitioned table is not cloned on its partitions, and one of a partition runs only
# for a statement that names it, never for one that names the parent.
PARTITIONS_OF = """
SELECT partition.relname FROM pg_inherits
JOIN pg_class AS partition ON partition.oid = pg_inherits.inhrelid
WHERE pg_inherits.inhparent = to_regclass(:parent)
ORDER BY partition.relname
"""

# What the two functions that make partitions add after the trigger of the truncation, for the
# partition ``revised || suffix`` of ``revised``: the guards by statement the parent has, read in
# the catalogue as the tables are, with the transition tables of each.
GUARD_DECLARED = """
    verb text;
    referencing text;"""
GUARDS = """
FOREACH verb IN ARRAY ARRAY['insert', 'update', 'delete'] LOOP
    SELECT concat_ws(
        ' ',
        'REFERENCING',
        'OLD TABLE AS ' || quote_ident(tgoldtable),
        'NEW TABLE AS ' || quote_ident(tgnewtable)
    ) INTO referencing
    FROM pg_trigger
    WHERE tgrelid = format('public.%I', revised)::regclass
        AND tgname = revised || '_refuse_marked_' || verb;
    IF FOUND THEN
        EXECUTE format(
            'CREATE TRIGGER %I AFTER %s ON public.%I %s '
            'FOR EACH STATEMENT EXECUTE FUNCTION public.%I()',
            revised || '_refuse_marked_' || verb,
            upper(verb),
            revised || suffix,
            referencing,
            revised || '_refuse_marked_change'
        );
    END IF;
END LOOP;"""

# ``create_project_partitions`` as ``0026`` wrote it, and ``reserve_project_partitions`` as
# ``0055`` did, each with the places the guards of a partition take.
CREATE_PARTITIONS = """
CREATE OR REPLACE FUNCTION create_project_partitions(project uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    suffix text := '_p_' || replace(project::text, '-', '');
    deadline timestamptz;
    parents oid[];
    related oid[];
    bound text;
    updated text;
    revised text;<declared>
BEGIN
    IF project IS NULL THEN
        RAISE EXCEPTION 'the partitions of a project need its identifier'
            USING ERRCODE = 'null_value_not_allowed';
    END IF;
    PERFORM pg_advisory_xact_lock(4100010);
    deadline := clock_timestamp() + interval '10 seconds';
    SELECT array_agg(partitioned.partrelid) INTO parents
    FROM pg_partitioned_table AS partitioned
    JOIN pg_class AS parent ON parent.oid = partitioned.partrelid
    JOIN pg_attribute AS key
        ON key.attrelid = partitioned.partrelid AND key.attnum = partitioned.partattrs[0]
    WHERE parent.relnamespace = 'public'::regnamespace AND NOT parent.relispartition
        AND partitioned.partstrat = 'l' AND partitioned.partnatts = 1
        AND key.attname = 'project_id';
    IF EXISTS (
        SELECT FROM pg_class AS parent JOIN pg_class AS partition
            ON partition.relname = parent.relname || suffix
            AND partition.relnamespace = parent.relnamespace
        WHERE parent.oid = ANY (parents)
    ) THEN
        RAISE EXCEPTION 'the project % has its partitions already', project
            USING ERRCODE = 'duplicate_table';
    END IF;
    SELECT array_agg(other) INTO related
    FROM (
        SELECT confrelid FROM pg_constraint
        WHERE contype = 'f' AND conparentid = 0 AND conrelid = ANY (parents)
        UNION
        SELECT conrelid FROM pg_constraint
        WHERE contype = 'f' AND conparentid = 0 AND confrelid = ANY (parents)
    ) AS keyed (other);
    SELECT string_agg('ONLY ' || other::regclass::text, ', ' ORDER BY other) INTO bound
    FROM unnest(related) AS other;
    SELECT string_agg('ONLY ' || parent::regclass::text, ', ' ORDER BY parent) INTO updated
    FROM unnest(parents) AS parent
    WHERE parent <> ALL (coalesce(related, '{}'));
    LOOP
        BEGIN
            IF bound IS NOT NULL THEN
                EXECUTE 'LOCK TABLE ' || bound || ' IN SHARE ROW EXCLUSIVE MODE NOWAIT';
            END IF;
            IF updated IS NOT NULL THEN
                EXECUTE 'LOCK TABLE ' || updated || ' IN SHARE UPDATE EXCLUSIVE MODE NOWAIT';
            END IF;
            EXIT;
        EXCEPTION WHEN lock_not_available THEN
            IF clock_timestamp() >= deadline THEN
                RAISE;
            END IF;
        END;
        PERFORM pg_sleep(0.01 + random() * 0.04);
    END LOOP;
    FOR revised IN SELECT relname FROM pg_class WHERE oid = ANY (parents) ORDER BY relname LOOP
        EXECUTE format(
            'CREATE TABLE public.%I (LIKE public.%I INCLUDING DEFAULTS INCLUDING CONSTRAINTS '
            'INCLUDING STORAGE INCLUDING COMPRESSION)',
            revised || suffix,
            revised
        );
        EXECUTE format(
            'ALTER TABLE public.%I ATTACH PARTITION public.%I FOR VALUES IN (%L)',
            revised,
            revised || suffix,
            project
        );
        EXECUTE format(
            'CREATE TRIGGER %I BEFORE TRUNCATE ON public.%I '
            'FOR EACH STATEMENT EXECUTE FUNCTION public.%I()',
            revised || '_refuse_truncate',
            revised || suffix,
            revised || '_refuse_truncate'
        );<guards>
    END LOOP;
END
$$;
"""
# The tables partitioned by list on the identifier of a project, as ``0055`` reads them.
PARENTS = """
    SELECT partitioned.partrelid
    FROM pg_partitioned_table AS partitioned
    JOIN pg_class AS parent ON parent.oid = partitioned.partrelid
    JOIN pg_attribute AS key
        ON key.attrelid = partitioned.partrelid AND key.attnum = partitioned.partattrs[0]
    WHERE parent.relnamespace = 'public'::regnamespace AND NOT parent.relispartition
        AND partitioned.partstrat = 'l' AND partitioned.partnatts = 1
        AND key.attname = 'project_id'
"""
RESERVE_PARTITIONS = """
CREATE OR REPLACE FUNCTION reserve_project_partitions(project uuid, size integer) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    deadline timestamptz;
    parents oid[];
    related oid[];
    bound text;
    updated text;
    incomplete uuid;
    suffix text;
    revised text;<declared>
BEGIN
    IF size IS NULL OR size < 0 THEN
        RAISE EXCEPTION 'the size of the reserve is a number of sets, at least nought'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;
    -- PARTITIONS_LOCK (core/revisions/interface/revisions.py): the migration does not import the
    -- application, a test compares the two. Its holder is a creation or a filling, which gives up
    -- after its ten seconds of locks held: the wait is bounded by theirs.
    PERFORM pg_advisory_xact_lock(4100010);
    -- A set that is not whole is never taken: the partitions it lacks are made, as
    -- create_project_partitions makes them (0026) — the same locks, all taken at once without
    -- waiting, again and again for ten seconds, then alone and attached. No partition is detached
    -- nor dropped: no lock ACCESS EXCLUSIVE is asked of a table a request reads or writes.
    IF EXISTS (
        SELECT FROM public.project_partition_reserve
        WHERE NOT public.project_partition_set_whole(id)
    ) THEN
        deadline := clock_timestamp() + interval '10 seconds';
        SELECT array_agg(listed.partrelid) INTO parents FROM (<parents>) AS listed (partrelid);
        SELECT array_agg(other) INTO related
        FROM (
            SELECT confrelid FROM pg_constraint
            WHERE contype = 'f' AND conparentid = 0 AND conrelid = ANY (parents)
            UNION
            SELECT conrelid FROM pg_constraint
            WHERE contype = 'f' AND conparentid = 0 AND confrelid = ANY (parents)
        ) AS keyed (other);
        SELECT string_agg('ONLY ' || other::regclass::text, ', ' ORDER BY other) INTO bound
        FROM unnest(related) AS other;
        SELECT string_agg('ONLY ' || parent::regclass::text, ', ' ORDER BY parent) INTO updated
        FROM unnest(parents) AS parent
        WHERE parent <> ALL (coalesce(related, '{}'));
        LOOP
            BEGIN
                IF bound IS NOT NULL THEN
                    EXECUTE 'LOCK TABLE ' || bound || ' IN SHARE ROW EXCLUSIVE MODE NOWAIT';
                END IF;
                IF updated IS NOT NULL THEN
                    EXECUTE 'LOCK TABLE ' || updated || ' IN SHARE UPDATE EXCLUSIVE MODE NOWAIT';
                END IF;
                EXIT;
            EXCEPTION WHEN lock_not_available THEN
                IF clock_timestamp() >= deadline THEN
                    RAISE;
                END IF;
            END;
            PERFORM pg_sleep(0.01 + random() * 0.04);
        END LOOP;
        FOR incomplete IN
            SELECT id FROM public.project_partition_reserve
            WHERE NOT public.project_partition_set_whole(id) ORDER BY id
        LOOP
            suffix := '_p_' || replace(incomplete::text, '-', '');
            FOR revised IN
                SELECT named.relname FROM pg_class AS named
                WHERE named.oid = ANY (parents)
                    AND NOT EXISTS (
                        SELECT FROM pg_inherits
                        JOIN pg_class AS partition ON partition.oid = inhrelid
                        WHERE inhparent = named.oid
                            AND partition.relname = named.relname || suffix
                    )
                ORDER BY named.relname
            LOOP
                EXECUTE format(
                    'CREATE TABLE public.%I (LIKE public.%I INCLUDING DEFAULTS '
                    'INCLUDING CONSTRAINTS INCLUDING STORAGE INCLUDING COMPRESSION)',
                    revised || suffix,
                    revised
                );
                EXECUTE format(
                    'ALTER TABLE public.%I ATTACH PARTITION public.%I FOR VALUES IN (%L)',
                    revised,
                    revised || suffix,
                    incomplete
                );
                EXECUTE format(
                    'CREATE TRIGGER %I BEFORE TRUNCATE ON public.%I '
                    'FOR EACH STATEMENT EXECUTE FUNCTION public.%I()',
                    revised || '_refuse_truncate',
                    revised || suffix,
                    revised || '_refuse_truncate'
                );<guards>
            END LOOP;
        END LOOP;
    END IF;
    -- Every set of the reserve is now whole.
    IF (SELECT count(*) FROM public.project_partition_reserve) >= size THEN
        RETURN false;
    END IF;
    PERFORM public.create_project_partitions(project);
    INSERT INTO public.project_partition_reserve (id) VALUES (project);
    RETURN true;
END
$$;
""".replace("<parents>", PARENTS)


def partition_functions(*, guarded: bool) -> str:
    """Give the two functions that make partitions, guarding them or as they were before."""
    texts: list[str] = []
    for function, indent in ((CREATE_PARTITIONS, 8), (RESERVE_PARTITIONS, 16)):
        guards = textwrap.indent(GUARDS, " " * indent) if guarded else ""
        declared = GUARD_DECLARED if guarded else ""
        texts.append(function.replace("<declared>", declared).replace("<guards>", guards))
    return "".join(texts)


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


def _partitions(table: str) -> list[str]:
    """Name the partitions of a table, every project's and every set's of the reserve."""
    named = op.get_bind().scalars(sa.text(PARTITIONS_OF), {"parent": f"public.{table}"})
    return list(named)


def _to_statement() -> None:
    for table in TABLES:
        op.execute(f"DROP TRIGGER {table}_refuse_marked_change ON {table}")
        op.execute(by_statement(table))
        for partition in _partitions(table):
            op.execute(on_partition(table, partition))
    op.execute(partition_functions(guarded=True))


def _to_row() -> None:
    op.execute(partition_functions(guarded=False))
    for table in TABLES:
        for on in (*_partitions(table), table):
            for verb in VERBS:
                op.execute(f"DROP TRIGGER {table}_refuse_marked_{verb} ON {on}")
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
