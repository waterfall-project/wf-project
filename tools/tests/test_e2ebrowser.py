# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The server of the browser that `make e2e-service` starts in the work image (US-1910, #3010).

The lines of the Makefile that start it (`e2e-browser`) run here, under the shell make uses, with a
stand-in for the server in place of the image: it records its path and its pid, answers any request,
ignores SIGINT as a server in a container does, and stops on SIGTERM; it writes its record aside
and renames it, so that a record that exists is whole. What is held: the paths know a path drawn at
each run, the port must be free, a server that dies ends the wait at once, and a shell interrupted
stops the server. Whatever a test started is stopped at its end, even when it failed.
That Playwright's `run-server` takes `--path` is seen against the real cli.js where the front's
node_modules holds it (a test declared unexecuted otherwise), and not by the others.
The pull of the image by service.yml, which tries again on a registry that does not answer and not
on one that refuses, is played the same way, with a stand-in for Docker.
"""

import contextlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from wftools import REPOSITORY, e2eimage

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

STAND_IN = """
import http.server, os, signal, sys, time
args = sys.argv
signal.signal(signal.SIGINT, signal.SIG_IGN)
signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
port = int(args[args.index("--port") + 1])
record = os.environ["STAND_IN_RECORD"]
path = "/" + os.environ["E2E_BROWSER_PATH"]
open(record + ".tmp", "w").write(f"{os.getpid()} {path}")
open(record + ".argv", "w").write(" ".join(args))
os.replace(record + ".tmp", record)
time.sleep(float(os.environ.get("STAND_IN_DELAY", "0")))
http.server.HTTPServer(("127.0.0.1", port), http.server.SimpleHTTPRequestHandler).serve_forever()
"""
LINES = re.compile(
    r"^(E2E_BROWSER_PORT|e2e-port-free|e2e-run-server|e2e-browser) \??=.*$", re.MULTILINE
)
PROBE = """{lines}
E2E_IMAGE = image
probe: ; @cd . && {{ $(e2e-browser) $(COMMAND); }}
"""


def environment_of_a_server(**given: str) -> dict[str, str]:
    """Return the environment of a play of e2e-run-server: of a version, only what is given.

    The code reads E2E_RELEASE_*: those a shell exports would turn any play into one of a version.
    """
    inherited = {
        name: value for name, value in os.environ.items() if not name.startswith("E2E_RELEASE_")
    }
    return {**inherited, **given}


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class Probe:
    """The lines of the Makefile that start the server, played by make in a temporary directory."""

    def __init__(self, directory: Path) -> None:
        self.record = directory / "record"
        stand_in = directory / "stand_in.py"
        stand_in.write_text(STAND_IN, encoding="utf-8")
        lines = "\n".join(match.group(0) for match in LINES.finditer(self.text()))
        (directory / "probe.mk").write_text(PROBE.format(lines=lines), encoding="utf-8")
        self.directory = directory
        self.stand_in = f"{sys.executable} {stand_in}"
        self.port = free_port()
        self.runs: list[subprocess.Popen[str]] = []

    @staticmethod
    def text() -> str:
        return (REPOSITORY / "Makefile").read_text(encoding="utf-8")

    def start(
        self, command: str, *, server: str | None = None, delay: int = 0
    ) -> subprocess.Popen[str]:
        environment = {
            **os.environ,
            "STAND_IN_RECORD": str(self.record),
            "STAND_IN_DELAY": str(delay),
        }
        run = subprocess.Popen(
            [
                "make",
                "--no-print-directory",
                "-f",
                str(self.directory / "probe.mk"),
                f"e2e-in-image={server or self.stand_in}",
                f"E2E_BROWSER_PORT={self.port}",
                f"COMMAND={command}",
                "probe",
            ],
            cwd=self.directory,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        self.runs.append(run)
        return run

    def stop(self) -> None:
        """Kill the process group of every run `start` launched, ended or not.

        The signal goes out even when `make` has finished: the stand-in it
        started can outlive it in the same group. Aiming at the group of a
        `make` already waited for is safe, as the group number stays reserved
        while any member lives. Every group is killed first, then every run is
        drained within a bound, so a process that left the group holding a
        pipe fails instead of blocking, and one timeout does not leave the
        later runs undrained. The first timeout is raised at the end.
        """
        for run in self.runs:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(run.pid, signal.SIGKILL)
        failure: subprocess.TimeoutExpired | None = None
        for run in self.runs:
            try:
                run.communicate(timeout=10)
            except subprocess.TimeoutExpired as error:
                failure = failure or error
        if failure is not None:
            raise failure

    def served(self) -> tuple[int, str]:
        pid, path = self.record.read_text(encoding="utf-8").split()
        return int(pid), path


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def wait_until(condition: Callable[[], bool], seconds: float = 20) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return False


@pytest.fixture
def probe(tmp_path: Path) -> Iterator[Probe]:
    """Give the probe, then stop and await its processes, even when the test failed."""
    probe = Probe(tmp_path)
    yield probe
    probe.stop()


def test_the_paths_connect_to_the_path_the_server_was_given_and_the_server_stops(
    probe: Probe,
) -> None:
    """The endpoint carries a path drawn at each run, and the server stops with the shell."""
    first = probe.start('echo "$$PW_TEST_CONNECT_WS_ENDPOINT"')
    out, _ = first.communicate(timeout=60)
    pid, path = probe.served()
    assert first.returncode == 0
    assert re.fullmatch(r"/[0-9a-f]{32}", path)
    assert out.strip() == f"ws://127.0.0.1:{probe.port}{path}"
    assert wait_until(lambda: not alive(pid))
    second = probe.start("true")
    second.communicate(timeout=60)
    assert probe.served()[1] != path


@pytest.mark.story("US-5150")
def test_the_path_is_given_by_the_environment_and_in_no_argument(probe: Probe) -> None:
    """#5336: the arguments of the command, which `ps` shows, hold no path; the environment does."""
    run = probe.start("true")
    run.communicate(timeout=60)
    _, path = probe.served()
    arguments = Path(f"{probe.record}.argv").read_text(encoding="utf-8")
    assert re.fullmatch(r"/[0-9a-f]{32}", path)
    assert path not in arguments


@pytest.mark.story("US-5150")
def test_node_hands_the_path_to_playwrights_command_line_and_not_to_its_own_arguments(
    tmp_path: Path,
) -> None:
    """The code of the Makefile, played by Node against a stand-in of Playwright's cli.js."""
    node = shutil.which("node")
    assert node is not None, "Node is the chain's"
    cli = tmp_path / "node_modules" / "@playwright" / "test" / "cli.js"
    cli.parent.mkdir(parents=True)
    cli.write_text(
        "const fs = require('fs');"
        " fs.writeFileSync('seen.json', JSON.stringify({argv: process.argv.slice(1),"
        " started: fs.readFileSync('/proc/self/cmdline', 'utf8').split('\\0')}));",
        encoding="utf-8",
    )
    code = re.search(r"^e2e-run-server = (.*)$", Probe.text(), re.MULTILINE)
    assert code is not None
    drawn = "0123456789abcdef0123456789abcdef"
    subprocess.run(
        [node, "-e", code.group(1), "run-server", "--host", "127.0.0.1", "--port", "1", "--unsafe"],
        cwd=tmp_path,
        env=environment_of_a_server(E2E_BROWSER_PATH=drawn),
        check=True,
        timeout=60,
    )
    seen = json.loads((tmp_path / "seen.json").read_text(encoding="utf-8"))
    assert seen["argv"] == [
        "cli",
        "run-server",
        "--host",
        "127.0.0.1",
        "--port",
        "1",
        "--unsafe",
        "--path",
        f"/{drawn}",
    ]
    assert drawn not in " ".join(seen["started"])


@pytest.mark.story("US-5530")
@pytest.mark.parametrize("part", ["release", "service"])
def test_the_server_resolves_the_door_of_a_version_where_the_browser_does_and_no_other_name(
    tmp_path: Path, part: str
) -> None:
    """#7342: `context.request` leaves from this server, whose system may not know the name.

    The code of the Makefile, played by Node against a stand-in of Playwright's cli.js that asks for
    names as Playwright does. `.invalid` is resolved nowhere (RFC 2606).
    """
    node = shutil.which("node")
    assert node is not None, "Node is the chain's"
    cli = tmp_path / "node_modules" / "@playwright" / "test" / "cli.js"
    cli.parent.mkdir(parents=True)
    cli.write_text(
        "const { lookup } = require('dns').promises;"
        " const asked = (name) => lookup(name, { all: true, family: 4 })"
        ".then(([found]) => found.address, (error) => error.code);"
        " Promise.all(['door.invalid', 'other.door.invalid'].map(asked))"
        ".then((found) => console.log(JSON.stringify(found)));",
        encoding="utf-8",
    )
    (tmp_path / "e2e").symlink_to(REPOSITORY / "frontend" / "e2e")
    code = re.search(r"^e2e-run-server = (.*)$", Probe.text(), re.MULTILINE)
    assert code is not None
    door = {"E2E_RELEASE_DOMAIN": "door.invalid", "E2E_RELEASE_RESOLVE": "127.0.0.1"}
    # The image is given them by name (wftools.e2eimage).
    assert e2eimage.passed_names(door) == sorted(door)
    run = subprocess.run(
        [node, "-e", code.group(1), "run-server"],
        cwd=tmp_path,
        env=environment_of_a_server(
            E2E_BROWSER_PATH="drawn", **(door if part == "release" else {})
        ),
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    found = "127.0.0.1" if part == "release" else "ENOTFOUND"
    assert json.loads(run.stdout) == [found, "ENOTFOUND"]


@pytest.mark.story("US-5530")
def test_a_release_variable_of_the_shell_is_left_out_and_a_given_one_is_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#7380: a shell that exports E2E_RELEASE_* turns no play into one of a version."""
    monkeypatch.setenv("E2E_RELEASE_DOMAIN", "door.invalid")
    assert "E2E_RELEASE_DOMAIN" not in environment_of_a_server()
    assert environment_of_a_server(E2E_RELEASE_DOMAIN="x")["E2E_RELEASE_DOMAIN"] == "x"


PLAYWRIGHT = REPOSITORY / "frontend" / "node_modules" / "@playwright" / "test" / "cli.js"


def listening(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


def upgrade_status(port: int, path: str) -> str:
    """Return the status line that a WebSocket handshake at `path` is answered with."""
    request = (
        f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
        "Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
        "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n"
    )
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.sendall(request.encode())
        return connection.recv(1024).decode(errors="replace").split("\r\n", 1)[0]


@pytest.mark.story("US-5150")
@pytest.mark.unexecuted("skipped where the front's dependencies are not installed")
@pytest.mark.skipif(
    not PLAYWRIGHT.is_file() or shutil.which("node") is None,
    reason="Playwright is not installed in frontend/, or Node is not on the PATH",
)
def test_the_real_playwright_serves_at_the_path_the_makefiles_code_hands_it() -> None:
    """The code of the Makefile, played by Node against Playwright's own cli.js (`run-server`)."""
    node = shutil.which("node")
    assert node is not None, "Node is the chain's"
    code = re.search(r"^e2e-run-server = (.*)$", Probe.text(), re.MULTILINE)
    assert code is not None
    drawn = "0123456789abcdef0123456789abcdef"
    port = free_port()
    flags = ["--host", "127.0.0.1", "--port", str(port), "--unsafe"]
    server = subprocess.Popen(
        [node, "-e", code.group(1), "run-server", *flags],
        cwd=PLAYWRIGHT.parents[3],
        env=environment_of_a_server(E2E_BROWSER_PATH=drawn),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        # #7051: a port that answers is the server's only while the server runs: another process
        # may take the port between its draw and Node's listening, and the server then dies.
        assert wait_until(lambda: server.poll() is not None or listening(port), 60)
        assert server.poll() is None, "the server stopped: its command line was refused"
        assert " 101 " in upgrade_status(port, f"/{drawn}")
        assert " 101 " not in upgrade_status(port, "/")
        assert server.poll() is None, "the server stopped while it was asked"
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(server.pid, signal.SIGKILL)
        server.wait(timeout=10)


def test_a_port_already_taken_stops_before_the_server_starts(probe: Probe) -> None:
    """A server already on the port is not waited for as ours."""
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", probe.port))
        taken.listen()
        run = probe.start("true")
        _, err = run.communicate(timeout=60)
    assert run.returncode != 0
    assert f"port {probe.port} is taken" in err
    assert not probe.record.exists()


def test_a_server_that_dies_ends_the_wait_without_the_two_minutes(probe: Probe) -> None:
    """The wait stops at the death of the server, whose command here ends at once."""
    started = time.monotonic()
    run = probe.start("true", server="false")
    run.communicate(timeout=60)
    assert run.returncode != 0
    assert time.monotonic() - started < 30


def test_an_interrupted_shell_stops_the_server(probe: Probe) -> None:
    """SIGINT, as Ctrl-C sends it to the whole group, leaves no server on the port."""
    run = probe.start("sleep 300")
    assert wait_until(probe.record.exists)
    pid, _ = probe.served()
    assert alive(pid)
    time.sleep(1)  # the shell has gone on to its command
    os.killpg(run.pid, signal.SIGINT)
    run.communicate(timeout=60)
    assert run.returncode != 0
    assert wait_until(lambda: not alive(pid))


def test_a_shell_interrupted_during_the_wait_stops_the_server_at_once(probe: Probe) -> None:
    """The server starts late: Ctrl-C in the wait must not wait for the wait to end."""
    run = probe.start("true", delay=60)
    assert wait_until(probe.record.exists)
    pid, _ = probe.served()
    time.sleep(1)  # the shell is in its wait, the server not yet listening
    interrupted = time.monotonic()
    os.killpg(run.pid, signal.SIGINT)
    run.communicate(timeout=60)
    assert run.returncode != 0
    assert wait_until(lambda: not alive(pid), seconds=10)
    assert time.monotonic() - interrupted < 10


PULL_ERRORS = [
    ("denied: permission_denied: read_package", 1),
    ("manifest unknown: manifest unknown", 1),
    ("Error response from daemon: not found", 1),
    ("Get https://ghcr.io/v2/: net/http: TLS handshake timeout", 4),
]


def pull_step() -> dict[str, Any]:
    workflow = yaml.safe_load(
        (REPOSITORY / ".github/workflows/service.yml").read_text(encoding="utf-8")
    )
    return next(
        step for step in workflow["jobs"]["paths"]["steps"] if "docker pull" in step.get("run", "")
    )


def play_pull(tmp_path: Path, docker: str, bound: str | None = None) -> tuple[Any, int, float]:
    """Play the step of the pull against a fake ``docker``; return its result, attempts, seconds."""
    step = pull_step()
    bin_directory = tmp_path / "bin"
    bin_directory.mkdir()
    count = tmp_path / "count"
    (bin_directory / "docker").write_text(
        f"#!/bin/sh\necho x >> {count}\n{docker}", encoding="utf-8"
    )
    # The pause between two attempts is skipped; any other sleep is the real one.
    (bin_directory / "sleep").write_text(
        '#!/bin/sh\n[ "$1" = 20 ] && exit 0\nexec /bin/sleep "$@"\n', encoding="utf-8"
    )
    for fake in bin_directory.iterdir():
        fake.chmod(0o755)
    started = time.monotonic()
    result = subprocess.run(
        ["bash", "-e", "-c", step["run"]],
        env={
            "PATH": f"{bin_directory}:{os.environ['PATH']}",
            "RUNNER_TEMP": str(tmp_path),
            "E2E_IMAGE": "ghcr.io/x/e2e@sha256:0",
            "PULL_BOUND": bound or str(step["env"]["PULL_BOUND"]),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    attempts = len(count.read_text(encoding="utf-8").split()) if count.exists() else 0
    return result, attempts, time.monotonic() - started


@pytest.mark.parametrize(("message", "attempts"), PULL_ERRORS)
def test_the_pull_of_the_work_image_tries_again_on_a_silence_and_not_on_a_refusal(
    tmp_path: Path, message: str, attempts: int
) -> None:
    """A registry that denies the image or does not hold it ends the step at the first attempt."""
    result, count, _ = play_pull(tmp_path, f'echo "{message}" >&2\nexit 1\n')
    assert result.returncode == 1
    assert count == attempts


@pytest.mark.story("US-5150")
def test_a_client_that_hangs_is_stopped_at_the_bound_and_said_so_at_each_attempt(
    tmp_path: Path,
) -> None:
    """#5237: ``timeout`` bounds an attempt, which says ``within`` and starts the next (124)."""
    result, count, seconds = play_pull(tmp_path, "exec /bin/sleep 30\n", bound="1")
    assert result.returncode == 1
    assert count == 4
    assert seconds < 25
    for attempt in (1, 2, 3, 4):
        assert (
            f"did not give ghcr.io/x/e2e@sha256:0 within 1 s at attempt {attempt}" in result.stderr
        )


@pytest.mark.story("US-5150")
def test_a_client_that_ignores_the_stop_and_is_killed_is_said_within_the_bound_too(
    tmp_path: Path,
) -> None:
    """#5236: the kill ten seconds later gives 137, not 124: the attempt is said as one expired."""
    docker = (
        'if [ "$(wc -l < ' + str(tmp_path / "count") + ')" -ge 2 ]; then exit 0; fi\n'
        "trap '' TERM\nwhile :; do /bin/sleep 0.2; done\n"
    )
    result, count, seconds = play_pull(tmp_path, docker, bound="1")
    assert result.returncode == 0
    assert count == 2
    assert seconds > 10
    assert "did not give ghcr.io/x/e2e@sha256:0 within 1 s at attempt 1" in result.stderr


@pytest.mark.story("US-5150")
def test_a_resolution_of_keycloak_killed_after_the_stop_is_said_within_the_bound(
    tmp_path: Path,
) -> None:
    """Criterion 5: the kill gives 137, not 124; the warm-up of Keycloak says ``within`` too."""
    text = (REPOSITORY / "deploy/keycloak/Dockerfile").read_text(encoding="utf-8")
    pattern = r"^RUN (mkdir -p src/main/java.*?)^COPY extension/src"
    block = re.search(pattern, text, re.MULTILINE | re.DOTALL)
    assert block is not None
    bin_directory = tmp_path / "bin"
    bin_directory.mkdir()
    # The fake `timeout` is a stop that was ignored: it ends the attempt with 137.
    (bin_directory / "timeout").write_text("#!/bin/sh\nexit 137\n", encoding="utf-8")
    (bin_directory / "sleep").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    for fake in bin_directory.iterdir():
        fake.chmod(0o755)
    work = tmp_path / "work"
    work.mkdir()
    result = subprocess.run(
        ["sh", "-e", "-c", block.group(1)],
        cwd=work,
        env={"PATH": f"{bin_directory}:{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    for attempt in (1, 2, 3):
        assert (
            f"Maven Central did not give the dependencies within 240 s at attempt {attempt}"
            in result.stderr
        )
