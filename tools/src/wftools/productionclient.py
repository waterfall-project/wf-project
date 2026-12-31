# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a client of the contract reaches on the production platform under Compose (US-5330).

A client of the contract is a program the operator deploys beside the platform, on the network
``contract-clients``, which the API and the door alone join besides it. The trial of the production
(``wftools.production``) runs one there (``compose.contract-client.yaml``) and holds that:

- it reaches the API, in HTTPS, its certificate checked against the root of the platform, and the
  door, by which it asks Keycloak for its tokens under the domain; the API does not serve it the
  metrics, nor the door the console of Keycloak or its realm master;
- it connects to nothing else: neither PostgreSQL, nor Redis, nor the object storage, nor a point
  of metrics, nor any other listener of the platform, tried at the address of its container on
  each network, and not by a name, which leads nowhere from the network of the clients; and no
  other service of the platform joins that network;
- the port of the metrics of the API is closed at the address of the API on that network too: a
  network of Compose opens every port, and the API listens there at another address.

A listener that is down is reached by nobody, which would pass for closed: a witness, a container
on the other networks of the platform, first reaches each of them at the same address.
"""

import json
from typing import TYPE_CHECKING, Any, cast

from wftools import REPOSITORY
from wftools.productionmetrics import ProductionError, Read, output_of

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

FILE = REPOSITORY / "deploy" / "compose" / "compose.contract-client.yaml"
CLIENT = "contract-client"
WITNESS = "contract-witness"
NETWORK = "contract-clients"
"""The network of the clients of the contract (``compose.prod.yaml``)."""
PLATFORM = "default"
PROJECT_LABEL = "com.docker.compose.project"
SERVICE_LABEL = "com.docker.compose.service"
OPENED = {
    "api": ("api", NETWORK, 8443),
    "door": ("caddy", NETWORK, 443),
    "door-http": ("caddy", NETWORK, 80),
}
"""What a client reaches: the service, the network of its address, the port."""
METRICS_THERE = "api-metrics-there"
CLOSED_THERE = {METRICS_THERE: ("api", NETWORK, 8000)}
"""What nobody reaches: the metrics of the API, at its address on the network of the clients."""
CLOSED = {
    "postgres": ("postgres", PLATFORM, 5432),
    "redis": ("redis", PLATFORM, 6379),
    "storage": ("storage-proxy", PLATFORM, 3900),
    "storage-metrics": ("storage-proxy", PLATFORM, 3903),
    "garage": ("storage", "storage", 3900),
    "api-metrics": ("api", PLATFORM, 8000),
    "front-metrics": ("front", PLATFORM, 9100),
    "worker-metrics": ("worker", PLATFORM, 9100),
    "keycloak-metrics": ("keycloak", "keycloak-management", 9000),
    "postgres-metrics": ("postgres-exporter", "exporters", 9187),
    "redis-metrics": ("redis-exporter", "exporters", 9121),
    "keycloak": ("keycloak", PLATFORM, 8443),
    "front": ("front-proxy", PLATFORM, 3443),
    "front-next": ("front", "front", 3000),
    "prometheus": ("prometheus", PLATFORM, 9090),
    "alertmanager": ("alertmanager", PLATFORM, 9093),
    "grafana": ("grafana", PLATFORM, 3000),
}
"""What a client must not reach, and the witness must."""

PROBE = """
import json, socket, sys
from concurrent.futures import ThreadPoolExecutor

def attempt(listener):
    name, address = listener
    try:
        socket.create_connection(tuple(address), timeout=3).close()
    except OSError:
        return name, False
    return name, True

listeners = json.loads(sys.argv[1]).items()
with ThreadPoolExecutor() as pool:
    print(json.dumps([name for name, reached in pool.map(attempt, listeners) if reached]))
"""
"""What a container runs to say which listeners, by name and address, it connects to."""
ASK = """
import json, ssl, sys, urllib.error, urllib.request

def status(address, trusted):
    try:
        with urllib.request.urlopen(address, timeout=10, context=trusted) as answer:
            return answer.status
    except urllib.error.HTTPError as error:
        return error.code

door, asked = json.loads(sys.argv[1])
platform = ssl.create_default_context(cafile="/trust/root.crt")
public = ssl.create_default_context(cadata=door)
print(json.dumps([status(address, platform if inside else public) for address, inside in asked]))
"""
"""What the client runs: the status of each address, in HTTPS, its certificate checked against the
root of the platform inside it, and against that of the door for the domain."""


def addresses(inspected: str) -> dict[tuple[str, str], str]:
    """Read the address of each service on each network, in what ``docker inspect`` says of them."""
    found: dict[tuple[str, str], str] = {}
    for container in cast("list[dict[str, Any]]", json.loads(inspected)):
        labels = container["Config"]["Labels"]
        project = f"{labels[PROJECT_LABEL]}_"
        for network, joined in container["NetworkSettings"]["Networks"].items():
            if joined["IPAddress"]:
                place = (labels[SERVICE_LABEL], network.removeprefix(project))
                found[place] = joined["IPAddress"]
    return found


def listeners(
    known: Mapping[tuple[str, str], str], named: Mapping[str, tuple[str, str, int]]
) -> dict[str, tuple[str, int]]:
    """Return the address of each listener, or fail naming the one that has none."""
    places = {name: (service, network) for name, (service, network, _) in named.items()}
    if lost := [name for name, place in places.items() if place not in known]:
        message = f"{', '.join(lost)}: no service of the platform runs there, a client is not tried"
        raise ProductionError(message)
    return {name: (known[places[name]], port) for name, (_, _, port) in named.items()}


def run_in(compose: list[str], service: str, program: str, argument: str) -> list[str]:
    """Return the command that runs a program in Python once, in a service of ``FILE``."""
    once = ["run", "--rm", "--no-deps", "--no-TTY", service]
    return [*compose, "--file", str(FILE), *once, "python", "-c", program, argument]


def reached(
    compose: list[str], read: Read, service: str, tried: Mapping[str, tuple[str, int]]
) -> set[str]:
    """Return the listeners a service of ``FILE`` connects to, by their name."""
    said = output_of(read, run_in(compose, service, PROBE, json.dumps(tried)))
    return set(cast("list[str]", json.loads(said)))


def hold(compose: list[str], read: Read, address: str, door: Path) -> None:
    """Hold what a client of the contract reaches, and what it is answered.

    ``address`` is where the platform is published; ``door`` the root of its certificate. The client
    reaches the door inside the platform, at the port of HTTPS whatever the one published.
    """
    containers = output_of(read, [*compose, "ps", "--quiet"]).split()
    known = addresses(output_of(read, ["docker", "inspect", *containers]))
    joined = {service for service, network in known if network == NETWORK}
    if extra := joined - {service for service, _, _ in OPENED.values()}:
        message = f"{', '.join(sorted(extra))} on the network of the clients, open to them whole"
        raise ProductionError(message)
    closed = listeners(known, CLOSED)
    if silent := set(closed) - reached(compose, read, WITNESS, closed):
        message = f"nothing answers a witness at {', '.join(sorted(silent))}: it proves nothing"
        raise ProductionError(message)
    print(f"  a witness on the networks of the platform reaches {', '.join(CLOSED)}")
    tried = {**listeners(known, {**OPENED, **CLOSED_THERE}), **closed}
    found = reached(compose, read, CLIENT, tried)
    if found != set(OPENED):
        message = (
            f"a client of the contract reaches {', '.join(sorted(found)) or 'nothing'}, "
            f"not {', '.join(OPENED)}"
        )
        raise ProductionError(message)
    print(f"  a client of the contract reaches {', '.join(OPENED)}, and none of these")
    check_answers(compose, read, address, door)


def check_answers(compose: list[str], read: Read, address: str, door: Path) -> None:
    """Hold what the API and the door answer a client, in HTTPS, their certificates checked."""
    domain = address.removeprefix("https://").partition(":")[0]
    realms = f"https://{domain}/auth/realms"
    expected = {
        ("https://api:8443/api/v1/health", True): 200,
        ("https://api:8443/api/v1/metrics", True): 404,
        (f"{realms}/waterfall/.well-known/openid-configuration", False): 200,
        (f"{realms}/master/.well-known/openid-configuration", False): 404,
        (f"https://{domain}/auth/admin/", False): 404,
    }
    asked = json.dumps([door.read_text(encoding="utf-8"), list(expected)])
    said = json.loads(output_of(read, run_in(compose, CLIENT, ASK, asked)))
    if said != list(expected.values()):
        wrong = "; ".join(
            f"{url} answered {status}, not {wanted}"
            for ((url, _), wanted), status in zip(expected.items(), said, strict=True)
            if status != wanted
        )
        message = f"a client of the contract: {wrong}"
        raise ProductionError(message)
    print("  the API answers it in HTTPS, its certificate checked, without its metrics")
    print("  the door gives it the realm of the installation, neither the console nor master")
