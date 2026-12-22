# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The replay of the bootstrap on a copy anonymised, as the trial of the chart plays it (US-5120).

The steps are held against a ``kubectl`` that answers as a test tells it; that they hold on a
cluster is the trial itself (``wftools.charttrial``).
"""

import re
import time
from pathlib import Path

import pytest

from wftools import chartreplay
from wftools.chartreplay import ReplayTrial, check_kept
from wftools.chartrun import TrialError
from wftools.production import Platform, ProductionError

pytestmark = [pytest.mark.requirement("WF-EXP-0010-A"), pytest.mark.story("US-5120")]

PLATFORM = Platform("waterfall.localhost", 41443, 0)
LINK = f"{PLATFORM.address}/auth/realms/waterfall/login-actions/action-token?key=abc"
KUBECTL = ["kubectl"]


class Cluster:
    """A cluster that answers the commands of the replay, and keeps the order they came in."""

    def __init__(self, *, reruns: bool = True, written: str = "kept@copy.test\n") -> None:
        self.seen: list[str] = []
        self.uid = "uid-1"
        self.reruns = reruns
        self.written = written
        self.logs = f"the bootstrap ran\n{LINK}\n"
        self.running: list[str] = []
        self.pauses: list[float] = []
        self.replicas: dict[str, str] = dict.fromkeys(chartreplay.STOPPED, "1")
        self.suspend = "false"

    def run(self, command: list[str]) -> int:
        self.seen.append(" ".join(command[1:]))
        return 0

    def read(self, command: list[str]) -> tuple[int, str]:
        words = " ".join(command[1:])
        self.seen.append(words)
        if words.startswith("get job"):
            return 0, self.uid
        if words.startswith("get deployment/waterfall-"):
            return 0, self.replicas[words.split()[1].removeprefix("deployment/waterfall-")]
        if words.startswith("get cronjob/waterfall-scheduler"):
            return 0, self.suspend
        if words.startswith("get pod"):
            return 0, self.running.pop(0) if self.running else ""
        if words.startswith("exec"):
            return 0, self.written
        return 0, self.logs

    def upgrade(self) -> None:
        self.seen.append("upgrade bootstrap.replay=true")
        if self.reruns:
            self.uid = "uid-2"

    def trial(self) -> ReplayTrial:
        return ReplayTrial(
            KUBECTL, self.run, self.read, self.upgrade, PLATFORM, pause=self.pauses.append
        )


def test_the_copy_is_anonymised_with_the_services_stopped_then_the_bootstrap_replays() -> None:
    cluster = Cluster()
    assert cluster.trial().hold("real@company.test") == LINK
    steps = cluster.seen
    stopped = steps.index(
        "scale deployment/waterfall-api deployment/waterfall-worker "
        "deployment/waterfall-keycloak --replicas=0"
    )
    suspended = steps.index('patch cronjob/waterfall-scheduler --patch {"spec":{"suspend":true}}')
    waited = next(i for i, step in enumerate(steps) if step.startswith("wait --for=delete pod"))
    assert "app.kubernetes.io/component in (api,worker,keycloak)" in steps[waited]
    assert "scheduler" not in steps[waited]
    anonymised = steps.index(
        "exec deployment/waterfall-restore -c restore -- "
        "waterfall-restore anonymize --yes-this-is-a-copy"
    )
    pods = next(i for i, step in enumerate(steps) if step.startswith("get pod"))
    assert "component=scheduler" in steps[pods]
    assert "--field-selector status.phase!=Succeeded,status.phase!=Failed" in steps[pods]
    assert "--no-headers" in steps[pods]
    assert "custom-columns=NAME:.metadata.name,PHASE:.status.phase" in steps[pods]
    assert waited < pods < anonymised
    upgraded = steps.index("upgrade bootstrap.replay=true")
    assert stopped < suspended < waited < anonymised < upgraded
    assert steps[-1] == "logs job/waterfall-install"
    # Then what the hand changed is held given back: instances, availability, the scheduler.
    available = max(
        steps.index(f"rollout status deployment/waterfall-{name} --timeout=5m")
        for name in chartreplay.STOPPED
    )
    assert not any("--for=condition=Available" in step for step in steps)
    course = steps.index("get cronjob/waterfall-scheduler --output jsonpath={.spec.suspend}")
    instances = [
        steps.index(f"get deployment/waterfall-{name} --output jsonpath={{.spec.replicas}}")
        for name in chartreplay.STOPPED
    ]
    assert upgraded < min(instances) < available < course


@pytest.mark.parametrize(
    ("replicas", "suspend", "message"),
    [
        ({"worker": "0"}, "false", "deployment/waterfall-worker has 0 instances"),
        ({"keycloak": ""}, "false", "deployment/waterfall-keycloak has no instances"),
        ({}, "true", r"still suspended \(true\)"),
        ({}, "", r"still suspended \(unset\)"),
    ],
    ids=["no instance", "no replicas", "suspended", "suspend unset"],
)
def test_an_upgrade_that_did_not_give_back_what_the_hand_took_fails_the_trial(
    replicas: dict[str, str], suspend: str, message: str
) -> None:
    """WF-EXP-0010-A, [US-5120]: the services stopped run again, the scheduler is not suspended."""
    cluster = Cluster()
    cluster.replicas.update(replicas)
    cluster.suspend = suspend
    with pytest.raises(TrialError, match=message):
        cluster.trial().hold("real@company.test")


def test_a_job_of_the_scheduler_running_is_awaited_and_the_past_ones_are_not() -> None:
    cluster = Cluster()
    cluster.running = ["pod/waterfall-scheduler-1-x\n", "pod/waterfall-scheduler-1-x\n"]
    cluster.trial().hold("real@company.test")
    assert cluster.pauses == [chartreplay.POLL, chartreplay.POLL]
    assert not any(" ".join(chartreplay.STOPPED) in s and "scheduler" in s for s in cluster.seen)


def test_a_job_of_the_scheduler_that_never_ends_fails_the_trial(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cluster = Cluster()
    cluster.running = ["waterfall-scheduler-1-x   Pending\n"] * 1000
    clock = iter(range(0, 100000, 100))
    monkeypatch.setattr(time, "monotonic", lambda: float(next(clock)))
    with pytest.raises(TrialError, match=r"still running.*waterfall-scheduler-1-x\s+Pending"):
        cluster.trial().hold("real@company.test")


def test_a_bootstrap_that_did_not_run_again_fails_the_trial() -> None:
    with pytest.raises(TrialError, match="did not run again"):
        Cluster(reruns=False).trial().hold("real@company.test")


def test_a_replay_that_wrote_no_link_fails_the_trial() -> None:
    cluster = Cluster()
    cluster.logs = "the administrator is anonymised\n"
    with pytest.raises(ProductionError, match="wrote no link"):
        cluster.trial().hold("real@company.test")


@pytest.mark.parametrize(
    ("written", "message"),
    [("", "no address"), ("real@company.test\n", "real address")],
    ids=["nothing", "real address"],
)
def test_an_anonymisation_that_names_no_one_or_names_the_real_address_fails_the_trial(
    written: str, message: str
) -> None:
    with pytest.raises(TrialError, match=message):
        check_kept(written, "real@company.test")


def test_the_command_is_the_one_the_document_gives() -> None:
    document = Path(__file__).resolve().parents[2] / "docs" / "exploitation" / "anonymisation.md"
    text = document.read_text(encoding="utf-8")
    assert " ".join(chartreplay.ANONYMISE) in text
    # The value of the replay, the Job it reruns, the scheduler suspended and the pods awaited.
    assert "bootstrap.replay=true --force-conflicts" in text
    # Only for a release applied server-side, which the document says how to read.
    assert "`APPLY_METHOD`" in text
    assert "**`client-side apply`**" in text
    assert "job/<installation>-install" in text
    suspension = """cronjob <installation>-scheduler -p '{"spec":{"suspend":true}}'"""
    assert chartreplay.SCHEDULER == "scheduler"
    assert suspension in text
    assert "kubectl wait --for=delete pod" in text
    assert "component in (api,worker,keycloak)'" in text
    assert "component in (api,worker,keycloak,scheduler)" not in text
    assert chartreplay.ACTIVE in text
    assert "component=scheduler" in text
    # The wait of the notice ends where the trial's does, and says what to look at then.
    assert f"timeout {chartreplay.SCHEDULER_WAIT:.0f} sh -c 'until" in text
    assert "`Pending`" in text
    assert "`Unknown`" in text
    # The loop tests the status of `kubectl get`, and only a bound reached stops the anonymisation.
    assert re.search(
        r"until pods=\$\(kubectl get pod [^)]*--output name\) && \[ -z \"\$pods\" \]", text
    )
    assert re.search(
        r"done' && \\\n\s+kubectl exec deployment/<installation>-restore -c restore -- "
        r"waterfall-restore anonymize",
        text,
    )
    # Every command of the stop block is chained to the exec, so a wait at its bound stops it all.
    assert re.search(
        r"--replicas=0 && \\\n\s+kubectl patch cronjob .*suspend.*' && \\\n"
        r"\s+kubectl wait --for=delete pod .*\n.*component in \(api,worker,keycloak\)' && \\\n"
        r"\s+timeout ",
        text,
    )
    # The simulation is the whole sh block of the document: the update's command, which it names the
    # same, with --dry-run=server in place of --force-conflicts, which would hide the conflicts.
    simulation = re.search(r"```sh\n( *helm upgrade [^`]*--dry-run=server[^`]*)```", text)
    update = re.search(r"```sh\n( *helm upgrade [^`]*--force-conflicts[^`]*)\n *kubectl logs", text)
    assert simulation is not None
    assert update is not None
    assert "--force-conflicts" not in simulation.group(1)
    assert "--dry-run=server" not in update.group(1)
    assert simulation.group(1).replace(" --dry-run=server", "").strip() == (
        update.group(1).replace(" --force-conflicts", "").strip()
    )
    # The simulation is the same command without --force-conflicts, which would hide the conflicts.
    assert "**sans** `--force-conflicts` et avec `--dry-run=server`" in " ".join(text.split())
    assert "kubectl rollout status" in text
    assert "--for=condition=Available" not in text
