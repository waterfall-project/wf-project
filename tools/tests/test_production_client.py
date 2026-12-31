# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5330] A client of the contract beside the production Compose reaches the API and the door.

The files of Compose are read here: which services join the network of the clients, and what the
files given after the production's leave of it. What the trial of the chain concludes of a client it
runs is held on the fakes of ``test_production``; ``make check-production`` runs a real one.
"""

import json
from typing import TYPE_CHECKING, Any

import pytest
import yaml
from test_isolated import ISOLATED, LOCAL, NO_DOCKER, PRODUCTION, UNEXECUTED, compose
from test_production import GIVEN, ClientSaid, Docker, FakePlatform, platform_sender, realm_routes

from wftools import REPOSITORY, paths, production, productionclient, transport
from wftools.production import ProductionError

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.story("US-5330")]

COMPOSE = REPOSITORY / "deploy" / "compose"
CLIENTS = productionclient.NETWORK
WITNESSED = {network for _, network, _ in productionclient.CLOSED.values()}


def services(path: Path = PRODUCTION) -> dict[str, Any]:
    """Read the services of a file of Compose."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))["services"]


@pytest.mark.requirement("WF-ARC-0120-A")
def test_the_api_and_the_door_alone_join_the_network_of_the_clients() -> None:
    # « le fichier Compose de production sépare de même, par ses réseaux, le service de la base, de
    # Redis et du stockage objet, pour un client qu'on y ajoute » : a network opens every port of
    # who joins it, so neither the data components, nor the exporters, nor Keycloak and its console.
    joined = {
        name: service["networks"][CLIENTS]
        for name, service in services().items()
        if CLIENTS in service.get("networks", {})
    }
    domain = "${WATERFALL_DOMAIN:?set WATERFALL_DOMAIN in .env}"
    assert joined == {"api": {}, "caddy": {"aliases": [domain]}}
    networks = yaml.safe_load(PRODUCTION.read_text(encoding="utf-8"))["networks"]
    # Internal: Docker gives it no way out, and takes the way out of the API and of Caddy by none.
    assert networks[CLIENTS] == {"internal": True}


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_metrics_of_the_api_listen_off_the_network_of_the_clients() -> None:
    api = services()["api"]
    name = api["environment"]["WATERFALL_METRICS_HOST"]
    joined: list[tuple[str, dict[str, Any]]] = [
        each for service in services().values() for each in service.get("networks", {}).items()
    ]
    bearing = [network for network, given in joined if name in given.get("aliases", [])]
    assert bearing == ["default"]
    # No service bears it as its own name, which every network it joins would know.
    assert name not in services()


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_probe_in_the_api_tries_no_point_by_a_name_borne_on_the_clients_network() -> None:
    # Run in the API, on both networks, the probe of the transport gets from Docker the address of
    # one alone for a name borne on both: of the clients' under an internal network of the
    # platform, where the metrics do not listen, and where a closed port would pass for closed.
    api = services()["api"]["environment"]
    metrics = (api["WATERFALL_METRICS_HOST"], api["WATERFALL_METRICS_PORT"])
    assert transport.COMPOSE.metrics == metrics
    borne: set[str] = set()
    for name, service in services().items():
        joined = service.get("networks", {})
        if CLIENTS in joined:
            borne.add(name)
            borne.update(joined[CLIENTS].get("aliases", []))
    hosts = {host for host, _ in (*transport.COMPOSE.closed.values(), transport.COMPOSE.metrics)}
    assert not hosts & borne, sorted(hosts & borne)


@pytest.mark.parametrize("name", ["prometheus", "alertmanager"])
def test_neither_prometheus_nor_alertmanager_is_reached_by_a_client_added_as_the_page_says(
    name: str,
) -> None:
    # #7790: they ask no account. Off the network of the clients, and publishing no port, so that
    # nothing but that network and the door leads a client to them; the trial tries each from there.
    service = services()[name]
    assert CLIENTS not in service.get("networks", {})
    assert "ports" not in service
    door = (COMPOSE / "Caddyfile.prod").read_text(encoding="utf-8")
    assert f"{name}:" not in door
    assert productionclient.CLOSED[name][0] == name


@NO_DOCKER
@UNEXECUTED
@pytest.mark.parametrize(
    "added",
    [(), (LOCAL,), (LOCAL, ISOLATED), (COMPOSE / "compose.journald.yaml",)],
    ids=["alone", "local", "isolated", "journald"],
)
def test_the_files_given_after_the_production_s_keep_the_network_of_the_clients(
    added: tuple[Path, ...],
) -> None:
    resolved = compose(PRODUCTION, *added)
    joined = {
        name for name, service in resolved["services"].items() if CLIENTS in service["networks"]
    }
    assert joined == {"api", "caddy"}
    assert resolved["networks"][CLIENTS]["internal"] is True


def test_the_client_of_the_trial_is_an_operator_s_and_its_witness_is_off_its_network() -> None:
    found = services(productionclient.FILE)
    client, witness = (found[productionclient.CLIENT], found[productionclient.WITNESS])
    assert client["networks"] == [CLIENTS]
    assert client["volumes"] == ["trust:/trust:ro"]
    assert set(witness["networks"]) == WITNESSED
    assert CLIENTS not in witness["networks"]
    trial = ISOLATED.read_text(encoding="utf-8")
    for service in (client, witness):
        # Never started by `up`, on the image of the sink and of the door of the trial.
        assert service["profiles"] == ["contract-client"]
        assert f"image: {service['image']}\n" in trial


def test_every_service_that_serves_is_tried_from_the_network_of_the_clients() -> None:
    # A service that has a certificate, or joins a network of its own to be collected or proxied,
    # listens: one added to the platform is added to what a client must not reach.
    listening = {
        name
        for name, service in services().items()
        if set(service.get("networks", {})) - {"default"}
        or any(str(volume).startswith("certificates-") for volume in service.get("volumes", []))
    }
    listening -= {"authority"}
    tried = {**productionclient.OPENED, **productionclient.CLOSED}
    missing = listening - {service for service, _, _ in tried.values()}
    assert not missing, sorted(missing)


@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.requirement("WF-ARC-0120-A")
def test_the_trial_holds_a_client_on_the_platform_it_started(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    sender = platform_sender(FakePlatform(realm_routes()))
    assert production.main(GIVEN, docker.run, docker.read, sender) == 0
    asked = [command for command in docker.ran if str(productionclient.FILE) in command]
    ran = [command[command.index("run") : command.index("python")] for command in asked]
    once = ["run", "--rm", "--no-deps", "--no-TTY"]
    witness, client = productionclient.WITNESS, productionclient.CLIENT
    assert ran == [[*once, witness], [*once, client], [*once, client]]
    probed, tried = (json.loads(command[-1]) for command in asked[:2])
    # The same address is tried by both: what the client does not reach, the witness did.
    assert set(probed) == set(productionclient.CLOSED)
    assert probed.items() <= tried.items()
    # The metrics of the API at its address among the clients, where it serves the contract.
    there = productionclient.METRICS_THERE
    assert set(tried) - set(probed) == {*productionclient.OPENED, there}
    assert tried[there] == [tried["api"][0], 8000]
    assert tried[there][0] != tried["api-metrics"][0]
    root, urls = json.loads(asked[2][-1])
    assert root == "root"
    assert urls[:2] == [
        ["https://api:8443/api/v1/health", True],
        ["https://api:8443/api/v1/metrics", True],
    ]
    # The door is asked under the domain, at its port inside the platform.
    assert all(url.startswith("https://waterfall.localhost/auth/") for url, _ in urls[2:])
    said = capsys.readouterr().out
    assert "a client of the contract reaches api, door, door-http, and none of these" in said


@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.parametrize(
    ("said", "why"),
    [
        (
            ClientSaid(reached={*productionclient.OPENED, "postgres"}),
            "reaches api, door, door-http, postgres, not api, door, door-http",
        ),
        (
            ClientSaid(reached={*productionclient.OPENED, "alertmanager", "prometheus"}),
            "reaches alertmanager, api, door, door-http, prometheus, not api, door",
        ),
        (
            ClientSaid(reached={*productionclient.OPENED, productionclient.METRICS_THERE}),
            "reaches api, api-metrics-there, door, door-http, not",
        ),
        (ClientSaid(reached=set()), "a client of the contract reaches nothing, not api"),
        (
            ClientSaid(witnessed=set(productionclient.CLOSED) - {"redis"}),
            "nothing answers a witness at redis: it proves nothing",
        ),
        (
            ClientSaid(placed=[*ClientSaid().placed, ("redis", CLIENTS)]),
            "redis on the network of the clients",
        ),
        (
            ClientSaid(placed=[place for place in ClientSaid().placed if place[0] != "worker"]),
            "worker-metrics: no service of the platform runs there",
        ),
        (
            ClientSaid(statuses=(200, 200, 200, 404, 404)),
            "https://api:8443/api/v1/metrics answered 200, not 404",
        ),
        (
            ClientSaid(statuses=(200, 404, 200, 200, 404)),
            "/auth/realms/master/.well-known/openid-configuration answered 200, not 404",
        ),
    ],
    ids=[
        "base",
        "supervision",
        "metrics",
        "nothing",
        "deaf",
        "joined",
        "absent",
        "served",
        "master",
    ],
)
def test_a_platform_that_opens_more_to_a_client_or_proves_nothing_fails_the_trial(
    said: ClientSaid, why: str, capsys: pytest.CaptureFixture[str]
) -> None:
    docker = Docker()
    docker.client = said
    sender = platform_sender(FakePlatform(realm_routes()))
    assert production.main(GIVEN, docker.run, docker.read, sender) == 1
    assert why in capsys.readouterr().err
    assert docker.verbs()[-1] == "down"


def test_a_container_without_an_address_is_not_taken_for_a_listener() -> None:
    with pytest.raises(ProductionError, match="postgres: no service of the platform runs there"):
        productionclient.listeners({}, {"postgres": productionclient.CLOSED["postgres"]})


def test_a_change_of_the_client_of_the_trial_wakes_the_production_family() -> None:
    for changed in (
        "deploy/compose/compose.contract-client.yaml",
        "tools/src/wftools/productionclient.py",
    ):
        touched = {family.name for family in paths.read().touched([changed])}
        assert "production" in touched, changed
