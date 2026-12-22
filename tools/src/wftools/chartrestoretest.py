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
  PostgreSQL of the production, not a pod of the namespace that listens on the same port;
- a pod just created is bound some seconds late (#6263; up to 3 s out, 12 s in, in run 48753699296
  of the merge queue), and a test may end in six: the pod of the test waits for its policy first,
  by its first init container, ``confinement``. What the trial holds of it is narrower than the
  pod of the test confined from its first second, which may end in seconds and cannot be probed
  from: on kind, the status of the pod the scheduler made says that ``confinement`` is its first
  init container and that it ended with 0 — what it printed is shown when the pod is still there
  to be read; on kind and on k3s alike, since it is the network plugin's, a pod of the trial under
  the labels of the test, which runs that very container as the Job describes it — its program
  and its arguments —, then connects at once, reaches the PostgreSQL and not the decoy
  (``confined_at_start``). A witness, the same pod without the wait, is shown and not held: on a
  plugin that binds a new pod at once, it reaches no decoy either;
- the test ends, and neither its Job nor its pod remains; the production holds a test that
  succeeded, inscribed since the trial began.
"""

import json
import re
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


def listening(address: str, *ports: int) -> str:
    """Give the program that fails unless every port of the address accepts a connection."""
    return (
        "import socket\n"
        f"for port in {ports!r}:\n"
        f"    socket.create_connection(({address!r}, port), timeout=3).close()\n"
    )


LOOPBACK = "127.0.0.1"
LISTENING = listening(LOOPBACK, 8000)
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

Measured (#6263): a pod just created under the labels of the test is bound up to 12 s late in,
3 s out, in run 48753699296 of the merge queue (``applied`` prints it), and 1 to 3 s out, 2 s in,
on kind and on k3s on a workstation: 60 s leaves five times the worst seen. ``PATIENCE`` is that
of a backup, not of a policy: it would stretch a real leak over ten minutes per probe.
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
LISTENS = listening(LOOPBACK, 5432)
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
STANDS_IN = listening(LOOPBACK, *PORTS)
"""Whether the stand-in listens on all of them, asked inside it."""
CONFINEMENT = "confinement"
"""The first init container of the pod of the test: it waits for the policy to bind the pod."""
FIRST_SECOND = "trial-restore-test-first-second"
"""A pod under the labels of the test, whose one init container is the test's ``CONFINEMENT``, and
whose container, at its first second, connects to the decoy, then to the PostgreSQL of the
production."""
AT_ONCE = (
    "import socket, sys\n"
    "reached = []\n"
    "for host in sys.argv[1:]:\n"
    "    try:\n"
    "        socket.create_connection((host, 5432), timeout=3).close()\n"
    "        reached.append(host)\n"
    "    except OSError:\n"
    "        pass\n"
    "print('reached:' + ','.join(reached))\n"
)
"""What the container of ``FIRST_SECOND`` runs as it starts: the hosts it reaches on 5432."""
WITNESS = "trial-restore-test-witness"
"""``FIRST_SECOND`` without the wait: what it reaches at its first second is shown, not held."""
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


def check_confined_first(pod: Mapping[str, Any]) -> None:
    """Hold that the pod of the test ran its wait first, and that the wait ended well (#6263).

    By its spec and its status alone: its first init container is ``CONFINEMENT``, which ended
    with 0, the pod listed having its API listening, or having ended, so that every init container
    before the test has run. That the wait proved the policy bound is what its exit says, by the
    program ``confined_at_start`` runs in a pod of the trial; this pod is not probed itself.
    """
    spec = cast("dict[str, Any]", pod["spec"])
    first = spec.get("initContainers", [{}])[0].get("name")
    if first != CONFINEMENT:
        message = f"the first init container of the pod of the test is {first}, not {CONFINEMENT}"
        raise TrialError(message)
    statuses = cast("list[dict[str, Any]]", pod.get("status", {}).get("initContainerStatuses", []))
    ended = [
        each.get("state", {}).get("terminated", {}).get("exitCode")
        for each in statuses
        if each.get("name") == CONFINEMENT
    ]
    if ended != [0]:
        message = f"the container {CONFINEMENT} of the pod of the test did not end well: {ended}"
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
        try:
            decoy = self.decoy()
            for command in self.schedule("trial-schedule-restore-test"):
                _output(self.read, command, "the schedule of the test")
            pod = self.running()
            self.said(pod)
            # Both hold the policy on pods of their own under the labels of the test, whatever
            # became of the pod of the test, which may have ended in seconds (#6146); what is held
            # of its first second is in ``check_confined_first`` and ``confined_at_start`` (#6263).
            self.unreachable(pod)
            self.confined(pod, decoy)
        finally:
            self.delete()
        services = _output(
            self.read, [*self.kubectl, "get", "services", "--output", "json"], "list the Services"
        )
        check_closed(pod, json.loads(services)["items"])
        print("  the pod of the test declares no port, mounts no token, no Service selects it")
        check_confined_first(pod)
        print(f"  the pod of the test ran {CONFINEMENT} first, and it ended well")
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
        for name in (DECOY, STAND_IN, PROBER, CONFINED, FIRST_SECOND, WITNESS):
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

        One that is deleted before it is looked at (``ttlSecondsAfterFinished: 0``), failed or not,
        is never listed: the trial fails at once when neither the Job of the test nor a pod of it
        remains, rather than waiting ``TEST_PATIENCE`` (#6214). The scheduler makes the Job before
        its own Job completes, which ``hold`` waits for: a Job there with no pod yet is a pod not
        yet made, waited for.

        So a schedule that made no Job — its creation refused once — fails the trial here at once,
        saying so (« the schedule made none »): a failure meant (#6214), the next periodic schedule
        is not waited for.
        """
        deadline = self.clock.now() + TEST_PATIENCE
        while self.clock.now() < deadline:
            pods = self.pods()
            # Asked after the pods, so that a pod made meanwhile is told apart from one gone.
            if not pods and not self.left():
                message = (
                    "neither the Job of the test nor a pod of it remains: it ended and was"
                    " deleted before the trial saw its pod, or the schedule made none"
                )
                raise TrialError(message)
            for pod in pods:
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

    def said(self, pod: Mapping[str, Any]) -> None:
        """Show what the wait of the pod of the test printed, if the pod is still there to be read.

        Shown, not held: the Job is deleted as soon as the test ends (``ttlSecondsAfterFinished:
        0``), which may be before its log is asked.
        """
        name = pod["metadata"]["name"]
        code, output = self.read([*self.kubectl, "logs", name, "-c", CONFINEMENT])
        if code == 0 and output.strip():
            print(f"  {name}, {CONFINEMENT}: {output.strip()}")
        elif code == 0:
            print(f"  {name}, {CONFINEMENT} printed nothing")
        elif re.search(rf'pods? "{re.escape(name)}" not found', output):
            # The pod, not its container: kubectl says `container "confinement" not found in pod`
            # for a pod that lacks one, which is a failure to read, shown with its output.
            print(f"  {name} was gone before what its {CONFINEMENT} printed could be read")
        else:
            reason = output.strip()
            print(f"  {name}: kubectl could not read what its {CONFINEMENT} printed: {reason}")

    def address(self, name: str) -> str:
        """Return the address of a pod of the trial; fail on none, a probe of which reaches none."""
        found = _output(
            self.read,
            [*self.kubectl, "get", "pod", name, "--output", "jsonpath={.status.podIP}"],
            f"read the address of {name}",
        )
        if not found:
            message = f"the pod {name} has no address, so no probe of it would prove anything"
            raise TrialError(message)
        return found

    def decoy(self) -> str:
        """Start a pod of the namespace listening on the port of PostgreSQL; return its address."""
        self.started(DECOY, None, LISTEN)
        deadline = self.clock.now() + PATIENCE
        while self.clock.now() < deadline:
            if self.read([*self.kubectl, "exec", DECOY, "--", "python3", "-c", LISTENS])[0] == 0:
                found = self.address(DECOY)
                print(f"  a decoy of the namespace listens on 5432 at {found}")
                return found
            self.clock.pause(PAUSE)
        message = f"the decoy did not listen in {PATIENCE:.0f} s"
        raise TrialError(message)

    def applied[T](self, probe: Callable[[], T], held: Callable[[T], bool], what: str) -> T:
        """Probe until what the policy should make holds, within ``POLICY_DELAY``; return the last.

        What holds, holds of the pod probed once the policy binds it, which a pod just created is
        some seconds late (#6263, ``POLICY_DELAY``). A probe that does not hold is therefore asked
        again, and the caller fails if it still does not at the end.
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
        (``applied``); that the pod of the test is from its first second is ``confined_at_start``.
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

    def confined_at_start(self) -> None:
        """Hold that a pod which runs the wait of the test reaches no decoy at its first second.

        Not the pod of the test (#6263), which may end in seconds and runs nothing that can be
        asked: a pod of the trial bears its labels and runs its first init container,
        ``CONFINEMENT``, as the Job the scheduler makes describes it (the ConfigMap of the test),
        program and arguments; then, as its container starts, it connects to the decoy, which the
        policy closes, and to the PostgreSQL of the production, which it opens — lest a network not
        yet up be taken for a confinement. The pod of the test, under the same labels and the same
        policy, runs the same container first (``check_confined_first``).

        A witness, the same pod without the wait, started just before it, is shown and not held:
        whether it reached the decoy says whether this run met the window the wait closes, which a
        plugin that binds a new pod at once does not open. Nor is its course held: a witness that
        failed, or did not end within ``PATIENCE``, is told, and the pod with the wait is read all
        the same.
        """
        described = _output(
            self.read,
            [
                *self.kubectl,
                "get",
                "configmap",
                f"{chart.RELEASE}-restore-test",
                "--output",
                "jsonpath={.data.job\\.json}",
            ],
            "read the Job of the test",
        )
        template = cast("dict[str, Any]", json.loads(described)["spec"]["template"])
        wait = cast("dict[str, Any]", template["spec"]["initContainers"][0])
        try:
            decoy = self.decoy()
            self.at_once(WITNESS, _labels(template), decoy, [])
            self.at_once(FIRST_SECOND, _labels(template), decoy, [wait])
            try:
                self.ended(WITNESS, WITNESS)
            except TrialError as error:
                print(f"  the witness without the wait is not held: {error}")
                witnessed = None
            else:
                witnessed = reached(_output(self.read, [*self.kubectl, "logs", WITNESS], "read it"))
            self.ended(FIRST_SECOND, CONFINEMENT)
            logs = [*self.kubectl, "logs", FIRST_SECOND]
            print(f"  {_output(self.read, [*logs, '-c', CONFINEMENT], 'read the confinement')}")
            found = reached(_output(self.read, logs, f"read what {FIRST_SECOND} reached"))
        finally:
            self.delete()
        if witnessed is None:
            print("  a witness without the wait ended in no answer: this run shows no window")
        elif decoy in witnessed:
            print(
                "  a witness without the wait reached the decoy at its first second: here the"
                " policy binds a new pod late, the window the wait closes"
            )
        else:
            print(
                "  a witness without the wait did not reach the decoy at its first second: the"
                " policy bound it at once, and this run shows no window the wait closes"
            )
        if decoy in found:
            message = (
                "a pod of the test reaches, at its first second, a pod the policy does not name"
            )
            raise TrialError(message)
        if found != [f"{chart.RELEASE}-postgres"]:
            message = "a pod of the test does not reach, at its first second, the PostgreSQL"
            raise TrialError(message)
        print("  a pod of the test, at its first second, reaches the PostgreSQL, not the decoy")

    def at_once(self, name: str, labels: str, decoy: str, first: list[dict[str, Any]]) -> None:
        """Start a pod that connects as it starts to the decoy and the PostgreSQL of the production.

        Under the labels given, after the init containers given, if any.
        """
        container = {
            "name": name,
            "image": self.image,
            "command": ["python3", "-c", AT_ONCE, decoy, f"{chart.RELEASE}-postgres"],
        }
        spec = {"automountServiceAccountToken": False, "initContainers": first}
        overrides = {"spec": {**spec, "containers": [container]}}
        _output(
            self.read,
            [
                *self.kubectl,
                "run",
                name,
                f"--image={self.image}",
                f"--labels={labels}",
                "--restart=Never",
                f"--overrides={json.dumps(overrides)}",
            ],
            f"start {name}",
        )

    def ended(self, name: str, container: str) -> None:
        """Wait for a pod of the trial to have succeeded, within ``PATIENCE``; fail if it failed.

        A pod that failed says why by the log of the container given: one whose ``CONFINEMENT``
        proved no policy fails at its bound, and what it said is told.
        """
        deadline = self.clock.now() + PATIENCE
        phase = [*self.kubectl, "get", "pod", name, "--output", "jsonpath={.status.phase}"]
        while (found := _output(self.read, phase, f"read the phase of {name}")) != "Succeeded":
            if found == "Failed":
                said = self.read([*self.kubectl, "logs", name, "-c", container])[1].strip()
                message = f"{name} failed: {said}"
                raise TrialError(message)
            if self.clock.now() >= deadline:
                message = f"{name} did not end in {PATIENCE:.0f} s"
                raise TrialError(message)
            self.clock.pause(PAUSE)

    def unreachable(self, pod: Mapping[str, Any]) -> None:
        """Hold that a pod of the namespace reaches none of the ports of a pod of the test's labels.

        The policy selects by labels, in as out, not by how long a pod lives: the test may end in
        seconds (#6146), and a port unreached where no one listens proves nothing. A stand-in under
        the labels of the test listens on every interface on the ports of the test, and a pod of
        the namespace without them probes it: if it reaches none, the policy closed them. It proves
        that the policy closes a pod of the test's labels once it binds it (``applied``). Nothing
        listens in the pod of the test but on its loopback while its way in is not yet bound.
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
        address = self.address(STAND_IN)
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

    def left(self) -> str:
        """Return the names of the Job and of the pods of the test there are."""
        return _output(
            self.read,
            [*self.kubectl, "get", "jobs,pods", "--selector", TESTER, "--output", "name"],
            "list the Job and the pod of the test",
        )

    def gone(self) -> None:
        """Wait for the Job of the test and its pod to be deleted once the test has ended."""
        deadline = self.clock.now() + TEST_PATIENCE + PATIENCE
        while self.clock.now() < deadline:
            if not self.left():
                print("  neither the Job of the test nor its pod remains")
                return
            self.clock.pause(PAUSE)
        message = "the Job of the test or its pod remains after the test"
        raise TrialError(message)
