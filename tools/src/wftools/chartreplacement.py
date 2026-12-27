# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The refusals a passage of the upgrade admits while a database is replaced (US-4860b, #7268).

A database of one instance cannot change its image without an interruption. ``wftools.chartupgrade``
looks at the pods of PostgreSQL and Redis, and at what their Services lead to, all through a
passage: when the image of one changes, the window of its replacement runs from the last look that
saw the Service lead to the old pod, not yet being deleted — from the moment that look began — to
the first that reached the new one by the Service — to the moment that look ended —, on the clock of
the requests held. Nothing is assumed of how long it lasts, and the times of Kubernetes, truncated
to the second, are not read. A request that was in flight during the window and said that component
unavailable is admitted; no other is.

What the API server says of a Service is not what a connection meets, at either end (US-5510). The
endpoint of a pod being deleted may still be ready for a moment, its server already stopping: such
a pod is no longer led to. And the endpoint of the new pod is ready before the proxy of the node has
rewritten its rules: a connection made meanwhile is refused still, as was a request begun 0.13 s
after the first look that read the endpoint ready, a connection by the Service begun 0.10 s before
it having taken 1.07 s (2026-12-25, a node held to 4 processors). So the new pod is reached when a
connection to the Service, made from it, is answered (``REACHED``) — in a cluster of one node, as
that of the trial, whose rules are those the API meets. That connection goes to the Service, not to
a pod: it is asked only once no other pod of the component is listed, the old pod of Redis, still
there while its replacement starts, able to answer it. It is bounded (``REACH_LIMIT``). And when
more than ``HOLE`` passes from the endpoint read ready, no other pod of the component listed, to
the pod reached, the window admits nothing, which the trial says: what kept the Service unanswered
so long may be an outage of another cause. That time runs from the first look that read the
endpoint ready with no other pod of the component listed, nothing being asked of the Service
before it. The wait for that look is bounded on its own: past the grace the old pod is given to
stop and ``HOLE`` (``LINGERED``), the window admits nothing. The trial then says which held it up:
the old pod, listed that long, or the new one, no longer ready once alone. Should it stay listed
to the last look (a pod ``Failed`` or ``Evicted``), there is no window, nothing is admitted, and the
trial says that too.

A version may also announce, by an entry of ``tools/upgrade-known.toml``, that it renders the pod of
PostgreSQL anew, its image unchanged (``wftools.upgradeknown``, US-5510): its replacement is
observed the same way, and the page of the account that says the database unavailable is admitted in
that window alone, and in no other form. The entry of Redis opens no window: it has rules of its
own; while it holds and Redis was made anew, the window of Redis, its image new, is not given to
``admit`` either, the entry alone judging its refusals (``wftools.chartupgrade``, #7284).

A look that fails is not kept, so a window says how far apart its looks were: two of them more than
``HOLE`` apart, from its first to its last, and it admits nothing, which the trial says — what was
not seen could be an outage of another cause. What the thread that looks raises is raised at the end
of a passage that succeeded; the error of a failed passage comes out instead.
"""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from itertools import pairwise
from typing import TYPE_CHECKING

from wftools import chart, chartload, upgradeknown
from wftools.production import ProductionError

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping
    from typing import Any

    from wftools.chartload import Tally

REFUSALS = {"postgres": "database", "redis": "cache"}
"""The component whose new image may refuse requests, and how the front says it unavailable."""
REACHED = {
    "postgres": ("pg_isready", "--timeout=1", f"--host={chart.RELEASE}-postgres"),
    "redis": (
        *("redis-cli", "-t", "1", "--tls", "--cacert", "/tls/ca.crt"),
        *("-h", f"{chart.RELEASE}-redis", "ping"),
    ),
}
"""What a pod of each component runs to be answered through its own Service, within a second: a
packet lost while the rules change is sent again after one, and the next look asks anew."""
REACH_LIMIT = 5
"""The most seconds a connection is waited for, ``kubectl exec`` included, before it is killed: the
second each command gives itself covers neither ``kubectl`` nor a connection made and left mute."""
SERVICE_LABEL = "kubernetes.io/service-name"
"""The label of an EndpointSlice that names its Service."""
PAUSE = 0.2
"""The seconds between two looks."""
SETTLED = 60.0
"""The most seconds the requests are held after a replacement, waiting for enough of them."""
HOLE = 10.0
"""The most seconds from the beginning of a look to the end of the next, within a window. A look is
two ``kubectl get``, and ``PAUSE`` follows it: two looks spanned 0.3 to 0.4 s at most through the
replacements of three passages (2026-12-23, a workstation of 32 processors). Twenty-five times that
leaves a slow runner its room, and the second a connection to a new pod may take besides, and is
still short beside a passage."""
GRACE = 30.0
"""The seconds a pod of PostgreSQL or Redis is given to stop: their templates in the chart set no
``terminationGracePeriodSeconds``, so Kubernetes gives its default."""
LINGERED = GRACE + HOLE
"""The most seconds from the endpoint of the new pod first read ready to it read ready alone, no
other pod of the component listed: the grace of the old one, after which it is killed, and ``HOLE``
for its removal to be seen."""


@dataclass(frozen=True, slots=True)
class Look:
    """What a look at the cluster saw, and between which times of ``time.monotonic``."""

    began: float
    ended: float
    pods: Mapping[str, tuple[str, frozenset[str]]]
    """The component and images of each pod of the data components, by its identifier."""
    routed: frozenset[str]
    """The identifiers of the pods a Service leads to: its ready endpoints, not being deleted."""
    reached: frozenset[str] = frozenset()
    """Those of ``routed`` a connection to the Service was answered by, at this look or before."""
    revisions: Mapping[str, str] = field(default_factory=dict[str, str])
    """The template each pod of PostgreSQL is made from, by its identifier."""


@dataclass(frozen=True, slots=True)
class Window:
    """The replacement of the pod of a component, for a new image or as a version announces it."""

    component: str
    start: float
    end: float
    apart: float = 0.0
    """The longest time two consecutive looks of the window span, from the beginning of the first to
    the end of the second."""
    unserved: float = 0.0
    """From the beginning of the first look that read the endpoint of the new pod ready, no other
    pod of the component listed, to the end of the one that reached it."""
    lingered: float = 0.0
    """From the beginning of the first look that read the endpoint of the new pod ready to that of
    the first, from then on, that listed no other pod of the component, the new one ready or not."""
    alone_after: float = 0.0
    """From the beginning of that same first look to that of the first that read the endpoint ready
    with no other pod of the component listed."""
    announced: bool = False
    """Whether the image is the same, and an entry of the known gaps admits the replacement."""

    def reason(self) -> str:
        """Say why the pod may be replaced."""
        return f"as {upgradeknown.SHOWN} admits" if self.announced else "for a new image"

    def explains(self, failure: str, began: float, ended: float) -> bool:
        """Say whether a request failed because the component was being replaced."""
        said = failure.endswith(
            f"{upgradeknown.DIGEST}WATERFALL_COMPONENT_UNAVAILABLE;{REFUSALS[self.component]}"
        )
        if self.announced and not failure.startswith(chartload.SIGNED_OUT):
            return False
        return said and began <= self.end and ended >= self.start


def others(pods: Mapping[str, tuple[str, frozenset[str]]], uid: str) -> int:
    """Count the pods listed of the component of ``uid``, but that one."""
    return sum(component == pods[uid][0] for component, _ in pods.values()) - 1


def look(
    read: Callable[[list[str]], tuple[int, str]],
    kubectl: list[str],
    selector: str,
    reached: set[str],
) -> Look | None:
    """Look at the Services of the databases, then at the pods of ``selector``; None if unread.

    A pod a Service leads to is connected to by it until it answers once: ``reached`` keeps the
    identifiers of those that did, from one look of a passage to the next.
    """
    services = ",".join(f"{chart.RELEASE}-{component}" for component in REFUSALS)
    began = time.monotonic()
    code, slices = read(
        [*kubectl, "get", "endpointslices", "-l", f"{SERVICE_LABEL} in ({services})", "-o", "json"]
    )
    if code != 0:
        return None
    code, listing = read([*kubectl, "get", "pods", "--selector", selector, "-o", "json"])
    if code != 0:
        return None
    listed: list[dict[str, Any]] = json.loads(listing)["items"]
    sliced: list[dict[str, Any]] = json.loads(slices)["items"]
    endpoints: list[dict[str, Any]] = []
    for item in sliced:
        endpoints += item.get("endpoints") or []
    pods = {
        item["metadata"]["uid"]: (
            item["metadata"].get("labels", {}).get(chartload.COMPONENT, ""),
            frozenset(container["image"] for container in item["spec"]["containers"]),
        )
        for item in listed
    }
    ready = {
        endpoint["targetRef"]["uid"]
        for endpoint in endpoints
        if endpoint.get("conditions", {}).get("ready", True) and "targetRef" in endpoint
    }
    staying = {
        item["metadata"]["uid"]: item["metadata"]["name"]
        for item in listed
        if "deletionTimestamp" not in item["metadata"]
    }
    routed = frozenset(ready & staying.keys())
    for uid in routed - reached:
        if others(pods, uid):
            continue
        component = pods[uid][0]
        bound = ["timeout", "--kill-after=1", str(REACH_LIMIT)]
        asked = [*bound, *kubectl, "exec", staying[uid], "--", *REACHED[component]]
        if read(asked)[0] == 0:
            reached.add(uid)
    ended = time.monotonic()
    revision = upgradeknown.TEMPLATES[upgradeknown.POSTGRES]
    revisions = {
        item["metadata"]["uid"]: item["metadata"].get("labels", {}).get(revision, "")
        for item in listed
        if pods[item["metadata"]["uid"]][0] == upgradeknown.POSTGRES
    }
    return Look(began, ended, pods, routed, routed & reached, revisions)


@contextmanager
def watched(looked: Callable[[], Look | None]) -> Generator[list[Look]]:
    """Look once before the block, then every ``PAUSE`` while it runs, and once after it."""
    looks: list[Look] = []
    done = threading.Event()

    def once() -> None:
        if (seen := looked()) is not None:
            looks.append(seen)

    def watch() -> None:
        while not done.wait(PAUSE):
            once()

    once()
    with ThreadPoolExecutor(max_workers=1) as pool:
        watcher = pool.submit(watch)
        try:
            yield looks
        finally:
            done.set()
        # Reached when the block succeeded alone: what the thread raised, which would otherwise be
        # lost, must not replace the error of the block.
        watcher.result()
        once()


def windows_of(looks: list[Look], announced: frozenset[str] = frozenset()) -> list[Window]:
    """Return the replacements the looks saw from their first to their end, and that are admitted.

    Those for a new image, and that of PostgreSQL rendered anew when ``announced``, the components
    the entries of the known gaps name, holds it. Another pod replaced with its image unchanged
    gives none, nor one no look reached by its Service.
    """
    found: list[Window] = []
    for component in REFUSALS:
        first = [(uid, pod) for look in looks[:1] for uid, pod in look.pods.items()]
        old = {uid: images for uid, (of, images) in first if of == component}
        rendered = {looks[0].revisions.get(uid, "") for uid in old}
        anew = component == upgradeknown.POSTGRES and component in announced
        start = None
        for place, seen in enumerate(looks):
            if seen.routed & old.keys():
                start = place
                continue
            new = {
                uid: images
                for uid, (of, images) in seen.pods.items()
                if of == component and uid in seen.reached
            }
            imaged = any(images not in old.values() for images in new.values())
            changed = any(seen.revisions.get(uid, "") not in rendered for uid in new)
            if start is not None and (imaged or (anew and changed)):
                apart = max(b.ended - a.began for a, b in pairwise(looks[start : place + 1]))
                led = [one for one in looks[start + 1 : place + 1] if one.routed & new.keys()]
                alone = next(
                    one
                    for one in led
                    if any(not others(one.pods, uid) for uid in one.routed & new.keys())
                )
                gone = next(
                    one
                    for one in looks[looks.index(led[0]) : place + 1]
                    if all(uid in new for uid, (of, _) in one.pods.items() if of == component)
                )
                found.append(
                    Window(
                        component,
                        looks[start].began,
                        seen.ended,
                        apart,
                        unserved=seen.ended - alone.began,
                        lingered=gone.began - led[0].began,
                        alone_after=alone.began - led[0].began,
                        announced=not imaged,
                    )
                )
                break
    return found


def say_unclosed(looks: list[Look], announced: frozenset[str], passage: str) -> None:
    """Say which replacement has no window since another pod of its component stayed listed.

    That is, at the last look, a new pod a Service leads to was never connected to by it, another
    pod of its component being listed beside it. Nothing is admitted for it (``windows_of``).
    """
    if not looks:
        return
    first, last = looks[0], looks[-1]
    for uid in last.routed - last.reached:
        component = last.pods[uid][0]
        old = [(one, images) for one, (of, images) in first.pods.items() if of == component]
        anew = component == upgradeknown.POSTGRES and component in announced
        rendered = {first.revisions.get(one, "") for one, _ in old}
        imaged = last.pods[uid][1] not in [images for _, images in old]
        changed = last.revisions.get(uid, "") not in rendered
        if old and (imaged or (anew and changed)) and others(last.pods, uid):
            print(
                f"  {passage} replaced the pod of {component}, but another pod of {component} was "
                "still listed at the last look: the Service was not asked whether it reached the "
                "new one, and no refusal is admitted",
                flush=True,
            )


def hold_after(tally: Tally) -> None:
    """Keep the requests held until ``chartload.LEAST`` more were: the platform serves again.

    Raise when they are not within ``SETTLED``: the load is not there.
    """
    before = tally.sent
    known = len(tally.failed)
    deadline = time.monotonic() + SETTLED
    while tally.sent < before + chartload.LEAST:
        if time.monotonic() >= deadline:
            message = (
                f"only {tally.sent - before} requests were held in the {SETTLED:.0f} s after the "
                f"replacement, {chartload.LEAST} at least"
            )
            since = tally.failed[known:]
            if since:
                message += f"; {len(since)} requests failed since, the first: {since[0]}"
            raise ProductionError(message)
        time.sleep(PAUSE)


def admit(tally: Tally, windows: list[Window], passage: str) -> Tally:
    """Return the tally without the refusals the replacements explain; say how many there were."""
    if not windows:
        return tally
    admitted: set[int] = set()
    for window in windows:
        if window.apart > HOLE:
            print(
                f"  {passage} replaced the pod of {window.component} {window.reason()}, but two "
                f"looks of the replacement are {window.apart:.1f} s apart, {HOLE:.0f} at most: no "
                "refusal is admitted",
                flush=True,
            )
            continue
        if window.lingered > LINGERED:
            print(
                f"  {passage} replaced the pod of {window.component} {window.reason()}, but "
                f"another pod of {window.component} stayed listed {window.lingered:.1f} s after "
                f"the endpoint of the new one was read ready, {LINGERED:.0f} at most: no refusal "
                "is admitted",
                flush=True,
            )
            continue
        if window.alone_after > LINGERED:
            print(
                f"  {passage} replaced the pod of {window.component} {window.reason()}, but "
                "the new one was no longer ready once alone: no other pod of "
                f"{window.component} was listed {window.lingered:.1f} s after its endpoint was "
                "first read ready, and that endpoint was read ready again only "
                f"{window.alone_after:.1f} s after that first time, {LINGERED:.0f} at most: no "
                "refusal is admitted",
                flush=True,
            )
            continue
        if window.unserved > HOLE:
            print(
                f"  {passage} replaced the pod of {window.component} {window.reason()}, but its "
                f"Service reached the new pod {window.unserved:.1f} s after its endpoint was read "
                f"ready, {HOLE:.0f} at most: no refusal is admitted",
                flush=True,
            )
            continue
        digest = f"WATERFALL_COMPONENT_UNAVAILABLE;{REFUSALS[window.component]}"
        refused = {
            place
            for place, (failure, (began, ended)) in enumerate(
                zip(tally.failed, tally.spans, strict=True)
            )
            if window.explains(failure, began, ended)
        }
        admitted |= refused
        late = [
            began - window.end
            for failure, (began, _) in zip(tally.failed, tally.spans, strict=True)
            if failure.endswith(digest) and began > window.end
        ]
        after = f"; {len(late)} begun {min(late):.2f} s after it or later are not" if late else ""
        print(
            f"  {passage} replaced the pod of {window.component} {window.reason()}: {len(refused)} "
            f"of {tally.sent} requests refused with {digest} during the "
            f"{window.end - window.start:.1f} s of the replacement, its looks {window.apart:.1f} s "
            f"apart at most, are admitted{after}",
            flush=True,
        )
    return chartload.Tally(
        sent=tally.sent,
        failed=[failure for place, failure in enumerate(tally.failed) if place not in admitted],
    )
