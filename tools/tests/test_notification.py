# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The notification of the alerts and the dashboard of the operator, under Compose (US-2880).

Alertmanager notifies each alert of Prometheus by e-mail, through the mail server the environment
names, and notifies nothing without one (alertmanager.sh). Grafana serves the dashboard the platform
delivers, on the one source that is Prometheus, with an account of its own, outside the identity
provider, whose password .env must hold. The configuration Alertmanager starts with is checked by
amtool, that of the release the platform runs; the alert the dashboard shows is played by promtool.
The chart's side is in test_chartnotification.py.
"""

import json
import os
import re
import stat
import subprocess
from typing import TYPE_CHECKING, Any

import pytest
import yaml
from dashboards import DASHBOARDS, board
from test_alerts import by_compose, checked_configuration, promtool
from test_supervision import COMPOSE, PRODUCTION, SERVICE, TEMPLATE, environment, services

from wftools import REPOSITORY, kubetools

if TYPE_CHECKING:
    from pathlib import Path

START = COMPOSE / "alertmanager.sh"
CADDYFILE = COMPOSE / "Caddyfile.prod"
DASHBOARD = DASHBOARDS["platform"]
DATASOURCE = COMPOSE / "grafana-datasource.yml"
PROVIDERS = COMPOSE / "grafana-dashboards.yml"
# What Alertmanager serves in TLS with, and what its health check reaches it with (US-2840).
TLS = ("alertmanager-web.yml", "alertmanager-client.yml")
SERVER = {
    "WATERFALL_ALERT_SMTP_HOST": "smtp.example.test:587",
    "WATERFALL_ALERT_SMTP_FROM": "waterfall@example.test",
    "WATERFALL_ALERT_RECIPIENT": "exploitation@example.test",
}


def started(folder: Path, **given: str) -> subprocess.CompletedProcess[str]:
    """Start Alertmanager as the Compose does, with the environment given, on nothing."""
    variables = {
        "PATH": os.environ["PATH"],
        "RENDERED": str(folder),
        "ALERTMANAGER": "echo",
        **given,
    }
    return subprocess.run(
        ["sh", str(START), "--storage.path=/alertmanager"],
        env=variables,
        capture_output=True,
        text=True,
        check=False,
    )


def accepted(folder: Path) -> dict[str, Any]:
    """Have amtool, that of the release the platform runs, check the configuration; read it."""
    path = folder / "alertmanager.yml"
    checked = subprocess.run(
        [str(kubetools.installed("amtool")), "check-config", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert checked.returncode == 0, checked.stdout + checked.stderr
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.mark.story("US-2880")
def test_without_a_mail_server_alertmanager_notifies_nothing(tmp_path: Path) -> None:
    # Proper to US-2880: « sans serveur, il ne notifie rien et les alertes restent sur l'écran et le
    # tableau de bord » : a receiver that holds no e-mail, whatever else the environment says.
    for given in ({}, {"WATERFALL_ALERT_RECIPIENT": "exploitation@example.test"}):
        done = started(tmp_path, **given)
        assert done.returncode == 0, done.stderr
        assert "no alert is notified" in done.stderr
        configuration = accepted(tmp_path)
        assert configuration["route"]["receiver"] == "operator"
        assert configuration["receivers"] == [{"name": "operator"}]
        assert "global" not in configuration


@pytest.mark.story("US-2880")
def test_each_alert_is_notified_by_e_mail_through_the_server_the_environment_names(
    tmp_path: Path,
) -> None:
    # Proper to US-2880: Alertmanager notifies each alert by e-mail, by the mail server the values
    # name; the end of an alert is notified too. It hands over with the arguments it is given.
    done = started(tmp_path, **SERVER)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == [
        f"--config.file={tmp_path / 'alertmanager.yml'}",
        "--storage.path=/alertmanager",
    ]
    configuration = accepted(tmp_path)
    assert configuration["global"] == {
        "smtp_smarthost": "smtp.example.test:587",
        "smtp_from": "waterfall@example.test",
        "smtp_require_tls": True,
    }
    assert configuration["route"]["receiver"] == "operator"
    assert configuration["route"]["group_by"] == ["alertname", "component"]
    assert configuration["receivers"] == [
        {
            "name": "operator",
            "email_configs": [{"to": "exploitation@example.test", "send_resolved": True}],
        }
    ]
    plain = accepted_after(tmp_path, WATERFALL_ALERT_SMTP_REQUIRE_TLS="false")
    assert plain["global"]["smtp_require_tls"] is False


def accepted_after(folder: Path, **given: str) -> dict[str, Any]:
    """Start Alertmanager on a server and the values given over it, and check what it writes."""
    done = started(folder, **{**SERVER, **given})
    assert done.returncode == 0, done.stderr
    return accepted(folder)


@pytest.mark.story("US-2880")
def test_the_password_of_the_mail_server_is_read_from_a_file_of_its_own(tmp_path: Path) -> None:
    hard = "p@ss 'w\"ord\\ $(x) #1"
    configuration = accepted_after(
        tmp_path,
        WATERFALL_ALERT_SMTP_USER="alerts@example.test",
        WATERFALL_ALERT_SMTP_PASSWORD=hard,
    )
    written = tmp_path / "smtp-password"
    assert configuration["global"]["smtp_auth_username"] == "alerts@example.test"
    assert configuration["global"]["smtp_auth_password_file"] == str(written)
    assert written.read_text(encoding="utf-8") == hard
    assert stat.S_IMODE(written.stat().st_mode) == 0o600
    assert hard not in (tmp_path / "alertmanager.yml").read_text(encoding="utf-8")
    # A start that does not ask to sign in leaves no password of an earlier one behind.
    accepted_after(tmp_path)
    assert not written.exists()


@pytest.mark.story("US-2880")
@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("WATERFALL_ALERT_SMTP_HOST", "smtp.example.test"),
        ("WATERFALL_ALERT_SMTP_HOST", "smtp.example.test:587\nx: y"),
        ("WATERFALL_ALERT_SMTP_HOST", "smtp'.example.test:25"),
        ("WATERFALL_ALERT_SMTP_FROM", ""),
        ("WATERFALL_ALERT_SMTP_FROM", "waterfall"),
        ("WATERFALL_ALERT_RECIPIENT", ""),
        ("WATERFALL_ALERT_RECIPIENT", "a'b@example.test"),
        ("WATERFALL_ALERT_RECIPIENT", "a@example.test\nb@example.test"),
        ("WATERFALL_ALERT_RECIPIENT", "a@example.test,b@example.test"),
        ("WATERFALL_ALERT_SMTP_REQUIRE_TLS", "yes"),
        ("WATERFALL_ALERT_SMTP_USER", "al ice"),
    ],
)
def test_a_value_that_is_not_what_it_must_be_stops_the_start_naming_it(
    tmp_path: Path, name: str, value: str
) -> None:
    done = started(tmp_path, **{"WATERFALL_ALERT_SMTP_PASSWORD": "x", **SERVER, name: value})
    assert done.returncode == 2
    assert name in done.stderr
    assert done.stdout == ""


@pytest.mark.story("US-2880")
def test_a_user_without_its_password_or_a_password_of_several_lines_stops_the_start(
    tmp_path: Path,
) -> None:
    user = {**SERVER, "WATERFALL_ALERT_SMTP_USER": "alerts"}
    for password in ("", "one\ntwo"):
        done = started(tmp_path, **user, WATERFALL_ALERT_SMTP_PASSWORD=password)
        assert done.returncode == 2
        assert "WATERFALL_ALERT_SMTP_PASSWORD" in done.stderr
        assert done.stdout == ""


@pytest.mark.story("US-2880")
def test_alertmanager_is_a_service_of_the_platform_that_prometheus_sends_its_alerts_to() -> None:
    alertmanager = services()["alertmanager"]
    assert alertmanager["entrypoint"] == ["/bin/sh", "/etc/waterfall/alertmanager.sh"]
    assert "ports" not in alertmanager
    assert alertmanager["restart"] == "unless-stopped"
    assert [str(volume) for volume in alertmanager["volumes"]] == [
        "./alertmanager.sh:/etc/waterfall/alertmanager.sh:ro",
        # In TLS alone, with the certificate the authority issues it, its health checked so
        # (US-2840, #4508).
        *(f"./{name}:/etc/waterfall/{name}:ro" for name in TLS),
        "alertmanager-data:/alertmanager",
        "certificates-alertmanager:/tls:ro",
    ]
    assert "--web.config.file=/etc/waterfall/alertmanager-web.yml" in alertmanager["command"]
    served = yaml.safe_load((COMPOSE / TLS[0]).read_text(encoding="utf-8"))
    pair = {"cert_file": "/tls/tls.crt", "key_file": "/tls/tls.key"}
    assert served == {"tls_server_config": pair}
    assert "https://localhost:9093" in " ".join(alertmanager["healthcheck"]["test"])
    variables = environment("alertmanager")
    assert variables == {
        # The Go runtime collects before the limit of memory of the service kills it (US-2810).
        "GOMEMLIMIT": "100MiB",
        "WATERFALL_ALERT_SMTP_HOST": "${WATERFALL_ALERT_SMTP_HOST:-}",
        "WATERFALL_ALERT_SMTP_FROM": "${WATERFALL_ALERT_SMTP_FROM:-}",
        "WATERFALL_ALERT_RECIPIENT": "${WATERFALL_ALERT_RECIPIENT:-}",
        "WATERFALL_ALERT_SMTP_REQUIRE_TLS": "${WATERFALL_ALERT_SMTP_REQUIRE_TLS:-true}",
        "WATERFALL_ALERT_SMTP_USER": "${WATERFALL_ALERT_SMTP_USER:-}",
        "WATERFALL_ALERT_SMTP_PASSWORD": "${WATERFALL_ALERT_SMTP_PASSWORD:-}",
    }
    configuration = yaml.safe_load((COMPOSE / "prometheus.yml").read_text(encoding="utf-8"))
    (manager,) = configuration["alerting"]["alertmanagers"]
    assert manager["static_configs"] == [{"targets": ["alertmanager:9093"]}]
    # Prometheus sends the alerts in HTTPS, checking the certificate against the root (US-2840).
    assert (manager["scheme"], manager["tls_config"]) == ("https", {"ca_file": "/tls/ca.crt"})
    assert "alertmanager-data" in yaml.safe_load(PRODUCTION.read_text(encoding="utf-8"))["volumes"]
    template = TEMPLATE.read_text(encoding="utf-8")
    for name in (
        "WATERFALL_ALERT_SMTP_HOST",
        "WATERFALL_ALERT_SMTP_FROM",
        "WATERFALL_ALERT_RECIPIENT",
    ):
        assert re.search(rf"^{name}=$", template, re.MULTILINE), name


@pytest.mark.story("US-2880")
def test_the_service_platform_runs_the_same_alertmanager_and_grafana_on_the_same_files() -> None:
    # As for Prometheus (test_supervision.py): the same image, the same script, the same mounts,
    # for the tests that read them (the profile supervision), the volumes of state left out.
    for name in ("alertmanager", "grafana"):
        production = services()[name]
        beside = services(SERVICE)[name]
        assert beside["image"] == production["image"], name
        assert beside["profiles"] == ["supervision"], name
        assert beside.get("entrypoint") == production.get("entrypoint"), name
        # In TLS as in production (US-2840), under the authority of the supervision of the service
        # platform: its root and its certificates in volumes of its own.
        kept = [
            f"supervision-{volume}" if volume.endswith((":/tls:ro", ":/trust:ro")) else volume
            for volume in map(str, production["volumes"])
            if volume.startswith(("./", "trust:", "certificates-"))
        ]
        assert [str(volume) for volume in beside["volumes"]] == kept, name
        assert beside["depends_on"] == {
            "supervision-authority": {"condition": "service_completed_successfully"}
        }, name


@pytest.mark.story("US-2880")
def test_prometheus_configuration_with_its_alertmanager_is_accepted_by_promtool(
    tmp_path: Path,
) -> None:
    by_compose(tmp_path)
    checked = checked_configuration(tmp_path / "prometheus.yml")
    assert checked.returncode == 0, checked.stdout + checked.stderr


@pytest.mark.story("US-2880")
@pytest.mark.story("US-5610")
@pytest.mark.story("US-5650")
@pytest.mark.story("US-5700")
def test_grafana_does_not_start_without_the_password_of_its_own_account() -> None:
    # Proper to US-2880: « son compte propre, hors du fournisseur d'identité, dont le mot de passe
    # est un secret du déploiement » without which it does not start: Compose refuses, naming it.
    name = "WATERFALL_GRAFANA_ADMIN_PASSWORD"
    grafana = environment("grafana")
    assert grafana["GF_SECURITY_ADMIN_PASSWORD"] == f"${{{name}:?set {name} in .env}}"
    assert re.search(rf"^{name}=$", TEMPLATE.read_text(encoding="utf-8"), re.MULTILINE)
    # The account is Grafana's own: no sign-in through the identity provider, none anonymous, no
    # sign-up, and no variable of the realm nor of a database among what it reads.
    assert grafana["GF_AUTH_ANONYMOUS_ENABLED"] == "false"
    # US-5610, #7460: nor by a password in Authorization: Basic, which no jail would count.
    assert grafana["GF_AUTH_BASIC_ENABLED"] == "false"
    # US-5650, #7497: nor its metrics to whoever asks the door for /grafana/metrics.
    assert grafana["GF_METRICS_ENABLED"] == "false"
    # US-5700, #7527: nor its version in its health and buildInfo without a session.
    assert grafana["GF_AUTH_ANONYMOUS_HIDE_VERSION"] == "true"
    assert grafana["GF_USERS_ALLOW_SIGN_UP"] == "false"
    # The door serves HTTPS alone: the cookie of the session is Secure.
    assert grafana["GF_SECURITY_COOKIE_SECURE"] == "true"
    assert not [key for key in grafana if key.startswith(("GF_AUTH_GENERIC", "GF_AUTH_KEYCLOAK"))]
    assert not [key for key in grafana if "DATABASE" in key or "REDIS" in key or "KEYCLOAK" in key]


@pytest.mark.story("US-5650")
def test_prometheus_does_not_collect_grafana_whose_metrics_are_off() -> None:
    # #7497: the metrics of Grafana are turned off because nothing reads them. A job that collected
    # it would see it down: the door would then have to refuse their paths instead.
    collected = yaml.safe_load((COMPOSE / "prometheus.yml").read_text(encoding="utf-8"))
    assert collected["scrape_configs"]
    assert "grafana" not in json.dumps(collected["scrape_configs"])


@pytest.mark.story("US-5650")
def test_the_public_demonstration_neither_runs_nor_relays_grafana() -> None:
    # #7497: « un test tient le réglage dans chaque déploiement, maquette comprise »: it has no
    # Grafana to set, and its door reaches the front alone.
    demonstration = COMPOSE / "compose.demo.yaml"
    assert "include" not in yaml.safe_load(demonstration.read_text(encoding="utf-8"))
    run = services(demonstration)
    assert not [name for name, service in run.items() if "grafana" in json.dumps(service)]
    door = (COMPOSE / "Caddyfile.demo").read_text(encoding="utf-8")
    assert re.findall(r"^\s*reverse_proxy (.+) \{$", door, re.MULTILINE) == ["front:3000"]
    assert door.count("reverse_proxy") == 1


@pytest.mark.story("US-2880")
@pytest.mark.story("US-5700")
def test_grafana_reads_neither_postgresql_nor_redis_and_keeps_its_account_from_its_password() -> (
    None
):
    # It stays served when they are down (WF-OBS-0030): it waits for no service of data — the
    # authority alone, which issues its certificate (US-2840) —, and keeps nothing in a volume — an
    # account kept would outlive a password changed in .env.
    grafana = services()["grafana"]
    assert set(grafana["depends_on"]) == {"authority"}
    assert "ports" not in grafana
    assert not [volume for volume in grafana["volumes"] if not str(volume).endswith(":ro")]
    # In TLS alone, with the certificate the authority issues it (US-2840, #4508).
    variables = environment("grafana")
    assert (variables["GF_SERVER_PROTOCOL"], variables["GF_SERVER_CERT_FILE"]) == (
        "https",
        "/tls/tls.crt",
    )
    assert "certificates-grafana:/tls:ro" in grafana["volumes"]
    assert "https://localhost:3000/grafana/api/health" in grafana["healthcheck"]["test"]
    assert grafana["restart"] == "unless-stopped"
    assert all("grafana" not in service.get("depends_on", {}) for service in services().values()), (
        "no service waits for the dashboard"
    )


@pytest.mark.story("US-2880")
def test_the_door_serves_grafana_under_its_own_path_and_the_address_is_the_platforms() -> None:
    caddyfile = CADDYFILE.read_text(encoding="utf-8")
    assert re.search(
        r"@grafana path /grafana /grafana/\*\s+handle @grafana \{\s*"
        r"reverse_proxy https://grafana:3000 \{\s*import trusted\s*\}\s*\}",
        caddyfile,
    )
    grafana = environment("grafana")
    assert grafana["GF_SERVER_SERVE_FROM_SUB_PATH"] == "true"
    root = grafana["GF_SERVER_ROOT_URL"]
    assert root.startswith("https://${WATERFALL_DOMAIN:?")
    assert root.endswith("/grafana/")


def provisioned(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.mark.story("US-2880")
def test_the_dashboards_are_delivered_on_the_one_source_that_is_prometheus() -> None:
    sources = provisioned(DATASOURCE)["datasources"]
    assert [(source["type"], source["uid"], source["url"]) for source in sources] == [
        ("prometheus", "prometheus", "https://prometheus:9090")
    ]
    for name in DASHBOARDS:
        sourced = {
            (item["datasource"]["type"], item["datasource"]["uid"])
            for panel in panels_of(name)
            for item in [panel, *panel["targets"]]
        }
        assert sourced == {("prometheus", "prometheus")}, name
    (provider,) = provisioned(PROVIDERS)["providers"]
    assert provider["options"]["path"] == "/var/lib/waterfall-dashboards"
    mounts = [str(volume) for volume in services()["grafana"]["volumes"]]
    for name, path in DASHBOARDS.items():
        delivered = f"./{path.name}:/var/lib/waterfall-dashboards/{name}.json:ro"
        assert delivered in mounts
    assert (
        "./grafana-datasource.yml:/etc/grafana/provisioning/datasources/waterfall.yml:ro" in mounts
    )


def panels_of(name: str) -> list[dict[str, Any]]:
    """Give the panels of a dashboard that query, the rows left out."""
    return [panel for panel in board(name)["panels"] if panel["type"] != "row"]


def queries_of(name: str) -> dict[str, list[str]]:
    """Give the expressions of each panel of a dashboard, by its title."""
    return {
        panel["title"]: [target["expr"] for target in panel["targets"]] for panel in panels_of(name)
    }


def rows_of(name: str) -> dict[str, list[str]]:
    """Give the titles of the panels under each row of a dashboard, in the order it shows them."""
    rows: dict[str, list[str]] = {}
    current: list[str] = []
    for panel in board(name)["panels"]:
        if panel["type"] == "row":
            current = rows.setdefault(panel["title"], [])
        else:
            current.append(panel["title"])
    return rows


PLATFORM_ROWS = {
    "Santé": [
        "Composants collectés",
        "Composants sondés par l'API",
        "Alertes en cours",
        "Taux d'erreur de l'API",
        "File : tâches en attente",
        "Requêtes par seconde",
    ],
    "API": [
        "Trafic par opération",
        "Temps de réponse de l'API",
        "Les dix opérations les plus lentes (p95)",
        "Réponses par statut",
    ],
    "Front": ["Pages et actions servies", "Temps de rendu du front"],
    "Tâches de fond": [
        "Tâches par nature et par issue",
        "Durée p95 des tâches par nature",
        "Ancienneté de la dernière exécution réussie",
    ],
    "Activité": [
        "Projets par état",
        "Révisions marquées",
        "Comptes actifs",
        "Sessions ouvertes",
        "Imports par format et par issue",
        "Exports par format et par issue",
        "Lignes importées",
        "Cellules saisies par grille",
        "Volumétrie",
        "Dernière sauvegarde",
        "Restaurations faites",
    ],
    "Stockage et versions": [
        "Stockage : occupation",
        "Stockage : volume employé",
        "Versions des composants",
    ],
}
"""What each row of « Plateforme Waterfall » shows at least (US-4430, #5641)."""


@pytest.mark.story("US-4430")
def test_the_platform_dashboard_has_its_five_rows_and_the_row_of_the_activity() -> None:
    # Proper to US-4430: Santé, API, Front, Tâches de fond, then Activité, then Stockage et
    # versions; the panels each row names are there, in it, and the titles and identifiers are
    # unique, so that Grafana keeps each one.
    assert board("platform")["title"] == "Plateforme Waterfall"
    rows = rows_of("platform")
    assert list(rows) == list(PLATFORM_ROWS)
    for row, wanted in PLATFORM_ROWS.items():
        assert set(wanted) <= set(rows[row]), row
    titles = [panel["title"] for panel in board("platform")["panels"]]
    assert len(titles) == len(set(titles))
    for name in DASHBOARDS:
        identifiers = [panel["id"] for panel in board(name)["panels"]]
        assert len(identifiers) == len(set(identifiers)), name


@pytest.mark.story("US-4430")
def test_the_platform_dashboard_shows_the_percentiles_the_statuses_and_the_tasks() -> None:
    queries = queries_of("platform")
    latency = " ".join(queries["Temps de réponse de l'API"])
    for quantile in ("0.5", "0.95", "0.99"):
        assert f"histogram_quantile({quantile}," in latency
    slowest = " ".join(queries["Les dix opérations les plus lentes (p95)"])
    assert "topk(10," in slowest
    assert "by (le, operation)" in slowest
    assert "by (status)" in " ".join(queries["Réponses par statut"])
    assert "by (operation)" in " ".join(queries["Trafic par opération"])
    assert "by (kind, outcome)" in " ".join(queries["Tâches par nature et par issue"])
    assert "by (le, kind)" in " ".join(queries["Durée p95 des tâches par nature"])
    assert "waterfall_last_run_timestamp_seconds" in " ".join(
        queries["Ancienneté de la dernière exécution réussie"]
    )
    # The probes of health are not the traffic: they would weigh on every rate and every quantile.
    for title in (
        "Trafic par opération",
        "Réponses par statut",
        "Taux d'erreur de l'API",
        "Temps de réponse de l'API",
        "Les dix opérations les plus lentes (p95)",
    ):
        assert "getLiveness" in " ".join(queries[title]), title
    # The front: the sessions open, and the median and the p95 of its pages and actions.
    assert "max(waterfall_front_open_sessions)" in queries["Sessions ouvertes"]
    rendering = " ".join(queries["Temps de rendu du front"])
    for quantile in ("0.5", "0.95"):
        assert f"histogram_quantile({quantile}," in rendering


@pytest.mark.story("US-2880")
def test_the_dashboard_shows_the_components_the_queue_the_storage_the_errors_and_the_alerts() -> (
    None
):
    expressions = " ".join(
        expression for found in queries_of("platform").values() for expression in found
    )
    for metric in (
        "up",
        "waterfall_component_up",
        "waterfall_queued_tasks",
        "waterfall_oldest_queued_task_age_seconds",
        "waterfall_storage_used_bytes",
        "waterfall_storage_available_bytes",
        "waterfall_api_requests_total",
        "waterfall_front_requests_total",
        "ALERTS",
    ):
        assert re.search(rf"\b{metric}\b", expressions), metric


METRICS = REPOSITORY / "backend" / "src" / "waterfall" / "platform" / "metrics.py"
FRONT_METRICS = REPOSITORY / "frontend" / "src" / "metrics" / "front-metrics.ts"
BUILT_IN = frozenset({"up", "ALERTS"})
"""What Prometheus writes itself: the state of a collection, and the alerts in progress."""
COMPONENT_METRICS = {
    "storage": frozenset(
        {
            # Read on Garage v2.6.0, pinned by compose.prod.yaml: the counters carry no suffix.
            "garage_build_info",
            "cluster_healthy",
            "cluster_available",
            "cluster_connected_nodes",
            "cluster_known_nodes",
            "cluster_storage_nodes",
            "cluster_storage_nodes_ok",
            "garage_local_disk_avail",
            "garage_local_disk_total",
            "block_resync_queue_length",
            "block_resync_errored_blocks",
            "api_s3_request_counter",
            "api_s3_error_counter",
            "api_s3_request_duration_bucket",
            "table_insert_queue_length",
            "table_gc_todo_queue_length",
            "rpc_request_counter",
        }
    ),
    "identity": frozenset(
        {
            # Read on Keycloak 26.8.2, built with its metrics and those of the events of the users.
            "keycloak_user_events_total",
            "process_uptime_seconds",
            "process_cpu_usage",
            "system_cpu_usage",
            "http_server_requests_seconds_count",
            "http_server_requests_seconds_sum",
            "http_server_active_requests",
            "jvm_memory_used_bytes",
            "jvm_threads_live_threads",
            "jvm_threads_daemon_threads",
            "agroal_active_count",
            "agroal_available_count",
            "agroal_awaiting_count",
            "agroal_max_used_count",
        }
    ),
    "postgresql": frozenset(
        {
            # Read on postgres_exporter v0.21.1, from the monitor role of PostgreSQL 18.
            "pg_up",
            "pg_stat_database_numbackends",
            "pg_settings_max_connections",
            "pg_stat_activity_count",
            "pg_stat_activity_max_tx_duration",
            "pg_database_size_bytes",
            "pg_wal_size_bytes",
            "pg_stat_database_temp_bytes",
            "pg_stat_database_xact_commit",
            "pg_stat_database_xact_rollback",
            "pg_stat_database_tup_returned",
            "pg_stat_database_tup_fetched",
            "pg_stat_database_tup_inserted",
            "pg_stat_database_tup_updated",
            "pg_stat_database_tup_deleted",
            "pg_stat_database_blks_hit",
            "pg_stat_database_blks_read",
            "pg_stat_database_deadlocks",
            "pg_locks_count",
        }
    ),
    "redis": frozenset(
        {
            # Read on redis_exporter v1.99.0, from a Redis 8.
            "redis_up",
            "redis_uptime_in_seconds",
            "redis_db_keys",
            "redis_connected_clients",
            "redis_blocked_clients",
            "redis_memory_used_bytes",
            "redis_memory_max_bytes",
            "redis_mem_fragmentation_ratio",
            "redis_evicted_keys_total",
            "redis_expired_keys_total",
            "redis_commands_processed_total",
            "redis_keyspace_hits_total",
            "redis_keyspace_misses_total",
            "redis_connections_received_total",
            "redis_rejected_connections_total",
            "redis_net_input_bytes_total",
            "redis_net_output_bytes_total",
            "redis_slowlog_length",
            "redis_last_slow_execution_duration_seconds",
        }
    ),
}
"""The metrics of the four components the dashboards of the components show, declared by the name
each one exposes: read on the images pinned, where Prometheus collects them (US-4410, US-4430)."""
KEYWORDS = frozenset({"and", "or", "unless", "bool", "offset"})


def exposed_by_the_code(source: str, written: dict[str, str]) -> set[str]:
    """Give the names a registry exposes.

    A counter's sample ends in ``_total``, a histogram's in ``_bucket``, ``_sum`` and ``_count``,
    any other metric is its own name.
    """
    counters = {written[name] for name in re.findall(r"Counter\((?:\{\s*name:)?\s*(\w+),", source)}
    counters |= {
        written[name]
        for name in re.findall(r"BusinessMetric\(\s*(\w+),[^)]*?is_counter=True", source)
    }
    histograms = {
        written[name] for name in re.findall(r"Histogram\((?:\{\s*name:)?\s*(\w+),", source)
    }
    exposed = set(written.values()) - counters - histograms
    exposed |= {name if name.endswith("_total") else f"{name}_total" for name in counters}
    for name in histograms:
        exposed |= {f"{name}_{suffix}" for suffix in ("bucket", "sum", "count")}
    return exposed


def exposed_by_waterfall() -> set[str]:
    """Give the metrics the API and the worker expose, and those the front exposes."""
    back = METRICS.read_text(encoding="utf-8")
    front = FRONT_METRICS.read_text(encoding="utf-8")
    exposed = exposed_by_the_code(
        back, dict(re.findall(r'^([A-Z_]+) = "(waterfall_\w+)"', back, re.MULTILINE))
    )
    names = dict(re.findall(r'^export const ([A-Z_]+) = "(waterfall_\w+)"', front, re.MULTILINE))
    return exposed | exposed_by_the_code(front, names)


def metrics_named(expression: str) -> set[str]:
    """Give the metrics a PromQL expression names: not its labels, its functions or its keywords."""
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', expression)
    text = re.sub(r"\[[^\]]*\]|\{[^}]*\}", " ", text)
    text = re.sub(r"\b(?:by|without|on|ignoring|group_left|group_right)\s*\([^)]*\)", " ", text)
    return {
        found.group()
        for found in re.finditer(r"[A-Za-z_:][\w:]*", text)
        if found.group() not in KEYWORDS and not text[found.end() :].lstrip().startswith("(")
    }


def family(name: str) -> str:
    """Give the metric a sample belongs to: a histogram's ``_bucket``, ``_sum`` and ``_count``."""
    return re.sub(r"_(?:bucket|sum|count)$", "", name)


def unexposed(expressions: list[str], allowed: set[str]) -> set[str]:
    """Give the metrics the expressions name that none of the ``allowed`` ones is."""
    return {name for expression in expressions for name in metrics_named(expression)} - allowed


@pytest.mark.story("US-4430")
def test_the_expressions_read_by_the_test_name_the_metrics_and_nothing_else() -> None:
    assert metrics_named(
        "topk(10, histogram_quantile(0.95, sum by (le, operation) (rate("
        'waterfall_api_request_duration_seconds_bucket{kind=~"a|b"}[$__rate_interval]))) > 0)'
    ) == {"waterfall_api_request_duration_seconds_bucket"}
    assert metrics_named(
        "time() - max by (run) (waterfall_last_run_timestamp_seconds)"
        " and on (run) max by (run) (waterfall_last_run_success) == 1"
    ) == {"waterfall_last_run_timestamp_seconds", "waterfall_last_run_success"}
    assert metrics_named('sum by (a) (ALERTS{alertstate="firing"}) / max(up)') == {"ALERTS", "up"}
    # A metric no component exposes is named, whatever it is wrapped in.
    assert unexposed(["sum(rate(waterfall_invented_total[5m]))", "max(up)"], {"up"}) == {
        "waterfall_invented_total"
    }
    waterfall = exposed_by_waterfall()
    assert {
        "waterfall_api_requests_total",
        "waterfall_api_request_duration_seconds_bucket",
        "waterfall_worker_tasks_total",
        "waterfall_restorations_total",
        "waterfall_projects",
        "waterfall_front_requests_total",
        "waterfall_front_request_duration_seconds_sum",
        "waterfall_front_open_sessions",
    } <= waterfall
    assert "waterfall_api_requests" not in waterfall
    assert "waterfall_projects_total" not in waterfall


@pytest.mark.story("US-4430")
def test_each_dashboard_queries_the_metrics_its_components_expose_and_the_platform_shows_all() -> (
    None
):
    # « un test échoue sur un panneau dont la requête nomme une métrique qu'aucun composant
    # n'expose » : the dashboard of the platform names the metrics of the API, the worker and the
    # front, and the state of the collections and of the alerts; each dashboard of a component names
    # its own metrics and the state of its collection.
    waterfall = exposed_by_waterfall()
    expected = {"platform": waterfall | BUILT_IN} | {
        name: set(found) | BUILT_IN for name, found in COMPONENT_METRICS.items()
    }
    assert set(expected) == set(DASHBOARDS)
    for name, allowed in expected.items():
        expressions = [item for found in queries_of(name).values() for item in found]
        assert expressions
        assert unexposed(expressions, allowed) == set(), name
    # Everything Waterfall exposes is on its dashboard: nothing the platform collects is left out.
    shown = {
        found
        for each in queries_of("platform").values()
        for expression in each
        for found in metrics_named(expression)
    }
    assert {family(name) for name in waterfall} - {family(name) for name in shown} == set()
    # What a dashboard of a component says is declared of it: no name that no panel reads.
    for name, declared in COMPONENT_METRICS.items():
        read = {
            found
            for each in queries_of(name).values()
            for item in each
            for found in metrics_named(item)
        }
        assert declared - read == set(), name


@pytest.mark.story("US-4430")
def test_the_expressions_of_the_dashboards_are_valid_promql(tmp_path: Path) -> None:
    # Each expression, played as a recording rule, is parsed by the promtool of the platform's
    # release; the variable of Grafana for the interval of a rate is written as a duration.
    rules = [
        {
            "record": f"dashboard:{name}:{index}",
            "expr": expression.replace("$__rate_interval", "5m"),
        }
        for name in DASHBOARDS
        for index, expression in enumerate(
            item for found in queries_of(name).values() for item in found
        )
    ]
    path = tmp_path / "dashboards.yml"
    path.write_text(
        yaml.safe_dump({"groups": [{"name": "dashboards", "rules": rules}]}), encoding="utf-8"
    )
    done = promtool("check", "rules", str(path))
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.requirement("WF-OBS-0030-A")
@pytest.mark.story("US-4430")
def test_grafana_reads_neither_postgresql_nor_redis_so_the_dashboard_stands_when_they_stop() -> (
    None
):
    # « Pendant l'arrêt de PostgreSQL, l'alerte d'indisponibilité est visible sur le tableau de bord
    # de l'exploitant. » : Grafana keeps its own state in a file of its own and reads its
    # dashboards from the files mounted, the one source being Prometheus; nothing makes it wait
    # for the database or the cache, nor read them. The alert is the series ALERTS of Prometheus,
    # which the dashboard of the platform shows first (the test of the alert plays it).
    grafana = services()["grafana"]
    assert set(grafana["depends_on"]) == {"authority"}
    variables = environment("grafana")
    assert not [name for name in variables if name.startswith("GF_DATABASE")]
    assert not [name for name in variables if "REDIS" in name or "POSTGRES" in name]
    attached = str(grafana.get("networks") or [])
    assert "postgres" not in attached
    assert "redis" not in attached
    (provider,) = provisioned(PROVIDERS)["providers"]
    assert provider["type"] == "file"
    assert provider["allowUiUpdates"] is False
    (source,) = provisioned(DATASOURCE)["datasources"]
    assert source["url"] == "https://prometheus:9090"
    shown = [panel["title"] for panel in panels_of("platform")]
    assert "Alertes en cours" in shown
    assert "Alertes en cours" in rows_of("platform")["Santé"]
    # The dashboards of PostgreSQL and of Redis read their exporters through Prometheus alone.
    for name, up in (("postgresql", "pg_up"), ("redis", "redis_up")):
        assert up in {
            found
            for each in queries_of(name).values()
            for item in each
            for found in metrics_named(item)
        }


@pytest.mark.requirement("WF-OBS-0030-A")
def test_the_alert_of_a_component_unavailable_is_on_the_dashboard_while_postgresql_is_down(
    tmp_path: Path,
) -> None:
    # « Pendant l'arrêt de PostgreSQL, l'alerte d'indisponibilité est visible sur le tableau de bord
    # de l'exploitant. » : the panel of the alerts in progress reads the series ALERTS of Prometheus
    # alone, which its own rules write; evaluated, as Grafana asks, while the database is down.
    # The series waterfall_component_up{component="database"} is injected by hand here: the API
    # writes it (US-2870/L1), which its own tests hold. That Grafana loads this very panel, with
    # this expression, is held by test_grafanalive.py, on the real image.
    dashboard = json.loads(DASHBOARD.read_text(encoding="utf-8"))
    (panel,) = [item for item in dashboard["panels"] if item["title"] == "Alertes en cours"]
    (target,) = panel["targets"]
    test: dict[str, Any] = {
        "rule_files": [str(by_compose(tmp_path))],
        "evaluation_interval": "1m",
        "tests": [
            {
                "interval": "1m",
                "input_series": [
                    {"series": series, "values": values}
                    for series, values in {
                        'up{job="front"}': "1x10",
                        'up{job="api"}': "1x10",
                        'up{job="worker"}': "1x10",
                        'waterfall_component_up{component="database",instance="a"}': "1x2 0x8",
                        'waterfall_component_up{component="cache",instance="a"}': "1x10",
                    }.items()
                ],
                "promql_expr_test": [
                    {
                        "expr": target["expr"],
                        "eval_time": "2m",
                        "exp_samples": [],
                    },
                    {
                        "expr": target["expr"],
                        "eval_time": "6m",
                        "exp_samples": [
                            {
                                "labels": (
                                    '{alertname="component_unavailable", component="database", '
                                    'severity="alert"}'
                                ),
                                "value": 1,
                            }
                        ],
                    },
                ],
            }
        ],
    }
    path = tmp_path / "dashboard.yml"
    path.write_text(yaml.safe_dump(test), encoding="utf-8")
    done = promtool("test", "rules", str(path))
    assert done.returncode == 0, done.stdout + done.stderr
