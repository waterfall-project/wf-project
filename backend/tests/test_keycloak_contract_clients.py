# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What Keycloak does of a client of the contract, a program other than the front (US-5270).

Two behaviours of Keycloak the conception of EP-47 rests on, tried on the realm of the service
platform by ``make test-keycloak``: the withdrawal of a consent through the administration API ends
the tokens of that client alone, and the service accounts of the realm are read with
``manage-users`` alone. Each client is made by its test, as an administrator makes one, and removed
after. The one that acts in the name of a person says itself that it asks for her consent: nothing
of the realm makes it do so yet.
"""

import html
import re
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import parse_qs, urljoin, urlsplit
from uuid import uuid4

import httpx2
import pytest
from test_keycloak_authentication import (
    FrontBrowser,
    callback,
    exchanged,
    realm_address,
    refreshed,
    service_admin,
    with_password,
)
from test_keycloak_platform import PASSWORD, administering, claims, served_settings

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator

    from test_keycloak_platform import Account

pytestmark = pytest.mark.keycloak

# The scope that declares a client for the API (deploy/keycloak/realm/waterfall.yaml).
SCOPE = "waterfall-api"
# What Keycloak names the service account of a client: this, then the identifier of the client in
# lower case.
SERVICE_ACCOUNT = "service-account-"


@contextmanager
def declared(**settings: object) -> Generator[tuple[str, str]]:
    """Declare a client with ``settings``, then remove it; give its two identifiers.

    The one Keycloak gives it, then the one it signs in under.
    """
    client_id = f"test-{uuid4().hex[:12]}"
    client = {
        "clientId": client_id,
        "protocol": "openid-connect",
        "standardFlowEnabled": False,
        "directAccessGrantsEnabled": False,
        "fullScopeAllowed": False,
        "defaultClientScopes": ["basic", SCOPE],
        "optionalClientScopes": [],
        **settings,
    }
    with administering() as realm:
        made = realm.post("/clients", json=client)
        assert made.status_code == 201, made.text
        key = made.headers["Location"].rsplit("/", 1)[-1]
    try:
        yield key, client_id
    finally:
        with administering() as realm:
            realm.delete(f"/clients/{key}")


@pytest.fixture
def admin() -> Iterator[httpx2.Client]:
    """Reach the administration API of the realm as the service account, as the API does."""
    with service_admin(served_settings()) as client:
        yield client


@pytest.fixture
def person(admin: httpx2.Client) -> Iterator[Account]:
    """Make a local account of the realm with a password, and remove it after."""
    made = with_password(admin, "Claude", "Locale")
    yield made
    admin.delete(f"/users/{made.id}")


@pytest.fixture
def program() -> Iterator[str]:
    """Declare a public client that acts in the name of the person who consents to it."""
    with declared(
        publicClient=True,
        standardFlowEnabled=True,
        consentRequired=True,
        redirectUris=[callback()],
        attributes={"pkce.code.challenge.method": "S256"},
    ) as (_, client_id):
        yield client_id


def token(client_id: str, **fields: str) -> httpx2.Response:
    """Ask the realm for the tokens of a client."""
    return httpx2.post(
        f"{realm_address()}/protocol/openid-connect/token",
        data={"client_id": client_id, **fields},
        timeout=30,
    )


class ConsentingBrowser(FrontBrowser):
    """The browser of a person whom a program other than the front sends to the realm."""

    def asked(self, client_id: str) -> tuple[httpx2.Response, str]:
        """Open the page by which the realm asks for her consent; give it and the verifier."""
        address, verifier = self.authorization(client_id=client_id)
        page = self.get(address)
        assert page.status_code == 200, page.text
        assert 'name="accept"' in page.text, page.text
        return page, verifier

    def answer(self, page: httpx2.Response, choice: str) -> dict[str, list[str]]:
        """Answer that page, ``accept`` or ``cancel``; give what the program receives."""
        action = re.search(r'<form[^>]*\baction="([^"]*)"', page.text)
        code = re.search(r'name="code" value="([^"]*)"', page.text)
        assert action is not None, page.text
        assert code is not None, page.text
        response = self._send(
            "POST",
            urljoin(realm_address(), html.unescape(action.group(1))),
            {"code": html.unescape(code.group(1)), choice: "yes"},
        )
        while not response.headers.get("Location", "").startswith(callback()):
            assert response.status_code in {302, 303}, response.text
            response = self._send("GET", response.headers["Location"])
        return parse_qs(urlsplit(response.headers["Location"]).query)

    def consented(self, client_id: str) -> dict[str, Any]:
        """Consent to the program; give the tokens it obtains."""
        page, verifier = self.asked(client_id)
        given = token(
            client_id,
            grant_type="authorization_code",
            code=self.answer(page, "accept")["code"][0],
            redirect_uri=callback(),
            code_verifier=verifier,
        )
        assert given.status_code == 200, given.text
        return cast("dict[str, Any]", given.json())


@pytest.mark.story("US-5270")
def test_a_withdrawn_consent_ends_the_tokens_of_its_client_and_leaves_the_front_signed_in(
    admin: httpx2.Client, person: Account, program: str
) -> None:
    browser = ConsentingBrowser()
    front = exchanged(*browser.sign_in(person.email, PASSWORD))
    held = browser.consented(program)
    read = claims(held["access_token"])
    assert (read["azp"], read["aud"]) == (program, "waterfall-api")
    # Renewed while the consent holds: what is refused below is refused for its withdrawal.
    renewed = token(program, grant_type="refresh_token", refresh_token=held["refresh_token"])
    assert renewed.status_code == 200, renewed.text
    # Withdrawn as the service account, with the rights it has.
    consents = f"/users/{person.id}/consents"
    assert [consent["clientId"] for consent in admin.get(consents).json()] == [program]
    assert admin.delete(f"{consents}/{program}").status_code == 204
    assert admin.get(consents).json() == []
    refused = token(
        program, grant_type="refresh_token", refresh_token=renewed.json()["refresh_token"]
    )
    assert (refused.status_code, refused.json()["error"]) == (400, "invalid_grant")
    # The front renews its own token, and the session of the realm still gives it a code without a
    # page; the program has to ask again.
    kept = refreshed(front["refresh_token"])
    assert kept.status_code == 200, kept.text
    exchanged(*browser.signed_in_again())
    browser.asked(program)


@pytest.mark.story("US-5270")
def test_a_refused_consent_gives_the_client_no_code(person: Account, program: str) -> None:
    browser = ConsentingBrowser()
    exchanged(*browser.sign_in(person.email, PASSWORD))
    page, _ = browser.asked(program)
    received = browser.answer(page, "cancel")
    assert received["error"] == ["access_denied"]
    assert "code" not in received


@pytest.mark.story("US-5270")
def test_the_service_accounts_of_the_realm_are_read_with_manage_users_alone() -> None:
    with (
        declared(publicClient=False, serviceAccountsEnabled=True) as (_, technical),
        declared(
            publicClient=False,
            serviceAccountsEnabled=True,
            fullScopeAllowed=True,
            defaultClientScopes=["basic", "roles", "kc-admin-api"],
        ) as (key, reader),
    ):
        with administering() as realm:
            account = realm.get(f"/clients/{key}/service-account-user").json()["id"]
            (management,) = realm.get("/clients", params={"clientId": "realm-management"}).json()
            role = realm.get(f"/clients/{management['id']}/roles/manage-users").json()
            given = realm.post(
                f"/users/{account}/role-mappings/clients/{management['id']}", json=[role]
            )
            assert given.status_code == 204, given.text
            secret = realm.get(f"/clients/{key}/client-secret").json()["value"]
        lent = token(reader, grant_type="client_credentials", client_secret=secret)
        assert lent.status_code == 200, lent.text
        access = lent.json()["access_token"]
        assert claims(access)["resource_access"]["realm-management"]["roles"] == ["manage-users"]
        with httpx2.Client(
            base_url=realm_address().replace("/realms/", "/admin/realms/"),
            headers={"Authorization": f"Bearer {access}"},
            timeout=30,
        ) as users:
            found = users.get("/users", params={"username": SERVICE_ACCOUNT, "max": 100})
            listed = users.get("/users", params={"max": 100})
            clients = users.get("/clients", params={"clientId": technical})
        assert found.status_code == 200, found.text
        assert {
            f"{SERVICE_ACCOUNT}{technical}",
            f"{SERVICE_ACCOUNT}{reader}",
            f"{SERVICE_ACCOUNT}waterfall-service",
            f"{SERVICE_ACCOUNT}waterfall-installation",
        } <= {user["username"] for user in found.json()}
        # Only asked for by their name: the accounts of the realm come without them, and their
        # clients stay out of reach.
        assert not [user for user in listed.json() if user["username"].startswith(SERVICE_ACCOUNT)]
        assert clients.status_code == 403
