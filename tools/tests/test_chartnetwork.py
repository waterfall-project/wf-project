# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Who the chart lets reach what, and the trial that holds it on a cluster (US-5330).

The API takes the front, the collection of the metrics and the pods the operator labels as clients
of the contract; PostgreSQL, Redis and the object storage take the components that use them,
Prometheus takes Grafana and the API, Alertmanager the Prometheus that alerts it, and none takes a
client. The rules are read on the chart rendered (the marker ``chart``, ``make test-chart``): each
component given the address of another must be let in, or an installation, an upgrade or a
restoration breaks. What the network plugin of a cluster makes of them is held by ``make
chart-trial`` in the full tier; the tests without the marker hold what that trial concludes from
what its pods say, the cluster that applies no policy included.
"""

import json
import re
from typing import TYPE_CHECKING, Any

import pytest
from test_chart import Objects, containers, of_kind, pod, rendered

from wftools import chart, chartnetwork, chartreplacement, charttrial
from wftools.chartrun import TrialError
from wftools.charttrial import Tools, Trial
from wftools.production import Platform
from wftools.restoration_trial import Clock

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.story("US-5330")]

NAME, _, VALUE = chartnetwork.LABEL.partition("=")
CLIENT = {NAME: VALUE}
WORKLOADS = ("Deployment", "StatefulSet", "Job", "CronJob")
OPERATOR = {"prometheus": {"enabled": False}, "grafana": {"prometheusUrl": "https://p"}}
PEERS = [
    {
        "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "monitoring"}},
        "podSelector": {"matchLabels": {"app.kubernetes.io/name": "prometheus"}},
    }
]
PORTS = {"postgres": 5432, "redis": 6379, "storage": 3900}


@pytest.fixture(scope="module")
def objects() -> Objects:
    return rendered()


def selected(component: str) -> dict[str, str]:
    """Give the labels that select the pods of a component."""
    return {
        "app.kubernetes.io/name": "waterfall",
        "app.kubernetes.io/instance": chart.RELEASE,
        "app.kubernetes.io/component": component,
    }


def let_in(objects: Objects, component: str) -> dict[int, list[Any] | None]:
    """Give who a component lets in at each port: the labels of each peer, None for anyone."""
    spec = of_kind(objects, "NetworkPolicy")[component]["spec"]
    assert spec["podSelector"] == {"matchLabels": selected(component)}
    assert spec["policyTypes"] == ["Ingress"]
    found: dict[int, list[Any] | None] = {}
    for rule in spec["ingress"]:
        (port,) = rule["ports"]
        assert port["protocol"] == "TCP"
        # An empty list would be anyone, for Kubernetes.
        assert rule.get("from") != []
        found[port["port"]] = [peer_of(each) for each in rule["from"]] if "from" in rule else None
    return found


def peer_of(peer: dict[str, Any]) -> Any:
    """Give the labels a peer is selected by, the peer itself when it is more than that."""
    return peer["podSelector"]["matchLabels"] if set(peer) == {"podSelector"} else peer


def pods_of(objects: Objects) -> dict[str, dict[str, Any]]:
    """Give the specification of the pods of each component, the test of a restoration included."""
    found = {
        component: pod(item)
        for kind in WORKLOADS
        for component, item in of_kind(objects, kind).items()
    }
    job = json.loads(of_kind(objects, "ConfigMap")["restore-test"]["data"]["job.json"])
    labels = job["spec"]["template"]["metadata"]["labels"]
    found[labels["app.kubernetes.io/component"]] = job["spec"]["template"]["spec"]
    return found


@pytest.mark.chart
def test_the_api_takes_the_front_and_the_clients_labelled_and_the_collection_at_its_metrics(
    objects: Objects,
) -> None:
    assert let_in(objects, "api") == {
        8443: [selected("front"), CLIENT],
        8000: [selected("prometheus")],
    }
    # The two ports are not one: a client let in at the first does not reach the second.
    (api,) = [each for each in containers(of_kind(objects, "Deployment")["api"]) if "ports" in each]
    given = {variable["name"]: variable.get("value") for variable in api["env"]}
    assert (given["WATERFALL_PORT"], given["WATERFALL_METRICS_PORT"]) == ("8443", "8000")


@pytest.mark.chart
def test_the_data_components_take_the_components_that_use_them_and_no_client(
    objects: Objects,
) -> None:
    pods = pods_of(objects)
    # Given the address by the environment the commands share, and never connecting to it; the Job
    # of the certificates names the servers it signs for.
    unused = {("migrate", "redis"), ("components", "postgres")}
    unused |= {("certificates", component) for component in PORTS}
    for component, port in PORTS.items():
        address = re.compile(rf"\bwaterfall-{component}(?::{port}\b|\")")
        using = {
            name
            for name, spec in pods.items()
            for each in [*spec.get("initContainers", []), *spec["containers"]]
            if address.search(json.dumps([each.get("env"), each.get("args"), each.get("command")]))
        }
        using -= {name for name, unread in unused if unread == component}
        # PostgreSQL and Redis take themselves too, which an upgrade asks through their Service.
        if component in chartreplacement.REACHED:
            using.add(component)
        peers = let_in(objects, component)[port]
        assert peers is not None
        assert CLIENT not in peers
        assert sorted(peer["app.kubernetes.io/component"] for peer in peers) == sorted(using)
        assert all(peer == selected(peer["app.kubernetes.io/component"]) for peer in peers)
        # A component let in is one the chart makes, under the labels of the rule.
        assert using <= set(pods)


@pytest.mark.chart
def test_a_component_an_upgrade_replaces_takes_the_connection_it_is_asked_through_its_service(
    objects: Objects,
) -> None:
    # Its new pod runs REACHED against its own Service (wftools.chartreplacement).
    assert set(chartreplacement.REACHED) == {"postgres", "redis"}
    for component, command in chartreplacement.REACHED.items():
        assert any(f"{chart.RELEASE}-{component}" in word for word in command), component
        peers = let_in(objects, component)[PORTS[component]]
        assert peers is not None
        assert selected(component) in peers


@pytest.mark.chart
@pytest.mark.requirement("WF-SEC-0010-A")
def test_every_point_of_metrics_is_the_collection_s_alone(objects: Objects) -> None:
    services = of_kind(objects, "Service")
    points = {(host, port) for host, port in chartnetwork.METRICS.values() if host != "keycloak"}
    for host, port in points:
        component = services[host]["spec"]["selector"]["app.kubernetes.io/component"]
        assert let_in(objects, component)[port] == [selected("prometheus")], host
    # With the Prometheus of the operator, the pods it gives, and nobody without them.
    given = rendered({**OPERATOR, "prometheus": {"enabled": False, "exportersFrom": PEERS}})
    none = rendered(OPERATOR)
    for host, port in points:
        component = services[host]["spec"]["selector"]["app.kubernetes.io/component"]
        assert let_in(given, component)[port] == PEERS, host
        assert port not in let_in(none, component), host
    # The rest of each component stays open to those that use it.
    assert let_in(none, "api") == {8443: [selected("front"), CLIENT]}
    assert let_in(none, "front") == {3443: None}
    assert let_in(none, "worker") == {}


def given_to(objects: Objects, address: str) -> set[str]:
    """Give the components handed an address: in their pods, or in a ConfigMap they mount."""
    found = re.compile(rf"\b{address}\b")
    maps = {
        item["metadata"]["name"]: json.dumps(item["data"])
        for item in of_kind(objects, "ConfigMap").values()
    }
    given: set[str] = set()
    for name, spec in pods_of(objects).items():
        said = json.dumps([spec.get("initContainers", []), spec["containers"]])
        mounted = [
            volume["configMap"]["name"]
            for volume in spec.get("volumes", [])
            if "configMap" in volume
        ]
        if any(found.search(text) for text in (said, *(maps[each] for each in mounted))):
            given.add(name)
    return given


@pytest.mark.chart
@pytest.mark.parametrize(
    ("component", "port", "users"),
    [
        ("prometheus", 9090, ("grafana", "api")),
        ("alertmanager", 9093, ("prometheus",)),
    ],
)
def test_the_supervision_takes_the_components_that_read_it_and_no_client(
    objects: Objects, component: str, port: int, users: tuple[str, ...]
) -> None:
    # #7790: neither asks an account, so no rule names a client, and every component given the
    # address is let in.
    assert let_in(objects, component) == {port: [selected(each) for each in users]}
    assert given_to(objects, f"waterfall-{component}:{port}") == set(users)


@pytest.mark.chart
def test_the_prometheus_of_the_operator_reaches_the_alertmanager_of_the_chart_once_named() -> None:
    given = rendered({**OPERATOR, "prometheus": {"enabled": False, "exportersFrom": PEERS}})
    assert let_in(given, "alertmanager") == {9093: PEERS}
    none = rendered(OPERATOR)
    assert let_in(none, "alertmanager") == {}
    # The chart deploys no Prometheus then, and closes none.
    assert "prometheus" not in of_kind(none, "NetworkPolicy")


@pytest.mark.chart
def test_the_data_components_of_the_operator_are_theirs_to_close() -> None:
    values = {
        "secrets": {"existingSecret": "operator", "values": None},
        "postgresql": {"enabled": False, "host": "db"},
        "redis": {"enabled": False, "host": "cache"},
        "storage": {"enabled": False, "address": "https://s3"},
        "transport": {"providedAuthority": "roots"},
        "restoreTest": {"enabled": False},
    }
    closed = of_kind(rendered(values), "NetworkPolicy")
    assert set(closed) == {"api", "front", "worker", "keycloak", "prometheus", "alertmanager"}


@pytest.mark.chart
def test_the_pods_that_would_fail_before_the_network_knows_them_wait_to_be_let_in(
    objects: Objects,
) -> None:
    # A Job played once, and the front, ready before its address is known, would be refused by the
    # policies of what they reach; the others wait for their database.
    pods = pods_of(objects)
    assert waits_of(objects) == {
        "front": ["waterfall-redis:6379", "waterfall-api:8443"],
        "scheduler": ["waterfall-postgres:5432", "waterfall-redis:6379"],
        "install": ["waterfall-postgres:5432"],
    }
    for name in ("api", "worker", "restore", "keycloak"):
        assert "wait-for-database" in {each["name"] for each in pods[name]["initContainers"]}


def waits_of(objects: Objects) -> dict[str, list[str]]:
    """Give the addresses each component waits to reach before it starts."""
    return {
        name: each["command"][3:]
        for name, spec in pods_of(objects).items()
        for each in spec.get("initContainers", [])
        if each["name"] == "wait-to-be-admitted"
    }


PROVIDED = {
    "postgresql": {"enabled": False, "host": "db"},
    "redis": {"enabled": False, "host": "cache"},
}


@pytest.mark.chart
@pytest.mark.parametrize(
    ("provided", "expected"),
    [
        (
            ("redis",),
            {
                "front": ["waterfall-api:8443"],
                "scheduler": ["waterfall-postgres:5432"],
                "install": ["waterfall-postgres:5432"],
            },
        ),
        (
            ("postgresql",),
            {
                "front": ["waterfall-redis:6379", "waterfall-api:8443"],
                "scheduler": ["waterfall-redis:6379"],
            },
        ),
        (("postgresql", "redis"), {"front": ["waterfall-api:8443"]}),
    ],
)
def test_a_pod_waits_only_for_the_components_whose_policy_the_chart_writes(
    provided: tuple[str, ...], expected: dict[str, list[str]]
) -> None:
    # A component of the operator answers a pod the network does not know yet: reaching it would
    # prove nothing, and the pod would start while the API or Redis of the chart still refuses it.
    values = {
        "secrets": {"existingSecret": "operator", "values": None},
        "transport": {"providedAuthority": "roots"},
        "restoreTest": {"enabled": False},
        **{name: PROVIDED[name] for name in provided},
    }
    objects = rendered(values)
    found = {
        name: each["command"][3:]
        for kind in WORKLOADS
        for name, item in of_kind(objects, kind).items()
        for each in pod(item).get("initContainers", [])
        if each["name"] == "wait-to-be-admitted"
    }
    assert found == expected


class Cluster:
    """A cluster that answers as its pods would: what each reaches, and whether it closes."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.ran: list[list[str]] = []
        self.applies = True
        self.closed = False
        self.reached: dict[str, set[str]] = {
            chartnetwork.CLIENT: {"api"},
            chartnetwork.STRANGER: set(),
            "deployment/waterfall-api": {*chartnetwork.DATA, "prometheus"},
        }
        self.joined = {
            ("deployment/waterfall-grafana", "waterfall-prometheus", "9090"),
            ("statefulset/waterfall-prometheus", "waterfall-alertmanager", "9093"),
        }
        self.unresolved: set[str] = set()
        self.up = set(chartnetwork.JOBS)
        self.answers = [200, 404]
        self.time = 0.0

    def read(self, command: list[str]) -> tuple[int, str]:
        self.ran.append(command)
        words = command[1:]
        if words[0] == "apply":
            assert json.loads((self.folder / "witness-policy.json").read_text()) == (
                chartnetwork.witness_policy()
            )
            self.closed = self.applies
        if words[0] == "get":
            return 0, "10.244.0.7"
        if words[0] == "exec" and words[3] == "nc":
            return int((words[1], *words[-2:]) not in self.joined), ""
        if words[0] == "exec":
            return 0, self.said(words[1], words[5], words[6:])
        return 0, ""

    def said(self, asked: str, program: str, arguments: list[str]) -> str:
        if program == chartnetwork.UP:
            return json.dumps(sorted(self.up))
        if program == chartnetwork.ASK:
            assert arguments[0] == "the root"
            return json.dumps(self.answers)
        assert program == chartnetwork.PROBE
        verdicts: dict[str, str] = {}
        for name in json.loads(arguments[0]):
            reached = name in self.reached[asked]
            if name == chartnetwork.WITNESS:
                reached = not self.closed
            verdicts[name] = "reached" if reached else "closed"
            if name in self.unresolved:
                verdicts[name] = "unresolved"
        return json.dumps(verdicts)

    def pause(self, seconds: float) -> None:
        self.time += seconds


@pytest.fixture
def cluster(tmp_path: Path) -> Cluster:
    (tmp_path / "ca.crt").write_text("the root", encoding="utf-8")
    return Cluster(tmp_path)


def trial_on(cluster: Cluster) -> chartnetwork.NetworkTrial:
    clock = Clock(now=lambda: cluster.time, pause=cluster.pause)
    return chartnetwork.NetworkTrial(["kubectl"], cluster.read, cluster.folder, "image", clock)


def started(cluster: Cluster) -> dict[str, str]:
    """Give the labels each pod of the trial was started under."""
    return {
        command[2]: next(word for word in command if word.startswith("--labels="))
        for command in cluster.ran
        if command[1] == "run"
    }


def test_a_client_labelled_reaches_the_api_alone_and_a_pod_without_the_label_nothing(
    cluster: Cluster, capsys: pytest.CaptureFixture[str]
) -> None:
    assert trial_on(cluster).hold() is True
    said = capsys.readouterr().out
    assert (
        "a client of the contract reaches api; closed to it: postgres, redis, storage, "
        "prometheus, alertmanager, "
    ) in said
    assert "a pod without the label of a client reaches nothing; closed to it: api, " in said
    assert "Grafana reach Prometheus, and Prometheus reaches Alertmanager" in said
    labels = started(cluster)
    assert labels[chartnetwork.CLIENT].endswith(f",{chartnetwork.LABEL}")
    assert chartnetwork.LABEL not in labels[chartnetwork.STRANGER]
    assert cluster.ran[-1][1] == "delete"


def test_the_trial_says_it_is_not_executed_where_the_cluster_applies_no_policy(
    cluster: Cluster, capsys: pytest.CaptureFixture[str]
) -> None:
    cluster.applies = False
    assert trial_on(cluster).hold() is False
    said = capsys.readouterr().out
    assert "the cluster applies no NetworkPolicy" in said
    assert "not executed" in said
    # Observed, a minute long, and nothing else is tried nor said held.
    assert cluster.time >= chartnetwork.POLICY_DELAY
    assert chartnetwork.CLIENT not in started(cluster)
    assert cluster.ran[-1][1] == "delete"


@pytest.mark.parametrize(
    ("pod_name", "reached", "said"),
    [
        (chartnetwork.CLIENT, {"api", "postgres"}, "a client of the contract reaches api, postgr"),
        (chartnetwork.CLIENT, {"api", "api-metrics"}, "reaches api, api-metrics, not api"),
        (chartnetwork.CLIENT, set[str](), "a client of the contract reaches nothing, not api"),
        (chartnetwork.STRANGER, {"api"}, "without the label of a client reaches api, not nothing"),
        (chartnetwork.STRANGER, {"redis"}, "label of a client reaches redis, not nothing"),
        ("deployment/waterfall-api", {"redis"}, "does not reach each of postgres, redis, storage"),
        (
            "deployment/waterfall-api",
            {"postgres", "redis", "storage"},
            "does not reach each of postgres, redis, storage, prometheus",
        ),
        (chartnetwork.CLIENT, {"api", "prometheus"}, "reaches api, prometheus, not api"),
        (chartnetwork.CLIENT, {"api", "alertmanager"}, "reaches alertmanager, api, not api"),
        (chartnetwork.STRANGER, {"prometheus"}, "client reaches prometheus, not nothing"),
        (chartnetwork.STRANGER, {"alertmanager"}, "client reaches alertmanager, not nothing"),
    ],
)
def test_the_trial_fails_on_a_listener_open_or_closed_that_must_not_be(
    cluster: Cluster, pod_name: str, reached: set[str], said: str
) -> None:
    cluster.reached[pod_name] = reached
    with pytest.raises(TrialError, match=said):
        trial_on(cluster).hold()
    assert cluster.ran[-1][1] == "delete"


@pytest.mark.parametrize(
    ("cut", "said"),
    [
        ("deployment/waterfall-grafana", "grafana does not reach prometheus"),
        ("statefulset/waterfall-prometheus", "prometheus does not reach alertmanager"),
    ],
)
def test_the_trial_fails_when_a_component_is_cut_from_the_supervision_it_uses(
    cluster: Cluster, cut: str, said: str
) -> None:
    cluster.joined = {each for each in cluster.joined if each[0] != cut}
    with pytest.raises(TrialError, match=said):
        trial_on(cluster).hold()
    assert cluster.ran[-1][1] == "delete"


@pytest.mark.parametrize(
    ("fault", "value", "said"),
    [
        ("unresolved", {"redis-exporter"}, "redis-exporter: a name that leads nowhere"),
        ("up", chartnetwork.JOBS - {"worker"}, "Prometheus does not collect worker"),
        # A witness that never listened says nothing of the cluster.
        ("closed", True, "nothing is observed"),
    ],
)
def test_the_trial_fails_on_what_would_prove_nothing(
    cluster: Cluster, fault: str, value: object, said: str
) -> None:
    setattr(cluster, fault, value)
    with pytest.raises(TrialError, match=said):
        trial_on(cluster).hold()


@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.parametrize("answers", [[200, 200], [503, 404]])
def test_the_trial_fails_when_the_api_serves_a_client_the_metrics_or_no_answer(
    cluster: Cluster, answers: list[int]
) -> None:
    cluster.answers = answers
    with pytest.raises(TrialError, match="the API answers a client"):
        trial_on(cluster).hold()


def test_the_programs_of_the_pods_compile() -> None:
    for program in (chartnetwork.PROBE, chartnetwork.ASK, chartnetwork.UP, chartnetwork.LISTEN):
        compile(program, "program", "exec")


@pytest.mark.parametrize("distribution", charttrial.DISTRIBUTIONS)
def test_the_trial_of_each_distribution_fails_when_the_cluster_applies_no_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, distribution: str
) -> None:
    # Green on kind and on k3s, which both apply them, the chain would hold the criterion nowhere.
    def not_executed(_: chartnetwork.NetworkTrial) -> bool:
        return False

    monkeypatch.setattr(chartnetwork.NetworkTrial, "hold", not_executed)
    trial = Trial(
        Tools(["kind"], ["kubectl"], ["helm"]),
        lambda _: 0,
        lambda _: (0, ""),
        tmp_path,
        Platform("waterfall.localhost", 41443, 0),
        distribution=distribution,
    )
    said = f"the cluster of {distribution} applies no NetworkPolicy, where its plugin must"
    with pytest.raises(TrialError, match=said):
        trial.hold_network("t")
