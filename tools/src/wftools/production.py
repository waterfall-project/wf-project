# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Start the production platform on the images of a commit, bootstrap it, and hold it (US-0430).

Usage: ``python -m wftools.production``.

The platform of ``deploy/compose/compose.prod.yaml`` is started on the images tagged
``WATERFALL_IMAGE_TAG`` — the commit of the checkout unless it names another —, which the chain
either just built (``make check-production``) or just published (``images.yml``), each designated by
its digest, as the Compose designates them (#3726): the three ``WATERFALL_DIGEST_<NAME>`` the
publication wrote — the images of ghcr.io —, or else, for images built here and never pushed, those
the pushes of the three to a registry of the trial say, which the Compose reads them from
(``wftools.trialregistry``, ``WATERFALL_REGISTRY``). The platform runs under ``WATERFALL_DOMAIN``,
``waterfall.example.org`` by default: a public name, whose certificate the trial gives the door as
an operator would (``WATERFALL_DOOR_DIRECTORY``), issued by an authority made for the trial, whose
root the front trusts, and this tool alone (WF-CMP-0030); under a local name — ``localhost``,
``*.localhost``, ``*.internal`` —, with ``compose.prod.local.yaml``, Caddy makes it from its own
authority, whose root this tool reads from it. Its secrets come from the environment, as the chain
gives them; no file holds them. Then it holds that:

- the bootstrap, ``docker compose run --rm install``, writes the link of the first administrator;
- the API answers its liveness probe, ``status`` ``ok``;
- the command line of Redis, process 1 of its container, does not hold its password
  (``wftools.rediscommand``, US-5110);
- the owner of the tables, ``waterfall``, is no superuser, and can create neither a role nor a
  database: the administrator of the server is ``postgres``, the services' of initialisation alone;
- PostgreSQL, Redis, the API, Keycloak, the object storage and Prometheus refuse a connection in the
  clear and serve in TLS, and nothing else of them is reached from the network of the platform
  (``wftools.transport``, US-2840, WF-SEC-0010);
- the platform answers in HTTP by sending to the same page in HTTPS, at its published address
  (WF-SEC-0010); in HTTPS, with the headers that keep the browser there and its pages to
  themselves, HSTS first, under the certificate given, if it was;
- the console of Keycloak and its realm master are not served (404), nor any other spelling of
  them a server behind could read as them (``wftools.productiondoor``, US-5060);
- the metrics of Grafana are not served either: asked without a session, they send to its form
  (US-5650); its health answers 404 (US-5700);
- the API does not answer through the door: its paths are the front's there (US-5330);
- the login page offers no « Mot de passe oublié », whose mail could not leave: the Compose says
  false unless the operator says otherwise (``WATERFALL_KEYCLOAK_RESET_PASSWORD``, US-5060);
- the first administrator sets their password by the link, signs in through the front, at the root
  of the domain, and Keycloak under ``/auth``, and the front opens the session: its cookie set, a
  page of the front that names them;
- the exporters of PostgreSQL and Redis reach their components, which accept no connection in the
  clear, and say them up where Prometheus collects them, ``pg_up`` and ``redis_up`` (US-4410);
  Prometheus says it collects the API, ``up{job="api"}`` (#7800);
- Keycloak counts the sign-ins, a refused one — a wrong password tried first — and the successful
  one, in the metrics of the events of the users, ``keycloak_user_events_total`` of the realm
  waterfall, which Prometheus reads on its interface of management (US-4410);
- a client of the contract, a container on the network ``contract-clients``, reaches the API and the
  door, and nothing else of the platform (``wftools.productionclient``, US-5330);
- asked for by ``WATERFALL_TRIAL_RESTORATION=1``, as the chain does, a backup and its restoration by
  the API, which the service of the restoration runs, followed by the liveness probe to its end
  (``wftools.restoration_trial``, US-0440, #948), and the test of a restoration under Compose
  (``deploy/compose/restore-test.sh``) on a backup the schedule took, which leaves nothing of its
  ephemeral platform behind (``wftools.restoretest_trial``, US-2930);
- no component, Keycloak and the supervision included, tried to reach a server outside the
  platform: it runs on networks without a way out, its users let in by a door
  (``compose.isolated.yaml``), and every name its services asked that is not the platform's, which
  the sink of its names writes down, fails the trial, naming the service that asked
  (``wftools.egress``, US-3010, WF-CMP-0030) — Caddy's asking for a certificate under a public name
  included;
- asked for by ``WATERFALL_TRIAL_IPV6=1``, as the chain does, a user who comes in IPv6 is seen under
  their address: the platform started again as an operator starts it, a sign-in refused from another
  address than the loopback is read in the events of Keycloak (``wftools.productionipv6``, US-5600).

Given ``WATERFALL_PRODUCTION_CGROUP_PARENT`` (a slice of the cgroups of the host, which the
chain bounds to four cores and eight gigabytes before it starts the trial, ``production.yml``),
every container of the platform, and of the ephemeral platform of the test of a restoration, runs
under it, by the override ``wftools.bounded`` writes: the platform holds all of the above on a
machine of those characteristics, data components and supervision included (WF-CMP-0020-A,
US-2810).

Every other request reaches the platform at the loopback, under the name of the domain, which no
resolver is asked for. The platform is removed at the end, its volumes with it, whatever the
outcome; what its services said is printed first when it fails. The project of Compose is
``WATERFALL_PRODUCTION_PROJECT`` (``waterfall-production-trial``), so that a workstation tries it
beside its other platforms.
"""

import http.client
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from html import unescape
from pathlib import Path
from typing import cast
from urllib.parse import urlencode, urljoin, urlsplit

from wftools import (
    REPOSITORY,
    bounded,
    egress,
    productionclient,
    productionipv6,
    productionmetrics,
    productionport,
    rediscommand,
    transport,
    trialregistry,
)
from wftools.productioncommands import asker, reader, runner
from wftools.productiondoor import (
    API,
    DISGUISED,
    GRAFANA_HEALTH,
    GRAFANA_LOGIN,
    GRAFANA_METRICS,
    HIDDEN,
    METRICS,
    NOT_FOUND,
    check_api_hidden,
    check_console_answers_not_found,
    check_grafana_health_hidden,
    check_grafana_metrics_hidden,
    check_metrics_hidden,
)
from wftools.productionmetrics import (
    API_UP,
    EXPORTERS,
    USER_EVENTS,
    check_collected,
    check_exporters,
    check_sign_in_events,
    events_command,
)
from wftools.productionmetrics import output_of as _output
from wftools.restoration_trial import (
    API_REACHED,
    Administrator,
    Api,
    Ask,
    Restoration,
    RestorationTrial,
    TrialError,
    probe_of,
    wanted,
)
from wftools.restoretest_trial import Run, restore_test, scheduled_backup
from wftools.transport import SERVED, TransportError, check_clear_refused
from wftools.trialregistry import RegistryError

ProductionError = productionmetrics.ProductionError
"""What the production platform does not do as it must, raised here and by what it reads."""
Read = productionmetrics.Read
COMPOSE = REPOSITORY / "deploy" / "compose"
LOCAL = COMPOSE / "compose.prod.local.yaml"
"""The file that makes Caddy certify a local name from its own authority, the trial's alone."""
FILES = (COMPOSE / "compose.prod.yaml", LOCAL, COMPOSE / "compose.isolated.yaml")
SINK = "egress-sink"
"""The service of ``compose.isolated.yaml`` that writes down every name asked from inside."""
ENDED = (
    "authority",
    "door-authority",
    "postgres-volume",
    "waterfall-database",
    "components",
    "migrate",
    "service-database-role",
    "backup-database-role",
    "keycloak-database",
    "install",
    "storage-buckets",
    "monitor-database-role",
)
"""The services that run once and leave, by the order of their fixed address, from ``.0.101``.

Docker no longer lists them when the trial reads the names asked, so ``compose.isolated.yaml``
gives each an address of its own, and the request of a service that has ended is named by it."""
FIRST_ENDED = 101
DOMAIN = "waterfall.example.org"
"""The name of the trial unless told another: a public one, whose certificate the trial gives."""
LOCAL_NAMES = (".localhost", ".internal")
"""The names Caddy certifies from its own authority, ``localhost`` besides."""
NAME = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+")
DOOR = "WATERFALL_DOOR_DIRECTORY"
"""The setting that gives the certificate of the door: the folder of tls.crt, tls.key and ca.crt."""
DOOR_ROOT = "ca.crt"
AUTHORITY_SUBJECT = "/CN=Waterfall trial authority"
EXTENSIONS = """[req]
distinguished_name = name
[name]
[authority]
basicConstraints = critical, CA:TRUE
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
[door]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = DNS:{domain}
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
authorityInfoAccess = OCSP;URI:http://ocsp.authority.example.net/
"""
"""What openssl writes in the root of the authority of test, and in the certificate of the door.

The certificate of the door names an OCSP responder outside the platform, as an authority of the
operator's may: Caddy staples OCSP by default, and would ask it (see ``Caddyfile.prod``).
"""
PROJECT = "waterfall-production-trial"
ADMIN = "administrateur@waterfall.test"
# The currency and the name of the company a local trial installs, unless the environment says
# others: those of the witness (EP-05).
CURRENCY = "EUR"
COMPANY_NAME = "Delmas Automatismes"
# The capacity a local trial declares of each space, unless the environment says another: 10 GiB.
CAPACITY = str(10 * 1024**3)
AUTHORITY = "caddy:/data/caddy/pki/authorities/local/root.crt"
LIVENESS = (
    f"import urllib.request; {API_REACHED}"
    "print(urllib.request.urlopen(API + '/api/v1/health', timeout=5, context=TRUSTED)"
    ".read().decode())"
)
OWNER_RIGHTS = (
    "SELECT rolsuper, rolcreaterole, rolcreatedb FROM pg_roles WHERE rolname = 'waterfall'"
)
"""What the owner of the tables may do on the server, asked as its administrator."""
SESSION_COOKIE = "__Host-wf_session"
LOOPBACK = "127.0.0.1"
HTTPS_PORT = 443
HTTP_PORT = 80
PARENT = "WATERFALL_PRODUCTION_CGROUP_PARENT"
"""The slice of the cgroups the containers of the platform run under, when it is bounded."""
OVERRIDE = "WATERFALL_PRODUCTION_OVERRIDE"
"""The file of Compose that puts the production under that slice, which ``main`` writes."""
REDIRECTIONS = frozenset({301, 302, 303, 307, 308})
MOST_REDIRECTIONS = 20
OK = 200
SECURITY_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "SAMEORIGIN",
}
"""The headers Caddy sets on every answer in HTTPS (Caddyfile.prod)."""
FORGOTTEN = "login-actions/reset-credentials"
"""Where the login page sends a forgotten password: hidden by a platform without a mail server."""
LOGIN_FORM = 'id="kc-form-login"'
"""What marks the login form of the realm in its page."""
WRONG_GUESS = "not-the-password-of-the-trial"
"""The password a refused sign-in tries: Keycloak counts it as an event login in error."""
TIMEOUT = 30.0
_LINK = re.compile(r"^https://\S+$", re.MULTILINE)
_FORM_ACTION = re.compile(r'<form[^>]*\baction="([^"]*)"')
_CONFIRMATION = re.compile(r'href="([^"]*login-actions/action-token[^"]*)"')


@dataclass(frozen=True, slots=True)
class Answer:
    """What the platform answered a request: its status, its headers, its body."""

    status: int
    headers: tuple[tuple[str, str], ...]
    body: str

    def header(self, name: str) -> str | None:
        """Return the first value of a header, by its name in any case."""
        return next((value for key, value in self.headers if key.lower() == name.lower()), None)

    def cookies(self) -> list[tuple[str, str, bool]]:
        """Return each cookie the answer sets: its name, its value, and whether it is removed."""
        found: list[tuple[str, str, bool]] = []
        for key, value in self.headers:
            if key.lower() != "set-cookie":
                continue
            pair, _, attributes = value.partition(";")
            name, _, kept = pair.strip().partition("=")
            removed = re.search(r"max-age=0\b", attributes, re.IGNORECASE) is not None
            found.append((name, kept, removed or not kept))
        return found


Send = Callable[[str, str, bytes | None, Mapping[str, str]], Answer]
"""Send a request — method, address, body, headers — to the platform, and give its answer."""


@dataclass(frozen=True, slots=True)
class Platform:
    """Where the trial reaches the platform: its domain and its two ports on the loopback.

    ``door`` is the folder of the certificate of the door the trial gives, under a public name;
    ``reached`` the address the requests are sent to, whatever the name.
    """

    domain: str
    https_port: int
    http_port: int
    door: Path | None = None
    reached: str = LOOPBACK

    @property
    def address(self) -> str:
        """Return the address the browser reaches the platform at."""
        port = "" if self.https_port == HTTPS_PORT else f":{self.https_port}"
        return f"https://{self.domain}{port}"

    @property
    def local(self) -> bool:
        """Tell whether Caddy certifies the domain from its own authority (compose.prod.local)."""
        named = self.domain == "localhost" or self.domain.endswith(LOCAL_NAMES)
        return named or is_address(self.domain)


@dataclass(slots=True)
class Browser:
    """Follow the pages of the platform as a browser does, with the cookies of its session.

    The cookies are those of one host, sent back on every path: the front's and Keycloak's do not
    share a name.
    """

    send: Send
    cookies: dict[str, str] = field(default_factory=dict[str, str])
    password: str = field(default="", repr=False)
    """The password its user set by the link (``set_password``), to sign in again (US-5110)."""

    def request(self, method: str, url: str, form: Mapping[str, str] | None = None) -> Answer:
        """Send one request, the cookies held with it, and keep those its answer sets."""
        headers = {"Accept": "text/html"}
        if self.cookies:
            headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in self.cookies.items())
        body = None
        if form is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            body = urlencode(form).encode()
        answer = self.send(method, url, body, headers)
        for name, value, removed in answer.cookies():
            if removed:
                self.cookies.pop(name, None)
            else:
                self.cookies[name] = value
        return answer

    def follow(self, answer: Answer, url: str) -> tuple[Answer, str]:
        """Follow the redirections of an answer; give the last answer and its address."""
        for _ in range(MOST_REDIRECTIONS):
            location = answer.header("Location")
            if answer.status not in REDIRECTIONS or location is None:
                return answer, url
            url = urljoin(url, location)
            answer = self.request("GET", url)
        message = f"more than {MOST_REDIRECTIONS} redirections from {url}"
        raise ProductionError(message)

    def open(self, url: str) -> tuple[Answer, str]:
        """Open a page, following its redirections."""
        return self.follow(self.request("GET", url), url)

    def submit(self, page: Answer, url: str, fields: Mapping[str, str]) -> tuple[Answer, str]:
        """Submit the one form of a page, following the redirections of its answer."""
        action = _FORM_ACTION.search(page.body)
        if action is None:
            message = f"no form on {urlsplit(url).path} ({page.status})"
            raise ProductionError(message)
        target = urljoin(url, unescape(action.group(1)))
        return self.follow(self.request("POST", target, fields), target)


def installation_link(output: str, platform: Platform) -> str:
    """Return the link the bootstrap wrote, under the address of the platform."""
    links = _LINK.findall(output)
    if len(links) != 1 or not links[0].startswith(f"{platform.address}/auth/"):
        message = f"the bootstrap wrote no link under {platform.address}/auth: {output.strip()!r}"
        raise ProductionError(message)
    return links[0]


def check_liveness(output: str) -> None:
    """Hold the answer of the liveness probe of the API: ``status`` ``ok``."""
    try:
        status = json.loads(output)["status"]
    except (ValueError, KeyError, TypeError) as error:
        message = f"the liveness probe of the API does not read: {output.strip()!r}"
        raise ProductionError(message) from error
    if status != "ok":
        message = f"the liveness probe of the API says {status!r}"
        raise ProductionError(message)


def check_owner(output: str) -> None:
    """Hold that the owner of the tables is no superuser, and creates neither a role nor a base."""
    if output.strip() != "f|f|f":
        message = (
            "the owner of the tables, waterfall, is a superuser, creates a role or a database: "
            f"{output.strip()!r} (rolsuper|rolcreaterole|rolcreatedb)"
        )
        raise ProductionError(message)


def check_https_alone(browser: Browser, platform: Platform) -> None:
    """Hold that the platform answers in HTTP by sending to the same page at its HTTPS address."""
    plain = f"http://{platform.domain}:{platform.http_port}/login"
    answer = browser.request("GET", plain)
    location = answer.header("Location")
    expected = f"{platform.address}/login"
    if answer.status not in REDIRECTIONS or location != expected:
        message = f"HTTP answered {answer.status} to {location!r}, not a redirection to {expected}"
        raise ProductionError(message)


def check_security_headers(browser: Browser, platform: Platform) -> None:
    """Hold that an answer in HTTPS carries the headers of Caddy, HSTS first."""
    answer = browser.request("GET", f"{platform.address}/login")
    for name, value in SECURITY_HEADERS.items():
        if (said := answer.header(name)) != value:
            message = f"/login answered {name}: {said!r} in HTTPS, not {value!r}"
            raise ProductionError(message)


def check_no_forgotten_password(browser: Browser, platform: Platform) -> None:
    """Hold that the login page the front sends to offers no link to a forgotten password.

    The page must be the login form of the realm: an empty page, an error or a 404 has no such link
    for no good reason, and would pass.
    """
    page, url = browser.open(f"{platform.address}/login")
    if LOGIN_FORM not in page.body:
        message = f"the page {url} is not the login page of the realm, so it proves nothing"
        raise ProductionError(message)
    if FORGOTTEN in page.body:
        message = f"the login page offers a forgotten password, which no mail would answer: {url}"
        raise ProductionError(message)


def set_password(browser: Browser, link: str, password: str) -> None:
    """Open the link of the bootstrap, confirm it, and set the password in the form it opens.

    The browser keeps it, to sign in again where a passage lost the session (US-5110).
    """
    confirmation, url = browser.open(link)
    target = _CONFIRMATION.search(confirmation.body)
    if target is None:
        message = f"the link of the bootstrap opens no confirmation ({confirmation.status})"
        raise ProductionError(message)
    form, url = browser.open(urljoin(url, unescape(target.group(1))))
    if 'name="password-new"' not in form.body:
        message = f"the link of the bootstrap opens no form of a password ({form.status})"
        raise ProductionError(message)
    done, _ = browser.submit(form, url, {"password-new": password, "password-confirm": password})
    if done.status != OK:
        message = f"the password of the first administrator is not set ({done.status})"
        raise ProductionError(message)
    browser.password = password


def sign_in(browser: Browser, platform: Platform, email: str, password: str) -> Answer:
    """Sign in through the front and Keycloak; give the page of the front it ends on."""
    page, url = browser.open(f"{platform.address}/login")
    if not urlsplit(url).path.startswith("/auth/realms/waterfall/"):
        message = f"the front does not send to the realm under /auth: {urlsplit(url).path}"
        raise ProductionError(message)
    landed, url = browser.submit(page, url, {"username": email, "password": password})
    path = urlsplit(url).path
    if landed.status != OK or path.startswith(("/auth/", "/login")):
        message = f"the first administrator is not signed in: {path} answered {landed.status}"
        raise ProductionError(message)
    if SESSION_COOKIE not in browser.cookies:
        message = f"the front opened no session ({SESSION_COOKIE})"
        raise ProductionError(message)
    return landed


def refuse_sign_in(browser: Browser, platform: Platform, email: str) -> None:
    """Try to sign in with a wrong password: Keycloak keeps the form, the front opens no session."""
    page, url = browser.open(f"{platform.address}/login")
    landed, url = browser.submit(page, url, {"username": email, "password": WRONG_GUESS})
    path = urlsplit(url).path
    if landed.status != OK or not path.startswith("/auth/") or SESSION_COOKIE in browser.cookies:
        message = f"a wrong password is not refused: {path} answered {landed.status}"
        raise ProductionError(message)


def check_signed_in(browser: Browser, platform: Platform, email: str) -> None:
    """Hold that the front names the first administrator on their own account."""
    account, url = browser.open(f"{platform.address}/account")
    if account.status != OK or email not in unescape(account.body):
        path = urlsplit(url).path
        message = f"the account of the first administrator does not name them: {path}"
        raise ProductionError(message)


def compose_command(project: str, override: Path | None = None, *, local: bool = True) -> list[str]:
    """Return the command of Compose on the production platform, isolated.

    Under a local name, with ``compose.prod.local.yaml``; under another, without: the door serves
    the certificate given. ``override`` is a file added after the others: the bound of the
    resources.
    """
    given = FILES if local else tuple(path for path in FILES if path != LOCAL)
    files = [
        word
        for path in (*given, *([override] if override else []))
        for word in ("--file", str(path))
    ]
    return ["docker", "compose", "--project-name", project, *files]


def check_bounded(compose: list[str], read: Read, parent: str) -> None:
    """Fail unless the containers the platform started run under the slice ``parent``.

    A file of Compose the platform did not read, or a runner that did not make the slice, would
    leave it unbounded, and the trial would pass holding nothing of WF-CMP-0020-A.
    """
    names = _output(read, [*compose, "ps", "--all", "--quiet"]).split()
    if not names:
        message = f"no container of the platform to run under {parent}"
        raise ProductionError(message)
    inspect = ["docker", "inspect", "--format", "{{.Name}} {{.HostConfig.CgroupParent}}", *names]
    out = [line.split() for line in _output(read, inspect).splitlines() if line.strip()]
    loose = [line[0].lstrip("/") for line in out if line[1:] != [parent]]
    if loose or len(out) != len(names):
        message = f"containers outside the slice {parent}: {', '.join(loose) or 'unread'}"
        raise ProductionError(message)
    print(f"  the {len(names)} containers of the platform run under {parent}")


def trial(
    compose: list[str], read: Read, platform: Platform, email: str, send: Callable[[Path], Send]
) -> tuple[Callable[[], Browser], Send]:
    """Bootstrap the started platform and hold it.

    Give how to sign the first administrator in again, in a browser of their own, and the sender
    of the requests to the platform.
    """
    link = installation_link(
        _output(read, [*compose, "run", "--rm", "--no-TTY", "install"]), platform
    )
    print("  the bootstrap wrote the link of the first administrator")
    check_liveness(_output(read, liveness_command(compose)))
    print("  the API answers its liveness probe: ok")
    psql = [*compose, "exec", "-T", "postgres", "psql", "--username=postgres", "--no-psqlrc"]
    rights = [*psql, "--tuples-only", "--no-align", f"--command={OWNER_RIGHTS}"]
    check_owner(_output(read, rights))
    print("  the owner of the tables, waterfall, is no superuser")
    check_exporters(compose, read)
    print(f"  the exporters read PostgreSQL and Redis ({', '.join(EXPORTERS.values())})")
    check_collected(compose, read)
    print(f"  Prometheus collects the API ({API_UP})")
    try:
        check_clear_refused(_output(read, transport_command(compose)))
    except TransportError as error:
        raise ProductionError(str(error)) from error
    print(f"  {', '.join(SERVED)} refuse a connection in the clear, and serve in TLS")
    with tempfile.TemporaryDirectory(prefix="waterfall-production-") as folder:
        root = authority_of(compose, read, platform, Path(folder))
        sent = send(root)
        hold_door(sent, platform)
        browser = Browser(sent)
        password = f"Trial-{secrets.token_urlsafe(18)}"
        set_password(browser, link, password)
        print("  the first administrator sets their password by the link")
        refuse_sign_in(Browser(sent), platform, email)
        print("  a wrong password is refused")
        sign_in(browser, platform, email, password)
        check_signed_in(browser, platform, email)
        print(f"  the first administrator signs in at {platform.address}, and the front names them")
        check_sign_in_events(_output(read, events_command(compose)))
        print(f"  Keycloak counts the sign-in and the refusal ({USER_EVENTS}) for Prometheus")
        productionclient.hold(compose, read, platform.address, root)

    def signed_in() -> Browser:
        again = Browser(sent)
        sign_in(again, platform, email, password)
        return again

    return signed_in, sent


def hold_door(sent: Send, platform: Platform) -> None:
    """Hold what the door answers a visitor without a session (``wftools.productiondoor``)."""
    check_https_alone(Browser(sent), platform)
    print(f"  HTTP sends to {platform.address}")
    check_security_headers(Browser(sent), platform)
    print(f"  HTTPS answers with {', '.join(SECURITY_HEADERS)}")
    if platform.door is not None:
        # Made for this trial, the authority signed nothing else, and its key is no more.
        print(f"  the door presents the certificate given in {DOOR}, of an authority of test")
    check_console_answers_not_found(Browser(sent), platform)
    print(f"  {' and '.join(HIDDEN)} answer {NOT_FOUND}, and {len(DISGUISED)} spellings of them")
    check_metrics_hidden(Browser(sent), platform)
    print(f"  {' and '.join(METRICS)} answer {NOT_FOUND}")
    check_grafana_metrics_hidden(Browser(sent), platform)
    print(f"  {' and '.join(GRAFANA_METRICS)} send to {GRAFANA_LOGIN}: no metrics")
    check_grafana_health_hidden(Browser(sent), platform)
    print(f"  {' and '.join(GRAFANA_HEALTH)} answer {NOT_FOUND}: no health of Grafana")
    check_api_hidden(Browser(sent), platform)
    print(f"  {' and '.join(API)} are the front's through the door, not the API's")
    check_no_forgotten_password(Browser(sent), platform)
    print("  the login page offers no forgotten password (WATERFALL_KEYCLOAK_RESET_PASSWORD)")


def authority_of(compose: list[str], read: Read, platform: Platform, folder: Path) -> Path:
    """Return the root of the certificate of the door: the one given, or Caddy's, read from it."""
    if platform.door is not None:
        return platform.door / DOOR_ROOT
    authority = folder / "root.crt"
    _output(read, [*compose, "cp", AUTHORITY, str(authority)])
    return authority


def refused_at(
    read: Read, platform: Platform, email: str, send: Callable[[Platform], Callable[[Path], Send]]
) -> productionipv6.Refuse:
    """Return what has the platform refuse a sign-in, its requests sent to an address."""

    def refuse(compose: list[str], address: str) -> None:
        there = replace(platform, reached=address)
        with tempfile.TemporaryDirectory(prefix="waterfall-production-") as folder:
            sent = send(there)(authority_of(compose, read, there, Path(folder)))
            refuse_sign_in(Browser(sent), there, email)

    return refuse


def check_no_egress(compose: list[str], read: Read, project: str, domain: str) -> None:
    """Fail if a service asked a name outside the platform, naming it and the service."""
    log = _output(read, [*compose, "logs", "--no-color", "--no-log-prefix", SINK])
    found = egress.attempts(log, domain)
    if not found:
        print("  no component asked for a server outside the platform")
        return
    networks = [f"{project}_default", f"{project}_storage"]
    inspected = _output(
        read, ["docker", "network", "inspect", *networks, "--format", "{{json .Containers}}"]
    )
    named = containers_of(inspected)
    said = "; ".join(f"{who(named, attempt.client)} asked for {attempt.name}" for attempt in found)
    message = f"a component tried to leave the network of the platform: {said}"
    raise ProductionError(message)


def who(named: dict[str, str], client: str) -> str:
    """Name the client of a request: a container still on the networks, or a service that ended."""
    if client in named:
        return named[client]
    host = client.rsplit(".", 1)[-1]
    if client.split(".")[2:3] == ["0"] and host.isdigit():
        place = int(host) - FIRST_ENDED
        if 0 <= place < len(ENDED):
            return f"{ENDED[place]} (ended)"
    return client


def containers_of(inspected: str) -> dict[str, str]:
    """Read the containers of the networks inspected, one JSON object a line, by their address."""
    named: dict[str, str] = {}
    for written in inspected.splitlines():
        if not written.strip():
            continue
        containers = cast("dict[str, dict[str, str]]", json.loads(written) or {})
        for container in containers.values():
            address = container.get("IPv4Address", "").partition("/")[0]
            if address:
                named[address] = container.get("Name", address)
    return named


def liveness_command(compose: list[str]) -> list[str]:
    """Return the command that asks the API its liveness probe, inside its container."""
    return [*compose, "exec", "-T", "api", "python", "-c", LIVENESS]


def transport_command(compose: list[str]) -> list[str]:
    """Return the command that tries every server in the clear, inside the container of the API."""
    return [*compose, "exec", "-T", "api", *transport.COMPOSE.command()]


def back_up_and_restore(
    compose: list[str],
    read: Read,
    platform: Platform,
    signed: tuple[Callable[[], Browser], Send],
    restoration: Restoration,
) -> None:
    """Back the platform up by its API, and restore it (``wftools.restoration_trial``)."""
    signed_in, sent = signed
    administrator = Administrator(
        signed_in,
        sent,
        platform.address,
        restoration.client_secret,
        (ProductionError, TrialError, OSError),
    )
    api = Api(compose, restoration.ask)
    probe = probe_of(read, liveness_command(compose))
    RestorationTrial(api, administrator, probe, restoration.clock).run()


class _Reached(http.client.HTTPSConnection):
    """A connection in HTTPS to a name, made at an address: no resolver is asked for the name."""

    def __init__(self, platform: Platform, port: int, tls: ssl.SSLContext) -> None:
        super().__init__(platform.domain, port, context=tls, timeout=TIMEOUT)
        self.reached = platform.reached
        self.tls = tls

    def connect(self) -> None:
        """Connect at the address, and check the certificate for the name."""
        plain = socket.create_connection((self.reached, self.port), self.timeout)
        self.sock = self.tls.wrap_socket(plain, server_hostname=self.host)


def sender(platform: Platform) -> Callable[[Path], Send]:
    """Make the sender of the requests to the platform, trusting the root of its authority alone."""

    def make(authority: Path) -> Send:
        tls = ssl.create_default_context(cafile=str(authority))

        def send(method: str, url: str, body: bytes | None, headers: Mapping[str, str]) -> Answer:
            parts = urlsplit(url)
            if parts.hostname != platform.domain:
                message = f"a page sent away from the platform, to {parts.hostname}"
                raise ProductionError(message)
            if parts.scheme == "https":
                connection: http.client.HTTPConnection = _Reached(
                    platform, parts.port or HTTPS_PORT, tls
                )
            else:
                connection = http.client.HTTPConnection(
                    platform.reached, parts.port or HTTP_PORT, timeout=TIMEOUT
                )
            target = parts.path or "/"
            if parts.query:
                target = f"{target}?{parts.query}"
            sent = dict(headers)
            sent["Host"] = parts.netloc
            try:
                connection.request(method, target, body, sent)
                response = connection.getresponse()
                text = response.read().decode(errors="replace")
                return Answer(response.status, tuple(response.getheaders()), text)
            except (OSError, http.client.HTTPException) as error:
                message = f"{method} {parts.path} did not answer: {error}"
                raise ProductionError(message) from error
            finally:
                connection.close()

        return send

    return make


def platform_of(environment: Mapping[str, str]) -> Platform:
    """Read where the platform is published from the environment the trial is given."""
    domain = environment.get("WATERFALL_DOMAIN") or DOMAIN
    try:
        https_port = int(environment.get("WATERFALL_HTTPS_PORT") or HTTPS_PORT)
        http_port = int(environment.get("WATERFALL_HTTP_PORT") or HTTP_PORT)
    except ValueError as error:
        message = f"a port of the platform is not a number: {error}"
        raise ProductionError(message) from error
    return Platform(domain, https_port, http_port)


def is_address(domain: str) -> bool:
    """Tell whether ``domain`` is an IP address, which Caddyfile.prod ranges with local names."""
    try:
        ipaddress.ip_address(domain)
    except ValueError:
        return False
    return True


def given_door(platform: Platform, folder: Path) -> tuple[Platform, dict[str, str]]:
    """Give the door of a platform under a public name its certificate, in ``folder``.

    Return the platform that knows it, and the setting that gives it to Compose; under a local
    name, the platform as it is and no setting: Caddy makes it.
    """
    if platform.local:
        return platform, {}
    door = door_certificate(folder, platform.domain)
    return replace(platform, door=door), {DOOR: str(door)}


def door_certificate(folder: Path, domain: str) -> Path:
    """Give the door the certificate of ``domain``, in ``folder``, as an operator gives it.

    An authority made for the trial signs it, then its key is removed: the door can present no other
    certificate its root holds. Return the folder of ``WATERFALL_DOOR_DIRECTORY``: ``tls.crt``,
    ``tls.key`` and ``ca.crt``, the root, readable by Caddy and by ``door-authority``.
    """
    if not NAME.fullmatch(domain) or is_address(domain):
        message = f"{domain!r} is no name a certificate is issued for"
        raise ProductionError(message)
    door = folder / "door"
    door.mkdir(mode=0o755)
    extensions = folder / "door.cnf"
    extensions.write_text(EXTENSIONS.format(domain=domain), encoding="utf-8")
    key = folder / "authority.key"
    root = door / DOOR_ROOT
    made = ["openssl", "req", "-x509", "-new", "-config", str(extensions), "-days", "1", "-noenc"]
    made += ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256"]
    signed = ["-CA", str(root), "-CAkey", str(key), "-subj", f"/CN={domain}"]
    try:
        for extension, keyed, written, more in (
            ("authority", key, root, ["-subj", AUTHORITY_SUBJECT]),
            ("door", door / "tls.key", door / "tls.crt", signed),
        ):
            files = ["-keyout", str(keyed), "-out", str(written)]
            done = subprocess.run(
                [*made, "-extensions", extension, *files, *more],
                capture_output=True,
                text=True,
                check=False,
            )
            if done.returncode != 0:
                message = f"openssl made no {extension} certificate: {done.stderr.strip()}"
                raise ProductionError(message)
    finally:
        key.unlink(missing_ok=True)
    return door


def port_settings(platform: Platform) -> dict[str, str]:
    """Return the ports of the door that Compose is told: those it does not publish by default.

    443 and 80 are never written, or the addresses Compose builds would carry them where the
    platform's do not.
    """
    return {
        name: str(port)
        for name, port, default in (
            ("WATERFALL_HTTPS_PORT", platform.https_port, HTTPS_PORT),
            ("WATERFALL_HTTP_PORT", platform.http_port, HTTP_PORT),
        )
        if port != default
    }


def environment_of(
    environment: Mapping[str, str], platform: Platform, pushed: Mapping[str, str]
) -> dict[str, str]:
    """Return the environment Compose starts the platform with: what is given, and the defaults.

    Each image by its digest, as given or as the trial pushed it (``trialregistry.digests_of``).
    """
    email = environment.get("WATERFALL_ADMIN_EMAIL") or ADMIN
    return {
        **environment,
        **port_settings(platform),
        **trialregistry.digests_of(environment, pushed),
        "WATERFALL_DOMAIN": platform.domain,
        "WATERFALL_ADMIN_EMAIL": email,
        "WATERFALL_ACME_EMAIL": environment.get("WATERFALL_ACME_EMAIL") or email,
        "WATERFALL_CURRENCY": environment.get("WATERFALL_CURRENCY") or CURRENCY,
        "WATERFALL_COMPANY_NAME": environment.get("WATERFALL_COMPANY_NAME") or COMPANY_NAME,
        **{
            name: environment.get(name) or CAPACITY
            for name in ("WATERFALL_DATABASE_CAPACITY_BYTES", "WATERFALL_STORAGE_CAPACITY_BYTES")
        },
    }


def main(
    environment: Mapping[str, str] | None = None,
    run: Run | None = None,
    read: Read | None = None,
    send: Callable[[Platform], Callable[[Path], Send]] = sender,
    ask: Ask | None = None,
) -> int:
    """Start the platform, hold it, and remove it; fail naming what it does not do."""
    given = dict(os.environ if environment is None else environment)
    where, tag = "", ""
    try:
        platform = platform_of(given)
        tag = given.get("WATERFALL_IMAGE_TAG") or _head()
        added, pushed = trialregistry.local_images(
            given, tag, run or runner(given), read or reader(given)
        )
        where = added.get("WATERFALL_REGISTRY", "")
        started = environment_of({**given, **added}, platform, pushed)
        with tempfile.TemporaryDirectory(prefix="waterfall-production-") as folder:
            started = {**started, **bounded.environment(started.get(PARENT), Path(folder))}
            platform, door = given_door(platform, Path(folder))
            started = {**started, **door}

            def commands(setting: Mapping[str, str]) -> tuple[Run, Read]:
                return run or runner(setting), read or reader(setting)

            return hold(started, tag, platform, commands, (send, ask))
    except (ProductionError, RegistryError, OSError, subprocess.CalledProcessError) as error:
        print(f"wftools.production: {error}", file=sys.stderr)
        return 1
    finally:
        if where:
            trialregistry.stop(run or runner(given), tags=trialregistry.targets(where, tag))


def choose_ports(started: Mapping[str, str], platform: Platform) -> tuple[dict[str, str], Platform]:
    """Give the door the ports it can bind: a default port the host holds is replaced (#6768).

    Return the environment and the platform that carry them; the choice is written to the journal.
    """
    https_port, http_port = productionport.choose(started)
    chosen = replace(platform, https_port=https_port, http_port=http_port)
    for name, was, now in (
        ("HTTPS", platform.https_port, https_port),
        ("HTTP", platform.http_port, http_port),
    ):
        if was != now:
            print(f"  the host holds {was}: the door publishes {name} on {now}", flush=True)
    return {**started, **port_settings(chosen)}, chosen


def hold(
    started: Mapping[str, str],
    tag: str,
    platform: Platform,
    commands: Callable[[Mapping[str, str]], tuple[Run, Read]],
    extras: tuple[Callable[[Platform], Callable[[Path], Send]], Ask | None],
) -> int:
    """Start the platform on the environment made, hold it, and remove it.

    The ports of the door are chosen here, as late as can be, after the images are built and pushed
    (minutes): ``commands`` makes the functions that run a command on the environment, which
    carries the ports chosen.
    """
    send, ask = extras
    started, platform = choose_ports(started, platform)
    run, read = commands(started)
    restoration = None
    if wanted(started):
        secret = started.get("WATERFALL_FRONT_CLIENT_SECRET", "")
        restoration = Restoration(ask or asker(started), secret)
    project = started.get("WATERFALL_PRODUCTION_PROJECT") or PROJECT
    given = started.get(OVERRIDE)
    compose = compose_command(project, Path(given) if given else None, local=platform.local)
    up = [*compose, "up", "--detach", "--wait", "--quiet-pull"]
    print(f"  the images {tag}, at {platform.address}", flush=True)
    # Who holds 80 and 443 of the host when the door starts: #6768 failed on a held 443.
    ports = (platform.http_port, platform.https_port)
    print(productionport.holders(read, ports), flush=True)
    failed = True
    try:
        if code := run(up):
            # Only now the processes of another user: ``sudo -n`` is not asked of a trial that went.
            print(productionport.holders(read, ports, root=True), flush=True)
            return code
        if parent := started.get(PARENT):
            check_bounded(compose, read, parent)
        email = started["WATERFALL_ADMIN_EMAIL"]
        signed = trial(compose, read, platform, email, send(platform))
        if restoration is None:
            print("  the backup and its restoration are left out (WATERFALL_TRIAL_RESTORATION)")
        else:
            scheduled_backup(compose, read)
            back_up_and_restore(compose, read, platform, signed, restoration)
            restore_test(compose, run, read, project)
        rediscommand.hold_compose(read, compose, started)
        check_no_egress(compose, read, project, platform.domain)
        if productionipv6.wanted(started):
            again = productionipv6.compose_command(project, local=platform.local)
            refuse = refused_at(read, platform, email, send)
            productionipv6.hold(again, compose, run, read, refuse)
        failed = False
    except (ProductionError, TrialError) as error:
        print(f"wftools.production: {error}", file=sys.stderr)
        return 1
    finally:
        if failed:
            run([*compose, "--profile", "install", "logs", "--no-color", "--tail", "200"])
        run([*compose, "--profile", "install", "down", "--volumes"])
    return 0


def _head() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPOSITORY, capture_output=True, text=True, check=True
    ).stdout.strip()


if __name__ == "__main__":
    sys.exit(main())
