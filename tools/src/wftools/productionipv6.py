# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The trial of the production holds that a user who comes in IPv6 is seen under their address.

Docker translates a connection to a published port, whose source is kept, when the network the door
receives it by has the family of the connection; in the other family, ``docker-proxy`` accepts it
and opens another from the gateway of the network, and the platform sees every user under that one
address (US-5600, #7414). The network ``door`` of ``compose.prod.yaml`` has both.

Neither the isolated platform nor the loopback can prove it. In ``compose.isolated.yaml`` a relay
stands in front of Caddy, which sees the relay; and ``docker-proxy`` serves the loopback in both
families. So the platform is started again, on its volumes, as an operator starts it —
``compose.prod.yaml``, without the isolation, the services a sign-in goes by alone —, and a client
comes to it from the outside: ``ipv6-client`` (``compose.ipv6.yaml``), a container without a network
of Docker, linked to the host by a pair of virtual interfaces, each end with an address of a
network of its own. It relays the requests of the trial to the address of the host: they enter the
host by an interface that is not the loopback, from an address that is not the host's, as those of a
machine beside it. A sign-in is refused, and Keycloak must write the address of the client in its
event ``LOGIN_ERROR``; without IPv6 on the network of the door, it writes the gateway's.

The step is asked for by ``WATERFALL_TRIAL_IPV6=1``, which the chain sets, and left out otherwise:
making the link asks for root, ``sudo -n ip`` and ``sudo -n nsenter``, which a workstation may not
give without a prompt. The link goes with the container. The platform is not under the slice that
bounds the chain's (``wftools.bounded``): the trial has held it there already.
"""

import re
from collections.abc import Callable, Mapping
from ipaddress import ip_address
from typing import TYPE_CHECKING

from wftools import REPOSITORY
from wftools.productionmetrics import ProductionError, Read, output_of

if TYPE_CHECKING:
    from wftools.restoretest_trial import Run

GUARD = "WATERFALL_TRIAL_IPV6"
COMPOSE = REPOSITORY / "deploy" / "compose"
CLIENT = "ipv6-client"
"""The service of ``compose.ipv6.yaml`` that comes to the platform from the outside."""
SERVED = ("caddy", "front-proxy", CLIENT)
"""What is started: the door, the front, what they wait for — Keycloak among it —, the client."""
HOST_ADDRESS = "fd57:5600::1"
"""The address of the host on the link, which the client relays to (``compose.ipv6.yaml``)."""
CLIENT_ADDRESS = "fd57:5600::2"
"""The address of the client on the link, which Keycloak must write."""
HOST_LINK = "wf-ipv6-host"
CLIENT_LINK = "wf-ipv6-client"
_REFUSED = re.compile(r'type="LOGIN_ERROR".*? ipAddress="([^"]*)"')

type Refuse = Callable[[list[str], str], None]
"""Have the platform of a command of Compose refuse a sign-in, its requests sent to an address."""


def wanted(environment: Mapping[str, str]) -> bool:
    """Tell whether the step is asked for."""
    if environment.get(GUARD) == "1":
        return True
    print(f"  the address of a user in IPv6 is left out ({GUARD})")
    return False


def compose_command(project: str, *, local: bool) -> list[str]:
    """Return the command of Compose on the platform as an operator starts it, and its client."""
    names = ["compose.prod.yaml", *(["compose.prod.local.yaml"] if local else [])]
    files = [word for name in (*names, "compose.ipv6.yaml") for word in ("--file", COMPOSE / name)]
    return ["docker", "compose", "--project-name", project, *map(str, files)]


def link_commands(process: str) -> list[list[str]]:
    """Return the commands that link the host to the network of a process, by its number."""
    ip = ["sudo", "-n", "ip"]
    inside = ["sudo", "-n", "nsenter", "--target", process, "--net", "ip"]
    peer = ["type", "veth", "peer", "name", CLIENT_LINK, "netns", process]
    # nodad: the address is served at once, no other machine being there to hold it already.
    return [
        [*ip, "link", "add", HOST_LINK, *peer],
        [*ip, "address", "add", f"{HOST_ADDRESS}/64", "dev", HOST_LINK, "nodad"],
        [*ip, "link", "set", HOST_LINK, "up"],
        [*inside, "address", "add", f"{CLIENT_ADDRESS}/64", "dev", CLIENT_LINK, "nodad"],
        [*inside, "link", "set", CLIENT_LINK, "up"],
    ]


def check_seen(log: str) -> None:
    """Hold that Keycloak wrote the address of the client in every sign-in it refused."""
    seen = _REFUSED.findall(log)
    if not seen:
        message = "Keycloak wrote no LOGIN_ERROR for the sign-in refused in IPv6"
        raise ProductionError(message)
    if wrong := [address for address in seen if not _is_client(address)]:
        message = (
            f"a user who comes in IPv6 from {CLIENT_ADDRESS} is seen by Keycloak under "
            f"{', '.join(wrong)}: the door does not keep their address"
        )
        raise ProductionError(message)


def _is_client(address: str) -> bool:
    try:
        return ip_address(address) == ip_address(CLIENT_ADDRESS)
    except ValueError:
        return False


def hold(compose: list[str], isolated: list[str], run: Run, read: Read, refuse: Refuse) -> None:
    """Start the platform again as an operator does, and hold the address of a user in IPv6.

    ``compose`` is its command (``compose_command``); ``isolated`` that of the platform the trial
    has held, removed first, its volumes kept.
    """
    if run([*isolated, "--profile", "install", "down"]):
        message = "the isolated platform is not removed"
        raise ProductionError(message)
    failed = True
    try:
        if run([*compose, "up", "--detach", "--wait", "--quiet-pull", *SERVED]):
            message = "the platform does not start again without its isolation"
            raise ProductionError(message)
        container = output_of(read, [*compose, "ps", "--quiet", CLIENT]).strip()
        state = ["docker", "inspect", "--format", "{{.State.Pid}}", container]
        for command in link_commands(output_of(read, state).strip()):
            output_of(read, command)
        refuse(compose, CLIENT_ADDRESS)
        check_seen(output_of(read, [*compose, "logs", "--no-color", "keycloak"]))
        print(f"  Keycloak sees a user who comes in IPv6 under their address, {CLIENT_ADDRESS}")
        failed = False
    finally:
        if failed:
            run([*compose, "logs", "--no-color", "--tail", "200"])
        run([*compose, "down"])
