# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The test of a restoration on the cluster of the trial of the chart (US-2930, WF-EXP-0060).

The chart installed on its own data components (``wftools.charttrial``), the trial plays the test as
the platform plans it under Kubernetes, and holds that its environment is reachable by no one and
does not outlive it:

- the schedule deposits a backup *scheduled*, which the test alone restores — the schedule made due
  as under Compose (``wftools.restoretest_trial``), the CronJob of the scheduler run once by a Job
  of its own —, and the trial waits for it listed verified;
- the scheduler run again makes the Job of the test: its pod is found, its API listening on its
  loopback, and held closed — it declares no port and mounts no token of the cluster, no Service
  selects it;
- the NetworkPolicy that selects the pod of the test by its labels is held on pods of the trial
  that bear them, whatever became of the pod of the test, which may end in seconds (#6146): once
  the policy binds such a pod, a pod of the namespace reaches none of its ports, and it reaches the
  PostgreSQL of the production, not a pod of the namespace that listens on the same port. What the
  trial does not prove is that the pod of the test itself is confined from its first second: a pod
  just created was once seen not yet bound (run 48737666481 of the merge queue), and the test may
  live and end in that window — that remainder is #6263;
- the test ends, and neither its Job nor its pod remains; the production holds a test that
  succeeded, inscribed since the trial began.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, cast

from wftools import chart, restoretest_trial
from wftools.restoration_trial import PATIENCE, PAUSE, Clock, TrialError

TESTER = "app.kubernetes.io/component=restore-test"
"""The label of the pod of the test, which its Job and the NetworkPolicy name."""
PORTS = (5432, 8000, 8080, 9000)
"""The ports of the PostgreSQL, the API and Keycloak of the test, which no one may reach."""
PROBE = (
    "import socket, sys\n"
    "reached = []\n"
    "for port in sys.argv[2:]:\n"
    "    try:\n"
    "        socket.create_connection((sys.argv[1], int(port)), timeout=3).close()\n"
    "        reached.append(port)\n"
    "    except OSError:\n"
    "        pass\n"
    "print('reached:' + ','.join(reached))\n"
)
"""What a pod of the namespace runs against the pod of the test: the ports it reaches."""
LISTENING = "import socket; socket.create_connection(('127.0.0.1', 8000), timeout=3).close()"
"""What the container of the API of the test runs: whether it listens, on its loopback."""
CONFINED = "trial-restore-test-confined"
"""The pod that probes under the NetworkPolicy of the test, bearing the labels of its pod: it
sleeps, is waited for ``Ready``, and is asked into."""
PROBER = "trial-restore-test-prober"
"""A pod of the namespace, under no label of the test, that probes the stand-in: it sleeps, is
waited for ``Ready``, and is asked into, so that a probe asked again creates no pod."""
SLEEP = "import time; time.sleep(3600)"
"""What a pod that probes runs: nothing, for as long as the trial lasts."""
POLICY_DELAY = 60.0
"""How long, in seconds, the trial asks again a probe the NetworkPolicy should close.

Observed: in run 48737666481 of the merge queue, a pod under the labels of the test, created and
probing at once, reached the decoy. Chosen, not measured: no measure yet says how long the policy
takes to bind a pod just created (#6263); ``applied`` prints it when it is not at once, which is the
measure to come. ``PATIENCE`` is that of a backup, not of a policy: it would stretch a real leak
over ten minutes per probe.
"""
DECOY = "trial-restore-test-decoy"
"""A pod of the namespace that listens on the port of PostgreSQL, where the test may not go."""
LISTEN = (
    "import socket\n"
    "server = socket.create_server(('0.0.0.0', 5432))\n"
    "while True:\n"
    "    server.accept()[0].close()\n"
)
"""What the decoy runs: it accepts every connection on the port of PostgreSQL."""
LISTENS = "import socket; socket.create_connection(('127.0.0.1', 5432), timeout=3).close()"
"""Whether the decoy listens, asked inside it."""
TESTED = (
    "SELECT succeeded FROM restore_test WHERE finished_at >= '{since}' "
    "ORDER BY finished_at DESC LIMIT 1"
)
"""Whether the latest test inscribed since an instant succeeded: ``t``."""
STAND_IN = "trial-restore-test-standin"
"""A pod under the labels of the test that listens on its ports, which the trial probes."""
STAND_IN_LISTEN = (
    "import selectors, socket\n"
    "chosen = selectors.DefaultSelector()\n"
    f"for port in {PORTS!r}:\n"
    "    chosen.register(socket.create_server(('0.0.0.0', port)), selectors.EVENT_READ)\n"
    "while True:\n"
    "    for key, _ in chosen.select():\n"
    "        key.fileobj.accept()[0].close()\n"
)
"""What the stand-in runs: it accepts every connection on the ports of the test."""
STANDS_IN = (
    "import socket\n"
    f"for port in {PORTS!r}:\n"
    "    socket.create_connection(('127.0.0.1', port), timeout=3).close()\n"
)
"""Whether the stand-in listens on all of them, asked inside it."""
TEST_PATIENCE = 2400.0
"""How long, in seconds, the test may take on the cluster: a restoration, Keycloak and the API."""

Read = Callable[[list[str]], tuple[int, str]]


def _output(read: Read, command: list[str], what: str) -> str:
    code, output = read(command)
    if code != 0:
        message = f"{what} failed ({code})"
        raise TrialError(message)
    return output.strip()


def _labels(pod: Mapping[str, Any]) -> str:
    """Return the labels the policy selects the pod of the test by, as ``--labels`` takes them."""
    return ",".join(
        f"{key}={value}"
        for key, value in sorted(pod["metadata"].get("labels", {}).items())
        if key.startswith("app.kubernetes.io/")
    )


def selected(selector: Mapping[str, str], labels: Mapping[str, str]) -> bool:
    """Tell whether a selector of a Service selects a pod of these labels; an empty one, none."""
    return bool(selector) and all(labels.get(key) == value for key, value in selector.items())


def check_closed(pod: Mapping[str, Any], services: list[Mapping[str, Any]]) -> None:
    """Hold that the pod of the test declares no port, mounts no token, no Service selects it."""
    spec = cast("dict[str, Any]", pod["spec"])
    every = [*spec.get("initContainers", []), *spec["containers"]]
    declared = [each["name"] for each in every if each.get("ports")]
    if declared:
        message = f"the containers {', '.join(declared)} of the test declare ports"
        raise TrialError(message)
    if spec.get("automountServiceAccountToken") is not False or spec.get("hostNetwork"):
        message = "the pod of the test mounts a token of the cluster, or is on the node's network"
        raise TrialError(message)
    labels = cast("dict[str, str]", pod["metadata"].get("labels", {}))
    selecting = [
        each["metadata"]["name"]
        for each in services
        if selected(each.get("spec", {}).get("selector") or {}, labels)
    ]
    if selecting:
        message = f"the Services {', '.join(selecting)} select the pod of the test"
        raise TrialError(message)


def reached(said: str) -> list[str]:
    """Read the ports the probe reached, from what it printed."""
    for line in said.splitlines():
        if line.startswith("reached:"):
            return [port for port in line.removeprefix("reached:").split(",") if port]
    message = f"the probe said nothing of the ports it reached: {said!r}"
    raise TrialError(message)


@dataclass(frozen=True, slots=True)
class RestoreTestTrial:
    """The test of a restoration on the chart installed: ``kubectl`` on its namespace.

    ``image`` is the image the probe runs, one the cluster holds.
    """

    kubectl: list[str]
    read: Read
    image: str
    clock: Clock = field(default_factory=Clock)

    def sql(self, statement: str) -> list[str]:
        """Return the command that runs a statement on the database of Waterfall, as postgres."""
        return [
            *self.kubectl,
            "exec",
            f"statefulset/{chart.RELEASE}-postgres",
            "--",
            "psql",
            "--username=postgres",
            "--dbname=waterfall",
            "--no-psqlrc",
            "--tuples-only",
            "--no-align",
            f"--command={statement}",
        ]

    def schedule(self, name: str) -> list[list[str]]:
        """Return the commands that run the CronJob of the scheduler once, and wait for its end."""
        return [
            [*self.kubectl, "create", "job", name, f"--from=cronjob/{chart.RELEASE}-scheduler"],
            [*self.kubectl, "wait", "--for=condition=complete", f"job/{name}", "--timeout=5m"],
        ]

    def hold(self) -> None:
        """Have the platform plan the test and hold its environment closed, then gone."""
        since = _output(self.read, self.sql(restoretest_trial.NOW), "reading the instant")
        restoretest_trial.deposited_backup(
            self.sql, self.schedule("trial-schedule-backup"), self.read, self.clock
        )
        decoy = self.decoy()
        try:
            for command in self.schedule("trial-schedule-restore-test"):
                _output(self.read, command, "the schedule of the test")
            pod = self.running()
            # Both hold the policy on pods of their own under the labels of the test, whatever
            # became of the pod of the test, which may have ended in seconds (#6146), and which
            # they do not prove confined from its first second (#6263).
            self.unreachable(pod)
            self.confined(pod, decoy)
        finally:
            self.delete()
        services = _output(
            self.read, [*self.kubectl, "get", "services", "--output", "json"], "list the Services"
        )
        check_closed(pod, json.loads(services)["items"])
        print("  the pod of the test declares no port, mounts no token, no Service selects it")
        self.gone()
        tested = _output(
            self.read, self.sql(TESTED.format(since=since)), "read the tests of a restoration"
        )
        if tested != "t":
            message = "the production holds no test of a restoration that succeeded since the trial"
            raise TrialError(message)
        print("  the production inscribed the test, which succeeded")

    def delete(self) -> None:
        """Delete the pods of the trial at once, so that a trial played again may make them anew.

        None of them handles SIGTERM, which PID 1 ignores: deleted with grace, each would hold its
        name thirty seconds, and a trial played again would fail on ``AlreadyExists``. Forced, the
        name is free at once; the pods hold nothing to save.
        """
        for name in (DECOY, STAND_IN, PROBER, CONFINED):
            self.read(
                [
                    *self.kubectl,
                    "delete",
                    "pod",
                    name,
                    "--grace-period=0",
                    "--force",
                    "--wait=false",
                    "--ignore-not-found",
                ]
            )

    def started(self, name: str, labels: str | None, program: str) -> None:
        """Start a pod of the trial that runs a program in Python, under the labels given if any."""
        _output(
            self.read,
            [
                *self.kubectl,
                "run",
                name,
                f"--image={self.image}",
                *([f"--labels={labels}"] if labels is not None else []),
                "--restart=Never",
                "--command",
                "--",
                "python3",
                "-c",
                program,
            ],
            f"start {name}",
        )

    def ready(self, name: str) -> None:
        """Wait for a pod of the trial to be ``Ready``, its image pulled, within ``PATIENCE``."""
        _output(
            self.read,
            [
                *self.kubectl,
                "wait",
                "--for=condition=Ready",
                f"pod/{name}",
                f"--timeout={PATIENCE:.0f}s",
            ],
            f"wait for {name}",
        )

    def pods(self) -> list[dict[str, Any]]:
        """Return the pods of the test there are."""
        listing = _output(
            self.read,
            [*self.kubectl, "get", "pods", "--selector", TESTER, "--output", "json"],
            "list the pods of the test",
        )
        return cast("list[dict[str, Any]]", json.loads(listing)["items"])

    def running(self) -> dict[str, Any]:
        """Wait for the pod of the test to run its API, or to have ended well; return the pod.

        A test that lasts seconds is over before it is looked at: a pod that succeeded is taken,
        not asked into (nothing runs in it), its labels and its spec being all that is read.
        """
        deadline = self.clock.now() + TEST_PATIENCE
        while self.clock.now() < deadline:
            for pod in self.pods():
                name = pod["metadata"]["name"]
                probe = [*self.kubectl, "exec", name, "-c", "api", "--", "python3", "-c", LISTENING]
                phase = pod.get("status", {}).get("phase")
                if phase == "Succeeded":
                    print(f"  the scheduler made the Job of the test; {name} has ended well")
                    return pod
                if phase == "Running" and self.read(probe)[0] == 0:
                    print(f"  the scheduler made the Job of the test; {name} runs its API")
                    return pod
            self.clock.pause(PAUSE)
        message = f"no pod of the test ran its API in {TEST_PATIENCE:.0f} s"
        raise TrialError(message)

    def decoy(self) -> str:
        """Start a pod of the namespace listening on the port of PostgreSQL; return its address."""
        self.started(DECOY, None, LISTEN)
        deadline = self.clock.now() + PATIENCE
        while self.clock.now() < deadline:
            if self.read([*self.kubectl, "exec", DECOY, "--", "python3", "-c", LISTENS])[0] == 0:
                found = _output(
                    self.read,
                    [*self.kubectl, "get", "pod", DECOY, "--output", "jsonpath={.status.podIP}"],
                    "read the address of the decoy",
                )
                print(f"  a decoy of the namespace listens on 5432 at {found}")
                return found
            self.clock.pause(PAUSE)
        message = f"the decoy did not listen in {PATIENCE:.0f} s"
        raise TrialError(message)

    def applied[T](self, probe: Callable[[], T], held: Callable[[T], bool], what: str) -> T:
        """Probe until what the policy should make holds, within ``POLICY_DELAY``; return the last.

        What holds, holds of the pod probed once the policy binds it — not of the pod of the test,
        which may have lived and ended before (#6263). Observed: a pod just created reached what
        the policy closes (run 48737666481). Hypothesis, #6263: the CNI of kind binds a new pod
        some moments late. A probe that does not hold is therefore asked again, and the caller
        fails if it still does not at the end.
        """
        begun = self.clock.now()
        deadline = begun + POLICY_DELAY
        while not held(found := probe()) and self.clock.now() < deadline:
            self.clock.pause(PAUSE)
        if held(found) and (late := self.clock.now() - begun) >= PAUSE:
            print(f"  {what}: held after {late:.0f} s")
        return found

    def confined(self, pod: Mapping[str, Any], decoy: str) -> None:
        """Hold that a pod under the policy of the test reaches the PostgreSQL, and not the decoy.

        Both on the same port: the NetworkPolicy lets the test out to the pods it names alone. The
        probe runs in a pod of its own that bears the labels the policy selects, not in the pod of
        the test, which may have ended by the time it is probed (137 on a fast workstation, #6146).
        It proves that the policy confines a pod of the test's labels once it binds it
        (``applied``), not that the pod of the test is confined from its first second (#6263).
        Both are asked again together: the PostgreSQL too, lest a probe that fails while the policy
        is being applied be taken for a policy that shuts the production out.
        """
        self.started(CONFINED, _labels(pod), SLEEP)
        self.ready(CONFINED)

        def probe(address: str) -> list[str]:
            command = [
                *self.kubectl,
                "exec",
                CONFINED,
                "--",
                "python3",
                "-c",
                PROBE,
                address,
                "5432",
            ]
            return reached(_output(self.read, command, "probe from a pod of the test's labels"))

        escaped, production = self.applied(
            lambda: (probe(decoy), probe(f"{chart.RELEASE}-postgres")),
            lambda found: not found[0] and found[1] == ["5432"],
            "the confinement of a pod of the test's labels",
        )
        if escaped:
            message = (
                "a pod of the test's labels reaches a pod of the namespace the policy does not name"
            )
            raise TrialError(message)
        if production != ["5432"]:
            message = "a pod of the test's labels does not reach the PostgreSQL of the production"
            raise TrialError(message)
        print(
            "  a pod of the test's labels reaches the PostgreSQL of the production, not the decoy"
        )

    def unreachable(self, pod: Mapping[str, Any]) -> None:
        """Hold that a pod of the namespace reaches none of the ports of a pod of the test's labels.

        The policy selects by labels, in as out, not by how long a pod lives: the test may end in
        seconds (#6146), and a port unreached where no one listens proves nothing. A stand-in under
        the labels of the test listens on every interface on the ports of the test, and a pod of
        the namespace without them probes it: if it reaches none, the policy closed them. It proves
        that the policy closes a pod of the test's labels once it binds it (``applied``), not that
        the pod of the test is closed from its first second (#6263).
        """
        self.started(STAND_IN, _labels(pod), STAND_IN_LISTEN)
        self.started(PROBER, None, SLEEP)
        self.ready(PROBER)
        deadline = self.clock.now() + PATIENCE
        listens = [*self.kubectl, "exec", STAND_IN, "--", "python3", "-c", STANDS_IN]
        while self.read(listens)[0] != 0:
            if self.clock.now() >= deadline:
                message = f"the stand-in of the test did not listen in {PATIENCE:.0f} s"
                raise TrialError(message)
            self.clock.pause(PAUSE)
        address = _output(
            self.read,
            [*self.kubectl, "get", "pod", STAND_IN, "--output", "jsonpath={.status.podIP}"],
            "read the address of the stand-in",
        )
        probe = [
            *self.kubectl,
            "exec",
            PROBER,
            "--",
            "python3",
            "-c",
            PROBE,
            address,
            *(str(port) for port in PORTS),
        ]
        found = self.applied(
            lambda: reached(_output(self.read, probe, "probe the stand-in of the test")),
            lambda found: not found,
            "the closing of a pod of the test's labels",
        )
        if found:
            message = f"a pod of the namespace reaches the ports {', '.join(found)} of the test"
            raise TrialError(message)
        print(f"  a pod of the namespace reaches none of the ports {PORTS} of a pod of the test")

    def gone(self) -> None:
        """Wait for the Job of the test and its pod to be deleted once the test has ended."""
        deadline = self.clock.now() + TEST_PATIENCE + PATIENCE
        while self.clock.now() < deadline:
            left = _output(
                self.read,
                [*self.kubectl, "get", "jobs,pods", "--selector", TESTER, "--output", "name"],
                "list the Job and the pod of the test",
            )
            if not left:
                print("  neither the Job of the test nor its pod remains")
                return
            self.clock.pause(PAUSE)
        message = "the Job of the test or its pod remains after the test"
        raise TrialError(message)
