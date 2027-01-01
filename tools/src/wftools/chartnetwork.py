# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Who reaches what on the cluster of the trial of the chart: a client of the contract (US-5330).

A client of the contract is a pod the operator deploys beside the platform, under the label the
chart opens the API to. On the chart installed with its own data components
(``wftools.charttrial``), two pods of the trial try every listener the NetworkPolicies of the chart
close:

- the client, under the label, reaches the API, in HTTPS, its certificate checked against the
  authority of the platform, and nothing else: neither PostgreSQL, nor Redis, nor the object
  storage, nor a point of metrics, which the API does not serve it on its own port either, nor
  Prometheus, nor Alertmanager, which ask no account (#7790);
- the stranger, a pod of the same namespace without the label, reaches none of them.

A NetworkPolicy holds only where the network plugin of the cluster applies it, which the trial
observes rather than supposes: the stranger first reaches a witness, a pod of the trial that
listens, then a policy of the trial closes the witness. As long as it is still reached,
``POLICY_DELAY`` seconds after, the cluster applies none: the trial then says it is not executed,
and holds nothing. That verdict owes nothing to the chart, whose own policies may be at fault.

The trial of the transport, which runs after it, opens for itself what it tries from the pod of the
API (``NetworkTrial.opened``).

A listener that is down is reached by nobody, which would pass for closed: those the chart opens
each to first reach it. The container of the API reaches PostgreSQL, Redis, the storage and
Prometheus, which says it collects every point of metrics (``up``); Grafana reaches Prometheus, and
Prometheus Alertmanager.
"""

import json
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from wftools import chart
from wftools.chartrun import Read, TrialError, output
from wftools.restoration_trial import PAUSE, Clock

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping
    from pathlib import Path

LABEL = "waterfall/contract-client=true"
"""The label the operator gives the pods of a client, which the API opens to (_network.tpl)."""
CLIENT = "trial-network-client"
STRANGER = "trial-network-stranger"
WITNESS = "trial-network-witness"
"""The pod that listens, which the policy of the trial closes: does the cluster apply policies?"""
WITNESS_PORT = 8080
POLICY_DELAY = 60.0
"""How long, in seconds, a policy or the address of a new pod is waited to be known of the network
plugin: twelve at the worst seen (#6263, ``wftools.chartrestoretest``)."""
COLLECTION = 120.0
"""How long, in seconds, Prometheus is waited to say every point up: it collects every fifteen."""
API = "api"
DATA = {
    "postgres": ("postgres", 5432),
    "redis": ("redis", 6379),
    "storage": ("storage", 3900),
}
METRICS = {
    "storage-metrics": ("storage", 3903),
    "api-metrics": ("api-metrics", 8000),
    "front-metrics": ("front-metrics", 9100),
    "worker-metrics": ("worker-metrics", 9100),
    "keycloak-management": ("keycloak", 9000),
    "postgres-exporter": ("postgres-exporter", 9187),
    "redis-exporter": ("redis-exporter", 9121),
}
"""Each listener, by the Service that leads to it and its port."""
SUPERVISION = {"prometheus": ("prometheus", 9090), "alertmanager": ("alertmanager", 9093)}
OPENED = (
    ("deployment", "grafana", "prometheus"),
    ("statefulset", "prometheus", "alertmanager"),
)
"""Who else the chart opens a part of the supervision to, by its workload: their images, which have
no Python, connect by ``nc``."""
JOBS = frozenset({"front", "api", "worker", "storage", "keycloak", "postgres", "redis"})
"""What the Prometheus of the chart collects, by the points of ``METRICS``."""

SLEEP = "import time; time.sleep(3600)"
LISTEN = (
    "import socket\n"
    f"server = socket.create_server(('0.0.0.0', {WITNESS_PORT}))\n"
    "while True:\n"
    "    server.accept()[0].close()\n"
)
PROBE = """
import json, socket, sys
from concurrent.futures import ThreadPoolExecutor

def attempt(listener):
    name, (host, port) = listener
    try:
        socket.create_connection((host, port), timeout=3).close()
    except socket.gaierror:
        return name, "unresolved"
    except OSError:
        return name, "closed"
    return name, "reached"

listeners = json.loads(sys.argv[1]).items()
with ThreadPoolExecutor() as pool:
    print(json.dumps(dict(pool.map(attempt, listeners))))
"""
"""What a pod runs to say of each listener: ``reached``, ``closed``, or ``unresolved``, a name that
leads nowhere, which proves nothing."""
ASK = """
import json, ssl, sys, urllib.error, urllib.request

trusted = ssl.create_default_context(cadata=sys.argv[1])

def status(address):
    try:
        with urllib.request.urlopen(address, timeout=10, context=trusted) as answer:
            return answer.status
    except urllib.error.HTTPError as error:
        return error.code

print(json.dumps([status(address) for address in sys.argv[2:]]))
"""
"""What the client runs: the status of each address, in HTTPS, against the root it is given."""
UP = """
import json, ssl, sys, urllib.request

trusted = ssl.create_default_context(cafile="/trust/root.crt")
with urllib.request.urlopen(sys.argv[1], timeout=10, context=trusted) as answer:
    found = json.load(answer)["data"]["result"]
print(json.dumps([each["metric"]["job"] for each in found if each["value"][1] == "1"]))
"""
"""What the container of the API runs: the jobs Prometheus says up."""


def service(name: str) -> str:
    """Return the name of a Service of the chart."""
    return f"{chart.RELEASE}-{name}"


def witness_policy() -> dict[str, Any]:
    """Return the policy of the trial that lets nothing into the witness."""
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "NetworkPolicy",
        "metadata": {"name": WITNESS},
        "spec": {
            "podSelector": {"matchLabels": {"run": WITNESS}},
            "policyTypes": ["Ingress"],
            "ingress": [],
        },
    }


@dataclass(frozen=True, slots=True)
class NetworkTrial:
    """The pods of the trial on the chart installed: ``kubectl`` on its namespace.

    ``folder`` holds ``ca.crt``, the authority of the platform, and takes the policies applied;
    ``image`` is the image the pods run, one the cluster holds, empty where none is started.
    """

    kubectl: list[str]
    read: Read
    folder: Path
    image: str = ""
    clock: Clock = field(default_factory=Clock)

    def hold(self) -> bool:
        """Hold what a client and a stranger reach; return whether the cluster let it be held."""
        try:
            if not self.applied():
                print(
                    "  the cluster applies no NetworkPolicy, a witness closed by one is still "
                    "reached: what a client of the contract reaches is not executed",
                    flush=True,
                )
                return False
            self.listening()
            self.started(CLIENT, LABEL, SLEEP)
            self.reaches()
            self.answered()
        finally:
            self.delete()
        return True

    def applied(self) -> bool:
        """Observe whether the cluster applies a NetworkPolicy, on two pods of the trial."""
        self.started(WITNESS, None, LISTEN)
        self.started(STRANGER, None, SLEEP)
        address = output(
            self.read,
            [*self.kubectl, "get", "pod", WITNESS, "--output", "jsonpath={.status.podIP}"],
            "read the address of the witness",
        ).strip()
        witness = {WITNESS: (address, WITNESS_PORT)}

        def reached() -> bool:
            return self.probe(STRANGER, witness)[WITNESS] == "reached"

        if not self.until(reached, POLICY_DELAY):
            message = "the witness is not reached before a policy closes it: nothing is observed"
            raise TrialError(message)
        self.apply("witness-policy.json", witness_policy(), "close the witness by a policy")
        return self.until(lambda: not reached(), POLICY_DELAY)

    def apply(self, file: str, policy: Mapping[str, Any], what: str) -> None:
        """Apply a policy of the trial, written to a file of its folder."""
        path = self.folder / file
        path.write_text(json.dumps(policy), encoding="utf-8")
        output(self.read, [*self.kubectl, "apply", "--filename", str(path)], what)

    @contextmanager
    def opened(
        self, policy: Mapping[str, Any], witness: tuple[str, tuple[str, int]]
    ) -> Generator[None]:
        """Hold a policy that opens listeners to the pod of the API, and remove it at the end.

        A new policy takes a moment to apply: nothing is yielded until the pod of the API reaches
        the ``witness``, the name and the address of a listener that the policy alone opens to it.
        """
        name, address = witness
        api = f"deployment/{service(API)}"
        try:
            self.apply("opening-policy.json", policy, "open listeners to the API by a policy")
            if not self.until(
                lambda: self.probe(api, {name: address})[name] == "reached", POLICY_DELAY
            ):
                message = f"the API does not reach {name}, which the policy of the trial opens"
                raise TrialError(message)
            yield
        finally:
            removed = f"networkpolicy/{policy['metadata']['name']}"
            self.read([*self.kubectl, "delete", removed, "--ignore-not-found"])

    def listening(self) -> None:
        """Hold that what must be closed listens, asked by those the chart opens it to."""
        api = f"deployment/{service(API)}"
        used = {**DATA, "prometheus": SUPERVISION["prometheus"]}
        listeners = {name: (service(host), port) for name, (host, port) in used.items()}

        # An API just rolled out may still be unknown to the network plugin.
        if not self.until(
            lambda: set(self.probe(api, listeners).values()) == {"reached"}, POLICY_DELAY
        ):
            message = f"the API does not reach each of {', '.join(used)}, which it uses"
            raise TrialError(message)
        for kind, component, name in OPENED:
            self.joins(f"{kind}/{service(component)}", component, name)
        address = f"https://{service('prometheus')}:9090/api/v1/query?query=up"

        def missing() -> set[str]:
            said = self.run_in(api, UP, [address], "ask Prometheus what it collects")
            return set(JOBS) - set(json.loads(said))

        if not self.until(lambda: not missing(), COLLECTION):
            message = f"Prometheus does not collect {', '.join(sorted(missing()))}"
            raise TrialError(message)
        print("  the API reaches the data components, Prometheus every point of metrics")
        print("  the API and Grafana reach Prometheus, and Prometheus reaches Alertmanager")

    def joins(self, workload: str, component: str, name: str) -> None:
        """Hold that a component the chart opens a part of the supervision to reaches it."""
        host, port = SUPERVISION[name]
        command = [*self.kubectl, "exec", workload, "--", "nc", "-z", "-w", "5"]
        if not self.until(
            lambda: self.read([*command, service(host), str(port)])[0] == 0, POLICY_DELAY
        ):
            message = f"{component} does not reach {name}, which the chart opens to it"
            raise TrialError(message)

    def reaches(self) -> None:
        """Hold that the client reaches the API and nothing else, and the stranger nothing."""
        listeners = {
            name: (service(host), port)
            for name, (host, port) in {API: (API, 8443), **DATA, **SUPERVISION, **METRICS}.items()
        }
        # Once the client reaches the API, the network plugin knows its address, and that of the
        # stranger, made before: a refusal then is that of the policies.
        self.until(lambda: self.probe(CLIENT, listeners)[API] == "reached", POLICY_DELAY)
        for pod, what, expected in (
            (CLIENT, "a client of the contract", {API}),
            (STRANGER, "a pod without the label of a client", set[str]()),
        ):
            said = self.probe(pod, listeners)
            if lost := sorted(name for name, verdict in said.items() if verdict == "unresolved"):
                message = f"{', '.join(lost)}: a name that leads nowhere proves nothing"
                raise TrialError(message)
            reached = {name for name, verdict in said.items() if verdict == "reached"}
            if reached != expected:
                message = (
                    f"{what} reaches {', '.join(sorted(reached)) or 'nothing'}, "
                    f"not {', '.join(expected) or 'nothing'}"
                )
                raise TrialError(message)
            closed = ", ".join(name for name in listeners if name not in reached)
            print(f"  {what} reaches {', '.join(expected) or 'nothing'}; closed to it: {closed}")

    def answered(self) -> None:
        """Hold that the API answers the client in HTTPS, and does not serve it the metrics."""
        base = f"https://{service(API)}:8443/api/v1"
        root = (self.folder / "ca.crt").read_text(encoding="utf-8")
        said = self.run_in(
            CLIENT, ASK, [root, f"{base}/health", f"{base}/metrics"], "ask the API as a client"
        )
        if json.loads(said) != [200, 404]:
            message = (
                f"the API answers a client {said.strip()} for its liveness and its metrics, "
                "not [200, 404]"
            )
            raise TrialError(message)
        print("  the API answers the client in HTTPS, its certificate checked, and no metrics")

    def until(self, held: Callable[[], bool], seconds: float) -> bool:
        """Ask again until it holds, for a while; return whether it did."""
        deadline = self.clock.now() + seconds
        while not (done := held()) and self.clock.now() < deadline:
            self.clock.pause(PAUSE)
        return done

    def probe(self, pod: str, listeners: Mapping[str, tuple[str, int]]) -> dict[str, str]:
        """Return what a pod says of each listener."""
        said = self.run_in(pod, PROBE, [json.dumps(listeners)], f"probe from {pod}")
        verdicts: dict[str, str] = json.loads(said)
        return verdicts

    def run_in(self, pod: str, program: str, arguments: list[str], what: str) -> str:
        """Run a program in Python inside a pod, and return what it printed."""
        command = [*self.kubectl, "exec", pod, "--", "python3", "-c", program, *arguments]
        return output(self.read, command, what)

    def started(self, name: str, label: str | None, program: str) -> None:
        """Start a pod that runs a program in Python, under the label given if any, and wait."""
        labels = f"run={name}" + (f",{label}" if label else "")
        output(
            self.read,
            [
                *self.kubectl,
                "run",
                name,
                f"--image={self.image}",
                f"--labels={labels}",
                "--restart=Never",
                "--command",
                "--",
                "python3",
                "-c",
                program,
            ],
            f"start {name}",
        )
        output(
            self.read,
            [*self.kubectl, "wait", "--for=condition=Ready", f"pod/{name}", "--timeout=5m"],
            f"wait for {name}",
        )

    def delete(self) -> None:
        """Delete the pods of the trial and its policy at once: they hold nothing to save."""
        named = [f"pod/{name}" for name in (CLIENT, STRANGER, WITNESS)]
        self.read(
            [
                *self.kubectl,
                "delete",
                *named,
                f"networkpolicy/{WITNESS}",
                "--grace-period=0",
                "--force",
                "--wait=false",
                "--ignore-not-found",
            ]
        )
