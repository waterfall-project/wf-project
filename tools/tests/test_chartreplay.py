# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The replay of the bootstrap on a copy anonymised, as the trial of the chart plays it (US-5120).

The steps are held against a ``kubectl`` that answers as a test tells it; that they hold on a
cluster is the trial itself (``wftools.charttrial``).
"""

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

    def run(self, command: list[str]) -> int:
        self.seen.append(" ".join(command[1:]))
        return 0

    def read(self, command: list[str]) -> tuple[int, str]:
        words = " ".join(command[1:])
        self.seen.append(words)
        if words.startswith("get job"):
            return 0, self.uid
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
    assert waited < pods < anonymised
    assert stopped < suspended < waited < anonymised < steps.index("upgrade bootstrap.replay=true")
    assert steps[-1] == "logs job/waterfall-install"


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
    cluster.running = ["pod/waterfall-scheduler-1-x\n"] * 1000
    clock = iter(range(0, 100000, 100))
    monkeypatch.setattr(time, "monotonic", lambda: float(next(clock)))
    with pytest.raises(TrialError, match="still running"):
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
    assert "job/<installation>-install" in text
    suspension = """cronjob <installation>-scheduler -p '{"spec":{"suspend":true}}'"""
    assert chartreplay.SCHEDULER == "scheduler"
    assert suspension in text
    assert "kubectl wait --for=delete pod" in text
    assert "component in (api,worker,keycloak)'" in text
    assert "component in (api,worker,keycloak,scheduler)" not in text
    assert chartreplay.ACTIVE in text
    assert "component=scheduler" in text
