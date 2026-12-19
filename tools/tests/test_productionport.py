# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The door of the production trial finds its ports free, and says who holds them (US-5160, #6768).

``docker compose up`` failed twice on ``failed to bind host port 0.0.0.0:443/tcp: address already
in use``: the trial writes down who holds 80 and 443 before the door starts, and publishes the door
on a free port when the host holds its default.
"""

import socket

import pytest
from test_production import (
    GIVEN,
    GIVEN_DIGESTS,
    Docker,
    FakePlatform,
    platform_sender,
    realm_routes,
)

from wftools import production, productionport
from wftools.production import Platform

pytestmark = [pytest.mark.story("US-5160")]

HTTPS = 443
MAX_PORT = 65536
DIGESTS = dict(GIVEN_DIGESTS)
SOCKETS = (
    "State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process\n"
    'LISTEN 0      4096         0.0.0.0:443       0.0.0.0:*     users:(("nginx",pid=812,fd=6))\n'
    "LISTEN 0      4096         0.0.0.0:8443      0.0.0.0:*\n"
)


def test_a_port_something_listens_on_is_held() -> None:
    with socket.socket() as listener:
        listener.bind(("", 0))
        listener.listen()
        port = listener.getsockname()[1]
        assert productionport.is_held(port)
    assert not productionport.is_held(port)
    assert 0 < productionport.free_port() < MAX_PORT


def test_a_default_port_the_host_holds_is_replaced_by_a_free_one() -> None:
    held = {443}
    chosen = productionport.choose({}, lambda port: port not in held, lambda: 40443)
    assert chosen == (40443, 80)
    assert productionport.choose({}, lambda _: True, lambda: 1) == (443, 80)


def test_a_port_the_operator_gives_is_kept_held_or_not() -> None:
    given = {"WATERFALL_HTTPS_PORT": "8443", "WATERFALL_HTTP_PORT": "8080"}
    assert productionport.choose(given, lambda _: False, lambda: 1) == (8443, 8080)


def test_the_holders_of_the_door_ports_are_named() -> None:
    def read(command: list[str]) -> tuple[int, str]:
        if command[0] == "ss":
            return 0, SOCKETS
        return 0, "waterfall-registry-1\tregistry:3\t127.0.0.1:32768->5000/tcp\n"

    said = productionport.holders(read)
    assert "nginx" in said
    assert "8443" not in said
    assert "waterfall-registry-1" in said


def test_a_tool_that_cannot_run_does_not_stop_the_report() -> None:
    def read(command: list[str]) -> tuple[int, str]:
        raise FileNotFoundError(command[0])

    said = productionport.holders(read)
    assert "ss cannot run" in said
    assert "docker cannot run" in said


def test_the_trial_says_the_holders_before_it_starts_the_door(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    asked: list[tuple[list[str], int]] = []

    def read(command: list[str]) -> tuple[int, str]:
        asked.append((command, len(docker.ran)))
        return docker.read(command)

    fake = FakePlatform(realm_routes())
    production.main(GIVEN, docker.run, read, platform_sender(fake))
    assert "listening on 80, 443" in capsys.readouterr().out
    report = next(before for command, before in asked if productionport.is_report(command))
    assert report == next(i for i, command in enumerate(docker.ran) if "up" in command)


def test_a_port_the_host_holds_is_told_to_compose_and_to_the_address(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    def free(port: int) -> bool:
        return port != HTTPS

    monkeypatch.setattr(productionport, "is_free", free)
    monkeypatch.setattr(productionport, "free_port", lambda: 40443)
    started = production.environment_of(DIGESTS, Platform("waterfall.localhost", 40443, 80), {})
    assert started["WATERFALL_HTTPS_PORT"] == "40443"
    assert "WATERFALL_HTTP_PORT" not in started
    default = production.environment_of(DIGESTS, Platform("waterfall.localhost", 443, 80), {})
    assert "WATERFALL_HTTPS_PORT" not in default
    assert Platform("waterfall.localhost", 40443, 80).address == "https://waterfall.localhost:40443"
