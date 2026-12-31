# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the trial of the production reads where Prometheus collects (US-4410).

The metrics of Keycloak, whose events of the users must count the sign-ins, and those of the
exporters of PostgreSQL and Redis, which must say their components up, are read by
``wftools.production`` from the container of Prometheus, on the networks it collects them on. So is
what Prometheus itself says of the API, whose metrics it must collect (#7800). The failure of the
trial, and the way it runs a command that must succeed, live here so that both modules raise and
read alike; ``wftools.production`` gives them under their names.
"""

import json
import re
import time
from collections.abc import Callable

USER_EVENTS = "keycloak_user_events_total"
"""The counter of the events of the users of Keycloak, by realm, event and error (US-4410)."""
REFUSED_ERROR = "invalid_user_credentials"
"""The label error of a sign-in refused for its password, read on Keycloak 26.8.2."""
EVENTS_ADDRESS = "http://keycloak-management:9000/auth/metrics"
"""Where Prometheus collects the metrics of Keycloak, on the network they alone join."""
EXPORTERS = {
    "http://postgres-exporter-metrics:9187/metrics": "pg_up",
    "http://redis-exporter-metrics:9121/metrics": "redis_up",
}
"""Where Prometheus collects the exporters of PostgreSQL and Redis, and the gauge each sets to 1
once it has read its component (US-4410)."""
API_UP = 'up{job="api"}'
"""What Prometheus says of the collection of the metrics of the API: 1 each instance it reads."""
PROMETHEUS = "https://localhost:9090"
"""Where ``promtool`` asks Prometheus from its own container, by the name its certificate bears."""
COLLECTION = 120.0
"""How long, in seconds, Prometheus is waited to say the API up: it collects every fifteen."""
PAUSE = 2.0
_SAMPLE = re.compile(r"^(\w+)\{([^}]*)\} (\S+)$", re.MULTILINE)
_LABEL = re.compile(r'(\w+)="([^"]*)"')

Read = Callable[[list[str]], tuple[int, str]]


class ProductionError(Exception):
    """What the production platform does not do as it must."""


def output_of(read: Read, command: list[str]) -> str:
    """Run a command that must succeed, and return what it wrote on its standard output."""
    code, output = read(command)
    if code != 0:
        message = f"{' '.join(command[:2])} … {' '.join(command[-3:])} failed ({code})"
        raise ProductionError(message)
    return output


def check_sign_in_events(metrics: str) -> None:
    """Hold that Keycloak counted a successful sign-in and a refused one, in the realm waterfall."""
    counted: dict[str, float] = {}
    for name, labels, value in _SAMPLE.findall(metrics):
        read = dict(_LABEL.findall(labels))
        login = (read.get("realm"), read.get("event")) == ("waterfall", "login")
        if name == USER_EVENTS and login:
            counted[read.get("error", "")] = float(value)
    missing = [
        said
        for error, said in (("", "successful"), (REFUSED_ERROR, "refused"))
        if counted.get(error, 0) < 1
    ]
    if missing:
        counts = f"{USER_EVENTS} counts no {' and no '.join(missing)}"
        message = f"{counts} sign-in of the realm waterfall"
        raise ProductionError(message)


def events_command(compose: list[str]) -> list[str]:
    """Return the command that reads the metrics of Keycloak where Prometheus collects them."""
    return [*compose, "exec", "-T", "prometheus", "wget", "-qO-", EVENTS_ADDRESS]


def exporter_command(compose: list[str], address: str) -> list[str]:
    """Return the command that reads the metrics of an exporter where Prometheus collects them."""
    return [*compose, "exec", "-T", "prometheus", "wget", "-qO-", address]


def check_exporters(compose: list[str], read: Read) -> None:
    """Hold that each exporter read its component: in TLS, since neither accepts the clear."""
    down: list[str] = []
    for address, gauge in EXPORTERS.items():
        metrics = output_of(read, exporter_command(compose, address))
        if not re.search(rf"^{gauge} 1$", metrics, re.MULTILINE):
            down.append(gauge)
    if down:
        message = f"{' and '.join(down)} not 1: an exporter does not read its component"
        raise ProductionError(message)


def up_command(compose: list[str]) -> list[str]:
    """Return the command that asks Prometheus, in its container, whether it collects the API."""
    asked = ["promtool", "query", "instant", "--format=json"]
    trusted = "--http.config.file=/etc/waterfall/prometheus-client.yml"
    return [*compose, "exec", "-T", "prometheus", *asked, trusted, PROMETHEUS, API_UP]


def check_collected(
    compose: list[str],
    read: Read,
    now: Callable[[], float] = time.monotonic,
    pause: Callable[[float], None] = time.sleep,
) -> None:
    """Hold that Prometheus collects the metrics of each instance of the API it knows, one at least.

    A network of Prometheus that leaves the API out keeps every exporter read: the query is of what
    Prometheus stored, empty until its first collection, which is waited for.
    """
    deadline = now() + COLLECTION
    while True:
        said = json.loads(output_of(read, up_command(compose)))
        values = [each["value"][1] for each in said]
        if values and set(values) == {"1"}:
            return
        if now() >= deadline:
            break
        pause(PAUSE)
    message = f"{API_UP} not 1: Prometheus does not collect the API"
    raise ProductionError(message)
