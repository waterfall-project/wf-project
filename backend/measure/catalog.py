# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the catalogue of PostgreSQL says of the rows of a project (US-5720).

The set of the standard profile copies whole projects (``measure.standard``). Which tables hold the
rows of a project, their columns, their keys, their partitions and the guards of these are read
here, never written: a migration that adds a table changes nothing of the tool, and one that adds
what the tool cannot copy is refused (``CatalogError``), not copied wrong.
"""

from collections import defaultdict
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from typing import TYPE_CHECKING

from sqlalchemy import bindparam, text

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy import Connection

PROJECT = "project"
# The types of column the tool copies and verifies: ``measure.standard`` replaces the identifiers of
# ``uuid``, ``uuid[]``, ``jsonb`` and ``text``; the others hold none. Any other type is refused.
_COPIED = frozenset(
    {
        "boolean",
        "date",
        "integer",
        "jsonb",
        "numeric",
        "smallint",
        "text",
        "timestamp with time zone",
        "uuid",
        "uuid[]",
    }
)
KEPT_READING = "structure_reading"
"""The readings kept of the marked revisions: a cache, whose documents hold identifiers under a
compression, and whose digest names the work packages of the project: a copy would be stale at its
birth. They are not copied; the service makes a reading again at the first demand (US-2270)."""

_COLUMNS = text(
    "SELECT held.relname, held.relkind = 'p', named.attname, format_type(named.atttypid, NULL) "
    "FROM pg_class AS held JOIN pg_attribute AS named ON named.attrelid = held.oid "
    "WHERE held.relnamespace = 'public'::regnamespace AND held.relkind IN ('r', 'p') "
    "AND NOT held.relispartition AND named.attnum > 0 AND NOT named.attisdropped "
    "AND named.attgenerated = '' ORDER BY held.relname, named.attnum"
)
# The key as it is declared: those PostgreSQL adds for each partition are its own.
_KEYS = text(
    "SELECT key.conname, citing.relname, cited.relname, "
    "ARRAY(SELECT attname::text FROM unnest(key.conkey) WITH ORDINALITY AS each (number, place) "
    "JOIN pg_attribute ON attrelid = key.conrelid AND attnum = number ORDER BY place), "
    "ARRAY(SELECT attname::text FROM unnest(key.confkey) WITH ORDINALITY AS each (number, place) "
    "JOIN pg_attribute ON attrelid = key.confrelid AND attnum = number ORDER BY place) "
    "FROM pg_constraint AS key JOIN pg_class AS citing ON citing.oid = key.conrelid "
    "JOIN pg_class AS cited ON cited.oid = key.confrelid "
    "WHERE key.contype = 'f' AND key.conparentid = 0 "
    "AND citing.relnamespace = 'public'::regnamespace ORDER BY citing.relname, key.conname"
)
_PARTITIONS = text(
    "SELECT parent.relname, partition.relname FROM pg_inherits "
    "JOIN pg_class AS parent ON parent.oid = inhparent "
    "JOIN pg_class AS partition ON partition.oid = inhrelid "
    "WHERE parent.relnamespace = 'public'::regnamespace AND parent.relkind = 'p' "
    "AND partition.relkind = 'r' AND partition.relname = parent.relname || :suffix"
)
# The bit of ``tgtype`` that says a trigger fires on an insertion.
_ON_INSERT = 4
_GUARDS = text(
    "SELECT held.relname, tgname FROM pg_trigger JOIN pg_class AS held ON held.oid = tgrelid "
    "WHERE held.relnamespace = 'public'::regnamespace AND held.relname IN :partitions "
    "AND held.relispartition AND NOT tgisinternal AND (tgtype & :inserting) <> 0 "
    r"AND tgname LIKE '%\_refuse\_marked\_%' ORDER BY held.relname, tgname"
).bindparams(bindparam("partitions", expanding=True))
# Every trigger of the schema, those that hold the keys included.
_LIFTED = text(
    "SELECT held.relname, tgname FROM pg_trigger JOIN pg_class AS held ON held.oid = tgrelid "
    "WHERE held.relnamespace = 'public'::regnamespace AND tgenabled <> 'O' "
    "ORDER BY held.relname, tgname"
)
_UNGUARDED = text(
    "SELECT partition.relname, guard.tgname FROM pg_inherits "
    "JOIN pg_class AS parent ON parent.oid = inhparent "
    "JOIN pg_class AS partition ON partition.oid = inhrelid "
    "JOIN pg_trigger AS guard ON guard.tgrelid = parent.oid AND NOT guard.tgisinternal "
    "WHERE parent.relnamespace = 'public'::regnamespace AND parent.relkind = 'p' "
    "AND NOT EXISTS (SELECT FROM pg_trigger AS own WHERE own.tgrelid = partition.oid "
    "AND own.tgname = guard.tgname AND own.tgtype = guard.tgtype AND own.tgfoid = guard.tgfoid) "
    "ORDER BY partition.relname, guard.tgname"
)
_UNHELD = text(
    "SELECT conrelid::regclass::text, conname FROM pg_constraint "
    "WHERE contype = 'f' AND connamespace = 'public'::regnamespace "
    "AND NOT (convalidated AND conenforced) ORDER BY 1, 2"
)


class CatalogError(Exception):
    """The schema holds what the tool does not know how to copy, or lacks what it relies on."""


@dataclass(frozen=True, slots=True)
class Held:
    """A table: its columns that are written, each with its type, and whether it has partitions."""

    name: str
    columns: Mapping[str, str]
    is_partitioned: bool

    @property
    def scope(self) -> str:
        """Name the column that says the project of a row: that of the projects is their own."""
        return "id" if self.name == PROJECT else "project_id"

    def typed(self, *types: str) -> list[str]:
        """Name the columns of one of these types."""
        return [name for name, kind in self.columns.items() if kind in types]


@dataclass(frozen=True, slots=True)
class Key:
    """A foreign key: the columns of a table that cite those of another."""

    name: str
    table: str
    cited: str
    columns: tuple[str, ...]
    cited_columns: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Catalog:
    """The tables that hold the rows of a project, in the order their keys let them be written.

    ``reference`` the tables their keys reach out of the projects — the referential: accounts,
    categories, roles, calendars… —, whose objects a copy keeps citing. ``returning`` the columns of
    a project that cite its own rows, its revisions: written once these are.
    """

    tables: tuple[Held, ...]
    keys: tuple[Key, ...]
    reference: tuple[str, ...]
    returning: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Guard:
    """A trigger of a partition, named: the partition, and the trigger."""

    partition: str
    name: str


def read_catalog(connection: Connection) -> Catalog:
    """Read the tables that hold the rows of a project, their keys and their order."""
    columns: defaultdict[str, dict[str, str]] = defaultdict(dict)
    partitioned: set[str] = set()
    for name, is_partitioned, column, kind in connection.execute(_COLUMNS):
        columns[name][column] = kind
        if is_partitioned:
            partitioned.add(name)
    held = {
        name: Held(name, given, name in partitioned)
        for name, given in columns.items()
        if name != KEPT_READING and (name == PROJECT or "project_id" in given)
    }
    keys = [
        Key(name, table, cited, tuple(citing), tuple(referred))
        for name, table, cited, citing, referred in connection.execute(_KEYS)
    ]
    _refuse_unknown(held, keys)
    own = tuple(key for key in keys if key.table in held)
    returning = {
        column
        for key in own
        if key.table == PROJECT and key.cited in held
        for column in key.columns
    }
    return Catalog(
        tuple(held[name] for name in _ordered(held, own)),
        own,
        _reached(held, keys),
        tuple(sorted(returning)),
    )


def _refuse_unknown(held: Mapping[str, Held], keys: list[Key]) -> None:
    """Refuse what a copy would lose or could not rewrite."""
    if PROJECT not in held:
        message = "the database holds no table of the projects: its migrations are not applied"
        raise CatalogError(message)
    for table in held.values():
        for column, kind in table.columns.items():
            if kind not in _COPIED:
                message = (
                    f"{table.name}.{column} is of type {kind}, which the tool does not copy: the "
                    "identifiers it may hold would not be seen"
                )
                raise CatalogError(message)
    for key in keys:
        if key.cited in held and key.table not in held and key.table != KEPT_READING:
            message = f"{key.table} cites {key.cited} but names no project: it would not be copied"
            raise CatalogError(message)


def _ordered(held: Mapping[str, Held], keys: tuple[Key, ...]) -> list[str]:
    """Order the tables so that each follows those it cites, the projects first."""
    cited: dict[str, set[str]] = {name: {PROJECT} for name in sorted(held) if name != PROJECT}
    for key in keys:
        if key.table not in {PROJECT, key.cited} and key.cited in held:
            cited[key.table].add(key.cited)
    try:
        return list(TopologicalSorter(cited).static_order())
    except CycleError as cycle:
        message = f"the tables of a project cite each other in a circle: {cycle.args[1]}"
        raise CatalogError(message) from cycle


def _reached(held: Mapping[str, Held], keys: list[Key]) -> tuple[str, ...]:
    """Name the tables out of the projects that their keys reach, from one to the next."""
    reached: set[str] = set()
    ahead = set(held)
    while ahead:
        ahead = {key.cited for key in keys if key.table in ahead} - reached - set(held)
        reached |= ahead
    return tuple(sorted(reached))


def partitions_of(connection: Connection, catalog: Catalog, project_id: UUID) -> dict[str, str]:
    """Name the partition of a project in each table that has some; refuse one that lacks."""
    suffix = {"suffix": f"_p_{project_id.hex}"}
    rows = connection.execute(_PARTITIONS, suffix).all()
    named: dict[str, str] = {row[0]: row[1] for row in rows}
    lacking = [
        each.name for each in catalog.tables if each.is_partitioned and each.name not in named
    ]
    if lacking:
        message = f"the project {project_id} has no partition of {', '.join(lacking)}"
        raise CatalogError(message)
    return named


def insertion_guards(connection: Connection, partitions: list[str]) -> list[Guard]:
    """Name the guards that refuse an insertion in a marked revision, on these partitions alone.

    That of ``cost_structure`` is one trigger by row, which judges updates and deletions too:
    lifted, it judges none of the three.
    """
    rows = connection.execute(_GUARDS, {"partitions": partitions, "inserting": _ON_INSERT})
    return [Guard(partition, name) for partition, name in rows]


def guard_faults(connection: Connection) -> list[str]:
    """Say each trigger of the schema that is off, each partition that lacks one of its table's.

    And each foreign key that is not held: not validated, or not enforced. A schema as the
    migrations leave it has none.
    """
    return [
        *(f"{table}: {name} is lifted" for table, name in connection.execute(_LIFTED)),
        *(f"{table}: {name} lacks" for table, name in connection.execute(_UNGUARDED)),
        *(f"{table}: {name} is not held" for table, name in connection.execute(_UNHELD)),
    ]
