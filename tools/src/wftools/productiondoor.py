# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the trial of the production holds that the public door does not serve.

The console of Keycloak and its realm master, whose administrator holds every realm: Caddy relays
to Keycloak only the realm of the installation and its resources, and answers 404 to every other
path of ``/auth`` (US-5060, ``Caddyfile.prod``). The trial asks for them as they are and in the
spellings a server behind could read as them — a ``;`` or its ``%3B``, repeated slashes, another
case, dots behind a prefix the door admits —, and each must answer 404 at the first request. The
point of metrics, served on a port of its own inside the network, answers 404 too, with the error
of the contract (TFX-09). ``wftools.production`` runs both; ``wftools.charttrial`` asks the ingress
for the same paths, under its own rule.
"""

import json
from typing import TYPE_CHECKING, cast

from wftools.productionmetrics import ProductionError

if TYPE_CHECKING:
    from wftools.production import Browser, Platform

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
