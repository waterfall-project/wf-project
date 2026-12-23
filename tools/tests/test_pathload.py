# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The measure beside the paths against the service: what it reads, and that it fails nothing."""

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from wftools import REPOSITORY, pathload

pytestmark = pytest.mark.story("US-5360")


def test_processors_used_are_summed_by_name_since_the_sample_before() -> None:
    """[US-5360] #7271: two processes of a name add up; one born meanwhile counts whole."""
    said = pathload.busy_by_name(
        {1: 100, 2: 50}, {1: ("node", 300), 2: ("python", 90), 3: ("node", 200)}, 2.0, 100
    )

    assert said == "all=2.2 node=2.0 python=0.2"


def test_a_sample_of_the_runner_reads_proc(tmp_path: Path) -> None:
    """[US-5360] #7271: the stalls of the interval, the memory and the busiest processes."""
    (tmp_path / "pressure").mkdir()
    for resource in ("cpu", "io", "memory"):
        (tmp_path / "pressure" / resource).write_text("some avg10=0.00 total=5\n")
    (tmp_path / "loadavg").write_text("3.50 2.00 1.00 4/500 42\n")
    (tmp_path / "stat").write_text("cpu 1 2\nprocs_running 6\nprocs_blocked 1\n")
    (tmp_path / "meminfo").write_text(
        "MemAvailable: 2048000 kB\nSwapTotal: 1024 kB\nSwapFree: 1024 kB\n"
    )
    (tmp_path / "7").mkdir()
    (tmp_path / "7" / "stat").write_text("7 (next server (v1)) S " + "0 " * 10 + "3 4 0\n")

    host = pathload.Host(tmp_path)
    said = host.sample()

    assert "load=3.50 running=6 blocked=1 available=2000MB swapped=0MB" in said
    assert "cpu.some=0% io.some=0% memory.some=0%" in said
    assert "cores: all=0.0" in said


def test_connections_opened_are_counted_from_the_sample_before(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """[US-5360] #7271: the pool that opens anew shows in `opened`."""
    answers = iter(["260|12|100|service idle:12", "260|20|140|service active:20"])

    def answer(command: tuple[str, ...], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 0, next(answers) + "\n", "")

    monkeypatch.setattr(subprocess, "run", answer)
    database = pathload.Database("postgres")

    assert re.fullmatch(r"pg \d+ms total=12/260 opened=- \| service idle:12", database.sample())
    assert "total=20/260 opened=40 | service active:20" in database.sample()


def test_a_database_that_does_not_answer_is_said(monkeypatch: pytest.MonkeyPatch) -> None:
    """[US-5360] #7271: the sample that does not come back is the instant searched."""

    def hang(command: tuple[str, ...], **_: object) -> None:
        raise subprocess.TimeoutExpired(command, 6)

    monkeypatch.setattr(subprocess, "run", hang)

    assert pathload.Database("postgres").sample() == "pg no answer within 5s"


def test_a_sample_that_raises_does_not_end_the_samples(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """[US-5360] #7271: the measure says its own failure and goes on."""
    ended = threading.Event()
    taken: list[int] = []

    def sample() -> str:
        taken.append(1)
        if len(taken) == 2:
            ended.set()
        message = "boom"
        raise OSError(message)

    pathload.repeat(sample, 0.0, ended)

    assert capsys.readouterr().out.count("sample failed: OSError") == 2


def test_the_exit_code_is_the_commands_and_the_measure_fails_nothing(tmp_path: Path) -> None:
    """[US-5360] #7271: with no container that answers, the command still decides the outcome."""
    (tmp_path / "docker").write_text("#!/bin/sh\nexit 1\n")
    (tmp_path / "docker").chmod(0o755)
    environment = {
        **os.environ,
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "E2E_SERVICE_DATABASE": "none",
    }

    done = subprocess.run(
        (sys.executable, "-m", "wftools.pathload", "--", "sh", "-c", "exit 3"),
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert done.returncode == 3
    assert "measure incomplete: CalledProcessError" in done.stdout


def test_a_runner_without_pressure_leaves_the_database_watched(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """[US-5360] #7271: the sample of the host that cannot start does not take the other with it."""
    ended = threading.Event()
    host = pathload.Host

    def answer(command: tuple[str, ...], **_: object) -> subprocess.CompletedProcess[str]:
        if command[1] == "exec":
            ended.set()
            return subprocess.CompletedProcess(command, 0, "260|12|100|service idle:12\n", "")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(subprocess, "run", answer)
    monkeypatch.setattr(pathload, "Host", lambda: host(tmp_path))
    monkeypatch.setattr(pathload, "PG_EVERY", 0.01)

    (database,) = pathload.watch(ended, "postgres")
    database.join(timeout=30)

    said = capsys.readouterr().out
    assert "measure incomplete: FileNotFoundError" in said
    assert "total=12/260 opened=- | service idle:12" in said


def test_a_stop_sent_to_the_measure_reaches_the_command(tmp_path: Path) -> None:
    """[US-5360] #7271: a SIGTERM of the measure is passed on, and the exit code follows."""
    ready = tmp_path / "ready"
    # Ready once the file is closed, then asleep in slices (#5887).
    script = (
        "import signal, sys, time\n"
        "signal.signal(signal.SIGTERM, lambda *_: sys.exit(7))\n"
        f"open({str(ready)!r}, 'w').close()\n"
        "end = time.monotonic() + 60\n"
        "while time.monotonic() < end:\n"
        "    time.sleep(0.05)\n"
    )
    environment = {k: v for k, v in os.environ.items() if k != "E2E_SERVICE_DATABASE"}
    run = subprocess.Popen(
        (sys.executable, "-m", "wftools.pathload", "--", sys.executable, "-c", script),
        env=environment,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert run.stdout is not None
        # The measure says its first line once its own handler is set: a stop sent before would
        # end it instead of being passed on.
        assert "processors" in run.stdout.readline()
        deadline = time.monotonic() + 30
        while not ready.exists():
            assert time.monotonic() < deadline, "the command never said it was ready"
            time.sleep(0.02)
        run.send_signal(signal.SIGTERM)
        run.communicate(timeout=30)
    finally:
        run.kill()
        run.wait()

    assert run.returncode == 7


def test_the_command_is_not_given_the_environment_of_the_tools() -> None:
    """[US-5360] #7271: neither VIRTUAL_ENV nor the directory of the tools first in PATH."""
    own = str(Path(sys.executable).parent)
    environment = {
        **{k: v for k, v in os.environ.items() if k != "E2E_SERVICE_DATABASE"},
        "VIRTUAL_ENV": str(Path(own).parent),
        "PATH": f"{own}{os.pathsep}{os.environ['PATH']}",
    }
    script = (
        "import json, os; print(json.dumps([os.environ.get('VIRTUAL_ENV'), os.environ['PATH']]))"
    )

    done = subprocess.run(
        (sys.executable, "-m", "wftools.pathload", "--", sys.executable, "-c", script),
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )

    (given,) = [line for line in done.stdout.splitlines() if not line.startswith("load ")]
    virtual, path = json.loads(given)
    assert virtual is None
    assert own not in path.split(os.pathsep)
    assert path.split(os.pathsep) == [p for p in os.environ["PATH"].split(os.pathsep) if p != own]


@pytest.mark.parametrize(("given", "watched"), [([], False), (["E2E_LOAD=1"], True)])
def test_the_paths_are_watched_when_e2e_load_is_set(given: list[str], watched: bool) -> None:
    """[US-5360] #7271: the chain sets E2E_LOAD; a workstation plays the paths as before."""
    # WATERFALL_RUNTIME_DIR, the guard of the tests, would hide the register of the slots.
    dropped = {"E2E_LOAD", "MAKEFLAGS", "MAKELEVEL", "TESTS", "SHARD", "WATERFALL_RUNTIME_DIR"}
    environment = {k: v for k, v in os.environ.items() if k not in dropped}
    done = subprocess.run(
        ("make", "-n", "--no-print-directory", "e2e-service", "TESTS=x", *given),
        cwd=REPOSITORY,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )
    workflow = (REPOSITORY / ".github" / "workflows" / "service.yml").read_text(encoding="utf-8")

    (played,) = [line for line in done.stdout.splitlines() if "playwright test" in line]
    assert ("wftools.pathload -- pnpm exec" in played) is watched
    assert 'E2E_LOAD: "1"' in workflow
