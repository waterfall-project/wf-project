# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Hold that the console of Keycloak and its realm master are not served by the ingress (US-5060).

Split from ``wftools.charttrial`` (#7021), which holds the paths of the trial with it, and
``wftools.chartupgrade`` too.
"""

import posixpath
import re
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

from wftools.production import OK, Answer, Browser, Platform, ProductionError
from wftools.productiondoor import DISGUISED, HIDDEN, NOT_FOUND

if TYPE_CHECKING:
    from collections.abc import Sequence

NOINDEX = re.compile(
    r'<meta(?=[^>]*\bname="robots")(?=[^>]*\bcontent="[^"]*noindex)[^>]*>', re.IGNORECASE
)
"""The mark Next puts on a page whose status it could not turn into 404, whatever the order of the
attributes of the tag."""

SPELT = (*HIDDEN, *DISGUISED)
"""The paths of the console the trial holds not served: as they are, and spelt otherwise."""

REFUSED = frozenset({400, NOT_FOUND})
"""What a server that refuses a path answers: Keycloak refuses ``..;``, a backslash or dots escaped
with a 400, and so may the controller (``backend/tests/test_keycloak_door.py``)."""


DOTS_WITH_PARAMETERS = re.compile(r"(?<=/)(\.\.?);[^/]*(?=/|$)")
"""A segment of dots with parameters, ``..;`` or ``.;x``: Traefik takes it for the dots alone, as
Tomcat does, and routes the path it resolves (Traefik 3.7, the controller of the trial; #7000)."""

KEYCLOAK_MARKS = re.compile(r"""<html[^>]*\bclass=["'][^"']*\blogin-pf\b""", re.IGNORECASE)
"""The class Keycloak puts on the root of its pages, the sign-in of master included."""


def resolved(path: str) -> str:
    """Give a path as a server resolves it: decoded, its dots and repeated slashes resolved."""
    plain = DOTS_WITH_PARAMETERS.sub(r"\1", re.sub(r"[/\\]+", "/", unquote(path)))
    return posixpath.normpath(plain).rstrip("/")


def of_keycloak(answer: Answer) -> bool:
    """Tell a page of Keycloak: its header ``X-Robots-Tag``, or the class of its root."""
    marked = KEYCLOAK_MARKS.search(answer.body) is not None
    return marked or answer.header("X-Robots-Tag") is not None


def check_console_not_served(
    browser: Browser, platform: Platform, paths: Sequence[str] = SPELT
) -> None:
    """Hold that the console of Keycloak and its realm master are not served behind the ingress.

    As they are and disguised (``wftools.productiondoor``, US-5060). Not
    ``wftools.productiondoor.check_console_answers_not_found``, which holds the 404 of Caddy at the
    first request: the ingress sends most of these paths to the front, and those under a prefix it
    admits to Keycloak.

    The front answers 308 to the address without its slash, then shows its screen "not found" with
    the status 200 and `noindex` (a soft 404, as its pages stream); Keycloak, or the controller,
    answers 404 or 400 to a spelling it refuses. Any is accepted, if the redirections end on the
    path asked for, as a server resolves both, on the same host: a redirection to the console or to
    the sign-in page of Keycloak, itself a 200, is the console served. The front renders no stable
    marker of its screen (its texts are translated), so the path reached and `noindex` are what is
    held — and no mark of Keycloak, whose pages say `noindex` too.

    The controller resolves a path before routing it, ``..;`` as ``..``: Traefik sends
    ``/auth/realms/waterfall/..;/master/`` to the front as ``/auth/realms/master/``, which it
    redirects to ``/auth/realms/master`` and answers there with its screen (#7000).

    ``paths``, :data:`SPELT` but for a chart older than US-5060, whose ingress sends all of
    ``/auth/`` to Keycloak: its root leads to the console (``wftools.chartupgrade``).
    """
    for path in paths:
        url = f"{platform.address}{path}"
        answer, final = browser.follow(browser.request("GET", url), url)
        reached, asked = urlsplit(final), urlsplit(url)
        same = reached.netloc == asked.netloc and resolved(reached.path) == resolved(path)
        soft = (
            answer.status == OK
            and NOINDEX.search(answer.body) is not None
            and not of_keycloak(answer)
        )
        if not same or (answer.status not in REFUSED and not soft):
            message = (
                f"{path} ends on {answer.status} at {final}, "
                f"not {NOT_FOUND}, 400 nor the screen of the front: it is served"
            )
            raise ProductionError(message)


def console_said(paths: Sequence[str]) -> str:
    """Say which paths of the console ``check_console_not_served`` held."""
    spellings = len([path for path in paths if path not in HIDDEN])
    said = "the console of Keycloak and its realm master are not served"
    return f"{said}, nor {spellings} spellings of them" if spellings else said
