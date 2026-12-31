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
import yaml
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

from wftools import REPOSITORY, production, productiondoor
from wftools.production import Answer, Browser, Platform, ProductionError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from test_production import Route

REALM = REPOSITORY / "deploy" / "keycloak" / "realm" / "waterfall.yaml"
ADMITTED = ("/auth/realms/waterfall", "/auth/resources")
"""What Caddy relays to Keycloak: the realm of the installation, and what its pages load."""
ADMISSION = [
    r"path_regexp ^/auth/(realms/waterfall|resources)(/[A-Za-z0-9._~/-]*)?$",
    r'expression `{http.request.uri}.matches("^/auth/[A-Za-z0-9._~/-]*([?].*)?$")`',
]
"""The list of admission, held on the path decoded and resolved, then on the path sent."""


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
    assert re.search(r"handle @keycloak \{\s*reverse_proxy https://keycloak:8443 \{", caddyfile)
    assert re.search(r"handle \{\s*import front\s*\}", caddyfile)


@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.story("US-5330")
def test_the_public_door_routes_no_path_to_the_api() -> None:
    # « Le service ne répond pas par l’entrée publique. » : the servers Caddy relays to, read in the
    # file, which test_caddyfile.py reads again as Caddy adapts it, where a docker daemon answers.
    directives = [
        line.split()
        for line in CADDYFILE.read_text(encoding="utf-8").splitlines()
        if not line.lstrip().startswith("#")
    ]
    relayed = {words[1] for words in directives if words and words[0] == "reverse_proxy"}
    assert relayed == {"https://front-proxy:3443", "https://grafana:3000", "https://keycloak:8443"}


@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.story("US-5330")
@pytest.mark.parametrize("path", productiondoor.API)
@pytest.mark.parametrize(
    ("served", "refused"),
    [
        (fixed(307, Location="/login?from=x"), False),
        (fixed(404, "<html>", Content_Type="text/html; charset=utf-8"), False),
        (fixed(200, "<html>", Content_Type="text/html; charset=utf-8"), False),
        (fixed(200, '{"status":"ok"}', Content_Type="application/json"), True),
        (fixed(401, "{}", Content_Type="application/problem+json"), True),
        (fixed(502), True),
        (fixed(307, Location="https://elsewhere.test/login"), True),
    ],
    ids=["sign-in", "not-found", "page", "liveness", "no-session", "nobody", "elsewhere"],
)
def test_the_front_must_answer_the_paths_of_the_api_at_the_public_door(
    path: str, served: Route, refused: bool
) -> None:
    routes = {**dict.fromkeys(productiondoor.API, fixed(307, Location="/login")), path: served}
    browser = Browser(FakePlatform(routes).send)
    if refused:
        with pytest.raises(ProductionError, match=f"{path} answered .*, neither a page of the"):
            productiondoor.check_api_hidden(browser, PLATFORM)
    else:
        productiondoor.check_api_hidden(browser, PLATFORM)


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


@pytest.mark.story("US-5060")
def test_caddy_relays_to_keycloak_the_realm_of_the_installation_and_its_resources_alone() -> None:
    # « Caddy et l'ingress ne relaient à Keycloak que les chemins du royaume de l'installation et de
    # ses ressources ; tout autre chemin de /auth/ répond 404 » : one route reaches Keycloak, by the
    # list of admission, the path decoded and resolved under a prefix of the list, the path sent in
    # a set of characters no server reads otherwise (test_caddyfile.py tries them on Caddy); every
    # other path of /auth is answered 404 after it, before the front takes what is left.
    served = site(CADDYFILE.read_text(encoding="utf-8"), "{$WATERFALL_DOMAIN}")
    admitted = re.search(r"^@keycloak \{\n(.*?)\n\}$", served, re.MULTILINE | re.DOTALL)
    assert admitted is not None, "Caddyfile.prod: the site holds no `@keycloak { … }` matcher block"
    assert admitted.group(1).splitlines() == ADMISSION, (
        "Caddyfile.prod, matcher @keycloak: expected the two lines of ADMISSION (path_regexp "
        "^/auth/(realms/waterfall|resources)(/[A-Za-z0-9._~/-]*)?$, then the expression on "
        "{http.request.uri}); change the matcher, or ADMISSION with it"
    )
    prefixes = re.search(r"\^/auth/\(([^)]*)\)", ADMISSION[0])
    assert prefixes is not None, "ADMISSION[0] no longer reads `^/auth/(prefix|prefix)`: fix it"
    assert tuple(f"/auth/{prefix}" for prefix in prefixes.group(1).split("|")) == ADMITTED, (
        "Caddyfile.prod, matcher @keycloak, path_regexp: the prefixes must be "
        "(realms/waterfall|resources), the realm and the resources of the theme"
    )
    assert served.count("reverse_proxy https://keycloak:8443") == 1
    assert re.search(
        r"^handle @keycloak \{\nreverse_proxy https://keycloak:8443 \{$", served, re.MULTILINE
    )
    assert "@auth path /auth /auth/*" in served
    refused = served.index("handle @auth {\nrespond 404\n}")
    assert served.index("handle @keycloak {") < refused < served.index("handle {\nimport front\n}")
    # The realm of the installation is the one the image applies.
    realm = yaml.safe_load(REALM.read_text(encoding="utf-8"))["realm"]
    assert ADMITTED[0] == f"/auth/realms/{realm}"


@pytest.mark.story("US-5060")
def test_every_resource_of_the_theme_falls_in_the_characters_the_caddyfile_admits() -> None:
    # « Caddy et l'ingress ne relaient à Keycloak que les chemins du royaume de l'installation et
    # de ses ressources » : a file of the theme whose name holds a character outside the admitted
    # set would be answered 404 at /auth/resources/…, the sign-in page broken. The set is read
    # from the expression of @keycloak in Caddyfile.prod, not copied here.
    served = site(CADDYFILE.read_text(encoding="utf-8"), "{$WATERFALL_DOMAIN}")
    chars = re.search(r'matches\("\^/auth/(\[[^\]]+\])\*', served)
    assert chars is not None, (
        "Caddyfile.prod, matcher @keycloak: the expression must read "
        '`.matches("^/auth/[…]*([?].*)?$")`; the test reads the admitted characters there'
    )
    admitted = re.compile(f"^{chars.group(1)}+$")
    themes = REPOSITORY / "deploy" / "keycloak" / "themes"
    files = [path for path in themes.glob("*/*/resources/**/*") if path.is_file()]
    assert files, "deploy/keycloak/themes holds no resource: the test looks at the wrong place"
    for path in files:
        relative = "/".join(path.relative_to(themes).parts)
        assert admitted.match(relative), (
            f"{relative}: a character outside {chars.group(1)}, the set @keycloak admits in "
            "Caddyfile.prod; rename the file, or widen the matcher on purpose"
        )


@pytest.mark.story("US-5060")
def test_each_prefix_relayed_to_keycloak_is_named_with_the_sign_in_that_asks_for_it() -> None:
    # « Un préfixe ne s'ajoute à la liste que si un parcours de connexion le demande, et il est
    # nommé » : each, in the list that comments the route, with what a sign-in takes there.
    comments = [
        line.strip().removeprefix("# - ")
        for line in CADDYFILE.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("# - /auth/")
    ]
    named = {comment.partition(", ")[0]: comment.partition(", ")[2] for comment in comments}
    assert set(named) == {f"{prefix}/" for prefix in ADMITTED}
    assert all(named.values()), named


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
    productiondoor.check_console_answers_not_found(Browser(FakePlatform({}).send), PLATFORM)
    served = FakePlatform({path: fixed(200) for path in productiondoor.HIDDEN})
    with pytest.raises(ProductionError, match="/auth/admin/ answered 200, not 404"):
        productiondoor.check_console_answers_not_found(Browser(served.send), PLATFORM)


@pytest.mark.story("US-5060")
@pytest.mark.parametrize("path", productiondoor.DISGUISED)
@pytest.mark.parametrize("status", [200, 400])
def test_the_console_or_the_realm_master_disguised_must_answer_404_too(
    path: str, status: int
) -> None:
    # « l'essai de production le constate sur la console, le royaume master et leurs variantes » :
    # a spelling Caddy relays fails the trial, and names it — Keycloak served, or refused it itself
    # (400): either way, the door did not answer.
    relayed = FakePlatform({path: fixed(status)})
    with pytest.raises(ProductionError, match=f"^{re.escape(path)} answered {status}, not 404"):
        productiondoor.check_console_answers_not_found(Browser(relayed.send), PLATFORM)


@pytest.mark.story("US-5060")
def test_the_trial_asks_for_the_console_and_the_realm_master_in_each_spelling_named() -> None:
    # « leurs variantes — ;, %3B, //, casse » : each of the two, in each, as the request sends it.
    for hidden in productiondoor.HIDDEN:
        segment = hidden.rstrip("/").rpartition("/")[2]
        spelt = [path for path in productiondoor.DISGUISED if segment in path.lower()]
        assert any(f"{segment};" in path for path in spelt), hidden
        assert any(f"{segment}%3B" in path for path in spelt), hidden
        assert any("//" in path for path in spelt), hidden
        assert any(path.lower() == hidden and path != hidden for path in spelt), hidden
    # And behind the prefixes the door admits, where a server could read "..;" or "%2e%2e" as "..".
    behind = [
        path
        for path in productiondoor.DISGUISED
        if path.startswith(("/auth/realms/w", "/auth/res"))
    ]
    parts = {part for path in behind for part in path.split("/")}
    assert {"..;", "%2e%2e", "%252e%252e", "..\\admin", "..%5cadmin", ".%00."} <= parts
    # And bare, with the root of Keycloak and its welcome page, which lead to the console (m6).
    assert {"/auth/admin", "/auth/realms/master", "/auth/", "/auth/welcome"} <= set(
        productiondoor.DISGUISED
    )


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_point_of_metrics_must_answer_404_at_both_addresses_of_the_public_door() -> None:
    # US-2870: the metrics are served on a port of their own, which the door does not route.
    productiondoor.check_metrics_hidden(Browser(FakePlatform({}).send), PLATFORM)
    served = FakePlatform({"/metrics": fixed(200)})
    with pytest.raises(ProductionError, match="/metrics answered 200, not 404"):
        productiondoor.check_metrics_hidden(Browser(served.send), PLATFORM)
    other = FakePlatform({"/api/v1/metrics": fixed(200)})
    with pytest.raises(ProductionError, match="/api/v1/metrics answered 200, not 404"):
        productiondoor.check_metrics_hidden(Browser(other.send), PLATFORM)


@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.parametrize(
    "body",
    ["", '{"code":"OTHER"}', "<html><h1>404 NOT_FOUND</h1></html>", '["NOT_FOUND"]'],
    ids=["empty", "other-code", "html-with-the-word", "not-an-object"],
)
def test_a_404_without_the_not_found_code_is_not_the_door_of_the_platform(body: str) -> None:
    bare = FakePlatform({path: fixed(404, body) for path in productiondoor.METRICS})
    with pytest.raises(ProductionError, match="without the NOT_FOUND of the contract"):
        productiondoor.check_metrics_hidden(Browser(bare.send), PLATFORM)


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_trial_fails_when_the_point_of_metrics_is_served(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    fake = FakePlatform({**realm_routes(), "/metrics": fixed(200), "/api/v1/metrics": fixed(200)})
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 1
    assert "/metrics answered 200, not 404" in capsys.readouterr().err


@pytest.mark.story("US-5650")
@pytest.mark.parametrize("path", productiondoor.GRAFANA_METRICS)
@pytest.mark.parametrize(
    ("served", "said"),
    [
        (fixed(200, "grafana_build_info 1"), "answered 200, not 302"),
        (fixed(302, Location="/sign-in"), "answered 302 to /sign-in, not 302"),
        (fixed(302, Location="https://elsewhere.test/grafana/login"), "elsewhere.test"),
        (fixed(302), "answered 302, not 302"),
        (fixed(502), "answered 502, not 302"),
    ],
    ids=["served", "sent-elsewhere", "sent-to-another-host", "sent-nowhere", "grafana-down"],
)
def test_the_metrics_of_grafana_must_send_to_its_form_through_the_public_door(
    path: str, served: Route, said: str
) -> None:
    # #7497: « un essai sur la plateforme, en TLS, lit autre chose que 200 »; 302 to the form, and
    # nothing else, since a Grafana that does not answer serves no metrics either.
    fake = FakePlatform({path: served})
    with pytest.raises(ProductionError, match=re.escape(said)):
        productiondoor.check_grafana_metrics_hidden(Browser(fake.send), PLATFORM)


@pytest.mark.story("US-5650")
@pytest.mark.parametrize(
    "location",
    [
        productiondoor.GRAFANA_LOGIN,
        "/grafana/login?redirectTo=%2Fmetrics",
        f"{PLATFORM.address}/grafana/login",
    ],
)
def test_the_metrics_of_grafana_that_send_to_its_form_are_hidden(location: str) -> None:
    routes: dict[str, Route] = {
        path: fixed(302, Location=location) for path in productiondoor.GRAFANA_METRICS
    }
    productiondoor.check_grafana_metrics_hidden(Browser(FakePlatform(routes).send), PLATFORM)


@pytest.mark.story("US-5650")
def test_the_trial_fails_when_the_metrics_of_grafana_are_served(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    fake = FakePlatform({**realm_routes(), "/grafana/metrics": fixed(200)})
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 1
    assert "/grafana/metrics answered 200, not 302" in capsys.readouterr().err


@pytest.mark.story("US-5700")
@pytest.mark.parametrize("path", productiondoor.GRAFANA_HEALTH)
@pytest.mark.parametrize("status", [200, 401, 502], ids=["served", "relayed", "grafana-down"])
def test_the_health_of_grafana_must_answer_404_through_the_public_door(
    path: str, status: int
) -> None:
    # #7527: « /grafana/api/health ne répond pas à travers la porte »: 404, and nothing else, since
    # a 401 would be Grafana asked, and a 502 a door that relays it.
    routes: dict[str, Route] = {each: fixed(404) for each in productiondoor.GRAFANA_HEALTH}
    productiondoor.check_grafana_health_hidden(Browser(FakePlatform(routes).send), PLATFORM)
    fake = FakePlatform({**routes, path: fixed(status)})
    with pytest.raises(ProductionError, match=re.escape(f"{path} answered {status}, not 404")):
        productiondoor.check_grafana_health_hidden(Browser(fake.send), PLATFORM)


@pytest.mark.story("US-5700")
def test_the_trial_fails_when_the_health_of_grafana_is_served(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    fake = FakePlatform({**realm_routes(), "/grafana/api/health": fixed(200)})
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 1
    assert "/grafana/api/health answered 200, not 404" in capsys.readouterr().err
