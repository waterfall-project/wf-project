# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Entry point of the API service, and the factory of its application, once per process.

uvicorn serves the application on ``WATERFALL_API_PROCESSES`` processes (US-2230), one by default:
each builds its own by ``application``, which opens its services — the database, Keycloak, Redis,
the storage — and closes them when the process stops. What a process keeps in memory between two
requests is the same in every process, or lives in PostgreSQL or Redis (WF-ARC-0080):

- the keys of the realm (``platform.keycloak``), a copy of Keycloak's that each process reads
  again on a key it does not hold and once they are as old as an access token;
- the token of the service account (``platform.keycloak_admin``), each process's own, which the
  realm gives to any of them;
- the time zone of the installation (``platform.installation``), fixed by the bootstrap;
- the registries of the modules (``platform.registry``), filled at the import of their interface;
- what the image holds, read once: the font of the images of a tree, the names of the time zones;
- the maintenance of a restoration lives in PostgreSQL, read at each request, and again by the
  first write of each transaction, under the lock of the drain (``platform.maintenance``);
- the indicators of the day are cached in Redis, not in the process (``platform.cache``);
- the counters of the metrics, in a folder the processes share when there are several, which the
  exposition of any of them merges (``platform.metrics``, WF-OBS-0010).
"""

import sys
from contextlib import ExitStack, asynccontextmanager, nullcontext
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, cast

import uvicorn

from waterfall import __version__
from waterfall.api.app import PREFIX, create_app
from waterfall.api.authentication import Services
from waterfall.api.drain import IDLE_SECONDS, DrainMiddleware
from waterfall.api.status import StatusSources
from waterfall.platform.cache import IndicatorsCache
from waterfall.platform.components import database_accepted
from waterfall.platform.database import Database, SessionBounds, create_database_engine
from waterfall.platform.installation import TIME_ZONE, stored_in
from waterfall.platform.keycloak import Keycloak
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import configure_logging, get_logger
from waterfall.platform.maintenance import Maintenance, guard_writes
from waterfall.platform.metrics import Capacities, shared_between_processes
from waterfall.platform.prometheus import Prometheus
from waterfall.platform.queue import DEPOSIT_TIMEOUT, TaskQueue
from waterfall.platform.settings import SettingsError, load_api_settings
from waterfall.platform.storage import Bucket

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Sequence

    from fastapi import FastAPI

    from waterfall.api.system import Observed
    from waterfall.platform.settings import ApiSettings

NAME = "waterfall-api"
# Where uvicorn finds the factory, in each of its processes.
FACTORY = "waterfall.api.main:application"

logger = get_logger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    """Start the API service, or say why it cannot start (WF-SEC-0010).

    The service takes no argument but ``--version``: any other one is refused with status 2, but
    ``install``, which ``waterfall.bootstrap`` takes before it (US-0420), and ``load-witness`` and
    ``load-reference``, which ``waterfall.witness`` takes before them both (EP-05, US-2950), and
    ``load-demo``, which ``waterfall.demo`` takes before all three. The
    settings are read here before any process starts, so that a missing one stops the service with
    status 2, naming it.
    """
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments == ["--version"]:
        sys.stdout.write(f"{NAME} {__version__}\n")
        return 0
    if arguments:
        sys.stderr.write(
            f"usage: {NAME} [--version | install | load-witness"
            " | load-reference [--projects N]]\n"
            f"{NAME}: unexpected argument: {arguments[0]}\n"
        )
        return 2
    try:
        settings = load_api_settings()
    except SettingsError as error:
        sys.stderr.write(f"{NAME}: {error}\n")
        return 2
    configure_logging(settings.log_level, secrets=settings.secret_values())
    if not _database_fits(settings.database_url.get_secret_value()):
        return 1
    logger.info(
        "service.starting",
        version=__version__,
        host=settings.host,
        port=settings.port,
        processes=settings.api_processes,
    )
    # Several processes share their counters in a folder of their own (WF-OBS-0010); one keeps them.
    shared = shared_between_processes() if settings.api_processes > 1 else nullcontext()
    with shared:
        uvicorn.run(
            FACTORY,
            factory=True,
            workers=settings.api_processes,
            host=settings.host,
            port=settings.port,
            log_config=None,
            access_log=False,
            # A connection idle closed before the end of the drain's wait (waterfall.api.drain).
            timeout_keep_alive=IDLE_SECONDS,
            # In TLS alone when the settings give its certificate (US-2840, TFX-02).
            ssl_certfile=settings.tls_certificate,
            ssl_keyfile=settings.tls_key,
        )
    return 0


def _database_fits(address: str) -> bool:
    """Tell whether the PostgreSQL of the service is the one Waterfall requires (WF-CMP-0020-A)."""
    database = Database(create_database_engine(address))
    try:
        return database_accepted(database, NAME)
    finally:
        database.dispose()


def application() -> FastAPI:
    """Build the application of one process, on services of its own, closed when it stops.

    Called by uvicorn in each of its processes: a process started apart reads its settings and
    sets its logs again, as the first did.
    """
    settings = load_api_settings()
    configure_logging(settings.log_level, secrets=settings.secret_values())
    services, opened = open_services(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        logger.info("service.started")
        try:
            with ExitStack() as served:
                served.callback(opened.close)
                if settings.metrics_port is not None:
                    host = settings.metrics_host or settings.host
                    served.callback(serve_metrics(app, host, settings.metrics_port))
                yield
        finally:
            logger.info("service.stopped")

    capacities = Capacities(settings.database_capacity_bytes, settings.storage_capacity_bytes)
    # Where the status screen reads the metrics (TFX-14), in HTTPS on the roots of the platform.
    address = settings.prometheus_address
    prometheus = None if address is None else Prometheus(address, settings.tls_authority)
    sources = StatusSources(settings.operating_parameters(), prometheus)
    apart = settings.metrics_port is not None
    app = create_app(services, lifespan, capacities, sources, metrics_apart=apart)
    if settings.drain_file is not None:
        # Outermost: an answer the other middlewares make closes its connection as well.
        app.add_middleware(DrainMiddleware, flag=Path(settings.drain_file))
    return app


def serve_metrics(app: FastAPI, host: str, port: int) -> Callable[[], None]:
    """Serve ``getMetrics`` of an application over HTTP on a port of its own; give what stops it.

    The API serving in TLS (US-2840), its metrics stay in HTTP, on a port neither the door nor the
    ingress routes (TFX-09), at the path of the operation: the same exposition, and nothing else.
    The port of the API no longer serves them then (``create_app``), so that a rule by port opens
    them to their collection alone (US-5330).
    """
    observed = cast("Observed", app.state.observed)
    return observed.registry.serve_shared(host, port, f"{PREFIX}/metrics")


def session_bounds(settings: ApiSettings) -> SessionBounds:
    """Give the bounds of the sessions of the requests, as the settings say them (US-5080)."""
    return SessionBounds(
        lock=timedelta(seconds=settings.database_lock_timeout),
        statement=timedelta(seconds=settings.database_statement_timeout),
        idle_in_transaction=timedelta(seconds=settings.database_idle_transaction_timeout),
    )


def open_services(settings: ApiSettings) -> tuple[Services, ExitStack]:
    """Open the services of a process, and give what closes them, the last opened first.

    Nothing is reached yet: the database, Keycloak, Redis and the storage are asked when a request
    needs them. The sessions of the requests are bounded (``session_bounds``); those that observe
    the platform open an engine of their own, without them (``create_observation_engine``).
    A service that cannot be opened closes those opened before it. The time zone of the
    installation is read, the first time a request needs it, from this database (US-2200).
    """
    with ExitStack() as opened:
        address = settings.database_url.get_secret_value()
        database = Database(create_database_engine(address, session_bounds(settings)))
        opened.callback(database.dispose)
        # Each write takes the lock of the drain, which a restoration waits for (#2229).
        guard_writes(database.engine)
        keycloak = Keycloak(settings)
        opened.callback(keycloak.close)
        queue = TaskQueue.connect(settings.redis_url.get_secret_value(), timeout=DEPOSIT_TIMEOUT)
        opened.callback(queue.close)
        backups = Bucket.of_backups(settings)
        opened.callback(backups.client.close)
        # The cache of the indicators of the day, in the Redis of the queue, its entries valid for
        # the time the settings read (WATERFALL_INDICATORS_CACHE_TTL); its pool is its own
        # (US-1720/L2).
        cache = IndicatorsCache.of(queue, settings.indicators_cache_ttl)
        opened.callback(cache.close)
        services = Services(
            database,
            keycloak,
            KeycloakAdmin(keycloak, settings),
            queue,
            backups,
            Maintenance.of(database, queue),
            cache,
            settings.external_locations,
            settings.public_account,
        )
        TIME_ZONE.read_from(stored_in(database))
        return services, opened.pop_all()


if __name__ == "__main__":
    sys.exit(main())
