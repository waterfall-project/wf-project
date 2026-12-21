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

The cause of #6768 is not established (the holder is outside the trial: the image of the runner,
or the host); the report is written on every pass, so that the journal of any pass names it, and
the replacement does not depend on it.

A port is held when the kernel lists it as listening (``/proc/net/tcp``, ``/proc/net/tcp6``), not
when a ``bind`` fails: a user who may not bind below 1024 (the runners of GitHub) gets EACCES
before EADDRINUSE, and would see every port free.
"""

import errno
import secrets
import socket
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

from wftools.productionmetrics import ProductionError

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping, Sequence

    from wftools.productionmetrics import Read

SOCKETS = ["ss", "--listening", "--tcp", "--numeric", "--processes"]
SUDO_LIMIT = "8"
"""The seconds ``ss`` may take under sudo, bounded by ``timeout`` from inside (#6876)."""
SUDO_SOCKETS = ["sudo", "-n", "timeout", SUDO_LIMIT, *SOCKETS]
"""``ss`` as root, without a prompt: the ``sudoers`` of the user must let ``sudo -n`` run
``timeout`` with ``ss`` — not ``ss`` alone, which ``timeout`` hides from it —, else ``sudo`` refuses
and the holder of the port is not named (#7046)."""
TIMED_OUT = 124
"""The exit code of ``timeout`` when it ended its command at the limit."""
CONTAINERS = ["docker", "ps", "--format", "{{.Names}}\t{{.Image}}\t{{.Ports}}"]
HTTPS_PORT = 443
HTTP_PORT = 80
TABLES = (Path("/proc/net/tcp"), Path("/proc/net/tcp6"))
EPHEMERAL = Path("/proc/sys/net/ipv4/ip_local_port_range")
# The ports the trial picks from, outside those the system gives to the connections it opens.
FIRST_PORT = 10000
LAST_PORT = 65535
LISTEN = "0A"
STATE = 3  # the column "st" of the tables
LIMIT = 10.0
"""The seconds ``ss`` and ``docker ps`` may take, killed beyond."""
TRIES = 100


def is_report(command: Sequence[str]) -> bool:
    """Tell whether ``command`` is one of those ``holders`` asks, and no command of Compose."""
    return list(command) in (SOCKETS, SUDO_SOCKETS, CONTAINERS)


def listening(tables: Sequence[Path] | None = None) -> set[int] | None:
    """Return the ports the kernel lists as listening, on any address; None if it cannot be read.

    Any address counts: the door binds every address, which a listener on one of them prevents. A
    line that cannot be read is skipped.

    The tables are those of the network namespace of this process: the detection supposes it is
    the one of the Docker daemon, which publishes the ports of the door. Where the daemon runs
    elsewhere (a remote ``DOCKER_HOST``, a rootless daemon with its own namespace), a port the
    host of the daemon holds is not seen here (#6877).
    """
    found: set[int] = set()
    readable = False
    for table in TABLES if tables is None else tables:
        try:
            lines = table.read_text(encoding="ascii").splitlines()[1:]
        except OSError, ValueError:
            continue
        readable = True
        for line in lines:
            fields = line.split()
            if len(fields) > STATE and fields[STATE] == LISTEN:
                try:
                    found.add(int(fields[1].rpartition(":")[2], 16))
                except ValueError:
                    continue
    return found if readable else None


def is_held(port: int, tables: Sequence[Path] | None = None) -> bool:
    """Tell whether something listens on ``port`` of the host: the door could not bind it.

    As ``listening``, it supposes the namespace of the network of this process is the Docker
    daemon's (#6877).
    """
    ports = listening(tables)
    if ports is not None:
        return port in ports
    # No table to read (no /proc): only "address already in use" tells, as EACCES tells nothing.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(("", port))
        except OSError as error:
            return error.errno == errno.EADDRINUSE
    return False


def _outside_ephemeral(path: Path | None = None) -> list[int]:
    """Return the ports of the range of the trial that the system does not give to connections."""
    try:
        low, high = map(int, (path or EPHEMERAL).read_text(encoding="ascii").split())
    except OSError, ValueError:
        low, high = 32768, 60999
    return [port for port in range(FIRST_PORT, LAST_PORT + 1) if not low <= port <= high]


def free_port(
    avoid: Collection[int] = (),
    tables: Sequence[Path] | None = None,
    ephemeral: Path | None = None,
) -> int:
    """Return a port of the host that nothing holds, outside the ephemeral range, not in ``avoid``.

    A port the system picks (``bind`` on 0) is in the range of the connections it opens, and one of
    them may take it before the door does.
    """
    candidates = _outside_ephemeral(ephemeral)
    for _ in range(TRIES if candidates else 0):
        port = secrets.choice(candidates)
        if port not in avoid and not is_held(port, tables):
            return port
    message = f"no free port in {FIRST_PORT}-{LAST_PORT} for the door of the platform"
    raise ProductionError(message)


def _ask(read: Read, command: Sequence[str]) -> str:
    """Return what ``command`` says, or why it could not: a tool that fails must not stop the trial.

    The real reader (``wftools.production``) bounds each of these commands by ``LIMIT`` seconds, by
    the ``timeout=`` of ``subprocess.run``, which kills the child: a hung ``docker ps`` leaves
    nothing behind (#6876). ``sudo`` is setuid root, which the caller cannot kill: ``ss`` under it
    is bounded from inside by ``timeout`` (``SUDO_SOCKETS``), whose code ``TIMED_OUT`` is a
    limit reached, said as the other (#7046). A ``sudo`` that exits otherwise has refused, or ``ss``
    failed: the report says so, and what its ``sudoers`` must allow.
    """
    try:
        code, said = read(list(command))
    except subprocess.TimeoutExpired:
        return f"({command[0]} gives no answer in {LIMIT:g} s)"
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return f"({command[0]} cannot run: {error})"
    if code == 0:
        return said.strip()
    if list(command) == SUDO_SOCKETS:
        if code == TIMED_OUT:
            return f"({SOCKETS[0]} gives no answer in {SUDO_LIMIT} s)"
        return (
            f"(sudo exits {code}: refused by its sudoers? it must let it run "
            f"`timeout {SUDO_LIMIT} ss` without a password; or ss failed)"
        )
    return f"({command[0]} exits {code})"


def _sockets_of(said: str, marks: tuple[str, ...]) -> list[str]:
    return [
        line
        for line in said.splitlines()
        if line.startswith("(")
        or any(f"{mark} " in line or line.rstrip().endswith(mark) for mark in marks)
    ]


def holders(
    read: Read, ports: Sequence[int] = (HTTP_PORT, HTTPS_PORT), *, root: bool = False
) -> str:
    """Say who holds ``ports`` of the host: its listening sockets and the containers' ports.

    The processes of another user are not named to a user who is not root. ``root`` asks ``sudo -n``
    for them instead: the trial does it when the door fails to start, not before (#6876), so that a
    host where ``sudo`` is configured to log or to ask is not touched by a trial that went well.
    The refusal of ``sudo``, or its absence, is said in the report.
    """
    marks = tuple(f":{port}" for port in ports)
    sockets = _sockets_of(_ask(read, SUDO_SOCKETS if root else SOCKETS), marks)
    containers = _ask(read, CONTAINERS).splitlines()
    lines = [f"  listening on {', '.join(map(str, ports))}{' (as root)' if root else ''}:"]
    lines += [f"    {line}" for line in sockets or ["(no socket)"]]
    lines += ["  containers and their published ports:"]
    lines += [f"    {line}" for line in containers or ["(none)"]]
    return "\n".join(lines)


def choose(
    given: Mapping[str, str],
    held: Callable[[int], bool] | None = None,
    spare: Callable[[Collection[int]], int] | None = None,
) -> tuple[int, int]:
    """Return the ports of HTTPS and HTTP of the door: the given ones, else free ones, all apart.

    A port the operator did not give stays its default when nothing holds it.
    """
    holds = held or is_held
    other = spare or free_port
    names = (("WATERFALL_HTTPS_PORT", HTTPS_PORT), ("WATERFALL_HTTP_PORT", HTTP_PORT))
    taken = {int(value) for name, _ in names if (value := given.get(name))}
    found: list[int] = []
    for name, default in names:
        given_port = given.get(name)
        if given_port:
            found.append(int(given_port))
            continue
        port = default if default not in taken and not holds(default) else other(taken)
        taken.add(port)
        found.append(port)
    return found[0], found[1]
