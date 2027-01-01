# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The aids of the tests of the migrations: a database of their own, the partitions described."""

import re
from contextlib import contextmanager
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import text
from support import service_role

from waterfall.platform.database import create_database_engine, engine_url

if TYPE_CHECKING:
    from collections.abc import Generator

    from sqlalchemy import Engine
    from sqlalchemy.engine import Connection


@contextmanager
def scratch_database(database_url: str, prefix: str = "waterfall_migration") -> Generator[Engine]:
    """Give an engine on a database of its own, without a table, dropped with its role after."""
    server = create_database_engine(database_url).execution_options(isolation_level="AUTOCOMMIT")
    name = f"{prefix}_{uuid4().hex}"
    with server.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    engine = create_database_engine(
        engine_url(database_url).set(database=name).render_as_string(hide_password=False)
    )
    try:
        yield engine
    finally:
        engine.dispose()
        with server.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
            connection.execute(text(f'DROP ROLE IF EXISTS "{service_role(engine.url)}"'))
        server.dispose()


# What the catalogue says of the partitions of a project (``:suffix``): their relation, columns,
# constraints and keys, those of other tables that name them, their indexes and triggers.
PARTITION_PARTS = text(
    "WITH part AS (SELECT oid FROM pg_class WHERE relname LIKE '%' || :suffix "
    "AND relnamespace = 'public'::regnamespace AND relkind = 'r') "
    "SELECT 'relation', c.oid::regclass::text, concat_ws(' ', c.relpersistence, "
    "c.relreplident, c.reloptions, pg_get_userbyid(c.relowner), c.relacl, "
    "pg_get_expr(c.relpartbound, c.oid), (SELECT inhparent::regclass::text FROM pg_inherits "
    "WHERE inhrelid = c.oid)) FROM pg_class AS c JOIN part USING (oid) "
    "UNION ALL SELECT 'column', a.attrelid::regclass::text || '.' || a.attname, "
    "concat_ws(' ', a.attnum, format_type(a.atttypid, a.atttypmod), a.attnotnull, a.attislocal, "
    "a.attinhcount, a.attstorage, a.attcompression, a.attcollation, "
    "pg_get_expr(d.adbin, d.adrelid)) FROM pg_attribute AS a JOIN part ON part.oid = a.attrelid "
    "LEFT JOIN pg_attrdef AS d ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
    "WHERE a.attnum > 0 AND NOT a.attisdropped "
    "UNION ALL SELECT 'constraint', k.conname, concat_ws(' ', k.conrelid::regclass::text, "
    "k.contype, k.conislocal, k.coninhcount, k.connoinherit, k.convalidated, "
    "k.conparentid <> 0, pg_get_constraintdef(k.oid)) FROM pg_constraint AS k "
    "JOIN part ON part.oid = k.conrelid OR part.oid = k.confrelid "
    "UNION ALL SELECT 'index', i.indexrelid::regclass::text, concat_ws(' ', "
    "EXISTS (SELECT FROM pg_inherits WHERE inhrelid = i.indexrelid), "
    "pg_get_indexdef(i.indexrelid)) FROM pg_index AS i JOIN part ON part.oid = i.indrelid "
    "UNION ALL SELECT 'trigger', t.tgname, concat_ws(' ', t.tgenabled, t.tgisinternal, "
    "t.tgparentid <> 0, pg_get_triggerdef(t.oid)) FROM pg_trigger AS t "
    "JOIN part ON part.oid = t.tgrelid"
)


# A name PostgreSQL makes up from that of a partition, for a constraint or an index. Cut at 63
# bytes, it keeps only the first figures of the identifier of the project: two projects that share
# them clash, and the second is numbered and cut shorter, ``_id__key`` against ``_id_key1`` (#7153).
# Only its kind is kept; the table and the definition stand beside it, in the description.
MADE_UP = re.compile(r"\b\w+?_p_[0-9a-f]{1,32}_(?:\w*?_)??(pkey|fkey|key|idx|excl|check)\d*\b")


def partition_parts(connection: Connection, project_id: UUID) -> list[tuple[str, str, str]]:
    """Describe the partitions of a project, but for their names.

    A name made up from that of a partition becomes ``P_`` and its kind; the identifier of the
    project elsewhere becomes ``P``; the number the server gives a name — of a key that names a
    partition, of an internal trigger — becomes ``N``. A part more or less still tells.
    """
    suffix = f"_p_{project_id.hex}"

    def unnamed(value: str) -> str:
        value = MADE_UP.sub(r"P_\1", value.replace(str(project_id), "P"))
        return re.sub(r"_\d+\b", "_N", re.sub(r"_p_[0-9a-f]{1,32}", "_p_P", value))

    rows = connection.execute(PARTITION_PARTS, {"suffix": suffix})
    return sorted((part, unnamed(name), unnamed(form)) for part, name, form in rows)


# The tables a deletion of cost structures reaches: those whose key names one of them, again and
# again, each with its partitions, which hold their own copy of the key and of the triggers.
REACHED = text(
    "WITH RECURSIVE reached(oid) AS (SELECT 'cost_structure'::regclass::oid "
    "UNION SELECT k.conrelid FROM pg_constraint AS k JOIN reached ON k.confrelid = reached.oid "
    "WHERE k.contype = 'f') "
    "SELECT DISTINCT r::regclass::text FROM (SELECT oid AS r FROM reached "
    "UNION SELECT inhrelid FROM pg_inherits JOIN reached ON inhparent = reached.oid) AS each"
)
# The structures 0077 takes up none of: the differentials, the own estimates and their bases; and
# before them, what names one under a key that refuses (``RESTRICT``): the evaluation of a risk and
# what an own estimate pruned abandons.
BRANCHES = [
    text(
        "DELETE FROM risk_evaluation WHERE structure_id IN "
        "(SELECT id FROM cost_structure WHERE kind IN ('amendment', 'risk', 'base'))"
    ),
    text(
        "DELETE FROM own_estimate_abandonment WHERE structure_id IN "
        "(SELECT id FROM cost_structure WHERE kind IN ('amendment', 'risk', 'base'))"
    ),
    text("DELETE FROM cost_structure WHERE kind IN ('amendment', 'risk', 'base')"),
]


def without_branches(owner: Engine) -> None:
    """Delete the differentials, the own estimates and the bases, and what follows them, as owner.

    ``0077`` (EP-45) takes up none of them, and refuses to apply or to be undone while one exists
    (the decision of the author of 2026-12-13): a test that takes a loaded database below it and
    back takes them out first, as an operator would. The triggers of the users of the tables
    reached — the guard of a marked revision among them — are off for the deletion alone; the keys
    still hold: what names a structure under ``CASCADE`` follows it, what names one under
    ``RESTRICT`` is deleted first, by name, and a row forgotten would stop the deletion.
    """
    with owner.begin() as connection:
        tables = connection.scalars(REACHED).all()
        for name in tables:
            connection.execute(text(f'ALTER TABLE "{name}" DISABLE TRIGGER USER'))
        for statement in BRANCHES:
            connection.execute(statement)
        for name in tables:
            connection.execute(text(f'ALTER TABLE "{name}" ENABLE TRIGGER USER'))


TECHNICAL_ACCOUNTS = [
    text(
        "DELETE FROM contributor USING user_account AS held "
        "WHERE held.id = user_account_id AND held.origin = 'technical'"
    ),
    text(
        "DELETE FROM user_access_role USING user_account AS held "
        "WHERE held.id = user_account_id AND held.origin = 'technical'"
    ),
    text("DELETE FROM user_account WHERE origin = 'technical'"),
]


def without_technical_accounts(owner: Engine) -> None:
    """Delete the technical accounts, and what names them, as owner.

    ``0086`` (EP-47) refuses to be undone while the table of the accounts holds one (WF-ADM-0210),
    and the witness holds one: a test that takes a loaded database below it takes it out first.
    The journal, which no key ties to an account, keeps what it did.
    """
    with owner.begin() as connection:
        for statement in TECHNICAL_ACCOUNTS:
            connection.execute(statement)


# The row of the installation and the settings of the reference, in SQL, as the schema holds them
# from 0069 to 0076. The bootstrap of the code of now reads the link of a branch to its base, which
# 0077 makes (EP-45): a test of a migration before it writes what it needs itself.
INSTALLATION = text(
    "INSERT INTO installation (id, default_language, avatar_max_bytes, external_backup_max_bytes,"
    " installed_at, time_zone) VALUES (1, 'fr', 1048576, 21474836480, now(), 'UTC')"
)
REFERENCE_SETTING = text(
    "INSERT INTO reference_setting (id, currency_code, company_name, probability_bound_1,"
    " probability_bound_2, probability_bound_3, severity_bound_1, severity_bound_2,"
    " severity_bound_3, risk_zones, cost_watch, cost_alert, schedule_watch, schedule_alert,"
    " max_weeks_between_reviews, lock_version, created_at, updated_at)"
    " VALUES (1, 'EUR', 'Delmas Automatismes', 0.25, 0.5, 0.75, 0.01, 0.05, 0.1,"
    " ARRAY['nominal', 'nominal', 'nominal', 'watch', 'nominal', 'nominal', 'watch', 'watch',"
    " 'nominal', 'watch', 'watch', 'alert', 'watch', 'watch', 'alert', 'alert'],"
    " 0.9, 0.8, 0.9, 0.8, 6, 1, now(), now())"
)


def install_before_0077(engine: Engine) -> None:
    """Write the row of the installation and the settings of the reference, in SQL, as the owner."""
    with engine.begin() as connection:
        connection.execute(INSTALLATION)
        connection.execute(REFERENCE_SETTING)
