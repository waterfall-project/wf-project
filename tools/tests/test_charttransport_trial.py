# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The trial of the chart holds that nothing of it accepts the clear, inside its cluster (US-2840).

« Aucune connexion en clair n'est acceptée par un composant de la plateforme, hors le point de
métriques, qui n'est pas joignable hors du cluster. » (WF-SEC-0010-A). ``make chart-trial`` runs the
probe of ``wftools.transport`` in the container of the API, on the cluster of kind, as ``make
production-trial`` runs it on the Compose: these tests hold the plan it is given — the Services
of the chart, their ports, the addresses of the pods of what must not be reached — and what the
trial concludes from what the probe answers. Those that render the chart are selected by the
marker ``chart`` (``make test-chart``): they need Helm.
"""

import json
import re
import tomllib
from typing import TYPE_CHECKING

import pytest
from test_chart import Objects, of_kind, rendered

from wftools import chart, chartnetwork, chartplan, charttrial, transport
from wftools.chartrun import TrialError
from wftools.charttrial import Tools, Trial
from wftools.production import Platform
from wftools.restoration_trial import Clock

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.requirement("WF-SEC-0010-A")]

PODS = {
    "api": "10.244.0.11",
    "keycloak": "10.244.0.12",
    "storage": "10.244.0.13",
    "front": "10.1.0.4",
}
PLAN = chartplan.chart_plan(PODS)
REFUSED = PLAN.expected()


class Cluster:
    """A cluster that answers as a test tells it, and records what it is asked.

    The policy of the trial applies ``delay`` looks of the witness after it is posed.
    """

    def __init__(self, said: dict[str, str], delay: int = 0) -> None:
        self.said = said
        self.delay = delay
        self.read: list[list[str]] = []
        self.opened = False
        self.probed_open: list[bool] = []
        self.time = 0.0

    def pause(self, seconds: float) -> None:
        self.time += seconds

    def answer(self, command: list[str]) -> tuple[int, str]:
        self.read.append(command)
        if "apply" in command:
            self.opened = True
            return 0, ""
        if "delete" in command:
            self.opened = False
            return 0, ""
        if chartnetwork.PROBE in command:
            applied = self.opened and self.delay <= 0
            self.delay -= 1
            return 0, json.dumps({"storage-metrics": "reached" if applied else "closed"})
        if "exec" in command:
            self.probed_open.append(self.opened and self.delay < 0)
            return 0, json.dumps(self.said)
        component = re.search(r"component=(\w+)", " ".join(command))
        assert component is not None
        return 0, PODS[component.group(1)]


def trial_of(cluster: Cluster, folder: Path) -> Trial:
    return Trial(
        Tools(["kind"], ["kubectl"], ["helm"]),
        lambda _: 0,
        cluster.answer,
        folder,
        Platform("waterfall.localhost", 41443, 0),
        clock=Clock(now=lambda: cluster.time, pause=cluster.pause),
    )


def test_the_trial_runs_the_probe_in_the_container_of_the_api_on_the_plan_of_the_chart(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = Cluster(REFUSED)
    trial_of(cluster, tmp_path).hold_transport()
    (probe,) = [each for each in cluster.read if transport.PROBE in each]
    exec_at = probe.index("exec")
    assert probe[exec_at : exec_at + 3] == ["exec", f"deployment/{chart.RELEASE}-api", "--"]
    assert probe[exec_at + 3 :] == PLAN.command()
    assert probe[:exec_at] == ["kubectl", "--namespace", charttrial.NAMESPACE]
    # The pods that hold what must not be reached are read before, among those that run.
    for command in cluster.read[: len(chartplan.PODS)]:
        assert "status.phase=Running" in command
    said = capsys.readouterr().out
    assert "postgres, redis, api, keycloak, storage, storage-metrics" in said
    assert "keycloak-http, keycloak-management, keycloak-cluster" in said
    assert "refuse a connection in the clear, and serve in TLS" in said


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("postgres", "accepted"),
        ("redis", "no tls"),
        ("grafana", "accepted"),
        ("front", "unreached"),
        ("keycloak-management", "accepted"),
        ("keycloak-http", "accepted"),
        ("garage", "accepted"),
        ("garage-admin", "accepted"),
        ("storage-metrics", "no tls"),
        ("front-http", "accepted"),
        ("api-metrics", "accepted"),
    ],
)
def test_the_trial_fails_naming_a_listener_of_the_chart_that_does_not_refuse_the_clear(
    tmp_path: Path, name: str, said: str
) -> None:
    with pytest.raises(TrialError, match=f"not refused as it must be: {name} {said}$"):
        trial_of(Cluster({**REFUSED, name: said}), tmp_path).hold_transport()


def test_the_trial_fails_when_a_server_of_the_chart_is_not_tried(tmp_path: Path) -> None:
    left = {name: verdict for name, verdict in REFUSED.items() if name != "alertmanager"}
    with pytest.raises(TrialError, match="alertmanager not tried"):
        trial_of(Cluster(left), tmp_path).hold_transport()


def verbs(cluster: Cluster) -> list[str]:
    """Give what the trial did with the policy and the two probes, in order."""
    return [
        "transport"
        if transport.PROBE in command
        else "witness"
        if chartnetwork.PROBE in command
        else command[3]
        for command in cluster.read
        if command[3] in ("apply", "delete", "exec")
    ]


def test_the_probe_runs_only_once_the_policy_of_the_trial_applies_and_it_is_removed_after(
    tmp_path: Path,
) -> None:
    cluster = Cluster(REFUSED, delay=3)
    trial_of(cluster, tmp_path).hold_transport()
    assert verbs(cluster) == ["apply", *["witness"] * 4, "transport", "delete"]
    assert cluster.probed_open == [True]
    assert cluster.time > 0
    applied = json.loads((tmp_path / "opening-policy.json").read_text(encoding="utf-8"))
    assert applied == chartplan.transport_opening()
    assert cluster.read[-1][3:5] == ["delete", f"networkpolicy/{chartplan.OPENING}"]


def test_the_policy_of_the_trial_is_removed_when_a_listener_fails(tmp_path: Path) -> None:
    cluster = Cluster({**REFUSED, "garage": "accepted"})
    with pytest.raises(TrialError, match="garage accepted"):
        trial_of(cluster, tmp_path).hold_transport()
    assert verbs(cluster)[-1] == "delete"


def test_the_probe_does_not_run_while_the_policy_of_the_trial_does_not_apply(
    tmp_path: Path,
) -> None:
    # Unreached because of the policies of the chart, the closed listeners would pass for held.
    cluster = Cluster(REFUSED, delay=10**6)
    with pytest.raises(TrialError, match="the API does not reach storage-metrics"):
        trial_of(cluster, tmp_path).hold_transport()
    assert cluster.probed_open == []
    assert cluster.time >= chartnetwork.POLICY_DELAY
    assert verbs(cluster)[-1] == "delete"


@pytest.mark.chart
def test_the_chart_and_the_policy_of_the_trial_let_the_api_reach_what_the_probe_tries() -> None:
    objects: Objects = rendered()
    chart_policies = of_kind(objects, "NetworkPolicy")
    opening = chartplan.transport_opening()["spec"]
    (rule,) = opening["ingress"]
    api = {
        "app.kubernetes.io/instance": chart.RELEASE,
        "app.kubernetes.io/component": "api",
    }
    assert rule["from"] == [{"podSelector": {"matchLabels": api}}]
    assert opening["podSelector"]["matchExpressions"][0]["values"] == sorted(chartplan.OPENED)
    # Every listener the probe expects served, of a component the chart writes a policy for, and
    # every listener of the storage and the front it tries, is opened by one of the two, and those
    # the policy of the trial opens are closed by the chart. A pod that joins itself by its Service
    # is filtered as another: the API is one of them. Its metrics, joined at its own address, stay
    # on its loopback.
    addresses = {PODS["storage"]: "storage", PODS["front"]: "front"}
    served = [PLAN.postgres, PLAN.redis, *PLAN.served.values()]
    held = [
        (host, port)
        for host, port in PLAN.closed.values()
        if addresses.get(host) in ("storage", "front")
    ]
    tried: dict[str, set[int]] = {}
    for host, port in [*served, *held]:
        component = addresses.get(host, host.removeprefix(f"{chart.RELEASE}-"))
        if component in chart_policies:
            tried.setdefault(component, set()).add(port)
    assert {"api", "postgres", "redis", "keycloak", "storage", "front"} <= set(tried)
    assert set(chartplan.OPENED) <= set(tried)
    for component, ports in tried.items():
        by_chart = {
            each["ports"][0]["port"]
            for each in chart_policies[component]["spec"]["ingress"]
            if "from" not in each
            or any(
                peer.get("podSelector", {}).get("matchLabels", {}).items() >= api.items()
                for peer in each["from"]
            )
        }
        opened = set(chartplan.OPENED.get(component, ()))
        assert ports - by_chart <= opened, component
        assert opened <= ports, component
        assert not by_chart & opened, component


def test_the_probe_reads_the_plan_it_is_given() -> None:
    compile(transport.PROBE, "probe", "exec")
    read = json.loads(PLAN.argument())
    assert read["served"] == {name: list(address) for name, address in PLAN.served.items()}
    assert read["closed"]["garage"] == [PODS["storage"], 3902]
    assert read["metrics"] == [PODS["api"], 8000]
    # The Compose is tried by the same probe, on its own plan.
    assert transport.COMPOSE.command()[:3] == ["python", "-c", transport.PROBE]


@pytest.mark.chart
def test_the_plan_names_each_server_of_the_chart_by_its_service_and_its_port() -> None:
    objects: Objects = rendered()
    services = of_kind(objects, "Service")
    for name, (host, port) in [
        ("postgres", PLAN.postgres),
        ("redis", PLAN.redis),
        *PLAN.served.items(),
    ]:
        component = host.removeprefix(f"{chart.RELEASE}-")
        assert component in services, name
        ports = [each["port"] for each in services[component]["spec"]["ports"]]
        assert port in ports, name
    # Every server of the chart in TLS is tried: none of the Services that route is left out.
    routing = {
        component for component, item in services.items() if item["spec"].get("clusterIP") != "None"
    }
    tried = {host.removeprefix(f"{chart.RELEASE}-") for host, _ in PLAN.served.values()}
    assert routing == tried | {"postgres", "redis"}


@pytest.mark.chart
def test_what_must_not_be_reached_is_where_the_chart_puts_it() -> None:
    objects: Objects = rendered()
    garage = tomllib.loads(of_kind(objects, "ConfigMap")["storage"]["data"]["garage.toml"])
    assert garage["s3_api"]["api_bind_addr"] == f"127.0.0.1:{PLAN.closed['garage'][1]}"
    assert garage["rpc_bind_addr"] == f"127.0.0.1:{PLAN.closed['garage-rpc'][1]}"
    api = of_kind(objects, "Deployment")["api"]["spec"]["template"]["spec"]["containers"][0]
    metrics = {each["name"]: each["containerPort"] for each in api["ports"]}["metrics"]
    assert metrics == PLAN.metrics[1]
