# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a restoration keeps of the database it replaces, and writes back (WF-ADM-0160).

The rows kept — the journal of audit (#894), the backups (#893), a few tasks — are copied, once,
into a schema of their own in the same database, which the replacement of the schema ``public``
does not touch: a restoration taken up after an interruption finds them there, and does not read
again a database already half replaced. So are the rights of the role of the service, which the
dump of another installation names otherwise, and those of the routines, which the dump is restored
without (#4475), and, last, the task of the restoration that kept them: a restoration that finds
what another kept and never wrote back takes it over (#985). Each module keeps and writes back its
own table through these functions, by its table: no text here names one.
"""

from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Column,
    ColumnElement,
    Connection,
    MetaData,
    Table,
    Text,
    Uuid,
    case,
    delete,
    exists,
    func,
    insert,
    inspect,
    select,
    text,
    update,
)
from sqlalchemy.schema import CreateSchema, DropSchema

from waterfall.platform.database import Base
from waterfall.platform.logs import get_logger

if TYPE_CHECKING:
    from collections.abc import Collection
    from uuid import UUID

    from sqlalchemy.sql import FromClause

logger = get_logger(__name__)

SCHEMA = "restoring"
# The authors of a schedule, accounts the restored database may not hold (``replace_by_kept``).
AUTHORS = frozenset({"created_by", "updated_by"})
# The rights of the role of the service of the database on the tables of ``public``, as statements:
# its own name, ``<database>_service``, is the one the installation gives it (migration 0002). And
# the rights on the routines of ``public``, whoever holds them (#4475): the dump is restored without
# its rights, and a routine then gives ``EXECUTE`` to ``PUBLIC``, as PostgreSQL does by default.
# A statement on a routine says it too (``routine``, as ``to_regprocedure`` reads it): the routine
# the restored database lacks has none to give rights to, and the statement is skipped. The grant
# option (``WITH GRANT OPTION``) is not kept: no routine of the repository has it.
GRANTS = Table(
    "service_grant", MetaData(schema=SCHEMA), Column("statement", Text), Column("routine", Text)
)
# The task of the restoration whose keeping this is: the mark, written last, that all is kept.
MARK = Table("restoration", MetaData(schema=SCHEMA), Column("task_id", Uuid(as_uuid=True)))
SERVICE_GRANTS = """
WITH service AS (SELECT current_database() || '_service' AS name)
SELECT format('GRANT USAGE ON SCHEMA public TO %I', name) AS statement, NULL::text AS routine
FROM service
UNION ALL
SELECT format('GRANT %s ON public.%I TO %I', granted.privilege_type, class.relname, service.name),
    NULL
FROM pg_class AS class CROSS JOIN LATERAL aclexplode(class.relacl) AS granted, service
WHERE class.relnamespace = 'public'::regnamespace AND granted.grantee = service.name::regrole
UNION ALL
SELECT format(
    'GRANT %s (%I) ON public.%I TO %I',
    granted.privilege_type, attribute.attname, class.relname, service.name
), NULL
FROM pg_attribute AS attribute JOIN pg_class AS class ON class.oid = attribute.attrelid
CROSS JOIN LATERAL aclexplode(attribute.attacl) AS granted, service
WHERE class.relnamespace = 'public'::regnamespace AND granted.grantee = service.name::regrole
UNION ALL
SELECT format(
    'REVOKE ALL ON ROUTINE public.%I(%s) FROM PUBLIC',
    routine.proname, pg_get_function_identity_arguments(routine.oid)
), format('public.%I(%s)', routine.proname, oidvectortypes(routine.proargtypes))
FROM pg_proc AS routine
WHERE routine.pronamespace = 'public'::regnamespace AND routine.proacl IS NOT NULL
AND NOT EXISTS (SELECT FROM aclexplode(routine.proacl) AS granted WHERE granted.grantee = 0)
UNION ALL
SELECT format(
    'GRANT %s ON ROUTINE public.%I(%s) TO %s',
    granted.privilege_type, routine.proname, pg_get_function_identity_arguments(routine.oid),
    granted.grantee::regrole
), format('public.%I(%s)', routine.proname, oidvectortypes(routine.proargtypes))
FROM pg_proc AS routine CROSS JOIN LATERAL aclexplode(routine.proacl) AS granted
WHERE routine.pronamespace = 'public'::regnamespace
AND granted.grantee NOT IN (0, routine.proowner)
"""


def table_of(entity: type[Base]) -> Table:
    """Give the table of a class of rows."""
    return Base.metadata.tables[entity.__tablename__]


def kept(table: Table) -> Table:
    """Give the copy a restoration keeps of a table: its columns, without its constraints."""
    columns = (Column(column.name, column.type) for column in table.columns)
    return Table(table.name, MetaData(schema=SCHEMA), *columns)


def _held(connection: Connection, table: Table) -> Table:
    """Give the copy a restoration kept of a table, with the columns it was kept with alone.

    The keeping may be that of the code before an update, taken over since (``take_over``): it lacks
    the columns a migration added after it, which are then written back by their default, null.
    """
    copy = kept(table)
    held = {column["name"] for column in inspect(connection).get_columns(copy.name, schema=SCHEMA)}
    columns = (Column(column.name, column.type) for column in copy.columns if column.name in held)
    return Table(copy.name, MetaData(schema=SCHEMA), *columns)


def kept_for(connection: Connection) -> UUID | None:
    """Give the restoration whose keeping is whole in the database; ``None`` if none is.

    The mark is written last (``keep_grants``): without it, a keeping was cut short, or there is
    none.
    """
    if not inspect(connection).has_table(MARK.name, schema=SCHEMA):
        return None
    return connection.scalar(select(MARK.c.task_id))


def take_over(connection: Connection, restoration: UUID) -> None:
    """Make a keeping another restoration left that of ``restoration``."""
    connection.execute(update(MARK).values(task_id=restoration))


def begin_keeping(connection: Connection) -> None:
    """Make the schema of what is kept, anew: what a keeping cut short left in it is dropped."""
    connection.execute(DropSchema(SCHEMA, cascade=True, if_exists=True))
    connection.execute(CreateSchema(SCHEMA))


def keep_grants(connection: Connection, restoration: UUID) -> None:
    """Keep the rights of the service and the routines', then mark all kept, by ``restoration``."""
    connection.execute(text(f"CREATE TABLE {SCHEMA}.{GRANTS.name} AS {SERVICE_GRANTS}"))
    MARK.create(connection)
    connection.execute(insert(MARK).values(task_id=restoration))


def keep(
    connection: Connection, entity: type[Base], where: ColumnElement[bool] | None = None
) -> None:
    """Keep the rows of a table, those ``where`` says if it says any."""
    table = table_of(entity)
    copy = kept(table)
    copy.create(connection)
    rows = select(*table.columns)
    if where is not None:
        rows = rows.where(where)
    connection.execute(insert(copy).from_select([column.name for column in table.columns], rows))


def keep_more(connection: Connection, entity: type[Base], where: ColumnElement[bool]) -> None:
    """Add to what is kept of a table the rows ``where`` says, if the database still holds them.

    A row kept already is not kept twice; a table the database no longer holds — replaced, and
    not made again — adds nothing.
    """
    table = table_of(entity)
    if not inspect(connection).has_table(table.name):
        return
    copy = _held(connection, table)
    # Aliased: the table and its copy have one name, which a query may not give twice.
    held = copy.alias("held")
    names = [column.name for column in copy.columns]
    rows = select(*(table.c[name] for name in names))
    rows = rows.where(where, ~exists().where(held.c.id == table.c.id))
    connection.execute(insert(copy).from_select(names, rows))


def write_back(connection: Connection, entity: type[Base], unsure: Collection[str] = ()) -> None:
    """Write back the rows kept that the restored table lacks, by their identifier.

    A column of ``unsure`` refers to a row the restored database may not hold — the account that
    asked for a task, on another installation —: it is written back null where that row lacks.
    """
    table = table_of(entity)
    copy = _held(connection, table)
    names = [column.name for column in copy.columns]
    values = [_sure(table, copy, name) if name in unsure else copy.c[name] for name in names]
    lacking = select(*values).where(~exists().where(table.c.id == copy.c.id))
    connection.execute(insert(table).from_select(names, lacking))


def replace_by_kept(
    connection: Connection, entity: type[Base], unsure: Collection[str] = ()
) -> None:
    """Make the restored table hold the rows kept, and those alone.

    ``unsure`` as for ``write_back``.
    """
    connection.execute(delete(table_of(entity)))
    write_back(connection, entity, unsure)


def overwrite(connection: Connection, entity: type[Base], unsure: Collection[str] = ()) -> None:
    """Give the rows kept that the restored table holds too their state kept, by their identifier.

    What was kept is later than the backup: it wins (#987). A column the restored table has and
    the copy lacks — added by a migration since — keeps its value. ``unsure`` as for ``write_back``.
    """
    table = table_of(entity)
    # Aliased: the table and its copy have one name, which an UPDATE ... FROM may not give twice.
    copy = _held(connection, table).alias("kept")
    names = [column.name for column in copy.columns if column.name != "id"]
    values = {name: _sure(table, copy, name) if name in unsure else copy.c[name] for name in names}
    connection.execute(update(table).where(table.c.id == copy.c.id).values(values))


class UnsureColumnError(LookupError):
    """A column written back null where its row lacks names no single column it refers to."""


def _sure(table: Table, copy: FromClause, name: str) -> ColumnElement[object]:
    target = referred(table, name)
    held = exists().where(target == copy.c[name])
    return case((held, copy.c[name]), else_=None).label(name)


def referred(table: Table, name: str) -> Column[Any]:
    """Give the column a column of ``table`` refers to, by its one foreign key (#989).

    A key declared by another module — that of the account that asked for a task, added by the
    tables of the users — is there once that module is imported: a column without it, or with
    several, is an error that names it, not a row written back unsure.
    """
    keys = table.c[name].foreign_keys
    if len(keys) != 1:
        message = (
            f"{table.name}.{name} refers to {len(keys)} columns, not one: "
            "its foreign key is not declared, or its module not imported"
        )
        raise UnsureColumnError(message)
    return next(iter(keys)).column


def end_keeping(connection: Connection) -> None:
    """Give the role of the service its rights back, and the routines theirs, then drop the kept.

    A routine whose rights were set — ``EXECUTE`` taken from ``PUBLIC``, given to the role of the
    service — has them again, which the migrations do not set again: those that made it ran before
    the backup (#4475). One whose rights were never set keeps the default of PostgreSQL. A routine
    the restored database lacks is skipped, and said so: one warning per statement skipped, and
    a routine has two (its ``REVOKE`` and its ``GRANT``).
    """
    # A keeping written by the code from before the rights of the routines has no column
    # ``routine`` (#6776): its statements are all replayed, none being said to name a routine.
    columns = inspect(connection).get_columns(GRANTS.name, schema=SCHEMA)
    if any(column["name"] == "routine" for column in columns):
        kept_grants = connection.execute(select(GRANTS.c.statement, GRANTS.c.routine)).all()
    else:
        kept_grants = [(row[0], None) for row in connection.execute(select(GRANTS.c.statement))]
    for statement, routine in kept_grants:
        if routine is not None and connection.scalar(select(func.to_regprocedure(routine))) is None:
            logger.warning("restoration.routine_absent", routine=routine)
            continue
        # Sent with no parameter read (#6777, #6867): ``text`` would read a ``:word`` of a quoted
        # name as a bound parameter, and SQLAlchemy hands psycopg an empty tuple of parameters, on
        # which psycopg reads a ``%`` as a placeholder; ``no_parameters`` makes it call
        # ``cursor.execute(statement)`` with none. For this call only: the option set on the
        # connection would stay on the caller's.
        connection.exec_driver_sql(statement, execution_options={"no_parameters": True})
    connection.execute(DropSchema(SCHEMA, cascade=True))


def forget_keeping(connection: Connection) -> None:
    """Drop what a restoration kept, its databases not replaced: the rights are still in place."""
    connection.execute(DropSchema(SCHEMA, cascade=True, if_exists=True))
