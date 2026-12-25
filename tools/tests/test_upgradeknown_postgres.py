# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The upgrade under load admits the restart of PostgreSQL the 0.4.1 announces (US-5510, #7345).

Its entry of ``tools/upgrade-known.toml`` admits that the pod of PostgreSQL is replaced, and the
pages that say the database unavailable meanwhile, through the three passages; nothing else. Played
on the fake cluster of ``test_chartupgrade``, whose looks, before and after each passage, bound the
window of the replacement.
"""

import json
import time
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest
from test_chartupgrade import OF_BRANCH, OF_N, Cluster, a_pod, upgrade_on

from wftools import (
    REPOSITORY,
    chartconsole,
    chartload,
    chartreplacement,
    chartupgrade,
    upgradeknown,
)
from wftools.chartload import ANSWERED, LED_TO_SIGN_IN, SIGNED_OUT, Tally
from wftools.chartreplacement import Look, Window
from wftools.charttrial import Trial
from wftools.production import Browser, ProductionError
from wftools.upgradeknown import Known, KnownError

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path

pytestmark = pytest.mark.story("US-5510")

POSTGRES = Known("0.4.1", "postgres", "#7345", "la mémoire partagée de PostgreSQL")
REDIS = Known("0.4.1", "redis", "#1", "une autre décision")
UNAVAILABLE = "digest WATERFALL_COMPONENT_UNAVAILABLE"
PAGE = f"{SIGNED_OUT}: https://waterfall.localhost:60361/account, 'Mon compte — Waterfall'"
# What the queue of 2026-12-24 refused (#7333), word for word: the page of the account, answered
# 200, streams the failure of its read of the account.
DATABASE = f"{PAGE}, {UNAVAILABLE};database"
LOST = f"{LED_TO_SIGN_IN}: 307 /login?next=%2Faccount"
IMAGE = "postgres:18"


@dataclass
class PostgresCluster(Cluster):
    """A cluster each passage of which makes the pod of PostgreSQL anew, a request failing then."""

    known: tuple[Known, ...] = (POSTGRES,)
    failure: str = DATABASE
    """What the request held through each replacement says."""
    late: str | None = None
    """What the requests held once PostgreSQL is back say, when they fail."""
    same_template: bool = False
    crashes: int = 0
    """The restarts of each new pod of PostgreSQL."""
    redis_anew: bool = False
    """Whether each passage makes the pod of Redis anew too."""
    held: Tally = field(default_factory=Tally)
    again: list[str] = field(default_factory=list[str])
    """The sign-ins after a passage."""

    def run(self, command: list[str]) -> int:
        code = super().run(command)
        if command[0] == "helm" and command[1] != "install":
            self.renewals += 1
            now = time.monotonic()
            self.held.record(self.failure, now, now)
        return code

    def job_or_exporter(self, command: list[str]) -> str | None:
        if "endpointslices" in command:
            endpoint = {"targetRef": {"uid": f"uid-postgres-{self.renewals}"}}
            return json.dumps({"items": [{"endpoints": [endpoint]}]})
        if "pg_isready" in command:
            return ""
        return super().job_or_exporter(command)

    def read(self, command: list[str]) -> tuple[int, str]:
        if chartupgrade.DATA_PODS not in command:
            return super().read(command)
        template = "n" if self.same_template or self.digests == OF_N else "branch"
        postgres = a_pod(
            "waterfall-postgres-0",
            OF_N,
            "2026-12-25T09:00:00Z",
            owner="StatefulSet",
            uid=f"uid-postgres-{self.renewals}",
            restarts=self.crashes if self.renewals else 0,
        )
        postgres["spec"]["containers"] = [{"image": IMAGE}]
        postgres["metadata"]["labels"] = {
            chartload.COMPONENT: "postgres",
            "controller-revision-hash": template,
        }
        made = self.renewals if self.redis_anew else 0
        redis = a_pod(f"waterfall-redis-{made}", OF_N, "2026-12-25T09:00:00Z")
        redis["metadata"]["labels"] = {
            chartload.COMPONENT: "redis",
            "pod-template-hash": f"redis-{made}",
        }
        return 0, json.dumps({"items": [postgres, redis]})


def play(cluster: PostgresCluster, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Install N, upgrade, roll back and upgrade again, requests held through each passage."""

    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        cluster.held = Tally(sent=chartload.LEAST)
        yield cluster.held

    def wait(_seconds: float) -> None:
        for _ in range(chartload.LEAST):
            now = time.monotonic()
            cluster.held.record(cluster.late, now, now)

    def hold(*_: object) -> Browser:
        return Browser(unsent)

    def sign_in_again(_browser: object, _platform: object, email: str) -> None:
        cluster.again.append(email)

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(chartconsole, "check_console_not_served", nothing)
    monkeypatch.setattr(Trial, "hold", hold)
    monkeypatch.setattr(Trial, "sender", nothing)
    monkeypatch.setattr(upgradeknown, "sign_in_again", sign_in_again)
    # Requests are sent while ``hold_after`` waits, once PostgreSQL is back, and only then.
    monkeypatch.setattr(
        chartreplacement, "time", SimpleNamespace(monotonic=time.monotonic, sleep=wait)
    )
    made = upgrade_on(cluster, folder)
    chartupgrade.Upgrade(
        made.trial, made.version, made.chart_n, OF_N, OF_BRANCH, cluster.known
    ).hold({})


def unsent(*_: object) -> Any:
    pytest.fail("no request is sent but by the load")


def nothing(*_: object) -> None:
    return None


def test_the_entry_admits_postgresql_made_anew_through_the_three_passages_and_no_sign_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = PostgresCluster()
    play(cluster, tmp_path, monkeypatch)
    assert cluster.verbs == ["install", "upgrade", "rollback", "upgrade"]
    assert cluster.again == []
    said = capsys.readouterr().out
    replaced = "replaced the pod of postgres as tools/upgrade-known.toml admits: 1 of 101 requests"
    assert said.count(replaced) == 3
    assert said.count("replaced waterfall-postgres-0, as tools/upgrade-known.toml admits") == 3
    assert said.count("none failed but the 1 admitted") == 3
    assert "no longer named the first administrator" not in said


@pytest.mark.parametrize("known", [(), (REDIS,)], ids=["no entry", "the entry of Redis"])
def test_without_its_own_entry_postgresql_made_anew_fails_the_trial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, known: tuple[Known, ...]
) -> None:
    with pytest.raises(ProductionError, match=r"1 of 51 requests failed .*;database"):
        play(PostgresCluster(known=known), tmp_path, monkeypatch)


@pytest.mark.parametrize("known", [(), (REDIS,)], ids=["no entry", "the entry of Redis"])
def test_without_its_own_entry_the_pod_itself_may_not_be_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, known: tuple[Known, ...]
) -> None:
    # No request fails: the pod alone is judged.
    cluster = PostgresCluster(known=known)
    monkeypatch.setattr(Tally, "record", nothing)
    with pytest.raises(ProductionError, match="waterfall-postgres-0 was restarted by the passage"):
        play(cluster, tmp_path, monkeypatch)


@pytest.mark.parametrize(
    "failure",
    [
        LOST,
        f"{SIGNED_OUT}: https://waterfall.localhost/login, 'Connexion'",
        f"{PAGE}, digest WATERFALL_SESSION_LOST",
        f"{PAGE}, {UNAVAILABLE};cache",
        f"{PAGE}, {UNAVAILABLE};storage",
        f"{PAGE}, digest WATERFALL_API_UNREACHABLE",
        f"{ANSWERED} 500",
        f"{ANSWERED} 500, {UNAVAILABLE};database",
        f"{ANSWERED} 502, {UNAVAILABLE};database",
        f"{ANSWERED} 503",
        "GET /account did not answer: refused",
    ],
)
def test_the_entry_admits_no_session_lost_nor_another_error_in_the_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    cluster = PostgresCluster(failure=failure)
    with pytest.raises(ProductionError, match=r"1 of 101 requests failed during the passage"):
        play(cluster, tmp_path, monkeypatch)
    assert cluster.again == []


@pytest.mark.parametrize("late", [DATABASE, LOST])
def test_the_entry_admits_no_failure_once_postgresql_is_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, late: str
) -> None:
    with pytest.raises(ProductionError, match=r"50 of 101 requests failed during the passage"):
        play(PostgresCluster(late=late), tmp_path, monkeypatch)


@pytest.mark.parametrize(("began", "ended"), [(9.0, 9.9), (14.6, 14.7)], ids=["before", "after"])
def test_a_refusal_outside_the_window_is_kept(began: float, ended: float) -> None:
    held = Tally()
    held.record(DATABASE, began, ended)
    window = Window("postgres", 10.0, 14.5, announced=True)
    assert chartreplacement.admit(held, [window], "the upgrade").failed == [DATABASE]


def test_the_entry_admits_no_restart_of_redis(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cluster = PostgresCluster(redis_anew=True)
    with pytest.raises(ProductionError, match="the pod waterfall-redis-0 is gone"):
        play(cluster, tmp_path, monkeypatch)
    assert cluster.again == []


def test_a_pod_of_postgresql_made_anew_from_the_same_template_is_not_admitted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ProductionError, match=r"1 of 51 requests failed .*;database"):
        play(PostgresCluster(same_template=True), tmp_path, monkeypatch)


def test_a_new_pod_of_postgresql_that_restarted_is_not_admitted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ProductionError, match=r"waterfall-postgres-0, replaced as .* restarted: 1"):
        play(PostgresCluster(crashes=1), tmp_path, monkeypatch)


def looks_of(component: str, apart: float = 1.0) -> list[Look]:
    """Return two looks, the pod of a component made anew between them, its image the same."""
    return [
        Look(
            at,
            at + 0.5,
            {uid: (component, frozenset({IMAGE}))},
            routed=frozenset({uid}),
            reached=frozenset({uid}),
            revisions={uid: uid},
        )
        for at, uid in ((0.0, "a"), (apart, "b"))
    ]


def test_the_entry_opens_a_window_for_postgresql_alone() -> None:
    both = frozenset({"postgres", "redis"})
    window = Window("postgres", 0.0, 1.5, 1.5, announced=True)
    assert chartreplacement.windows_of(looks_of("postgres"), both) == [window]
    assert chartreplacement.windows_of(looks_of("postgres"), frozenset({"redis"})) == []
    assert chartreplacement.windows_of(looks_of("redis"), both) == []


def test_postgresql_whose_image_changes_too_keeps_the_whole_tolerance_of_a_new_image() -> None:
    looks = looks_of("postgres")
    looks[1] = replace(looks[1], pods={"b": ("postgres", frozenset({"postgres:19"}))})
    windows = chartreplacement.windows_of(looks, frozenset({"postgres"}))
    assert windows == [Window("postgres", 0.0, 1.5, 1.5, announced=False)]
    held = Tally()
    held.record(f"{ANSWERED} 500, {UNAVAILABLE};database", 0.6, 0.7)
    assert chartreplacement.admit(held, windows, "the upgrade").failed == []


def test_a_replacement_the_looks_left_a_hole_in_admits_nothing() -> None:
    windows = chartreplacement.windows_of(looks_of("postgres", 60.0), frozenset({"postgres"}))
    held = Tally()
    held.record(DATABASE, 30.0, 30.1)
    assert chartreplacement.admit(held, windows, "the upgrade").failed == [DATABASE]


def test_a_look_reads_the_template_of_the_pods_of_postgresql() -> None:
    cluster = PostgresCluster(digests=OF_BRANCH)
    found = chartreplacement.look(cluster.read, ["kubectl"], chartupgrade.DATA_PODS, set())
    assert found is not None
    assert found.revisions == {"uid-postgres-0": "branch"}


def test_the_repository_holds_the_entry_of_postgresql_for_the_0_4_1_alone() -> None:
    (entry,) = upgradeknown.read()
    assert (entry.version, entry.component, entry.issue) == ("0.4.1", "postgres", "#7345")


def test_the_entry_is_stale_once_the_0_4_1_is_published() -> None:
    known = upgradeknown.read()
    assert upgradeknown.judged(known, "v0.4.0") == known
    for n in ("v0.4.1", "v0.5.0"):
        with pytest.raises(KnownError, match=r"remove the restart of postgres until 0\.4\.1"):
            upgradeknown.judged(known, n)


def test_the_restart_an_entry_admits_is_announced_by_the_notes_and_the_guide_of_upgrades() -> None:
    docs = REPOSITORY / "docs"
    guide = (docs / "exploitation" / "mise-a-jour.md").read_text(encoding="utf-8")
    for entry in upgradeknown.read():
        notes = (docs / "releases" / f"{entry.version}.md").read_text(encoding="utf-8")
        for said in (notes, guide):
            assert entry.issue in said
            assert "#4089" in said
        assert f"## La {entry.version} redémarre" in guide
