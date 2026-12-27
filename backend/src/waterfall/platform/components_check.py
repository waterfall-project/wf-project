# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``waterfall-check-components``: the components of a deployment, checked before its migrations.

The Compose of production runs it before ``waterfall-migrate`` and goes no further when it fails
(WF-CMP-0020-A: « Le déploiement échoue en le disant si un composant est d'une version antérieure à
celle exigée »). It reads the version of PostgreSQL, of Redis and of Keycloak, and refuses one that
is older than the version required, a PostgreSQL of another major version than 18 or set for fewer
than 1 024 locks per transaction (the rule of the start of each process, ``components``), and a
Redis in cluster mode. It says every cause it finds, not the first alone, and what it read when all
fit. Status 0 when they fit, 1 when one does not, or does not answer, 2 for a setting that lacks.

``--component NAME`` (``postgresql``, ``redis``, ``keycloak``, repeatable) limits the check to the
components named: the chart gives only those it can reach where it runs the command, at an
installation (``hooks.yaml``). None named, it checks all three, as the Compose does.

Keycloak announces its version to the service account of its realm, through its extension
(``KeycloakAdmin.server_version``): the command holds no password of the administrator of
``master``. It runs once the realm is applied, which creates that account and its role.

A Keycloak out of reach, or that fails (5xx), is asked again: when PostgreSQL alone is made again,
Keycloak keeps connections that were cut and answers 500 to the requests that are given one (#7524).
No try starts after ``RECOVERY_SECONDS``, but the one under way is not stopped there: the command
may end a few seconds later, some thirty if each request waits its whole time. Any other answer that
does not fit — a refusal of the service account (4xx), one that cannot be read, an older version —
fails at once: waiting would not change it.
"""

import sys
import time
from typing import TYPE_CHECKING, cast

import httpx2
import redis
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from waterfall import __version__
from waterfall.platform.components import (
    database_faults,
    database_state,
    keycloak_faults,
    redis_faults,
)
from waterfall.platform.database import Database, create_database_engine
from waterfall.platform.errors import UnavailableError
from waterfall.platform.keycloak import IdentityProviderError, Keycloak
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.settings import ComponentsSettings, SettingsError, load_components_settings

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from waterfall.platform.metrics import Described

NAME = "waterfall-check-components"
USAGE = f"usage: {NAME} [--version | [--component postgresql|redis|keycloak]...]\n"
# How long a component is waited for.
WAIT_SECONDS = 10.0
# How long after the first try another one may still start, of a Keycloak that is out of reach or
# fails, and the pause between two tries. Measured by US-5690 on a PostgreSQL made again alone
# (#7524): each connection cut fails one request, whenever it comes, and Keycloak keeps a hundred of
# them at most; besides, Java may keep for ten seconds that the name of PostgreSQL was not found.
# Asked without rest, Keycloak failed for the last time 8.3 s after PostgreSQL was healthy, at the
# worst of thirteen trials. A hundred tries and those ten seconds fit in the bound, and the bound
# fits several times in the five minutes Helm gives the Job of the chart.
RECOVERY_SECONDS = 60.0
PAUSE_SECONDS = 0.25


def check_database(settings: ComponentsSettings) -> tuple[str, list[str]]:
    """Read the state of PostgreSQL: what it is, and why it does not fit."""
    database: Database | None = None
    try:
        database = Database(create_database_engine(settings.database_url.get_secret_value()))
        version_number, locks = database_state(database)
    except SQLAlchemyError as error:
        return "PostgreSQL", [f"PostgreSQL does not answer: {type(error).__name__}"]
    finally:
        if database is not None:
            database.dispose()
    described = f"PostgreSQL {version_number // 10_000} ({locks} locks per transaction)"
    return described, database_faults(version_number, locks)


def check_redis(settings: ComponentsSettings) -> tuple[str, list[str]]:
    """Read the state of Redis: what it is, and why it does not fit."""
    client = None
    try:
        client = redis.from_url(
            settings.redis_url.get_secret_value(),
            decode_responses=True,
            socket_timeout=WAIT_SECONDS,
            socket_connect_timeout=WAIT_SECONDS,
        )
        described = cast("Described", client)
        information = {**described.info("server"), **described.info("cluster")}
    except (RedisError, ValueError) as error:
        return "Redis", [f"Redis does not answer: {type(error).__name__}"]
    finally:
        if client is not None:
            client.close()
    mode = "cluster" if str(information.get("cluster_enabled", 0)) == "1" else "standalone"
    return f"Redis {information.get('redis_version')} ({mode})", redis_faults(information)


def keycloak_version(settings: ComponentsSettings, timeout: float) -> str:
    """Ask Keycloak its version once, by a client of its own; no wait lasts over ``timeout``."""
    keycloak = Keycloak(settings, timeout=timeout)
    try:
        return KeycloakAdmin(keycloak, settings).server_version()
    finally:
        keycloak.close()


def check_keycloak(
    settings: ComponentsSettings,
    *,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[str, list[str]]:
    """Read the version of Keycloak: what it is, and why it does not fit.

    ``Keycloak.send`` gives a Keycloak that is out of reach, or fails (5xx), as unavailable: that
    alone is tried again. No try starts without a pause's worth of the time left. The time a try is
    given is set as it starts, and each of its requests — the token, the version, both again after a
    401 — gets it in full: the last try may end after the bound, some thirty seconds later if each
    request waits its whole time. Nor is the lookup of its name cut (measured: the command ends in
    65.5 s, Keycloak stopped under the Compose, and in 61.5 s, Keycloak paused).
    """
    deadline = clock() + RECOVERY_SECONDS
    said = False
    while True:
        try:
            version = keycloak_version(settings, min(WAIT_SECONDS, deadline - clock()))
        except UnavailableError as error:
            fault = f"Keycloak does not answer as expected: {type(error).__name__}"
            if deadline - clock() < 2 * PAUSE_SECONDS:
                return "Keycloak", [f"{fault}, after {RECOVERY_SECONDS:.0f} s of tries"]
        except (IdentityProviderError, httpx2.HTTPError, KeyError, ValueError) as error:
            return "Keycloak", [f"Keycloak does not answer as expected: {type(error).__name__}"]
        else:
            return f"Keycloak {version}", keycloak_faults(version)
        if not said:
            sys.stderr.write(f"{NAME}: {fault}: trying again for {RECOVERY_SECONDS:.0f} s\n")
            sys.stderr.flush()
            said = True
        sleep(PAUSE_SECONDS)


COMPONENTS = {"postgresql": check_database, "redis": check_redis, "keycloak": check_keycloak}


def chosen(arguments: Sequence[str]) -> list[str] | None:
    """Read the components to check from ``--component NAME`` pairs, or ``None`` if they are wrong.

    Every component when none is named. The chart names those it can reach where it runs the
    command: at an installation, Redis and Keycloak are its own and are not there yet.
    """
    names: list[str] = []
    pairs = iter(arguments)
    for flag in pairs:
        name = next(pairs, "")
        if flag != "--component" or name not in COMPONENTS:
            return None
        names.append(name)
    return names or list(COMPONENTS)


def main(argv: Sequence[str] | None = None) -> int:
    """Check every component, and say what is wrong with those that do not fit."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments == ["--version"]:
        sys.stdout.write(f"{NAME} {__version__}\n")
        return 0
    names = chosen(arguments)
    if names is None:
        sys.stderr.write(f"{USAGE}{NAME}: unexpected arguments: {' '.join(arguments)}\n")
        return 2
    try:
        settings = load_components_settings()
    except SettingsError as error:
        sys.stderr.write(f"{NAME}: {error}\n")
        return 2
    found = [COMPONENTS[name](settings) for name in names]
    faults = [fault for _, component in found for fault in component]
    for fault in faults:
        sys.stderr.write(f"{NAME}: {fault} (WF-CMP-0020)\n")
    if faults:
        return 1
    sys.stdout.write(f"{NAME}: {', '.join(described for described, _ in found)}: all fit\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
