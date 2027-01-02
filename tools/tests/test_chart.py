# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The chart of Waterfall, rendered by Helm: what its objects say (US-2800).

The chart deploys what compose.prod.yaml deploys, from the same images, with the same settings and
the same roles of the database: these tests render it with the values of the chain and hold its
objects against the Compose. That it installs, bootstraps and lets its first administrator in is
held on a cluster, by ``make chart-trial`` in the full tier (wftools.charttrial). Selected by the
marker ``chart`` (``make test-chart``): they need Helm, which the tools leave out.
"""

import ipaddress
import json
import re
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from wftools import REPOSITORY, chart
from wftools.chart import ChartError
from wftools.images import IMAGES

if TYPE_CHECKING:
    from collections.abc import Iterator

pytestmark = [pytest.mark.chart, pytest.mark.requirement("WF-ARC-0050-A")]

COMPOSE = REPOSITORY / "deploy" / "compose"
PRODUCTION = COMPOSE / "compose.prod.yaml"
MIRRORED = re.compile(r"^\$\{WATERFALL_MIRROR:-\}")
# An image the chain publishes, in the Compose: by the digest .env gives it (#3726).
PUBLISHED = re.compile(
    r"^\$\{WATERFALL_REGISTRY:-ghcr\.io/waterfall-project\}/"
    r"([\w-]+)@\$\{WATERFALL_DIGEST_(\w+):\?[^}]*\}$"
)

Objects = list[dict[str, Any]]
# Where PostgreSQL keeps the shared memory of its parallel workers (#7328).
SHARED_MEMORY = ("/", "dev", "shm")


def rendered(values: dict[str, Any] | None = None, release: str = chart.RELEASE) -> Objects:
    """Render the chart with the values of the chain and those given."""
    return [document for document in yaml.safe_load_all(chart.render(values, release)) if document]


@pytest.fixture(scope="module")
def objects() -> Objects:
    return rendered()


def of_kind(objects: Objects, kind: str) -> dict[str, dict[str, Any]]:
    """Return the objects of a kind, by their component."""
    return {
        item["metadata"]["labels"]["app.kubernetes.io/component"]: item
        for item in objects
        if item["kind"] == kind
    }


def pod(item: dict[str, Any]) -> dict[str, Any]:
    """Return the specification of the pods of a workload."""
    if item["kind"] == "CronJob":
        return item["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    return item["spec"]["template"]["spec"]


def containers(item: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Yield every container of a workload, those of its initialisation first."""
    spec = pod(item)
    yield from spec.get("initContainers", [])
    yield from spec["containers"]


def environment(container: dict[str, Any]) -> dict[str, Any]:
    """Return the variables of a container: a value, or where it is read from."""
    return {
        variable["name"]: variable.get("value", variable.get("valueFrom"))
        for variable in container.get("env", [])
    }


def services() -> dict[str, Any]:
    return yaml.safe_load(PRODUCTION.read_text(encoding="utf-8"))["services"]


def published(component: str) -> str:
    """Return an image the chain publishes, as the chart designates it with the chain's values.

    ``component`` is its key in ``images.digests``; the registry knows it by its package (#5123).
    """
    (image,) = (each for each in IMAGES if each.name == component)
    return f"ghcr.io/waterfall-project/{image.package}@{chart.CHAIN_DIGESTS[component]}"


@pytest.mark.story("US-2830")
def test_the_worker_of_the_chart_keeps_what_the_worker_of_the_compose_keeps(
    objects: Objects,
) -> None:
    # propre à US-2830 : « background_task_retention_days est un paramètre d'exploitation » :
    # the two retentions of the purge are set on the worker of the chart as on the Compose's.
    # And, of US-2850, the wait of a task of a kind the worker does not run; of US-2830/L4, the
    # size of the reserve of partitions; of US-5390, the validity of the entries it writes.
    names = (
        "WATERFALL_UNDO_RETENTION_HOURS",
        "WATERFALL_BACKGROUND_TASK_RETENTION_DAYS",
        "WATERFALL_UNKNOWN_KIND_WAIT_SECONDS",
        "WATERFALL_PARTITION_RESERVE_SIZE",
        "WATERFALL_INDICATORS_CACHE_TTL",
    )
    compose = services()["worker"]["environment"]
    (container,) = pod(of_kind(objects, "Deployment")["worker"])["containers"]
    variables = environment(container)
    for name in names:
        assert variables[name] == re.sub(r"\$\{[A-Z_]+:-(.*)\}", r"\1", compose[name])


def test_the_front_listens_on_the_loopback_alone_whatever_kubernetes_sets_hostname(
    objects: Objects,
) -> None:
    # Kubernetes sets HOSTNAME to the name of the pod over the ENV of the image (#826). The front
    # listens on the loopback of its pod alone, behind its proxy in TLS (US-2840, #4508).
    front, _ = pod(of_kind(objects, "Deployment")["front"])["containers"]
    assert ipaddress.ip_address(environment(front)["HOSTNAME"]).is_loopback
    names = [variable["name"] for variable in front["env"]]
    assert names.count("HOSTNAME") == 1


def test_the_front_the_api_the_worker_and_the_restoration_are_deployments_of_their_own(
    objects: Objects,
) -> None:
    deployments = of_kind(objects, "Deployment")
    images = {
        component: [container["image"] for container in pod(deployments[component])["containers"]]
        for component in ("front", "api", "worker", "restore")
    }
    # The front, and its proxy in TLS beside it (US-2840).
    assert images["front"] == [
        published("front"),
        MIRRORED.sub("", services()["front-proxy"]["image"]),
    ]
    assert images["api"] == images["worker"] == [published("waterfall")]
    # The restoration, with the application of the realm beside it (#955), never two at once.
    assert images["restore"] == [
        published("waterfall"),
        published("keycloak"),
    ]
    assert deployments["restore"]["spec"]["replicas"] == 1
    assert deployments["restore"]["spec"]["strategy"] == {"type": "Recreate"}


def test_the_api_and_the_worker_multiply_by_a_value() -> None:
    objects = rendered({"api": {"replicas": 3, "processes": 2}, "worker": {"replicas": 2}})
    deployments = of_kind(objects, "Deployment")
    assert deployments["api"]["spec"]["replicas"] == 3
    assert deployments["worker"]["spec"]["replicas"] == 2


def test_scaling_the_api_does_not_change_the_pod_of_postgres() -> None:
    """The connections are a value of their own: a scaled API must not restart the database."""

    def postgres(values: dict[str, Any]) -> dict[str, Any]:
        return pod(of_kind(rendered(values), "StatefulSet")["postgres"])

    one = postgres({"api": {"replicas": 1}})
    three = postgres({"api": {"replicas": 3, "processes": 2}})
    assert one == three
    assert "max_connections=300" in one["containers"][0]["args"]
    custom = postgres({"postgresql": {"maxConnections": 500}})
    assert "max_connections=500" in custom["containers"][0]["args"]


@pytest.mark.story("US-5510")
def test_postgresql_has_the_shared_memory_of_its_parallel_workers_in_every_deployment(
    objects: Objects,
) -> None:
    """Shared memory at 1 GiB: at the 64 MiB of a container, a parallel read fails (#7328)."""

    def shared_memory(spec: dict[str, Any], container: str) -> str:
        (server,) = [
            each
            for each in [*spec.get("initContainers", []), *spec["containers"]]
            if each["name"] == container
        ]
        (mount,) = [
            item
            for item in server["volumeMounts"]
            if PurePosixPath(item["mountPath"]).parts == SHARED_MEMORY
        ]
        (volume,) = [item for item in spec["volumes"] if item["name"] == mount["name"]]
        assert volume["emptyDir"]["medium"] == "Memory"
        return volume["emptyDir"]["sizeLimit"]

    assert shared_memory(pod(of_kind(objects, "StatefulSet")["postgres"]), "postgres") == "1Gi"
    # The PostgreSQL of the restore test, in the Job the scheduler makes as the chart describes it.
    (described,) = [
        item
        for item in objects
        if item["kind"] == "ConfigMap" and item["metadata"]["name"].endswith("restore-test")
    ]
    job = json.loads(described["data"]["job.json"])
    assert shared_memory(job["spec"]["template"]["spec"], "postgres") == "1Gi"
    custom = rendered({"postgresql": {"sharedMemory": "2Gi"}})
    assert shared_memory(pod(of_kind(custom, "StatefulSet")["postgres"]), "postgres") == "2Gi"
    # The Compose: each service that runs the server, not those that only connect to it.
    servers = {
        "compose.prod.yaml": "postgres",
        "compose.service.yaml": "postgres",
        "compose.test.yaml": "postgres",
        "compose.restore-test.yaml": "restore-test-postgres",
    }
    for name, service in servers.items():
        described = yaml.safe_load((COMPOSE / name).read_text(encoding="utf-8"))
        assert described["services"][service]["shm_size"] == "1g", name


def test_a_long_release_keeps_every_cronjob_name_within_52_characters() -> None:
    objects = rendered(release="r" * 40)
    names = [item["metadata"]["name"] for item in objects if item["kind"] == "CronJob"]
    assert names
    assert all(len(name) <= 52 for name in names), names


def test_the_restoration_waits_for_the_owner_of_the_database_it_reads() -> None:
    (restore,) = [
        item
        for item in rendered()
        if item["kind"] == "Deployment"
        and item["metadata"]["labels"]["app.kubernetes.io/component"] == "restore"
    ]
    wait = next(c for c in pod(restore)["initContainers"] if c["name"] == "wait-for-database")
    env = {item["name"]: item for item in wait["env"]}
    assert env["PGUSER"]["value"] == "waterfall"
    assert env["PGPASSWORD"]["valueFrom"]["secretKeyRef"]["key"] == "WATERFALL_POSTGRES_PASSWORD"


def test_the_chart_describes_the_services_the_ingress_the_secrets_and_the_volumes(
    objects: Objects,
) -> None:
    ports = {
        component: {port["name"]: port["port"] for port in item["spec"]["ports"]}
        for component, item in of_kind(objects, "Service").items()
    }
    # In TLS alone, those the ingress routes named https (US-2840); the metrics alone in HTTP.
    assert ports == {
        "front": {"https": 3443},
        "api": {"https": 8443},
        "keycloak": {"https": 8443, "management": 9000},
        "postgres": {"postgres": 5432},
        "redis": {"redis": 6379},
        "storage": {"s3": 3900, "metrics": 3903},
        "prometheus": {"https": 9090},
        "alertmanager": {"https": 9093},
        "grafana": {"https": 3000},
        # Headless, by which Prometheus finds every instance (US-2880).
        "front-metrics": {"metrics": 9100},
        "api-metrics": {"metrics": 8000},
        "worker-metrics": {"metrics": 9100},
        # Headless too, the exporters of PostgreSQL and Redis (US-4410).
        "postgres-exporter": {"metrics": 9187},
        "redis-exporter": {"metrics": 9121},
    }
    secret = of_kind(objects, "Secret")["secrets"]
    assert set(secret["stringData"]) == set(chart.SECRET_KEYS)
    volumes = {
        component: [claim["metadata"]["name"] for claim in item["spec"]["volumeClaimTemplates"]]
        for component, item in of_kind(objects, "StatefulSet").items()
    }
    assert volumes == {"postgres": ["data"], "storage": ["data"], "prometheus": ["data"]}


@pytest.mark.story("US-5060")
@pytest.mark.story("US-5700")
def test_the_ingress_serves_of_keycloak_its_realm_and_resources_alone_and_the_front_elsewhere(
    objects: Objects,
) -> None:
    # One Ingress for each server behind it, each in HTTPS (US-2840): the longest path wins
    # across them, as within one.
    ingresses = [item for item in objects if item["kind"] == "Ingress"]
    assert len(ingresses) == 3
    rules = [rule for ingress in ingresses for rule in ingress["spec"]["rules"]]
    assert {rule["host"] for rule in rules} == {"waterfall.localhost"}
    routes = {
        (path["path"], path["pathType"]): path["backend"]["service"]["name"]
        for rule in rules
        for path in rule["http"]["paths"]
    }
    assert routes == {
        ("/", "Prefix"): "waterfall-front",
        # The dashboard of the operator, with an account of its own (US-2880, TFX-15).
        ("/grafana", "Prefix"): "waterfall-grafana",
        ("/auth/callback", "Exact"): "waterfall-front",
        ("/auth/sign-out", "Exact"): "waterfall-front",
        # Proper to US-5060: « Caddy et l'ingress ne relaient à Keycloak que les chemins du royaume
        # de l'installation et de ses ressources » — every other path of /auth, its console and its
        # realm master among them, goes to the front, which has no page there.
        ("/auth/realms/waterfall", "Prefix"): "waterfall-keycloak",
        ("/auth/resources", "Prefix"): "waterfall-keycloak",
        # The back channel of the front, kept from the front behind the ingress (#731): Keycloak,
        # which serves no such path, answers 404.
        ("/auth/backchannel-logout", "Exact"): "waterfall-keycloak",
        # US-5700, #7527: the health of Grafana, kept from it in the same way; longer than
        # /grafana, it wins.
        ("/grafana/api/health", "Exact"): "waterfall-keycloak",
    }
    # Each prefix of the list named with what a sign-in takes there, as in the Caddyfile.
    template = REPOSITORY / "deploy" / "helm" / "waterfall" / "templates" / "ingress.yaml"
    lines = template.read_text(encoding="utf-8").splitlines()
    named = {line.split(",")[0][4:] for line in lines if line.startswith("# - /auth")}
    assert named == {"/auth/realms/waterfall", "/auth/resources"}


@pytest.mark.story("US-5060")
def test_the_ingress_and_caddy_admit_the_same_prefixes_of_keycloak_bare_ones_included(
    objects: Objects,
) -> None:
    # « Caddy et l'ingress ne relaient à Keycloak que les chemins du royaume de l'installation et
    # de ses ressources » : the same list behind both doors. A Prefix of the ingress admits the
    # prefix bare and whatever follows it; the expression of Caddy admits it bare, or followed by a
    # slash (test_caddyfile.py tries both on Caddy).
    prefixes = {
        path["path"]
        for item in objects
        if item["kind"] == "Ingress"
        for rule in item["spec"]["rules"]
        for path in rule["http"]["paths"]
        if path["backend"]["service"]["name"] == "waterfall-keycloak"
        and path["pathType"] == "Prefix"
    }
    caddyfile = (COMPOSE / "Caddyfile.prod").read_text(encoding="utf-8")
    admitted = re.search(r"path_regexp \^/auth/\(([^)]*)\)\(/[^)]*\)\?\$$", caddyfile, re.MULTILINE)
    assert admitted is not None, (
        "Caddyfile.prod, matcher @keycloak: expected a line `path_regexp "
        "^/auth/(realms/waterfall|resources)(/[A-Za-z0-9._~/-]*)?$`; restore it, or fix this regex"
    )
    assert prefixes == {f"/auth/{prefix}" for prefix in admitted.group(1).split("|")}, (
        "the Prefix paths of the ingress to waterfall-keycloak and the prefixes of the path_regexp "
        "of @keycloak in Caddyfile.prod differ: align the chart or the Caddyfile"
    )


def test_a_public_account_is_named_to_the_api_and_the_front_and_its_console_is_not_routed(
    objects: Objects,
) -> None:
    address = "visitor@example.org"
    shared = rendered({"platform": {"publicAccount": address}})

    def environment(found: Objects, component: str) -> dict[str, str]:
        container = pod(of_kind(found, "Deployment")[component])["containers"][0]
        return {item["name"]: item.get("value", "") for item in container["env"]}

    def routes(found: Objects) -> set[tuple[str, str, str]]:
        return {
            (path["path"], path["pathType"], path["backend"]["service"]["name"])
            for item in found
            if item["kind"] == "Ingress"
            for rule in item["spec"]["rules"]
            for path in rule["http"]["paths"]
        }

    for component in ("api", "front"):
        assert environment(shared, component)["WATERFALL_PUBLIC_ACCOUNT"] == address
        assert "WATERFALL_PUBLIC_ACCOUNT" not in environment(objects, component)
    assert routes(shared) - routes(objects) == {
        ("/auth/realms/waterfall/account", "Prefix", "waterfall-front")
    }
    assert routes(objects) <= routes(shared)


def test_the_realm_is_applied_by_a_hook_after_each_installation_and_upgrade(
    objects: Objects,
) -> None:
    jobs = of_kind(objects, "Job")
    hooks = {
        component: (
            item["metadata"]["annotations"]["helm.sh/hook"],
            int(item["metadata"]["annotations"]["helm.sh/hook-weight"]),
        )
        for component, item in jobs.items()
    }
    assert hooks == {
        # The certificates of the data components, before anything reaches them (US-2850).
        "certificates": ("pre-install,pre-upgrade", -26),
        "migrate": ("post-install,pre-upgrade", -10),
        "buckets": ("post-install,pre-upgrade", -10),
        # The role of the exporter of PostgreSQL, once the Secret holds its password (US-4410).
        "monitor-role": ("post-install,post-upgrade", -5),
        "realm": ("post-install,post-upgrade", 0),
        "components": ("post-install,post-upgrade", 5),
        "install": ("post-install", 10),
    }
    (realm,) = pod(jobs["realm"])["containers"]
    # #6795: by the path of keycloak-realm, once — a temporary administrator made on the database
    # of Keycloak, whose access the Job holds as the service does —, no account of master needed.
    assert realm["command"] == [
        "/opt/keycloak/bin/realm-service",
        "--once",
        "/opt/keycloak/bin/apply-realm",
    ]
    assert set(services()["keycloak-realm"]["environment"]) <= set(environment(realm))
    # A realm refused (status 2) ends the Job at once; any other failure is tried again.
    assert pod(jobs["realm"])["restartPolicy"] == "Never"
    assert jobs["realm"]["spec"]["podFailurePolicy"]["rules"] == [
        {
            "action": "FailJob",
            "onExitCodes": {"containerName": "realm", "operator": "In", "values": [2]},
        }
    ]


def test_the_migrations_run_in_the_order_of_the_compose_as_the_roles_it_names(
    objects: Objects,
) -> None:
    # After the roots of the pod, which its container of initialisation writes (US-2840).
    steps = {
        container["name"]: container
        for container in containers(of_kind(objects, "Job")["migrate"])
        if container["name"] != "transport"
    }
    assert list(steps) == [
        "waterfall-database",
        "keycloak-database",
        "backup-database-role",
        "components",
        "migrate",
        "service-database-role",
    ]
    # The buckets are a hook of their own, which the storage of the chart may not precede.
    (buckets,) = pod(of_kind(objects, "Job")["buckets"])["containers"]
    assert buckets["name"] == "storage-buckets"
    assert environment(buckets)["STORAGE_ADDRESS"] == "https://waterfall-storage:3900"
    assert environment(steps["migrate"])["WATERFALL_DATABASE_URL"].startswith(
        "postgresql://waterfall:$(WATERFALL_POSTGRES_PASSWORD)@"
    )
    # The restoration reads the database as its owner, as the Compose does for migrate alone.
    roles = {"api": "waterfall_service", "worker": "waterfall_service", "restore": "waterfall"}
    for name, role in roles.items():
        deployment = of_kind(objects, "Deployment")[name]
        wait = next(c for c in containers(deployment) if c["name"] == "wait-for-database")
        assert environment(wait)["PGUSER"] == role, name


KEYS_OF_AN_INSTALLATION_BEFORE = frozenset(
    {
        "WATERFALL_POSTGRES_ADMIN_PASSWORD",
        "WATERFALL_POSTGRES_PASSWORD",
        "WATERFALL_SERVICE_DATABASE_PASSWORD",
        "WATERFALL_BACKUP_DATABASE_PASSWORD",
        "WATERFALL_KEYCLOAK_DATABASE_PASSWORD",
        "WATERFALL_REDIS_PASSWORD",
        "WATERFALL_KEYCLOAK_ADMIN_PASSWORD",
        "WATERFALL_FRONT_CLIENT_SECRET",
        "WATERFALL_SERVICE_CLIENT_SECRET",
        "WATERFALL_INSTALLATION_CLIENT_SECRET",
        "WATERFALL_SERVER_ACTIONS_KEY",
        "WATERFALL_STORAGE_SECRET",
        "WATERFALL_STORAGE_RPC_SECRET",
        "WATERFALL_GRAFANA_ADMIN_PASSWORD",
    }
)
"""The keys of the Secret of the chart on main before EP-42, which a platform installed has."""
KEYS_GAINED = frozenset(
    {
        # US-4410/L1, the token of the metrics of the storage; US-4410/L2, the role of the exporter.
        "WATERFALL_STORAGE_METRICS_TOKEN",
        "WATERFALL_MONITOR_DATABASE_PASSWORD",
    }
)
"""The keys the Secret of the chart gained since, which a platform installed before has not."""


@pytest.mark.story("US-4410")
def test_a_hook_before_an_upgrade_reads_no_key_the_secret_gained(objects: Objects) -> None:
    # The Secret of the chart is no hook: Helm applies it after the hooks pre-upgrade, so
    # that a key it gained is not in the Secret in place when they run, and a container that reads
    # it never starts (CreateContainerConfigError) — the upgrade fails before the Secret is written.
    # A key the Secret gains is thus named in KEYS_GAINED, and read after the upgrade alone.
    (secret,) = [item for item in objects if item["kind"] == "Secret" and "stringData" in item]
    name = secret["metadata"]["name"]
    keys = set(secret["stringData"]) - {"WATERFALL_ALERT_SMTP_PASSWORD"}
    assert keys == KEYS_OF_AN_INSTALLATION_BEFORE | KEYS_GAINED
    read: dict[str, set[str]] = {}
    for item in objects:
        events = item["metadata"].get("annotations", {}).get("helm.sh/hook", "").split(",")
        if "pre-upgrade" not in events or item["kind"] != "Job":
            continue
        component = item["metadata"]["labels"]["app.kubernetes.io/component"]
        for each in containers(item):
            for variable in each.get("env", []):
                reference = variable.get("valueFrom", {}).get("secretKeyRef", {})
                if reference.get("name") == name:
                    read.setdefault(component, set()).add(reference["key"])
        for volume in pod(item).get("volumes", []):
            if volume.get("secret", {}).get("secretName") == name:
                keys_of = {entry["key"] for entry in volume["secret"].get("items", [])}
                read.setdefault(component, set()).update(keys_of or keys)
    # The migrations read the Secret before an upgrade: the check reads something.
    assert read["migrate"]
    for component, found in read.items():
        assert not found & KEYS_GAINED, component


@pytest.mark.story("US-2800")
def test_the_tasks_planned_are_one_cronjob_that_runs_the_one_command_of_the_schedule(
    objects: Objects,
) -> None:
    # propre à US-2800 : « les tâches planifiées (PBS-5.3) sont des CronJobs, qui n'exécutent que
    # la commande du worker qui inscrit une tâche et la met en file (TFX-10) » : the command the
    # loop of the Compose runs, every five minutes, never two at once, and no storage to reach.
    loop = services()["scheduler"]["command"][-1]
    (job,) = [item for item in objects if item["kind"] == "CronJob"]
    (container,) = pod(job)["containers"]
    assert container["command"] == ["waterfall-worker", "schedule"]
    assert "waterfall-worker schedule" in loop
    assert job["spec"]["schedule"] == "*/5 * * * *"
    assert job["spec"]["concurrencyPolicy"] == "Forbid"
    variables = environment(container)
    assert not [name for name in variables if "STORAGE" in name or "KEYCLOAK" in name]
    assert {"WATERFALL_DATABASE_URL", "WATERFALL_REDIS_URL"} <= variables.keys()
    assert variables["WATERFALL_PURGE_INTERVAL"] == "600"
    # US-2830/L4: the size of the reserve of partitions, read by the worker too, as the Compose's.
    reserve = services()["scheduler"]["environment"]["WATERFALL_PARTITION_RESERVE_SIZE"]
    assert variables["WATERFALL_PARTITION_RESERVE_SIZE"] == "3"
    assert reserve == "${WATERFALL_PARTITION_RESERVE_SIZE:-3}"
    # US-3040: the reading of the accounts is scheduled by the database, not by a variable.
    assert not [name for name in variables if "IDENTITY_SYNC" in name]


def test_the_chart_reads_the_images_of_the_compose(objects: Objects) -> None:
    ours = {
        published(match.group(2).lower())
        for service in services().values()
        if (match := PUBLISHED.match(service["image"]))
    }
    # Caddy is the door of the Compose: the ingress is the chart's. It is also the proxy in TLS of
    # the storage and of the front, in their pods as in the Compose (US-2840).
    third_parties = {
        MIRRORED.sub("", service["image"])
        for name, service in services().items()
        if MIRRORED.match(service["image"]) and name != "caddy"
    }
    images = {
        container["image"]
        for item in objects
        if item["kind"] in {"Deployment", "StatefulSet", "Job", "CronJob"}
        for container in containers(item)
    }
    assert images == ours | third_parties


def test_the_files_the_chart_mounts_are_those_of_the_compose(objects: Objects) -> None:
    configmaps = of_kind(objects, "ConfigMap")
    # The hook has its own, of the steps of the database alone (hooks.yaml).
    assert set(configmaps["hook-files"]["data"]) < set(configmaps["files"]["data"])
    for files in (configmaps["files"], configmaps["hook-files"]):
        for name, content in files["data"].items():
            assert content == (COMPOSE / name).read_text(encoding="utf-8").rstrip("\n"), name


def test_no_pod_reads_the_variables_of_the_services_of_its_namespace(objects: Objects) -> None:
    workloads = [
        item for item in objects if item["kind"] in {"Deployment", "StatefulSet", "Job", "CronJob"}
    ]
    assert workloads
    assert all(pod(item)["enableServiceLinks"] is False for item in workloads)


def test_a_secret_of_the_operator_replaces_the_one_the_chart_makes() -> None:
    objects = rendered({"secrets": {"existingSecret": "operator", "values": None}})
    assert "secrets" not in of_kind(objects, "Secret")
    (api,) = pod(of_kind(objects, "Deployment")["api"])["containers"]
    read = environment(api)["WATERFALL_SERVICE_DATABASE_PASSWORD"]
    assert read == {
        "secretKeyRef": {"name": "operator", "key": "WATERFALL_SERVICE_DATABASE_PASSWORD"}
    }


def test_a_value_the_chart_cannot_do_without_stops_the_rendering_naming_it() -> None:
    with pytest.raises(ChartError, match=r"secrets\.values\.WATERFALL_REDIS_PASSWORD"):
        rendered({"secrets": {"values": {"WATERFALL_REDIS_PASSWORD": ""}}})
    with pytest.raises(ChartError, match=r"platform\.domain"):
        rendered({"platform": {"domain": ""}})


@pytest.mark.story("US-5060")
def test_the_realm_offers_a_forgotten_password_only_when_the_values_say_true(
    objects: Objects,
) -> None:
    # « Mot de passe oublié » est une variable du déploiement, fausse par défaut dans les valeurs du
    # chart : both applications of the realm, the Job and the one beside the restoration, read it.
    def offered(found: Objects) -> list[str]:
        applying = (of_kind(found, "Job")["realm"], of_kind(found, "Deployment")["restore"])
        return [
            environment(container)["WATERFALL_KEYCLOAK_RESET_PASSWORD"]
            for item in applying
            for container in containers(item)
            if container["name"] == "realm"
        ]

    assert offered(objects) == ["false", "false"]
    assert offered(rendered({"keycloak": {"resetPassword": True}})) == ["true", "true"]
    with pytest.raises(ChartError, match=r"keycloak\.resetPassword: true or false, not \"yes\""):
        rendered({"keycloak": {"resetPassword": "yes"}})


@pytest.mark.requirement("WF-EXP-0010-A")
@pytest.mark.story("US-5120")
def test_the_bootstrap_is_a_hook_of_the_upgrade_only_when_the_values_replay_it(
    objects: Objects,
) -> None:
    # « Aucun environnement hors production ne contient une adresse électronique réelle » : the
    # copy anonymised is bootstrapped anew for the link of its administrators kept (#5144), by one
    # value of the chart, false by default, and the hook of the installation alone stays so.
    def hook(found: Objects) -> tuple[str, str]:
        annotations = of_kind(found, "Job")["install"]["metadata"]["annotations"]
        return annotations["helm.sh/hook"], annotations["helm.sh/hook-weight"]

    assert hook(objects) == ("post-install", "10")
    assert hook(rendered({"bootstrap": {"replay": False}})) == ("post-install", "10")
    # Still after the realm (weight 0) and the components (5), as at the installation.
    assert hook(rendered({"bootstrap": {"replay": True}})) == ("post-install,post-upgrade", "10")
    for refused in ("true", "yes", 1):
        with pytest.raises(ChartError, match=r"bootstrap\.replay: true or false, not"):
            rendered({"bootstrap": {"replay": refused}})


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_front_trusts_the_authority_it_is_given() -> None:
    # Its server reaches the API, Redis, and Keycloak through the ingress, trusting the root of
    # the platform: a certificate of the domain the authority of the operator signs is trusted.
    objects = rendered({"transport": {"authority": "local-root"}})
    front = pod(of_kind(objects, "Deployment")["front"])
    assert environment(front["containers"][0])["NODE_EXTRA_CA_CERTS"] == "/trust/root.crt"
    volumes = {volume["name"]: volume for volume in front["volumes"]}
    assert volumes["roots"]["projected"]["sources"] == [
        {"secret": {"name": "local-root", "items": [{"key": "ca.crt", "path": "platform.crt"}]}}
    ]
    assert of_kind(objects, "Secret").keys() == {"secrets"}


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_the_chart_pulls_the_three_images_by_their_new_names(objects: Objects) -> None:
    # « Les images publiées s'appellent wf-project-backend, wf-project-frontend et
    # wf-project-keycloak » (#5123); the keys of images.digests stay the names of the components.
    pulled = {
        container["image"].split("@")[0]
        for item in objects
        if item["kind"] in {"Deployment", "StatefulSet", "Job", "CronJob"}
        for container in containers(item)
        if container["image"].startswith("ghcr.io/waterfall-project/")
    }
    assert pulled == {f"ghcr.io/waterfall-project/{image.package}" for image in IMAGES}
    assert set(chart.CHAIN_DIGESTS) == {"front", "waterfall", "keycloak"}


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_the_values_of_the_chart_name_each_image_of_the_chain_by_its_new_name() -> None:
    values = yaml.safe_load((chart.CHART / "values.yaml").read_text(encoding="utf-8"))["images"]
    assert values["names"] == {image.name: image.package for image in IMAGES}
    assert set(values["digests"]) == set(values["names"])


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
@pytest.mark.parametrize("names", [{"front": ""}, {"keycloak": ""}])
def test_an_image_without_a_name_in_the_registry_stops_the_rendering(
    names: dict[str, str],
) -> None:
    component = next(iter(names))
    with pytest.raises(ChartError, match=rf"images\.names\.{component}"):
        rendered({"images": {"names": names}})


@pytest.mark.requirement("WF-EXP-0010-A")
@pytest.mark.story("US-5120")
def test_what_the_replay_gives_back_is_written_in_the_manifests(objects: Objects) -> None:
    # The upgrade of the replay gives back the instances of the API, the worker and Keycloak taken
    # to zero by hand, and the course of the scheduler suspended: the upgrade — server-side with
    # --force-conflicts, or client-side on three ways — sets a field the hand changed again only
    # for a value its manifest holds.
    deployments = of_kind(objects, "Deployment")
    for component in ("api", "worker", "keycloak"):
        assert deployments[component]["spec"]["replicas"] >= 1
    assert of_kind(objects, "CronJob")["scheduler"]["spec"]["suspend"] is False
