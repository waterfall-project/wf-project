# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The image of Keycloak on the service platform: its realm is applied, its extension answers.

These tests run against the Keycloak of the service platform, its realm applied
(``make test-keycloak``), not with the other tests of the back, which deselect them:
``WATERFALL_TEST_KEYCLOAK_ADDRESS`` is where the browser reaches it,
``WATERFALL_TEST_KEYCLOAK_BACKCHANNEL`` another address, where a service reaches it — both in
HTTPS, through its front end, whose authority ``SSL_CERT_FILE`` names, the only one they trust
(#680) —, ``WATERFALL_SERVICE_CLIENT_SECRET`` the secret its realm was applied with, and
``WATERFALL_KEYCLOAK_ADMIN_PASSWORD`` the administrator that applied it. Without them they
fail and say so. The mails Keycloak sends are read in the Mailpit of the platform, on the port
``WATERFALL_MAILPIT_PORT`` publishes, 8025 unless it says another, as Compose does;
``WATERFALL_TEST_FRONT_ADDRESS`` is the address of the front the realm was applied with. They try
the platform and cite no requirement: what the requirements ask of Keycloak — the lockout, a link
used or expired, the sign-in of each kind of account through the front — is proved by
``test_keycloak_sign_in.py``.
"""

import base64
import html
import json
import os
import re
import secrets
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from uuid import uuid4

import httpx2
import pytest
from support import service_settings

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator

    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.keycloak

ADDRESS_VARIABLE = "WATERFALL_TEST_KEYCLOAK_ADDRESS"
BACKCHANNEL_VARIABLE = "WATERFALL_TEST_KEYCLOAK_BACKCHANNEL"
SERVICE_CREDENTIAL_VARIABLE = "WATERFALL_SERVICE_CLIENT_SECRET"
INSTALLATION_CREDENTIAL_VARIABLE = "WATERFALL_INSTALLATION_CLIENT_SECRET"
ADMIN_CREDENTIAL_VARIABLE = "WATERFALL_KEYCLOAK_ADMIN_PASSWORD"
FRONT_ADDRESS_VARIABLE = "WATERFALL_TEST_FRONT_ADDRESS"
REALM = "waterfall"
# The person of the directory of test (deploy/keycloak/development/directory.ldif).
DIRECTORY_EMAIL = "dominique.annuaire@waterfall.test"
# The external provider the realm relays to on the development platform
# (deploy/keycloak/development/waterfall.yaml).
EXTERNAL_PROVIDER = "external"
# A password the policy of the realm accepts: long enough, neither an address nor a name.
PASSWORD = secrets.token_urlsafe(24)
# The pages of a replaced link and of a spent one, in the login theme of Waterfall, in French by
# default: two refusals told apart (#655).
REPLACED = "Ce lien a été remplacé par un plus récent"
SPENT = "Ce lien a déjà servi"
# The page of a link expired, or of a link of Keycloak's own already used, in the words of its base
# theme: expiredActionTokenNoSessionMessage, expiredActionMessage.
EXPIRED = "Action expirée"
# The refusal of a password to an account of a directory or of a provider, in its theme (#650).
LOCAL_ACCOUNT_ONLY = "ce compte se connecte par son annuaire ou par son fournisseur"
# The same refusal, as the administration API says it, in the words of the admin theme, in the
# default language of the realm of the platform (French): Keycloak 26.8 follows it, not the
# language the request asks for.
LOCAL_ACCOUNT_ONLY_REFUSAL = {
    "error": "invalidPasswordLocalAccountOnlyMessage",
    "error_description": (
        "Mot de passe invalide : le compte se connecte par son annuaire ou par son fournisseur "
        "d'identité."
    ),
}
MAILPIT_PORT_VARIABLE = "WATERFALL_MAILPIT_PORT"
# The type of the action token of a link the extension makes (PasswordSetupToken).
EXTENSION_ACTION = "waterfall-password-setup"
# The client the development platform declares for the tokens its tests sign in for by a password
# (deploy/keycloak/development/waterfall.yaml, #644).
TEST_CLIENT = "waterfall-test"
# A mail server on a port of the container of Keycloak where nothing listens.
UNREACHABLE_MAIL_SERVER = {"host": "127.0.0.1", "port": "9", "from": "waterfall@waterfall.test"}
# The extension, built against the version of Keycloak of the image, which its pom.xml says.
EXTENSION_POM = Path(__file__).resolve().parents[2] / "deploy/keycloak/extension/pom.xml"


def image_version() -> str:
    """Give the version of Keycloak the image runs, as the pom.xml of the extension says it."""
    found = re.search(r"<keycloak\.version>([^<]+)</keycloak\.version>", EXTENSION_POM.read_text())
    assert found is not None, EXTENSION_POM
    return found.group(1)


def required(variable: str) -> str:
    """Read a variable the tests of Keycloak need, or fail naming it."""
    value = os.environ.get(variable)
    if not value:
        pytest.fail(f"{variable} is not set: run these tests by make test-keycloak")
    return value


def served_settings() -> ServiceSettings:
    """Give the settings of an API served on the Keycloak of the platform.

    Those of a service of the test platform, the addresses of Keycloak and the secret of its
    service account in their place (#891). The database is the test's own, given to the
    application apart; Redis and the object storage serve nothing here.
    """
    return service_settings(
        WATERFALL_KEYCLOAK_ADDRESS=required(ADDRESS_VARIABLE),
        WATERFALL_KEYCLOAK_BACKCHANNEL=required(BACKCHANNEL_VARIABLE),
        WATERFALL_SERVICE_CLIENT_SECRET=required(SERVICE_CREDENTIAL_VARIABLE),
    )


@pytest.fixture(scope="module")
def keycloak() -> Iterator[httpx2.Client]:
    """Reach the realm of Waterfall at the address the browser knows Keycloak by."""
    address = required(ADDRESS_VARIABLE).rstrip("/")
    with httpx2.Client(base_url=f"{address}/realms/{REALM}", timeout=30) as client:
        yield client


@pytest.fixture(scope="module")
def backchannel(keycloak: httpx2.Client) -> Iterator[httpx2.Client]:
    """Reach the realm at another address than the browser's, as a service of the platform does."""
    address = required(BACKCHANNEL_VARIABLE).rstrip("/")
    base_url = f"{address}/realms/{REALM}"
    if base_url == str(keycloak.base_url).rstrip("/"):
        pytest.fail(f"{BACKCHANNEL_VARIABLE} must differ from {ADDRESS_VARIABLE}")
    with httpx2.Client(base_url=base_url, timeout=30) as client:
        yield client


@pytest.fixture(scope="module")
def service_token(keycloak: httpx2.Client) -> str:
    """Obtain a token of the service account of Waterfall, by its client credentials."""
    response = keycloak.post(
        "/protocol/openid-connect/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "waterfall-service",
            "client_secret": required(SERVICE_CREDENTIAL_VARIABLE),
        },
    )
    assert response.status_code == 200, response.text
    return cast("str", response.json()["access_token"])


@pytest.fixture(scope="module")
def installation_token(keycloak: httpx2.Client) -> str:
    """Obtain a token of the client of the bootstrap, by its client credentials."""
    response = keycloak.post(
        "/protocol/openid-connect/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "waterfall-installation",
            "client_secret": required(INSTALLATION_CREDENTIAL_VARIABLE),
        },
    )
    assert response.status_code == 200, response.text
    return cast("str", response.json()["access_token"])


@pytest.fixture(scope="module")
def admin(keycloak: httpx2.Client, service_token: str) -> Iterator[httpx2.Client]:
    """Reach the administration API of the realm as the service account."""
    base = str(keycloak.base_url).replace("/realms/", "/admin/realms/")
    headers = {"Authorization": f"Bearer {service_token}"}
    with httpx2.Client(base_url=base, headers=headers, timeout=30) as client:
        yield client


@contextmanager
def administering() -> Generator[httpx2.Client]:
    """Reach the administration API of the realm as the administrator who applies it.

    The service account may read the settings of the realm, not change them, nor read its clients.
    """
    address = required(ADDRESS_VARIABLE).rstrip("/")
    headers = {"Authorization": f"Bearer {master_admin_token()}"}
    base = f"{address}/admin/realms/{REALM}"
    with httpx2.Client(base_url=base, headers=headers, timeout=30) as client:
        yield client


def master_admin_token() -> str:
    """Obtain a token of the administrator of the realm ``master``, who applies the realm."""
    address = required(ADDRESS_VARIABLE).rstrip("/")
    response = httpx2.post(
        f"{address}/realms/master/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": "admin",
            "password": required(ADMIN_CREDENTIAL_VARIABLE),
        },
        timeout=30,
    )
    assert response.status_code == 200, response.text
    return cast("str", response.json()["access_token"])


@pytest.fixture(scope="module")
def realm_admin() -> Iterator[httpx2.Client]:
    """Reach the administration API of the realm as the administrator who applies it."""
    with administering() as client:
        yield client


@contextmanager
def mail_server(settings: dict[str, str]) -> Generator[None]:
    """Give the realm the mail server ``settings`` describe for a while, then the one it had."""
    with administering() as realm:

        def configure(server: dict[str, str]) -> None:
            response = realm.put("", json={"smtpServer": server})
            assert response.status_code == 204, response.text

        kept = realm.get("").json().get("smtpServer", {})
        configure(settings)
        try:
            yield
        finally:
            configure(kept)


@dataclass(frozen=True, slots=True)
class Account:
    """An account of the realm made for a test."""

    id: str
    email: str


@pytest.fixture
def local_account(admin: httpx2.Client) -> Iterator[Account]:
    """Make a local account without a password for the test, and remove it after."""
    email = f"test-{uuid4().hex[:12]}@waterfall.test"
    response = admin.post(
        "/users",
        json={
            "username": email,
            "email": email,
            "firstName": "Jeanne",
            "lastName": "Montgolfier-Durand",
            "enabled": True,
        },
    )
    assert response.status_code == 201, response.text
    user_id = response.headers["Location"].rsplit("/", 1)[-1]
    yield Account(user_id, email)
    admin.delete(f"/users/{user_id}")


def link_of(backchannel: httpx2.Client, user_id: str, token: str | None) -> httpx2.Response:
    """Ask the extension for the password setup link of an account, as the service does."""
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    return backchannel.post(f"/password-setup-link/users/{user_id}", headers=headers)


def set_password(admin: httpx2.Client, user_id: str, password: str) -> None:
    """Give an account a password, as an administrator does in the console."""
    response = admin.put(
        f"/users/{user_id}/reset-password",
        json={"type": "password", "value": password, "temporary": False},
    )
    assert response.status_code == 204, response.text


def password_grant(
    keycloak: httpx2.Client, account: Account, password: str, *, client: str = TEST_CLIENT
) -> httpx2.Response:
    """Sign in with a password, through the client of test of the development platform."""
    return keycloak.post(
        "/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": client,
            "username": account.email,
            "password": password,
        },
    )


class Browser:
    """Follow the pages of Keycloak as a browser does, with the cookies of its session.

    Keycloak marks them ``Secure``, which a browser honours on ``localhost`` and httpx2 does
    not: they are kept here and sent back by hand.
    """

    def __init__(self) -> None:
        """Start without a cookie, as a browser that opens a link from a mail."""
        self.cookies: dict[str, str] = {}

    def _send(self, method: str, url: str, data: dict[str, str] | None = None) -> httpx2.Response:
        cookie = "; ".join(f"{name}={value}" for name, value in self.cookies.items())
        response = httpx2.request(method, url, data=data, headers={"Cookie": cookie}, timeout=30)
        for header in response.headers.get_list("set-cookie"):
            name, value = header.split(";", 1)[0].split("=", 1)
            self.cookies[name] = value
        return response

    def get(self, url: str) -> httpx2.Response:
        """Open a page, following its redirects."""
        response = self._send("GET", url)
        while response.status_code in {302, 303}:
            response = self._send("GET", response.headers["Location"])
        return response

    def submit(self, page: httpx2.Response, fields: dict[str, str]) -> httpx2.Response:
        """Submit the one form of a page."""
        action = re.search(r'<form[^>]*\baction="([^"]*)"', page.text)
        assert action is not None, page.text
        return self._send("POST", html.unescape(action.group(1)), fields)


def confirmation_target(page: httpx2.Response) -> str:
    """Read the address a confirmation page leads to, once the person goes on."""
    target = re.search(r'href="([^"]*login-actions/action-token[^"]*)"', page.text)
    assert target is not None, page.text
    return html.unescape(target.group(1))


def set_by_link(url: str, password: str) -> tuple[Browser, httpx2.Response]:
    """Open a link in a new browser, confirm it, and set a password in the form it opens.

    Give the browser and the page that answers the form.
    """
    browser = Browser()
    form = browser.get(confirmation_target(browser.get(url)))
    assert 'name="password-new"' in form.text, form.text
    fields = {"password-new": password, "password-confirm": password}
    return browser, browser.submit(form, fields)


def invite(backchannel: httpx2.Client, user_id: str, token: str | None) -> httpx2.Response:
    """Ask the extension to mail an account its invitation, as the service does."""
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    return backchannel.post(f"/password-setup-link/users/{user_id}/invitation", headers=headers)


def mailed(address: str) -> dict[str, Any]:
    """Wait for the latest mail Keycloak sent to an address, ten seconds at most; give it.

    As Mailpit reads it: its ``Subject`` and its ``Text`` among the rest.
    """
    port = os.environ.get(MAILPIT_PORT_VARIABLE) or "8025"
    deadline = time.monotonic() + 10
    with httpx2.Client(base_url=f"http://127.0.0.1:{port}", timeout=10) as mailpit:
        while time.monotonic() < deadline:
            found = mailpit.get("/api/v1/search", params={"query": f'to:"{address}"'}).json()
            if found["messages"]:
                message = mailpit.get(f"/api/v1/message/{found['messages'][0]['ID']}")
                return cast("dict[str, Any]", message.json())
            time.sleep(0.2)
    pytest.fail(f"no mail reached {address} within ten seconds")


def mailed_link(address: str, *, whole: bool = False) -> str:
    """Wait for the mail Keycloak sent to an address, ten seconds at most; give its link.

    The link is cut after its token unless ``whole`` is asked for, with the parameters of the
    browser it was asked from.
    """
    text = mailed(address)["Text"]
    ending = r"\S+" if whole else r"[\w.-]+"
    link = re.search(rf"https://\S+/login-actions/action-token\?key={ending}", text)
    assert link is not None, text
    return link.group(0)


def action_token(url: str) -> dict[str, Any]:
    """Read the claims of the action token a link carries."""
    return claims(parse_qs(urlsplit(url).query)["key"][0])


def claims(token: str) -> dict[str, Any]:
    """Read the claims of a token the test was just given by Keycloak, without checking it."""
    payload = token.split(".")[1]
    decoded = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
    return cast("dict[str, Any]", json.loads(decoded))


def lasts(token: dict[str, Any], seconds: int) -> bool:
    """Tell whether a token lives ``seconds``, give or take a second.

    Keycloak reads the clock once for its end and once for its issue, in either order: the second
    may turn between the two (#853).
    """
    return token["exp"] - token["iat"] in {seconds - 1, seconds, seconds + 1}


def test_the_realm_lends_tokens_of_five_minutes_to_the_service_account(
    service_token: str,
) -> None:
    read = claims(service_token)
    assert lasts(read, 300)
    assert read["azp"] == "waterfall-service"


def test_the_command_line_client_of_the_realm_takes_no_password(
    keycloak: httpx2.Client, admin: httpx2.Client, local_account: Account
) -> None:
    # No second way of signing in around the page of the realm (#644): the client every realm has
    # for its command line refuses a password the client of test takes.
    set_password(admin, local_account.id, PASSWORD)
    refused = password_grant(keycloak, local_account, PASSWORD, client="admin-cli")
    assert (refused.status_code, refused.json()["error"]) == (400, "unauthorized_client")
    assert password_grant(keycloak, local_account, PASSWORD).status_code == 200


def test_the_lockout_is_ten_failures_fifteen_minutes_and_does_not_outlive_its_lock(
    realm_admin: httpx2.Client,
) -> None:
    realm = realm_admin.get("").json()
    lockout = {
        key: realm[key]
        for key in (
            "bruteForceProtected",
            "permanentLockout",
            "failureFactor",
            "bruteForceStrategy",
            "waitIncrementSeconds",
            "maxFailureWaitSeconds",
            "maxDeltaTimeSeconds",
            "quickLoginCheckMilliSeconds",
        )
    }
    assert lockout == {
        "bruteForceProtected": True,
        "permanentLockout": False,
        "failureFactor": 10,
        "bruteForceStrategy": "MULTIPLE",
        "waitIncrementSeconds": 900,
        "maxFailureWaitSeconds": 900,
        # Under the fifteen minutes of a lock: the first failure after it starts a new count.
        "maxDeltaTimeSeconds": 899,
        "quickLoginCheckMilliSeconds": 0,
    }


def test_the_front_cannot_obtain_an_offline_token(realm_admin: httpx2.Client) -> None:
    found = realm_admin.get("/clients", params={"clientId": "waterfall-front"}).json()
    assert [client["clientId"] for client in found] == ["waterfall-front"]
    front = found[0]
    assert front["fullScopeAllowed"] is False
    assert front["optionalClientScopes"] == []
    assert sorted(front["defaultClientScopes"]) == [
        "acr",
        "basic",
        "email",
        "profile",
        "roles",
        "web-origins",
    ]


def test_the_password_policy_holds_the_rule_of_the_extension(
    admin: httpx2.Client, local_account: Account
) -> None:
    def refusal(password: str) -> dict[str, str]:
        response = admin.put(
            f"/users/{local_account.id}/reset-password",
            json={"type": "password", "value": password, "temporary": False},
        )
        assert response.status_code == 400, response.text
        return cast("dict[str, str]", response.json())

    last_name = refusal("montgolfier-DURAND")
    assert last_name["error"] == "invalidPasswordNotLastNameMessage"
    # The words of the administration theme of Waterfall, not the bare key, in the default language
    # of the realm.
    assert last_name["error_description"] == "Mot de passe invalide : ne doit pas être le nom."
    assert refusal("eleven-char")["error"] == "invalidPasswordMinLengthMessage"


def test_a_caller_without_a_token_of_the_realm_gets_no_link(
    backchannel: httpx2.Client, local_account: Account
) -> None:
    for token in (None, "not-a-token"):
        response = link_of(backchannel, local_account.id, token)
        assert (response.status_code, response.json()) == (401, {"error": "not_authenticated"})


def test_a_token_without_the_role_of_the_extension_gets_no_link_nor_invitation(
    keycloak: httpx2.Client,
    backchannel: httpx2.Client,
    admin: httpx2.Client,
    local_account: Account,
) -> None:
    set_password(admin, local_account.id, PASSWORD)
    signed_in = password_grant(keycloak, local_account, PASSWORD)
    assert signed_in.status_code == 200, signed_in.text
    token = signed_in.json()["access_token"]
    response = link_of(backchannel, local_account.id, token)
    assert (response.status_code, response.json()) == (403, {"error": "not_allowed"})
    invitation = invite(backchannel, local_account.id, token)
    assert (invitation.status_code, invitation.json()) == (403, {"error": "not_allowed"})


def version_of(backchannel: httpx2.Client, token: str | None) -> httpx2.Response:
    """Ask the extension for the version of Keycloak, as the probe of the service does."""
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    return backchannel.get("/server-version", headers=headers)


def test_the_service_account_reads_the_version_of_keycloak(
    backchannel: httpx2.Client, service_token: str
) -> None:
    # #4641: the version of the image, which the administration API gives the service account not.
    response = version_of(backchannel, service_token)
    assert (response.status_code, response.json()) == (200, {"version": image_version()})


def test_a_caller_without_a_token_of_the_realm_gets_no_version(
    backchannel: httpx2.Client,
) -> None:
    # Nor the administrator of the realm master: their token is not one of the realm of Waterfall.
    for token in (None, "not-a-token", master_admin_token()):
        response = version_of(backchannel, token)
        assert (response.status_code, response.json()) == (401, {"error": "not_authenticated"})


def test_a_token_without_the_role_of_the_service_account_gets_no_version(
    keycloak: httpx2.Client,
    backchannel: httpx2.Client,
    admin: httpx2.Client,
    installation_token: str,
    local_account: Account,
) -> None:
    # A person of the realm, and another client of the realm, which holds a role of the extension
    # but not that of the service account.
    set_password(admin, local_account.id, PASSWORD)
    signed_in = password_grant(keycloak, local_account, PASSWORD)
    assert signed_in.status_code == 200, signed_in.text
    for token in (signed_in.json()["access_token"], installation_token):
        response = version_of(backchannel, token)
        assert (response.status_code, response.json()) == (403, {"error": "not_allowed"})


def test_a_link_is_valid_one_hour_and_the_next_one_invalidates_it(
    keycloak: httpx2.Client, backchannel: httpx2.Client, service_token: str, local_account: Account
) -> None:
    before = time.time()
    first = link_of(backchannel, local_account.id, service_token)
    assert first.status_code == 200, first.text
    link = first.json()
    # Asked for at the address of the service, the link carries the address of the browser.
    realm = str(keycloak.base_url).rstrip("/")
    assert link["url"].startswith(f"{realm}/login-actions/action-token?key=")
    expires_at = datetime.fromisoformat(link["expires_at"])
    assert expires_at.tzinfo == UTC
    assert before + 3600 - 5 <= expires_at.timestamp() <= time.time() + 3600 + 5
    second = link_of(backchannel, local_account.id, service_token)
    assert second.status_code == 200, second.text
    assert second.json()["url"] != link["url"]
    # The page of Keycloak refuses the first link, saying it was replaced, and asks to confirm
    # the second.
    assert refused_as(Browser().get(link["url"])) == "replaced"
    page = Browser().get(second.json()["url"])
    assert page.status_code == 200
    assert confirmation_target(page).startswith(f"{realm}/login-actions/action-token?key=")


def test_the_client_of_the_bootstrap_gets_a_link_valid_until_used_and_sends_no_invitation(
    backchannel: httpx2.Client,
    service_token: str,
    installation_token: str,
    local_account: Account,
) -> None:
    # The link of the installation (#652): no end but the farthest a token of Keycloak can say,
    # under the nonce of the account, so that it replaces the link before it as any link does.
    hourly = link_of(backchannel, local_account.id, service_token).json()["url"]
    made = link_of(backchannel, local_account.id, installation_token)
    assert made.status_code == 200, made.text
    assert list(made.json()) == ["url"]
    assert action_token(made.json()["url"])["exp"] == 2**31 - 1
    assert refused_as(Browser().get(hourly)) == "replaced"
    invitation = invite(backchannel, local_account.id, installation_token)
    assert (invitation.status_code, invitation.json()) == (403, {"error": "not_allowed"})


def test_the_client_of_the_bootstrap_gets_no_link_for_an_account_with_a_password(
    backchannel: httpx2.Client,
    admin: httpx2.Client,
    service_token: str,
    installation_token: str,
    local_account: Account,
) -> None:
    # The link of the installation is for an account without a password (#884); the link of an
    # hour, which an administrator gives, is not.
    set_password(admin, local_account.id, PASSWORD)
    refused = link_of(backchannel, local_account.id, installation_token)
    assert (refused.status_code, refused.json()) == (409, {"error": "has_password"})
    assert link_of(backchannel, local_account.id, service_token).status_code == 200


def test_the_link_of_the_installation_serves_no_more_once_the_account_has_a_password(
    backchannel: httpx2.Client,
    admin: httpx2.Client,
    installation_token: str,
    local_account: Account,
) -> None:
    # A password set another way — the console here, or "forgot password" — spends the link of
    # the installation, which no longer opens the form (#884).
    made = link_of(backchannel, local_account.id, installation_token)
    assert made.status_code == 200, made.text
    url = made.json()["url"]
    # Opened, not confirmed: it is valid, and not spent.
    assert Browser().get(url).status_code == 200
    set_password(admin, local_account.id, PASSWORD)
    assert refused_as(Browser().get(url)) == "spent"


def refused_as(page: httpx2.Response) -> str:
    """Say how the page of a link refuses it: spent, or replaced; it says one, never both."""
    assert page.status_code == 400, page.text
    text = html.unescape(page.text)
    said = [name for name, words in (("spent", SPENT), ("replaced", REPLACED)) if words in text]
    assert len(said) == 1, text
    return said[0]


def test_a_link_sets_the_password_once_then_leads_to_waterfall(
    keycloak: httpx2.Client, backchannel: httpx2.Client, service_token: str, local_account: Account
) -> None:
    made = link_of(backchannel, local_account.id, service_token)
    assert made.status_code == 200, made.text
    url = made.json()["url"]
    browser, done = set_by_link(url, PASSWORD)
    assert done.status_code == 200, done.text
    # The page that ends it leads to the home of the front, which asks to sign in (#645).
    home = f"{required(FRONT_ADDRESS_VARIABLE).rstrip('/')}/"
    assert f'href="{home}"' in done.text, done.text
    assert password_grant(keycloak, local_account, PASSWORD).status_code == 200
    # Opened again, in the same browser or another one, the link says it served already (#655).
    assert refused_as(browser.get(url)) == refused_as(Browser().get(url)) == "spent"


def test_a_link_is_spent_once_confirmed_and_its_form_stays_open_in_its_browser(
    keycloak: httpx2.Client, backchannel: httpx2.Client, service_token: str, local_account: Account
) -> None:
    # Spent in the base of Keycloak, not in its memory alone: neither a restart nor a password
    # set another way makes the link valid again. Opened again in another browser, it leaves the
    # form it opened open.
    made = link_of(backchannel, local_account.id, service_token)
    assert made.status_code == 200, made.text
    url = made.json()["url"]
    browser = Browser()
    form = browser.get(confirmation_target(browser.get(url)))
    assert 'name="password-new"' in form.text
    assert refused_as(Browser().get(url)) == "spent"
    done = browser.submit(form, {"password-new": PASSWORD, "password-confirm": PASSWORD})
    assert done.status_code == 200, done.text
    assert password_grant(keycloak, local_account, PASSWORD).status_code == 200


def test_a_link_confirmed_then_reopened_in_its_own_browser_says_it_served(
    backchannel: httpx2.Client, service_token: str, local_account: Account
) -> None:
    # Reopened in the same browser, the refusal ends the session of the form already open, which
    # Keycloak keeps one per browser: the page says the link served, and a new one is to be asked
    # for (#655).
    made = link_of(backchannel, local_account.id, service_token)
    assert made.status_code == 200, made.text
    url = made.json()["url"]
    browser = Browser()
    form = browser.get(confirmation_target(browser.get(url)))
    assert 'name="password-new"' in form.text
    assert refused_as(browser.get(url)) == "spent"


def test_a_link_outlives_an_update_of_its_account(
    backchannel: httpx2.Client, admin: httpx2.Client, service_token: str, local_account: Account
) -> None:
    # The nonce of the link is an attribute the user profile of the realm does not declare: an
    # update through the administration API, which the service makes, must leave it in place.
    made = link_of(backchannel, local_account.id, service_token)
    assert made.status_code == 200, made.text
    account = admin.get(f"/users/{local_account.id}").json()
    updated = admin.put(f"/users/{local_account.id}", json={**account, "firstName": "Jeanne-Marie"})
    assert updated.status_code == 204, updated.text
    assert Browser().get(made.json()["url"]).status_code == 200


def test_an_account_the_realm_does_not_hold_has_no_link(
    backchannel: httpx2.Client, service_token: str
) -> None:
    response = link_of(backchannel, str(uuid4()), service_token)
    assert (response.status_code, response.json()) == (404, {"error": "unknown_user"})


def test_a_service_account_has_no_link(backchannel: httpx2.Client, service_token: str) -> None:
    # The account the token of the service account names: it holds the role of the extension.
    response = link_of(backchannel, claims(service_token)["sub"], service_token)
    assert (response.status_code, response.json()) == (409, {"error": "not_local"})


def test_an_account_of_the_directory_has_no_link(
    backchannel: httpx2.Client, admin: httpx2.Client, service_token: str
) -> None:
    # Searching the realm reads the person from the federated directory.
    found = admin.get("/users", params={"email": DIRECTORY_EMAIL, "exact": "true"}).json()
    assert [user["email"] for user in found] == [DIRECTORY_EMAIL]
    response = link_of(backchannel, found[0]["id"], service_token)
    assert (response.status_code, response.json()) == (409, {"error": "not_local"})


def relay(admin: httpx2.Client, account: Account) -> None:
    """Link an account to the provider of the development platform, as a first sign-in does."""
    relayed = admin.post(
        f"/users/{account.id}/federated-identity/{EXTERNAL_PROVIDER}",
        json={
            "identityProvider": EXTERNAL_PROVIDER,
            "userId": str(uuid4()),
            "userName": account.email,
        },
    )
    assert relayed.status_code == 204, relayed.text


def test_an_account_relayed_by_an_external_provider_has_no_link(
    backchannel: httpx2.Client, admin: httpx2.Client, service_token: str, local_account: Account
) -> None:
    relay(admin, local_account)
    response = link_of(backchannel, local_account.id, service_token)
    assert (response.status_code, response.json()) == (409, {"error": "not_local"})


def test_an_invitation_mails_a_link_of_the_extension_that_a_later_link_replaces(
    keycloak: httpx2.Client, backchannel: httpx2.Client, service_token: str, local_account: Account
) -> None:
    # The link of the mail is the extension's, under its nonce: the link obtained afterwards for
    # the same account invalidates it (#651).
    sent = invite(backchannel, local_account.id, service_token)
    assert (sent.status_code, sent.content) == (204, b"")
    url = mailed_link(local_account.email)
    assert url.startswith(f"{str(keycloak.base_url).rstrip('/')}/login-actions/action-token?key=")
    assert action_token(url)["typ"] == EXTENSION_ACTION
    later = link_of(backchannel, local_account.id, service_token)
    assert later.status_code == 200, later.text
    assert refused_as(Browser().get(url)) == "replaced"


def test_an_invitation_is_refused_as_a_link_is(
    backchannel: httpx2.Client, service_token: str, local_account: Account
) -> None:
    for token in (None, "not-a-token"):
        response = invite(backchannel, local_account.id, token)
        assert (response.status_code, response.json()) == (401, {"error": "not_authenticated"})
    unknown = invite(backchannel, str(uuid4()), service_token)
    assert (unknown.status_code, unknown.json()) == (404, {"error": "unknown_user"})
    service = invite(backchannel, claims(service_token)["sub"], service_token)
    assert (service.status_code, service.json()) == (409, {"error": "not_local"})


def test_a_realm_without_a_mail_server_or_whose_server_fails_sends_no_invitation(
    backchannel: httpx2.Client, service_token: str, local_account: Account
) -> None:
    made = link_of(backchannel, local_account.id, service_token)
    assert made.status_code == 200, made.text
    # An installation without a mail server gives the link by hand (WF-CMP-0030).
    with mail_server({}):
        none = invite(backchannel, local_account.id, service_token)
    assert (none.status_code, none.json()) == (409, {"error": "no_mail_server"})
    with mail_server(UNREACHABLE_MAIL_SERVER):
        failing = invite(backchannel, local_account.id, service_token)
    assert (failing.status_code, failing.json()) == (502, {"error": "not_sent"})
    # The invitation that did not leave replaced nothing: the link obtained before still serves.
    kept = Browser().get(made.json()["url"])
    assert kept.status_code == 200, kept.text


def test_an_account_of_a_provider_is_refused_a_password_by_the_console(
    keycloak: httpx2.Client, admin: httpx2.Client, local_account: Account
) -> None:
    # The rule local-account-only of the extension (#650): a password the policy takes otherwise.
    relay(admin, local_account)
    response = admin.put(
        f"/users/{local_account.id}/reset-password",
        json={"type": "password", "value": PASSWORD, "temporary": False},
    )
    assert response.status_code == 400, response.text
    assert response.json() == LOCAL_ACCOUNT_ONLY_REFUSAL
    assert password_grant(keycloak, local_account, PASSWORD).status_code == 400


@contextmanager
def directory_unsynced() -> Generator[None]:
    """Have the realm keep what is changed of the persons of the directory, then as it was.

    The directory of the platform is read only, which Keycloak says before any rule of the policy;
    ``UNSYNCED``, what the administration API changes of a person the realm keeps is not written to
    the directory: a password is left to the realm, and to its policy. The mode is restored whatever
    the body does.
    """
    with administering() as realm:
        (directory,) = realm.get(
            "/components", params={"type": "org.keycloak.storage.UserStorageProvider"}
        ).json()

        def edit_mode(mode: list[str]) -> None:
            config = {**directory["config"], "editMode": mode}
            done = realm.put(f"/components/{directory['id']}", json={**directory, "config": config})
            assert done.status_code == 204, done.text

        edit_mode(["UNSYNCED"])
        try:
            yield
        finally:
            edit_mode(directory["config"]["editMode"])


def test_an_account_of_the_directory_is_refused_a_password_by_the_console(
    admin: httpx2.Client,
) -> None:
    # The rule local-account-only of the extension (#650), not the read-only directory, refuses it.
    found = admin.get("/users", params={"email": DIRECTORY_EMAIL, "exact": "true"}).json()
    assert [user["email"] for user in found] == [DIRECTORY_EMAIL]
    with directory_unsynced():
        response = admin.put(
            f"/users/{found[0]['id']}/reset-password",
            json={"type": "password", "value": PASSWORD, "temporary": False},
        )
    assert response.status_code == 400, response.text
    assert response.json() == LOCAL_ACCOUNT_ONLY_REFUSAL


def front_login_page(browser: Browser) -> httpx2.Response:
    """Open the login page of the realm the front sends a person to."""
    front = required(FRONT_ADDRESS_VARIABLE).rstrip("/")
    query = {
        "client_id": "waterfall-front",
        "response_type": "code",
        "scope": "openid",
        "redirect_uri": f"{front}/auth/callback",
        "state": secrets.token_urlsafe(16),
        "code_challenge": secrets.token_urlsafe(43),
        "code_challenge_method": "S256",
    }
    realm = required(ADDRESS_VARIABLE).rstrip("/")
    page = browser.get(f"{realm}/realms/{REALM}/protocol/openid-connect/auth?{urlencode(query)}")
    assert page.status_code == 200, page.text
    return page


# The link of the login page to the page of a forgotten password.
FORGOTTEN_LINK = re.compile(r'href="([^"]*login-actions/reset-credentials[^"]*)"')


def ask_forgotten(browser: Browser, account: Account) -> None:
    """Ask the page of a forgotten password, from the login page of the front, to mail a link."""
    login = front_login_page(browser)
    forgotten = FORGOTTEN_LINK.search(login.text)
    assert forgotten is not None, login.text
    asked = browser.get(urljoin(str(login.request.url), html.unescape(forgotten.group(1))))
    sent = browser.submit(asked, {"username": account.email})
    assert sent.status_code == 200, sent.text


@contextmanager
def forgotten_password_withheld() -> Generator[None]:
    """Have the realm offer no page of a forgotten password for a while, then as it was."""
    with administering() as realm:

        def offer(settings: dict[str, bool]) -> None:
            response = realm.put("", json=settings)
            assert response.status_code == 204, response.text

        kept = {"resetPasswordAllowed": realm.get("").json()["resetPasswordAllowed"]}
        offer({"resetPasswordAllowed": False})
        try:
            yield
        finally:
            offer(kept)


@pytest.mark.story("US-5060")
def test_the_login_page_carries_no_link_to_a_forgotten_password_unless_the_realm_offers_it(
    realm_admin: httpx2.Client,
) -> None:
    # « Sans la variable, la page de connexion ne porte pas le lien de réinitialisation » : the
    # realm reads WATERFALL_KEYCLOAK_RESET_PASSWORD, true on this platform, whose realm has a mail
    # server, false in production unless the operator says otherwise; the login theme follows it.
    assert realm_admin.get("").json()["resetPasswordAllowed"] is True
    offered = front_login_page(Browser())
    assert FORGOTTEN_LINK.search(offered.text), offered.text
    with forgotten_password_withheld():
        withheld = front_login_page(Browser())
    assert 'id="kc-form-login"' in withheld.text, withheld.text
    assert "reset-credentials" not in withheld.text


def test_an_account_of_a_provider_is_refused_a_password_by_a_forgotten_one(
    keycloak: httpx2.Client, admin: httpx2.Client, local_account: Account
) -> None:
    # The page of a forgotten password mails a person relayed by a provider a link as it mails a
    # local account; the rule refuses the password she would set by it, in the words of the login
    # theme (#650).
    relay(admin, local_account)
    browser = Browser()
    ask_forgotten(browser, local_account)
    form = browser.get(mailed_link(local_account.email, whole=True))
    assert 'name="password-new"' in form.text, form.text
    refused = browser.submit(form, {"password-new": PASSWORD, "password-confirm": PASSWORD})
    assert refused.status_code == 200, refused.text
    assert LOCAL_ACCOUNT_ONLY in html.unescape(refused.text)
    assert password_grant(keycloak, local_account, PASSWORD).status_code == 400
