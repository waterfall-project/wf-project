# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Prometheus collects Garage and Keycloak, under Compose as in the chart (US-4410).

Garage serves its metrics on its API of administration, to the bearer of the token of the metrics
alone, which Prometheus holds; Prometheus reaches them through the proxy in TLS of the storage.
Keycloak is built with its metrics and those of the events of the users — the sign-ins, successful
and refused, counted under the event login —, which it serves on its interface of management,
reached by Prometheus alone: under Compose, a network that they alone join, the interface bound to
it; in the chart, a NetworkPolicy. No point of metrics is reached by the public door, and each new
flow is encrypted or is the exception of the points of metrics (WF-SEC-0010, TFX-09), which the
notice names. The tests of the chart need Helm (the marker ``chart``, ``make test-chart``).
"""

import re
import tomllib
from typing import Any

import pytest
import yaml
from test_chartprometheus import container, environment, named, rendered
from test_transport_trial import stage_environment

from wftools import REPOSITORY, chartdata, chartplan, charttrial, transport

pytestmark = [pytest.mark.story("US-4410")]

COMPOSE = REPOSITORY / "deploy" / "compose"
KEYCLOAK = REPOSITORY / "deploy" / "keycloak" / "Dockerfile"
NOTICE = REPOSITORY / "docs" / "exploitation" / "chiffrement-chart.md"
VARIABLE = "WATERFALL_STORAGE_METRICS_TOKEN"
CREDENTIALS_FILE = "/run/secrets/storage-metrics-token"
ROOT = {"ca_file": "/tls/ca.crt"}
# The overlays the production Compose is started with: on a local name, on an isolated network.
OVERLAYS = ("compose.prod.local.yaml", "compose.isolated.yaml", "compose.paths.yaml")
MANAGEMENT = "keycloak-management"
"""The network of the interface of management of Keycloak under Compose, and its name there."""


def compose(name: str = "compose.prod.yaml") -> dict[str, Any]:
    """Read a Compose file, its tags of Compose read as plain values."""
    text = (COMPOSE / name).read_text(encoding="utf-8")
    return yaml.safe_load(re.sub(r"!(reset|override)\b", "", text))


def jobs(text: str) -> dict[str, dict[str, Any]]:
    """Give the jobs of a configuration of Prometheus, by their names."""
    return {job["job_name"]: job for job in yaml.safe_load(text)["scrape_configs"]}


def test_garage_serves_its_metrics_to_the_bearer_of_the_token_alone() -> None:
    # Its API of administration on the network of the storage, which its proxy alone joins: every
    # route refused without the token of the metrics, even where none is given, and no token of
    # administration, so that nothing else of it is served.
    garage = tomllib.loads((COMPOSE / "garage.toml").read_text(encoding="utf-8"))
    assert garage["admin"] == {"api_bind_addr": "[::]:3903", "metrics_require_token": True}
    services = compose()["services"]
    storage = services["storage"]
    variable = f"${{{VARIABLE}:?set {VARIABLE} in .env}}"
    assert storage["environment"]["GARAGE_METRICS_TOKEN"] == variable
    assert storage["networks"] == {"storage": {"aliases": ["garage"]}}
    template = (COMPOSE / "production.env.example").read_text(encoding="utf-8")
    assert re.search(rf"^{VARIABLE}=$", template, re.MULTILINE)
    # The proxy serves /metrics alone of it, in TLS, with the certificate of the storage.
    proxy = (COMPOSE / "Caddyfile.storage").read_text(encoding="utf-8")
    assert re.search(
        r"https://:3903 \{\s*tls /tls/tls\.crt /tls/tls\.key\s*"
        r"handle /metrics \{\s*reverse_proxy garage:3903\s*\}\s*respond 404\s*\}",
        proxy,
    )


def test_prometheus_collects_garage_through_its_proxy_in_tls_with_the_token() -> None:
    collected = jobs((COMPOSE / "prometheus.yml").read_text(encoding="utf-8"))
    assert collected["storage"] == {
        "job_name": "storage",
        "scheme": "https",
        "tls_config": ROOT,
        "authorization": {"credentials_file": CREDENTIALS_FILE},
        "static_configs": [{"targets": ["storage:3903"]}],
    }
    found = compose()
    assert found["services"]["prometheus"]["secrets"] == ["storage-metrics-token"]
    assert found["secrets"]["storage-metrics-token"] == {"environment": VARIABLE}
    assert CREDENTIALS_FILE.rsplit("/", 1)[1] == "storage-metrics-token"


def test_keycloak_is_built_with_its_metrics_and_those_of_the_sign_ins() -> None:
    # Read on Keycloak 26.8.2: the refusals of a sign-in are the events login in error, under the
    # label error of keycloak_user_events_total; the image counts these events alone, with no
    # listener declared in the realm. The trial of the production holds that a refused sign-in and
    # a successful one are counted (wftools.productionmetrics.check_sign_in_events).
    dockerfile = KEYCLOAK.read_text(encoding="utf-8")
    built = re.compile(r"^RUN /opt/keycloak/bin/kc\.sh build ((?:.*\\\n)*.*)$", re.MULTILINE)
    (build,) = built.findall(dockerfile)
    options = build.replace("\\\n", " ").split()
    assert {"--metrics-enabled=true", "--event-metrics-user-enabled=true"} <= set(options)
    assert stage_environment(dockerfile, "production")["KC_EVENT_METRICS_USER_EVENTS"] == "login"


def test_the_interface_of_management_of_keycloak_is_reached_by_prometheus_alone() -> None:
    # « son port de gestion est joignable de Prometheus seul » : a network of its own, internal,
    # which Keycloak and Prometheus alone join, the production and its overlays alike.
    found = compose()
    assert found["networks"][MANAGEMENT] == {"internal": True}
    for name in ("compose.prod.yaml", *OVERLAYS):
        services: dict[str, dict[str, Any]] = compose(name).get("services", {})
        joined = {
            service for service, each in services.items() if MANAGEMENT in each.get("networks", {})
        }
        assert joined <= {"keycloak", "prometheus"}, name
    services = found["services"]
    assert set(services["prometheus"]["networks"]) == {"default", MANAGEMENT, "exporters"}
    keycloak = services["keycloak"]
    assert keycloak["networks"] == {"default": {}, MANAGEMENT: {"aliases": [MANAGEMENT]}}
    # Its interface bound to its address there alone, the name it alone bears on that network:
    # neither the network of the platform nor the loopback reaches it.
    variables = keycloak["environment"]
    assert variables["KC_HTTP_MANAGEMENT_SCHEME"] == "http"
    assert variables["KC_HTTP_MANAGEMENT_HOST"] == MANAGEMENT
    aliases: list[str] = []
    for each in services.values():
        attached: dict[str, dict[str, list[str]] | None] = each.get("networks") or {}
        for network in attached.values():
            aliases.extend((network or {}).get("aliases", []))
    assert aliases.count(MANAGEMENT) == 1
    # Its health check kept, asked where the interface listens.
    assert f"/dev/tcp/{MANAGEMENT}/9000" in keycloak["healthcheck"]["test"][-1]
    collected = jobs((COMPOSE / "prometheus.yml").read_text(encoding="utf-8"))
    assert collected["keycloak"] == {
        "job_name": "keycloak",
        "metrics_path": "/auth/metrics",
        "static_configs": [{"targets": [f"{MANAGEMENT}:9000"]}],
    }
    # The trial of the transport, run in the container of the API, holds that keycloak:9000 is not
    # reached from another service than Prometheus.
    assert transport.COMPOSE.closed[MANAGEMENT] == ("keycloak", 9000)
    assert transport.COMPOSE.expected()[MANAGEMENT] == "unreached"
    # The trial of a restoration keeps it on its loopback.
    restore = compose("compose.restore-test.yaml")["services"]["restore-test-keycloak"]
    assert restore["environment"]["KC_HTTP_MANAGEMENT_HOST"] == "127.0.0.1"


def test_no_point_of_metrics_of_garage_or_keycloak_is_reached_by_the_door() -> None:
    # Neither published by a service, the overlays included, nor routed by the door, which reaches
    # Keycloak at 8443 alone.
    for name in ("compose.prod.yaml", *OVERLAYS):
        services: dict[str, dict[str, Any]] = compose(name).get("services", {})
        for service, found in services.items():
            ports: list[Any] = found.get("ports") or []
            published = " ".join(str(port) for port in ports)
            assert not re.search(r"\b(3903|9000)\b", published), (name, service)
    door = (COMPOSE / "Caddyfile.prod").read_text(encoding="utf-8")
    assert set(re.findall(r"keycloak:\d+", door)) == {"keycloak:8443"}
    assert not re.search(r"\b(storage|garage):", door)


def test_the_notice_names_the_new_flows_of_collection_under_tfx_09() -> None:
    for notice in (NOTICE, COMPOSE / "README.md"):
        text = notice.read_text(encoding="utf-8")
        rows = [line for line in text.splitlines() if line.startswith("| ")]
        (head,) = [row for row in rows if row.startswith("| Flux TFX-09")]
        table = rows[rows.index(head) :]
        garage = [row for row in table if "Garage (US-4410)" in row]
        keycloak = [row for row in table if row.startswith("| Keycloak (US-4410)")]
        assert len(garage) == len(keycloak) == 1, notice
        assert "| HTTPS | jeton des métriques |" in garage[0], notice
        assert "/auth/metrics" in keycloak[0], notice


@pytest.mark.chart
def test_the_chart_collects_garage_and_keycloak_in_https() -> None:
    objects = rendered()
    configuration = named(objects, "ConfigMap", "prometheus")["data"]["prometheus.yml"]
    collected = jobs(configuration)
    assert collected["storage"] == {
        "job_name": "storage",
        "scheme": "https",
        "tls_config": ROOT,
        "authorization": {"credentials_file": CREDENTIALS_FILE},
        "static_configs": [{"targets": ["waterfall-storage:3903"]}],
    }
    assert collected["keycloak"] == {
        "job_name": "keycloak",
        "metrics_path": "/auth/metrics",
        "scheme": "https",
        "tls_config": ROOT,
        "static_configs": [{"targets": ["waterfall-keycloak:9000"]}],
    }
    # The name it checks is the one the certificate of Keycloak bears: its pod issues it for the
    # name of its Service (waterfall-authority, which writes it as the DNS name of the certificate).
    keycloak = named(objects, "Deployment", "keycloak")["spec"]["template"]["spec"]
    (issuer,) = [each for each in keycloak["initContainers"] if each["name"] == "transport"]
    assert issuer["command"][-1].rstrip().endswith(" waterfall-keycloak:1000:0")
    # The token, a key of the Secret of the platform, a file the group of the pod alone reads.
    prometheus = named(objects, "StatefulSet", "prometheus")["spec"]["template"]["spec"]
    (volume,) = [each for each in prometheus["volumes"] if each["name"] == "storage-metrics-token"]
    assert volume["secret"] == {
        "secretName": "waterfall-secrets",
        "items": [{"key": VARIABLE, "path": "storage-metrics-token"}],
        "defaultMode": 0o440,
    }
    (mount,) = [
        each
        for each in prometheus["containers"][0]["volumeMounts"]
        if each["name"] == "storage-metrics-token"
    ]
    assert (mount["mountPath"], mount["subPath"]) == (CREDENTIALS_FILE, "storage-metrics-token")
    assert VARIABLE in named(objects, "Secret", "secrets")["stringData"]


@pytest.mark.chart
def test_the_chart_serves_the_metrics_of_garage_from_its_proxy_alone() -> None:
    objects = rendered()
    data = named(objects, "ConfigMap", "storage")["data"]
    garage = tomllib.loads(data["garage.toml"])
    assert garage["admin"] == {"api_bind_addr": "127.0.0.1:3904", "metrics_require_token": True}
    assert "reverse_proxy 127.0.0.1:3904" in data["Caddyfile.storage"]
    assert "garage:" not in data["Caddyfile.storage"]
    storage = container(objects, "StatefulSet", "storage")
    assert environment(storage)["GARAGE_METRICS_TOKEN"] == {
        "secretKeyRef": {"name": "waterfall-secrets", "key": VARIABLE}
    }
    workload = named(objects, "StatefulSet", "storage")["spec"]["template"]["spec"]
    (proxy,) = [each for each in workload["containers"] if each["name"] == "storage-proxy"]
    assert {port["name"]: port["containerPort"] for port in proxy["ports"]} == {
        "s3": 3900,
        "metrics": 3903,
    }
    ports = named(objects, "Service", "storage")["spec"]["ports"]
    assert {port["name"]: port["port"] for port in ports} == {"s3": 3900, "metrics": 3903}
    # The ingress routes the port https of its three backends alone.
    for ingress in (item for item in objects if item["kind"] == "Ingress"):
        for rule in ingress["spec"]["rules"]:
            for path in rule["http"]["paths"]:
                assert path["backend"]["service"]["port"] == {"name": "https"}


def garage_ports(configuration: str) -> set[int]:
    """Give the ports Garage listens on, each on the loopback of its pod, from its garage.toml."""
    garage = tomllib.loads(configuration)
    addresses = [
        garage["rpc_bind_addr"],
        garage["s3_api"]["api_bind_addr"],
        garage["admin"]["api_bind_addr"],
    ]
    assert all(address.startswith("127.0.0.1:") for address in addresses), addresses
    return {int(address.rpartition(":")[2]) for address in addresses}


def proxy_ports(caddyfile: str) -> set[int]:
    """Give the ports the proxy of the storage listens on, on every address of its pod."""
    return {int(port) for port in re.findall(r"^https://:(\d+) \{", caddyfile, re.MULTILINE)}


@pytest.mark.chart
def test_garage_and_its_proxy_listen_on_ports_of_their_own_in_the_pod_of_the_chart() -> None:
    # The two share the network of the pod: on a port both bind, the one started second cannot
    # listen — the proxy in a loop of restarts, or the administration of Garage not served, its
    # port answered by the proxy (the trial of the chart, run 48269464266).
    data = named(rendered(), "ConfigMap", "storage")["data"]
    garage = garage_ports(data["garage.toml"])
    proxy = proxy_ports(data["Caddyfile.storage"])
    assert proxy == {3900, 3903}
    assert not garage & proxy, garage & proxy
    # The trial of the chart holds that no port of Garage is reached by the address of its pod,
    # tries the S3 of the proxy as a server in TLS, at its Service, and holds that the API does not
    # reach its metrics there, Prometheus's alone (US-5330).
    plan = chartplan.chart_plan(dict.fromkeys(chartplan.PODS, "10.244.0.9"))
    closed = {port for host, port in plan.closed.values() if host == "10.244.0.9"}
    assert garage <= closed
    assert not proxy & closed
    served = {port for host, port in plan.served.values() if host == "waterfall-storage"}
    assert served == {3900}
    assert plan.closed["storage-metrics"] == ("waterfall-storage", 3903)


def test_garage_and_its_proxy_listen_on_ports_of_their_own_in_the_pod_of_the_operator() -> None:
    # The storage an operator provides, as the trial of the chart poses it, is set as the chart's.
    objects = chartdata.manifests(charttrial.drawn_secrets(), "")
    (data,) = [
        item["data"]
        for item in objects
        if item["kind"] == "ConfigMap" and item["metadata"]["name"] == "garage"
    ]
    garage = garage_ports(data["garage.toml"])
    proxy = proxy_ports(data["Caddyfile.storage"])
    assert proxy == {3900, 3903}
    assert not garage & proxy, garage & proxy
    assert "reverse_proxy 127.0.0.1:3904" in data["Caddyfile.storage"]
    assert "garage:" not in data["Caddyfile.storage"]


@pytest.mark.chart
def test_without_the_storage_of_the_chart_garage_is_not_collected() -> None:
    objects = rendered(
        {
            "secrets": {"existingSecret": "operator", "values": None},
            "storage": {"enabled": False, "address": "https://storage.data.svc:3900"},
            "restoreTest": {"egress": {"storage": [{"ipBlock": {"cidr": "10.0.0.5/32"}}]}},
            "transport": {"providedAuthority": "operator-roots"},
        }
    )
    configuration = named(objects, "ConfigMap", "prometheus")["data"]["prometheus.yml"]
    assert set(jobs(configuration)) == {"front", "api", "worker", "keycloak", "postgres", "redis"}
    prometheus = named(objects, "StatefulSet", "prometheus")["spec"]["template"]["spec"]
    assert "storage-metrics-token" not in {each["name"] for each in prometheus["volumes"]}


def policy(objects: list[dict[str, Any]]) -> dict[str, Any]:
    """Give the specification of the NetworkPolicy of Keycloak."""
    found: dict[str, Any] = named(objects, "NetworkPolicy", "keycloak")["spec"]
    return found


def prometheus_pods() -> dict[str, Any]:
    return {
        "podSelector": {
            "matchLabels": {
                "app.kubernetes.io/name": "waterfall",
                "app.kubernetes.io/instance": "waterfall",
                "app.kubernetes.io/component": "prometheus",
            }
        }
    }


SERVICE = {"ports": [{"protocol": "TCP", "port": 8443}]}
"""The rule that leaves the service of Keycloak, 8443, to every client, as before."""


@pytest.mark.chart
def test_the_chart_opens_the_management_of_keycloak_to_its_prometheus_alone() -> None:
    # « son port de gestion est joignable de Prometheus seul » : its pods alone reach 9000; 8443
    # stays open to the ingress, the API, the front and the hooks. The kubelet, whose probes ask
    # at 9000, reaches the pod whatever a NetworkPolicy says.
    objects = rendered()
    found = policy(objects)
    assert found["podSelector"]["matchLabels"]["app.kubernetes.io/component"] == "keycloak"
    assert found["policyTypes"] == ["Ingress"]
    assert found["ingress"] == [
        SERVICE,
        {"from": [prometheus_pods()], "ports": [{"protocol": "TCP", "port": 9000}]},
    ]
    probes = container(objects, "Deployment", "keycloak")
    for probe in ("readinessProbe", "startupProbe", "livenessProbe"):
        assert probes[probe]["httpGet"]["port"] == "management", probe
    # No other pod of the chart asks at 9000: the Job of the realm waits for Keycloak at 8443.
    waits = [
        environment(each)["KEYCLOAK_ADDRESS"]
        for item in objects
        if item["kind"] in {"Job", "Deployment", "StatefulSet"}
        for each in item["spec"]["template"]["spec"].get("initContainers", [])
        if each["name"] == "wait-for-keycloak"
    ]
    assert waits
    assert all(":8443/" in address for address in waits), waits
    assert "https://waterfall-keycloak:8443/auth/realms/master" in waits
    # The trial of the chart holds that the API does not reach it at its Service.
    plan = chartplan.chart_plan(dict.fromkeys(chartplan.PODS, "10.244.0.9"))
    assert plan.closed[MANAGEMENT] == ("waterfall-keycloak", 9000)
    assert MANAGEMENT not in plan.served


@pytest.mark.chart
def test_with_the_prometheus_of_the_operator_the_management_opens_to_the_peers_given() -> None:
    operator = {"prometheus": {"enabled": False}, "grafana": {"prometheusUrl": "https://p"}}
    # None given: no pod reaches it.
    assert policy(rendered(operator))["ingress"] == [SERVICE]
    peers = [
        {
            "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "monitoring"}},
            "podSelector": {"matchLabels": {"app.kubernetes.io/name": "prometheus"}},
        }
    ]
    given = rendered({**operator, "keycloak": {"metricsFrom": peers}})
    assert policy(given)["ingress"] == [
        SERVICE,
        {"from": peers, "ports": [{"protocol": "TCP", "port": 9000}]},
    ]
    # With the Prometheus of the chart, the peers given are not read.
    assert policy(rendered({"keycloak": {"metricsFrom": peers}}))["ingress"][1]["from"] == [
        prometheus_pods()
    ]
