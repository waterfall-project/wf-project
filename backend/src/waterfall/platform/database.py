# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The database: the naming of constraints, the types every table shares, the sessions.

SQLAlchemy 2 with synchronous sessions, over psycopg 3. A request is one transaction
(``Database.transaction``): it commits when the block ends and rolls back when it raises. A task
that reads a whole structure to turn it into a file or a report reads it in a transaction of its
own, frozen (``frozen_reading``). A text
a table sorts is compared code point by code point, and a search ignores case and accents
(contract, README; sql.md, "Trier et chercher un texte"): both are said here once.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from psycopg import OperationalError as DriverOperationalError
from psycopg.errors import UniqueViolation
from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    ColumnElement,
    DateTime,
    Engine,
    MetaData,
    SQLColumnExpression,
    Table,
    Text,
    Uuid,
    any_,
    bindparam,
    column,
    create_engine,
    event,
    func,
    literal,
    select,
    text,
    true,
)
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm import DeclarativeBase, Session, SessionTransaction, sessionmaker
from sqlalchemy.types import TypeDecorator
from structlog.contextvars import get_contextvars

from waterfall.platform.logs import get_logger, logging_context

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterable, Mapping, Sequence
    from uuid import UUID

    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.sql.selectable import TableValuedAlias

# The name of every constraint and index, declared once: a migration that writes none gets
# these, and the tables the code declares get them too, so the two cannot drift apart.
NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
}


# The key, in the ``info`` of a table, of the values of the one row the migrations write and the
# service then changes — a schedule (EP-13) —: the tests, which empty every other table after each,
# write that row back at these values.
SHIPPED_ROW = "shipped_row"

# The collation of a text a table sorts: the order of the code points, accents and case included.
CODE_POINTS = "C"
# The collation a search lowers a text in: one that knows every letter, where ``C`` lowers the
# ASCII ones alone.
EVERY_LETTER = "und-x-icu"


def folded(text: SQLColumnExpression[str | None]) -> ColumnElement[str]:
    """Give a text as a search compares it: transliterated by ``unaccent``, then lowered."""
    return func.lower(func.unaccent(text).collate(EVERY_LETTER))


def contains(text: SQLColumnExpression[str | None], searched: str) -> ColumnElement[bool]:
    """Tell whether a text holds the one searched, whatever their case and accents.

    By ``strpos`` and not ``LIKE``: a ``%`` or a ``_`` searched is a letter like another. A null
    text — the name of an anonymised account — holds nothing.
    """
    return func.strpos(folded(text), folded(literal(searched, Text))) > 0


def among(column: SQLColumnExpression[UUID | None], values: Iterable[UUID]) -> ColumnElement[bool]:
    """Tell whether an identifier is one of those named, given as one array parameter.

    The condition ``IN`` would ask, but whatever their number one parameter and one text: a list
    of thousands of identifiers — the lines of a structure — costs, each time, a text to render
    and a statement to parse on both sides, which a reading of a whole structure paid several
    times over (#3048).
    """
    return column == any_(bindparam(None, list(values), type_=ARRAY(Uuid())))


def copies(mapping: Mapping[UUID, UUID], name: str) -> TableValuedAlias:
    """Give identifiers and those of their copies as a table named ``name``: ``source``, ``copy``.

    Two array parameters, unnested side by side: a copy of thousands of rows is then one
    ``INSERT … SELECT`` that joins it, the rows never leaving the database, where sending them one
    by one cost the opening of a revision most of its ten seconds (US-2240, #3102).
    """
    return unnested(name, {"source": list(mapping), "copy": list(mapping.values())})


def unnested(name: str, columns: Mapping[str, Sequence[UUID | None]]) -> TableValuedAlias:
    """Give columns of identifiers, of one length, as a table named ``name``, one array each.

    As ``copies``, for rows that carry more than one copy: a link, its structure and its two tasks.
    """
    arrays = (bindparam(None, list(each), type_=ARRAY(Uuid())) for each in columns.values())
    return (
        func.unnest(*arrays)
        .table_valued(*(column(each, Uuid()) for each in columns))
        .render_derived(name=name)
    )


def copied_columns(
    table: Table, replaced: Mapping[str, ColumnElement[Any]]
) -> tuple[list[str], list[ColumnElement[Any]]]:
    """Give the columns of a table, and what a copy of its rows writes in each, for ``from_select``.

    Each column as it is, but those ``replaced`` names: a column added to the table later is copied
    too, without a word here.
    """
    names = [each.name for each in table.columns]
    return names, [replaced.get(name, table.c[name]) for name in names]


def unique_violated(error: IntegrityError) -> str | None:
    """Name the unique constraint or index a write broke, ``None`` if it broke another rule."""
    cause = error.orig
    return cause.diag.constraint_name if isinstance(cause, UniqueViolation) else None


def bounded(column: str, longest: int) -> tuple[CheckConstraint, CheckConstraint]:
    """Bound a text from 1 to ``longest`` characters, and refuse it blank: a code, a label."""
    return (
        CheckConstraint(f"char_length({column}) BETWEEN 1 AND {longest}", name=f"{column}_length"),
        CheckConstraint(f"{column} ~ '\\S'", name=f"{column}_not_blank"),
    )


# The bounds the contract puts on a free text (``maxLength``, US-4470/L2, CTB-05, BRC-08): a
# description and the notes of a risk, a reason, the item of a document of an actual cost. Written
# here once, for the tables that keep them, the migration that bounds their columns, and the
# services that refuse a text beyond them.
DESCRIPTION_LENGTH = 10_000
REASON_LENGTH = 1_000
DOCUMENT_ITEM_LENGTH = 200


def at_most(column: str, longest: int) -> CheckConstraint:
    """Bound a text that may be null or empty to ``longest`` characters: a description, a reason."""
    return CheckConstraint(f"char_length({column}) <= {longest}", name=f"{column}_length")


def counted() -> CheckConstraint:
    """Refuse a negative counter of the writes: a constraint of each table that has one."""
    return CheckConstraint("lock_version >= 0", name="lock_version_not_negative")


class Base(DeclarativeBase):
    """The base of the tables of every module of the core."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class UtcDateTime(TypeDecorator[datetime]):
    """A ``timestamptz`` that is written and read in universal time (WF-DAT-0100).

    A moment without a zone is refused: it would be read as the local time of whoever sends it.
    A moment in another zone is the same moment, written and read back as universal time.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        """Convert to universal time, or refuse a moment that has no zone."""
        del dialect
        if value is None:
            return None
        if value.tzinfo is None:
            message = "a moment without a time zone cannot be stored"
            raise ValueError(message)
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        """Give the moment back in universal time, whatever the zone of the session."""
        del dialect
        return None if value is None else value.astimezone(UTC)


# The reserve of connections of a process, fifteen in all (deploy/compose/README.md, « Les
# processus de l'API »): thirteen for the requests, opened as they are needed and then kept; two
# for what observes the platform (``create_observation_engine``): a slow reading of the state does
# not make a request of availability fail. The calculation of
# ``max_connections`` counts fifteen per process.
# No overflow (#7271): SQLAlchemy closes a connection of the overflow as soon as it is given back,
# so each burst opened it anew, each opening bounded by ``CONNECT_TIMEOUT``. The load measured in
# ``service / paths`` showed bursts of openings on a saturated processor: up to 60 in five seconds,
# from every session of the server — Keycloak, the worker, the ``psql`` of the paths and of the
# measure included, not the pool of the API alone. That the overflow is what made a connection
# refused is a hypothesis the load supports, not observed at the refusal.
POOL_SIZE = 13
POOL_OVERFLOW = 0
OBSERVATION_CONNECTIONS = 2
CONNECTIONS_PER_ENGINE = POOL_SIZE + POOL_OVERFLOW + OBSERVATION_CONNECTIONS
# How long what observes the platform waits for a connection to open or to be lent, in whole
# seconds: a pool of the requests saturated must not make the database look down.
OBSERVATION_SECONDS = 3
# The seconds a connection to the server may take, libpq's shortest: a server that answers no more
# holds its caller, the probe of liveness first, for that long and not for ever.
CONNECT_TIMEOUT = 2
# How long a request waits for a connection of its pool to be lent: no longer than a connection
# takes to open, so that the probe of liveness, which reads the maintenance through that pool, says
# so within what the healthcheck waits when the pool is spent (#4189). The bound is the one of the
# engine ``create_database_engine`` makes — the worker's, the restoration's, the bootstrap's, the
# witness's, the migrations' —, a choice kept on purpose: a burst that holds the reserve longer
# than this is a database refused naming ``database`` (``is_unreachable``), not a request that
# waits thirty seconds behind it.
POOL_TIMEOUT = CONNECT_TIMEOUT


# The SQLSTATE of a server that does not answer: a connection exception (class 08) and the shutdown
# or the start of the server (57P01 to 57P03). A statement the server judged — a lock refused, a
# deadlock (``is_deadlock``), a statement cancelled — has another, and is not the database out of
# reach. 53300 (too
# many connections) is another of them: the server answers and refuses, it is full, not out of
# reach.
UNREACHABLE_STATES = frozenset({"57P01", "57P02", "57P03"})


def is_unreachable(error: BaseException) -> bool:
    """Tell whether an error is the database not answering, rather than a statement it refused.

    A connection that fails to open or is lost — the driver says none of the SQLSTATE of a statement
    refused —, a server that shuts down or starts, a pool whose every connection stays taken past
    ``POOL_TIMEOUT``: each is the component out of reach (WF-EXP-0040, §4.5.4, table 12), and a
    request that meets one is refused naming the database, not answered as an internal error.
    """
    seen: BaseException | None = error
    while seen is not None:
        if isinstance(seen, PoolTimeoutError):
            return True
        if isinstance(seen, DBAPIError):
            driver = seen.orig
            if seen.connection_invalidated:
                return True
            if isinstance(driver, DriverOperationalError):
                state = driver.sqlstate
                return state is None or state.startswith("08") or state in UNREACHABLE_STATES
            return False
        seen = seen.__cause__
    return False


# The SQLSTATE of a statement PostgreSQL aborted to resolve a deadlock: two transactions that each
# waited for a lock the other held, one of which it rolls back.
DEADLOCK_STATE = "40P01"


def is_deadlock(error: BaseException) -> bool:
    """Tell whether an error is the database aborting a write to resolve a deadlock (US-4120).

    The write lost nothing but its transaction, which is rolled back; the same write, sent again,
    meets the other no more. The error is looked for through the causes, as ``is_unreachable`` does,
    so that a refusal a module raised from it still says so — which serves the worker. The API
    handler (``api/problems.py``) is hooked on the raw ``OperationalError`` only: an error raised
    "from" a deadlock stays a 500 there, by design; only the database's own deadlock is the named
    refusal.
    """
    seen: BaseException | None = error
    while seen is not None:
        if isinstance(seen, DBAPIError):
            driver = seen.orig
            return isinstance(driver, DriverOperationalError) and driver.sqlstate == DEADLOCK_STATE
        seen = seen.__cause__
    return False


def utc_now() -> datetime:
    """Read the clock, in universal time."""
    return datetime.now(UTC)


# How long a report that holds the locks of a write waits for each of them — the update of a
# differential (``foreseen_rebase``), the figures an occurrence writes (``estimate.merged``) —:
# beyond, it is refused (503) rather than queued behind a write of the project. One value for both,
# which their tests shorten where each module reads it.
REPORT_WAIT = timedelta(seconds=5)


def bound_lock_waits(session: Session, waited: timedelta) -> None:
    """Bound how long each statement of the transaction of a session waits for a lock.

    Beyond, PostgreSQL refuses the statement (``LockNotAvailable``), and the transaction is rolled
    back; the API answers it 503, the database not letting the operation through in time.
    """
    milliseconds = max(1, round(waited.total_seconds() * 1000))
    session.execute(select(func.set_config("lock_timeout", f"{milliseconds}ms", true())))


# What the statistics of PostgreSQL say of the rows of a table, its partitions summed, without
# reading one (US-4420): the leaves of its tree, or the table itself when it has no partition
# (``pg_partition_tree`` gives no row for it). A leaf never analysed nor vacuumed has ``reltuples``
# at -1; it is counted by the live rows the cumulative statistics keep of it — inserted less
# deleted —, which no reading of the table updates either.
ESTIMATED_ROWS = text(
    "WITH relation AS (SELECT CAST(:relation AS regclass) AS oid) "
    "SELECT coalesce(sum(CASE WHEN class.reltuples >= 0 THEN class.reltuples "
    "ELSE pg_stat_get_live_tuples(class.oid) END), 0) "
    "FROM pg_catalog.pg_class AS class "
    "WHERE class.relkind = 'r' AND class.oid IN ("
    "SELECT tree.relid FROM relation, pg_partition_tree(relation.oid) AS tree WHERE tree.isleaf "
    "UNION SELECT relation.oid FROM relation)"
)


def estimated_rows(session: Session, table: str) -> int:
    """Give the rows of a table, its partitions summed, as the statistics of PostgreSQL say them.

    An approximation, as fresh as the latest analysis of each partition, never a ``count(*)`` that
    would read them all (EP-42, "Décisions"). The module that owns the table names it.

    A partition never analysed is counted by ``pg_stat_get_live_tuples``, which rests on the
    cumulative statistics: PostgreSQL resets them after a crash, so that the volume is then
    approximate, under-estimated until the next analysis or the next writes.
    """
    estimated = session.scalar(ESTIMATED_ROWS, {"relation": table})
    return max(round(float(estimated or 0)), 0)


# The settings that hold a question of existence to one index of each partition it asks (US-5520): a
# statement that names no project puts its equality to every partition, and the planner estimates
# the rows of a value it does not know — one of a join, of ``unnest``, of a generic plan — by the
# average over the values the analysis sampled. Believing them many, it reads the partition in
# sequence, sure to meet one at once; where there is none, it reads it whole. For a statement the
# index always answers better alone (sql.md, « Une égalité paramétrée sur toutes les partitions »).
BY_THE_INDEX: Mapping[str, str] = {
    "jit": "off",
    "enable_seqscan": "off",
    "enable_bitmapscan": "off",
}


# The settings that hold the checks of the foreign keys of a copy to the key of the rows they look
# for (US-5660, #7517). PostgreSQL plans the check of a reference with its values: the structure a
# copy writes is one its statistics do not know, and once their most common values cover the whole
# column, it believes the structure empty and looks for each node by the index of the structure
# rather than by its key, reading again at each row all those already copied. The plan that ignores
# the values counts a structure of average size, and takes the key. The statement itself is planned
# so too: it must not lean on the length of its arrays, which the plan no longer knows.
KEYS_WITHOUT_VALUES: Mapping[str, str] = {"plan_cache_mode": "force_generic_plan"}


@contextmanager
def planned_with(session: Session, settings: Mapping[str, str]) -> Generator[None]:
    """Plan the statements of the block under settings of the planner of PostgreSQL, then restore.

    What a statement that reads every partition of a table — one by project — asks when the plan
    the estimates give is not the one it needs (#7339): its plan of thousands of nodes passes the
    thresholds of the compilation (``jit``, which the sessions of the service already turn off,
    ``SESSION_OPTIONS``), or the estimate of a partition, an average over the
    values of a column, makes it read the whole partition where its index answers at once
    (``enable_seqscan``). Each setting is local to the transaction, read before the block and
    given back after it; a block that raises leaves the transaction to its rollback, which undoes
    them. The block holds the one statement they are for: every other planned within it would be
    under them too, and a connection keeps the plan of a statement it prepared, so that the same
    text sent outside the block would share its plan (US-5520). What the session holds unwritten
    goes out with the reading of the settings, before any is changed, not under them.
    """
    before = {name: session.scalar(select(func.current_setting(name))) for name in settings}
    for name, value in settings.items():
        session.execute(select(func.set_config(name, value, true())))
    yield
    for name, value in before.items():
        session.execute(select(func.set_config(name, value, true())))


def engine_url(address: str) -> URL:
    """Give the SQLAlchemy URL for a database address: ``postgresql://`` means psycopg 3."""
    url = make_url(address)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    return url


def connect_timeout_of(url: URL) -> int:
    """Give the seconds a connection may take: the address's ``connect_timeout``, else the default.

    An operator who writes ``?connect_timeout=10`` in the address (TLS, a remote server) is
    obeyed, not overridden by ``CONNECT_TIMEOUT`` (#4190).
    """
    given = url.query.get("connect_timeout")
    if given is None:
        return CONNECT_TIMEOUT
    last = given if isinstance(given, str) else given[-1]
    # libpq reads zero as « without a bound » and ignores a negative or a non-number: none of them
    # may leave the connection unbounded, so each falls back to the default.
    try:
        seconds = int(last)
    except ValueError:
        return CONNECT_TIMEOUT
    return seconds if seconds > 0 else CONNECT_TIMEOUT


# No session of the service compiles a statement (``jit``, US-5860). PostgreSQL compiles, at each
# call, one whose cost it estimates high; over the partitions of the projects it overestimates by
# orders of magnitude, and compiles for a tenth of a second what runs in ten milliseconds
# (``docs/measures/diagnostics/after.md``).
NO_COMPILATION = "-c jit=off"
# What every session of the service starts with, whichever engine opens it, as libpq's ``options``
# say it: it keeps time in universal time, and compiles no statement. The backup and the
# restoration, which reach the database without an engine, take ``NO_COMPILATION`` alone.
SESSION_OPTIONS = f"-c timezone=UTC {NO_COMPILATION}"


@dataclass(frozen=True, slots=True)
class SessionBounds:
    """How long a session of the API's requests lets a statement wait, run, or sit idle (US-5080).

    ``lock`` bounds each wait for a lock (``lock_timeout``), ``statement`` each statement
    (``statement_timeout``), ``idle_in_transaction`` the time a transaction begun may wait for its
    next statement (``idle_in_transaction_session_timeout``): beyond, PostgreSQL refuses the
    statement, or closes the session, and the transaction writes nothing. A row held by a long task
    of the worker then makes a request give its connection back, rather than hold it — and the
    reserve of the process with it — for as long as the task. A bound of zero sets none: the
    server's own setting stands. A transaction may still set its own for itself
    (``bound_lock_waits``), which holds until it ends.
    """

    lock: timedelta
    statement: timedelta
    idle_in_transaction: timedelta

    def options(self) -> str:
        """Give the settings of the bounds as libpq's ``options`` say them, in milliseconds."""
        settings = {
            "lock_timeout": self.lock,
            "statement_timeout": self.statement,
            "idle_in_transaction_session_timeout": self.idle_in_transaction,
        }
        return " ".join(
            f"-c {name}={round(bound.total_seconds() * 1000)}"
            for name, bound in settings.items()
            if bound > timedelta(0)
        )


def create_database_engine(address: str, bounds: SessionBounds | None = None) -> Engine:
    """Open the engine on the database, whose sessions start with ``SESSION_OPTIONS``.

    Its reserve opens up to ``POOL_SIZE`` connections as they are needed, and keeps them: none
    beyond (``POOL_OVERFLOW``), which would be closed once given back (#7271). With the two of the
    observation, ``CONNECTIONS_PER_ENGINE`` at most, which ``max_connections`` of the server carries
    for each process of the platform (US-2230).

    ``bounds`` are given to the engine of the requests of the API alone (US-5080): those of the
    worker, of the restoration, of the migrations and of the commands wait as long as their work
    asks, and what observes the platform opens an engine of its own
    (``create_observation_engine``), which does not inherit them.
    """
    url = engine_url(address)
    options = SESSION_OPTIONS
    if bounds is not None and bounds.options():
        options = f"{options} {bounds.options()}"
    return create_engine(
        url,
        connect_args={"options": options, "connect_timeout": connect_timeout_of(url)},
        pool_pre_ping=True,
        pool_size=POOL_SIZE,
        max_overflow=POOL_OVERFLOW,
        pool_timeout=POOL_TIMEOUT,
    )


def create_observation_engine(url: URL) -> Engine:
    """Open an engine of two connections, apart from the pool of the requests, on the same database.

    What observes the platform — the probe of the database, the reading of its state at a
    collection — must answer when every connection of the requests is taken: it waits
    ``OBSERVATION_SECONDS`` at most, for a connection to open or to be lent, then fails. Its
    connection is the ``OBSERVATION_CONNECTIONS`` of ``CONNECTIONS_PER_ENGINE``.
    """
    return create_engine(
        url,
        connect_args={"options": SESSION_OPTIONS, "connect_timeout": OBSERVATION_SECONDS},
        pool_pre_ping=True,
        pool_size=OBSERVATION_CONNECTIONS,
        max_overflow=0,
        pool_timeout=OBSERVATION_SECONDS,
    )


@dataclass
class _Waiting:
    """An action left for the end of a root transaction, and what has happened to it since."""

    root: SessionTransaction
    within: list[SessionTransaction]
    action: Callable[[], None]
    context: dict[str, Any]
    undone: bool = False
    committed: bool = False


_WAITING = "once_committed"
logger = get_logger(__name__)


def _named(action: Callable[[], None]) -> str:
    """Name an action for the log: its qualified name, its type for a callable that has none."""
    return getattr(action, "__qualname__", type(action).__qualname__)


def _follow(session: Session) -> list[_Waiting]:
    """Give the actions waiting on a session, and listen to it, once, on the first."""
    waiting: list[_Waiting] | None = session.info.get(_WAITING)
    if waiting is not None:
        return waiting
    waiting = session.info[_WAITING] = []

    def undo(_session: Session, rolled_back: SessionTransaction) -> None:
        for each in waiting:
            each.undone = each.undone or rolled_back in each.within

    def note(committing: Session) -> None:
        if committing.get_nested_transaction() is None:
            for each in waiting:
                each.committed = True

    def run(_session: Session, ended: SessionTransaction) -> None:
        due = [each for each in waiting if each.root is ended]
        if not due:
            return
        waiting[:] = [each for each in waiting if each.root is not ended]
        for each in due:
            if each.committed and not each.undone:
                with logging_context(**each.context):
                    try:
                        each.action()
                    except Exception:
                        logger.exception(
                            "database.action_once_committed_failed", action=_named(each.action)
                        )

    event.listen(session, "after_soft_rollback", undo)
    event.listen(session, "after_commit", note)
    event.listen(session, "after_transaction_end", run)
    return waiting


def once_committed(session: Session, action: Callable[[], None]) -> None:
    """Run an action once the root transaction of a session is committed, under the logs' context.

    Never at the release of a savepoint — where SQLAlchemy fires ``after_commit`` too, and the
    worker runs each handler in one (#6121) —, nor if the transaction it is registered in is
    rolled back: neither the savepoint active then, nor any it is within, nor the root. A savepoint
    rolled back under a root then committed — the worker's run of a task that fails — drops the
    action. It runs once the root has ended, its connection given back to the pool: what it asks of
    another component holds no connection of the database (#977). It runs once: the root ends once.
    The one way the platform, the core and the worker wait for a commit.

    A session keeps three listeners, however many actions it is given, and an action it waited
    for, run or dropped, is not kept: SQLAlchemy cannot take a listener off while it dispatches
    the event that ends the root, so one set serves them all (a planning, a script, live on).

    Each action runs under its own ``try``: one that raises is logged, with its name, and the
    following ones of the same root run; the ``commit`` that ended the root is already done and
    does not fail for it. An action laid while another runs finds no transaction begun if the
    one running has not used the session (``RuntimeError``, which that one's ``try`` logs), and a
    new root if it has, since the session begins one at its first use: laid there, it runs at the
    end of that root, not of the first. Under ``with session.begin()`` the session refuses any
    use until the block is left (``InvalidRequestError``, logged the same).

    The waiting lists live in ``session.info``, one per session. A ``sessionmaker`` given
    ``info=`` would share that dict between the sessions it makes, and so the lists: the actions
    of one would run, or be dropped, at the end of another's root. None does today.

    A session with no transaction begun has no end to wait for: the action would never run, so it
    is refused (``RuntimeError``) rather than dropped in silence.
    """
    registered = session.get_nested_transaction() or session.get_transaction()
    within: list[SessionTransaction] = []
    while registered is not None:
        within.append(registered)
        registered = registered.parent
    if not within:
        message = "once_committed is registered in a session with no transaction begun"
        raise RuntimeError(message)
    _follow(session).append(_Waiting(within[-1], within, action, get_contextvars()))


@contextmanager
def frozen_reading(session: Session) -> Generator[Session]:
    """Read beside ``session`` in a transaction of its own, frozen at its first read, read only.

    ``REPEATABLE READ``: every read sees the database as it stood at the first, whatever commits
    meanwhile — a link created between the reading of a tree and that of its links is not seen
    (#2679). A transaction already begun cannot change its isolation, and the worker's, which ends
    the task, writes a row the attempt committed after its first read, which a frozen one would
    refuse: the reading takes a connection of its own, rolled back at the end of the block. It
    sees nothing ``session`` has not committed.
    """
    bind = session.get_bind()
    engine = bind if isinstance(bind, Engine) else bind.engine
    frozen = engine.connect().execution_options(
        isolation_level="REPEATABLE READ", postgresql_readonly=True
    )
    with frozen, Session(frozen) as reading:
        yield reading


class Database:
    """The engine of a process and the sessions it hands out."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._sessions = sessionmaker(engine, expire_on_commit=False)

    @contextmanager
    def transaction(self) -> Generator[Session]:
        """Run a block in one transaction: commit at its end, roll back if it raises."""
        with self._sessions() as session, session.begin():
            yield session

    def dispose(self) -> None:
        """Close the connections."""
        self.engine.dispose()
