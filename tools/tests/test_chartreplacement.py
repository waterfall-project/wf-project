# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The refusals a passage of the upgrade admits while a database is replaced (US-4860b)."""

import json
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest

from wftools import chartload, chartreplacement, upgradeknown
from wftools.chartload import LED_TO_SIGN_IN, Tally
from wftools.chartreplacement import Look, Window
from wftools.charttrial import Tools, Trial
from wftools.chartupgrade import ADMIN, Upgrade
from wftools.chartversion import Version
from wftools.production import Browser, Platform, ProductionError
from wftools.upgradeknown import Known

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from pathlib import Path

pytestmark = pytest.mark.story("US-4860")

DOWN = "the account does not name the first administrator, digest WATERFALL_COMPONENT_UNAVAILABLE;"
OLD = frozenset({"postgres:18@sha256:old"})
NEW = frozenset({"postgres:18@sha256:new"})


def seen(
    at: float, images: dict[str, frozenset[str]], routed: str = "", *, unreached: bool = False
) -> Look:
    pods = {uid: ("postgres", image) for uid, image in images.items()}
    led = frozenset(routed.split())
    return Look(at, at + 0.5, pods, led, frozenset() if unreached else led)


REPLACED = [
    seen(0.0, {"a": OLD}, "a"),
    seen(10.0, {"a": OLD}, "a"),
    seen(11.0, {"a": OLD}),
    seen(12.0, {"b": NEW}),
    seen(14.0, {"b": NEW}, "b"),
    seen(15.0, {"b": NEW}, "b"),
]


def test_the_window_runs_from_the_last_look_led_to_the_old_pod_to_the_first_to_the_new() -> None:
    assert chartreplacement.windows_of(REPLACED) == [Window("postgres", 10.0, 14.5, 2.5, 0.5)]


@pytest.mark.story("US-5510")
def test_the_window_ends_when_the_service_reaches_the_new_pod_not_when_its_endpoint_is_ready() -> (
    None
):
    # The refusal of 2026-12-25: begun 0.13 s after the look that read the endpoint ready, the node
    # not yet serving it. One begun once the pod was reached is a refusal of its own.
    looks = [
        seen(0.0, {"a": OLD}, "a"),
        seen(1.0, {"b": NEW}),
        seen(2.0, {"b": NEW}, "b", unreached=True),
        seen(3.0, {"b": NEW}, "b"),
        seen(4.0, {"b": NEW}, "b"),
    ]
    windows = chartreplacement.windows_of(looks)
    assert windows == [Window("postgres", 0.0, 3.5, 1.5, 1.5)]
    held = tally((f"{DOWN}database", 2.63, 3.75), (f"{DOWN}database", 3.51, 3.6))
    kept = chartreplacement.admit(held, windows, "the rollback")
    assert kept.failed == [f"{DOWN}database"]
    assert chartreplacement.windows_of(looks[:3]) == []


@pytest.mark.story("US-5510")
def test_the_refusals_begun_after_the_window_are_said_with_their_delay(
    capsys: pytest.CaptureFixture[str],
) -> None:
    held = tally((f"{DOWN}database", 14.63, 15.7), (f"{DOWN}cache", 14.6, 14.7))
    chartreplacement.admit(held, [Window("postgres", 10.0, 14.5)], "the upgrade")
    assert "admitted; 1 begun 0.13 s after it or later are not" in capsys.readouterr().out


def test_looks_a_minute_apart_in_a_replacement_admit_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    looks = [seen(0.0, {"a": OLD}, "a"), seen(60.0, {"b": NEW}, "b")]
    windows = chartreplacement.windows_of(looks)
    held = tally((f"{DOWN}database", 30.0, 30.1))
    kept = chartreplacement.admit(held, windows, "the upgrade")
    assert kept.failed == held.failed
    said = capsys.readouterr().out
    assert "two looks of the replacement are 60.5 s apart, 10 at most: no refusal" in said


def test_a_hole_outside_the_replacement_does_not_count() -> None:
    looks = [seen(0.0, {"a": OLD}, "a"), *[seen(at, {"a": OLD}, "a") for at in (60.0, 61.0)]]
    looks += [seen(62.0, {"b": NEW}, "b"), seen(200.0, {"b": NEW}, "b")]
    assert chartreplacement.windows_of(looks) == [Window("postgres", 61.0, 62.5, 1.5, 0.5)]


def test_a_replaced_redis_admits_the_refusals_of_the_cache_alone() -> None:
    looks = [
        Look(at, at + 0.5, {uid: ("redis", images)}, frozenset({uid}), frozenset({uid}))
        for at, uid, images in ((0.0, "a", OLD), (1.0, "b", NEW))
    ]
    windows = chartreplacement.windows_of(looks)
    assert [window.component for window in windows] == ["redis"]
    held = tally((f"{DOWN}cache", 0.5, 0.6), (f"{DOWN}database", 0.5, 0.6))
    kept = chartreplacement.admit(held, windows, "the upgrade")
    assert kept.failed == [f"{DOWN}database"]


@pytest.mark.parametrize(
    "looks",
    [
        [seen(0.0, {"a": OLD}, "a"), seen(1.0, {"b": OLD}, "b")],
        [seen(0.0, {"a": OLD}, "a"), seen(1.0, {"b": NEW})],
        [seen(0.0, {"a": OLD}), seen(1.0, {"b": NEW}, "b")],
        [],
    ],
    ids=["the same image", "never led to the new pod", "never led to the old one", "no look"],
)
def test_a_replacement_not_seen_whole_or_without_a_new_image_gives_no_window(
    looks: list[Look],
) -> None:
    assert chartreplacement.windows_of(looks) == []


def tally(*failures: tuple[str, float, float]) -> Tally:
    held = Tally()
    for failure, began, ended in failures:
        held.record(failure, began, ended)
    return held


def test_the_refusals_of_the_database_in_flight_during_the_window_are_admitted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    held = tally(
        (f"{DOWN}database", 9.0, 10.1),
        (f"{DOWN}database", 12.0, 12.1),
        (f"{DOWN}database", 14.4, 16.0),
    )
    kept = chartreplacement.admit(held, [Window("postgres", 10.0, 14.5)], "the upgrade")
    assert kept.failed == []
    assert kept.sent == 3
    said = capsys.readouterr().out
    assert "the upgrade replaced the pod of postgres for a new image: 3 of 3 requests" in said
    assert "WATERFALL_COMPONENT_UNAVAILABLE;database during the 4.5 s" in said


@pytest.mark.parametrize(
    ("failure", "began", "ended"),
    [
        ("the account answered 500", 12.0, 12.1),
        (f"{DOWN}cache", 12.0, 12.1),
        ("the account does not name the first administrator: /login, 'Sign in'", 12.0, 12.1),
        (f"{DOWN}database", 14.6, 14.7),
        (f"{DOWN}database", 9.0, 9.9),
    ],
    ids=["a 500", "another component", "a session lost", "begun after", "ended before"],
)
def test_another_failure_or_a_refusal_outside_the_window_is_kept(
    failure: str, began: float, ended: float
) -> None:
    kept = chartreplacement.admit(
        tally((failure, began, ended)), [Window("postgres", 10.0, 14.5)], "the upgrade"
    )
    assert kept.failed == [failure]


def test_without_a_replacement_for_a_new_image_every_failure_is_kept() -> None:
    held = tally((f"{DOWN}database", 12.0, 12.1))
    assert chartreplacement.admit(held, [], "the upgrade") is held


def test_a_request_held_is_timed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chartload, "PAUSE", 0.001)
    held, stop = Tally(), threading.Event()

    def attempt() -> str:
        stop.set()
        return "failed"

    before = time.monotonic()
    chartload.hold_requests(attempt, stop, held)
    ((began, ended),) = held.spans
    assert before <= began <= ended <= time.monotonic()


def test_a_look_reads_the_ready_endpoints_and_the_pods() -> None:
    slices = {
        "items": [
            {
                "endpoints": [
                    {"conditions": {"ready": True}, "targetRef": {"uid": "a"}},
                    {"conditions": {"ready": False}, "targetRef": {"uid": "b"}},
                ]
            },
            {"endpoints": None},
        ]
    }
    pod = {
        "metadata": {
            "uid": "a",
            "name": "waterfall-postgres-0",
            "labels": {chartload.COMPONENT: "postgres"},
        },
        "spec": {"containers": [{"image": "postgres:new"}]},
    }
    asked: list[list[str]] = []

    def read(command: list[str]) -> tuple[int, str]:
        asked.append(command)
        if "exec" in command:
            return 0, ""
        return 0, json.dumps(slices if "endpointslices" in command else {"items": [pod]})

    found = chartreplacement.look(read, ["kubectl"], "component", set())
    assert found is not None
    assert found.routed == {"a"}
    assert found.pods == {"a": ("postgres", frozenset({"postgres:new"}))}
    assert "kubernetes.io/service-name in (waterfall-postgres,waterfall-redis)" in asked[0]
    assert chartreplacement.look(lambda _: (1, "refused"), ["kubectl"], "component", set()) is None


@dataclass
class Led:
    """A cluster whose Service has one ready endpoint, that of a pod of a component."""

    component: str
    deleting: bool = False
    answers: bool = True
    """Whether a connection to the Service is answered."""
    connections: list[list[str]] = field(default_factory=list[list[str]])

    def read(self, command: list[str]) -> tuple[int, str]:
        if "exec" in command:
            self.connections.append(command)
            return (0, "") if self.answers else (2, "no response")
        if "endpointslices" in command:
            return 0, json.dumps({"items": [{"endpoints": [{"targetRef": {"uid": "a"}}]}]})
        metadata: dict[str, Any] = {
            "uid": "a",
            "name": "the-pod",
            "labels": {chartload.COMPONENT: self.component},
        }
        if self.deleting:
            metadata["deletionTimestamp"] = "2026-12-25T12:32:10Z"
        pod = {"metadata": metadata, "spec": {"containers": [{"image": "the:image"}]}}
        return 0, json.dumps({"items": [pod]})

    def look(self, reached: set[str]) -> Look:
        found = chartreplacement.look(self.read, ["kubectl"], "component", reached)
        assert found is not None
        return found


@pytest.mark.story("US-5510")
@pytest.mark.parametrize(
    ("component", "asked"),
    [
        ("postgres", "pg_isready --timeout=1 --host=waterfall-postgres"),
        ("redis", "redis-cli -t 1 --tls --cacert /tls/ca.crt -h waterfall-redis ping"),
    ],
)
def test_a_ready_endpoint_is_reached_once_its_service_answers_and_is_asked_no_more(
    component: str, asked: str
) -> None:
    cluster, reached = Led(component, answers=False), set[str]()
    refused = cluster.look(reached)
    assert (refused.routed, refused.reached) == ({"a"}, frozenset())
    cluster.answers = True
    assert cluster.look(reached).reached == {"a"}
    assert cluster.look(reached).reached == {"a"}
    bound = ["timeout", "--kill-after=1", "5"]
    connection = [*bound, "kubectl", "exec", "the-pod", "--", *asked.split()]
    assert cluster.connections == [connection] * 2


@pytest.mark.story("US-5510")
def test_the_new_pod_is_not_asked_while_the_old_one_is_still_listed() -> None:
    # Redis overlaps: the old pod, deleted but listed, may answer the connection to the Service.
    asked: list[list[str]] = []
    listed = [a_redis("old", deleting=True), a_redis("new")]

    def read(command: list[str]) -> tuple[int, str]:
        if "exec" in command:
            asked.append(command)
            return 0, ""
        if "endpointslices" in command:
            return 0, json.dumps({"items": [{"endpoints": [{"targetRef": {"uid": "new"}}]}]})
        return 0, json.dumps({"items": listed})

    reached = set[str]()
    found = chartreplacement.look(read, ["kubectl"], "component", reached)
    assert found is not None
    assert (found.routed, found.reached, asked) == ({"new"}, frozenset(), [])
    del listed[0]
    found = chartreplacement.look(read, ["kubectl"], "component", reached)
    assert found is not None
    assert found.reached == {"new"}
    assert len(asked) == 1


def a_redis(uid: str, *, deleting: bool = False) -> dict[str, Any]:
    metadata = {"uid": uid, "name": uid, "labels": {chartload.COMPONENT: "redis"}}
    if deleting:
        metadata["deletionTimestamp"] = "2026-12-25T12:32:10Z"
    return {"metadata": metadata, "spec": {"containers": [{"image": "redis:8"}]}}


@pytest.mark.story("US-5510")
def test_the_end_of_a_look_comes_after_the_connection_it_made(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [100.0]
    monkeypatch.setattr(chartreplacement, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    cluster = Led("postgres")

    def read(command: list[str]) -> tuple[int, str]:
        if "exec" in command:
            clock[0] += 3.0
        return cluster.read(command)

    found = chartreplacement.look(read, ["kubectl"], "component", set())
    assert found is not None
    assert (found.began, found.ended) == (100.0, 103.0)


@pytest.mark.story("US-5510")
@pytest.mark.parametrize(("reached_at", "admitted"), [(10.0, True), (11.0, False)])
def test_a_new_pod_reached_long_after_its_endpoint_was_ready_admits_nothing(
    capsys: pytest.CaptureFixture[str], reached_at: float, admitted: bool
) -> None:
    # Looks close together all along: the delay alone is judged, from 1.0, the endpoint read ready.
    looks = [seen(0.0, {"a": OLD}, "a")]
    looks += [seen(float(at), {"b": NEW}, "b", unreached=True) for at in range(1, int(reached_at))]
    looks.append(seen(reached_at, {"b": NEW}, "b"))
    windows = chartreplacement.windows_of(looks)
    assert [window.unserved for window in windows] == [reached_at - 0.5]
    held = tally((f"{DOWN}database", 0.6, 0.7))
    kept = chartreplacement.admit(held, windows, "the upgrade")
    assert kept.failed == ([] if admitted else held.failed)
    refused = "reached the new pod 10.5 s after its endpoint was read ready, 10 at most: no refusal"
    assert (refused in capsys.readouterr().out) is not admitted


def a_redis_seen(at: float, images: dict[str, frozenset[str]], routed: str, reached: str) -> Look:
    pods = {uid: ("redis", image) for uid, image in images.items()}
    return Look(at, at + 0.5, pods, frozenset(routed.split()), frozenset(reached.split()))


@pytest.mark.story("US-5510")
def test_the_time_the_old_pod_stays_listed_is_not_counted_as_unserved(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The new endpoint is ready at 1.0, the old Redis listed until 16.0, more than HOLE later:
    # nothing was asked of the Service meanwhile.
    looks = [a_redis_seen(0.0, {"a": OLD}, "a", "a")]
    looks += [a_redis_seen(float(at), {"a": OLD, "b": NEW}, "b", "") for at in range(1, 16)]
    looks += [a_redis_seen(16.0, {"b": NEW}, "b", ""), a_redis_seen(17.0, {"b": NEW}, "b", "b")]
    windows = chartreplacement.windows_of(looks)
    assert windows == [Window("redis", 0.0, 17.5, 1.5, 1.5, lingered=15.0, alone_after=15.0)]
    held = tally((f"{DOWN}cache", 16.1, 16.2), (f"{DOWN}cache", 17.6, 17.7))
    kept = chartreplacement.admit(held, windows, "the upgrade")
    assert kept.failed == [f"{DOWN}cache"]
    chartreplacement.say_unclosed(looks, frozenset(), "the upgrade")
    assert "still listed" not in capsys.readouterr().out


@pytest.mark.story("US-5510")
def test_an_old_pod_listed_past_its_grace_admits_nothing_and_is_named(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The same looks, the old Redis listed until 301.0: 30 s of grace and HOLE are long past.
    looks = [a_redis_seen(0.0, {"a": OLD}, "a", "a")]
    looks += [a_redis_seen(float(at), {"a": OLD, "b": NEW}, "b", "") for at in range(1, 300)]
    looks += [a_redis_seen(300.0, {"b": NEW}, "b", ""), a_redis_seen(301.0, {"b": NEW}, "b", "b")]
    windows = chartreplacement.windows_of(looks)
    held = tally(*[(f"{DOWN}cache", float(at), at + 0.1) for at in range(1, 251)])
    kept = chartreplacement.admit(held, windows, "the upgrade")
    assert kept.failed == held.failed
    said = capsys.readouterr().out
    assert (
        "another pod of redis stayed listed 299.0 s after the endpoint of the new one was read "
        "ready, 40 at most: no refusal is admitted"
    ) in said
    assert "its Service reached" not in said


@pytest.mark.story("US-5590")
@pytest.mark.parametrize(
    ("gone", "said_of_it"),
    [
        (3, "the new one was no longer ready once alone: no other pod of redis was listed 2.0 s "),
        (45, "another pod of redis stayed listed 44.0 s after the endpoint of the new one"),
    ],
    ids=["the old one gone at once", "the old one listed past its grace"],
)
def test_a_refusal_names_the_old_pod_only_for_the_time_it_stayed_listed(
    capsys: pytest.CaptureFixture[str], gone: int, said_of_it: str
) -> None:
    # #7405: the new endpoint is ready at 1.0, the old pod gone at ``gone``, the new one not ready
    # from there to 60.0. Refused either way, past 40 s from 1.0 to the new pod ready and alone.
    looks = [a_redis_seen(0.0, {"a": OLD}, "a", "a")]
    looks += [a_redis_seen(1.0, {"a": OLD, "b": NEW}, "b", "")]
    looks += [a_redis_seen(float(at), {"a": OLD, "b": NEW}, "", "") for at in range(2, gone)]
    looks += [a_redis_seen(float(at), {"b": NEW}, "", "") for at in range(gone, 60)]
    looks.append(a_redis_seen(60.0, {"b": NEW}, "b", "b"))
    windows = chartreplacement.windows_of(looks)
    assert windows == [Window("redis", 0.0, 60.5, 1.5, 0.5, lingered=gone - 1.0, alone_after=59.0)]
    held = tally((f"{DOWN}cache", 30.0, 30.1))
    kept = chartreplacement.admit(held, windows, "the upgrade")
    assert kept.failed == held.failed
    said = capsys.readouterr().out
    assert said_of_it in said
    assert "40 at most: no refusal is admitted" in said
    assert ("stayed listed" in said) is (gone > 40)


@pytest.mark.story("US-5510")
def test_a_pod_that_stays_listed_to_the_end_gives_no_window_and_is_said(
    capsys: pytest.CaptureFixture[str],
) -> None:
    looks = [a_redis_seen(0.0, {"a": OLD}, "a", "a")]
    looks += [a_redis_seen(float(at), {"a": OLD, "b": NEW}, "b", "") for at in (1, 2, 30)]
    assert chartreplacement.windows_of(looks) == []
    chartreplacement.say_unclosed(looks, frozenset(), "the upgrade")
    said = capsys.readouterr().out
    assert "another pod of redis was still listed at the last look" in said
    assert "no refusal is admitted" in said


@pytest.mark.story("US-5510")
@pytest.mark.parametrize(
    "looks",
    [
        [],
        [a_redis_seen(0.0, {"a": OLD}, "a", "a"), a_redis_seen(1.0, {"b": NEW}, "b", "")],
        [
            a_redis_seen(0.0, {"a": OLD}, "a", "a"),
            a_redis_seen(1.0, {"a": OLD, "b": OLD}, "b", ""),
        ],
    ],
    ids=["no look", "no other pod listed", "the same image"],
)
def test_nothing_is_said_of_a_listed_pod_when_it_is_not_what_closed_no_window(
    capsys: pytest.CaptureFixture[str], looks: list[Look]
) -> None:
    chartreplacement.say_unclosed(looks, frozenset(), "the upgrade")
    assert capsys.readouterr().out == ""


@pytest.mark.story("US-5510")
def test_a_pod_being_deleted_is_no_longer_led_to_though_its_endpoint_is_ready() -> None:
    # Seen on 2026-12-25: the endpoint ready still, the pod deleted, its server refusing 0.06 s on.
    cluster = Led("postgres", deleting=True)
    found = cluster.look({"a"})
    assert (found.routed, found.reached) == (frozenset(), frozenset())
    assert cluster.connections == []


def test_the_looks_are_taken_before_during_and_after_the_block(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(chartreplacement, "PAUSE", 0.001)
    count = iter(range(10**6))

    def looked() -> Look:
        return seen(float(next(count)), {})

    with chartreplacement.watched(looked) as looks:
        assert len(looks) >= 1
        while len(looks) < 3:
            threading.Event().wait(0.001)
    assert [look.began for look in looks] == [float(place) for place in range(len(looks))]


def test_the_requests_are_held_until_enough_were_after_the_replacement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(chartreplacement, "PAUSE", 0.001)
    held = Tally(sent=7)

    def send() -> None:
        while held.sent < 7 + chartload.LEAST:
            held.record(None)

    threading.Timer(0.01, send).start()
    chartreplacement.hold_after(held)
    assert held.sent == 7 + chartload.LEAST


def test_a_load_that_does_not_go_on_after_the_replacement_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(chartreplacement, "PAUSE", 0.001)
    monkeypatch.setattr(chartreplacement, "SETTLED", 0.01)
    with pytest.raises(ProductionError, match="only 0 requests were held in the 0 s after"):
        chartreplacement.hold_after(Tally(sent=chartload.LEAST))


def test_a_load_that_stops_after_failures_says_the_first_of_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held = tally((f"{DOWN}database", 0.0, 0.1))
    clock = iter([0.0, 0.0, 2.0])
    monkeypatch.setattr(chartreplacement, "SETTLED", 1.0)

    def sleep(_: float) -> None:
        held.record("the account answered 500")

    monkeypatch.setattr(
        chartreplacement, "time", SimpleNamespace(monotonic=lambda: next(clock), sleep=sleep)
    )
    said = r"; 1 requests failed since, the first: the account answered 500$"
    with pytest.raises(ProductionError, match=said):
        chartreplacement.hold_after(held)


def raising_in_the_thread() -> tuple[Callable[[], Look], threading.Event, list[threading.Thread]]:
    """Return a look that raises the second time alone, in the thread, its event and the thread."""
    raised = threading.Event()
    threads: list[threading.Thread] = []
    count = iter(range(10**6))

    def looked() -> Look:
        if next(count) == 1:
            threads.append(threading.current_thread())
            raised.set()
            message = "unread"
            raise KeyError(message)
        return seen(0.0, {})

    return looked, raised, threads


def test_the_looks_that_raise_are_not_lost(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chartreplacement, "PAUSE", 0.001)
    looked, raised, _ = raising_in_the_thread()
    with pytest.raises(KeyError, match="unread"), chartreplacement.watched(looked):
        assert raised.wait(5)


def test_the_error_of_a_failed_passage_is_not_replaced_by_that_of_a_look(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(chartreplacement, "PAUSE", 0.001)
    looked, raised, threads = raising_in_the_thread()

    def passage() -> None:
        assert raised.wait(5)
        message = "helm failed"
        raise ProductionError(message)

    with pytest.raises(ProductionError, match="helm failed"), chartreplacement.watched(looked):
        passage()
    assert not threads[0].is_alive()


@dataclass
class Replaced:
    """A cluster whose pod of PostgreSQL is replaced by the passage, looked at from outside."""

    image: str
    uid: str = "a"
    refused: str = "database"
    """The component the refusal of the passage says unavailable."""
    known: tuple[Known, ...] = ()
    """The gaps a version announces, given to the trial."""

    def read(self, command: list[str]) -> tuple[int, str]:
        if "endpointslices" in command:
            endpoint = {"targetRef": {"uid": self.uid}}
            return 0, json.dumps({"items": [{"endpoints": [endpoint]}]})
        if "exec" in command:
            return 0, ""
        labels = {chartload.COMPONENT: "postgres"}
        pod: dict[str, Any] = {
            "metadata": {"uid": self.uid, "name": "waterfall-postgres-0", "labels": labels},
            "spec": {"containers": [{"image": "postgres:new" if self.uid == "b" else self.image}]},
        }
        return 0, json.dumps({"items": [pod]})


@dataclass(frozen=True)
class Requests:
    """What the requests held say, in order, through a passage and after its replacement."""

    passed: int = chartload.LEAST
    """Those that succeed first, during the passage."""
    before: tuple[str, ...] = ()
    """The failures of the passage that come before the refusals."""
    refused: int = 1
    """The refusals of the component, during the replacement."""
    after: str | tuple[str | None, ...] | None = None
    """While the trial waits after the replacement: the failure of each of ``chartload.LEAST``
    requests when a text; when several, those of the first ones, in order, the others succeeding,
    ``chartload.LEAST`` in all at least."""


def under_load(
    cluster: Replaced,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    requests: Requests | None = None,
) -> None:
    """Run a passage that replaces the pod, some requests refused meanwhile."""
    sent = requests or Requests()
    held = Tally()

    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield held

    def no_sender(_trial: Trial) -> None:
        return None

    def passage() -> None:
        now = time.monotonic()
        for _ in range(sent.passed):
            held.record(None)
        for failure in (*sent.before, *[f"{DOWN}{cluster.refused}"] * sent.refused):
            held.record(failure, now, now)
        cluster.uid = "b"

    def wait(_seconds: float) -> None:
        after = sent.after
        several = after if isinstance(after, tuple) else (after,) * chartload.LEAST
        for failure in (*several, *[None] * (chartload.LEAST - len(several))):
            now = time.monotonic()
            held.record(failure, now, now)

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(Trial, "sender", no_sender)
    # Requests are sent while ``hold_after`` waits, and only then.
    monkeypatch.setattr(
        chartreplacement, "time", SimpleNamespace(monotonic=time.monotonic, sleep=wait)
    )
    tools = Tools(["kind"], ["kubectl"], ["helm"])
    trial = Trial(tools, lambda _: 0, cluster.read, folder, Platform("localhost", 1, 0))
    version = Version("the base", "base", "base")
    upgrade = Upgrade(trial, version, folder, {"front": "sha256:n"}, {}, cluster.known)
    upgrade.under_load(Browser(trial.sender()), passage, "the upgrade")


@dataclass
class Lingering(Replaced):
    """The same, its old pod, being deleted, still listed beside the new one at every look."""

    def read(self, command: list[str]) -> tuple[int, str]:
        code, output = super().read(command)
        if self.uid == "a" or "endpointslices" in command or "exec" in command:
            return code, output
        old: dict[str, Any] = {
            "metadata": {
                "uid": "a",
                "name": "waterfall-postgres-old",
                "labels": {chartload.COMPONENT: "postgres"},
                "deletionTimestamp": "2026-12-25T00:00:00Z",
            },
            "spec": {"containers": [{"image": self.image}]},
        }
        return code, json.dumps({"items": [old, *json.loads(output)["items"]]})


@pytest.mark.story("US-5510")
def test_a_passage_says_the_replacement_an_old_pod_still_listed_left_unclosed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(ProductionError, match="1 of 51 requests failed"):
        under_load(Lingering("postgres:old"), tmp_path, monkeypatch)
    said = capsys.readouterr().out
    assert "the upgrade replaced the pod of postgres, but another pod of postgres was" in said


def test_a_passage_that_changes_the_image_of_the_database_admits_its_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    under_load(Replaced("postgres:old"), tmp_path, monkeypatch)
    said = capsys.readouterr().out
    assert "1 of 101 requests refused" in said
    assert "101 requests were held through the upgrade, none failed but the 1 admitted" in said


def test_a_refusal_of_a_request_held_after_the_replacement_fails_the_trial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ProductionError, match="50 of 101 requests failed"):
        under_load(
            Replaced("postgres:old"), tmp_path, monkeypatch, Requests(after=f"{DOWN}database")
        )


def test_the_requests_held_after_the_replacement_are_not_those_of_the_passage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ProductionError, match="only 1 requests were held through the passage"):
        under_load(Replaced("postgres:old"), tmp_path, monkeypatch, Requests(passed=0))


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_passage_that_keeps_the_image_of_the_database_admits_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ProductionError, match="1 of 51 requests failed"):
        under_load(Replaced("postgres:new"), tmp_path, monkeypatch)


@dataclass
class ReplacedRedis(Replaced):
    """The same, of Redis, its pod rendered anew as well: what an entry of the known gaps names."""

    def read(self, command: list[str]) -> tuple[int, str]:
        code, output = super().read(command)
        if "endpointslices" in command or "exec" in command:
            return code, output
        labels = {chartload.COMPONENT: "redis", upgradeknown.TEMPLATES["redis"]: self.uid}
        item = json.loads(output)["items"][0]
        item["metadata"] |= {"name": f"redis-{self.uid}", "labels": labels}
        item["status"] = {"phase": "Running"}
        return code, json.dumps({"items": [item]})


LOST = f"{LED_TO_SIGN_IN}: 307 /login"
CACHE = f"{DOWN}cache"
ENTRY = Known("0.4.0", "redis", "#1", "the command of Redis changes")


@pytest.fixture
def signed(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """Stand in for the signing in again, and hold whom it signed in."""
    again: list[object] = []

    def signed_in(*asked: object) -> None:
        again.append(asked[-1])

    monkeypatch.setattr(upgradeknown, "sign_in_again", signed_in)
    return again


@pytest.mark.story("US-4860")
@pytest.mark.story("US-5110")
def test_the_entry_of_redis_alone_judges_the_refusals_of_its_window(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    signed: list[object],
) -> None:
    cluster = ReplacedRedis("redis:old", refused="cache", known=(ENTRY,))
    under_load(cluster, tmp_path, monkeypatch, Requests(after=(LOST, LOST)))
    said = capsys.readouterr().out
    assert (
        "the upgrade replaced the pod of redis for a new image: its window admits no refusal, "
        "tools/upgrade-known.toml judges them all"
    ) in said
    assert "requests refused with" not in said
    assert "and 1 of 1 that said the cache unavailable" in said
    assert signed == [ADMIN]


@pytest.mark.story("US-5590")
@pytest.mark.parametrize(
    ("requests", "admitted"),
    [
        (Requests(refused=1500, after=(CACHE,) * 900 + (LOST,) * 1000), False),
        (Requests(refused=2400, after=(LOST,) * 1000), False),
        (Requests(), False),
        (Requests(before=(LOST,) * 3), False),
        (Requests(refused=100, after=(CACHE,) * 900 + (LOST,) * 1000), False),
        (Requests(refused=99, after=(CACHE,) * 900 + (LOST,) * 1000), True),
    ],
    ids=[
        "the example of #7284",
        "all in the window",
        "no session lost",
        "after the last session lost",
        "as many as the sessions lost",
        "one under the sessions lost",
    ],
)
def test_the_window_and_the_entry_admit_no_more_than_the_entry_alone(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    signed: list[object],
    requests: Requests,
    *,
    admitted: bool,
) -> None:
    cluster = ReplacedRedis("redis:old", refused="cache", known=(ENTRY,))
    if admitted:
        under_load(cluster, tmp_path, monkeypatch, requests)
    else:
        with pytest.raises(ProductionError, match=r"requests failed.*;cache"):
            under_load(cluster, tmp_path, monkeypatch, requests)
    assert signed == ([ADMIN] if admitted else [])


@pytest.mark.story("US-4860")
@pytest.mark.story("US-5110")
def test_a_refusal_of_the_cache_after_the_window_and_the_last_session_lost_fails_the_trial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, signed: list[object]
) -> None:
    cluster = ReplacedRedis("redis:old", refused="cache", known=(ENTRY,))
    with pytest.raises(ProductionError, match=r"1 of 101 requests failed.*;cache"):
        under_load(cluster, tmp_path, monkeypatch, Requests(after=(LOST, LOST, CACHE)))
    assert signed == []


@pytest.mark.story("US-4860")
def test_without_an_entry_of_redis_its_window_admits_its_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    under_load(ReplacedRedis("redis:old", refused="cache"), tmp_path, monkeypatch)
    said = capsys.readouterr().out
    assert "1 of 101 requests refused with WATERFALL_COMPONENT_UNAVAILABLE;cache" in said
    assert "101 requests were held through the upgrade, none failed but the 1 admitted" in said


@dataclass
class ReplacedBoth(Replaced):
    """PostgreSQL for a new image, and Redis made anew: a pod of each."""

    def read(self, command: list[str]) -> tuple[int, str]:
        code, output = super().read(command)
        if "exec" in command:
            return code, output
        if "endpointslices" in command:
            refs = [{"targetRef": {"uid": uid}} for uid in (self.uid, f"redis-{self.uid}")]
            return code, json.dumps({"items": [{"endpoints": refs}]})
        labels = {chartload.COMPONENT: "redis", upgradeknown.TEMPLATES["redis"]: self.uid}
        redis: dict[str, Any] = {
            "metadata": {"uid": f"redis-{self.uid}", "name": "redis", "labels": labels},
            "spec": {"containers": [{"image": f"redis:{self.uid}"}]},
            "status": {"phase": "Running"},
        }
        return code, json.dumps({"items": [*json.loads(output)["items"], redis]})


@pytest.mark.story("US-4860")
@pytest.mark.story("US-5590")
def test_the_refusals_of_the_database_its_window_admits_do_not_count_against_the_sessions_lost(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    signed: list[object],
) -> None:
    cluster = ReplacedBoth("postgres:old", known=(ENTRY,))
    under_load(cluster, tmp_path, monkeypatch, Requests(before=(CACHE,), after=(LOST, LOST)))
    said = capsys.readouterr().out
    assert "1 of 102 requests refused with WATERFALL_COMPONENT_UNAVAILABLE;database" in said
    assert "redis for a new image: its window admits no refusal" in said
    assert signed == [ADMIN]
