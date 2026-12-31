# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The upgrade of the chart under load, its rollback and the second upgrade (US-2850).

The cluster is made, N installed, upgraded, rolled back and upgraded again by ``make chart-upgrade``
in the full tier of the chain (``make check-chart``), from the base of the pull request or of the
queue; these tests hold what the trial decides by itself — which version is N, what it is not
executed for, what each passage must leave — on a cluster played by a fake.

The tests citing WF-EXP-0030-A (its first and third sentences) and WF-DAT-0140-A (its second) hold
the parts of the trial by which it closes those criteria: no request failed and no one signed out
through an upgrade, the rollback on the schema of N+1, no migration already applied run again.
"""

import json
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from test_chartversion import BASE, BRANCH, LINEAR, OLDER, PARENT, RENUMBERED, git

from wftools import (
    chartconsole,
    chartload,
    chartpolicy,
    charttrial,
    chartupgrade,
    chartversion,
    kubetools,
)
from wftools.chartload import Tally
from wftools.charttrial import Tools, Trial
from wftools.chartupgrade import Upgrade
from wftools.chartversion import UpgradeError, Version
from wftools.images import REGISTRY, Holding
from wftools.production import Answer, Browser, Platform, ProductionError

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping


pytestmark = pytest.mark.story("US-2850")

PLATFORM = Platform("waterfall.localhost", 41443, 0)
OF_N = {"front": f"sha256:{'1' * 64}", "waterfall": f"sha256:{'2' * 64}"}
OF_BRANCH = {"front": f"sha256:{'3' * 64}", "waterfall": f"sha256:{'4' * 64}"}
"""The digests of the images of N and of the branch, as the cluster holds them."""


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_trial_not_executed_says_so_and_what_it_does_not_hold_and_makes_no_cluster(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_tool(_name: str) -> None:
        raise AssertionError

    monkeypatch.setattr(chartupgrade, "_read", git())
    monkeypatch.setattr(charttrial, "tools_of", no_tool)
    assert chartupgrade.main([BASE], {"WATERFALL_IMAGE_TAG": BRANCH}) == 0
    said = capsys.readouterr().out
    assert "wftools.chartupgrade: not executed:" in said
    assert "carries no chart" in said
    assert "WF-EXP-0030-A, WF-DAT-0140-A are not held" in said
    assert "::notice::" not in said


@pytest.mark.requirement("WF-EXP-0030-A")
def test_on_github_actions_a_trial_without_base_is_an_annotation_of_the_job(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # A full tier run by hand gives no base: the job stays green, its summary says why.
    monkeypatch.setattr(chartupgrade, "_read", git())
    assert chartupgrade.main([""], {"WATERFALL_IMAGE_TAG": BRANCH, "GITHUB_ACTIONS": "true"}) == 0
    said = capsys.readouterr().out
    assert said.startswith("::notice::wftools.chartupgrade: not executed: no base is given")


def a_pod(name: str, digests: Mapping[str, str], made: str, **changes: Any) -> dict[str, Any]:
    """Return a pod as kubectl lists it, running the front of ``digests`` beside a third party."""
    item: dict[str, Any] = {
        "metadata": {
            "name": name,
            "uid": changes.get("uid", f"uid-{name}"),
            "creationTimestamp": made,
            "ownerReferences": [{"kind": changes.get("owner", "ReplicaSet")}],
        },
        "status": {
            "phase": changes.get("phase", "Running"),
            "containerStatuses": [{"restartCount": changes.get("restarts", 0)}],
        },
        "spec": {
            "containers": [
                {"image": f"{REGISTRY}/wf-project-frontend@{digests['front']}"},
                {"image": "mirror/caddy@sha256:0"},
            ]
        },
    }
    if changes.get("ending"):
        item["metadata"]["deletionTimestamp"] = made
    return item


def front(digests: Mapping[str, str]) -> frozenset[str]:
    return frozenset({f"wf-project-frontend@{digests['front']}"})


def unsent(*_: object) -> Answer:
    pytest.fail("no request is sent but by the load")


def no_sender(*_: object) -> None:
    return None


@dataclass
class Cluster:
    """A cluster played by a fake: what Helm made of the release, and what the database says."""

    replay: bool = False
    rollback_migrates: bool = False
    stale: bool = False
    restarts_data: str = ""
    """The passage that restarts PostgreSQL, ``upgrade`` or ``rollback``; none when empty."""
    renews: str = ""
    """The data component whose pod each passage replaces, with a configuration changed or not."""
    renews_configuration: bool = False
    renews_image: bool = False
    renewals: int = 0
    digests: Mapping[str, str] = field(default_factory=dict[str, str])
    restarted: int = 0
    jobs: int = 0
    upgrades: int = 0
    schema: str = "0054_n"
    stamps: list[str] = field(default_factory=list[str])
    recorded: bool = False
    verbs: list[str] = field(default_factory=list[str])
    given: list[dict[str, str]] = field(default_factory=list[dict[str, str]])
    """The digests of the images each installation or upgrade was given."""
    unmonitored: int = 0
    """The upgrade, first or second, after which the exporter of PostgreSQL does not sign in."""
    redis_down: int = 0
    realm: frozenset[str] = frozenset({"added-by-hand"})
    """The names of the client policies of the realm, and of their profiles."""
    policed: Mapping[str, bool] = field(
        default_factory=lambda: {"install": False, "upgrade": True, "second": True}
    )
    """The passages that leave the realm with the policy of the clients of the contract."""
    taking: frozenset[str] = frozenset({chartpolicy.NAME})
    """What the command of the page takes out of the realm."""
    typed: list[tuple[str, list[str]]] = field(default_factory=list[tuple[str, list[str]]])
    """The command of the page as played, after the last verb of Helm."""

    def run(self, command: list[str]) -> int:
        if command[0] != "helm":
            return 0
        verb = command[1]
        self.verbs.append(verb)
        if "--values" in command:
            given = Path(command[command.index("--values") + 1]).read_text(encoding="utf-8")
            self.given.append(json.loads(given).get("images", {}).get("digests", {}))
        passage = "second" if verb == "upgrade" and self.upgrades else verb
        if self.policed.get(passage):
            self.realm |= {chartpolicy.NAME}
        if verb == self.restarts_data:
            self.restarted += 1
        if self.renews:
            self.renewals += 1
        if verb == "rollback":
            assert command[2:4] == ["waterfall", "1"]
            self.digests = OF_N
            if self.rollback_migrates:
                self.stamps.append("UPDATE 0054_n")
            return 0
        self.jobs += 1
        if verb == "install":
            self.digests = OF_N
            return 0
        self.upgrades += 1
        if not self.stale:
            self.digests = OF_BRANCH
        if self.upgrades == 1 or self.replay:
            assert self.recorded
            self.stamps.append("UPDATE 0055_n1")
            self.schema = "0055_n1"
        return 0

    def read(self, command: list[str]) -> tuple[int, str]:
        if "psql" in command:
            return 0, self.sql(command[-1].removeprefix("--command="))
        if (said := self.job_or_exporter(command)) is not None:
            return 0, said
        if chartupgrade.DATA_PODS in command:
            # PostgreSQL's fixed pod, unless each passage renews it: never two of one name (#6083).
            postgres = a_pod(
                "waterfall-postgres-0",
                OF_N,
                "2026-11-25T09:00:00Z",
                owner="StatefulSet",
                restarts=self.restarted,
            )
            fixed = [] if self.renews == "postgres" else [postgres]
            return 0, json.dumps({"items": [*fixed, *self.renewed()]})
        if chartupgrade.SERVING_PODS in command:
            return 0, "front-1 the API dropped the connection"
        if "wide" in command:
            return 0, "api-1 Terminating"
        if "pods" in command:
            made = f"2026-11-25T10:{self.jobs:02d}:30Z"
            return 0, json.dumps({"items": [a_pod("api-1", self.digests, made)]})
        raise AssertionError(command)

    def in_realm(self, command: list[str]) -> str:
        """Read the client policies of the realm, or take out of it what the page takes."""
        named = [{"name": name} for name in sorted(self.realm)]
        if not command[-1].endswith(chartpolicy.READ):
            self.typed.append((self.verbs[-1], command))
            self.realm -= self.taking
        return "".join(f"{json.dumps({name: named})}\n" for name in chartpolicy.LISTS)

    def job_or_exporter(self, command: list[str]) -> str | None:
        """Say the policies of the realm, the Job, the endpoints, the metrics of an exporter."""
        if "realm" in command:
            return self.in_realm(command)
        if "endpointslices" in command:  # No Service leads anywhere: no replacement is seen.
            return '{"items": []}'
        if chartupgrade.MIGRATE in command:
            return f"uid-{self.jobs}|1|2026-11-25T10:{self.jobs:02d}:00Z"
        if chartupgrade.REDIS_METRICS in command:
            return f"# TYPE redis_up gauge\nredis_up {int(self.upgrades != self.redis_down)}\n"
        if chartupgrade.EXPORTER_METRICS not in command:
            return None
        assert command[command.index("exec") + 1] == chartupgrade.PROMETHEUS
        up = 0 if self.upgrades == self.unmonitored else 1
        return f"# TYPE pg_up gauge\npg_up {up}\npg_up_seconds 10\n"

    def renewed(self) -> list[dict[str, Any]]:
        """Return the pod of ``renews``, made anew by each passage, its checksum changed or not."""
        if not self.renews:
            return []
        pod = a_pod(
            f"waterfall-{self.renews}-0",
            OF_N,
            "2026-11-25T09:00:00Z",
            owner="StatefulSet",
            uid=f"uid-{self.renews}-{self.renewals}",
        )
        checksum = f"sum-{self.renewals}" if self.renews_configuration else "sum"
        if self.renews_image:
            pod["spec"]["containers"] = [{"image": f"mirror/{self.renews}:{self.renewals}"}]
        pod["metadata"]["labels"] = {chartload.COMPONENT: self.renews}
        pod["metadata"]["annotations"] = {chartload.CONFIGURATION: checksum}
        return [pod]

    def sql(self, query: str) -> str:
        if query == chartupgrade.RECORD:
            self.recorded = True
            return ""
        if query == chartupgrade.SCHEMA:
            return f"{self.schema}\n"
        if query == chartupgrade.STAMPS:
            return "\n".join(self.stamps)
        if query == chartupgrade.CLEAR:
            self.stamps.clear()
            return ""
        raise AssertionError(query)


@pytest.fixture
def loaded(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Hold every passage under a load the fake says was there, and sign in without a cluster."""
    passages: list[int] = []

    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        passages.append(1)
        yield Tally(sent=chartload.LEAST)

    def hold(_trial: Trial, _email: str, _console: object) -> Browser:
        return Browser(unsent)

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(chartconsole, "check_console_not_served", no_sender)
    monkeypatch.setattr(Trial, "hold", hold)
    monkeypatch.setattr(Trial, "sender", no_sender)
    monkeypatch.setattr(chartpolicy, "check_sign_in", no_sender)
    return passages


def upgrade_on(cluster: Cluster, folder: Path) -> Upgrade:
    tools = Tools(["kind"], ["kubectl"], ["helm"])
    trial = Trial(tools, cluster.run, cluster.read, folder, PLATFORM)
    return Upgrade(trial, Version("the base", BASE, BASE), folder / "n", OF_N, OF_BRANCH)


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.requirement("WF-DAT-0140-A")
def test_n_is_upgraded_under_load_rolled_back_on_the_schema_of_n1_and_upgraded_again(
    tmp_path: Path, loaded: list[int], capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = Cluster()
    upgrade_on(cluster, tmp_path).hold({"images": {"digests": OF_BRANCH}})
    assert cluster.verbs == ["install", "upgrade", "rollback", "upgrade"]
    assert len(loaded) == 3
    assert cluster.given == [OF_N, OF_BRANCH, OF_BRANCH]
    said = capsys.readouterr().out
    assert "the migrations ran first, from 0054_n to 0055_n1 (1 applied)" in said
    assert "the rollback replaced and restarted no pod of postgres, redis, storage" in said
    assert "runs again on the schema of the branch, 0055_n1" in said
    assert "none already applied ran again" in said


@pytest.mark.story("US-4410")
@pytest.mark.parametrize("upgrade", [1, 2])
def test_each_upgrade_holds_that_the_exporter_of_postgresql_signs_in(
    tmp_path: Path, loaded: list[int], capsys: pytest.CaptureFixture[str], upgrade: int
) -> None:
    # #6106: a platform installed before US-4410 has no waterfall_monitor until the hook makes it;
    # pg_up 1, read where Prometheus collects it, says the role signs in with the Secret's password.
    upgrade_on(Cluster(), tmp_path).hold({})
    said = capsys.readouterr().out
    assert "after the upgrade, the exporter of PostgreSQL signs in" in said
    assert "after the second upgrade, the exporter of PostgreSQL signs in" in said
    passage = "the upgrade" if upgrade == 1 else "the second upgrade"
    with pytest.raises(UpgradeError, match=f"^after {passage}, pg_up is not 1"):
        upgrade_on(Cluster(unmonitored=upgrade), tmp_path).hold({})
    assert len(loaded) == 3 + (1 if upgrade == 1 else 3)
    for metrics in ("", "pg_up 10\n", 'pg_up{server="a"} 1\n'):
        with pytest.raises(UpgradeError, match="pg_up is not 1"):
            chartupgrade.check_monitored(metrics, passage)


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize("passage", ["upgrade", "rollback"])
def test_a_passage_that_restarts_a_data_component_fails(tmp_path: Path, passage: str) -> None:
    cluster = Cluster(restarts_data=passage)
    with pytest.raises(ProductionError, match="waterfall-postgres-0 was restarted by the passage"):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_storage_pod_whose_configuration_changed_is_replaced_by_the_three_passages(
    tmp_path: Path, loaded: list[int], capsys: pytest.CaptureFixture[str]
) -> None:
    """US-2850, US-4410: Garage reads its configuration at its start only (decision #5967)."""
    cluster = Cluster(renews="storage", renews_configuration=True)
    upgrade_on(cluster, tmp_path).hold({"images": {"digests": OF_BRANCH}})
    assert cluster.verbs == ["install", "upgrade", "rollback", "upgrade"]
    assert len(loaded) == 3
    said = capsys.readouterr().out
    assert said.count("replaced waterfall-storage-0, whose configuration it changed") == 3
    assert "and restarted no other pod of postgres, redis, storage" in said


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
def test_a_storage_pod_replaced_with_its_configuration_unchanged_fails(tmp_path: Path) -> None:
    """US-4410: a pod made anew with the same checksum and image is a restart nothing explains."""
    cluster = Cluster(renews="storage")
    with pytest.raises(ProductionError, match="waterfall-storage-0 was restarted by the passage"):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize("component", ["redis", "postgres"])
def test_only_the_storage_is_spared_when_its_configuration_changes(
    tmp_path: Path, component: str
) -> None:
    """US-4410, #4089: Redis and PostgreSQL stay held, whatever their checksum."""
    cluster = Cluster(renews=component, renews_configuration=True)  # one pod a name, #6083
    refused = rf"waterfall-{component}-0 was restarted by the passage: \('uid-{component}-\d+'"
    with pytest.raises(ProductionError, match=refused):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_storage_pod_whose_image_and_configuration_changed_is_named_once_for_its_image(
    tmp_path: Path, loaded: list[int], capsys: pytest.CaptureFixture[str]
) -> None:
    """US-4410: the image comes first; the configuration is not named again for the same pod."""
    cluster = Cluster(renews="storage", renews_configuration=True, renews_image=True)
    upgrade_on(cluster, tmp_path).hold({})
    assert len(loaded) == 3
    said = capsys.readouterr().out
    assert said.count("replaced waterfall-storage-0, whose image it changed,") == 3
    assert "whose configuration it changed" not in said


@pytest.mark.usefixtures("loaded")
def test_without_a_data_component_running_the_trial_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def none(_upgrade: Upgrade) -> dict[str, tuple[str, int]]:
        return {}

    cluster = Cluster()
    monkeypatch.setattr(Upgrade, "data", none)
    with pytest.raises(UpgradeError, match="no pod of postgres, redis, storage runs"):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.requirement("WF-DAT-0140-A")
@pytest.mark.usefixtures("loaded")
def test_a_second_upgrade_that_applies_a_migration_again_fails(tmp_path: Path) -> None:
    with pytest.raises(UpgradeError, match="the second upgrade wrote the stamp"):
        upgrade_on(Cluster(replay=True), tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
def test_a_rollback_that_touches_the_schema_fails(tmp_path: Path) -> None:
    with pytest.raises(UpgradeError, match="the rollback wrote the stamp"):
        upgrade_on(Cluster(rollback_migrates=True), tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
def test_an_upgrade_that_leaves_the_instances_of_n_fails(tmp_path: Path) -> None:
    with pytest.raises(
        UpgradeError, match=f"runs wf-project-frontend@{OF_N['front']}, not an image of the bra"
    ):
        upgrade_on(Cluster(stale=True), tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_request_that_fails_during_a_passage_fails_the_trial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=["the account answered 502"])

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(Trial, "sender", no_sender)
    upgrade = upgrade_on(Cluster(), tmp_path)
    browser = Browser(unsent)
    with pytest.raises(ProductionError, match="1 of 50 requests failed"):
        upgrade.under_load(browser, lambda: None, "the upgrade")


def test_what_the_serving_pods_said_at_the_first_failure_is_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=["digest WATERFALL_API_UNREACHABLE"])

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(Trial, "sender", no_sender)
    upgrade = upgrade_on(Cluster(), tmp_path)
    with pytest.raises(ProductionError, match="WATERFALL_API_UNREACHABLE"):
        upgrade.under_load(Browser(unsent), lambda: None, "the upgrade")
    said = capsys.readouterr().err
    assert said.count("at the first failure of the upgrade:") == 1
    assert "front-1 the API dropped the connection" in said


def test_what_the_serving_pods_said_is_printed_when_the_passage_itself_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=["digest WATERFALL_API_UNREACHABLE"])

    def passage() -> None:
        message = "helm upgrade failed"
        raise UpgradeError(message)

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(Trial, "sender", no_sender)
    upgrade = upgrade_on(Cluster(), tmp_path)
    with pytest.raises(UpgradeError, match="helm upgrade failed"):
        upgrade.under_load(Browser(unsent), passage, "the upgrade")
    said = capsys.readouterr().err
    assert said.count("at the first failure of the upgrade:") == 1
    assert "front-1 the API dropped the connection" in said


def test_a_failure_is_witnessed_while_the_passage_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = Tally(sent=chartload.LEAST)
    asked: list[int] = []
    monkeypatch.setattr(chartupgrade, "WATCHED", 0.001)

    def witness(_upgrade: Upgrade) -> str:
        asked.append(1)
        return "front-1 the API dropped the connection"

    monkeypatch.setattr(Upgrade, "witness", witness)
    upgrade = upgrade_on(Cluster(), tmp_path)
    with upgrade.witnessed(held) as said:
        held.record("the account answered 502")
        while not said:
            threading.Event().wait(0.001)
        assert asked == [1]
    assert asked == [1]


def test_a_passage_without_failure_reads_no_log(tmp_path: Path) -> None:
    upgrade = upgrade_on(Cluster(), tmp_path)
    with upgrade.witnessed(Tally(sent=chartload.LEAST)) as said:
        pass
    assert said == []


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_the_images_of_a_version_published_before_the_renaming_keep_their_former_names() -> None:
    # « Les versions déjà publiées gardent leurs anciens noms » (#5123): N is 0.3.0, the branch is
    # a commit, and the pods of each run the images under the names of its own.
    assert chartupgrade.designations(OF_N, "0.3.0") == {
        f"front@sha256:{'1' * 64}",
        f"waterfall@sha256:{'2' * 64}",
    }
    assert chartupgrade.designations(OF_N, BASE) == chartupgrade.designations(OF_N)
    former = a_pod("front-1", OF_N, "2026-11-25T10:02:00Z")
    former["spec"]["containers"] = [{"image": f"{REGISTRY}/front@{OF_N['front']}"}]
    found = chartupgrade.serving({"items": [former]})
    assert found == {"front-1": ("2026-11-25T10:02:00Z", frozenset({f"front@{OF_N['front']}"}))}
    chartupgrade.check_serving(found, OF_N, "0.3.0", of=Version("0.3.0", BASE, "0.3.0"))
    with pytest.raises(UpgradeError, match="not an image of the branch"):
        chartupgrade.check_serving(found, OF_N, "the branch")


def all_held(_read: chartversion.Read, _tag: str, **_: object) -> Holding:
    return Holding.HELD


def no_pull(_run: object, _tag: str) -> None:
    return None


RENUMBERED_BASE = {BASE: LINEAR, PARENT: LINEAR, OLDER: {"0058_a.py": "blob-a"}, BRANCH: RENUMBERED}


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_base_passed_over_is_said_before_the_trial_and_the_branch_is_resolved_first(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    asked: list[list[str]] = []
    read = git("", frozenset({BASE, PARENT, OLDER}), (BASE, PARENT, OLDER), RENUMBERED_BASE)

    def spying(command: list[str]) -> tuple[int, str]:
        asked.append(command)
        return read(command)

    def stop(_name: str) -> None:
        message = "stop here"
        raise kubetools.ToolError(message)

    monkeypatch.setattr(chartupgrade, "_read", spying)
    monkeypatch.setattr(chartupgrade, "images_held", all_held)
    monkeypatch.setattr(charttrial, "tools_of", stop)
    monkeypatch.setattr(chartupgrade, "pull", no_pull)
    chartupgrade.main([BASE], {"WATERFALL_IMAGE_TAG": BRANCH, "GITHUB_ACTIONS": "true"})
    said = capsys.readouterr().out
    assert said.splitlines()[0].startswith(
        f"::notice::wftools.chartupgrade: the migrations of {BASE[:12]} are not a prefix of "
        f"those of {BRANCH[:12]}"
    )
    assert f"the trial starts from {OLDER[:12]}" in said.splitlines()[0]
    resolved = asked.index(["git", "rev-parse", "--verify", f"{BRANCH}^{{commit}}"])
    assert resolved < asked.index(["git", "rev-list", "--first-parent", "--max-count=20", BASE])


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_renumbered_base_with_no_prefix_is_not_executed_by_the_tool_and_says_why(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    read = git(
        "",
        frozenset({BASE, PARENT}),
        (BASE, PARENT),
        {BASE: LINEAR, PARENT: LINEAR, BRANCH: RENUMBERED},
    )
    monkeypatch.setattr(chartupgrade, "_read", read)
    monkeypatch.setattr(chartupgrade, "images_held", all_held)
    assert chartupgrade.main([BASE], {"WATERFALL_IMAGE_TAG": BRANCH, "GITHUB_ACTIONS": "true"}) == 0
    said = capsys.readouterr().out
    assert said.startswith("::notice::wftools.chartupgrade: not executed: the migrations of")
    assert "0059_own.py (as 0059_other.py in the branch)" in said
    assert "are not held" in said


def test_an_image_tag_that_names_no_commit_fails_by_name(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def read(command: list[str]) -> tuple[int, str]:
        if command[:3] == ["git", "rev-parse", "--verify"]:
            return 128, "fatal: Needed a single revision"
        raise AssertionError(command)

    monkeypatch.setattr(chartupgrade, "_read", read)
    assert chartupgrade.main([BASE], {"WATERFALL_IMAGE_TAG": "latest"}) == 1
    assert "WATERFALL_IMAGE_TAG names no commit here" in capsys.readouterr().err
