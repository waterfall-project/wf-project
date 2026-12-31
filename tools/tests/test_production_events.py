# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The trial of the production holds Keycloak's sign-ins and the exporters (US-4410).

Keycloak is built with the metrics of the events of the users: after the first administrator has
set their password, the trial tries a wrong one, which Keycloak refuses and the front opens no
session for, then signs in; it reads the metrics of Keycloak where Prometheus collects them, on the
network of its interface of management, and holds that ``keycloak_user_events_total`` counts a
refused sign-in and a successful one of the realm waterfall; it reads the exporters of PostgreSQL
and Redis there too, and holds that each says its component up; and it asks Prometheus whether it
collects the API (#7800). The fakes are those of ``test_production``.
"""

import json

import pytest
from test_production import (
    ADDRESS,
    EMAIL,
    EVENTS,
    EXPORTED,
    GIVEN,
    PLATFORM,
    Docker,
    FakePlatform,
    fixed,
    platform_sender,
    realm_routes,
)

from wftools import production, productionmetrics
from wftools.production import Browser, ProductionError
from wftools.restoration_trial import Clock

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
    productionmetrics.check_sign_in_events(EVENTS)
    lines = EVENTS.splitlines()
    alone = "\n".join(line for line in lines if "invalid_user_credentials" not in line)
    with pytest.raises(ProductionError, match=r"counts no refused sign-in of the realm waterfall$"):
        productionmetrics.check_sign_in_events(alone)
    elsewhere = EVENTS.replace('error="",event="login",realm="waterfall"', 'error="",realm="x"')
    with pytest.raises(ProductionError, match="counts no successful sign-in of the realm"):
        productionmetrics.check_sign_in_events(elsewhere)
    with pytest.raises(ProductionError, match="no successful and no refused sign-in"):
        productionmetrics.check_sign_in_events("http_server_active_connections 1.0\n")


def test_the_trial_fails_when_keycloak_counts_no_sign_in(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    docker.events = ""
    fake = FakePlatform(realm_routes())
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 1
    assert "keycloak_user_events_total counts no successful" in capsys.readouterr().err
    assert docker.verbs()[-1] == "down"


@pytest.mark.parametrize("address", list(EXPORTED))
def test_the_trial_fails_when_an_exporter_does_not_read_its_component(address: str) -> None:
    # An exporter that reaches its component in the clear, or not at all, says it down: 0.
    docker = Docker()
    gauge = productionmetrics.EXPORTERS[address]
    docker.exporters[address] = docker.exporters[address].replace(f"{gauge} 1", f"{gauge} 0")
    with pytest.raises(ProductionError, match=f"^{gauge} not 1: an exporter does not read"):
        productionmetrics.check_exporters(["compose"], docker.read)


def said(*values: str) -> str:
    """Give what promtool writes of the collection of the API, one sample each instance."""
    return json.dumps([{"metric": {"job": "api"}, "value": [1, value]} for value in values])


class Collection:
    """A Prometheus that answers in turn what it has collected of the API, and its clock."""

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.asked: list[list[str]] = []
        self.time = 0.0

    def read(self, command: list[str]) -> tuple[int, str]:
        self.asked.append(command)
        return 0, self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]

    def pause(self, seconds: float) -> None:
        self.time += seconds

    def check(self) -> None:
        clock = Clock(now=lambda: self.time, pause=self.pause)
        productionmetrics.check_collected(["compose"], self.read, clock)


@pytest.mark.story("US-5330")
def test_the_collection_of_the_api_is_asked_of_prometheus_and_waited_for() -> None:
    # #7800: nothing collected yet, then the API up: asked in the container of Prometheus, over TLS.
    collection = Collection("[]", said("0"), said("1", "1"))
    collection.check()
    assert len(collection.asked) == 3
    assert collection.asked[0] == productionmetrics.up_command(["compose"])
    assert collection.asked[0][:5] == ["compose", "exec", "-T", "prometheus", "promtool"]
    assert collection.asked[0][-2:] == ["https://localhost:9090", 'up{job="api"}']


@pytest.mark.story("US-5330")
@pytest.mark.parametrize("answer", ["[]", said("0"), said("1", "0")], ids=["none", "down", "one"])
def test_the_trial_fails_when_prometheus_does_not_collect_each_instance_of_the_api(
    answer: str,
) -> None:
    collection = Collection(answer)
    with pytest.raises(ProductionError, match=r"not 1: Prometheus does not collect the API$"):
        collection.check()
    assert collection.time >= productionmetrics.COLLECTION


@pytest.mark.story("US-5330")
def test_the_trial_of_the_production_asks_prometheus_whether_it_collects_the_api(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    fake = FakePlatform(realm_routes())
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 0
    assert [command for command in docker.ran if productionmetrics.API_UP in command]
    assert 'Prometheus collects the API (up{job="api"})' in capsys.readouterr().out
