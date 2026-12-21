# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The password of Redis is not in the command line of its process (US-5110, #4479).

Usage: ``python -m wftools.rediscommand <container>``, the password in ``WATERFALL_REDIS_PASSWORD``.

Under both Compose files and in the chart, the shell of the container gives the password to the
server on its standard input — a here-document it expands itself, which ``redis-server -`` reads as
its configuration —, then gives way to it: the server is process 1, and no argument of any process
holds the password, which a host account would read with ``ps``. Each platform is asked, once
started, the command line of process 1 of its Redis, ``/proc/1/cmdline``: the trial of the
production (``wftools.production``) under ``compose.prod.yaml``, the trial of the chart
(``wftools.charttrial``) on kind and k3s, and ``make e2e-service`` under ``compose.service.yaml``,
by this command. Each fails if the password is there, or if process 1 is not the server.

Redis rewrites its own title once started (``redis-server *:6379``), which hides its arguments
from that file whatever they were: the line read proves what runs, not what was given. What was
given is held by ``tools/tests/test_rediscommand.py``, which runs the command of each platform under
a shell, a stand-in server in its place, and reads its arguments and its input.
"""

import os
import subprocess
import sys
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from wftools.productionmetrics import ProductionError, output_of

if TYPE_CHECKING:
    from collections.abc import Mapping

    from wftools.productionmetrics import Read

TOOL = "wftools.rediscommand"
COMMAND_LINE = "/proc/1/cmdline"
"""The arguments of process 1 of the container, separated by NUL, as ``ps`` reads them."""
SERVER = "redis-server"
VARIABLE = "WATERFALL_REDIS_PASSWORD"
"""The variable that holds the password of Redis, in the environment and in the secrets drawn."""
DEPLOYMENT = "deployment/waterfall-redis"
"""The Redis of the chart, under the release of the trials."""


def check_hidden(command_line: str, password: str) -> None:
    """Hold that process 1 is the server, and that its command line does not hold the password."""
    if not password:
        message = f"no password of Redis to look for ({VARIABLE})"
        raise ProductionError(message)
    words = command_line.replace("\0", " ").split()
    if not words or PurePosixPath(words[0]).name != SERVER:
        message = f"process 1 of Redis is not {SERVER}: {words[0] if words else 'nothing'}"
        raise ProductionError(message)
    if password in command_line:
        message = f"the password of Redis is in the command line of its process ({COMMAND_LINE})"
        raise ProductionError(message)


def hold_compose(read: Read, compose: list[str], secrets: Mapping[str, str]) -> None:
    """Hold it of the Redis of a platform of Compose, its password among ``secrets``."""
    hold(read, [*compose, "exec", "-T", "redis", "cat", COMMAND_LINE], secrets.get(VARIABLE, ""))


def hold_cluster(read: Read, kubectl: list[str], secrets: Mapping[str, str]) -> None:
    """Hold it of the Redis of the chart, its password among ``secrets``."""
    hold(read, [*kubectl, "exec", DEPLOYMENT, "--", "cat", COMMAND_LINE], secrets.get(VARIABLE, ""))


def hold(read: Read, command: list[str], password: str) -> None:
    """Read the command line of Redis by ``command``, and hold that it hides the password."""
    check_hidden(output_of(read, command), password)
    print(f"  the command line of Redis, {SERVER}, does not hold its password", flush=True)


def _read(command: list[str]) -> tuple[int, str]:
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    return done.returncode, done.stdout


def main(arguments: list[str] | None = None, environment: Mapping[str, str] | None = None) -> int:
    """Hold that the container of Redis named hides its password; 1 when it does not."""
    words = sys.argv[1:] if arguments is None else arguments
    given = os.environ if environment is None else environment
    if len(words) != 1 or not words[0]:
        print(f"usage: python -m {TOOL} <container>", file=sys.stderr)
        return 2
    try:
        hold(_read, ["docker", "exec", words[0], "cat", COMMAND_LINE], given.get(VARIABLE, ""))
    except ProductionError as error:
        print(f"{TOOL}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
