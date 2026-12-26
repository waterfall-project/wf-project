# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The gaps of the upgrade under load that a version announces, and nothing else.

Read by ``wftools.chartupgrade`` from ``tools/upgrade-known.toml``, on the model of the known
failures of the family ``migrations`` (``tools/migrations-known.toml``).

The upgrade under load holds that no data component is restarted, so that no user is signed out
(WF-EXP-0030-A, #4089). A version may break that once, by the author's decision, and say so in its
notes. An entry names that version and one component, and holds as long as the version N the trial
upgrades from is older than the version named. It admits nothing of a passage whose pod of that
component is rendered the same, nor anything of the other component: each has rules of its own.

``redis`` (US-5110; the 0.4.0 changed its command and its image, the author's decision of
2026-12-17): its sessions are lost with its pod. A passage whose Redis pod is rendered anew — its
``pod-template-hash``, which the Deployment derives from the pod it renders, differs after the
passage from before it — admits:

- that the pod of Redis is replaced;
- that requests held during the passage no longer name the first administrator, their session lost
  with Redis, which is what a user who has to sign in again sees: a page that is not the account,
  without the digest of an error, or the redirection to the sign-in page, 307, which the front
  gives a session lost (#7063);
- that requests held while Redis is replaced say the cache unavailable, its pod gone and the next
  not yet reached — the restart itself —, on a page or answered 500, as long as a session
  lost follows the last of them in the passage, and those redirections outnumber them: Redis
  came back, lost its sessions, and stayed back longer than it was gone. A cache that stays out of
  reach to the end of the passage, or most of it, is not admitted. Any other failure — another
  status, another error, a request that does not end — still fails the trial;
- and, once the passage is over, the first administrator signs in again, whose session the next
  passage holds: from there, every request must name them again.

``postgres`` (US-5510; the 0.4.1 gives its pod the shared memory of its parallel reads, #7345, the
author's decision of 2026-12-25): it keeps its data, and the sessions of the front live in Redis. A
passage whose PostgreSQL pod is rendered anew — its ``controller-revision-hash``, which the
StatefulSet derives likewise — admits:

- that the pod of PostgreSQL is replaced: the new one is there, and was not restarted in its turn;
- that requests in flight while it is replaced say the database unavailable, on the page of the
  account — as the first of the 27 requests refused in the queue of 2026-12-24 (#7333), whose front
  logged that failure and no other of a component —, in the window
  ``wftools.chartreplacement`` observes, from the last moment the Service led to the old pod, not
  yet being deleted, to the first a connection to the Service reached the new one.

Keycloak uses the same database: a user whose token is renewed during the replacement may be led
back to sign in. The entry does not admit it: no session is admitted lost and nobody signs in again;
a refusal outside the window, another status, another error or another component still fails the
trial. So that the renewal of the token of the trial falls far from the replacement, the trial signs
the first administrator in anew just before each passage, as long as this entry holds (the author's
decision of 2026-12-25): it no longer holds one session through the three, and a session lost during
a passage fails it as before.

Once the version named is published, N is that version or a later one — the last published version
is the one the trial upgrades from —, the entry is stale: the trial fails, naming it, until it is
removed, and the next upgrade is held without any gap.
"""

import re
import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import urlsplit

from wftools import REPOSITORY, chartload
from wftools.chartload import ANSWERED, LED_TO_SIGN_IN, SIGNED_OUT, Tally
from wftools.production import Browser, ProductionError, check_signed_in

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from wftools.production import Platform, Send

KNOWN = REPOSITORY / "tools" / "upgrade-known.toml"
SHOWN = "tools/upgrade-known.toml"
REDIS = "redis"
"""The component whose restart signs its users out."""
POSTGRES = "postgres"
"""The component whose restart leaves the database unavailable meanwhile, no sign-out admitted."""
TEMPLATES = {REDIS: "pod-template-hash", POSTGRES: "controller-revision-hash"}
"""The label that says which template each component's pod is made from: the one its Deployment, or
its StatefulSet, derives from the pod it renders."""
COMPONENTS = tuple(TEMPLATES)
"""The components an entry may name."""
FIELDS = frozenset({"version", "component", "issue", "reason"})
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")
PUBLISHED = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
"""The name of N when it is a published version, a tag; another name is a commit."""
FINDING = re.compile(r"#\d+")
DIGEST = ", digest "
"""How a failed request names the digest of the error its page streamed (``chartload``)."""
CACHE = "WATERFALL_COMPONENT_UNAVAILABLE;cache"
"""The digest of the page of the front that cannot reach Redis, its sessions out of reach."""
ERROR = f"{ANSWERED} 500,"
"""How a request answered 500 begins, the status the front gives its error screens."""
LOST = f"{LED_TO_SIGN_IN}: 307 "
"""How a request whose session is lost begins: the front leads it to the sign-in page, 307."""


class KnownError(Exception):
    """A list of known gaps that cannot be read, or an entry that is stale."""


@dataclass(frozen=True, slots=True)
class Known:
    """A gap a version announces: the version, the component restarted, and why."""

    version: str
    component: str
    issue: str
    reason: str

    def said(self) -> str:
        """Name the entry, as the trial writes it."""
        return f"the restart of {self.component} until {self.version} ({self.issue})"

    def stale_for(self, n: str) -> bool:
        """Say whether N, by its name, is the version named or a later one: a published version."""
        found = PUBLISHED.fullmatch(n)
        named = VERSION.fullmatch(self.version)
        if found is None or named is None:
            return False
        return tuple(map(int, found.groups())) >= tuple(map(int, named.groups()))


def entry_of(raw: Mapping[str, Any], place: int) -> Known:
    """Read one entry, refusing what it lacks or what it does not know."""
    where = f"{SHOWN}, entry {place}"
    if frozenset(raw) != FIELDS:
        missing, unknown = sorted(FIELDS - set(raw)), sorted(set(raw) - FIELDS)
        message = f"{where}: lacks {missing}, does not know {unknown}"
        raise KnownError(message)
    values = {key: raw[key] for key in FIELDS}
    if not all(isinstance(value, str) and value.strip() for value in values.values()):
        message = f"{where}: every field is a text, none empty"
        raise KnownError(message)
    known = Known(**cast("dict[str, str]", values))
    if VERSION.fullmatch(known.version) is None:
        message = f"{where}: the version is X.Y.Z, not {known.version!r}"
        raise KnownError(message)
    if known.component not in COMPONENTS:
        message = f"{where}: the component is one of {', '.join(COMPONENTS)}, not {known.component}"
        raise KnownError(message)
    if FINDING.fullmatch(known.issue) is None:
        message = f"{where}: the issue is #n, not {known.issue!r}"
        raise KnownError(message)
    return known


def read(path: Path = KNOWN) -> tuple[Known, ...]:
    """Read the known gaps of the upgrade; a file without entries holds none."""
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        message = f"{SHOWN} cannot be read: {error}"
        raise KnownError(message) from error
    entries = cast("list[dict[str, Any]]", document.get("known", []))
    return tuple(entry_of(raw, place) for place, raw in enumerate(entries, start=1))


def judged(known: tuple[Known, ...], n: str) -> tuple[Known, ...]:
    """Return the entries that hold for an upgrade from N; fail naming those N made stale."""
    stale = [entry for entry in known if entry.stale_for(n)]
    if stale:
        said = "; ".join(entry.said() for entry in stale)
        message = f"{SHOWN} is stale, N is {n}, published: remove {said}"
        raise KnownError(message)
    for entry in known:
        print(f"  {SHOWN} admits {entry.said()}: {n} is older", flush=True)
    return known


def templates(listing: Mapping[str, Any], component: str) -> dict[str, str]:
    """Return the running pods of a component in a kubectl listing, by name: their template."""
    return {
        item["metadata"]["name"]: item["metadata"].get("labels", {}).get(TEMPLATES[component], "")
        for item in listing["items"]
        if item["metadata"].get("labels", {}).get(chartload.COMPONENT) == component
        and item["status"].get("phase") == "Running"
        and "deletionTimestamp" not in item["metadata"]
    }


def announced(known: tuple[Known, ...]) -> frozenset[str]:
    """Return the components the entries name."""
    return frozenset(entry.component for entry in known)


def renewed(
    known: tuple[Known, ...], component: str, before: Mapping[str, Any], after: Mapping[str, Any]
) -> frozenset[str]:
    """Return the pods of a component a passage may replace: those before it, if admitted.

    ``before`` and ``after`` are the listings of kubectl around the passage. Admitted when an entry
    names the component and its template after the passage is not the one before it; nothing
    otherwise.
    """
    if component not in announced(known):
        return frozenset()
    were, are = templates(before, component), templates(after, component)
    if not are or set(were.values()) == set(are.values()):
        return frozenset()
    return frozenset(were)


def check_replaced_once(name: str, restarts: int) -> None:
    """Hold that the pod made in the place of an announced one was not restarted in its turn."""
    if restarts:
        message = f"the pod {name}, replaced as {SHOWN} admits, was then restarted: {restarts}"
        raise ProductionError(message)


def digest_of(failure: str) -> str | None:
    """Return the digest a failed request names, if it names one."""
    _, said, digest = failure.rpartition(DIGEST)
    return digest if said else None


def signed_out(failure: str) -> bool:
    """Say whether a failed request is one of a user signed out.

    The redirection, 307, to the sign-in page that the front gives a session lost (#7063); or a
    page that is not the account without the digest of an error — the sign-in. A page that says
    an error — the API out of reach — is not one, nor is a 500 that names a session lost: the
    front no longer answers it for a page, only for a streamed screen or an action, which these
    requests are not.
    """
    page = failure.startswith(SIGNED_OUT) and digest_of(failure) is None
    return failure.startswith(LOST) or page


def lost(failure: str) -> bool:
    """Say whether a failed request is a session lost, Redis back without it."""
    return failure.startswith(LOST)


def restarting(failure: str) -> bool:
    """Say whether a failed request is a page of the front that says the cache unavailable.

    On a page, or answered 500, the status the front gives an error screen; not another status.
    """
    return failure.startswith((SIGNED_OUT, ERROR)) and digest_of(failure) == CACHE


def caches_unavailable(tally: Tally) -> int:
    """Count the failed requests whose digest says the cache unavailable, however they were said."""
    return sum(digest_of(failure) == CACHE for failure in tally.failed)


def unexplained(tally: Tally, held: Tally | None = None) -> Tally:
    """Return the tally without the requests Redis made anew explains; say how many there were.

    The requests signed out, and those that said the cache unavailable before the last session
    lost, as long as those redirections outnumber them: Redis replaced, then back without its
    sessions, for longer than it was gone — 15, 123 and 151 caches unavailable against 2087, 976
    and 2023 sessions lost in the passages of 2026-12-21. The sign-in page itself, without a
    digest, does not say Redis came back. One that says the cache unavailable after the last session
    lost, or a cache out of reach longer than Redis was back, is not explained.

    ``held`` is the tally before the window of the replacement admitted its refusals
    (``wftools.chartreplacement``), ``tally`` what it left. The caches unavailable it admitted stay
    admitted, and count with the others against the sessions lost: together as many as them, or
    more, and none of those left is admitted, so that the window and the entry admit no more than
    the entry alone would. A refusal of the database the window admitted does not count.
    """
    # The order of the tally is the order in which requests ended, on THREADS threads: a request
    # that said the cache unavailable may end just after a session lost another thread saw, the two
    # held together. The bound is approximate in that, and errs only towards a failure: a cache
    # placed after the last session lost is kept. The count does not depend on the order.
    screens = [place for place, failure in enumerate(tally.failed) if lost(failure)]
    last = screens[-1] if screens else -1
    before = {
        place for place, failure in enumerate(tally.failed) if place < last and restarting(failure)
    }
    windowed = 0 if held is None else caches_unavailable(held) - caches_unavailable(tally)
    outnumbered = windowed + len(before) < len(screens)
    restarted: set[int] = before if outnumbered else set()
    kept = [
        failure
        for place, failure in enumerate(tally.failed)
        if place not in restarted and not signed_out(failure)
    ]
    signed = sum(1 for failure in tally.failed if signed_out(failure))
    why = ""
    if before and not outnumbered:
        why = (
            f". None of them is: {windowed + len(before)} said the cache unavailable, "
            f"{windowed} of them admitted by the window of the replacement, not fewer than the "
            "sessions lost"
        )
    print(
        f"  {signed} requests no longer named the first administrator, {len(screens)} of them on "
        f"the redirection of a session lost, and {len(restarted)} of {len(before)} that said the "
        f"cache unavailable before Redis came back were admitted, Redis made anew ({SHOWN}){why}",
        flush=True,
    )
    return Tally(sent=tally.sent, failed=kept)


def sign_in_again(browser: Browser, platform: Platform, email: str) -> None:
    """Sign the first administrator in again, after a passage that lost their session.

    Keycloak keeps its own session, which may let them in without a form; else, the form is filled
    with the password they set.
    """
    _sign_in(browser, platform, email)
    print("  the first administrator signed in again", flush=True)


def fresh_session(send: Send, platform: Platform, email: str, password: str) -> Browser:
    """Return a browser that just signed the first administrator in, holding no earlier cookie.

    Its session is a new one of the front and of Keycloak, the token of which is renewed only near
    the end of its life: a passage that begins now replaces PostgreSQL long before.
    """
    browser = Browser(send, password=password)
    _sign_in(browser, platform, email)
    return browser


def _sign_in(browser: Browser, platform: Platform, email: str) -> None:
    page, url = browser.open(f"{platform.address}/login")
    if urlsplit(url).path.startswith("/auth/"):
        browser.submit(page, url, {"username": email, "password": browser.password})
    check_signed_in(browser, platform, email)
