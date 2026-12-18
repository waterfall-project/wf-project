# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The sessions of the requests of the API: a wait for a lock, a statement, an idleness, bounded.

A row held by a long task of the worker makes a request give its connection back, rather than hold
it as long as the task (US-5080, BSO-06, #4477): the engine of the requests sets the three bounds
on each of its sessions, the installation sets their values, and a request the database interrupts
for one of them is refused naming the database (503), having written nothing. The engines of the
worker, of the restoration, of the migrations, of the commands and of the observation set none.
"""

import ast
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from support import nowhere

import waterfall
from waterfall.api import main as api_main
from waterfall.api.app import create_app
from waterfall.api.authentication import Services, Transaction
from waterfall.core.access_roles.interface import Act
from waterfall.core.resource_settings.interface import NodeWrite, create_node
from waterfall.core.resource_settings.tables import OrgNode
from waterfall.platform.database import (
    Database,
    SessionBounds,
    create_database_engine,
    create_observation_engine,
)
from waterfall.platform.keycloak import Keycloak
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.settings import load_api_settings

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fastapi import FastAPI
    from sqlalchemy import Engine

    from waterfall.platform.settings import ServiceSettings

NOON = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
# The bounds a test of the refusal sets, not to wait ten, thirty or sixty seconds.
SHORT = SessionBounds(
    lock=timedelta(milliseconds=300),
    statement=timedelta(milliseconds=300),
    idle_in_transaction=timedelta(milliseconds=300),
)
# The advisory lock a test holds, that a request then waits for.
HELD_LOCK = 5_080_001
NAMES = ("lock_timeout", "statement_timeout", "idle_in_transaction_session_timeout")


def settings_of(engine: Engine) -> tuple[str, ...]:
    """Read the three bounds a session of the engine has, as PostgreSQL says them."""
    with engine.connect() as connection:
        return tuple(str(connection.scalar(text(f"SHOW {name}"))) for name in NAMES)


@pytest.mark.story("US-5080")
def test_the_bounds_are_given_in_milliseconds_and_a_bound_of_zero_sets_none() -> None:
    bounds = SessionBounds(
        lock=timedelta(seconds=10), statement=timedelta(0), idle_in_transaction=timedelta(minutes=1)
    )
    assert bounds.options() == "-c lock_timeout=10000 -c idle_in_transaction_session_timeout=60000"
    nothing = SessionBounds(timedelta(0), timedelta(0), timedelta(0))
    assert nothing.options() == ""


@pytest.mark.story("US-5080")
@pytest.mark.usefixtures("platform_environment", "logs")
def test_the_sessions_of_the_requests_are_bounded_by_default_at_ten_thirty_and_sixty_seconds(
    monkeypatch: pytest.MonkeyPatch, service_environment: dict[str, str]
) -> None:
    # « les sessions des requêtes de l'API […] portent un délai de verrou, un délai de requête et un
    # délai d'inactivité en transaction, aux valeurs par défaut que la conception fixe » : the
    # engine of the requests the process opens, and not that of its observation, which reads the
    # state of the platform on connections of its own.
    for name, value in service_environment.items():
        monkeypatch.setenv(name, value)
    services, opened = api_main.open_services(load_api_settings())
    with opened:
        engine = services.database.engine
        assert settings_of(engine) == ("10s", "30s", "1min")
        observation = create_observation_engine(engine.url)
        try:
            assert settings_of(observation) == ("0", "0", "0")
        finally:
            observation.dispose()


@pytest.mark.story("US-5080")
@pytest.mark.usefixtures("platform_environment", "logs")
def test_the_installation_sets_each_bound_and_zero_sets_none(
    monkeypatch: pytest.MonkeyPatch, service_environment: dict[str, str]
) -> None:
    # « réglables par l'installation » : WATERFALL_DATABASE_LOCK_TIMEOUT,
    # WATERFALL_DATABASE_STATEMENT_TIMEOUT, WATERFALL_DATABASE_IDLE_TRANSACTION_TIMEOUT, in seconds.
    for name, value in service_environment.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("WATERFALL_DATABASE_LOCK_TIMEOUT", "3")
    monkeypatch.setenv("WATERFALL_DATABASE_STATEMENT_TIMEOUT", "0")
    monkeypatch.setenv("WATERFALL_DATABASE_IDLE_TRANSACTION_TIMEOUT", "120")
    services, opened = api_main.open_services(load_api_settings())
    with opened:
        assert settings_of(services.database.engine) == ("3s", "0", "2min")


@pytest.mark.story("US-5080")
@pytest.mark.usefixtures("platform_environment")
@pytest.mark.parametrize(
    "variable",
    [
        "DATABASE_LOCK_TIMEOUT",
        "DATABASE_STATEMENT_TIMEOUT",
        "DATABASE_IDLE_TRANSACTION_TIMEOUT",
    ],
)
def test_a_bound_that_is_no_whole_number_of_seconds_stops_the_start(
    variable: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(f"WATERFALL_{variable}", "-1")

    def serve(*_: Any, **__: Any) -> None:
        pytest.fail("the service started")

    monkeypatch.setattr(api_main.uvicorn, "run", serve)
    assert api_main.main([]) == 2
    assert f"WATERFALL_{variable}" in capsys.readouterr().err


@pytest.mark.story("US-5080")
def test_only_the_engine_of_the_requests_of_the_api_is_given_bounds() -> None:
    # « ni celles du worker, ni celles de la restauration » : of every engine the code opens on the
    # database — the worker's, the restoration's and its test's, the migrations', the bootstrap's,
    # the witness's, the check of the components' —, the API's alone is given bounds; the
    # observation opens its own by ``create_observation_engine``, which takes none.
    source = Path(waterfall.__file__).parent
    bounded: set[str] = set()
    for module in sorted(source.rglob("*.py")):
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            called = node.func
            name = called.id if isinstance(called, ast.Name) else getattr(called, "attr", None)
            if name == "create_database_engine" and len(node.args) + len(node.keywords) > 1:
                bounded.add(module.relative_to(source).as_posix())
    assert bounded == {"api/main.py"}


@pytest.fixture
def bounded_app(platform_settings: ServiceSettings, service_database_url: str) -> Iterator[FastAPI]:
    """Give the application on an engine of the requests bounded short, with routes that wait.

    Each route creates a node of the organisation, then waits: for a lock the test holds, in a
    statement that lasts, or idle in its transaction before it ends.
    """
    database = Database(create_database_engine(service_database_url, SHORT))
    keycloak = Keycloak(platform_settings)
    services = Services(database, keycloak, KeycloakAdmin(keycloak, platform_settings), *nowhere())
    app = create_app(services)

    def created(session: Transaction) -> None:
        create_node(session, NodeWrite("DIR", "Direction", None), Act(None, NOON))

    @app.post("/bounded/lock")
    def wait_for_a_lock(session: Transaction) -> None:
        created(session)
        session.execute(select(func.pg_advisory_xact_lock(HELD_LOCK)))

    @app.post("/bounded/statement")
    def last(session: Transaction) -> None:
        created(session)
        session.execute(select(func.pg_sleep(3)))

    @app.post("/bounded/idle")
    def sit_idle(session: Transaction) -> None:
        created(session)
        time.sleep(1.5)

    yield app
    keycloak.close()
    database.dispose()


def nodes(database: Database) -> int:
    """Count the nodes of the organisation the database holds."""
    with database.transaction() as session:
        return cast("int", session.scalar(select(func.count()).select_from(OrgNode)))


@pytest.mark.story("US-5080")
@pytest.mark.parametrize("waited", ["lock", "statement", "idle"])
def test_a_request_the_database_interrupts_for_a_bound_is_a_503_naming_it_and_writes_nothing(
    bounded_app: FastAPI, database: Database, waited: str
) -> None:
    # « une requête que la base interrompt pour l'un de ces délais reçoit 503
    # `COMPONENT_UNAVAILABLE`, `params.component` à `database`, et rien n'est écrit » : a lock not
    # obtained (55P03), a statement cancelled (57014), and a session the server closed for its
    # idleness, a connection lost (``is_unreachable``).
    client = TestClient(bounded_app, raise_server_exceptions=False)
    held, released = threading.Event(), threading.Event()
    holding = threading.Thread(target=hold_the_lock, args=(database, held, released))
    if waited == "lock":
        holding.start()
        assert held.wait(10)
    try:
        started = time.perf_counter()
        answer = client.post(f"/bounded/{waited}")
        lasted = time.perf_counter() - started
    finally:
        released.set()
        if holding.is_alive():
            holding.join()
    assert (answer.status_code, answer.json()["code"], answer.json()["params"]) == (
        503,
        "COMPONENT_UNAVAILABLE",
        {"component": "database"},
    )
    assert lasted < 3
    assert nodes(database) == 0


def hold_the_lock(database: Database, held: threading.Event, released: threading.Event) -> None:
    """Hold the lock the route waits for, saying so by ``held``, until ``released``, or 10 s."""
    with database.transaction() as session:
        session.execute(select(func.pg_advisory_xact_lock(HELD_LOCK)))
        held.set()
        released.wait(10)
