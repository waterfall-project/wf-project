# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The engine of the requests: how long it waits, and what it tells a database out of reach from.

A request whose connection fails, or whose pool is spent, is refused naming the database (§4.5.4,
table 12, US-2860); a statement the server judged — a lock refused, a deadlock — is not the database
out of reach, and stays what it was.
"""

import dataclasses
import re
import time
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, cast

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import errors
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

import waterfall
from waterfall.api.app import create_app
from waterfall.platform import database as database_module
from waterfall.platform.database import (
    CONNECT_TIMEOUT,
    OBSERVATION_SECONDS,
    POOL_OVERFLOW,
    POOL_SIZE,
    POOL_TIMEOUT,
    SessionBounds,
    create_database_engine,
    create_observation_engine,
    engine_url,
    is_unreachable,
)
from waterfall.platform.maintenance import Maintenance
from waterfall.worker.backup import DATABASES, connect, connection

if TYPE_CHECKING:
    from typing import Any

    from sqlalchemy.pool import QueuePool

    from waterfall.api.authentication import Services
    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

ADDRESS = "postgresql://nobody:nothing@127.0.0.1:9/nowhere"


@pytest.mark.story("US-2860")
@pytest.mark.parametrize(
    ("query", "waited"),
    [
        ("", CONNECT_TIMEOUT),
        ("?connect_timeout=10", 10),
        ("?connect_timeout=1&x=2", 1),
        ("?connect_timeout=1_0", 10),
        ("?connect_timeout=%2B5", 5),
        ("?connect_timeout=0", CONNECT_TIMEOUT),
        ("?connect_timeout=-3", CONNECT_TIMEOUT),
        ("?connect_timeout=soon", CONNECT_TIMEOUT),
    ],
    ids=[
        "by default",
        "the address says ten",
        "the address says one",
        "an underscore Python reads and libpq does not",
        "a sign Python reads",
        "zero is unbounded for libpq",
        "negative",
        "not a number",
    ],
)
def test_the_connect_timeout_the_address_declares_is_the_one_kept(
    monkeypatch: pytest.MonkeyPatch, query: str, waited: int
) -> None:
    # #4190: the two seconds of the engine are a default, not an override of the operator's.
    given: dict[str, Any] = {}

    def keep(_url: object, **options: Any) -> None:
        given.update(options)

    monkeypatch.setattr(database_module, "create_engine", keep)
    create_database_engine(ADDRESS + query)
    assert given["connect_args"]["connect_timeout"] == waited


@pytest.mark.story("US-2860")
def test_a_request_waits_for_a_connection_of_its_pool_no_longer_than_one_takes_to_open() -> None:
    # #4189: the default of the pool, thirty seconds, is far above what the healthcheck waits.
    engine = create_database_engine(ADDRESS)
    try:
        assert cast("QueuePool", engine.pool).timeout() == POOL_TIMEOUT
    finally:
        engine.dispose()
    assert POOL_TIMEOUT <= CONNECT_TIMEOUT <= OBSERVATION_SECONDS


@pytest.mark.story("US-2860")
def test_the_probe_of_liveness_answers_within_the_pool_timeout_when_every_connection_is_taken(
    services: Services, database: Database, queue: TaskQueue
) -> None:
    # #4189: with the whole reserve lent out, the read of the maintenance gives up at POOL_TIMEOUT
    # and the probe says there is none, within what the healthcheck of Compose waits (two seconds).
    held = [database.engine.connect() for _ in range(POOL_SIZE + POOL_OVERFLOW)]
    served = dataclasses.replace(services, maintenance=Maintenance.of(database, queue))
    try:
        began = time.monotonic()
        answer = TestClient(create_app(served)).get("/api/v1/health")
        elapsed = time.monotonic() - began
    finally:
        for each in held:
            each.close()
    assert (answer.status_code, answer.json()) == (200, {"status": "ok"})
    assert elapsed < POOL_TIMEOUT + 1


@pytest.mark.story("US-2860")
def test_a_pool_spent_for_longer_than_its_timeout_is_the_database_out_of_reach(
    database: Database,
) -> None:
    # #4189 (a choice, kept): the bound is the same for every engine made by
    # ``create_database_engine``; a burst that holds the whole reserve past it is a refusal naming
    # the database, within the bound.
    held = [database.engine.connect() for _ in range(POOL_SIZE + POOL_OVERFLOW)]
    try:
        began = time.monotonic()
        with pytest.raises(PoolTimeoutError) as spent:
            database.engine.connect()
        elapsed = time.monotonic() - began
    finally:
        for each in held:
            each.close()
    assert is_unreachable(spent.value)
    assert elapsed < POOL_TIMEOUT + 1


@pytest.mark.story("US-5360")
def test_a_second_burst_of_requests_opens_no_connection_the_first_one_opened(
    database: Database,
) -> None:
    # #7271: thirteen connections held together then given back are all kept, so that the next burst
    # opens none; with an overflow, those of the overflow would be closed and opened again, each
    # within CONNECT_TIMEOUT.
    opened: list[object] = []

    def burst() -> None:
        held = [database.engine.connect() for _ in range(POOL_SIZE + POOL_OVERFLOW)]
        for each in held:
            each.close()

    assert POOL_SIZE + POOL_OVERFLOW == 13

    def record(connection: object, _record: object) -> None:
        opened.append(connection)

    burst()
    event.listen(database.engine, "connect", record)
    burst()
    assert opened == []


BOUNDS = SessionBounds(*(timedelta(seconds=30) for _ in range(3)))


@pytest.mark.story("US-5860")
def test_a_session_of_the_service_compiles_no_statement_and_keeps_universal_time(
    service_database_url: str,
) -> None:
    # « toute session que le service ouvre sur sa base a `jit` à `off` […], à côté du fuseau
    # horaire »: that of the worker, of the migrations and of the commands, that of the requests,
    # bounded, and that of the observation.
    engines = (
        create_database_engine(service_database_url),
        create_database_engine(service_database_url, BOUNDS),
        create_observation_engine(engine_url(service_database_url)),
    )
    held: list[tuple[object, ...]] = []
    for engine in engines:
        with engine.connect() as connection:
            held.append(
                tuple(connection.scalar(text(f"SHOW {name}")) for name in ("jit", "timezone"))
            )
        engine.dispose()
    assert held == [("off", "UTC")] * 3


@pytest.mark.story("US-5860")
def test_every_engine_of_the_service_is_opened_in_one_place() -> None:
    # « API, worker, migrations, commandes » : none opens a session without these settings but
    # through the engines, and the backup and the restoration, which connect by the driver and
    # turn the compilation off themselves (the test below).
    source = Path(waterfall.__file__).parent
    opening = re.compile(
        r"\b(?:create_engine|create_async_engine|engine_from_config|async_engine_from_config"
        r"|(?:psycopg\.(?:Async)?(?:Connection\.)?|(?:Async)?Connection\.)connect)\("
    )
    found = {
        each.relative_to(source).as_posix()
        for each in source.rglob("*.py")
        if opening.search(each.read_text(encoding="utf-8"))
    }
    assert found == {"platform/database.py", "worker/backup.py"}


@pytest.mark.story("US-5860")
def test_a_session_of_the_backup_and_the_restoration_on_the_service_compiles_no_statement(
    service_database_url: str, tmp_path: Path
) -> None:
    # « toute session que le service ouvre sur sa base a `jit` à `off` » : those opened without an
    # engine, by the driver and by pg_dump and pg_restore, which the environment tells. Keycloak's
    # database, which the same functions reach, keeps its own setting.
    with connect(service_database_url) as session:
        assert session.execute("SHOW jit").fetchone() == ("off",)
    with connect(service_database_url, database=DATABASES[1]) as session:
        assert session.execute("SHOW jit").fetchone() == ("on",)

    service = tmp_path / "waterfall.service"
    address = f"{service_database_url}?options=-cjit%3Don"
    assert connection(address, service)["PGOPTIONS"] == "-c jit=off"
    assert "options=" not in service.read_text(encoding="utf-8")
    assert "PGOPTIONS" not in connection(address, service, DATABASES[1])
    assert "options=-cjit=on" in service.read_text(encoding="utf-8")


def driver_failure(driver: psycopg.Error) -> OperationalError:
    """Give what SQLAlchemy raises when the driver fails with ``driver``."""
    return OperationalError("SELECT 1", {}, driver)


@pytest.mark.story("US-2860")
@pytest.mark.parametrize(
    ("error", "unreachable"),
    [
        (driver_failure(psycopg.OperationalError("connection failed")), True),
        (driver_failure(errors.AdminShutdown("terminating")), True),
        (driver_failure(errors.CannotConnectNow("starting")), True),
        (driver_failure(errors.ConnectionFailure("lost")), True),
        (PoolTimeoutError("the pool is spent"), True),
        # Class 53, insufficient resources: the server answers and refuses to take one more
        # connection. It is not out of reach — it is full — and a retry of the request may pass, so
        # it stays an internal error rather than naming the database as down.
        (driver_failure(errors.TooManyConnections("too many connections")), False),
        (driver_failure(errors.LockNotAvailable("lock")), False),
        (driver_failure(errors.DeadlockDetected("deadlock")), False),
        (driver_failure(errors.QueryCanceled("cancelled")), False),
        (DBAPIError("SELECT 1", {}, errors.UniqueViolation("duplicate")), False),
        (ValueError("a defect"), False),
    ],
    ids=[
        "connection failed",
        "shutdown",
        "starting",
        "connection lost",
        "pool spent",
        "too many connections",
        "lock refused",
        "deadlock",
        "cancelled",
        "constraint",
        "defect",
    ],
)
def test_a_database_out_of_reach_is_told_from_a_statement_the_server_judged(
    error: BaseException, unreachable: bool
) -> None:
    assert is_unreachable(error) is unreachable


@pytest.mark.story("US-2860")
def test_the_cause_of_a_failure_is_looked_at_too() -> None:
    cause = driver_failure(psycopg.OperationalError("connection failed"))
    wrapped = RuntimeError("the route failed")
    wrapped.__cause__ = cause
    assert is_unreachable(wrapped)
