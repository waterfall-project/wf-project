# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The Caddyfile of production is adapted by the Caddy of the Compose and routes Grafana.

A directive that Caddy rejects only shows when Caddy starts: the production trial caught
``handle /grafana /grafana/*``, which takes one matcher. The image pinned by compose.prod.yaml
adapts the file, and the configuration it gives sends /grafana and /grafana/... to grafana:3000,
by a route Caddy tries before that of Keycloak, /auth/*, and before the one without matcher, the
front's: a route tried after either would never be reached (#4332). A docker daemon is needed: a
test skips without one, and says so.
"""

import http.client
import json
import re
import shutil
import ssl
import subprocess
import time
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

import pytest
import yaml
from dockerdaemon import answers, mirrored
from test_egress import STARTED_WITHIN, docker
from test_grafanalive import trust

from wftools import REPOSITORY, productiondoor

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = [
    pytest.mark.skipif(not answers(), reason="no docker daemon answers"),
    pytest.mark.unexecuted("skipped where no docker daemon answers"),
]

COMPOSE = REPOSITORY / "deploy" / "compose"
PRODUCTION = COMPOSE / "compose.prod.yaml"
CADDYFILE = COMPOSE / "Caddyfile.prod"
GRAFANA = '"dial": "grafana:3000"'
LOCAL = {
    "WATERFALL_DOMAIN": "localhost",
    "WATERFALL_ADDRESS": "https://localhost",
    "WATERFALL_ACME_EMAIL": "operator@waterfall.test",
    "WATERFALL_DOOR_CERTIFICATE": "",
}
"""The settings of Caddy under a local name, which it certifies from its own authority."""
LOCAL_AUTHORITY = "/data/caddy/pki/authorities/local/root.crt"
NO_OPENSSL = pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl is not installed")
BAD_GATEWAY = 502
DIALLED = re.compile(r"^dial tcp [^ ]+:(\d+): ")
RELAYED_TO = {"8443": "keycloak", "3443": "front"}
"""The port Caddy reaches each server at, as its log of a failed relay names it."""
OTHERS_UNDER_AUTH = (
    "/auth",
    "/auth/backchannel-logout",
    "/auth/backchannel-logout/",
    "//auth/backchannel-logout",
    "/AUTH/backchannel-logout",
    "/auth/realms/waterfall%2fx",
    "/auth/realms/waterfall/x;y",
    "/auth/realms/Waterfall/x",
    "/AUTH/resources/x",
)
"""Paths of /auth that are neither the console, nor the realm master, nor a way to them, and that
Caddy answers 404 to: the root, the back channel of the front, an escaped slash or a ";" under a
prefix of the list, a prefix in another case than Keycloak reads it (US-5060)."""
RELAYED = {
    "/auth/realms/waterfall": "keycloak",
    "/auth/realms/waterfall/": "keycloak",
    "/auth/realms/waterfall/protocol/openid-connect/auth": "keycloak",
    "/auth/realms/waterfall/protocol/openid-connect/auth?redirect_uri=https%3A%2F%2Fa%2Fb%3Bc": (
        "keycloak"
    ),
    "/auth/realms/waterfall/login-actions/action-token": "keycloak",
    "/auth/resources": "keycloak",
    "/auth/resources/v1/login/waterfall/css/waterfall.css": "keycloak",
    "/auth/callback": "front",
    "/auth/sign-out": "front",
    "/login": "front",
    "/authentic": "front",
}
KEYCLOAK = '"dial": "keycloak:8443"'
HEALTH_OF_GRAFANA = (
    *productiondoor.GRAFANA_HEALTH,
    "/grafana/api/health?x=1",
    "/grafana/%61pi/health",
    "/%67rafana/api/health",
    "/grafana%2Fapi%2Fhealth",
    "/grafana/api%2fhealth",
    "/GRAFANA/API/HEALTH",
    "//grafana/api/health",
    "/grafana//api//health",
    "/grafana/./api/health",
    "/grafana/public/../api/health",
)
"""Spellings of the health of Grafana that it answers, or that Caddy resolves to it (US-5700)."""


def caddy_image() -> str:
    """Give the image of Caddy the Compose of production pins, as Compose pulls it."""
    services = yaml.safe_load(PRODUCTION.read_text(encoding="utf-8"))["services"]
    return mirrored(str(services["caddy"]["image"]))


def adapted(caddyfile: Path = CADDYFILE, door_setting: str | None = None) -> dict[str, Any]:
    """Adapt the Caddyfile of production with the image of the Compose.

    ``door_setting`` is WATERFALL_PUBLIC_DOOR, not given by default.
    """
    image = caddy_image()
    done = subprocess.run(
        [
            *("docker", "run", "--rm"),
            *("--env", "WATERFALL_DOMAIN=waterfall.test"),
            *("--env", "WATERFALL_ADDRESS=https://waterfall.test"),
            *("--env", "WATERFALL_ACME_EMAIL=operator@waterfall.test"),
            *(() if door_setting is None else ("--env", f"WATERFALL_PUBLIC_DOOR={door_setting}")),
            *("--volume", f"{caddyfile.resolve()}:/etc/caddy/Caddyfile.prod:ro"),
            image,
            *("caddy", "adapt", "--config", "/etc/caddy/Caddyfile.prod"),
            *("--adapter", "caddyfile"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return dict(json.loads(done.stdout))


def routes(node: object) -> Iterator[dict[str, Any]]:
    """Every route of the configuration that matches a path, at any depth."""
    if isinstance(node, dict):
        found = cast("dict[str, Any]", node)
        if "match" in found and "handle" in found:
            yield found
        for value in found.values():
            yield from routes(value)
    elif isinstance(node, list):
        for item in cast("list[Any]", node):
            yield from routes(item)


def lists(node: object) -> Iterator[list[dict[str, Any]]]:
    """Every list of routes of the configuration, at any depth, in the order Caddy tries them."""
    if isinstance(node, dict):
        found = cast("dict[str, Any]", node)
        for key, value in found.items():
            if key == "routes" and isinstance(value, list):
                yield cast("list[dict[str, Any]]", value)
            yield from lists(cast("object", value))
    elif isinstance(node, list):
        for item in cast("list[Any]", node):
            yield from lists(item)


def paths(route: dict[str, Any]) -> set[str]:
    return {path for match in route.get("match", []) for path in match.get("path", [])}


def route_text(route: dict[str, Any]) -> str:
    """Give what a route does, as Caddy reads it."""
    return json.dumps(route.get("handle"), sort_keys=True)


def sends_to_grafana(route: dict[str, Any]) -> bool:
    """Tell a route that matches a path and reaches grafana:3000; not the site that holds it."""
    return bool(paths(route)) and GRAFANA in route_text(route)


@pytest.mark.story("US-2880")
def test_the_caddyfile_of_production_is_adapted_and_sends_grafana_to_its_service() -> None:
    """Proper to US-2880: /grafana and /grafana/... reach grafana:3000 in the adapted file."""
    sent = {path for route in routes(adapted()) if sends_to_grafana(route) for path in paths(route)}
    assert {"/grafana", "/grafana/*"} <= sent


def dialled(node: object) -> set[str]:
    """Every server the configuration reaches, at any depth, by its name and its port."""
    if isinstance(node, list):
        return set[str]().union(*map(dialled, cast("list[object]", node)))
    if not isinstance(node, dict):
        return set()
    found = cast("dict[str, object]", node)
    here = {str(found["dial"])} if "dial" in found else set[str]()
    return here.union(*map(dialled, found.values()))


@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.story("US-5330")
def test_the_caddyfile_of_production_reaches_no_server_but_the_front_keycloak_and_grafana() -> None:
    # « Le service ne répond pas par l’entrée publique. »: in the file as Caddy adapts it, whatever
    # directive a route is written with, no route reaches the API.
    assert dialled(adapted()) == {"front-proxy:3443", "keycloak:8443", "grafana:3000"}


@pytest.mark.story("US-2880")
def test_the_route_of_grafana_is_tried_before_that_of_keycloak_and_that_of_the_front() -> None:
    """Proper to US-2880: Caddy tries Grafana before Keycloak and before the route without matcher.

    The last route without matcher is the front's, which takes every path left: the first route
    without matcher only sets the headers of every answer, and lets the others be tried.
    """
    (siblings,) = [found for found in lists(adapted()) if any(map(sends_to_grafana, found))]
    rank = {
        "grafana": next(i for i, route in enumerate(siblings) if sends_to_grafana(route)),
        "keycloak": next(i for i, route in enumerate(siblings) if KEYCLOAK in route_text(route)),
        "front": max(i for i, route in enumerate(siblings) if "match" not in route),
    }
    assert rank["grafana"] < rank["keycloak"] < rank["front"], rank


@pytest.fixture(scope="module")
def door(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Door]:
    """Start Caddy as an installation without a public account does."""
    yield from started_door(tmp_path_factory, {})


@pytest.fixture(scope="module")
def shared_door(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Door]:
    """Start Caddy as an installation that names a public account does."""
    yield from started_door(tmp_path_factory, {"WATERFALL_PUBLIC_DOOR": "shared"})


def started_door(
    tmp_path_factory: pytest.TempPathFactory, settings: dict[str, str]
) -> Iterator[Door]:
    """Start Caddy on the Caddyfile of production under a local name, its servers absent.

    Every server behind it is named at the loopback of its container, where none answers: a path
    Caddy relays fails there, on the port of the one it was relayed to, which its log says.
    """
    name = f"waterfall-door-us5060-{uuid.uuid4().hex[:8]}"
    started = docker(
        *("run", "--detach", "--name", name),
        *(f"--env={key}={value}" for key, value in {**LOCAL, **settings}.items()),
        *("--volume", f"{CADDYFILE.resolve()}:/etc/caddy/Caddyfile.prod:ro"),
        *("--volume", f"{trust(tmp_path_factory.mktemp('trust'))}:/trust:ro"),
        *(f"--add-host={server}:127.0.0.1" for server in ("front-proxy", "keycloak", "grafana")),
        *("--publish", "127.0.0.1::443"),
        caddy_image(),
        *("caddy", "run", "--config", "/etc/caddy/Caddyfile.prod", "--adapter", "caddyfile"),
    )
    try:
        assert started.returncode == 0, started.stderr
        deadline = time.monotonic() + STARTED_WITHIN
        while "serving initial configuration" not in docker("logs", name).stderr:
            assert time.monotonic() < deadline, docker("logs", name).stderr
            time.sleep(0.5)
        authority = tmp_path_factory.mktemp("authority") / "root.crt"
        assert docker("cp", f"{name}:{LOCAL_AUTHORITY}", str(authority)).returncode == 0
        port = int(docker("port", name, "443/tcp").stdout.split(":")[-1])
        yield Door(name, port, ssl.create_default_context(cafile=authority))
    finally:
        docker("rm", "--force", name)


@dataclass(frozen=True, slots=True)
class Door:
    """Caddy started: its container, its port of HTTPS on the loopback, the trust of its root."""

    name: str
    port: int
    tls: ssl.SSLContext

    def reached(self, paths: tuple[str, ...], method: str = "GET") -> dict[str, str]:
        """Ask for each path as it is spelt; give who answered: the door, Keycloak or the front."""
        statuses: dict[str, int] = {}
        for path in paths:
            connection = http.client.HTTPSConnection("localhost", self.port, context=self.tls)
            try:
                connection.request(method, path)
                statuses[path] = connection.getresponse().status
            finally:
                connection.close()
        relayed = {
            entry["request"]["uri"]: RELAYED_TO.get(dialled.group(1), "elsewhere")
            for entry in map(json.loads, docker("logs", self.name).stderr.splitlines())
            if entry.get("status") == BAD_GATEWAY
            and (dialled := DIALLED.search(str(entry.get("msg"))))
        }
        return {
            path: relayed.get(path, "unknown") if status == BAD_GATEWAY else f"door {status}"
            for path, status in statuses.items()
        }


@NO_OPENSSL
@pytest.mark.story("US-5060")
@pytest.mark.unexecuted("skipped where no docker daemon answers, or openssl is not installed")
def test_caddy_relays_to_keycloak_its_realm_and_resources_alone_however_a_path_is_spelt(
    door: Door,
) -> None:
    """Proper to US-5060: only the realm of the installation and its resources reach Keycloak.

    « tout autre chemin de /auth/ répond 404 » : the console and the realm master, as they are and
    in every spelling the trial of the production asks for — a backslash, a NUL or an escape behind
    a prefix of the list included —, the back channel of the front however spelt, and the root of
    Keycloak are answered 404 by Caddy itself; the realm and its resources, bare too, as the ingress
    admits them, a query escaped as it may be, and the routes of the front are relayed, each to its
    own server.
    """
    refused = (*productiondoor.HIDDEN, *productiondoor.DISGUISED, *OTHERS_UNDER_AUTH)
    assert door.reached(refused) == dict.fromkeys(refused, "door 404")
    assert door.reached(tuple(RELAYED)) == RELAYED


@NO_OPENSSL
@pytest.mark.story("US-5700")
@pytest.mark.unexecuted("skipped where no docker daemon answers, or openssl is not installed")
def test_caddy_answers_404_to_the_health_of_grafana_however_it_is_spelt(door: Door) -> None:
    """#7527: « /grafana/api/health ne répond pas à travers la porte », the rest of Grafana does.

    A path Caddy relays to the Grafana of this test, which answers nothing, is a 502; its own 404 is
    the health kept from it.
    """
    assert door.reached(HEALTH_OF_GRAFANA) == dict.fromkeys(HEALTH_OF_GRAFANA, "door 404")
    relayed = door.reached(("/grafana/login", "/grafana/api/user"))
    assert all(who != "door 404" for who in relayed.values()), relayed


AUTHORIZATION = "/auth/realms/waterfall/protocol/openid-connect/auth"
EMAILED_LINK = "/auth/realms/waterfall/login-actions/action-token?key=a.b.c&client_id=account"
CHANGES_OF_AN_ACCOUNT = (
    "/auth/realms/waterfall/account",
    "/auth/realms/waterfall/account/",
    "/auth/realms/waterfall/account/sessions/devices",
    "/auth/realms/waterfall/x/../account",
    "/auth/realms//waterfall/account",
    f"{AUTHORIZATION}?client_id=account&kc_action=UPDATE_PASSWORD",
    f"{AUTHORIZATION}?kc_action=CONFIGURE_TOTP&client_id=account",
    f"{AUTHORIZATION}?client_id=account&kc%5Faction=UPDATE_PASSWORD",
    f"{AUTHORIZATION}?%6b%63%5f%61%63%74%69%6F%6E=delete_account",
    f"{AUTHORIZATION}?client_id=account;kc_action=UPDATE_PASSWORD",
    f"{AUTHORIZATION}?x=%zz&kc_action=UPDATE_PASSWORD",
    "/auth/realms/waterfall/login-actions/authenticate?kc_action=UPDATE_PASSWORD",
    "/auth/callback?kc_action=UPDATE_PASSWORD",
    f"{AUTHORIZATION}?client_id=account&request=eyJ.eyJ.",
    f"{AUTHORIZATION}?client_id=account&request%5Furi=urn%3Ax",
)
"""What changes an account at Keycloak: its console, and an action asked of a sign-in."""
POSTED_AUTHORIZATIONS = (
    AUTHORIZATION,
    f"{AUTHORIZATION}/",
    "/auth/realms/waterfall/protocol/openid-connect/registrations",
    "/auth/realms/waterfall/protocol/openid-connect/forgot-credentials",
)
STILL_RELAYED = (
    f"{AUTHORIZATION}?client_id=front&response_type=code&state=kc_action&nonce=request",
    EMAILED_LINK,
    "/auth/realms/waterfall/login-actions/required-action?execution=UPDATE_PASSWORD",
    "/auth/realms/waterfall/accounts",
)
"""What a sign-in and the link of a password take, which a public account leaves as it was."""
POSTED_STILL = (
    "/auth/realms/waterfall/protocol/openid-connect/token",
    "/auth/realms/waterfall/login-actions/authenticate?session_code=a",
    "/auth/realms/waterfall/login-actions/required-action?execution=UPDATE_PASSWORD",
)


@NO_OPENSSL
@pytest.mark.story("US-5060")
@pytest.mark.unexecuted("skipped where no docker daemon answers, or openssl is not installed")
def test_a_door_of_a_public_account_refuses_every_change_of_an_account_at_keycloak(
    shared_door: Door,
) -> None:
    assert shared_door.reached(CHANGES_OF_AN_ACCOUNT) == dict.fromkeys(
        CHANGES_OF_AN_ACCOUNT, "door 404"
    )
    posted = shared_door.reached(POSTED_AUTHORIZATIONS, "POST")
    assert posted == dict.fromkeys(POSTED_AUTHORIZATIONS, "door 404")


@NO_OPENSSL
@pytest.mark.story("US-5060")
@pytest.mark.unexecuted("skipped where no docker daemon answers, or openssl is not installed")
def test_a_door_of_a_public_account_still_relays_the_sign_in_and_the_links_of_a_password(
    shared_door: Door,
) -> None:
    assert shared_door.reached(STILL_RELAYED) == dict.fromkeys(STILL_RELAYED, "keycloak")
    posted = shared_door.reached(POSTED_STILL, "POST")
    assert posted == dict.fromkeys(POSTED_STILL, "keycloak")
    assert shared_door.reached(tuple(RELAYED)) == RELAYED


@NO_OPENSSL
@pytest.mark.story("US-5060")
@pytest.mark.unexecuted("skipped where no docker daemon answers, or openssl is not installed")
def test_a_door_without_a_public_account_relays_what_changes_an_account(door: Door) -> None:
    changes = tuple(p for p in CHANGES_OF_AN_ACCOUNT if ".." not in p and "//" not in p)
    front = "/auth/callback?kc_action=UPDATE_PASSWORD"
    expected = {path: "front" if path == front else "keycloak" for path in changes}
    assert door.reached(changes) == expected
    posted = door.reached(POSTED_AUTHORIZATIONS, "POST")
    assert posted == dict.fromkeys(POSTED_AUTHORIZATIONS, "keycloak")


@pytest.mark.story("US-5060")
def test_without_a_public_account_the_caddyfile_is_as_if_it_said_nothing_of_it(
    tmp_path: Path,
) -> None:
    line = "\timport public-account-{$WATERFALL_PUBLIC_DOOR}\n"
    text = CADDYFILE.read_text(encoding="utf-8")
    assert text.count(line) == 1
    silent = tmp_path / "Caddyfile.prod"
    silent.write_text(text.replace(line, ""), encoding="utf-8")
    without = adapted(silent)
    assert adapted() == adapted(door_setting="") == without
    assert adapted(door_setting="shared") != without
