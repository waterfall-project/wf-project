# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the trial of the production holds that the public door does not serve.

The console of Keycloak and its realm master, whose administrator holds every realm: Caddy relays
to Keycloak only the realm of the installation and its resources, and answers 404 to every other
path of ``/auth`` (US-5060, ``Caddyfile.prod``). The trial asks for them as they are and in the
spellings a server behind could read as them — a ``;`` or its ``%3B``, repeated slashes, another
case, dots behind a prefix the door admits —, and each must answer 404 at the first request. The
point of metrics, served on a port of its own inside the network, answers 404 too, with the error
of the contract (TFX-09). The metrics of Grafana, which the door relays under /grafana, are turned
off (US-5650): without a session, their paths send to its form. Its health answers 404 (US-5700).
The API is not routed at all (US-5330, WF-ARC-0120): its paths are answered by the front.
``wftools.production`` runs the five; ``wftools.charttrial`` asks the ingress for the same paths,
the console under its own rule.
"""

import json
from typing import TYPE_CHECKING, cast
from urllib.parse import urljoin

from wftools.productionmetrics import ProductionError

if TYPE_CHECKING:
    from wftools.production import Browser, Platform

OK = 200
FOUND = 302
NOT_FOUND = 404
NOT_FOUND_CODE = "NOT_FOUND"
HIDDEN = ("/auth/admin/", "/auth/realms/master/")
"""The console of Keycloak and its realm master, which neither Caddy nor the ingress serves."""
DISGUISED = (
    "/auth/admin",
    "/auth/admin;/",
    "/auth/admin%3B/",
    "/auth/admin;x/master/console/",
    "//auth/admin/",
    "/auth//admin/",
    "/AUTH/ADMIN/",
    "/auth/realms/master",
    "/auth/realms/master;/",
    "/auth/realms/master%3B/",
    "/auth/realms/master;a/.well-known/openid-configuration",
    "//auth/realms/master/",
    "/auth/realms//master/",
    "/auth/realms/MASTER/",
    "/auth/realms/waterfall/..;/master/",
    "/auth/realms/waterfall/%2e%2e/master/",
    "/auth/realms/waterfall/%252e%252e/master/",
    "/auth/resources/..;/admin/master/console/",
    "/auth/resources/..\\admin/",
    "/auth/resources/..%5cadmin/",
    "/auth/resources/%2e%2e%5cadmin/",
    "/auth/resources/.%00./admin",
    "/auth/",
    "/auth/welcome",
    "/auth/js/keycloak.js",
)
"""The same, spelt otherwise or reached from elsewhere in Keycloak (US-5060, PLD-05 of #4481).

Without their final slash; with a ``;`` or its ``%3B``, repeated slashes, another case; behind a
prefix the door admits, with dots a server could resolve — ``..;``, encoded once or twice, beside a
backslash or a NUL; and the root of Keycloak and its welcome page, which lead to the console, and
its adapter, which no sign-in through the front asks for. Caddy answers 404 to each, never Keycloak;
the ingress sends them to the front, or to Keycloak, which refuses each (``wftools.charttrial``)."""
METRICS = ("/metrics", "/api/v1/metrics")
"""The point of metrics of the front, and `getMetrics` under the prefix of the API: the public door
answers 404 to both, the metrics being served on a port of their own inside the network (TFX-09)."""
GRAFANA_METRICS = ("/grafana/metrics", "/grafana/metrics/plugins/prometheus")
"""The metrics of Grafana and those of its plugins, a path of their own, which it serves without a
session unless they are turned off (US-5650, #7497)."""
GRAFANA_LOGIN = "/grafana/login"
"""The form of Grafana, where it sends a request without a session for a page it does not serve."""
GRAFANA_HEALTH = ("/grafana/api/health", "/grafana/api/%68ealth")
"""The health of Grafana, which the healthchecks read inside the network, and a spelling of it that
Grafana decodes: the public door answers 404 to both (US-5700, #7527)."""
API = ("/api/v1/health", "/api/v1/me")
"""Two operations of the contract, which the API answers in JSON without a token, 200 and 401: the
public door sends them to the front, which has no such page (US-5330)."""
FRONT_LOGIN = "/login"


def check_console_answers_not_found(browser: Browser, platform: Platform) -> None:
    """Hold that Caddy answers 404, at the first request, to the console and the realm master.

    As they are and disguised. Not ``wftools.chartconsole.check_console_not_served``, which follows
    the redirection of the front and admits its screen "not found": behind Caddy the front is never
    reached.
    """
    for path in (*HIDDEN, *DISGUISED):
        answer = browser.request("GET", f"{platform.address}{path}")
        if answer.status != NOT_FOUND:
            message = f"{path} answered {answer.status}, not {NOT_FOUND}: it is served"
            raise ProductionError(message)


def _code(body: str) -> object:
    """Return the ``code`` of the error envelope in a body, or None when it is not one."""
    try:
        envelope: object = json.loads(body)
    except ValueError:
        return None
    if not isinstance(envelope, dict):
        return None
    return cast("dict[str, object]", envelope).get("code")


def check_api_hidden(browser: Browser, platform: Platform) -> None:
    """Hold that the front, not the API, answers the paths of the contract at the public door.

    It must be seen to answer, by a page or by sending to its sign-in: a door that relays nothing
    would prove nothing.
    """
    for path in API:
        url = f"{platform.address}{path}"
        answer = browser.request("GET", url)
        location = urljoin(url, answer.header("Location") or "")
        sent = location.partition("?")[0] == f"{platform.address}{FRONT_LOGIN}"
        page = (answer.header("Content-Type") or "").startswith("text/html")
        if not sent and not (page and answer.status in {OK, NOT_FOUND}):
            said = f"{path} answered {answer.status}"
            message = f"{said}, neither a page of the front nor its sign-in"
            raise ProductionError(message)


def check_metrics_hidden(browser: Browser, platform: Platform) -> None:
    """Hold that the public door answers 404 to the point of metrics, at both of its addresses."""
    for path in METRICS:
        answer = browser.request("GET", f"{platform.address}{path}")
        if answer.status != NOT_FOUND:
            message = f"{path} answered {answer.status}, not {NOT_FOUND}: the metrics are served"
            raise ProductionError(message)
        if _code(answer.body) != NOT_FOUND_CODE:
            message = f"{path} answered {NOT_FOUND} without the NOT_FOUND of the contract"
            raise ProductionError(message)


def check_grafana_metrics_hidden(browser: Browser, platform: Platform) -> None:
    """Hold that Grafana, asked through the public door without a session, serves no metrics.

    It must send both paths to its form: another status than 200 would also be that of a Grafana
    that does not answer, which proves nothing.
    """
    form = f"{platform.address}{GRAFANA_LOGIN}"
    for path in GRAFANA_METRICS:
        url = f"{platform.address}{path}"
        answer = browser.request("GET", url)
        location = answer.header("Location")
        sent = None if location is None else urljoin(url, location).partition("?")[0]
        if answer.status != FOUND or sent != form:
            to = "" if location is None else f" to {location}"
            message = f"{path} answered {answer.status}{to}, not {FOUND} to {GRAFANA_LOGIN}"
            raise ProductionError(message)


def check_grafana_health_hidden(browser: Browser, platform: Platform) -> None:
    """Hold that the public door answers 404 to the health of Grafana."""
    for path in GRAFANA_HEALTH:
        answer = browser.request("GET", f"{platform.address}{path}")
        if answer.status != NOT_FOUND:
            message = f"{path} answered {answer.status}, not {NOT_FOUND}: the health is served"
            raise ProductionError(message)
