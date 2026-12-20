# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The door of the production platform: Caddy, and what the trial of the production holds of it.

Caddy is the only door (US-0430): the front at the root, Keycloak under /auth, but its console and
its realm master, which answer 404, and the point of metrics, which the door does not route
(TFX-09). The browser speaks HTTPS alone, sent there from HTTP at the published address, and every
answer carries the headers of Caddy (WF-SEC-0010). What the Caddyfile says is held here, and what
the trial concludes of the door it reaches; the fakes are those of ``test_production``.
"""

import re
from typing import TYPE_CHECKING

import pytest
from test_production import (
    CADDYFILE,
    GIVEN,
    PLATFORM,
    Docker,
    FakePlatform,
    answer,
    environment,
    fixed,
    platform_sender,
    realm_routes,
    services,
)

from wftools import REPOSITORY, production
from wftools.production import Answer, Browser, Platform, ProductionError

if TYPE_CHECKING:
    from collections.abc import Mapping


@pytest.mark.requirement("WF-ARC-0050-A")
def test_caddy_is_the_only_door_and_serves_the_front_at_the_root_and_keycloak_under_auth() -> None:
    published = {name for name, service in services().items() if "ports" in service}
    assert published == {"caddy"}
    assert services()["caddy"]["ports"] == [
        "${WATERFALL_HTTP_PORT:-80}:80",
        "${WATERFALL_HTTPS_PORT:-443}:443",
    ]
    caddyfile = CADDYFILE.read_text(encoding="utf-8")
    assert re.search(r"^\{\$WATERFALL_DOMAIN\} \{$", caddyfile, re.MULTILINE)
    assert "email {$WATERFALL_ACME_EMAIL}" in caddyfile
    assert re.search(r"handle /auth/\* \{\s*reverse_proxy https://keycloak:8443 \{", caddyfile)
    assert re.search(r"handle \{\s*import front\s*\}", caddyfile)


def site(caddyfile: str, address: str) -> str:
    """Return the body of the block of a site of the Caddyfile, without its comments."""
    block = rf"^{re.escape(address)} \{{\n(.*?)^\}}$"
    found = re.search(block, caddyfile, re.MULTILINE | re.DOTALL)
    assert found is not None, address
    return "\n".join(
        line.strip() for line in found.group(1).splitlines() if not line.strip().startswith("#")
    )


@pytest.mark.requirement("WF-SEC-0010-A")
def test_every_answer_in_https_keeps_the_browser_in_https_and_its_pages_to_themselves() -> None:
    # The browser speaks HTTPS alone, and comes back in HTTPS alone (HSTS); the headers of Caddy
    # replace those of the services, on every answer. SAMEORIGIN, not DENY: Keycloak frames its own
    # pages, under /auth. Between the services, the encryption is EP-13's.
    served = site(CADDYFILE.read_text(encoding="utf-8"), "{$WATERFALL_DOMAIN}")
    headers = re.search(r"^header \{\n(.*?)\n\}$", served, re.MULTILINE | re.DOTALL)
    assert headers is not None
    assert headers.group(1).splitlines() == [
        'Strict-Transport-Security "max-age=31536000"',
        "X-Content-Type-Options nosniff",
        "Referrer-Policy strict-origin-when-cross-origin",
        "X-Frame-Options SAMEORIGIN",
        "defer",
    ]
    assert {
        name: value.strip('"')
        for name, _, value in (line.partition(" ") for line in headers.group(1).splitlines()[:-1])
    } == production.SECURITY_HEADERS


@pytest.mark.requirement("WF-SEC-0010-A")
def test_http_sends_to_the_published_address_its_port_included() -> None:
    plain = site(CADDYFILE.read_text(encoding="utf-8"), "http://{$WATERFALL_DOMAIN}")
    assert plain == "redir {$WATERFALL_ADDRESS}{uri} 308"
    caddy = environment("caddy")
    assert caddy["WATERFALL_ADDRESS"] == environment("front")["WATERFALL_FRONT_ADDRESS"]
    assert caddy["WATERFALL_ADDRESS"].endswith("${WATERFALL_HTTPS_PORT:+:${WATERFALL_HTTPS_PORT}}")


def test_the_console_of_keycloak_and_its_realm_master_are_not_served() -> None:
    # Their administrator holds every realm: reached on the machine alone (README.md). The 404 is
    # handled before Keycloak's /auth/*, which would serve them.
    served = site(CADDYFILE.read_text(encoding="utf-8"), "{$WATERFALL_DOMAIN}")
    hidden = "/auth/admin /auth/admin/* /auth/realms/master /auth/realms/master/*"
    assert f"@keycloak-admin path {hidden}" in served
    refused = served.index("handle @keycloak-admin {\nrespond 404\n}")
    assert refused < served.index("handle /auth/* {")
    for path in production.HIDDEN:
        assert any(path.rstrip("/") == kept.removesuffix("/*") for kept in hidden.split()), path


def test_every_route_of_the_front_under_auth_is_served_to_it_or_kept_inside_the_platform() -> None:
    # Keycloak is under /auth, and so are three routes of the front: those the browser opens pass
    # to the front; its back channel, Keycloak's at front-proxy:3443, is not served (#731).
    routes = {path.name for path in (REPOSITORY / "frontend/src/app/auth").iterdir()}
    served = re.search(r"@front path ([^\n]+)", CADDYFILE.read_text(encoding="utf-8"))
    assert served is not None
    assert {path.removeprefix("/auth/") for path in served.group(1).split()} == routes - {
        "backchannel-logout"
    }
    realm = environment("keycloak-realm")
    assert realm["WATERFALL_FRONT_BACKCHANNEL"] == "https://front-proxy:3443"


@pytest.mark.requirement("WF-SEC-0010-A")
def test_http_must_send_to_the_same_page_at_the_published_address() -> None:
    production.check_https_alone(Browser(FakePlatform({}).send), PLATFORM)
    moved = Platform("waterfall.localhost", 44443, 44080)
    sent = FakePlatform({}, address=moved.address)
    production.check_https_alone(Browser(sent.send), moved)

    def clear(_method: str, _url: str, _body: bytes | None, _headers: Mapping[str, str]) -> Answer:
        return answer(200, "the front in clear")

    with pytest.raises(ProductionError, match="HTTP answered 200"):
        production.check_https_alone(Browser(clear), PLATFORM)


def test_a_redirection_to_https_that_leaves_out_the_published_port_fails() -> None:
    # Caddy's own redirection names the port of the container, 443: the browser would knock on a
    # port the machine does not publish.
    moved = Platform("waterfall.localhost", 44443, 44080)
    portless = FakePlatform({}, address="https://waterfall.localhost")
    with pytest.raises(
        ProductionError,
        match=r"to 'https://waterfall.localhost/login', not a redirection to "
        r"https://waterfall.localhost:44443/login",
    ):
        production.check_https_alone(Browser(portless.send), moved)


@pytest.mark.requirement("WF-SEC-0010-A")
def test_an_answer_in_https_carries_hsts_and_the_headers_of_caddy() -> None:
    production.check_security_headers(Browser(FakePlatform(realm_routes()).send), PLATFORM)


@pytest.mark.parametrize(
    ("secured", "said"),
    [
        ({}, "Strict-Transport-Security: None"),
        (
            {**production.SECURITY_HEADERS, "Strict-Transport-Security": "max-age=0"},
            "Strict-Transport-Security: 'max-age=0'",
        ),
        (
            {**production.SECURITY_HEADERS, "X-Frame-Options": "ALLOWALL"},
            "X-Frame-Options: 'ALLOWALL'",
        ),
    ],
    ids=["no-hsts", "hsts-off", "framed"],
)
def test_an_answer_in_https_without_hsts_or_a_header_of_caddy_fails(
    secured: dict[str, str], said: str
) -> None:
    fake = FakePlatform(realm_routes(), secured=secured)
    with pytest.raises(ProductionError, match=f"/login answered {said} in HTTPS"):
        production.check_security_headers(Browser(fake.send), PLATFORM)


def test_the_console_of_keycloak_and_its_realm_master_must_not_be_served() -> None:
    production.check_console_answers_not_found(Browser(FakePlatform({}).send), PLATFORM)
    served = FakePlatform({path: fixed(200) for path in production.HIDDEN})
    with pytest.raises(ProductionError, match="/auth/admin/ answered 200, not 404"):
        production.check_console_answers_not_found(Browser(served.send), PLATFORM)


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_point_of_metrics_must_answer_404_at_both_addresses_of_the_public_door() -> None:
    # US-2870: the metrics are served on a port of their own, which the door does not route.
    production.check_metrics_hidden(Browser(FakePlatform({}).send), PLATFORM)
    served = FakePlatform({"/metrics": fixed(200)})
    with pytest.raises(ProductionError, match="/metrics answered 200, not 404"):
        production.check_metrics_hidden(Browser(served.send), PLATFORM)
    other = FakePlatform({"/api/v1/metrics": fixed(200)})
    with pytest.raises(ProductionError, match="/api/v1/metrics answered 200, not 404"):
        production.check_metrics_hidden(Browser(other.send), PLATFORM)


@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.parametrize(
    "body",
    ["", '{"code":"OTHER"}', "<html><h1>404 NOT_FOUND</h1></html>", '["NOT_FOUND"]'],
    ids=["empty", "other-code", "html-with-the-word", "not-an-object"],
)
def test_a_404_without_the_not_found_code_is_not_the_door_of_the_platform(body: str) -> None:
    bare = FakePlatform({path: fixed(404, body) for path in production.METRICS})
    with pytest.raises(ProductionError, match="without the NOT_FOUND of the contract"):
        production.check_metrics_hidden(Browser(bare.send), PLATFORM)


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_trial_fails_when_the_point_of_metrics_is_served(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    fake = FakePlatform({**realm_routes(), "/metrics": fixed(200), "/api/v1/metrics": fixed(200)})
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 1
    assert "/metrics answered 200, not 404" in capsys.readouterr().err
