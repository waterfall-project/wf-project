# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Alertmanager and Grafana in the chart (US-2880, WF-OBS-0030).

The chart runs the Alertmanager and the Grafana of compose.prod.yaml, the same images, the same
script and the same dashboard (files/ links to deploy/compose), on the values the operator gives:
the mail server of the alerts, and the account of the dashboard, whose password is a key of the
Secret of the platform, without which the chart does not render. Selected by the marker ``chart``
(``make test-chart``): they need Helm.
"""

import json
import os
import subprocess
from typing import TYPE_CHECKING, Any

import pytest
import yaml
from dashboards import DASHBOARDS, board
from test_alerts import by_compose, checked_configuration
from test_chartprometheus import PRODUCTION, configuration, container, environment, named, rendered
from test_exporters import OPERATOR_POSTGRESQL, OPERATOR_REDIS
from test_notification import accepted

from wftools.chart import SECRET_KEYS, ChartError

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.chart]

DASHBOARD_KEY = "WATERFALL_GRAFANA_ADMIN_PASSWORD"
MIRROR = "${WATERFALL_MIRROR:-}"
SMTP = {
    "host": "smtp.example.test:587",
    "from": "waterfall@example.test",
    "recipient": "exploitation@example.test",
}


@pytest.fixture(scope="module")
def objects() -> list[dict[str, Any]]:
    return rendered()


def image_of(service: str) -> str:
    """Give the image the Compose runs for a service, without its mirror."""
    services = yaml.safe_load(PRODUCTION.read_text(encoding="utf-8"))["services"]
    return str(services[service]["image"]).removeprefix(MIRROR)


@pytest.mark.story("US-2880")
def test_the_chart_runs_the_alertmanager_of_the_compose_by_its_script(
    objects: list[dict[str, Any]],
) -> None:
    alertmanager = container(objects, "Deployment", "alertmanager")
    assert alertmanager["image"] == image_of("alertmanager")
    assert alertmanager["command"] == ["/bin/sh", "/etc/waterfall/alertmanager.sh"]
    assert "--storage.path=/alertmanager" in alertmanager["args"]
    mounts = {mount["name"]: mount["mountPath"] for mount in alertmanager["volumeMounts"]}
    # In TLS alone, with the certificate its container of initialisation issues (US-2840).
    assert mounts == {"script": "/etc/waterfall", "state": "/alertmanager", "certificates": "/tls"}
    assert "--web.config.file=/etc/waterfall/alertmanager-web.yml" in alertmanager["args"]
    script = named(objects, "ConfigMap", "alertmanager")["data"]["alertmanager.sh"]
    compose = (PRODUCTION.parent / "alertmanager.sh").read_text(encoding="utf-8")
    assert script == compose.rstrip("\n")
    (service,) = named(objects, "Service", "alertmanager")["spec"]["ports"]
    assert service["port"] == 9093


@pytest.mark.story("US-2880")
def test_prometheus_sends_its_alerts_to_the_alertmanager_of_the_chart(
    objects: list[dict[str, Any]], tmp_path: Path
) -> None:
    text = configuration(objects)["prometheus.yml"]
    (manager,) = yaml.safe_load(text)["alerting"]["alertmanagers"]
    name = named(objects, "Service", "alertmanager")["metadata"]["name"]
    assert manager["static_configs"] == [{"targets": [f"{name}:9093"]}]
    for file, content in configuration(objects).items():
        (tmp_path / file).write_text(content, encoding="utf-8")
    checked = checked_configuration(tmp_path / "prometheus.yml")
    assert checked.returncode == 0, checked.stdout + checked.stderr
    # The Compose's, which the chart's is written from, names its own service.
    by_compose(tmp_path / "compose")
    assert yaml.safe_load((tmp_path / "compose" / "prometheus.yml").read_text())["alerting"]


def started_as_the_pod_does(objects: list[dict[str, Any]], folder: Path) -> None:
    """Run the script of the ConfigMap with the variables of the container, on nothing."""
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "alertmanager.sh"
    script.write_text(
        named(objects, "ConfigMap", "alertmanager")["data"]["alertmanager.sh"], encoding="utf-8"
    )
    variables = environment(container(objects, "Deployment", "alertmanager"))
    given = {name: value for name, value in variables.items() if isinstance(value, str)}
    done = subprocess.run(
        ["sh", str(script)],
        env={
            "PATH": os.environ["PATH"],
            "RENDERED": str(folder),
            "ALERTMANAGER": "true",
            **given,
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr


@pytest.mark.story("US-2880")
def test_the_chart_notifies_nothing_without_a_server_and_by_e_mail_through_the_one_it_names(
    objects: list[dict[str, Any]], tmp_path: Path
) -> None:
    # The values are those of the Compose: nothing without a host; with one, each alert by e-mail.
    started_as_the_pod_does(objects, tmp_path / "without")
    assert accepted(tmp_path / "without")["receivers"] == [{"name": "operator"}]
    named_server = rendered({"alertmanager": {"smtp": SMTP}})
    started_as_the_pod_does(named_server, tmp_path / "with")
    configuration_written = accepted(tmp_path / "with")
    assert configuration_written["global"]["smtp_smarthost"] == "smtp.example.test:587"
    assert configuration_written["global"]["smtp_from"] == "waterfall@example.test"
    assert configuration_written["receivers"][0]["email_configs"][0]["to"] == (
        "exploitation@example.test"
    )


@pytest.mark.story("US-2880")
def test_the_password_of_the_mail_server_is_read_from_the_secret_where_nothing_requires_it(
    objects: list[dict[str, Any]],
) -> None:
    variables = environment(container(objects, "Deployment", "alertmanager"))
    password = variables["WATERFALL_ALERT_SMTP_PASSWORD"]["secretKeyRef"]
    assert password["key"] == "WATERFALL_ALERT_SMTP_PASSWORD"
    assert password["optional"] is True
    secret = named(objects, "Secret", "secrets")
    assert "WATERFALL_ALERT_SMTP_PASSWORD" not in secret["stringData"]
    key = "WATERFALL_ALERT_SMTP_PASSWORD"
    given = rendered({"secrets": {"values": {key: "from-the-values"}}})
    secret = named(given, "Secret", "secrets")
    assert secret["stringData"][key] == "from-the-values"
    assert password["name"] == secret["metadata"]["name"]


@pytest.mark.story("US-2880")
def test_the_chart_runs_the_grafana_of_the_compose_on_its_dashboard_and_its_one_source(
    objects: list[dict[str, Any]],
) -> None:
    grafana = container(objects, "Deployment", "grafana")
    assert grafana["image"] == image_of("grafana")
    data = named(objects, "ConfigMap", "grafana")["data"]
    # The five dashboards of the Compose, the same files (US-4430), each under its own key.
    for name in DASHBOARDS:
        assert json.loads(data[f"{name}.json"]) == board(name)
    mounted = {
        mount["mountPath"]
        for mount in grafana["volumeMounts"]
        if mount["mountPath"].startswith("/var/lib/waterfall-dashboards/")
    }
    assert mounted == {f"/var/lib/waterfall-dashboards/{name}.json" for name in DASHBOARDS}
    (source,) = yaml.safe_load(data["datasource.yml"])["datasources"]
    prometheus = named(objects, "Service", "prometheus")["metadata"]["name"]
    # In HTTPS, its certificate checked against the root of the platform, which the Secret of its
    # own certificate holds beside it (US-2840, TFX-14, US-2850).
    assert (source["type"], source["uid"], source["url"]) == (
        "prometheus",
        "prometheus",
        f"https://{prometheus}:9090",
    )
    assert source["jsonData"] == {"tlsAuthWithCACert": True}
    assert source["secureJsonData"] == {"tlsCACert": "$__file{/tls/ca.crt}"}
    mounted = {mount["mountPath"] for mount in grafana["volumeMounts"]}
    assert "/var/lib/waterfall-dashboards/platform.json" in mounted
    other = rendered({"grafana": {"prometheusUrl": "http://prometheus.operator:9090"}})
    (source,) = yaml.safe_load(named(other, "ConfigMap", "grafana")["data"]["datasource.yml"])[
        "datasources"
    ]
    assert source["url"] == "http://prometheus.operator:9090"


@pytest.mark.story("US-2880")
@pytest.mark.story("US-5610")
@pytest.mark.story("US-5650")
def test_grafana_has_its_own_account_whose_password_is_a_secret_the_chart_cannot_do_without(
    objects: list[dict[str, Any]],
) -> None:
    # Proper to US-2880: the password of the account of the dashboard, outside the identity
    # provider, is a secret of the deployment; without it, the chart does not render, as the Compose
    # does not start.
    assert DASHBOARD_KEY in SECRET_KEYS
    variables = environment(container(objects, "Deployment", "grafana"))
    assert variables["GF_SECURITY_ADMIN_PASSWORD"]["secretKeyRef"]["key"] == DASHBOARD_KEY
    assert variables["GF_SECURITY_ADMIN_USER"] == "operator"
    assert variables["GF_AUTH_ANONYMOUS_ENABLED"] == "false"
    # US-5610, #7460: as in the Compose, no password in Authorization: Basic.
    assert variables["GF_AUTH_BASIC_ENABLED"] == "false"
    # US-5650, #7497: nor its metrics to whoever asks the Ingress for /grafana/metrics.
    assert variables["GF_METRICS_ENABLED"] == "false"
    # US-5700, #7527: nor its version in its health and buildInfo without a session.
    assert variables["GF_AUTH_ANONYMOUS_HIDE_VERSION"] == "true"
    assert variables["GF_USERS_ALLOW_SIGN_UP"] == "false"
    assert variables["GF_SECURITY_COOKIE_SECURE"] == "true"
    assert not [name for name in variables if name.startswith(("GF_AUTH_GENERIC", "GF_DATABASE"))]
    with pytest.raises(ChartError, match=rf"secrets\.values\.{DASHBOARD_KEY}"):
        rendered({"secrets": {"values": {DASHBOARD_KEY: ""}}})


@pytest.mark.story("US-5650")
def test_the_prometheus_of_the_chart_does_not_collect_grafana_whose_metrics_are_off(
    objects: list[dict[str, Any]],
) -> None:
    # #7497: as in the Compose (test_notification.py), they are off because nothing reads them.
    collected = yaml.safe_load(configuration(objects)["prometheus.yml"])["scrape_configs"]
    assert collected
    assert "grafana" not in json.dumps(collected)


@pytest.mark.story("US-5700")
def test_the_probes_of_grafana_read_its_health_inside_the_cluster(
    objects: list[dict[str, Any]],
) -> None:
    # #7527: « les contrôles de santé le lisent toujours de l'intérieur »: the pod, not the Ingress.
    served = container(objects, "Deployment", "grafana")
    for probe in ("readinessProbe", "livenessProbe"):
        asked = served[probe]["httpGet"]
        assert asked == {"path": "/grafana/api/health", "port": "https", "scheme": "HTTPS"}, probe


@pytest.mark.story("US-2880")
def test_grafana_reads_neither_postgresql_nor_redis_and_keeps_nothing(
    objects: list[dict[str, Any]],
) -> None:
    # It stays served when they are down: no init container waits for them — its certificate is
    # a Secret (US-2850) —, no address of theirs.
    pod = named(objects, "Deployment", "grafana")["spec"]["template"]["spec"]
    assert "initContainers" not in pod
    # The files of the dashboards of the two components are mounted, and named so: they are read by
    # Prometheus, not by Grafana.
    read = {
        **pod,
        "containers": [
            {
                **each,
                "volumeMounts": [
                    mount
                    for mount in each.get("volumeMounts", [])
                    if not mount.get("subPath", "").endswith(".json")
                ],
            }
            for each in pod["containers"]
        ],
    }
    text = yaml.safe_dump(read)
    assert "postgres" not in text.lower()
    assert "redis" not in text.lower()
    assert [volume for volume in pod["volumes"] if "emptyDir" in volume]
    assert "persistentVolumeClaim" not in text


@pytest.mark.story("US-2880")
def test_without_its_prometheus_grafana_reads_the_one_the_values_name_and_alertmanager_stays() -> (
    None
):
    # prometheus.enabled false leaves the collection to a Prometheus of the operator: Grafana reads
    # the one grafana.prometheusUrl names, and the chart refuses to render without it, as a source
    # on a Service that does not exist would leave the dashboard empty. Alertmanager stays, and the
    # ConfigMap the operator's Prometheus reads still sends its alerts to it.
    with pytest.raises(ChartError, match=r"grafana\.prometheusUrl"):
        rendered({"prometheus": {"enabled": False}})
    url = "http://prometheus.operator:9090"
    objects = rendered({"prometheus": {"enabled": False}, "grafana": {"prometheusUrl": url}})
    (source,) = yaml.safe_load(named(objects, "ConfigMap", "grafana")["data"]["datasource.yml"])[
        "datasources"
    ]
    assert source["url"] == url
    alertmanager = named(objects, "Service", "alertmanager")["metadata"]["name"]
    assert named(objects, "Deployment", "alertmanager")
    sent = yaml.safe_load(named(objects, "ConfigMap", "prometheus")["data"]["prometheus.yml"])
    (manager,) = sent["alerting"]["alertmanagers"]
    assert manager["static_configs"] == [{"targets": [f"{alertmanager}:9093"]}]


OPERATOR_STORAGE = {
    "secrets": {"existingSecret": "operator", "values": None},
    "storage": {"enabled": False, "address": "https://storage.data.svc:3900"},
    "restoreTest": {"egress": {"storage": [{"ipBlock": {"cidr": "10.0.0.5/32"}}]}},
    "transport": {"providedAuthority": "operator-roots"},
}


def check_the_platform_shows_its_storage_without_garage(
    platform: dict[str, Any], objects: list[dict[str, Any]]
) -> None:
    """Hold that the storage panels of the platform are fed where nothing collects Garage (#6180).

    They read what the API of the platform measures of its storage, whoever provides it, not what
    Garage exposes: Prometheus still collects the API, and no panel asks Garage.
    """
    read = {
        panel["title"]: " ".join(target["expr"] for target in panel["targets"])
        for panel in platform["panels"]
        if panel["type"] != "row"
    }
    storage = ("Stockage : occupation", "Stockage : volume employé")
    assert all("waterfall_storage_used_bytes" in read[title] for title in storage)
    assert not [
        title for title, asked in read.items() if "garage_" in asked or 'job="storage"' in asked
    ]
    scraped = yaml.safe_load(configuration(objects)["prometheus.yml"])["scrape_configs"]
    jobs = {job["job_name"] for job in scraped}
    assert "api" in jobs
    assert "storage" not in jobs


@pytest.mark.story("US-4430")
@pytest.mark.story("US-4860")
@pytest.mark.parametrize(
    ("values", "absent"),
    [(OPERATOR_POSTGRESQL, "postgresql"), (OPERATOR_REDIS, "redis"), (OPERATOR_STORAGE, "storage")],
    ids=["postgresql", "redis", "storage"],
)
def test_the_dashboard_of_a_component_the_operator_provides_is_not_delivered(
    values: dict[str, Any], absent: str
) -> None:
    # « ceux de PostgreSQL et de Redis ne sont pas livrés quand leurs exportateurs sont
    # désactivés » : the collection follows the values that deliver the component (the storage's
    # too: Garage is collected under storage.enabled), and so do the dashboards, which would show a
    # component nothing collects; the others stay, the dashboard of
    # the platform with its alerts among them, served as before (WF-OBS-0030).
    objects = rendered(values)
    data = named(objects, "ConfigMap", "grafana")["data"]
    delivered = {key.removesuffix(".json") for key in data if key.endswith(".json")}
    assert delivered == set(DASHBOARDS) - {absent}
    grafana = container(objects, "Deployment", "grafana")
    mounted = {
        mount["subPath"]
        for mount in grafana["volumeMounts"]
        if mount.get("subPath", "").endswith(".json")
    }
    assert mounted == {f"{name}.json" for name in delivered}
    platform = json.loads(data["platform.json"])
    assert platform == board("platform")
    if absent == "storage":
        check_the_platform_shows_its_storage_without_garage(platform, objects)
    # The pod is the same but for them: its checksum follows what it delivers.
    annotation = "checksum/configuration"
    template = named(objects, "Deployment", "grafana")["spec"]["template"]
    complete = named(rendered(), "Deployment", "grafana")["spec"]["template"]
    assert (
        template["metadata"]["annotations"][annotation]
        != complete["metadata"]["annotations"][annotation]
    )
