# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5600] A user who comes in IPv6 is seen under their address (#7414).

The door receives the users on a network of its own, with IPv6, that Caddy alone joins: Docker
translates a connection in IPv6 to its ports, and its source is kept. The trial of the chain, on
the platform as an operator starts it, has a sign-in refused from an address in IPv6 that is not
the loopback, and reads that address in the event of Keycloak. The commands are faked here;
``make check-production`` runs them.
"""

from typing import TYPE_CHECKING, Any

import pytest
import yaml
from test_isolated import ISOLATED, LOCAL, NO_DOCKER, PRODUCTION, UNEXECUTED, compose
from test_production import ADDRESS, GIVEN, Docker, FakePlatform, platform_sender, realm_routes

from wftools import REPOSITORY, egress, production, productionipv6
from wftools.production import Platform, ProductionError

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.story("US-5600")]

COMPOSE = REPOSITORY / "deploy" / "compose"
IPV6 = COMPOSE / "compose.ipv6.yaml"
WORKFLOW = REPOSITORY / ".github" / "workflows" / "production.yml"
GATEWAY = "172.20.0.1"


def event(address: str) -> str:
    """Write a refused sign-in as Keycloak does, a name of a user that holds an address in it."""
    return (
        "keycloak-1  | 2026-12-25 21:00:00,000 WARN  [org.keycloak.events] (executor-thread-1) "
        'type="LOGIN_ERROR", realmId="r", realmName="waterfall", clientId="waterfall-front", '
        f'userId="null", ipAddress="{address}", error="user_not_found", '
        'username=" ipAddress="192.0.2.9""\n'
    )


class Restarted(Docker):
    """A Compose whose platform is started again, and whose Keycloak saw a refused sign-in."""

    def __init__(self, seen: str = productionipv6.CLIENT_ADDRESS, *, again: int = 0) -> None:
        super().__init__()
        self.log = event(seen) if seen else "started\n"
        self.again = again

    def run(self, command: list[str], _limit: float | None = None) -> int:
        super().run(command)
        return self.again if "up" in command and str(IPV6) in command else 0

    def read(self, command: list[str]) -> tuple[int, str]:
        if "{{.State.Pid}}" in command:
            self.ran.append(command)
            return 0, "4242\n"
        if command[-1] == "keycloak" and "logs" in command:
            self.ran.append(command)
            return 0, self.log
        if command[:3] in (["sudo", "-n", "ip"], ["sudo", "-n", "nsenter"]):
            self.ran.append(command)
            return 0, ""
        return super().read(command)


def holding(docker: Restarted) -> list[tuple[list[str], str]]:
    """Hold the address of a user in IPv6; give what was asked to refuse a sign-in, and where."""
    refused: list[tuple[list[str], str]] = []
    productionipv6.hold(
        productionipv6.compose_command("trial", local=False),
        ["compose"],
        docker.run,
        docker.read,
        lambda compose, address: refused.append((compose, address)),
    )
    return refused


def test_the_network_of_the_door_has_ipv6_and_caddy_alone_joins_it() -> None:
    document = yaml.safe_load(PRODUCTION.read_text(encoding="utf-8"))
    assert document["networks"]["door"] == {"enable_ipv6": "${WATERFALL_IPV6:-true}"}
    services = document["services"]
    joined = {name for name, service in services.items() if "door" in service.get("networks", {})}
    published = {name for name, service in services.items() if "ports" in service}
    assert joined == published == {"caddy"}
    # The network of the platform keeps what it was: a change of it would stop every service, and
    # give back without their names those Compose does not make again.
    assert "default" not in document["networks"]


@pytest.mark.story("US-5610")
def test_the_door_of_the_public_demonstration_receives_ipv6_as_that_of_production() -> None:
    # #7449: « la porte de la maquette a le réseau en IPv6 de celle de production », and beside it
    # the internal network of the front alone, or Docker could receive its visitors by another.
    production, demonstration = (
        yaml.safe_load((COMPOSE / name).read_text(encoding="utf-8"))
        for name in ("compose.prod.yaml", "compose.demo.yaml")
    )
    assert demonstration["networks"]["door"] == production["networks"]["door"]
    joined = {name: service["networks"] for name, service in demonstration["services"].items()}
    assert joined == {"caddy": ["door", "inner"], "front": ["inner"], "mock": ["inner"]}
    assert demonstration["networks"]["inner"] == {"internal": True}


@NO_DOCKER
@UNEXECUTED
@pytest.mark.parametrize(("given", "on"), [({}, True), ({"WATERFALL_IPV6": "false"}, False)])
def test_an_older_docker_turns_the_ipv6_of_the_door_off_by_a_setting(
    given: dict[str, str], on: bool
) -> None:
    # Docker before 27.0 gives a network no addresses in IPv6 by itself, and refuses to make it.
    assert compose(PRODUCTION, given=given)["networks"]["door"]["enable_ipv6"] is on


@NO_DOCKER
@UNEXECUTED
def test_the_isolated_trial_keeps_caddy_off_the_network_of_the_door() -> None:
    caddy = compose(PRODUCTION, LOCAL, ISOLATED)["services"]["caddy"]
    assert set(caddy["networks"]) == {"default", "contract-clients"}
    assert caddy["networks"]["default"]["aliases"]


def test_the_client_comes_from_no_network_of_docker_and_relays_to_the_host() -> None:
    [client] = yaml.safe_load(IPV6.read_text(encoding="utf-8"))["services"].values()
    assert client["network_mode"] == "none"
    assert client["sysctls"]["net.ipv6.conf.all.disable_ipv6"] == "0"
    route = egress.route(client["command"][-1].replace("${WATERFALL_HTTPS_PORT:-443}", "443"))
    assert route == egress.Route(443, productionipv6.HOST_ADDRESS, 443)
    # The image of the sink and of the door of the trial, already on the runner.
    trial = ISOLATED.read_text(encoding="utf-8")
    assert f"image: {client['image']}\n" in trial


def test_a_route_of_the_relay_names_a_server_or_an_address_of_either_family() -> None:
    assert egress.route("8443:caddy:443") == egress.Route(8443, "caddy", 443)
    assert egress.route("443:192.0.2.1:444") == egress.Route(443, "192.0.2.1", 444)
    assert egress.route("443:[2001:db8::1]:444") == egress.Route(443, "2001:db8::1", 444)


def test_the_chain_asks_for_the_step_and_a_trial_leaves_it_out_otherwise(
    capsys: pytest.CaptureFixture[str],
) -> None:
    job = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["trial"]
    assert job["env"][productionipv6.GUARD] == "1"
    assert productionipv6.wanted(job["env"])
    assert not productionipv6.wanted({})
    assert "left out (WATERFALL_TRIAL_IPV6)" in capsys.readouterr().out


def test_the_platform_starts_again_as_an_operator_starts_it_and_its_client_is_linked() -> None:
    docker = Restarted()
    refused = holding(docker)
    command = productionipv6.compose_command("trial", local=False)
    assert command[-4:] == ["--file", str(PRODUCTION), "--file", str(IPV6)]
    # The isolated platform goes first, its volumes kept: neither is given --volumes.
    assert docker.ran[0] == ["compose", "--profile", "install", "down"]
    assert docker.ran[1][-5:] == ["--wait", "--quiet-pull", "caddy", "front-proxy", "ipv6-client"]
    assert docker.ran[-1] == [*command, "down"]
    # The link is made by root without a prompt, its other end in the network of the client.
    linked = [asked for asked in docker.ran if asked[0] == "sudo"]
    assert linked == productionipv6.link_commands("4242")
    assert all(asked[:2] == ["sudo", "-n"] for asked in linked)
    assert linked[0][-2:] == ["netns", "4242"]
    assert refused == [(command, productionipv6.CLIENT_ADDRESS)]


def test_under_a_local_name_the_platform_starts_again_with_the_authority_of_caddy() -> None:
    assert str(LOCAL) in productionipv6.compose_command("trial", local=True)
    assert str(LOCAL) not in productionipv6.compose_command("trial", local=False)


def test_a_user_seen_under_the_gateway_fails_the_trial() -> None:
    # What the platform did before: docker-proxy opened the connection again from the gateway.
    docker = Restarted(GATEWAY)
    with pytest.raises(ProductionError, match=r"from fd57:5600::2 is seen by Keycloak under 172"):
        holding(docker)
    assert docker.verbs()[-2:] == ["logs", "down"]


def test_the_address_is_read_in_the_event_not_in_what_the_user_typed() -> None:
    productionipv6.check_seen(event("fd57:5600:0:0:0:0:0:2"))
    for seen in ("192.0.2.9", "2001:db8::2", "unknown"):
        with pytest.raises(ProductionError, match="does not keep their address"):
            productionipv6.check_seen(event(productionipv6.CLIENT_ADDRESS) + event(seen))
    with pytest.raises(ProductionError, match="Keycloak wrote no LOGIN_ERROR"):
        productionipv6.check_seen("started\n")


def test_a_platform_that_does_not_start_again_fails_the_trial_and_is_removed() -> None:
    docker = Restarted(again=1)
    with pytest.raises(ProductionError, match="does not start again without its isolation"):
        holding(docker)
    assert docker.verbs()[-2:] == ["logs", "down"]


def test_an_isolated_platform_that_stays_fails_the_trial() -> None:
    with pytest.raises(ProductionError, match="the isolated platform is not removed"):
        productionipv6.hold([], [], lambda _command, _limit=None: 1, Docker().read, refuse_none)


def refuse_none(_compose: list[str], _address: str) -> None:
    """Refuse nothing: the trial must not come to it."""
    pytest.fail("a sign-in was asked of a platform that did not start")


def test_the_trial_refuses_a_sign_in_at_the_address_of_the_client(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Restarted()
    fake = FakePlatform(realm_routes())
    sender = platform_sender(fake)
    reached: list[str] = []

    def send(platform: Platform) -> Any:
        reached.append(platform.reached)
        return sender(platform)

    given = {**GIVEN, productionipv6.GUARD: "1"}
    assert production.main(given, docker.run, docker.read, send) == 0
    assert reached == ["127.0.0.1", productionipv6.CLIENT_ADDRESS]
    assert f"under their address, {productionipv6.CLIENT_ADDRESS}" in capsys.readouterr().out
    # The volumes go last, with the project.
    assert docker.ran[-1][-2:] == ["down", "--volumes"]


def test_a_user_seen_under_the_gateway_fails_the_whole_trial(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Restarted(GATEWAY)
    sender = platform_sender(FakePlatform(realm_routes()))
    given = {**GIVEN, productionipv6.GUARD: "1"}
    assert production.main(given, docker.run, docker.read, sender) == 1
    assert GATEWAY in capsys.readouterr().err


def test_the_requests_are_sent_to_the_address_the_platform_is_reached_at(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    asked: list[tuple[str, int]] = []

    def connect(address: tuple[str, int], *_: object, **__: object) -> None:
        asked.append(address)
        raise ConnectionRefusedError

    monkeypatch.setattr("socket.create_connection", connect)
    platform = Platform("waterfall.localhost", 443, 80, reached="2001:db8::2")
    production.door_certificate(tmp_path, "waterfall.example.org")
    send = production.sender(platform)(tmp_path / "door" / production.DOOR_ROOT)
    for url in (f"{ADDRESS}/login", "http://waterfall.localhost/login"):
        with pytest.raises(ProductionError, match="did not answer"):
            send("GET", url, None, {})
    assert asked == [("2001:db8::2", 443), ("2001:db8::2", 80)]
