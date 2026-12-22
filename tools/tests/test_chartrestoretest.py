# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The test of a restoration under Kubernetes: its Job, closed and deleted (US-2930, WF-EXP-0060).

The environment of the test holds a copy of the production not anonymised (WF-EXP-0010). The chart,
rendered by Helm (marker ``chart``), describes its Job: one pod whose services listen on its
loopback, which declares no port, which no Service selects and a NetworkPolicy closes — nothing in,
out to named peers alone —, deleted with its volumes once the test has ended; and the scheduler,
which makes it, may create Jobs and nothing else, the worker nothing. That it holds on a cluster
is the trial of the chart (``wftools.chartrestoretest``), whose steps are held here against a
``kubectl`` that answers as a test tells it.
"""

import json
from typing import Any

import pytest
import yaml

from wftools import REPOSITORY, chart, chartrestoretest, restoretest_trial
from wftools.chart import ChartError
from wftools.chartrestoretest import RestoreTestTrial
from wftools.restoration_trial import PATIENCE, PAUSE, Clock, TrialError

pytestmark = pytest.mark.story("US-2930")

COMPOSE = REPOSITORY / "deploy" / "compose"
TESTER = {
    "app.kubernetes.io/name": "waterfall",
    "app.kubernetes.io/instance": chart.RELEASE,
    "app.kubernetes.io/component": "restore-test",
}
SIDECARS = ("postgres", "keycloak", "api")
POSTGRES = {"app.kubernetes.io/component": "postgres"}
STORAGE = {"app.kubernetes.io/component": "storage"}

Objects = list[dict[str, Any]]


def rendered(values: dict[str, Any] | None = None) -> Objects:
    return [item for item in yaml.safe_load_all(chart.render(values)) if item]


def released(objects: Objects) -> Objects:
    """Return the objects of the release, without its hooks.

    The hook of the certificates has an account of its own, removed once the hooks have run
    (certificates.yaml, US-2850): no pod of the release holds it.
    """
    return [
        item for item in objects if "helm.sh/hook" not in item["metadata"].get("annotations", {})
    ]


def named(objects: Objects, kind: str, name: str) -> dict[str, Any]:
    (found,) = [
        item for item in objects if item["kind"] == kind and item["metadata"]["name"] == name
    ]
    return found


def job_of(objects: Objects) -> dict[str, Any]:
    """Return the Job the scheduler makes, as the chart describes it to it."""
    configmap = named(objects, "ConfigMap", "waterfall-restore-test")
    return json.loads(configmap["data"]["job.json"])


def container(spec: dict[str, Any], name: str) -> dict[str, Any]:
    (found,) = [
        each for each in [*spec["initContainers"], *spec["containers"]] if each["name"] == name
    ]
    return found


def environment(each: dict[str, Any]) -> dict[str, Any]:
    return {variable["name"]: variable.get("value") for variable in each.get("env", [])}


@pytest.fixture(scope="module")
def objects() -> Objects:
    return rendered()


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_the_test_is_one_pod_whose_services_listen_on_its_loopback_and_declare_no_port(
    objects: Objects,
) -> None:
    # « L'environnement du test n'est joignable par aucun utilisateur » : the PostgreSQL, the
    # Keycloak and the API of the test are sidecars of the pod of the test, on its loopback.
    spec = job_of(objects)["spec"]["template"]["spec"]
    assert [each["name"] for each in spec["containers"]] == ["restore-test"]
    for name in SIDECARS:
        assert container(spec, name)["restartPolicy"] == "Always", name
    every = [*spec["initContainers"], *spec["containers"]]
    assert not [each["name"] for each in every if each.get("ports")]
    assert spec["automountServiceAccountToken"] is False
    assert spec["enableServiceLinks"] is False
    assert not spec.get("hostNetwork")
    assert "listen_addresses=127.0.0.1" in container(spec, "postgres")["command"][-1]
    assert environment(container(spec, "keycloak"))["KC_HTTP_HOST"] == "127.0.0.1"
    # The API listens on the address of WATERFALL_HOST, which the image sets to every address.
    assert environment(container(spec, "api"))["WATERFALL_HOST"] == "127.0.0.1"
    tester = environment(container(spec, "restore-test"))
    # In TLS, under the authority of the test (US-2840).
    assert tester["WATERFALL_RESTORE_TEST_API_ADDRESS"] == "https://127.0.0.1:8000"
    assert tester["WATERFALL_RESTORE_TEST_PATIENCE"] == "1800"


@pytest.mark.chart
@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.story("US-2840")
def test_the_key_of_the_authority_of_the_test_stays_in_the_container_that_makes_it(
    objects: Objects,
) -> None:
    # The clients mount the root alone, each server its own certificate: none reads kept/, the key.
    spec = job_of(objects)["spec"]["template"]["spec"]
    whole: list[str] = []
    parts: dict[str, list[str]] = {}
    for each in [*spec["initContainers"], *spec["containers"]]:
        for mount in each.get("volumeMounts", []):
            if mount["name"] != "test-authority":
                continue
            if "subPath" in mount:
                parts.setdefault(each["name"], []).append(mount["subPath"])
            else:
                whole.append(each["name"])
    assert whole == ["restore-test-authority"]
    assert parts == {
        "postgres": ["certificates/restore-test-postgres"],
        "keycloak": ["trust", "certificates/restore-test-keycloak"],
        "api": ["trust", "certificates/restore-test-api"],
        "restore-test": ["trust"],
    }


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_no_service_selects_the_pod_of_the_test_and_a_network_policy_lets_nothing_in(
    objects: Objects,
) -> None:
    labels = job_of(objects)["spec"]["template"]["metadata"]["labels"]
    assert labels == TESTER
    services = [item for item in objects if item["kind"] == "Service"]
    assert services
    assert not [
        item["metadata"]["name"]
        for item in services
        if chartrestoretest.selected(item["spec"].get("selector") or {}, labels)
    ]
    policy = named(objects, "NetworkPolicy", "waterfall-restore-test")["spec"]
    assert policy["podSelector"]["matchLabels"] == TESTER
    assert policy["policyTypes"] == ["Ingress", "Egress"]
    assert policy["ingress"] == []
    # Out, each rule names where it leads: the DNS of the cluster, the PostgreSQL and the storage
    # of the production, by their pods; no rule without its `to`, which would lead anywhere.
    egress = policy["egress"]
    assert all(rule.get("to") for rule in egress)
    led = {
        tuple((port["protocol"], port["port"]) for port in rule["ports"]): rule["to"]
        for rule in egress
    }
    assert led == {
        (("UDP", 53), ("TCP", 53)): [
            {
                "namespaceSelector": {
                    "matchLabels": {"kubernetes.io/metadata.name": "kube-system"}
                },
                "podSelector": {"matchLabels": {"k8s-app": "kube-dns"}},
            }
        ],
        (("TCP", 5432),): [{"podSelector": {"matchLabels": {**TESTER, **POSTGRES}}}],
        (("TCP", 3900),): [{"podSelector": {"matchLabels": {**TESTER, **STORAGE}}}],
    }


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_the_job_its_pod_and_its_volumes_are_deleted_once_the_test_has_ended(
    objects: Objects,
) -> None:
    # « … et n'existe plus après le test. » : deleted at once, never tried again, bounded; its
    # databases and its password on volumes of the pod alone.
    job = job_of(objects)["spec"]
    assert job["ttlSecondsAfterFinished"] == 0
    assert job["backoffLimit"] == 0
    assert job["activeDeadlineSeconds"] == 21600
    spec = job["template"]["spec"]
    assert spec["restartPolicy"] == "Never"
    volumes = {volume["name"]: volume for volume in spec["volumes"]}
    assert volumes["shared"]["emptyDir"]["medium"] == "Memory"
    assert set(volumes["databases"]) == {"name", "emptyDir"}
    assert set(volumes["files"]) == {"name", "configMap"}


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
def test_the_scheduler_alone_may_create_jobs_and_the_worker_holds_no_right_of_the_cluster(
    objects: Objects,
) -> None:
    # The scheduler runs a fixed command and reads no file of a user; the worker reads the imports:
    # the token that may create a Job — any pod, any Secret of the namespace — is the scheduler's.
    role = named(objects, "Role", "waterfall-restore-test")
    assert role["rules"] == [{"apiGroups": ["batch"], "resources": ["jobs"], "verbs": ["create"]}]
    binding = named(objects, "RoleBinding", "waterfall-restore-test")
    assert binding["roleRef"]["name"] == "waterfall-restore-test"
    assert [subject["name"] for subject in binding["subjects"]] == ["waterfall-scheduler"]
    accounts = [
        item["metadata"]["name"] for item in released(objects) if item["kind"] == "ServiceAccount"
    ]
    assert accounts == ["waterfall-scheduler"]
    assert len([item for item in released(objects) if item["kind"] == "RoleBinding"]) == 1
    scheduler = named(objects, "CronJob", "waterfall-scheduler")
    spec = scheduler["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    assert spec["serviceAccountName"] == "waterfall-scheduler"
    (schedule,) = spec["containers"]
    assert schedule["command"] == ["waterfall-worker", "schedule"]
    assert environment(schedule)["WATERFALL_RESTORE_TEST_JOB"] == "/restore-test/job.json"
    assert environment(schedule)["WATERFALL_RESTORE_TEST_INTERVAL"] == "2592000"
    (mount,) = [mount for mount in schedule["volumeMounts"] if mount["name"] == "restore-test"]
    assert (mount["mountPath"], mount["readOnly"]) == ("/restore-test", True)
    worker = named(objects, "Deployment", "waterfall-worker")["spec"]["template"]["spec"]
    assert "serviceAccountName" not in worker
    assert "WATERFALL_RESTORE_TEST_JOB" not in environment(worker["containers"][0])


@pytest.mark.chart
def test_the_databases_of_the_test_are_made_as_under_compose(objects: Objects) -> None:
    configmap = named(objects, "ConfigMap", "waterfall-restore-test")
    said = (COMPOSE / "restore-test-database.sql").read_text(encoding="utf-8").rstrip("\n")
    assert configmap["data"]["restore-test-database.sql"] == said


@pytest.mark.chart
def test_without_the_test_the_chart_makes_none_of_it() -> None:
    objects = rendered({"restoreTest": {"enabled": False}})
    assert not [
        item["metadata"]["name"] for item in objects if "restore-test" in item["metadata"]["name"]
    ]
    assert not [
        item for item in released(objects) if item["kind"] in {"ServiceAccount", "RoleBinding"}
    ]
    scheduler = named(objects, "CronJob", "waterfall-scheduler")
    spec = scheduler["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    assert "serviceAccountName" not in spec
    (schedule,) = spec["containers"]
    assert "WATERFALL_RESTORE_TEST_JOB" not in environment(schedule)
    assert "WATERFALL_RESTORE_TEST_INTERVAL" not in environment(schedule)


PROVIDED_STORAGE = [{"ipBlock": {"cidr": "10.0.0.6/32"}}]
PROVIDED_POSTGRES = [{"ipBlock": {"cidr": "10.0.0.5/32"}}]
# The roots of the certificates of the components of the operator (US-2840).
TRUSTED = {"providedAuthority": "operator-roots"}


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    ("address", "port"),
    [("https://s3.example.org", 443), ("http://s3.example.org", 80), ("http://s3:9000", 9000)],
)
def test_the_test_leaves_for_the_storage_an_operator_provides_at_its_peers_and_its_port(
    address: str, port: int
) -> None:
    objects = rendered(
        {
            "storage": {"enabled": False, "address": address},
            "postgresql": {"enabled": False, "host": "db.example.org", "port": 6432},
            "secrets": {"existingSecret": "operator", "values": None},
            "transport": TRUSTED,
            "restoreTest": {
                "egress": {"storage": PROVIDED_STORAGE, "postgresql": PROVIDED_POSTGRES}
            },
        }
    )
    egress = named(objects, "NetworkPolicy", "waterfall-restore-test")["spec"]["egress"]
    assert all(rule.get("to") for rule in egress)
    led = {rule["ports"][0]["port"]: rule["to"] for rule in egress}
    assert led[port] == PROVIDED_STORAGE
    assert led[6432] == PROVIDED_POSTGRES


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    ("given", "said"),
    [
        (
            {
                "storage": {"enabled": False, "address": "https://s3.example.org"},
                "transport": TRUSTED,
            },
            r"restoreTest\.egress\.storage",
        ),
        (
            {
                "postgresql": {"enabled": False, "host": "db.example.org"},
                "secrets": {"existingSecret": "operator", "values": None},
                "transport": TRUSTED,
            },
            r"restoreTest\.egress\.postgresql",
        ),
    ],
    ids=["storage", "postgresql"],
)
def test_a_component_provided_without_its_peers_stops_the_rendering_rather_than_let_the_copy_out(
    given: dict[str, Any], said: str
) -> None:
    with pytest.raises(ChartError, match=said):
        rendered(given)


@pytest.mark.chart
@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize("cidr", ["0.0.0.0/0", "::/0"])
@pytest.mark.parametrize("peer", ["dns", "postgresql", "storage"])
def test_a_peer_that_is_any_address_stops_the_rendering(peer: str, cidr: str) -> None:
    # [US-4410] #6263: on its port, the copy would leave for anywhere, the API of Kubernetes
    # included, which the pod of the test must find refused to be known confined.
    anywhere = [{"ipBlock": {"cidr": cidr}}]
    given: dict[str, Any] = {
        "storage": {"enabled": False, "address": "https://s3.example.org"},
        "postgresql": {"enabled": False, "host": "db.example.org"},
        "secrets": {"existingSecret": "operator", "values": None},
        "transport": TRUSTED,
        "restoreTest": {
            "egress": {"storage": PROVIDED_STORAGE, "postgresql": PROVIDED_POSTGRES, peer: anywhere}
        },
    }
    with pytest.raises(ChartError, match=rf"restoreTest\.egress: the ipBlock {cidr} is any"):
        rendered(given)


GONE = 'Error from server (NotFound): pods "waterfall-restore-test-0193a0b2-x" not found'
ABSENT = 'container "confinement" not found in pod "waterfall-restore-test-0193a0b2-x"'
READ = "the pod of the test is confined after 2.1 s: …\n"
SHOWN = {
    "was gone before what its confinement printed could be read",
    "confinement printed nothing",
    "could not read what its confinement printed",
}


POD: dict[str, Any] = {
    "metadata": {"name": "waterfall-restore-test-0193a0b2-x", "uid": "u-1", "labels": TESTER},
    "spec": {
        "automountServiceAccountToken": False,
        "initContainers": [{"name": "confinement"}, {"name": "postgres"}],
        "containers": [{"name": "restore-test"}],
    },
    "status": {
        "phase": "Running",
        "podIP": "10.244.0.42",
        "initContainerStatuses": [
            {"name": "confinement", "state": {"terminated": {"exitCode": 0}}},
            {"name": "postgres", "state": {"running": {}}},
        ],
    },
}
WAIT = {
    "name": "confinement",
    "image": "waterfall@sha256:1",
    "command": ["python3", "-c", "…", "60"],
}
JOB: dict[str, Any] = {
    "spec": {
        "template": {
            "metadata": {"labels": TESTER},
            "spec": {"initContainers": [WAIT, {"name": "transport"}], "containers": []},
        }
    }
}
FIRST = chartrestoretest.FIRST_SECOND
WITNESS = chartrestoretest.WITNESS
SINCE = "2026-11-21 19:00:00+00"
DECOY_ADDRESS = "10.244.0.77"
STAND_IN_ADDRESS = "10.244.0.88"


class Cluster:
    """A ``kubectl`` that answers as a test tells it, and keeps what it was asked."""

    def __init__(
        self,
        *,
        reached: str = "",
        left: list[str] | None = None,
        tested: str = "t",
        services: list[dict[str, Any]] | None = None,
        confined: tuple[str, str] = ("5432", ""),
    ) -> None:
        # The phase of the pod of the test when it is listed: "Succeeded" for a test that is over.
        self.phase = "Running"
        self.reached = reached
        # What the pod of the test reaches on 5432: the PostgreSQL of the production, the decoy.
        self.production, self.escaped = confined
        # How many first probes the policy has not yet made what it makes, a pod just created not
        # yet bound by it (#6263): the decoy reached, the stand-in reached, the PostgreSQL not.
        self.late_decoy = 0
        self.late_stand_in = 0
        self.late_production = 0
        self.left = left or [""]
        self.tested = tested
        self.services = services or []
        self.ran: list[str] = []
        # The pod that runs the wait of the test: its phases as it is asked, what its wait said,
        # and what its container reached at its first second.
        self.first_phases = ["Pending", "Succeeded"]
        self.first_said = "the pod of the test is confined after 2.1 s"
        self.first_reached = "waterfall-postgres"
        # What the witness, the same pod without the wait, reached at its first second.
        self.witnessed = "waterfall-postgres"
        self.witness_phase = "Succeeded"
        # What the wait of the pod of the test printed, when it is still there to be read.
        self.test_said: tuple[int, str] = (1, GONE)

    def late(self, said: str) -> str:
        """Answer a probe the policy has not yet bound, as many times as the test says."""
        if self.late_decoy and said.endswith(f"{DECOY_ADDRESS} 5432"):
            self.late_decoy -= 1
            return "reached:5432\n"
        if self.late_stand_in and f"exec {chartrestoretest.PROBER} " in said:
            self.late_stand_in -= 1
            return "reached:5432,8000\n"
        if self.late_production and said.endswith("waterfall-postgres 5432"):
            self.late_production -= 1
            return "reached:\n"
        return ""

    def first_second(self, said: str) -> str:
        """Answer what is asked of the Job of the test and of the pod that runs its wait."""
        if "get configmap waterfall-restore-test" in said:
            return json.dumps(JOB)
        if f"get pod {FIRST} " in said:
            phases = self.first_phases
            return phases.pop(0) if len(phases) > 1 else phases[0]
        answers = {
            f"logs {FIRST} -c": self.first_said,
            f"logs {FIRST}": f"reached:{self.first_reached}\n",
            f"get pod {WITNESS} ": self.witness_phase,
            f"logs {WITNESS}": f"reached:{self.witnessed}\n",
        }
        return next((answer for marker, answer in answers.items() if marker in said), "")

    def read(self, command: list[str]) -> tuple[int, str]:
        said = " ".join(command)
        self.ran.append(said)
        if f"logs {POD['metadata']['name']} -c" in said:
            return self.test_said
        return self.answer(said)

    def answer(self, said: str) -> tuple[int, str]:
        """Answer a command, the log of the pod of the test aside."""
        if found := self.late(said) or self.first_second(said):
            return 0, found
        answers: dict[str, str] = {
            restoretest_trial.NOW: SINCE,
            restoretest_trial.VERIFIED: "1",
            restoretest_trial.OPEN: "0",
            "get pods --selector": json.dumps(
                {"items": [{**POD, "status": {**POD["status"], "phase": self.phase}}]}
            ),
            f"get pod {chartrestoretest.STAND_IN}": STAND_IN_ADDRESS,
            "get services": json.dumps({"items": self.services}),
            f"exec {chartrestoretest.PROBER} ": f"reached:{self.reached}\n",
            "restore_test WHERE": self.tested,
        }
        if "get jobs,pods" in said:
            return 0, self.left.pop(0) if len(self.left) > 1 else self.left[0]
        if f"get pod {chartrestoretest.DECOY}" in said:
            return 0, DECOY_ADDRESS
        ports = {f"{DECOY_ADDRESS} 5432": self.escaped, "waterfall-postgres 5432": self.production}
        for end, port in ports.items():
            if said.endswith(end):
                return 0, f"reached:{port}\n"
        for marker, answer in answers.items():
            if marker in said:
                return 0, answer
        return 0, ""


class Time:
    """A time that passes by the pauses of the trial alone."""

    def __init__(self) -> None:
        self.at = 0.0

    def now(self) -> float:
        return self.at

    def pause(self, seconds: float) -> None:
        self.at += seconds


def trial_on(cluster: Cluster, time: Time | None = None) -> RestoreTestTrial:
    time = time or Time()
    clock = Clock(now=time.now, pause=time.pause)
    return RestoreTestTrial(["kubectl", "-n", "waterfall"], cluster.read, "image:tag", clock)


def deleted(name: str) -> str:
    """Return the deletion of a pod of the trial, forced so that its name is free at once."""
    return (
        f"kubectl -n waterfall delete pod {name} --grace-period=0 --force --wait=false "
        "--ignore-not-found"
    )


def probes_of_the_decoy(cluster: Cluster) -> list[str]:
    return [said for said in cluster.ran if said.endswith(f"{DECOY_ADDRESS} 5432")]


def probes_of_the_stand_in(cluster: Cluster) -> list[str]:
    return [said for said in cluster.ran if f"exec {chartrestoretest.PROBER} " in said]


# The probes made within POLICY_DELAY: the first, then one after each pause.
BOUND = int(chartrestoretest.POLICY_DELAY / PAUSE) + 1


@pytest.mark.requirement("WF-EXP-0060-A")
def test_the_trial_plans_the_test_finds_it_closed_then_gone_and_inscribed() -> None:
    cluster = Cluster(left=["job.batch/waterfall-restore-test-0193a0b2", ""])
    trial_on(cluster).hold()
    created = [said for said in cluster.ran if "create job" in said]
    scheduler = "--from=cronjob/waterfall-scheduler"
    assert created == [
        f"kubectl -n waterfall create job trial-schedule-backup {scheduler}",
        f"kubectl -n waterfall create job trial-schedule-restore-test {scheduler}",
    ]
    (probe,) = probes_of_the_stand_in(cluster)
    assert probe.endswith(f"{STAND_IN_ADDRESS} 5432 8000 8080 9000")
    assert sum("get jobs,pods" in said for said in cluster.ran) == 2
    assert any(f"finished_at >= '{SINCE}'" in said for said in cluster.ran)
    # The decoy started before the test, probed from the pod of the test, then deleted.
    decoy = chartrestoretest.DECOY
    started = next(i for i, said in enumerate(cluster.ran) if f"run {decoy}" in said)
    scheduled = next(i for i, said in enumerate(cluster.ran) if "schedule-restore-test" in said)
    assert started < scheduled
    # [US-4410] #6146: the ports are probed on a stand-in under the labels of the test, which
    # listens and is waited for, from a durable pod of the namespace without them, waited for
    # Ready and asked into; both deleted with the others.
    stand_in = chartrestoretest.STAND_IN
    prober = chartrestoretest.PROBER
    standing = next(i for i, said in enumerate(cluster.ran) if f"run {stand_in} " in said)
    (proving,) = [i for i, said in enumerate(cluster.ran) if f"run {prober} " in said]
    prober_ready = cluster.ran.index(
        f"kubectl -n waterfall wait --for=condition=Ready pod/{prober} --timeout=600s"
    )
    waited = next(i for i, said in enumerate(cluster.ran) if f"exec {stand_in} " in said)
    probed = cluster.ran.index(probe)
    assert standing < proving < prober_ready < waited < probed
    assert (
        f"--labels={','.join(f'{k}={v}' for k, v in sorted(TESTER.items()))} "
        in cluster.ran[standing]
    )
    # [US-4860] #6213: the program the stand-in is given, whose listening is run apart.
    assert cluster.ran[standing].endswith(f"-c {chartrestoretest.STAND_IN_LISTEN}")
    assert "--labels" not in cluster.ran[proving]
    assert "--image=image:tag" in cluster.ran[proving]
    assert deleted(stand_in) in cluster.ran
    assert deleted(prober) in cluster.ran
    # [US-4410] #6146: from a pod of its own under the labels of the test, not by `kubectl exec` in
    # the pod of the test, which has often ended: it is not exec'd but for its API to listen.
    # One durable pod under the labels of the test, waited for Ready, asked into for each probe.
    confined = chartrestoretest.CONFINED
    (starting,) = [said for said in cluster.ran if f"run {confined} " in said]
    selector = ",".join(f"{key}={value}" for key, value in sorted(TESTER.items()))
    assert f"--labels={selector} " in starting
    assert "--rm" not in starting
    assert "--image=image:tag" in starting
    ready = f"wait --for=condition=Ready pod/{confined} "
    waiting = next(i for i, said in enumerate(cluster.ran) if ready in said)
    asked = [i for i, said in enumerate(cluster.ran) if f"exec {confined} " in said]
    assert cluster.ran.index(starting) < waiting < asked[0]
    assert [cluster.ran[i].split()[-2] for i in asked] == [DECOY_ADDRESS, "waterfall-postgres"]
    assert deleted(confined) in cluster.ran
    assert not [
        said
        for said in cluster.ran
        if "python3 -c import socket, sys" in said and "exec waterfall-restore-test" in said
    ]
    assert deleted(decoy) in cluster.ran


@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    ("given", "shown"),
    [
        ((0, READ), "confinement: the pod of the"),
        ((1, GONE), "was gone before what its confinement printed could be read"),
        ((0, "\n"), "confinement printed nothing"),
        ((1, "forbidden: no right"), "could not read what its confinement printed: forbidden"),
        ((1, ABSENT), f"could not read what its confinement printed: {ABSENT}"),
    ],
    ids=["read", "gone", "empty", "unreadable", "container-absent"],
)
def test_what_the_wait_of_the_pod_of_the_test_printed_is_shown_and_not_held(
    given: tuple[int, str], shown: str, capsys: pytest.CaptureFixture[str]
) -> None:
    # [US-4410] #6263, #6294: the Job is deleted as soon as the test ends, often before its log is
    # asked; only a pod gone is said gone, a container absent is one more failure to read.
    cluster = Cluster(left=[""])
    cluster.test_said = given
    trial_on(cluster).hold()
    assert f"kubectl -n waterfall logs {POD['metadata']['name']} -c confinement" in cluster.ran
    out = capsys.readouterr().out
    assert shown in out
    # None of the other branches speaks.
    assert [label for label in SHOWN if label in out and label not in shown] == []


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_policy_that_binds_the_decoy_late_is_waited_for_not_mistaken_for_a_leak() -> None:
    # [US-4410] #6263: the first probes from a pod of the test's labels reach the decoy, then not.
    cluster = Cluster()
    cluster.late_decoy = 3
    trial_on(cluster).hold()
    assert len(probes_of_the_decoy(cluster)) == 4
    assert len(probes_of_the_stand_in(cluster)) == 1


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_policy_that_binds_the_stand_in_late_is_waited_for_not_mistaken_for_a_leak() -> None:
    # [US-4410] #6263: the first probes reach the stand-in, then not; the probe creates no pod.
    cluster = Cluster()
    cluster.late_stand_in = 3
    trial_on(cluster).hold()
    assert len(probes_of_the_stand_in(cluster)) == 4
    assert sum(f"run {chartrestoretest.PROBER} " in said for said in cluster.ran) == 1
    assert len(probes_of_the_decoy(cluster)) == 1


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_production_unreached_while_the_policy_is_applied_is_asked_again() -> None:
    # [US-4410] #6263: the PostgreSQL is asked again with the decoy, within the same bound.
    cluster = Cluster()
    cluster.late_production = 2
    trial_on(cluster).hold()
    production = [said for said in cluster.ran if said.endswith("waterfall-postgres 5432")]
    assert len(production) == 3
    assert len(probes_of_the_decoy(cluster)) == 3


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_decoy_still_reached_after_the_policy_delay_fails_the_trial_and_deletes_the_pods() -> (
    None
):
    # [US-4410] A real leak fails at the bound of POLICY_DELAY, not at that of a backup.
    cluster = Cluster(confined=("5432", "5432"))
    time = Time()
    with pytest.raises(TrialError, match="does not name"):
        trial_on(cluster, time).hold()
    assert len(probes_of_the_decoy(cluster)) == BOUND
    assert time.at == chartrestoretest.POLICY_DELAY
    for name in (
        chartrestoretest.CONFINED,
        chartrestoretest.DECOY,
        chartrestoretest.STAND_IN,
        chartrestoretest.PROBER,
    ):
        assert deleted(name) in cluster.ran


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_test_that_ends_before_the_probes_does_not_change_what_they_prove() -> None:
    # [US-4410] #6146: a test of a few seconds is over when it is looked at; its ports are proved
    # closed on a stand-in under its labels, and nothing is asked into its pod.
    cluster = Cluster()
    cluster.phase = "Succeeded"
    trial_on(cluster).hold()
    assert not [said for said in cluster.ran if " exec " in said and "-c api" in said]
    assert probes_of_the_stand_in(cluster)
    assert any(f"finished_at >= '{SINCE}'" in said for said in cluster.ran)


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_stand_in_that_never_listens_fails_the_trial_and_is_deleted() -> None:
    class Deaf(Cluster):
        def read(self, command: list[str]) -> tuple[int, str]:
            if f"exec {chartrestoretest.STAND_IN} " in " ".join(command):
                self.ran.append(" ".join(command))
                return 1, ""
            return super().read(command)

    cluster = Deaf()
    with pytest.raises(TrialError, match="stand-in of the test did not listen"):
        trial_on(cluster).hold()
    assert deleted(chartrestoretest.STAND_IN) in cluster.ran


def test_a_probe_that_reaches_not_even_the_production_fails_the_trial() -> None:
    # Else a probe that reaches nothing would say the test confined.
    cluster = Cluster(confined=("", ""))
    with pytest.raises(TrialError, match="does not reach the PostgreSQL"):
        trial_on(cluster).hold()
    assert len(probes_of_the_decoy(cluster)) == BOUND


def test_a_port_of_the_test_reached_from_the_namespace_fails_the_trial() -> None:
    # [US-4410] At the bound of POLICY_DELAY, from the one pod that probes.
    cluster = Cluster(reached="8000")
    time = Time()
    with pytest.raises(TrialError, match="reaches the ports 8000 of the test"):
        trial_on(cluster, time).hold()
    assert len(probes_of_the_stand_in(cluster)) == BOUND
    assert time.at == chartrestoretest.POLICY_DELAY
    assert sum(f"run {chartrestoretest.PROBER} " in said for said in cluster.ran) == 1


def test_a_service_that_selects_the_pod_of_the_test_fails_the_trial() -> None:
    service = {"metadata": {"name": "exposed"}, "spec": {"selector": TESTER}}
    with pytest.raises(TrialError, match="Services exposed select the pod"):
        trial_on(Cluster(services=[service])).hold()


def test_a_test_that_did_not_succeed_fails_the_trial() -> None:
    with pytest.raises(TrialError, match="no test of a restoration that succeeded"):
        trial_on(Cluster(tested="f")).hold()


def test_a_job_that_outlives_the_test_fails_the_trial() -> None:
    with pytest.raises(TrialError, match="remains after the test"):
        trial_on(Cluster(left=["pod/waterfall-restore-test-0193a0b2-x"])).hold()


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"automountServiceAccountToken": True}, "mounts a token"),
        ({"hostNetwork": True}, "network"),
        ({"containers": [{"name": "restore-test", "ports": [{"containerPort": 8000}]}]}, "ports"),
    ],
)
def test_a_pod_of_the_test_that_opens_itself_fails_the_trial(
    change: dict[str, Any], said: str
) -> None:
    pod = {**POD, "spec": {**POD["spec"], **change}}
    with pytest.raises(TrialError, match=said):
        chartrestoretest.check_closed(pod, [])


def test_an_empty_selector_selects_no_pod_and_the_probe_says_what_it_reached() -> None:
    assert chartrestoretest.selected({}, TESTER) is False
    assert chartrestoretest.selected({"app.kubernetes.io/component": "api"}, TESTER) is False
    assert chartrestoretest.reached("noise\nreached:5432,8000\n") == ["5432", "8000"]
    with pytest.raises(TrialError, match="said nothing"):
        chartrestoretest.reached("pod deleted")


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_pod_of_the_test_reaches_at_its_first_second_the_postgresql_and_not_the_decoy() -> None:
    # [US-4410] #6263: a pod under the labels of the test runs its wait, as the Job the scheduler
    # makes describes it, then connects at once: the decoy refused, the PostgreSQL reached.
    cluster = Cluster()
    trial_on(cluster).confined_at_start()
    (started,) = [said for said in cluster.ran if f" run {FIRST} " in said]
    selector = ",".join(f"{key}={value}" for key, value in sorted(TESTER.items()))
    assert f"--labels={selector} " in started
    overrides = json.loads(started.split("--overrides=", 1)[1])["spec"]
    assert overrides["initContainers"] == [WAIT]
    assert overrides["automountServiceAccountToken"] is False
    (container,) = overrides["containers"]
    assert container["image"] == "image:tag"
    assert container["command"][-2:] == [DECOY_ADDRESS, "waterfall-postgres"]
    decoy = next(i for i, said in enumerate(cluster.ran) if f"run {chartrestoretest.DECOY}" in said)
    assert decoy < cluster.ran.index(started)
    assert deleted(FIRST) in cluster.ran
    assert deleted(chartrestoretest.DECOY) in cluster.ran
    # The witness: the same pod, under the same labels, without the wait, started just before.
    (witness,) = [said for said in cluster.ran if f" run {WITNESS} " in said]
    assert f"--labels={selector} " in witness
    witnessed = json.loads(witness.split("--overrides=", 1)[1])["spec"]
    assert witnessed["initContainers"] == []
    assert witnessed["containers"][0]["command"] == container["command"]
    assert decoy < cluster.ran.index(witness) < cluster.ran.index(started)
    assert deleted(WITNESS) in cluster.ran


@pytest.mark.story("US-4860")
def test_the_pod_with_the_wait_is_read_once_it_has_ended_and_not_before() -> None:
    # #6302: what an unended pod has logged says nothing of what it reaches.
    class Slow(Cluster):
        ended = False

        def read(self, command: list[str]) -> tuple[int, str]:
            said = " ".join(command)
            if said.endswith(f"logs {FIRST}") and not self.ended:
                self.ran.append(said)
                return 0, ""
            code, output = super().read(command)
            if f"get pod {FIRST} " in said:
                self.ended = output == "Succeeded"
            return code, output

    cluster = Slow()
    cluster.first_phases = ["Pending", "Running", "Running", "Succeeded"]
    trial_on(cluster).confined_at_start()
    assert cluster.ended


@pytest.mark.story("US-4860")
@pytest.mark.parametrize(
    ("caller", "name"),
    [
        ("hold", chartrestoretest.STAND_IN),
        ("hold", chartrestoretest.DECOY),
        ("confined_at_start", chartrestoretest.DECOY),
    ],
    ids=["stand-in", "decoy", "decoy-at-start"],
)
def test_a_pod_to_probe_without_an_address_fails_the_trial(caller: str, name: str) -> None:
    # #6213: a probe of no address reaches nothing, which would pass for closed.
    class Homeless(Cluster):
        def read(self, command: list[str]) -> tuple[int, str]:
            said = " ".join(command)
            if f"get pod {name} " in said:
                self.ran.append(said)
                return 0, ""
            return super().read(command)

    cluster = Homeless()
    with pytest.raises(TrialError, match=f"the pod {name} has no address"):
        getattr(trial_on(cluster), caller)()
    # Deleted, the trial played again makes it anew.
    assert deleted(name) in cluster.ran
    if name == chartrestoretest.STAND_IN:
        assert not probes_of_the_stand_in(cluster)
    else:
        # Nothing goes on after the decoy: no test planned, no pod started to probe it.
        assert [said.split()[4] for said in cluster.ran if " run " in said] == [name]
        assert not [said for said in cluster.ran if "schedule-restore-test" in said]


@pytest.mark.story("US-4860")
@pytest.mark.parametrize("caller", ["hold", "confined_at_start"])
def test_a_decoy_that_never_listens_fails_the_trial_and_is_deleted(caller: str) -> None:
    # #6213: left behind, it would fail the trial played again on AlreadyExists.
    class Deaf(Cluster):
        def read(self, command: list[str]) -> tuple[int, str]:
            said = " ".join(command)
            if f"exec {chartrestoretest.DECOY} " in said:
                self.ran.append(said)
                return 1, ""
            return super().read(command)

    cluster = Deaf()
    with pytest.raises(TrialError, match="the decoy did not listen"):
        getattr(trial_on(cluster), caller)()
    assert deleted(chartrestoretest.DECOY) in cluster.ran


class Listed(Cluster):
    """A cluster whose pod of the test is listed only after some empty listings."""

    def __init__(self, empty: int, remaining: str) -> None:
        super().__init__(left=[remaining, ""])
        self.empty = empty

    def read(self, command: list[str]) -> tuple[int, str]:
        said = " ".join(command)
        if "get pods --selector" in said and self.empty:
            self.empty -= 1
            self.ran.append(said)
            return 0, json.dumps({"items": []})
        return super().read(command)


@pytest.mark.story("US-4860")
def test_a_pod_of_the_test_not_yet_made_is_waited_for_while_its_job_remains() -> None:
    # #6214: the Job is there, its pod not yet: no failure.
    cluster = Listed(1, "job.batch/waterfall-restore-test-0193a0b2")
    time = Time()
    trial_on(cluster, time).hold()
    assert time.at >= PAUSE
    assert probes_of_the_stand_in(cluster)


@pytest.mark.story("US-4860")
@pytest.mark.parametrize("phase", ["Running", "Failed"], ids=["never-listed", "failed-then-gone"])
def test_a_test_gone_before_its_pod_was_seen_fails_the_trial_at_once_saying_so(phase: str) -> None:
    # #6214: ended, or failed, then deleted by the TTL with its Job: nothing is left to wait for.
    class Vanishing(Cluster):
        listed = phase != "Failed"

        def read(self, command: list[str]) -> tuple[int, str]:
            said = " ".join(command)
            if "get pods --selector" in said:
                self.ran.append(said)
                items = [] if self.listed else [{**POD, "status": {"phase": "Failed"}}]
                self.listed = True
                return 0, json.dumps({"items": items})
            return super().read(command)

    cluster = Vanishing()
    time = Time()
    with pytest.raises(TrialError, match="neither the Job of the test nor a pod of it remains"):
        trial_on(cluster, time).hold()
    assert time.at < chartrestoretest.TEST_PATIENCE / 100
    assert deleted(chartrestoretest.DECOY) in cluster.ran


@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    ("witnessed", "shown"),
    [
        (f"{DECOY_ADDRESS},waterfall-postgres", "a witness without the wait reached the decoy"),
        ("waterfall-postgres", "a witness without the wait did not reach the decoy"),
    ],
    ids=["window", "bound-at-once"],
)
def test_the_witness_without_the_wait_is_shown_and_not_held(
    witnessed: str, shown: str, capsys: pytest.CaptureFixture[str]
) -> None:
    # [US-4410] #6263: a plugin that binds a new pod at once opens no window: the witness reaches
    # no decoy then, which proves nothing against the wait, and does not fail the trial.
    cluster = Cluster()
    cluster.witnessed = witnessed
    trial_on(cluster).confined_at_start()
    assert shown in capsys.readouterr().out


@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize("phase", ["Failed", "Running"], ids=["failed", "never-ends"])
def test_a_witness_that_fails_or_never_ends_is_told_and_the_pod_with_the_wait_is_still_read(
    phase: str, capsys: pytest.CaptureFixture[str]
) -> None:
    # [US-4410] #6295: only the result of the witness is not held, its course is not either: the
    # trial tells it, and goes on to read the pod that runs the wait.
    cluster = Cluster()
    cluster.witness_phase = phase
    trial_on(cluster).confined_at_start()
    shown = capsys.readouterr().out
    assert "the witness without the wait is not held" in shown
    assert "a witness without the wait ended in no answer" in shown
    # The pod with the wait is read, waited for; the log of a witness that has not ended is not.
    assert any(
        said.endswith(f"logs {FIRST} -c {chartrestoretest.CONFINEMENT}") for said in cluster.ran
    )
    if phase == "Running":
        assert not any(f"logs {WITNESS}" in said for said in cluster.ran)
    assert deleted(WITNESS) in cluster.ran


@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    ("reached", "said"),
    [
        (f"{DECOY_ADDRESS},waterfall-postgres", "at its first second, a pod the policy does not"),
        ("", "does not reach, at its first second, the PostgreSQL"),
    ],
    ids=["decoy", "nothing"],
)
def test_a_pod_of_the_test_that_escapes_or_reaches_nothing_at_its_first_second_fails_the_trial(
    reached: str, said: str
) -> None:
    # [US-4410] #6263: reached nothing, the network was not up, which proves no confinement.
    cluster = Cluster()
    cluster.first_reached = reached
    with pytest.raises(TrialError, match=said):
        trial_on(cluster).confined_at_start()
    assert deleted(FIRST) in cluster.ran


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_wait_that_found_no_policy_fails_the_trial_with_what_it_said() -> None:
    # [US-4410] #6263: on a network plugin that applies no policy, the wait fails at its bound.
    cluster = Cluster()
    cluster.first_phases = ["Pending", "Failed"]
    cluster.first_said = "the pod of the test is not confined after 60 s: …"
    with pytest.raises(TrialError, match="first-second failed: the pod of the test is not"):
        trial_on(cluster).confined_at_start()
    assert deleted(FIRST) in cluster.ran
    assert deleted(chartrestoretest.DECOY) in cluster.ran


@pytest.mark.requirement("WF-EXP-0060-A")
def test_a_pod_of_the_trial_that_never_ends_fails_at_the_patience() -> None:
    # [US-4410] #6263: a pod that runs the wait and never ends — its image never pulled, its node
    # never found — does not hold the trial forever: it fails it, its pods deleted.
    cluster = Cluster()
    cluster.first_phases = ["Running"]
    time = Time()
    with pytest.raises(TrialError, match="did not end in 600 s"):
        trial_on(cluster, time).confined_at_start()
    assert time.at >= PATIENCE
    assert deleted(FIRST) in cluster.ran
    assert deleted(WITNESS) in cluster.ran


@pytest.mark.requirement("WF-EXP-0060-A")
@pytest.mark.parametrize(
    ("first", "statuses", "said"),
    [
        ("postgres", [], "is postgres, not confinement"),
        (
            "confinement",
            [{"name": "confinement", "state": {"waiting": {"reason": "x"}}}],
            "did not end well",
        ),
        (
            "confinement",
            [{"name": "confinement", "state": {"terminated": {"exitCode": 1}}}],
            "did not end well",
        ),
    ],
    ids=["not-first", "waiting", "failed"],
)
def test_a_pod_of_the_test_that_did_not_wait_first_for_its_policy_fails_the_trial(
    first: str, statuses: list[dict[str, Any]], said: str
) -> None:
    # [US-4410] #6263: the pod the scheduler made ran its wait first, and the wait ended well.
    pod = {
        **POD,
        "spec": {**POD["spec"], "initContainers": [{"name": first}]},
        "status": {**POD["status"], "initContainerStatuses": statuses},
    }
    with pytest.raises(TrialError, match=said):
        chartrestoretest.check_confined_first(pod)
