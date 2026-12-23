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
"""

import json
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from wftools import chart, chartload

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


@dataclass(frozen=True, slots=True)
class Look:
    """What a look at the cluster saw, and between which times of ``time.monotonic``."""

    began: float
    ended: float
    pods: Mapping[str, tuple[str, frozenset[str]]]
    """The component and images of each pod of the data components, by its identifier."""
    routed: frozenset[str]
    """The identifiers of the pods a Service leads to: its ready endpoints."""


@dataclass(frozen=True, slots=True)
class Window:
    """The replacement of the pod of a component for a new image."""

    component: str
    start: float
    end: float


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
    return Look(began, ended, pods, routed)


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
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    try:
        yield looks
    finally:
        done.set()
        watcher.join()
        once()


def windows_of(looks: list[Look]) -> list[Window]:
    """Return the replacements for a new image the looks saw from their first to their end.

    A pod replaced with its image unchanged gives none, nor one whose replacement no look saw
    led to.
    """
    found: list[Window] = []
    for component in REFUSALS:
        first = [(uid, pod) for look in looks[:1] for uid, pod in look.pods.items()]
        old = {uid: images for uid, (of, images) in first if of == component}
        start = None
        for seen in looks:
            if seen.routed & old.keys():
                start = seen.began
            elif start is not None and any(
                of == component and images not in old.values() and uid in seen.routed
                for uid, (of, images) in seen.pods.items()
            ):
                found.append(Window(component, start, seen.ended))
                break
    return found


def hold_after(tally: Tally) -> None:
    """Keep the requests held until ``chartload.LEAST`` more were: the platform serves again."""
    target = tally.sent + chartload.LEAST
    deadline = time.monotonic() + SETTLED
    while tally.sent < target and time.monotonic() < deadline:
        time.sleep(PAUSE)


def admit(tally: Tally, windows: list[Window], passage: str) -> Tally:
    """Return the tally without the refusals the replacements explain; say how many there were."""
    if not windows:
        return tally
    admitted: set[int] = set()
    for window in windows:
        digest = f"WATERFALL_COMPONENT_UNAVAILABLE;{REFUSALS[window.component]}"
        refused = {
            place
            for place, (failure, (began, ended)) in enumerate(
                zip(tally.failed, tally.spans, strict=True)
            )
            if failure.endswith(f", digest {digest}")
            and began <= window.end
            and ended >= window.start
        }
        admitted |= refused
        print(
            f"  {passage} replaced the pod of {window.component} for a new image: {len(refused)} "
            f"of {tally.sent} requests refused with {digest} during the "
            f"{window.end - window.start:.1f} s of the replacement are admitted",
            flush=True,
        )
    return chartload.Tally(
        sent=tally.sent,
        failed=[failure for place, failure in enumerate(tally.failed) if place not in admitted],
    )
