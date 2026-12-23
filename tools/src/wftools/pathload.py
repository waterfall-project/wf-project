# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The load of the runner and the connections to PostgreSQL, printed while the paths play (#7271).

Usage: ``python -m wftools.pathload -- <command>…``.

In the chain, the database of the service platform refused connections for an instant (#7271): the
API gave up after its two seconds, and nothing said what the runner or PostgreSQL were doing. This
plays the command, and beside it prints in the log of the job, on lines that open with ``load`` and
the time in UTC:

- ``host``, every two seconds, from ``/proc``: the load, the processors busy, by the name of the
  processes too, the tasks running and blocked, the share of the interval lost to the processor,
  the disks and the memory (pressure stall information), and the memory available;
- ``pg``, every five seconds, when ``E2E_SERVICE_DATABASE`` names the container of PostgreSQL: the
  time the sample took, the connections against ``max_connections``, those opened since the sample
  before, and their number by user, application, address and state — never a text of a statement.

A sample that does not come back within its bound says so, with its time: the instant searched.
Nothing here fails the command, holds it once it ended, or stays behind: the samples run in threads
of this process, and every program they start is bounded.
"""

import os
import signal
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

PROC = Path("/proc")

HOST_EVERY = 2.0
PG_EVERY = 5.0
PG_BOUND = 5.0
"""The seconds a sample of PostgreSQL may take, inside its container as outside it."""

NAMES = 6
"""The names of processes a sample of the host keeps, the busiest first."""

FAILURES = (OSError, ValueError, LookupError, subprocess.SubprocessError)
"""What a sample that cannot be read raises; another error ends its thread, never the command."""

QUERY = """
SELECT current_setting('max_connections'),
  (SELECT count(*) FROM pg_stat_activity WHERE backend_type = 'client backend'),
  (SELECT coalesce(sum(sessions), 0) FROM pg_stat_database),
  (SELECT string_agg(line, '; ' ORDER BY line) FROM (
    SELECT concat_ws(' ', coalesce(usename, '-'), nullif(application_name, ''),
      coalesce(host(client_addr), 'local'), coalesce(state, 'starting'),
      wait_event_type) || ':' || count(*) AS line
    FROM pg_stat_activity
    WHERE backend_type = 'client backend' AND pid <> pg_backend_pid()
    GROUP BY usename, application_name, client_addr, state, wait_event_type) AS counted)
"""


def say(line: str) -> None:
    """Print a line of the measure, with the time in UTC, at once."""
    stamp = datetime.now(UTC).strftime("%H:%M:%S.%f")[:-3]
    print(f"load {stamp}Z {line}", flush=True)


def busy_by_name(
    before: Mapping[int, int], processes: Mapping[int, tuple[str, int]], seconds: float, hertz: int
) -> str:
    """Say the processors used since ``before``, in all then by process name, the busiest first."""
    used: dict[str, int] = {}
    for pid, (name, ticks) in processes.items():
        used[name] = used.get(name, 0) + max(ticks - before.get(pid, 0), 0)
    busiest = sorted(used.items(), key=lambda each: -each[1])[:NAMES]
    named = [f"{name}={ticks / hertz / seconds:.1f}" for name, ticks in busiest if ticks]
    return " ".join([f"all={sum(used.values()) / hertz / seconds:.1f}", *named])


def read_processes(proc: Path = PROC) -> dict[int, tuple[str, int]]:
    """Give the name and the ticks of processor of every process, containers' included."""
    found: dict[int, tuple[str, int]] = {}
    for stat in proc.glob("[0-9]*/stat"):
        try:
            text = stat.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue  # The process ended meanwhile.
        head, _, tail = text.rpartition(")")
        fields = tail.split()
        name = head.partition("(")[2].replace(" ", "_")
        found[int(stat.parent.name)] = (name, int(fields[11]) + int(fields[12]))
    return found


def stalled(proc: Path = PROC) -> dict[str, int]:
    """Give the microseconds lost so far to each resource, by pressure stall information."""
    totals: dict[str, int] = {}
    for resource in ("cpu", "io", "memory"):
        for line in (proc / "pressure" / resource).read_text(encoding="utf-8").splitlines():
            kind, *values = line.split()
            totals[f"{resource}.{kind}"] = int(values[-1].removeprefix("total="))
    return totals


class Host:
    """The samples of the runner, each against the one before."""

    def __init__(self, proc: Path = PROC) -> None:
        self.proc = proc
        self.at = time.monotonic()
        self.stalls = stalled(proc)
        self.ticks = {pid: ticks for pid, (_, ticks) in read_processes(proc).items()}

    def sample(self) -> str:
        """Say what the runner did since the sample before."""
        now = time.monotonic()
        seconds = max(now - self.at, 0.001)
        stalls = stalled(self.proc)
        processes = read_processes(self.proc)
        load = (self.proc / "loadavg").read_text(encoding="utf-8").split()
        counts = dict(
            line.split(maxsplit=1)
            for line in (self.proc / "stat").read_text(encoding="utf-8").splitlines()
        )
        memory = {
            name: int(value.split()[0]) // 1024
            for name, _, value in (
                line.partition(":")
                for line in (self.proc / "meminfo").read_text(encoding="utf-8").splitlines()
            )
        }
        lost = " ".join(
            f"{name}={(total - self.stalls.get(name, 0)) / seconds / 10_000:.0f}%"
            for name, total in stalls.items()
            if name != "cpu.full"
        )
        hertz = os.sysconf("SC_CLK_TCK")
        busy = busy_by_name(self.ticks, processes, seconds, hertz)
        line = (
            f"host after={seconds:.1f}s load={load[0]} running={counts['procs_running']}"
            f" blocked={counts['procs_blocked']} available={memory['MemAvailable']}MB"
            f" swapped={memory['SwapTotal'] - memory['SwapFree']}MB lost: {lost} cores: {busy}"
        )
        self.at, self.stalls = now, stalls
        self.ticks = {pid: ticks for pid, (_, ticks) in processes.items()}
        return line


class Database:
    """The samples of PostgreSQL, asked by ``psql`` in its container."""

    def __init__(self, container: str) -> None:
        self.container = container
        self.sessions: int | None = None

    def sample(self) -> str:
        """Say the connections PostgreSQL holds, or that it did not say within the bound."""
        command = (
            *("docker", "exec", self.container, "timeout", str(PG_BOUND)),
            *("psql", "--no-psqlrc", "--host=127.0.0.1", "--username=waterfall"),
            *("--dbname=waterfall", "--tuples-only", "--no-align", "--field-separator=|"),
            *("--command", QUERY),
        )
        started = time.monotonic()
        try:
            done = subprocess.run(
                command, capture_output=True, text=True, timeout=PG_BOUND + 1, check=False
            )
        except subprocess.TimeoutExpired:
            return f"pg no answer within {PG_BOUND:.0f}s"
        took = (time.monotonic() - started) * 1000
        if done.returncode != 0:
            return f"pg no answer, exit {done.returncode} after {took:.0f}ms"
        maximum, total, sessions, counted = done.stdout.strip().split("|", 3)
        opened = "-" if self.sessions is None else str(int(sessions) - self.sessions)
        self.sessions = int(sessions)
        return f"pg {took:.0f}ms total={total}/{maximum} opened={opened} | {counted}"


def addresses() -> str:
    """Name the containers that run and their addresses, to read those of the samples."""
    listed = subprocess.run(
        ("docker", "ps", "--quiet"), capture_output=True, text=True, timeout=10, check=True
    ).stdout.split()
    template = "{{.Name}}{{range .NetworkSettings.Networks}} {{.IPAddress}}{{end}}"
    described = subprocess.run(
        ("docker", "inspect", "--format", template, *listed),
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    ).stdout.splitlines()
    return "containers " + ", ".join(each.lstrip("/") for each in described)


def repeat(sample: Callable[[], str], every: float, ended: threading.Event) -> None:
    """Print a sample every ``every`` seconds until ``ended``; a failed one is said, not raised."""
    while not ended.wait(every):
        try:
            say(sample())
        except FAILURES as error:
            say(f"sample failed: {type(error).__name__}")


def watch(ended: threading.Event, container: str | None) -> list[threading.Thread]:
    """Start the threads of the samples; each one that cannot be read is said, and left out."""
    threads: list[threading.Thread] = []
    try:
        say(f"processors {os.cpu_count()}")
        threads.append(threading.Thread(target=repeat, args=(Host().sample, HOST_EVERY, ended)))
    except FAILURES as error:
        say(f"measure incomplete: {type(error).__name__}")
    if container:
        database = Database(container)
        threads.append(threading.Thread(target=repeat, args=(database.sample, PG_EVERY, ended)))
    for thread in threads:
        thread.start()
    if container:
        try:
            say(addresses())
        except FAILURES as error:
            say(f"measure incomplete: {type(error).__name__}")
    return threads


def play(command: Sequence[str], environment: Mapping[str, str]) -> int:
    """Play the command beside the samples and give its exit code, as a shell would."""
    # `uv run` puts the environment of the tools first in PATH: the command is not given it.
    own = str(Path(sys.executable).parent)
    path = os.pathsep.join(p for p in environment.get("PATH", "").split(os.pathsep) if p != own)
    given = {name: value for name, value in environment.items() if name != "VIRTUAL_ENV"}
    ended = threading.Event()
    threads: list[threading.Thread] = []
    with subprocess.Popen(command, env={**given, "PATH": path}) as child:
        # The terminal interrupts the command too; a stop sent to this process alone is passed on.
        signal.signal(signal.SIGINT, lambda _number, _frame: None)
        signal.signal(signal.SIGTERM, lambda number, _frame: child.send_signal(number))
        try:
            threads = watch(ended, environment.get("E2E_SERVICE_DATABASE"))
            child.wait()
        finally:
            ended.set()
    for thread in threads:
        if thread.is_alive():
            thread.join()
    return child.returncode if child.returncode >= 0 else 128 - child.returncode


def main(arguments: Sequence[str]) -> int:
    """Play the command given after ``--``."""
    if arguments[:1] != ["--"] or not arguments[1:]:
        print("usage: python -m wftools.pathload -- <command>…", file=sys.stderr)
        return 2
    return play(arguments[1:], os.environ)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
