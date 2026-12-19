# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The ports of the door of the platform the trial of the production starts (US-5160, #6768).

The door publishes 80 and 443 of the host. On the runners of the chain, twice (#6768) ``docker
compose up`` failed on ``failed to bind host port 0.0.0.0:443/tcp: address already in use``,
while nothing the job had started before the door — the registry of the trial, on the loopback —
publishes 443: what holds the port is outside the trial. The trial therefore does two things.

- It writes down, just before the door starts, who holds 80 and 443 of the host (``ss -ltnp``,
  and the containers that publish a port), so that the journal of a failure names the holder.
- A port of the door that the operator did not give (``WATERFALL_HTTPS_PORT``,
  ``WATERFALL_HTTP_PORT``) and that the host already holds is replaced by a free port the trial
  picks: the trial reaches the platform at the loopback under its name, with the port in the
  address, and needs no port in particular. A port that is given is kept, held or not.
"""

import errno
import socket
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from wftools.productionmetrics import Read

SOCKETS = ["ss", "--listening", "--tcp", "--numeric", "--processes"]
CONTAINERS = ["docker", "ps", "--format", "{{.Names}}\t{{.Image}}\t{{.Ports}}"]
HTTPS_PORT = 443
HTTP_PORT = 80


def is_report(command: Sequence[str]) -> bool:
    """Tell whether ``command`` is one of those ``holders`` asks, and no command of Compose."""
    return list(command) in (SOCKETS, CONTAINERS)


def is_held(port: int) -> bool:
    """Tell whether something listens on ``port`` of the host, so that the door could not bind it.

    Only "address already in use" counts: a port below 1024 that the user may not bind is not held.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(("", port))
        except OSError as error:
            return error.errno == errno.EADDRINUSE
    return False


def is_free(port: int) -> bool:
    """Tell whether ``port`` is free; the trial asks it of 80 and 443 (``choose``)."""
    return not is_held(port)


def free_port() -> int:
    """Return a port of the host that nothing holds, which the system picks."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("", 0))
        return int(probe.getsockname()[1])


def _ask(read: Read, command: Sequence[str]) -> str:
    try:
        code, said = read(list(command))
    except OSError as error:
        return f"({command[0]} cannot run: {error})"
    return said.strip() if code == 0 else f"({command[0]} exits {code})"


def holders(read: Read, ports: Sequence[int] = (HTTP_PORT, HTTPS_PORT)) -> str:
    """Say who holds ``ports`` of the host: its listening sockets and the containers' ports."""
    marks = tuple(f":{port}" for port in ports)
    sockets = [
        line
        for line in _ask(read, SOCKETS).splitlines()
        if line.startswith("(")
        or any(f"{mark} " in line or line.rstrip().endswith(mark) for mark in marks)
    ]
    containers = _ask(read, CONTAINERS).splitlines()
    lines = [f"  listening on {', '.join(map(str, ports))}:"]
    lines += [f"    {line}" for line in sockets or ["(no socket)"]]
    lines += ["  containers and their published ports:"]
    lines += [f"    {line}" for line in containers or ["(none)"]]
    return "\n".join(lines)


def choose(
    given: Mapping[str, str],
    pick: Callable[[int], bool] | None = None,
    spare: Callable[[], int] | None = None,
) -> tuple[int, int]:
    """Return the ports of HTTPS and HTTP of the door: the given ones, else free ones.

    A port the operator did not give stays its default when nothing holds it.
    """
    free = pick or is_free
    other = spare or free_port
    found: list[int] = []
    for name, default in (("WATERFALL_HTTPS_PORT", HTTPS_PORT), ("WATERFALL_HTTP_PORT", HTTP_PORT)):
        given_port = given.get(name)
        found.append(int(given_port) if given_port else default if free(default) else other())
    return found[0], found[1]
