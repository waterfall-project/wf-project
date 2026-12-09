# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The trial of the production holds that Keycloak counts the sign-ins (US-4410).

Keycloak is built with the metrics of the events of the users: after the first administrator has
set their password, the trial tries a wrong one, which Keycloak refuses and the front opens no
session for, then signs in; it reads the metrics of Keycloak where Prometheus collects them, on the
network of its interface of management, and holds that ``keycloak_user_events_total`` counts a
refused sign-in and a successful one of the realm waterfall. The fakes are those of
``test_production``.
"""

import pytest
from test_production import (
    ADDRESS,
    EMAIL,
    EVENTS,
    GIVEN,
    PLATFORM,
    Docker,
    FakePlatform,
    fixed,
    platform_sender,
    realm_routes,
)

from wftools import production
from wftools.production import Browser, ProductionError

pytestmark = [pytest.mark.story("US-4410")]


def test_a_wrong_password_is_refused_and_opens_no_session() -> None:
    platform = FakePlatform(realm_routes())
    production.refuse_sign_in(Browser(platform.send), PLATFORM, EMAIL)
    posted = [path for method, path, _ in platform.requests if method == "POST"]
    assert posted == ["/auth/realms/waterfall/authenticate"]
    # Keycloak that takes any password lets the wrong one in: the trial says it.
    lax = {
        **realm_routes(),
        "/auth/realms/waterfall/authenticate": fixed(302, Location=f"{ADDRESS}/auth/callback"),
    }
    with pytest.raises(ProductionError, match=r"a wrong password is not refused: / answered 200$"):
        production.refuse_sign_in(Browser(FakePlatform(lax).send), PLATFORM, EMAIL)


def test_keycloak_must_count_a_successful_sign_in_and_a_refused_one_of_the_realm() -> None:
    # Keycloak is built with the metrics of the events of the users: a sign-in, successful or
    # refused, is an event login, its error the motive of a refusal (keycloak_user_events_total).
    production.check_sign_in_events(EVENTS)
    lines = EVENTS.splitlines()
    alone = "\n".join(line for line in lines if "invalid_user_credentials" not in line)
    with pytest.raises(ProductionError, match=r"counts no refused sign-in of the realm waterfall$"):
        production.check_sign_in_events(alone)
    elsewhere = EVENTS.replace('error="",event="login",realm="waterfall"', 'error="",realm="x"')
    with pytest.raises(ProductionError, match="counts no successful sign-in of the realm"):
        production.check_sign_in_events(elsewhere)
    with pytest.raises(ProductionError, match="no successful and no refused sign-in"):
        production.check_sign_in_events("http_server_active_connections 1.0\n")


def test_the_trial_fails_when_keycloak_counts_no_sign_in(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    docker.events = ""
    fake = FakePlatform(realm_routes())
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 1
    assert "keycloak_user_events_total counts no successful" in capsys.readouterr().err
    assert docker.verbs()[-1] == "down"
