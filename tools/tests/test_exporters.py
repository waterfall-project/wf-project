# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Prometheus collects PostgreSQL and Redis through their exporters (US-4410).

``postgres_exporter`` and ``redis_exporter`` come with the data components of the platform, under
Compose as in the chart, and are not deployed when the operator provides the component, with no
setting more. Each reaches its component in TLS, its certificate checked against the root of the
platform; their points of metrics stay in HTTP inside the platform (TFX-09), reached by no door.
The exporter of PostgreSQL signs in as ``waterfall_monitor``, a member of ``pg_monitor`` that reads
no table, which the scripts of the platform make, not a migration. Their images are pinned, copied
for the isolated network, and their licences said; their memory is measured and bounded. The tests
of the chart need Helm (the marker ``chart``, ``make test-chart``).
"""

import re
from typing import Any

import pytest
import yaml
from test_chartprometheus import container, environment, named, rendered

from wftools import REPOSITORY, chart, charttrial, transport
from wftools.chart import ChartError

pytestmark = [pytest.mark.story("US-4410")]

COMPOSE = REPOSITORY / "deploy" / "compose"
EXPORTERS = {"postgres-exporter": 9187, "redis-exporter": 9121}
"""The exporters, by the name of their service under Compose, and the port of their metrics."""
JOBS = {"postgres": "postgres-exporter", "redis": "redis-exporter"}
"""The jobs of Prometheus that collect them, by the component each describes."""
IMAGES = {
    "postgres-exporter": "prometheuscommunity/postgres-exporter:v0.21.1@sha256:"
    "3b8e05a84282cd1199ad2fb6c66f362738bf4c68c1547d8f4226a34a7dd6d8d7",
    "redis-exporter": "oliver006/redis_exporter:v1.99.0@sha256:"
    "2c0cdc2452096b5af460d870e72fa6ee2ebb971780f443a616885685d2c0ebad",
}
LICENCES = {"postgres-exporter": "Apache-2.0", "redis-exporter": "MIT"}
"""Read on 2026-12-09 from the LICENSE of each project at the version pinned."""
OVERLAYS = ("compose.prod.local.yaml", "compose.isolated.yaml", "compose.paths.yaml")
NOTICES = (COMPOSE / "README.md", REPOSITORY / "docs" / "exploitation" / "chiffrement-chart.md")
ROOT = "/trust/root.crt"
MONITOR_KEY = "WATERFALL_MONITOR_DATABASE_PASSWORD"
"""The key of the Secret, and the variable of .env, of the password of the role of the exporter."""
MEMORY = "64m"
"""The bound of each exporter under Compose, about seven times the most that was read."""


def compose(name: str = "compose.prod.yaml") -> dict[str, Any]:
    """Read a Compose file, its tags of Compose read as plain values."""
    text = (COMPOSE / name).read_text(encoding="utf-8")
    return yaml.safe_load(re.sub(r"!(reset|override)\b", "", text))


def jobs(text: str) -> dict[str, dict[str, Any]]:
    """Give the jobs of a configuration of Prometheus, by their names."""
    return {job["job_name"]: job for job in yaml.safe_load(text)["scrape_configs"]}


def test_the_exporters_come_with_the_data_components_of_the_compose_in_tls() -> None:
    # « PostgreSQL et Redis sont collectés par un exportateur chacun […], livrés et actifs par
    # défaut avec les composants de données de la plateforme » ; « chaque flux nouveau est
    # chiffré » : PostgreSQL in sslmode=verify-full, Redis in rediss://, against the root.
    services = compose()["services"]
    postgres = services["postgres-exporter"]
    assert postgres["image"] == "${WATERFALL_MIRROR:-}" + IMAGES["postgres-exporter"]
    variables = postgres["environment"]
    assert variables["DATA_SOURCE_URI"] == (
        f"postgres:5432/postgres?sslmode=verify-full&sslrootcert={ROOT}"
    )
    assert variables["DATA_SOURCE_USER"] == "waterfall_monitor"
    assert variables["DATA_SOURCE_PASS"] == f"${{{MONITOR_KEY}:?set {MONITOR_KEY} in .env}}"
    assert postgres["depends_on"] == {
        "monitor-database-role": {"condition": "service_completed_successfully"}
    }
    redis = services["redis-exporter"]
    assert redis["image"] == "${WATERFALL_MIRROR:-}" + IMAGES["redis-exporter"]
    assert redis["environment"]["REDIS_ADDR"] == "rediss://redis:6379"
    assert redis["environment"]["REDIS_EXPORTER_TLS_CA_CERT_FILE"] == ROOT
    assert "WATERFALL_REDIS_PASSWORD" in redis["environment"]["REDIS_PASSWORD"]
    # Its /scrape?target= would reach any address with the password of Redis: not served.
    assert redis["environment"]["REDIS_EXPORTER_DISABLE_SCRAPE_ENDPOINT"] == "true"
    for name in EXPORTERS:
        assert services[name]["volumes"] == ["trust:/trust:ro"], name
        assert services[name]["restart"] == "unless-stopped", name
    # The role, made by the platform at each start, a platform installed before included.
    role = services["monitor-database-role"]
    assert role["command"][-1] == "--file=/monitor-database-role.sql"
    assert role["environment"]["PGDATABASE"] == "postgres"
    assert role["environment"]["PGSSLMODE"] == "verify-full"
    assert role["restart"] == "no"
    assert role["depends_on"] == {"postgres": {"condition": "service_healthy"}}


def test_prometheus_collects_the_exporters_of_the_compose() -> None:
    collected = jobs((COMPOSE / "prometheus.yml").read_text(encoding="utf-8"))
    for job, service in JOBS.items():
        assert collected[job] == {
            "job_name": job,
            "static_configs": [{"targets": [f"{service}-metrics:{EXPORTERS[service]}"]}],
        }


def test_the_role_of_the_exporter_reads_no_table_and_is_no_migration() -> None:
    # « l'exportateur de PostgreSQL lit par un rôle qui ne lit aucune donnée de projet » : a member
    # of pg_monitor, granted nothing else, created by the scripts of the platform alone — the
    # backend plays it on a database migrated (test_monitor_role_script.py).
    script = (COMPOSE / "monitor-database-role.sql").read_text(encoding="utf-8")
    grants = re.findall(r"^GRANT .*$", script, re.MULTILINE)
    assert grants == ["GRANT pg_monitor TO waterfall_monitor;"]
    assert "NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION" in script
    assert "\\getenv monitor_password MONITOR_DATABASE_PASSWORD" in script
    linked = REPOSITORY / "deploy" / "helm" / "waterfall" / "files" / "monitor-database-role.sql"
    assert linked.resolve() == (COMPOSE / "monitor-database-role.sql").resolve()
    migrations = REPOSITORY / "backend" / "src" / "waterfall" / "migrations" / "versions"
    assert migrations.is_dir()
    assert list(migrations.rglob("*.py"))
    assert not [
        path
        for path in migrations.rglob("*.py")
        if "waterfall_monitor" in path.read_text(encoding="utf-8")
    ]


def test_no_point_of_metrics_of_an_exporter_is_reached_by_the_door() -> None:
    # « aucun de ces points de métriques n'est joignable par l'entrée publique » : published by no
    # service, the overlays included, and routed by no door.
    for name in ("compose.prod.yaml", *OVERLAYS):
        services: dict[str, dict[str, Any]] = compose(name).get("services", {})
        for service, found in services.items():
            ports: list[object] = found.get("ports") or []
            published = " ".join(str(port) for port in ports)
            assert not re.search(r"\b(9187|9121)\b", published), (name, service)
        for exporter in EXPORTERS:
            assert "ports" not in services.get(exporter, {}), (name, exporter)
    door = (COMPOSE / "Caddyfile.prod").read_text(encoding="utf-8")
    assert "exporter" not in door


def test_the_notice_names_the_flows_of_the_exporters_under_tfx_09() -> None:
    # « que le tableau des flux de la notice nomme » : the collection in HTTP, and the exporter
    # reaching its component in TLS, under Compose and in the chart.
    for notice in NOTICES:
        rows = [
            line for line in notice.read_text(encoding="utf-8").splitlines() if line[:2] == "| "
        ]
        (head,) = [row for row in rows if row.startswith("| Flux TFX-09")]
        table = rows[rows.index(head) :]
        for component, said, port in (
            ("PostgreSQL", "`sslmode=verify-full`", 9187),
            ("Redis", "`rediss://`", 9121),
        ):
            (row,) = [row for row in table if row.startswith(f"| {component}, par son exportateur")]
            assert re.search(rf"-exporter(-metrics)?:{port}`", row), (notice, component)
            assert f"en TLS, {said} | HTTP |" in row, (notice, component)


def test_the_images_of_the_exporters_are_pinned_copied_and_their_licences_said() -> None:
    # « les images des exportateurs sont épinglées, recopiées pour le réseau isolé (WF-CMP-0030) et
    # leur licence inscrite » : the manifest Dependabot and the mirror follow, the list of the
    # isolated network, and the licence of each beside Redis's.
    manifest = (REPOSITORY / "deploy" / "images" / "Dockerfile").read_text(encoding="utf-8")
    isolated = (REPOSITORY / "docs" / "exploitation" / "reseau-isole.md").read_text(
        encoding="utf-8"
    )
    licences = (COMPOSE / "README.md").read_text(encoding="utf-8").replace("\n", " ")
    for exporter, image in IMAGES.items():
        assert f"FROM {image}\n" in manifest, exporter
        assert f"\n{image}\n" in isolated, exporter
        repository = image.split(":", 1)[0]
        assert f"`{repository}`, sous la licence {LICENCES[exporter]}" in licences, exporter


def test_the_memory_of_each_exporter_is_bounded_and_the_total_written() -> None:
    # « l'empreinte de chacun est mesurée et bornée, comme celle de Prometheus (US-2810) ».
    services = compose()["services"]
    for exporter in EXPORTERS:
        assert services[exporter]["mem_limit"] == MEMORY, exporter
        assert services[exporter]["environment"]["GOMEMLIMIT"] == "48MiB", exporter
    # The total at the limits, written with the measure.
    text = (COMPOSE / "compose.prod.yaml").read_text(encoding="utf-8")
    assert "5.9 GiB" in text


def test_the_stop_of_an_exporter_is_waited_for_by_nothing() -> None:
    # « l'arrêt d'un exportateur ne fait tomber ni l'écran d'état, ni une alerte de composant » : no
    # service waits for one; the alerts of the components read the up of the front, the API and
    # the worker, and what the API probes (test_alerts.py plays them with the exporters down).
    services = compose()["services"]
    for name, service in services.items():
        assert not set(service.get("depends_on", {})) & set(EXPORTERS), name
    alerts = (COMPOSE / "prometheus-alerts.yml").read_text(encoding="utf-8")
    assert set(re.findall(r'up\{job="(\w+)"\}', alerts)) == {"front", "api", "worker"}


@pytest.mark.chart
def test_the_chart_deploys_an_exporter_beside_each_data_component_of_its_own() -> None:
    objects = rendered()
    configuration = named(objects, "ConfigMap", "prometheus")["data"]["prometheus.yml"]
    collected = jobs(configuration)
    for job, exporter in JOBS.items():
        target = f"waterfall-{exporter}:{EXPORTERS[exporter]}"
        assert collected[job] == {"job_name": job, "static_configs": [{"targets": [target]}]}
        # Headless, as the Services of the metrics: nothing else is routed there.
        service = named(objects, "Service", exporter)["spec"]
        assert service["clusterIP"] == "None"
        assert [port["port"] for port in service["ports"]] == [EXPORTERS[exporter]]
        pod = named(objects, "Deployment", exporter)["spec"]["template"]["spec"]
        (each,) = pod["containers"]
        assert each["image"] == IMAGES[exporter]
        assert each["resources"] == {"limits": {"memory": "64Mi"}}
        # Under its limit, as under Compose: the Go runtime collects before the kernel kills.
        assert environment(each)["GOMEMLIMIT"] == "48MiB", exporter
        assert each["volumeMounts"] == [{"name": "trust", "mountPath": "/trust", "readOnly": True}]
        # The root alone of the Secret of the authority, never its key; no container of
        # initialisation, whose image of Waterfall an upgrade changes.
        assert pod["volumes"] == [
            {
                "name": "trust",
                "secret": {
                    "secretName": "waterfall-authority",
                    "items": [{"key": "ca.crt", "path": "root.crt"}],
                },
            }
        ]
        assert "initContainers" not in pod
    postgres = environment(container(objects, "Deployment", "postgres-exporter"))
    assert postgres["DATA_SOURCE_URI"] == (
        f"waterfall-postgres:5432/postgres?sslmode=verify-full&sslrootcert={ROOT}"
    )
    assert postgres["DATA_SOURCE_USER"] == "waterfall_monitor"
    assert postgres["DATA_SOURCE_PASS"] == {
        "secretKeyRef": {"name": "waterfall-secrets", "key": MONITOR_KEY}
    }
    redis = environment(container(objects, "Deployment", "redis-exporter"))
    assert redis["REDIS_ADDR"] == "rediss://waterfall-redis:6379"
    assert redis["REDIS_EXPORTER_TLS_CA_CERT_FILE"] == ROOT
    assert redis["REDIS_EXPORTER_DISABLE_SCRAPE_ENDPOINT"] == "true"
    # The role, by a hook of its own after the installation and each upgrade, on a base in place:
    # never before an upgrade, when the Secret of the chart has not its password yet.
    job = named(objects, "Job", "monitor-role")
    assert job["metadata"]["annotations"]["helm.sh/hook"] == "post-install,post-upgrade"
    (role,) = job["spec"]["template"]["spec"]["containers"]
    assert role["command"][-1].endswith("--file=/files/monitor-database-role.sql")
    assert environment(role)["MONITOR_DATABASE_PASSWORD"] == {
        "secretKeyRef": {"name": "waterfall-secrets", "key": MONITOR_KEY}
    }
    migrate = named(objects, "Job", "migrate")["spec"]["template"]["spec"]
    assert "monitor-database-role" not in [each["name"] for each in migrate["initContainers"]]
    # Neither the pod of PostgreSQL nor that of Redis holds an exporter: an upgrade that brings
    # them restarts neither (#4089).
    for component in ("postgres", "redis"):
        kind = "StatefulSet" if component == "postgres" else "Deployment"
        names = [
            each["name"]
            for each in named(objects, kind, component)["spec"]["template"]["spec"]["containers"]
        ]
        assert names == [component], component
    # The ingress routes none of them.
    for ingress in (item for item in objects if item["kind"] == "Ingress"):
        for rule in ingress["spec"]["rules"]:
            for path in rule["http"]["paths"]:
                assert "exporter" not in path["backend"]["service"]["name"]


OPERATOR_POSTGRESQL = {
    "secrets": {"existingSecret": "operator", "values": None},
    "postgresql": {"enabled": False, "host": "postgres.data.svc"},
    "restoreTest": {"egress": {"postgresql": [{"ipBlock": {"cidr": "10.0.0.4/32"}}]}},
    "transport": {"providedAuthority": "operator-roots"},
}
OPERATOR_REDIS = {
    "redis": {"enabled": False, "host": "redis.data.svc"},
    "transport": {"providedAuthority": "operator-roots"},
}


@pytest.mark.chart
@pytest.mark.parametrize(
    ("values", "absent", "present"),
    [
        (OPERATOR_POSTGRESQL, "postgres", "redis"),
        (OPERATOR_REDIS, "redis", "postgres"),
    ],
    ids=["postgresql", "redis"],
)
def test_with_a_component_of_the_operator_its_exporter_is_not_deployed(
    values: dict[str, Any], absent: str, present: str
) -> None:
    # « quand l'exploitant fournit sa base ou son Redis, l'exportateur correspondant n'est pas
    # déployé, sans réglage de plus » : nor collected, nor its role made, nor its password asked.
    objects = rendered(values)
    exporters = {
        item["metadata"]["labels"]["app.kubernetes.io/component"]
        for item in objects
        if item["kind"] in {"Deployment", "Service"}
        and item["metadata"]["labels"]["app.kubernetes.io/component"].endswith("-exporter")
    }
    assert exporters == {JOBS[present]}
    configuration = named(objects, "ConfigMap", "prometheus")["data"]["prometheus.yml"]
    assert absent not in jobs(configuration)
    assert present in jobs(configuration)
    if absent == "postgres":
        hooks = {
            item["metadata"]["labels"]["app.kubernetes.io/component"]
            for item in objects
            if item["kind"] == "Job"
        }
        assert "migrate" in hooks
        assert "monitor-role" not in hooks
        assert MONITOR_KEY not in yaml.safe_dump_all(objects)
    policies = {
        item["metadata"]["labels"]["app.kubernetes.io/component"]
        for item in objects
        if item["kind"] == "NetworkPolicy"
    }
    assert JOBS[present] in policies
    assert JOBS[absent] not in policies


PROMETHEUS_PODS = {
    "podSelector": {
        "matchLabels": {
            "app.kubernetes.io/name": "waterfall",
            "app.kubernetes.io/instance": "waterfall",
            "app.kubernetes.io/component": "prometheus",
        }
    }
}
PEERS = [
    {
        "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "monitoring"}},
        "podSelector": {"matchLabels": {"app.kubernetes.io/name": "prometheus"}},
    }
]
"""The pods of a Prometheus of the operator, in a namespace of their own."""
OPERATOR_PROMETHEUS = {"prometheus": {"enabled": False}, "grafana": {"prometheusUrl": "https://p"}}


def exporter_policies(objects: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Give the specification of the NetworkPolicy of each exporter, by its name."""
    return {exporter: named(objects, "NetworkPolicy", exporter)["spec"] for exporter in EXPORTERS}


@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.chart
def test_the_chart_opens_the_port_of_each_exporter_to_its_prometheus_alone() -> None:
    # #6103: as the management of Keycloak, the metrics of an exporter, and the /probe?target= of
    # postgres_exporter, which reaches any address it is given, are reached by Prometheus alone.
    for exporter, found in exporter_policies(rendered()).items():
        assert found["podSelector"]["matchLabels"]["app.kubernetes.io/component"] == exporter
        assert found["policyTypes"] == ["Ingress"]
        port = [{"protocol": "TCP", "port": EXPORTERS[exporter]}]
        assert found["ingress"] == [{"from": [PROMETHEUS_PODS], "ports": port}], exporter
    # The trial of the chart holds that the API, another pod, does not reach them.
    plan = charttrial.chart_plan(dict.fromkeys(charttrial.PODS, "10.244.0.9"))
    for exporter, port in EXPORTERS.items():
        assert plan.closed[exporter] == (f"waterfall-{exporter}", port)
    # With the Prometheus of the chart, the peers of the operator are not read.
    ignored = exporter_policies(rendered({"prometheus": {"exportersFrom": PEERS}}))
    assert all(found["ingress"][0]["from"] == [PROMETHEUS_PODS] for found in ignored.values())


@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.chart
def test_with_the_prometheus_of_the_operator_the_exporters_open_to_the_peers_given() -> None:
    # None given, the default: no pod reaches them.
    for found in exporter_policies(rendered(OPERATOR_PROMETHEUS)).values():
        assert found["ingress"] == []
    operator = {**OPERATOR_PROMETHEUS, "prometheus": {"enabled": False, "exportersFrom": PEERS}}
    for exporter, found in exporter_policies(rendered(operator)).items():
        port = [{"protocol": "TCP", "port": EXPORTERS[exporter]}]
        assert found["ingress"] == [{"from": PEERS, "ports": port}], exporter


GO = {
    ("StatefulSet", "prometheus", "prometheus"): "prometheus.resources",
    ("Deployment", "alertmanager", "alertmanager"): "alertmanager.resources",
    ("Deployment", "grafana", "grafana"): "grafana.resources",
    ("Deployment", "front", "front-proxy"): "front.proxyResources",
    ("StatefulSet", "storage", "storage-proxy"): "storage.proxyResources",
    ("Deployment", "postgres-exporter", "postgres-exporter"): "postgresql.exporterResources",
    ("Deployment", "redis-exporter", "redis-exporter"): "redis.exporterResources",
}
"""The containers of the chart written in Go — Prometheus, Alertmanager, Grafana, Caddy, the
exporters —, by their workload, their component and their name, with the value of their
resources."""


def go_limits(objects: list[dict[str, Any]]) -> dict[str, str | None]:
    """Give the GOMEMLIMIT of each container in Go, None when it has none, by its name."""
    limits: dict[str, str | None] = {}
    for kind, component, name in GO:
        pod = named(objects, kind, component)["spec"]["template"]["spec"]
        (each,) = [item for item in pod["containers"] if item["name"] == name]
        limits[name] = {item["name"]: item.get("value") for item in each.get("env", [])}.get(
            "GOMEMLIMIT"
        )
    return limits


def given(path: str, memory: str | int) -> dict[str, Any]:
    """Give the values that set the limit of memory of the resources a dotted path names."""
    section, key = path.split(".")
    return {section: {key: {"limits": {"memory": memory}}}}


@pytest.mark.chart
def test_each_component_in_go_collects_under_three_quarters_of_its_limit_of_memory() -> None:
    # #6100: the Go runtime does not see the limit of its cgroup; told three quarters of it, as
    # under Compose (GOMEMLIMIT beside each mem_limit), it collects before the kernel kills. A
    # container without a limit, the default for the proxies, is told none; the supervision is
    # bounded as under Compose, 512m, 128m and 512m ([US-4410], #6143).
    assert go_limits(rendered()) == {
        "prometheus": "384MiB",
        "alertmanager": "96MiB",
        "grafana": "384MiB",
        "front-proxy": None,
        "storage-proxy": None,
        "postgres-exporter": "48MiB",
        "redis-exporter": "48MiB",
    }
    values: dict[str, Any] = {}
    for path, memory in zip(
        GO.values(), ("512Mi", "128Mi", "1.5Gi", "100M", "64Mi", "128Mi", "1Gi"), strict=True
    ):
        values = chart.merged(values, given(path, memory))
    assert go_limits(rendered(values)) == {
        "prometheus": "384MiB",
        "alertmanager": "96MiB",
        "grafana": "1152MiB",
        # Three quarters of 100 MB fall on no MiB: in bytes.
        "front-proxy": "75000000",
        "storage-proxy": "48MiB",
        "postgres-exporter": "96MiB",
        "redis-exporter": "768MiB",
    }
    # A number of bytes written bare, which YAML reads as a number.
    bare = go_limits(rendered(given("grafana.resources", 536870912)))
    assert bare["grafana"] == "384MiB"


@pytest.mark.chart
def test_a_limit_of_memory_that_is_no_quantity_of_bytes_stops_the_rendering() -> None:
    with pytest.raises(ChartError, match=r"grafana\.resources\.limits\.memory.*\"512 MB\""):
        rendered(given("grafana.resources", "512 MB"))


@pytest.mark.chart
@pytest.mark.story("US-4860")
def test_every_suffix_kubernetes_reads_as_bytes_is_given_its_three_quarters() -> None:
    # A limit the cluster accepts must not fail `helm upgrade`: the binary and decimal suffixes up
    # to the exa, and the exponent form.
    for memory, expected in (
        ("1Ei", "824633720832MiB"),
        ("1Pi", "805306368MiB"),
        ("1E", "750000000000000000"),
        ("1P", "750000000000000"),
        ("2e9", "1500000000"),
        # [US-4860] #6142: an exponent in upper case, and a decimal with an exponent.
        ("1E9", "750000000"),
        ("1.5e3", "1125"),
    ):
        assert go_limits(rendered(given("grafana.resources", memory)))["grafana"] == expected


@pytest.mark.chart
@pytest.mark.parametrize("memory", ["0", "1", "500m"])
def test_a_limit_whose_three_quarters_fall_on_no_byte_or_in_milli_stops_the_rendering(
    memory: str,
) -> None:
    # GOMEMLIMIT of 0 makes the Go runtime collect without ceasing; milli-bytes are no memory.
    with pytest.raises(ChartError, match=rf"grafana\.resources\.limits\.memory.*\"{memory}\""):
        rendered(given("grafana.resources", memory))


@pytest.mark.chart
def test_the_chart_bounds_the_supervision_by_default_as_the_compose_does() -> None:
    # [US-4410] #6143: without a limit, the helper gives GOMEMLIMIT to none of the three, and the
    # fix of #6100 has no effect on them unless the operator sets one.
    services = compose()["services"]
    kubernetes = {"512m": "512Mi", "128m": "128Mi"}
    objects = rendered()
    for kind, component, _ in list(GO)[:3]:
        pod = named(objects, kind, component)["spec"]["template"]["spec"]
        (each,) = [item for item in pod["containers"] if item["name"] == component]
        assert each["resources"]["limits"]["memory"] == kubernetes[services[component]["mem_limit"]]


def test_the_exporters_listen_on_a_network_that_prometheus_alone_joins() -> None:
    # [US-4410] #6143: the Compose has no NetworkPolicy; a network of their own, as keycloak's
    # management, stands for it. The exporters keep the network of the platform to reach their
    # component, and listen at their name on the other; the trial of the transport tries that the
    # API reaches neither 9187 nor 9121.
    found = compose()
    assert found["networks"]["exporters"] == {"internal": True}
    joining = {
        name
        for name, service in found["services"].items()
        if "exporters" in service.get("networks", {})
    }
    assert joining == {"prometheus", *EXPORTERS}
    metrics = {
        "postgres-exporter": ("postgres-exporter-metrics", 9187),
        "redis-exporter": ("redis-exporter-metrics", 9121),
    }
    for exporter, (alias, port) in metrics.items():
        service = found["services"][exporter]
        assert service["networks"] == {"default": {}, "exporters": {"aliases": [alias]}}
        listened = [*service.get("command", []), *service["environment"].values()]
        assert any(f"{alias}:{port}" in str(word) for word in listened), exporter
    collected = jobs((COMPOSE / "prometheus.yml").read_text(encoding="utf-8"))
    for job, exporter in JOBS.items():
        alias, port = metrics[exporter]
        assert collected[job]["static_configs"] == [{"targets": [f"{alias}:{port}"]}]
    for exporter, port in EXPORTERS.items():
        assert transport.COMPOSE.closed[exporter] == (exporter, port)
