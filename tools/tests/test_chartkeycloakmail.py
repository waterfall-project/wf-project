# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The mail server of the realm in the chart, ``keycloak.smtp`` (US-5620).

Both applications of the realm — the Job after each installation and upgrade, and the one beside the
service of the restoration — read it under the names of the Compose, its password from the Secret of
the platform. Selected by the marker ``chart`` (``make test-chart``): they need Helm.
"""

from typing import Any

import pytest
from test_chart import Objects, containers, environment, of_kind, rendered

pytestmark = [pytest.mark.chart, pytest.mark.story("US-5620")]

PREFIX = "WATERFALL_KEYCLOAK_SMTP_"
KEY = f"{PREFIX}PASSWORD"


def given(objects: Objects) -> list[dict[str, Any]]:
    """Return the variables of the mail server of each application of the realm."""
    applying = (of_kind(objects, "Job")["realm"], of_kind(objects, "Deployment")["restore"])
    return [
        {
            name.removeprefix(PREFIX): value
            for name, value in environment(container).items()
            if name.startswith(PREFIX)
        }
        for item in applying
        for container in containers(item)
        if container["name"] == "realm"
    ]


def secret(objects: Objects) -> dict[str, Any]:
    """Return the Secret of the platform."""
    return of_kind(objects, "Secret")["secrets"]


def test_both_applications_of_the_realm_read_the_mail_server_of_the_values() -> None:
    objects = rendered()
    password = {
        "secretKeyRef": {"name": secret(objects)["metadata"]["name"], "key": KEY, "optional": True}
    }
    none = {"HOST": "", "FROM": "", "REQUIRE_TLS": "true", "USER": "", "PASSWORD": password}
    assert given(objects) == [none, none]
    smtp = {"host": "smtp.example.test:25", "from": "w@example.test", "requireTls": False}
    named = {
        "HOST": "smtp.example.test:25",
        "FROM": "w@example.test",
        "REQUIRE_TLS": "false",
        "USER": "relay",
        "PASSWORD": password,
    }
    served = rendered({"keycloak": {"smtp": {**smtp, "user": "relay"}}})
    assert given(served) == [named, named]


def test_the_password_is_a_key_of_the_secret_of_the_platform_that_nothing_requires() -> None:
    assert KEY not in secret(rendered())["stringData"]
    objects = rendered({"secrets": {"values": {KEY: "from-the-values"}}})
    assert secret(objects)["stringData"][KEY] == "from-the-values"
