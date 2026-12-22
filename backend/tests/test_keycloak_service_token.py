# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The token of the service account, as the administration client validates it (US-5160, #5039).

``keycloak_admin`` is left out of the measure of the back and measured by ``make test-keycloak``
(``coverage-keycloak.toml``): the refusal of a token the realm lends in no usable form — the branch
that raises ``IdentityProviderError`` in ``_service_token`` — is held here, under the marker
``keycloak``, so that this measure runs it. The realm itself always lends a usable token; the
answers it would not are played on its back channel.
"""

from typing import TYPE_CHECKING, Any

import httpx2
import pytest
from test_keycloak_platform import served_settings

from waterfall.platform.keycloak import IdentityProviderError, Keycloak
from waterfall.platform.keycloak_admin import KeycloakAdmin

if TYPE_CHECKING:
    from collections.abc import Iterator

    from waterfall.platform.settings import ServiceSettings

pytestmark = [pytest.mark.keycloak, pytest.mark.story("US-5160")]

NOBODY = "00000000-0000-4000-8000-000000000000"


class Lending(Keycloak):
    """The client of the realm, whose answer to a request for a token is the one it is given."""

    def __init__(self, settings: ServiceSettings, body: bytes) -> None:
        """Lend what ``body`` says, with the status 200, to each request for a token."""
        super().__init__(settings)
        self.body = body

    def send(self, method: str, path: str, **options: Any) -> httpx2.Response:
        """Answer the request for a token with the body; send any other to the realm."""
        if path != f"{self.protocol}/token":
            return super().send(method, path, **options)
        request = httpx2.Request(method, f"https://keycloak.test{path}")
        return httpx2.Response(200, content=self.body, request=request)


@pytest.fixture
def settings() -> ServiceSettings:
    """Give the settings of an API served on the Keycloak of the platform."""
    return served_settings()


@pytest.fixture
def keycloak_lending(
    settings: ServiceSettings, request: pytest.FixtureRequest
) -> Iterator[Keycloak]:
    """Give a client of the realm that lends the body the test is parametrized with."""
    client = Lending(settings, request.param)
    yield client
    client.close()


@pytest.mark.parametrize(
    "keycloak_lending",
    [
        b"{}",
        b"not a document",
        b'["a token"]',
        b'{"expires_in": 300}',
        b'{"access_token": "", "expires_in": 300}',
        b'{"access_token": 7, "expires_in": 300}',
        b'{"access_token": "a-token"}',
        b'{"access_token": "a-token", "expires_in": true}',
        b'{"access_token": "a-token", "expires_in": "300"}',
        b'{"access_token": "a-token", "expires_in": NaN}',
        b'{"access_token": "a-token", "expires_in": Infinity}',
    ],
    ids=[
        "empty document",
        "not a document",
        "not an object",
        "no token",
        "empty token",
        "token not a string",
        "no lifetime",
        "lifetime a boolean",
        "lifetime a string",
        "lifetime not a number",
        "lifetime infinite",
    ],
    indirect=True,
)
def test_a_token_the_realm_lends_in_no_usable_form_is_a_defect_of_the_platform(
    keycloak_lending: Keycloak, settings: ServiceSettings
) -> None:
    with pytest.raises(IdentityProviderError, match="answered no usable token"):
        KeycloakAdmin(keycloak_lending, settings).close_sessions(NOBODY)
