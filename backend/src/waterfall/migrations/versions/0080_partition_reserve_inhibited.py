# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A reserve of partitions of size nought leaves before it takes any lock (US-5130, #5056).

``reserve_project_partitions(project, size)`` (``0055``) made whole the sets of the reserve that
were not, under the locks of ``create_project_partitions`` (``0026``), before it counted the reserve
against ``size``: with a size of 0 (``WATERFALL_PARTITION_RESERVE_SIZE=0``, the reserve
inhibited) it took those locks, without waiting, to complete a set no one asks for. It now returns
false as soon as the size is read as 0, before the advisory lock of the partitions and before any
table lock: with 0 the count of the reserve is never below the size, so the answer is the same, and
nothing is taken. A negative or null size is still refused.

The function replaced is the one ``0076`` (``0076_guards_by_statement``, EP-45) leaves, which puts
the guards by statement on each partition it makes; the exit at nought comes after the refusal of a
negative or null size and before the lock, the rest unchanged. The migration was written on
``0075`` as ``0076``, and renumbered ``0080`` when ``main``, which had its own ``0076`` to
``0079``, was taken back into ``epic/EP-39``.

Both functions, the one this migration lays and the one of ``0076`` its descent gives back, are
written here in full, their constants substituted: a migration stays on its own, and imports no
other (the text of ``0076`` is the one its ``partition_functions(guarded=True)`` gives). They differ
by the exit at nought alone.

The function is replaced in place (``CREATE OR REPLACE``): its owner, its ``SECURITY DEFINER``, its
search path and the rights of the role of the service stay.
"""

from typing import TYPE_CHECKING

from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0080"
down_revision: str | None = "0079"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The function of 0076 up to the refusal of a negative or null size, included.
REFUSAL = """\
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
    revised text;
    verb text;
    referencing text;
BEGIN
    IF size IS NULL OR size < 0 THEN
        RAISE EXCEPTION 'the size of the reserve is a number of sets, at least nought'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;
"""
EXIT = """\
    IF size = 0 THEN
        -- The reserve is inhibited: no set is made whole, and no lock is taken (#5056).
        RETURN false;
    END IF;
"""
# The function of 0076 from its lock of the partitions (PARTITIONS_LOCK) to its end.
LOCKED = """\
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
        SELECT array_agg(listed.partrelid) INTO parents FROM (
    SELECT partitioned.partrelid
    FROM pg_partitioned_table AS partitioned
    JOIN pg_class AS parent ON parent.oid = partitioned.partrelid
    JOIN pg_attribute AS key
        ON key.attrelid = partitioned.partrelid AND key.attnum = partitioned.partattrs[0]
    WHERE parent.relnamespace = 'public'::regnamespace AND NOT parent.relispartition
        AND partitioned.partstrat = 'l' AND partitioned.partnatts = 1
        AND key.attname = 'project_id'
) AS listed (partrelid);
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
                );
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
                END LOOP;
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
"""
FUNCTION_OF_0076 = REFUSAL + LOCKED
FUNCTION = REFUSAL + EXIT + LOCKED


def upgrade() -> None:
    """Replace the function by the one that leaves at size nought, before any lock."""
    op.execute(FUNCTION)


def downgrade() -> None:
    """Give back the function of ``0076``."""
    op.execute(FUNCTION_OF_0076)
