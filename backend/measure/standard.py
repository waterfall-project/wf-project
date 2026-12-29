# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The set of the standard profile: the projects of the demonstration, multiplied (US-5720).

The standard profile is twenty-five users, each on a project of his own, some fifty projects in the
database. A project of the demonstration takes the core most of an hour to load: the set is loaded
once by the core (``make service-demo``), then multiplied here, in the database. It serves the
measure alone: neither the reference set nor the test of a figure of the domain uses it, and this
tool stays out of the image (``backend/Dockerfile`` copies ``src`` alone).

``make service-standard`` (``python -m measure.standard``) copies whole projects, table by table as
the catalogue names them (``measure.catalog``): each clone under the code of its source, suffixed
(``DA.2511-c01``), its partitions made by ``create_project_partitions``, and every identifier of an
object of the project replaced by a new one, wherever it is cited — a column, a list, a document —;
what cites the referential, an account, a category, a role, is kept.

The rows of the marked revisions are refused by the guards of their tables. They are written into
the partitions of the clone, each named itself, whose guards that judge an insertion are lifted one
by one for the time of the copy: never those of a table, nor of the partition of another project.
That of ``cost_structure`` is a single trigger, which judges updates and deletions too: it is off
whole, on the partition of the clone. Everything —
the copies, the guards put back, the verification — is one transaction: a failure, at any point,
leaves the database as it was, no guard lifted and no clone. Because it lifts guards, the tool
refuses any database but that of the service platform of a slot (``platform_address``), and one that
holds clones already (``multiply``).

``--check`` replays the verification alone (``faults``), which writes nothing:
``make service-standard-backup`` does before it keeps the set.
"""

import argparse
import os
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import cycle, islice
from time import perf_counter
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    String,
    Uuid,
    case,
    cast,
    column,
    delete,
    func,
    insert,
    literal,
    null,
    select,
    table,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.dialects.postgresql import insert as insert_new
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError
from sqlalchemy.types import NullType

from measure.catalog import (
    PROJECT,
    CatalogError,
    guard_faults,
    insertion_guards,
    partitions_of,
    read_catalog,
)
from measure.target import HOST
from waterfall.platform.database import create_database_engine
from wftools.slots import names, ports

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping, Sequence
    from uuid import UUID

    from sqlalchemy import ColumnElement, Connection, Engine, FromClause, Select, TableClause

    from measure.catalog import Catalog, Guard, Held, Key

_OWNER = "waterfall"
"""The owner of the schema, who alone lifts a guard: the one the migrations run as."""

# The slots looked through for the platform the environment names: far more than a workstation has.
_SLOTS = 100
_IDENTIFIER = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_CLONE = re.compile(r"^(?P<source>.+)-c\d{2,}$")
# The identifiers of the objects of the project being copied, and the new one of each.
_RENAMED = table("renamed", column("old", Uuid), column("new", Uuid))
# The identifiers a project cites, the referential's left out: by project, for the verification.
_CITED = table("cited", column("project_id", Uuid), column("id", Uuid))

_WORKING_TABLES = """
CREATE TEMPORARY TABLE renamed (old uuid PRIMARY KEY, new uuid NOT NULL UNIQUE) ON COMMIT DROP;
CREATE TEMPORARY TABLE cited (project_id uuid, id uuid, PRIMARY KEY (project_id, id))
    ON COMMIT DROP;
CREATE TEMPORARY TABLE referential (id uuid PRIMARY KEY) ON COMMIT DROP;
"""
# A document split around its identifiers, each looked up alone, then put together again.
_RENAMING_FUNCTIONS = r"""
CREATE OR REPLACE FUNCTION pg_temp.renamed_text(document text, identifier text) RETURNS text
LANGUAGE sql STABLE AS $$
    SELECT string_agg(
        coalesce(
            (
                SELECT new::text FROM renamed
                WHERE old = CASE WHEN piece ~ ('^' || identifier || '$') THEN piece::uuid END
            ),
            piece
        ),
        '' ORDER BY place
    )
    FROM regexp_split_to_table(
        regexp_replace(document, '(' || identifier || ')', E'\x01\\1\x01', 'g'), E'\x01'
    ) WITH ORDINALITY AS split (piece, place)
$$;
CREATE OR REPLACE FUNCTION pg_temp.renamed_list(identifiers uuid[]) RETURNS uuid[]
LANGUAGE sql STABLE AS $$
    SELECT coalesce(array_agg(coalesce(new, id) ORDER BY place), identifiers)
    FROM unnest(identifiers) WITH ORDINALITY AS listed (id, place)
    LEFT JOIN renamed ON old = id
$$;
"""


class RefusedError(Exception):
    """The database is not one the tool multiplies: it says why, and nothing is written."""


@dataclass(frozen=True, slots=True)
class Plan:
    """What the set holds: ``clones`` copies of the project ``played``, ``total`` projects in all.

    The others of the demonstration are copied in turn until the total is reached.
    """

    played: str
    clones: int
    total: int

    def copies(self, codes: Sequence[str]) -> list[tuple[str, str]]:
        """Give the code of each source and of its clone, for the projects the database holds."""
        others = [code for code in sorted(codes) if code != self.played]
        rest = max(0, self.total - len(codes) - self.clones) if others else 0
        sources = [self.played] * self.clones + sorted(islice(cycle(others), rest))
        ranks: dict[str, int] = {}
        copies: list[tuple[str, str]] = []
        for source in sources:
            ranks[source] = ranks.get(source, 0) + 1
            copies.append((source, f"{source}-c{ranks[source]:02d}"))
        return copies


STANDARD = Plan(played="DA.2511", clones=25, total=50)
"""The standard profile: a clone of DA.2511 for each of its twenty-five users, fifty projects."""


def platform_address(environment: Mapping[str, str]) -> str:
    """Give the address of the database of the service platform of a slot, as the owner of it.

    The Makefile gives the targets of a slot its project of Compose and its port together
    (``wftools.slots``). Both are asked, and must be of the same slot: a port alone, 5432 by
    default elsewhere, could be that of any PostgreSQL of the workstation. No other address is
    taken, from the command line or from ``WATERFALL_DATABASE_URL``.

    What is refused is an address, not a database: nothing asks the one that answers what it is.
    The pair of the slot 0, that of the main repository, on the port 5432, is taken as
    ``make measure-core`` takes it: another PostgreSQL listening there, with the same password of
    its owner, would be taken for the platform.
    """
    lacking = [
        name
        for name in (
            "WATERFALL_SERVICE_PROJECT",
            "WATERFALL_POSTGRES_PORT",
            "WATERFALL_POSTGRES_PASSWORD",
        )
        if not environment.get(name)
    ]
    if lacking:
        message = f"{', '.join(lacking)} not set: run make service-standard, in a worktree's slot"
        raise RefusedError(message)
    project, port = (
        environment["WATERFALL_SERVICE_PROJECT"],
        environment["WATERFALL_POSTGRES_PORT"],
    )
    if not any(
        (names(slot)["WATERFALL_SERVICE_PROJECT"], str(ports(slot)["WATERFALL_POSTGRES_PORT"]))
        == (project, port)
        for slot in range(_SLOTS)
    ):
        message = f"{project} on the port {port} is not the service platform of a slot"
        raise RefusedError(message)
    return URL.create(
        "postgresql",
        username=_OWNER,
        password=environment["WATERFALL_POSTGRES_PASSWORD"],
        host=HOST,
        port=int(port),
        database="waterfall",
    ).render_as_string(hide_password=False)


def clauses(held: Held, name: str | None = None) -> TableClause:
    """Give a table of the catalogue, or one of its partitions by its name, to a statement."""
    kinds = {"uuid": Uuid(), "jsonb": JSONB()}
    return table(
        name or held.name,
        *(column(each, kinds.get(kind)) for each, kind in held.columns.items()),
        schema="public",
    )


def _projects(connection: Connection) -> dict[str, UUID]:
    """Give the project of each code; one without a code has none to suffix, and is refused."""
    projects = table(PROJECT, column("code"), column("id", Uuid), schema="public")
    found: dict[str, UUID] = {}
    for code, project_id in connection.execute(select(projects.c.code, projects.c.id)):
        if code is None:
            message = f"the project {project_id} has no code: this is not the demonstration set"
            raise RefusedError(message)
        found[code] = project_id
    return found


def _sources(connection: Connection, plan: Plan) -> dict[str, UUID]:
    """Give the projects to copy, or refuse the database: with clones, or without the set."""
    projects = _projects(connection)
    clones = sorted(code for code in projects if _CLONE.match(code))
    if clones:
        message = (
            f"the database holds {len(clones)} clones already, {clones[0]} the first: load the "
            "demonstration set again on a platform of new data, or restore the standard one"
        )
        raise RefusedError(message)
    if plan.played not in projects:
        message = f"the database holds no {plan.played}: load it first (make service-demo)"
        raise RefusedError(message)
    if len(projects) + len(plan.copies(list(projects))) != plan.total:
        message = f"{len(projects)} projects do not make {plan.total}: the set is not loaded whole"
        raise RefusedError(message)
    return projects


class Cloning:
    """The copy of projects within one transaction: its working tables, what the catalogue says."""

    def __init__(self, connection: Connection) -> None:
        """Read the catalogue, and make the working tables, gone with the transaction."""
        self.connection = connection
        self.catalog: Catalog = read_catalog(connection)
        connection.exec_driver_sql(_WORKING_TABLES)
        connection.exec_driver_sql(_RENAMING_FUNCTIONS)
        referential = table("referential", column("id", Uuid))
        for name in self.catalog.reference:
            source = table(name, column("id", Uuid), schema="public")
            connection.execute(insert(referential).from_select(["id"], select(source.c.id)))
        connection.execute(text("ANALYZE referential"))

    def cite(self, project_id: UUID) -> None:
        """Read the identifiers the rows of a project cite, but those of the referential.

        Its columns, its lists and its documents are read alike: a lineage no node holds any more,
        an entry of the undoing that names a task deleted, are of the project too.
        """
        readings: list[Select[Any]] = []
        for held in self.catalog.tables:
            source = clauses(held)
            of_project = source.c[held.scope] == project_id
            readings += [select(source.c[each]).where(of_project) for each in held.typed("uuid")]
            readings += [
                select(func.unnest(source.c[each], type_=Uuid())).where(of_project)
                for each in held.typed("uuid[]")
            ]
            readings += [
                named_in(source, source.c[each]).where(of_project) for each in held.typed("jsonb")
            ]
        referential = table("referential", column("id", Uuid))
        for reading in readings:
            each = reading.subquery().c[0]
            known = select(referential.c.id).where(referential.c.id == each).exists()
            self.connection.execute(
                insert_new(_CITED)
                .from_select(
                    ["project_id", "id"],
                    select(literal(project_id, Uuid), each)
                    .where(each.is_not(None), ~known)
                    .distinct(),
                )
                .on_conflict_do_nothing()
            )
        self.connection.execute(text("ANALYZE cited"))

    def rename(self, project_id: UUID) -> UUID:
        """Draw a new identifier for each one the project cites; give the one of its clone.

        They are of version 7 and drawn in the order of those they replace: what the core sorts by
        identifier keeps its order in the clone.
        """
        self.connection.execute(delete(_RENAMED))
        ordered = (
            select(_CITED.c.id)
            .where(_CITED.c.project_id == project_id)
            .order_by(_CITED.c.id)
            .subquery()
        )
        self.connection.execute(
            insert(_RENAMED).from_select(["old", "new"], select(ordered.c.id, func.uuidv7()))
        )
        self.connection.execute(text("ANALYZE renamed"))
        return self.connection.execute(
            select(_RENAMED.c.new).where(_RENAMED.c.old == project_id)
        ).scalar_one()

    def clone(self, project_id: UUID, code: str) -> UUID:
        """Copy a project, its identifiers read already (``cite``), under a code of its own."""
        clone_id = self.rename(project_id)
        self.connection.execute(select(func.create_project_partitions(clone_id)))
        partitions = partitions_of(self.connection, self.catalog, clone_id)
        guards = insertion_guards(self.connection, sorted(partitions.values()))
        with lifted(self.connection, guards):
            for held in self.catalog.tables:
                written = partitions.get(held.name, held.name)
                self.copy(held, clauses(held, written), project_id, code)
                if held.is_partitioned:
                    # The keys of the tables that follow are looked up in it: planned on nothing,
                    # each row would be sought by a reading of the whole partition.
                    self.connection.execute(
                        text(f"ANALYZE public.{quoted(self.connection, written)}")
                    )
        self.close(project_id, clone_id)
        return clone_id

    def copy(self, held: Held, into: TableClause, project_id: UUID, code: str) -> None:
        """Copy the rows a project has in a table, their identifiers replaced."""
        source = clauses(held)
        joined: FromClause = source
        values: list[ColumnElement[Any]] = []
        for name, kind in held.columns.items():
            value: ColumnElement[Any] = source.c[name]
            if held.name == PROJECT and name in self.catalog.returning:
                value = null()
            elif (held.name, name) == (PROJECT, "code"):
                value = literal(code)
            elif name == "project_code":
                value = case((value.is_not(None), literal(code)))
            elif kind == "uuid":
                renamed = _RENAMED.alias()
                joined = joined.outerjoin(renamed, renamed.c.old == value)
                value = func.coalesce(renamed.c.new, value)
            elif kind == "uuid[]":
                value = func.pg_temp.renamed_list(value)
            elif kind in {"jsonb", "text"}:
                written = cast(value, String)
                again = func.pg_temp.renamed_text(written, _IDENTIFIER)
                value = case(
                    (
                        written.regexp_match(_IDENTIFIER),
                        cast(again, JSONB) if kind == "jsonb" else again,
                    ),
                    else_=value,
                )
            values.append(value)
        rows = select(*values).select_from(joined).where(source.c[held.scope] == project_id)
        self.connection.execute(insert(into).from_select(list(held.columns), rows))

    def close(self, project_id: UUID, clone_id: UUID) -> None:
        """Write what the project of a clone cites of its own rows, now written: its revisions."""
        projects = clauses(self.catalog.tables[0])
        source = projects.alias()
        for name in self.catalog.returning:
            new = (
                select(_RENAMED.c.new)
                .join_from(source, _RENAMED, _RENAMED.c.old == source.c[name])
                .where(source.c.id == project_id)
                .scalar_subquery()
            )
            self.connection.execute(
                update(projects).where(projects.c.id == clone_id).values({name: new})
            )


def named_in(source: TableClause, document: ColumnElement[Any]) -> Select[Any]:
    """Read the identifiers a text or a document of the rows of a table names."""
    found = func.regexp_matches(cast(document, String), _IDENTIFIER, "g", type_=ARRAY(String))
    return select(cast(func.array_to_string(found, ""), Uuid)).select_from(source)


def quoted(connection: Connection, name: str) -> str:
    """Quote the name of a table or of a trigger, which no parameter carries."""
    return connection.dialect.identifier_preparer.quote(name)


@contextmanager
def lifted(connection: Connection, guards: Sequence[Guard]) -> Generator[None]:
    """Lift these guards, each named with its partition, and put each back after the block.

    A block that raises leaves its transaction to the rollback, which puts them back: a statement
    more would be refused in a transaction that failed.
    """
    for verb in ("DISABLE", "ENABLE"):
        for guard in guards:
            partition, name = quoted(connection, guard.partition), quoted(connection, guard.name)
            connection.execute(text(f"ALTER TABLE public.{partition} {verb} TRIGGER {name}"))
        if verb == "DISABLE":
            yield


def multiply(engine: Engine, plan: Plan, say: Callable[[str], object] = lambda _: None) -> None:
    """Multiply the projects of a database into the set of a plan, verified, in one transaction.

    ``RefusedError``, before anything is written, on a database that holds clones already or that
    does not hold the project to clone, and on a copy the verification faults: undone whole.
    """
    with engine.begin() as connection:
        sources = _sources(connection, plan)
        # The guard of the indicators waits for the end of the transaction: a trigger pending
        # would forbid putting the others back.
        connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
        cloning = Cloning(connection)
        copies = plan.copies(list(sources))
        for source in sorted({source for source, _ in copies}):
            cloning.cite(sources[source])
        for source, code in copies:
            began = perf_counter()
            cloning.clone(sources[source], code)
            say(f"{code}: copied in {perf_counter() - began:.1f} s")
        found = verify(cloning, plan)
        if found:
            message = f"the copy is undone, {len(found)} faults, the first: {found[0]}"
            raise RefusedError(message)
    # The plans of the measure, on every partition at once, ask the statistics of the tables too.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("ANALYZE"))


def faults(engine: Engine, plan: Plan) -> list[str]:
    """Verify the set a database holds, alone: what is wrong with it, nothing if it is whole."""
    with engine.connect() as connection:
        found = verify(Cloning(connection), plan)
        connection.rollback()
    return found


def verify(cloning: Cloning, plan: Plan) -> list[str]:
    """Say what is wrong with the clones: their number, their rows, their identifiers, the guards.

    Each clone has as many rows as its source in each table and cites as many objects, none of them
    its source's; each key of its rows is held, and no guard of the schema is lifted.
    """
    connection, catalog = cloning.connection, cloning.catalog
    projects = _projects(connection)
    clones = {code: match["source"] for code in sorted(projects) if (match := _CLONE.match(code))}
    expected = {
        clone: source
        for source, clone in plan.copies([code for code in projects if code not in clones])
    }
    if clones != expected or len(projects) != plan.total:
        said = f"{len(expected)} expected, {plan.clones} of {plan.played}, {plan.total} projects"
        return [f"{len(clones)} clones held, {said} in all"]
    for code in sorted({*clones, *clones.values()}):
        cloning.cite(projects[code])
    found: list[str] = []
    for clone, source in clones.items():
        ours, theirs = projects[clone], projects[source]
        found += [
            f"{clone}: {rows} rows of {held.name}, {source} has {of_source}"
            for held in catalog.tables
            if (rows := counted(connection, held, ours))
            != (of_source := counted(connection, held, theirs))
        ]
        found += [f"{clone}: {said}" for said in _identifier_faults(cloning, ours, theirs)]
        found += [
            f"{clone}: {missed} rows of {key.table} cite no row of {key.cited} ({key.name})"
            for key in catalog.keys
            if (missed := orphans(connection, catalog, key, ours))
        ]
    return found + guard_faults(connection)


def counted(connection: Connection, held: Held, project_id: UUID) -> int:
    """Count the rows a project has in a table."""
    rows = clauses(held)
    asked = select(func.count()).select_from(rows).where(rows.c[held.scope] == project_id)
    return connection.execute(asked).scalar_one()


def _identifier_faults(cloning: Cloning, clone_id: UUID, source_id: UUID) -> list[str]:
    """Say the identifiers of its source a clone cites, and whether each has one of its own."""
    connection = cloning.connection
    ours, theirs = _CITED.alias(), _CITED.alias()
    of_source = select(theirs.c.id).where(theirs.c.project_id == source_id)
    found: list[str] = []
    shared = select(func.count()).where(ours.c.project_id == clone_id, ours.c.id.in_(of_source))
    if kept := connection.execute(shared).scalar_one():
        found.append(f"{kept} identifiers of its source")
    sizes = [
        connection.execute(
            select(func.count()).select_from(_CITED).where(_CITED.c.project_id == each)
        ).scalar_one()
        for each in (clone_id, source_id)
    ]
    if sizes[0] != sizes[1]:
        found.append(f"{sizes[0]} objects cited, {sizes[1]} by its source")
    for held in cloning.catalog.tables:
        rows = clauses(held)
        for name in held.typed("text"):
            each = named_in(rows, rows.c[name]).where(rows.c[held.scope] == clone_id).subquery()
            named = select(func.count()).select_from(each).where(each.c[0].in_(of_source))
            if kept := connection.execute(named).scalar_one():
                found.append(f"{held.name}.{name} names {kept} identifiers of its source")
    return found


def orphans(connection: Connection, catalog: Catalog, key: Key, project_id: UUID) -> int:
    """Count the rows of a project whose key cites no row; a key with a null cites none to hold."""
    held = next(each for each in catalog.tables if each.name == key.table)
    citing = clauses(held)
    cited = table(
        key.cited, *(column(each, NullType) for each in key.cited_columns), schema="public"
    ).alias()
    pairs = zip(key.columns, key.cited_columns, strict=True)
    met = select(literal(1)).where(*(cited.c[to] == citing.c[each] for each, to in pairs))
    asked = select(func.count()).select_from(citing)
    asked = asked.where(
        citing.c[held.scope] == project_id,
        *(citing.c[each].is_not(None) for each in key.columns),
        ~met.exists(),
    )
    return connection.execute(asked).scalar_one()


def _said(line: str) -> None:
    """Write a line at once: minutes go by between the first clone and the last."""
    sys.stdout.write(f"{line}\n")
    sys.stdout.flush()


def main(argv: Sequence[str] | None = None, plan: Plan = STANDARD) -> int:
    """Multiply the set, or replay its verification; 1 on a refusal or a fault, said."""
    parser = argparse.ArgumentParser(
        prog="python -m measure.standard",
        description="Multiply the demonstration set into the set of the standard profile, on the "
        "service platform of the slot.",
    )
    parser.add_argument(
        "--check", action="store_true", help="replay the verification alone, writing nothing"
    )
    checking: bool = parser.parse_args(argv).check
    try:
        engine = create_database_engine(platform_address(os.environ))
        try:
            began = perf_counter()
            if checking:
                found = faults(engine, plan)
            else:
                multiply(engine, plan, _said)
                found = []
        finally:
            engine.dispose()
    except (RefusedError, CatalogError) as error:
        sys.stderr.write(f"measure.standard: {error}\n")
        return 1
    except OperationalError as error:
        # The message of the driver, not that of SQLAlchemy, which quotes the statement and its
        # values; libpq writes no password in it.
        sys.stderr.write(
            f"measure.standard: the database does not answer or gave up: {error.orig}\n"
            "measure.standard: is the platform of the slot started (make service-up)?\n"
        )
        return 1
    if found:
        sys.stderr.writelines(f"measure.standard: {said}\n" for said in found)
        return 1
    sys.stdout.write(
        f"the standard set is whole: {plan.total} projects, {plan.clones} clones of "
        f"{plan.played}, {'verified' if checking else 'made and verified'} in "
        f"{perf_counter() - began:.0f} s\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
