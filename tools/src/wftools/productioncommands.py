# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the trial of the production runs its commands (US-0430).

``wftools.production`` runs a command to its end, reads what another says, or gives a third what it
reads on its standard input, each on the environment the platform is started with. A test gives
functions of its own in their place.
"""

import subprocess
import sys
from typing import TYPE_CHECKING

from wftools import REPOSITORY, productionport
from wftools.restoretest_trial import GRACE

if TYPE_CHECKING:
    from collections.abc import Mapping

    from wftools.productionmetrics import Read
    from wftools.restoration_trial import Ask
    from wftools.restoretest_trial import Run


def runner(environment: Mapping[str, str]) -> Run:
    """Return the function that runs a command, bounded by its ``limit`` if it has one."""

    def run(command: list[str], limit: float | None = None) -> int:
        with subprocess.Popen(command, cwd=REPOSITORY, env=dict(environment)) as process:
            try:
                return process.wait(timeout=limit)
            except subprocess.TimeoutExpired:
                # TERM, not KILL: the script removes its platform in a trap. ``command`` is
                # ``env ... sh script``, and ``env`` executes: the process is the shell itself.
                process.terminate()
                try:
                    process.wait(timeout=GRACE)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                raise

    return run


def reader(environment: Mapping[str, str]) -> Read:
    """Return the function that runs a command and reads what it says; the reports are bounded."""

    def read(command: list[str]) -> tuple[int, str]:
        # The report of the holders of the ports is bounded, its child killed beyond (#6876).
        limit = productionport.LIMIT if productionport.is_report(command) else None
        done = subprocess.run(
            command,
            cwd=REPOSITORY,
            env=dict(environment),
            capture_output=True,
            text=True,
            check=False,
            timeout=limit,
        )
        if done.returncode != 0:
            print(done.stderr, file=sys.stderr)
        return done.returncode, done.stdout

    return read


def asker(environment: Mapping[str, str]) -> Ask:
    """Return the function that runs a command with what it is given on its standard input."""

    def ask(command: list[str], given: str) -> tuple[int, str]:
        done = subprocess.run(
            command,
            cwd=REPOSITORY,
            env=dict(environment),
            input=given,
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            print(done.stderr, file=sys.stderr)
        return done.returncode, done.stdout

    return ask
