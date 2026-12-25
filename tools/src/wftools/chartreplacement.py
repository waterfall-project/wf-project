# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The refusals a passage of the upgrade admits while a database is replaced (US-4860b, #7268).

A database of one instance cannot change its image without an interruption. ``wftools.chartupgrade``
looks at the pods of PostgreSQL and Redis, and at what their Services lead to, all through a
passage: when the image of one changes, the window of its replacement runs from the last look that
saw the Service lead to the old pod — from the moment that look began — to the first that saw it
lead to the new one — to the moment that look ended —, on the clock of the requests held. Nothing
is assumed of how long it lasts, and the times of Kubernetes, truncated to the second, are not
read. A request that was in flight during the window and said that component unavailable is
admitted; no other is.

A version may also announce, by an entry of ``tools/upgrade-known.toml``, that it renders the pod of
PostgreSQL anew, its image unchanged (``wftools.upgradeknown``, US-5510): its replacement is
observed the same way, and the page of the account that says the database unavailable is admitted in
that window alone, and in no other form. The entry of Redis opens no window: it has rules of its
own.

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
leaves a slow runner its room, and is still short beside a passage."""


@dataclass(frozen=True, slots=True)
class Look:
    """What a look at the cluster saw, and between which times of ``time.monotonic``."""

    began: float
    ended: float
    pods: Mapping[str, tuple[str, frozenset[str]]]
    """The component and images of each pod of the data components, by its identifier."""
    routed: frozenset[str]
    """The identifiers of the pods a Service leads to: its ready endpoints."""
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


def look(
    read: Callable[[list[str]], tuple[int, str]], kubectl: list[str], selector: str
) -> Look | None:
    """Look at the Services of the databases, then at the pods of ``selector``; None if unread."""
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
    ended = time.monotonic()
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
    routed = frozenset(
        endpoint["targetRef"]["uid"]
        for endpoint in endpoints
        if endpoint.get("conditions", {}).get("ready", True) and "targetRef" in endpoint
    )
    revision = upgradeknown.TEMPLATES[upgradeknown.POSTGRES]
    revisions = {
        item["metadata"]["uid"]: item["metadata"].get("labels", {}).get(revision, "")
        for item in listed
        if pods[item["metadata"]["uid"]][0] == upgradeknown.POSTGRES
    }
    return Look(began, ended, pods, routed, revisions)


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
    gives none, nor one whose replacement no look saw led to.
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
                if of == component and uid in seen.routed
            }
            imaged = any(images not in old.values() for images in new.values())
            changed = any(seen.revisions.get(uid, "") not in rendered for uid in new)
            if start is not None and (imaged or (anew and changed)):
                apart = max(b.ended - a.began for a, b in pairwise(looks[start : place + 1]))
                found.append(
                    Window(component, looks[start].began, seen.ended, apart, announced=not imaged)
                )
                break
    return found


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
        digest = f"WATERFALL_COMPONENT_UNAVAILABLE;{REFUSALS[window.component]}"
        refused = {
            place
            for place, (failure, (began, ended)) in enumerate(
                zip(tally.failed, tally.spans, strict=True)
            )
            if window.explains(failure, began, ended)
        }
        admitted |= refused
        print(
            f"  {passage} replaced the pod of {window.component} {window.reason()}: {len(refused)} "
            f"of {tally.sent} requests refused with {digest} during the "
            f"{window.end - window.start:.1f} s of the replacement, its looks {window.apart:.1f} s "
            "apart at most, are admitted",
            flush=True,
        )
    return chartload.Tally(
        sent=tally.sent,
        failed=[failure for place, failure in enumerate(tally.failed) if place not in admitted],
    )
