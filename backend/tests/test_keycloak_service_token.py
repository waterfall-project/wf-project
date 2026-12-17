# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The token of the service account of the API on the Keycloak of the platform: its renewal.

Run by ``make test-keycloak``, with the variables of ``test_keycloak_authentication.py``, whose
helpers it takes. The token the API holds is renewed when the realm refuses it before its time
(#670), and shortly before it expires.
"""

import time
from contextlib import closing
from typing import TYPE_CHECKING, Any

import keycloak_support
import pytest
from test_keycloak_authentication import NOBODY
from test_keycloak_platform import DIRECTORY_EMAIL, served_settings

from waterfall.platform.keycloak import Keycloak
from waterfall.platform.keycloak_admin import KeycloakAdmin

if TYPE_CHECKING:
    import httpx2

    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.keycloak

keycloak = keycloak_support.keycloak
admin = keycloak_support.admin


@pytest.fixture(scope="module")
def settings() -> ServiceSettings:
    """Give the settings of an API served on the Keycloak of the platform."""
    return served_settings()


class Recording(KeycloakAdmin):
    """The administration client of the service, noting the status of each answer it is given."""

    def __init__(self, keycloak: Keycloak, settings: ServiceSettings) -> None:
        """Note nothing yet."""
        super().__init__(keycloak, settings)
        self.statuses: list[int] = []

    def _send(self, method: str, path: str, token: str, **options: Any) -> httpx2.Response:
        response = super()._send(method, path, token, **options)
        self.statuses.append(response.status_code)
        return response


class Counting(Keycloak):
    """The client of the realm, counting the tokens it asks for."""

    def __init__(self, settings: ServiceSettings) -> None:
        """Count nothing yet."""
        super().__init__(settings)
        self.tokens, self.lifetime = 0, 0.0

    def send(self, method: str, path: str, **options: Any) -> httpx2.Response:
        """Count a request for a token, note how long the realm lends it, then send it."""
        asking = path == f"{self.protocol}/token"
        if asking:
            self.tokens += 1
        response = super().send(method, path, **options)
        if asking and response.is_success:
            self.lifetime = float(response.json()["expires_in"])
        return response


def test_a_token_of_the_service_account_refused_before_its_time_is_renewed(
    keycloak: Keycloak, settings: ServiceSettings, admin: httpx2.Client
) -> None:
    (person,) = admin.get("/users", params={"email": DIRECTORY_EMAIL, "exact": "true"}).json()
    (service,) = admin.get(
        "/users", params={"username": "service-account-waterfall-service", "exact": "true"}
    ).json()
    recording = Recording(keycloak, settings)
    assert recording.read_account(person["id"]) is not None
    # Closing the sessions of the service account refuses every token lent to it before the
    # second they are closed: the one the client keeps, and the one of `admin`, used no more.
    time.sleep(1.1)
    assert admin.post(f"/users/{service['id']}/logout").status_code == 204
    recording.statuses.clear()
    read = recording.read_account(person["id"])
    assert read is not None
    assert (read.email, read.is_federated) == (DIRECTORY_EMAIL, True)
    # The token kept was refused first (#670), then renewed once.
    assert recording.statuses == [401, 200]


def test_the_token_of_the_service_account_is_renewed_shortly_before_it_expires(
    settings: ServiceSettings,
) -> None:
    # The realm lends it for five minutes, less a second when the second changes while it signs it
    # (`expires_in` 299, on a slow runner): it says how long, 300 s at most. Kept till 30 s before
    # (#670): the lifetime exceeds 31, those 30 s and the second the clock is set short of them.
    now = [1000.0]
    with closing(Counting(settings)) as counting:
        client = KeycloakAdmin(counting, settings, clock=lambda: now[0])
        assert client.read_account(NOBODY) is None
        assert 31 < counting.lifetime <= 300
        now[0] += counting.lifetime - 30 - 1
        assert client.read_account(NOBODY) is None
        assert counting.tokens == 1
        now[0] += 1
        assert client.read_account(NOBODY) is None
        assert counting.tokens == 2
