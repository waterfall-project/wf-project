# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The pod of the test of a restoration waits for its NetworkPolicy first (US-4410, #6263).

A NetworkPolicy binds a pod just created some seconds late, and a test may end in six: the first
init container of the pod of the test, ``confinement``, waits until the PostgreSQL of the
production, which the policy allows, answers as the API of Kubernetes, which it forbids, is
refused, three rounds in a row. Its program, as the chart renders it, is run here against ports of
the loopback, and against a network of the test that answers round by round.
"""

import copy
import errno
import ipaddress
import os
import re
import runpy
import selectors
import socket
import subprocess
import sys
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest
from test_chartrestoretest import (
    PROVIDED_POSTGRES,
    TRUSTED,
    Objects,
    container,
    environment,
    job_of,
    rendered,
)
from test_transport_trial import image_environment

from wftools import chart, chartrestoretest
from wftools.chart import ChartError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

pytestmark = pytest.mark.story("US-2930")


@pytest.fixture(scope="module")
def objects() -> Objects:
    return rendered()


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_the_pod_of_the_test_waits_for_its_policy_before_anything_starts_in_it(
    objects: Objects,
) -> None:
    # [US-4410] #6263: « L'environnement du test n'est joignable par aucun utilisateur » from its
    # first second. The wait comes first, holds nothing, listens on nothing, reads no secret; it
    # is given its bound, restoreTest.confinement, and the PostgreSQL of the production, which
    # must answer as the API of Kubernetes is refused.
    spec = job_of(objects)["spec"]["template"]["spec"]
    first = spec["initContainers"][0]
    assert first["name"] == chartrestoretest.CONFINEMENT
    assert "restartPolicy" not in first
    assert not first.get("volumeMounts")
    assert not first.get("env")
    assert not first.get("envFrom")
    assert not first.get("ports")
    assert first["command"][:2] == ["python3", "-c"]
    shipped = chart.defaults()["restoreTest"]["confinement"]
    assert first["command"][3:] == [str(shipped), "waterfall-postgres", "5432"]
    given = job_of(
        rendered(
            {
                "restoreTest": {"confinement": 5, "egress": {"postgresql": PROVIDED_POSTGRES}},
                "postgresql": {"enabled": False, "host": "db.example.org", "port": 6432},
                "secrets": {"existingSecret": "operator", "values": None},
                "transport": TRUSTED,
            }
        )
    )
    command = given["spec"]["template"]["spec"]["initContainers"][0]["command"]
    assert command[3:] == ["5", "db.example.org", "6432"]


# What proves, for each container of the Job, that nothing of it listens but on the loopback while
# the way in of the pod is not yet bound by its policy (#6289). A container the table does not name
# has no proof, and fails the test: an added one must be given its own.
# Every address of the pod, the one a server binds to listen beyond its loopback.
EVERY = ".".join(["0"] * 4)
LOOPBACK = "127.0.0.1"
SILENT = "runs to its end, holds no port, is no sidecar and says no address to listen on"
# What a container that serves nothing must not say. The form is a refusal on top of the conditions
# that make it silent (no sidecar, no port): no address of all (IPv4, IPv6, bracketed, or the star
# a server takes), and no option of a server that says where to listen. A container that serves is
# not given this proof but its own, which names the one address it accepts.
EVERYWHERE = re.compile(r"(?<![\w.:/-])(?:0\.0\.0\.0|\[?::\]?|\*)(?![\w.:/-])")
SERVES = re.compile(r"--?(?:bind|host|listen|address|addr)\b|\s-[bl]\s")


def values(each: dict[str, Any], name: str) -> list[str]:
    """Return every value the env of a container gives to ``name``, in order."""
    return [str(given.get("value")) for given in each.get("env", []) if given.get("name") == name]


def loopback_proof(each: dict[str, Any]) -> str | None:
    """Return what keeps a container off the other addresses of the pod, or ``None``."""
    name = each["name"]
    command = " ".join(each.get("command", []))
    if each.get("ports") or EVERY in command or EVERY in str(each.get("env", [])):
        return None
    if name in {"confinement", "transport", "password", "restore-test-authority", "restore-test"}:
        if each.get("restartPolicy") or EVERYWHERE.search(command) or SERVES.search(command):
            return None
        return SILENT
    proof: str | None = None
    if name == "postgres":
        # PostgreSQL keeps the last listen_addresses it is given: every one must be the loopback.
        given = re.findall(r"listen_addresses=([^\s'\"]+)", command)
        proof = "listen_addresses=127.0.0.1" if given and set(given) == {LOOPBACK} else None
    elif name == "keycloak":
        hosts = [values(each, h) for h in ("KC_HTTP_HOST", "KC_HTTP_MANAGEMENT_HOST")]
        proof = "KC_HTTP_HOST=127.0.0.1" if hosts == [[LOOPBACK]] * 2 else None
    elif name == "api":
        # The image sets WATERFALL_HOST to every address: the Job must override it, to the loopback.
        given = values(each, "WATERFALL_HOST")
        proof = "WATERFALL_HOST=127.0.0.1" if given and set(given) == {LOOPBACK} else None
    return proof


def unproven(spec: dict[str, Any]) -> list[str]:
    return [
        each["name"]
        for each in [*spec["initContainers"], *spec["containers"]]
        if loopback_proof(each) is None
    ]


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_every_container_of_the_job_of_the_test_listens_on_its_loopback_alone(
    objects: Objects,
) -> None:
    # [US-4410] #6289: « L'environnement du test n'est joignable par aucun utilisateur » before the
    # policy binds the way in: nothing of the pod listens but on 127.0.0.1, each container proved.
    spec = job_of(objects)["spec"]["template"]["spec"]
    assert unproven(spec) == []
    names = [each["name"] for each in [*spec["initContainers"], *spec["containers"]]]
    assert {"confinement", "postgres", "keycloak", "api", "restore-test"} <= set(names)


def beyond_its_loopback(spec: dict[str, Any], how: str) -> None:
    """Change the pod as a later change would: a container added, a port, an address of all."""
    init = {each["name"]: each for each in spec["initContainers"]}
    changes: dict[str, Callable[[], object]] = {
        "added": lambda: spec["initContainers"].append({"name": "added", "command": ["serve"]}),
        "bound-to-all": lambda: spec["initContainers"].append(
            {"name": "password", "command": ["serve", "--bind", EVERY]}
        ),
        "port": lambda: spec["containers"][0].update(ports=[{"containerPort": 9000}]),
        "postgres": lambda: init["postgres"].update(
            command=["sh", "-c", "exec postgres -c listen_addresses=* -c ssl=on"]
        ),
        "keycloak": lambda: init["keycloak"]["env"].append(
            {"name": "KC_HTTP_HOST", "value": EVERY}
        ),
        "api": lambda: init["api"]["env"].append({"name": "WATERFALL_HOST", "value": EVERY}),
        "api-without-it": lambda: init["api"].update(
            env=[each for each in init["api"]["env"] if each["name"] != "WATERFALL_HOST"]
        ),
        "postgres-last": lambda: init["postgres"].update(
            command=[*init["postgres"]["command"], "-c listen_addresses=*"]
        ),
        "bound-to-ipv6": lambda: spec["initContainers"].append(
            {"name": "password", "command": ["serve", "--bind", "::"]}
        ),
        "bound-to-ipv6-bracketed": lambda: spec["initContainers"].append(
            {"name": "password", "command": ["serve", "--bind=[::]:80"]}
        ),
        "bound-to-star": lambda: spec["initContainers"].append(
            {"name": "transport", "command": ["serve", "-l", "*"]}
        ),
        "password-serves": lambda: spec["initContainers"].append(
            {"name": "password", "command": ["serve"], "restartPolicy": "Always"}
        ),
        "tester-serves": lambda: spec["containers"][0].update(restartPolicy="Always"),
    }
    changes[how]()


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_the_job_overrides_the_address_the_image_of_the_api_listens_on(objects: Objects) -> None:
    # [US-4410] #6289: the image of production, which the Job runs, sets WATERFALL_HOST to every
    # address of the container; the API of the test listens on the loopback only if the Job says so.
    spec = job_of(objects)["spec"]["template"]["spec"]
    image = image_environment("production")
    assert ipaddress.ip_address(image["WATERFALL_HOST"]).is_unspecified
    served = {**image, **environment(container(spec, "api"))}
    assert served["WATERFALL_HOST"] == LOOPBACK


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    "how",
    [
        "added",
        "bound-to-all",
        "port",
        "postgres",
        "keycloak",
        "api",
        "api-without-it",
        "postgres-last",
        "bound-to-ipv6",
        "bound-to-ipv6-bracketed",
        "bound-to-star",
        "password-serves",
        "tester-serves",
    ],
)
def test_a_container_added_or_changed_that_listens_beyond_its_loopback_fails_the_proof(
    objects: Objects, how: str
) -> None:
    # [US-4410] #6289: the proof is by container of the Job, not by a list that stops at today's.
    spec = copy.deepcopy(job_of(objects)["spec"]["template"]["spec"])
    beyond_its_loopback(spec, how)
    assert unproven(spec) != []


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize("given", [0, -3, 1.5, "abc", "60", None], ids=repr)
def test_a_bound_of_the_wait_that_is_not_a_whole_second_at_least_stops_the_rendering(
    given: object,
) -> None:
    # [US-4410] #6263: 0, absent or a word would be a bound of 0, the test failing at its first
    # round; the chart does not render rather than plan a test that cannot start.
    with pytest.raises(ChartError, match=r"restoreTest\.confinement: .* 1 at least"):
        rendered({"restoreTest": {"confinement": given}})


def confinement(
    objects: Objects, forbidden: int | None, allowed: int, bound: str
) -> subprocess.CompletedProcess[str]:
    """Run the wait of the pod of the test, as the chart renders it, against ports of the loopback.

    ``forbidden`` stands for the API of Kubernetes: a port that listens is the API reached, as on a
    cluster whose network plugin applies no policy; one that does not, the API refused.
    ``allowed`` stands for the PostgreSQL of the production: a port that listens answers.
    """
    program = job_of(objects)["spec"]["template"]["spec"]["initContainers"][0]["command"][2]
    given = {"PATH": os.environ["PATH"]}
    if forbidden is not None:
        given |= {"KUBERNETES_SERVICE_HOST": "127.0.0.1", "KUBERNETES_SERVICE_PORT": str(forbidden)}
    return subprocess.run(
        [sys.executable, "-c", program, bound, "127.0.0.1", str(allowed)],
        env=given,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def free_port() -> int:
    """Return a port of the loopback on which nothing listens: a connection to it is refused."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        return int(server.getsockname()[1])


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_the_wait_ends_once_the_api_is_refused_as_the_postgresql_answers(objects: Objects) -> None:
    # [US-4410] #6263: both at once, three rounds in a row: the policy binds the way out.
    with socket.create_server(("127.0.0.1", 0)) as production:
        done = confinement(objects, free_port(), production.getsockname()[1], "30")
    assert done.returncode == 0, done.stderr
    assert "the pod of the test is confined after" in done.stdout


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_refusal_of_the_api_while_nothing_allowed_answers_does_not_end_the_wait(
    objects: Objects,
) -> None:
    # [US-4410] #6263: a network not yet up refuses everything; a refusal of the API then proves
    # no policy, and the test does not start.
    done = confinement(objects, free_port(), free_port(), "2")
    assert done.returncode == 1
    assert "not proven after 2 s" in done.stderr
    assert "the PostgreSQL of the production at 127.0.0.1:" in done.stderr
    assert "does not answer" in done.stderr
    assert "confined after" not in done.stdout


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_pod_never_confined_fails_at_the_bound_and_names_the_rules_that_may_let_it_out(
    objects: Objects,
) -> None:
    # [US-4410] #6263: the API stays reached on a network plugin that applies no NetworkPolicy, or
    # when a rule lets the pod reach it — a peer of restoreTest.egress, another policy: the test
    # fails at the bound, rather than run unconfined, and says both.
    with (
        socket.create_server(("127.0.0.1", 0)) as api,
        socket.create_server(("127.0.0.1", 0)) as production,
    ):
        done = confinement(objects, api.getsockname()[1], production.getsockname()[1], "1")
    assert done.returncode == 1
    assert "not confined after 1 s" in done.stderr
    assert "applies no NetworkPolicy" in done.stderr
    assert "a peer of restoreTest.egress whose ipBlock covers its address" in done.stderr
    assert "another NetworkPolicy of the namespace" in done.stderr
    nothing = confinement(objects, None, free_port(), "1")
    assert nothing.returncode == 1
    assert "given no API of Kubernetes" in nothing.stderr


API = ("10.96.0.1", 443)
"""Where the wait finds the API of Kubernetes, which the policy forbids."""
PRODUCTION = ("waterfall-postgres", 5432)
"""Where the wait finds the PostgreSQL of the production, which the policy allows."""
Met = OSError | None
REFUSED = ConnectionRefusedError(errno.ECONNREFUSED, "Connection refused")
DROPPED = TimeoutError("timed out")
UNREACHABLE = OSError(errno.EHOSTUNREACH, "No route to host")
NO_ROUTE = OSError(errno.ENETUNREACH, "Network is unreachable")
UNRESOLVED = socket.gaierror(socket.EAI_NONAME, "Name or service not known")


class Network:
    """The network the wait of the pod of the test meets, one connection after the other.

    Each address meets, in turn, what its list says — an error, or ``None`` for a connection made
    —, the last again and again; the time passes by the pauses of the wait alone.
    """

    def __init__(self, production: list[Met], api: list[Met]) -> None:
        self.met: dict[tuple[str, int], list[Met]] = {
            PRODUCTION: list(production),
            API: list(api),
        }
        self.asked: list[tuple[str, int]] = []
        self.at = 0.0

    def create_connection(self, address: tuple[str, int], timeout: float) -> Network:
        assert timeout > 0
        self.asked.append(address)
        met = self.met[address]
        error = met.pop(0) if len(met) > 1 else met[0]
        if error is not None:
            raise error
        return self

    def close(self) -> None:
        """Close a connection made: nothing to do."""

    def monotonic(self) -> float:
        return self.at

    def sleep(self, seconds: float) -> None:
        self.at += seconds


type Wait = Callable[[Network], str | None]


@pytest.fixture
def wait(objects: Objects, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Wait:
    """Run the wait as the chart renders it on a network of the test; return why it failed, if so.

    Its program, in this process, imports the ``socket`` and the ``time`` of the network; its bound
    is 10 s, its PostgreSQL the chart's.
    """
    command = job_of(objects)["spec"]["template"]["spec"]["initContainers"][0]["command"]
    program = tmp_path / "confinement.py"
    program.write_text(command[2], encoding="utf-8")

    def waited(network: Network) -> str | None:
        monkeypatch.setattr(sys, "argv", [str(program), "10", *command[4:]])
        monkeypatch.setenv("KUBERNETES_SERVICE_HOST", API[0])
        monkeypatch.setenv("KUBERNETES_SERVICE_PORT", str(API[1]))
        connections = SimpleNamespace(create_connection=network.create_connection)
        clock = SimpleNamespace(monotonic=network.monotonic, sleep=network.sleep)
        with monkeypatch.context() as patched:
            patched.setitem(sys.modules, "socket", connections)
            patched.setitem(sys.modules, "time", clock)
            try:
                runpy.run_path(str(program), run_name="__main__")
            except SystemExit as failed:
                return str(failed.code)
        return None

    return waited


def rounds(network: Network) -> int:
    """Return how many rounds the wait asked: each asks the PostgreSQL, then the API."""
    assert network.asked == [PRODUCTION, API] * (len(network.asked) // 2)
    return len(network.asked) // 2


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize("refusal", [REFUSED, DROPPED, UNREACHABLE], ids=["reset", "drop", "host"])
def test_the_wait_ends_after_three_rounds_where_the_api_is_refused_as_a_policy_refuses(
    wait: Wait, refusal: OSError
) -> None:
    # [US-4410] #6263: a policy drops, resets or answers the host unreachable, by its plugin.
    network = Network([None], [refusal])
    assert wait(network) is None
    assert rounds(network) == 3


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    ("production", "api"),
    [
        ([None], [REFUSED, REFUSED, None, REFUSED]),
        ([None, None, UNRESOLVED, None], [REFUSED]),
        ([None], [REFUSED, REFUSED, NO_ROUTE, REFUSED]),
    ],
    ids=["api-reached", "production-unanswered", "no-route"],
)
def test_a_round_that_proves_nothing_starts_the_count_again(
    wait: Wait, production: list[Met], api: list[Met]
) -> None:
    # [US-4410] #6263: two rounds proven, then the API reached — the policy not yet bound —, the
    # PostgreSQL unanswered, or the API failed otherwise than a policy refuses: three rounds in a
    # row are asked again from there, six in all.
    network = Network(production, api)
    assert wait(network) is None
    assert rounds(network) == 6


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    ("production", "api", "said"),
    [
        ([None], [None], "still reaches the API of Kubernetes at 10.96.0.1:443"),
        ([UNRESOLVED], [REFUSED], "at waterfall-postgres:5432, which its NetworkPolicy allows"),
        ([None], [NO_ROUTE], "fails otherwise than a NetworkPolicy refuses"),
    ],
    ids=["api-reached", "production-unanswered", "no-route"],
)
def test_a_wait_never_proven_fails_at_its_bound_and_says_which_failed(
    wait: Wait, production: list[Met], api: list[Met], said: str
) -> None:
    # [US-4410] #6263: the test does not start, rather than hold the copy unconfined.
    network = Network(production, api)
    failed = wait(network)
    assert failed is not None
    assert said in failed
    assert "after 10 s" in failed
    assert network.at > 10


@pytest.mark.story("US-4860")
def test_the_stand_in_listens_on_every_address_and_every_port_of_the_test(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # #6213: the program the stand-in is given, run with sockets that only record.
    program = tmp_path / "stand_in.py"
    program.write_text(chartrestoretest.STAND_IN_LISTEN, encoding="utf-8")
    bound: list[tuple[str, int]] = []

    class Chosen:
        def register(self, fileobj: object, events: int) -> None:
            del fileobj, events

        def select(self) -> list[object]:
            raise StopIteration

    monkeypatch.setattr(socket, "create_server", bound.append)
    monkeypatch.setattr(selectors, "DefaultSelector", Chosen)
    with pytest.raises(StopIteration):
        runpy.run_path(str(program))
    assert [port for _, port in bound] == [5432, 8000, 8080, 9000]
    assert all(ipaddress.IPv4Address(host).is_unspecified for host, _ in bound)


LISTENERS = {
    "api": (chartrestoretest.LISTENING, [8000]),
    "decoy": (chartrestoretest.LISTENS, [5432]),
    "stand-in": (chartrestoretest.STANDS_IN, [5432, 8000, 8080, 9000]),
}
"""The programs that ask a pod whether it listens, and the ports each must try."""


@pytest.mark.story("US-4860")
@pytest.mark.parametrize(
    ("asked", "refused"),
    [(asked, refused) for asked, (_, ports) in LISTENERS.items() for refused in [None, *ports]],
)
def test_a_pod_is_said_to_listen_only_if_every_port_of_its_loopback_accepts(
    asked: str, refused: int | None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # #6213: the program run in the pod, against connections of the test.
    source, ports = LISTENERS[asked]
    program = tmp_path / "listening.py"
    program.write_text(source, encoding="utf-8")
    tried: list[tuple[str, int]] = []

    def connect(address: tuple[str, int], timeout: float) -> SimpleNamespace:
        assert timeout > 0
        tried.append(address)
        if address[1] == refused:
            raise REFUSED
        return SimpleNamespace(close=lambda: None)

    monkeypatch.setattr(socket, "create_connection", connect)
    if refused is None:
        runpy.run_path(str(program))
        assert tried == [(LOOPBACK, port) for port in ports]
    else:
        with pytest.raises(ConnectionRefusedError):
            runpy.run_path(str(program))
        assert tried == [(LOOPBACK, port) for port in ports[: ports.index(refused) + 1]]
