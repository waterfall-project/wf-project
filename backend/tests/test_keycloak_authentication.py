# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The API and the Keycloak of the service platform: its tokens, its accounts, its sessions.

Run by ``make test-keycloak``, with the variables of ``test_keycloak_platform.py``, and
``WATERFALL_FRONT_CLIENT_SECRET`` and ``WATERFALL_TEST_FRONT_ADDRESS``, the client of the front
and its address, with which a person signs in as the front signs her in: the authorization code
flow with PKCE. The API is served in the process of the tests, on a database of their own. A local
account created from Waterfall is created in the realm, and its invitation read in Mailpit.
"""

import base64
import hashlib
import secrets
import time
from contextlib import closing, contextmanager
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import UUID

import httpx2
import pytest
from access_rows import role
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, insert, select
from support import ContractClient, Logs, Watching, captured_logs, nowhere, raw_account
from test_keycloak_platform import (
    ADDRESS_VARIABLE,
    DIRECTORY_EMAIL,
    EXTENSION_ACTION,
    EXTERNAL_PROVIDER,
    PASSWORD,
    REALM,
    TEST_CLIENT,
    UNREACHABLE_MAIL_SERVER,
    Account,
    Browser,
    action_token,
    claims,
    mail_server,
    mailed_link,
    required,
    served_settings,
    set_password,
)

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.users import interface
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import AuditEntry
from waterfall.platform.correlation import HEADER
from waterfall.platform.errors import UnprocessableError
from waterfall.platform.keycloak import IdentityProviderError, Keycloak
from waterfall.platform.keycloak_admin import KeycloakAdmin, LocalIdentity, refused_identity

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator

    from openapi_core import OpenAPI

    from waterfall.platform.database import Database
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.keycloak

FRONT_CREDENTIAL_VARIABLE = "WATERFALL_FRONT_CLIENT_SECRET"
FRONT_ADDRESS_VARIABLE = "WATERFALL_TEST_FRONT_ADDRESS"
FRONT_CLIENT = "waterfall-front"
# The person of the directory of test and of the external provider, with their development
# passwords (deploy/keycloak/development/).
DIRECTORY_CREDENTIAL = "development-only-directory-password"
EXTERNAL_USERNAME = "camille.externe"
EXTERNAL_CREDENTIAL = "development-only-external-password"
ME = "/api/v1/me"
# An identifier the realm gives to no account.
NOBODY = "00000000-0000-4000-8000-000000000000"


class FrontBrowser(Browser):
    """A browser that signs in to the front: it stops where Keycloak sends it back to the front.

    It keeps the cookies of each realm apart by their path, as a browser does: the realm of
    Waterfall and the provider it relays to set cookies of the same names.
    """

    def __init__(self) -> None:
        """Start without a cookie."""
        super().__init__()
        self.jar: dict[tuple[str, str], str] = {}

    def _send(self, method: str, url: str, data: dict[str, str] | None = None) -> httpx2.Response:
        path = urlsplit(url).path
        # The cookie of the longest path is sent when two have one name.
        scoped = sorted(self.jar.items(), key=lambda item: len(item[0][0]))
        sent = {name: value for (scope, name), value in scoped if path.startswith(scope)}
        cookie = "; ".join(f"{name}={value}" for name, value in sent.items())
        response = httpx2.request(method, url, data=data, headers={"Cookie": cookie}, timeout=30)
        for header in response.headers.get_list("set-cookie"):
            pair, *attributes = header.split(";")
            name, value = pair.split("=", 1)
            paths = [part.split("=", 1)[1] for part in attributes if "path=" in part.lower()]
            self.jar[(paths[0].strip() if paths else "/", name.strip())] = value
        return response

    @staticmethod
    def authorization(**hints: str) -> tuple[str, str]:
        """Give where the front sends a person to sign in, ``hints`` added, and the PKCE verifier.

        A hint is a parameter the front may add: ``kc_idp_hint``, the provider the realm relays
        to; ``prompt``, whether the realm asks for the identifiers again (#855).
        """
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        query = {
            "client_id": FRONT_CLIENT,
            "response_type": "code",
            "scope": "openid",
            "redirect_uri": callback(),
            "state": secrets.token_urlsafe(16),
            "code_challenge": challenge.decode().rstrip("="),
            "code_challenge_method": "S256",
            **hints,
        }
        return f"{realm_address()}/protocol/openid-connect/auth?{urlencode(query)}", verifier

    def login_page(self, **hints: str) -> tuple[httpx2.Response, str]:
        """Open the login page the front sends a person to; give it and the verifier of PKCE."""
        address, verifier = self.authorization(**hints)
        page = self.get(address)
        assert page.status_code == 200, page.text
        return page, verifier

    def returned(self, response: httpx2.Response) -> str:
        """Follow the realm up to the return address of the front; give the code it carries."""
        while not response.headers.get("Location", "").startswith(callback()):
            assert response.status_code in {302, 303}, response.text
            response = self._send("GET", response.headers["Location"])
        return parse_qs(urlsplit(response.headers["Location"]).query)["code"][0]

    def sign_in(self, username: str, password: str, **hints: str) -> tuple[str, str]:
        """Sign in through the login page of the realm, or of the provider it relays to.

        Give the code the front receives on its return address, and the verifier of PKCE that
        goes with it.
        """
        page, verifier = self.login_page(**hints)
        fields = {"username": username, "password": password}
        return self.returned(self.submit(page, fields)), verifier

    def signed_in_again(self) -> tuple[str, str]:
        """Ask for a code as the front does once more, without a page: the realm's session lives."""
        address, verifier = self.authorization()
        return self.returned(self._send("GET", address)), verifier


def realm_address() -> str:
    """Give where the browser reaches the realm of Waterfall."""
    return f"{required(ADDRESS_VARIABLE).rstrip('/')}/realms/{REALM}"


def callback() -> str:
    """Give the return address of the front, where Keycloak sends the code."""
    return f"{required(FRONT_ADDRESS_VARIABLE).rstrip('/')}/auth/callback"


def front_grant(**fields: str) -> httpx2.Response:
    """Ask the realm for tokens as the front does, with its secret."""
    return httpx2.post(
        f"{realm_address()}/protocol/openid-connect/token",
        data={
            "client_id": FRONT_CLIENT,
            "client_secret": required(FRONT_CREDENTIAL_VARIABLE),
            **fields,
        },
        timeout=30,
    )


def tokens_of(username: str, password: str, *, provider: str | None = None) -> dict[str, Any]:
    """Sign a person in through the front, and give the tokens the front holds for her."""
    hints = {} if provider is None else {"kc_idp_hint": provider}
    return exchanged(*FrontBrowser().sign_in(username, password, **hints))


def exchanged(code: str, verifier: str) -> dict[str, Any]:
    """Exchange the code the front received for its tokens, as the front does."""
    response = front_grant(
        grant_type="authorization_code", code=code, redirect_uri=callback(), code_verifier=verifier
    )
    assert response.status_code == 200, response.text
    return cast("dict[str, Any]", response.json())


def refreshed(refresh_token: str) -> httpx2.Response:
    """Exchange a refresh token for new tokens, as the front does."""
    return front_grant(grant_type="refresh_token", refresh_token=refresh_token)


def bearer(tokens: dict[str, Any]) -> dict[str, str]:
    """Give the header with which the front carries the access token to the API."""
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def served_api(contract: OpenAPI, database: Database, keycloak: Keycloak) -> ContractClient:
    """Give a client of the API on ``database`` and the Keycloak of the platform, watched (#669)."""
    watching = Watching(keycloak, served_settings(), database)
    app = create_app(Services(database, keycloak, watching, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@contextmanager
def service_admin(settings: ServiceSettings) -> Generator[httpx2.Client]:
    """Reach the administration API of the realm as the service account, as the API does."""
    token = httpx2.post(
        f"{realm_address()}/protocol/openid-connect/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "waterfall-service",
            "client_secret": settings.service_client_secret.get_secret_value(),
        },
        timeout=30,
    ).json()["access_token"]
    base = realm_address().replace("/realms/", "/admin/realms/")
    headers = {"Authorization": f"Bearer {token}"}
    with httpx2.Client(base_url=base, headers=headers, timeout=30) as client:
        yield client


@contextmanager
def collected(admin: httpx2.Client, database: Database) -> Generator[list[str]]:
    """Collect the accounts a test creates in the realm, and remove them after.

    Those Waterfall holds, created by an account, are removed without being collected.
    """
    subjects: list[str] = []
    yield subjects
    with database.transaction() as session:
        created = select(UserAccount.idp_subject).where(UserAccount.created_by.is_not(None))
        subjects.extend(session.scalars(created))
    for subject in subjects:
        admin.delete(f"/users/{subject}")


@pytest.fixture(scope="module")
def settings() -> ServiceSettings:
    """Give the settings of an API served on the Keycloak of the platform."""
    return served_settings()


@contextmanager
def realm_logs() -> Generator[Logs]:
    """Capture the logs in memory, the secrets of the realm masked, then restore them.

    The fixture of ``conftest.py`` stays clear of the environment, and this one reads the secrets
    of the realm as ``served_settings`` does (#935). The fixture ``logs`` of the Keycloak tests
    gives it, here and in ``test_keycloak_sign_in.py``.
    """
    with captured_logs(served_settings().secret_values()) as captured:
        yield captured


@pytest.fixture
def logs() -> Iterator[Logs]:
    """Give the logs of the realm, captured."""
    with realm_logs() as captured:
        yield captured


@pytest.fixture
def keycloak(settings: ServiceSettings) -> Iterator[Keycloak]:
    """Give the client of the realm the API reaches."""
    client = Keycloak(settings)
    yield client
    client.close()


@pytest.fixture
def keycloak_admin(keycloak: Keycloak, settings: ServiceSettings, database: Database) -> Watching:
    """Give the client of the administration API of the realm the API reaches, watched (#669)."""
    return Watching(keycloak, settings, database)


@pytest.fixture
def api(
    contract: OpenAPI, database: Database, keycloak: Keycloak, keycloak_admin: Watching
) -> ContractClient:
    """Give a client of the API on the database of the test and the Keycloak of the platform."""
    app = create_app(Services(database, keycloak, keycloak_admin, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def admin(settings: ServiceSettings) -> Iterator[httpx2.Client]:
    """Reach the administration API of the realm as the service account, as the API does."""
    with service_admin(settings) as client:
        yield client


def with_password(admin: httpx2.Client, first_name: str, last_name: str) -> Account:
    """Make a local account of the realm with a password, which its test removes."""
    email = f"test-{secrets.token_hex(6)}@example.org"
    response = admin.post(
        "/users",
        json={
            "username": email,
            "email": email,
            "firstName": first_name,
            "lastName": last_name,
            "enabled": True,
        },
    )
    assert response.status_code == 201, response.text
    user_id = response.headers["Location"].rsplit("/", 1)[-1]
    set_password(admin, user_id, PASSWORD)
    return Account(user_id, email)


@pytest.fixture
def local_account(admin: httpx2.Client) -> Iterator[Account]:
    """Make a local account of the realm with a password, and remove it after."""
    made = with_password(admin, "Claude", "Locale")
    yield made
    admin.delete(f"/users/{made.id}")


def known(database: Database, account: Account, **overrides: object) -> dict[str, Any]:
    """Give Waterfall the account the realm holds, as the creation of a local account does."""
    row = raw_account(email=account.email, idp_subject=account.id, **overrides)
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**row))
    return row


@pytest.mark.requirement("WF-ARC-0030-A")
def test_a_refresh_token_already_used_is_refused(local_account: Account) -> None:
    tokens = tokens_of(local_account.email, PASSWORD)
    renewed = refreshed(tokens["refresh_token"])
    assert renewed.status_code == 200, renewed.text
    # Its use gave a new one, and it serves no more.
    assert renewed.json()["refresh_token"] != tokens["refresh_token"]
    again = refreshed(tokens["refresh_token"])
    assert (again.status_code, again.json()["error"]) == (400, "invalid_grant")


def test_a_refreshed_token_keeps_the_moment_of_the_sign_in(local_account: Account) -> None:
    # The API dates a token by its sign-in, ``auth_time``, which the scope ``basic`` of the front
    # gives it and a refresh does not move: a session a closing missed stays refused (#835).
    tokens = tokens_of(local_account.email, PASSWORD)
    time.sleep(1.1)
    renewed = refreshed(tokens["refresh_token"])
    assert renewed.status_code == 200, renewed.text
    first, then = claims(tokens["access_token"]), claims(renewed.json()["access_token"])
    assert then["iat"] > first["iat"]
    assert then["auth_time"] == first["auth_time"] <= first["iat"]


def test_an_access_token_of_the_realm_names_the_account_waterfall_holds(
    api: ContractClient, database: Database, local_account: Account
) -> None:
    row = known(database, local_account)
    response = api.get(ME, headers=bearer(tokens_of(local_account.email, PASSWORD)))
    assert response.status_code == 200, response.text
    assert (response.json()["user_id"], response.json()["origin"]) == (str(row["id"]), "local")


def test_a_deactivated_account_is_refused_with_a_token_of_the_realm(
    api: ContractClient, database: Database, local_account: Account
) -> None:
    known(database, local_account, state="deactivated")
    response = api.get(ME, headers=bearer(tokens_of(local_account.email, PASSWORD)))
    assert (response.status_code, response.json()["code"]) == (401, "ACCOUNT_DEACTIVATED")


def created(database: Database, tokens: dict[str, Any]) -> interface.Account | None:
    """Read the account Waterfall holds for the person the tokens are lent to."""
    with database.transaction() as session:
        return interface.read_account_of_subject(session, claims(tokens["access_token"])["sub"])


def test_a_person_of_the_directory_is_created_without_any_role_at_her_first_request(
    api: ContractClient, database: Database, admin: httpx2.Client
) -> None:
    tokens = tokens_of(DIRECTORY_EMAIL, DIRECTORY_CREDENTIAL)
    assert created(database, tokens) is None
    response = api.get(ME, headers=bearer(tokens))
    assert response.status_code == 200, response.text
    # A special-use domain, `.test`: the address is given back as the provider transmits it.
    assert (response.json()["email"], response.json()["origin"]) == (DIRECTORY_EMAIL, "directory")
    account = created(database, tokens)
    assert account is not None
    # With the names and the address the provider transmits (WF-ADM-0180): the first name is the
    # directory's givenName, not its cn (#667).
    held = admin.get(f"/users/{account.subject}").json()
    assert (held["firstName"], held["lastName"]) == ("Dominique", "Annuaire")
    assert (account.email, account.first_name, account.last_name, account.origin) == (
        DIRECTORY_EMAIL,
        "Dominique",
        "Annuaire",
        "directory",
    )
    assert (account.is_active, account.created_by) == (True, None)
    # Inscribed by the platform, under the correlation of the request that admitted her (#703).
    with database.transaction() as session:
        inscribed = session.execute(
            select(AuditEntry.action, AuditEntry.actor_user_id, AuditEntry.correlation_id).where(
                AuditEntry.object_id == account.user_id
            )
        ).all()
    assert [tuple(row) for row in inscribed] == [("user_create", None, response.headers[HEADER])]


def test_a_person_relayed_by_an_external_provider_is_created_without_any_role(
    api: ContractClient, database: Database
) -> None:
    tokens = tokens_of(EXTERNAL_USERNAME, EXTERNAL_CREDENTIAL, provider=EXTERNAL_PROVIDER)
    response = api.get(ME, headers=bearer(tokens))
    assert response.status_code == 200, response.text
    assert response.json()["email"] == "camille.externe@external.test"
    account = created(database, tokens)
    assert account is not None
    assert (account.email, account.origin, account.created_by) == (
        "camille.externe@external.test",
        "identity_provider",
        None,
    )


def test_a_local_account_of_the_realm_unknown_to_waterfall_is_refused(
    api: ContractClient, local_account: Account
) -> None:
    # A local account is created from Waterfall, never at its first request (WF-ADM-0070): one
    # Waterfall did not create is not admitted, and was never deactivated (#664).
    response = api.get(ME, headers=bearer(tokens_of(local_account.email, PASSWORD)))
    assert (response.status_code, response.json()["code"]) == (401, "ACCOUNT_NOT_ADMITTED")


def test_a_token_the_realm_lends_to_another_client_than_the_front_is_refused(
    api: ContractClient, database: Database, local_account: Account
) -> None:
    # The client of test of the development platform, which a password signs in to (#644): its
    # tokens are not for the API, whose audience they do not name.
    known(database, local_account)
    lent = httpx2.post(
        f"{realm_address()}/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": TEST_CLIENT,
            "username": local_account.email,
            "password": PASSWORD,
        },
        timeout=30,
    )
    assert lent.status_code == 200, lent.text
    response = api.get(ME, headers=bearer(lent.json()))
    assert (response.status_code, response.json()["code"]) == (401, "SESSION_REQUIRED")


def test_a_service_account_with_another_secret_is_a_defect_of_the_platform(
    keycloak: Keycloak, settings: ServiceSettings
) -> None:
    wrong = settings.model_copy(update={"service_client_secret": SecretStr("not-the-secret")})
    with pytest.raises(IdentityProviderError, match="answered 401"):
        KeycloakAdmin(keycloak, wrong).close_sessions(NOBODY)


def test_an_account_the_realm_does_not_hold_is_read_as_none_and_has_no_session(
    keycloak_admin: KeycloakAdmin,
) -> None:
    assert keycloak_admin.read_account(NOBODY) is None
    keycloak_admin.close_sessions(NOBODY)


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


# --- A local account created from Waterfall (US-0360) ------------------------------------------

USERS = "/api/v1/users"


def new_address() -> str:
    """Give an address no account holds, in capitals where the person wrote some."""
    return f"Jeanne.{secrets.token_hex(6)}@Mairie.test"


def changing_accounts(database: Database, account: Account) -> dict[str, str]:
    """Make an account of the realm one Waterfall knows, which may change the accounts.

    It may give roles as well. Give the header of its token.
    """
    row = known(database, account)
    role(
        database,
        "Gestion des comptes",
        permissions=("users.read", "users.write", "access_roles.write"),
        holders=(row["id"],),
    )
    return bearer(tokens_of(account.email, PASSWORD))


@pytest.fixture
def administrator(database: Database, local_account: Account) -> dict[str, str]:
    """Make the caller an account Waterfall knows, which may change the accounts; give its token."""
    return changing_accounts(database, local_account)


@pytest.fixture
def in_realm(admin: httpx2.Client, database: Database) -> Iterator[list[str]]:
    """Collect the accounts a test creates in the realm, and remove them after."""
    with collected(admin, database) as subjects:
        yield subjects


def subject_of(database: Database, user_id: str) -> str:
    """Read the subject under which the provider holds an account Waterfall holds."""
    with database.transaction() as session:
        return session.get_one(UserAccount, UUID(user_id)).idp_subject


def jeanne(email: str, **more: object) -> dict[str, object]:
    """Give the body of the creation of Jeanne Montgolfier's account."""
    return {"last_name": "Montgolfier", "first_name": "Jeanne", "email": email, **more}


@pytest.mark.requirement("WF-ADM-0070-A")
@pytest.mark.usefixtures("in_realm")
def test_a_local_account_created_from_waterfall_exists_in_the_identity_provider(
    api: ContractClient,
    database: Database,
    admin: httpx2.Client,
    administrator: dict[str, str],
    keycloak_admin: Watching,
) -> None:
    # « Un compte local créé depuis Waterfall existe dans le fournisseur d'identité, sans rôle. »
    email = new_address()
    response = api.post(USERS, headers=administrator, json=jeanne(email))
    assert response.status_code == 201, response.text
    body = response.json()
    subject = subject_of(database, body["user_id"])
    # Waterfall keeps the address as written; the realm, which identifies by it, in small letters.
    assert (body["email"], body["origin"], body["access_role_ids"]) == (email, "local", [])
    held = admin.get(f"/users/{subject}").json()
    assert held["email"] == held["username"] == email.lower()
    assert (held["firstName"], held["lastName"]) == ("Jeanne", "Montgolfier")
    # A local account of the realm: neither read from a directory nor relayed, enabled, and
    # without a password until its holder sets one.
    assert (held.get("federationLink"), held["enabled"]) == (None, True)
    assert admin.get(f"/users/{subject}/federated-identity").json() == []
    assert admin.get(f"/users/{subject}/credentials").json() == []
    # Invited by the extension, with a link of its own (#651), which the answer says (#816).
    assert action_token(mailed_link(email.lower()))["typ"] == EXTENSION_ACTION
    assert body["invitation_sent"] is True
    # Keycloak is asked with no connection of the database held (#669).
    assert keycloak_admin.held == [("create_account", 0), ("send_invitation", 0)]
    # Roles sent in the body are ignored (#1732), roles and groups alike. The caller holds
    # access_roles.write; users.write alone: test_users_writes.py, who_changes_the_accounts_alone.
    given = role(database, "Administrateur", permissions=("users.write", "access_roles.write"))
    other = api.post(
        USERS, headers=administrator, json=jeanne(new_address(), access_role_ids=[str(given)])
    )
    assert (other.status_code, other.json()["access_role_ids"]) == (201, []), other.text
    pair = (subject, subject_of(database, other.json()["user_id"]))
    mappings = [admin.get(f"/users/{one}/role-mappings").json() for one in pair]
    assert mappings[0] == mappings[1]
    assert [admin.get(f"/users/{one}/groups").json() for one in pair] == [[], []]


@pytest.mark.parametrize(
    ("sent", "pointers"),
    [
        ({"email": "jeanne..x@mairie.test"}, ["/email"]),
        ({"last_name": "Montgolfier (Durand)"}, ["/last_name"]),
        (
            {"last_name": "Montgolfier (Durand)", "first_name": "Jeanne (J.)"},
            ["/last_name", "/first_name"],
        ),
    ],
    ids=["an address", "a name", "both names"],
)
def test_a_value_the_user_profile_of_the_provider_refuses_is_refused_on_its_field(
    api: ContractClient,
    admin: httpx2.Client,
    administrator: dict[str, str],
    sent: dict[str, str],
    pointers: list[str],
) -> None:
    # Waterfall receives the address and the names; the user profile of the realm does not. Two
    # fields refused at once are each named, in the order the realm names them (#822).
    body = {**jeanne(new_address()), **sent}
    response = api.post(USERS, headers=administrator, json=body)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["fields"]) == (
        "VALIDATION_FAILED",
        [{"pointer": pointer, "code": "VALIDATION_FAILED"} for pointer in pointers],
    )
    # Neither in Waterfall, where the administrator is alone, nor in the realm.
    assert api.get(USERS, headers=administrator).json()["meta"]["total"] == 1
    address = str(body["email"]).lower()
    assert admin.get("/users", params={"email": address, "exact": "true"}).json() == []


def refusal_of_the_realm(document: dict[str, object]) -> httpx2.Response:
    """Give the 400 the realm answers a creation of an account with, as it words it."""
    request = httpx2.Request("POST", f"{realm_address()}/users")
    return httpx2.Response(400, json=document, request=request)


def test_the_username_and_the_address_refused_together_are_one_field() -> None:
    refused = refused_identity(
        refusal_of_the_realm(
            {"errors": [{"field": "username"}, {"field": "email"}, {"field": "lastName"}]}
        )
    )
    assert isinstance(refused, UnprocessableError)
    assert [(fault.pointer, fault.code) for fault in refused.fields] == [
        ("/email", "VALIDATION_FAILED"),
        ("/last_name", "VALIDATION_FAILED"),
    ]


@pytest.mark.parametrize(
    "document",
    [
        {"field": "department", "errorMessage": "error-user-attribute-required"},
        {"errors": [{"field": "department"}, {"field": "phone"}]},
        {"errorMessage": "Could not create user"},
    ],
    ids=["an attribute required besides", "two of them", "no field"],
)
def test_a_refusal_of_the_realm_that_names_no_field_of_the_identity_is_a_defect(
    document: dict[str, object],
) -> None:
    # No value the user could correct: an attribute the profile of the realm requires, which the
    # identity does not carry, is a defect of the platform, never a 422 on the whole body (#822).
    refused = refused_identity(refusal_of_the_realm(document))
    assert isinstance(refused, IdentityProviderError)
    assert "answered 400 on no field of the identity" in str(refused)


class Proxied(Keycloak):
    """The client of the realm behind a proxy that answers 502 for the extension of Waterfall."""

    def send(self, method: str, path: str, **options: Any) -> httpx2.Response:
        """Answer the invitation as a proxy whose Keycloak failed; send any other request."""
        if path.endswith("/invitation"):
            request = httpx2.Request(method, f"{realm_address()}{path}")
            return httpx2.Response(502, text="Bad Gateway", request=request)
        return super().send(method, path, **options)


def test_a_proxy_that_answers_the_invitation_by_a_502_is_said_as_keycloak_failing(
    settings: ServiceSettings, logs: Logs
) -> None:
    # The extension says by a 502 that the mail server failed, with its own error; a proxy before
    # Keycloak says by one that Keycloak did, which is logged with its status (#822).
    with closing(Proxied(settings)) as proxied:
        assert KeycloakAdmin(proxied, settings).send_invitation(NOBODY) == "provider_unavailable"
    (record,) = logs.named("identity_provider.failed")
    assert (record["status"], record["level"]) == (502, "warning")


@pytest.mark.requirement("WF-ADM-0050-A")
def test_an_account_whose_address_an_account_of_the_provider_holds_is_not_created(
    api: ContractClient, database: Database, administrator: dict[str, str]
) -> None:
    # A person of the directory that Waterfall does not know yet: the realm holds her address.
    response = api.post(USERS, headers=administrator, json=jeanne(DIRECTORY_EMAIL.upper()))
    assert response.status_code == 409, response.text
    body = response.json()
    assert (body["code"], body["fields"]) == (
        "ALREADY_EXISTS",
        [{"pointer": "/email", "code": "ALREADY_EXISTS"}],
    )
    with database.transaction() as session:
        assert session.scalar(select(func.count()).select_from(UserAccount)) == 1


class Racing(KeycloakAdmin):
    """The administration client of the service, whose creation another one overtakes.

    Between the checks of the creation and the provider's answer, another administrator creates
    the account of that address, in Waterfall and in the provider: the provider refuses this one.
    """

    def __init__(self, keycloak: Keycloak, settings: ServiceSettings, database: Database) -> None:
        """Write the other account in ``database``; none is written yet."""
        super().__init__(keycloak, settings)
        self.database = database
        self.holder: UUID | None = None

    def create_account(self, identity: LocalIdentity) -> str | None:
        """Write the other account of the address, then answer as the provider that holds it."""
        row = raw_account(email=identity.email)
        with self.database.transaction() as session:
            session.execute(insert(UserAccount).values(**row))
        self.holder = cast("UUID", row["id"])
        return None


def test_the_account_that_overtook_a_creation_in_the_provider_is_named(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    settings: ServiceSettings,
    administrator: dict[str, str],
) -> None:
    racing = Racing(keycloak, settings, database)
    app = create_app(Services(database, keycloak, racing, *nowhere()))
    client = ContractClient(TestClient(app, raise_server_exceptions=False), contract)
    response = client.post(USERS, headers=administrator, json=jeanne(new_address()))
    assert response.status_code == 409, response.text
    assert response.json()["fields"] == [
        {
            "pointer": "/email",
            "code": "ALREADY_EXISTS",
            "params": {"conflicting_object_id": str(racing.holder)},
        }
    ]


class Taking(Watching):
    """The administration client of the service, during whose creation of an account another takes.

    Between the checks of the creation and its writing, once the provider created the account,
    another one of that address is written in Waterfall, which refuses the account created.
    """

    def __init__(self, keycloak: Keycloak, settings: ServiceSettings, database: Database) -> None:
        """Write the other account in ``database`` at the creation of an account."""
        super().__init__(keycloak, settings, database)
        self.database = database
        self.subjects: list[str] = []
        self.holder: UUID | None = None

    def create_account(self, identity: LocalIdentity) -> str | None:
        """Create the account, then write in Waterfall the other account of its address."""
        subject = super().create_account(identity)
        assert subject is not None
        self.subjects.append(subject)
        row = raw_account(email=identity.email)
        with self.database.transaction() as session:
            session.execute(insert(UserAccount).values(**row))
        self.holder = cast("UUID", row["id"])
        return subject


@pytest.fixture
def taken(
    contract: OpenAPI, database: Database, keycloak: Keycloak, settings: ServiceSettings
) -> tuple[ContractClient, Taking]:
    """Give a client of the API during whose creation of an account another takes its address."""
    taking = Taking(keycloak, settings, database)
    app = create_app(Services(database, keycloak, taking, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract), taking


def test_an_account_waterfall_refuses_once_the_provider_created_it_is_withdrawn_from_it(
    taken: tuple[ContractClient, Taking],
    admin: httpx2.Client,
    administrator: dict[str, str],
    in_realm: list[str],
) -> None:
    client, taking = taken
    response = client.post(USERS, headers=administrator, json=jeanne(new_address()))
    assert response.status_code == 409, response.text
    (field,) = response.json()["fields"]
    assert (field["pointer"], field["params"]) == (
        "/email",
        {"conflicting_object_id": str(taking.holder)},
    )
    in_realm.extend(taking.subjects)
    statuses = [admin.get(f"/users/{subject}").status_code for subject in taking.subjects]
    assert statuses == [404]
    assert taking.held == [("create_account", 0), ("remove_account", 0)]


@pytest.mark.parametrize(
    ("server", "reason"),
    [({}, "no_mail_server"), (UNREACHABLE_MAIL_SERVER, "not_sent")],
    ids=["no mail server", "a server out of reach"],
)
@pytest.mark.usefixtures("in_realm")
def test_an_account_is_created_on_a_realm_without_a_mail_server_its_link_given_by_hand(
    api: ContractClient,
    administrator: dict[str, str],
    logs: Logs,
    server: dict[str, str],
    reason: str,
) -> None:
    # An installation without a mail server gives the link by hand (WF-CMP-0030); so does one
    # whose server does not take the mail.
    with mail_server(server):
        response = api.post(USERS, headers=administrator, json=jeanne(new_address()))
    assert response.status_code == 201, response.text
    # The answer says it, and the screen offers the link at once (#816).
    assert response.json()["invitation_sent"] is False
    (record,) = logs.named("account.invitation_not_sent")
    assert (record["user_id"], record["reason"], record["level"]) == (
        response.json()["user_id"],
        reason,
        "warning",
    )


class Failing(KeycloakAdmin):
    """The administration client of the service, behind a proxy whose Keycloak fails the invitation.

    The proxy answers a 502 with none of the codes of the extension: the provider is out of order.
    """

    def _send(self, method: str, path: str, token: str, **options: Any) -> httpx2.Response:
        """Answer the invitation by the 502 of a proxy; send any other request."""
        if path.endswith("/invitation"):
            return httpx2.Response(502, request=httpx2.Request(method, f"http://proxy{path}"))
        return super()._send(method, path, token, **options)


@pytest.fixture
def failing(
    contract: OpenAPI, database: Database, keycloak: Keycloak, settings: ServiceSettings
) -> ContractClient:
    """Give a client of the API whose provider fails every invitation."""
    app = create_app(Services(database, keycloak, Failing(keycloak, settings), *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


def test_an_account_whose_invitation_fails_is_created_all_the_same(
    failing: ContractClient, administrator: dict[str, str], logs: Logs
) -> None:
    response = failing.post(USERS, headers=administrator, json=jeanne(new_address()))
    assert (response.status_code, response.json()["invitation_sent"]) == (201, False)
    (record,) = logs.named("account.invitation_not_sent")
    assert (record["user_id"], record["reason"], record["level"]) == (
        response.json()["user_id"],
        "provider_unavailable",
        "warning",
    )


# --- An account deactivated, or withdrawn all its roles (US-0360) --------------------------------


@pytest.fixture
def colleague(admin: httpx2.Client) -> Iterator[Account]:
    """Make a second local account of the realm with a password, and remove it after."""
    made = with_password(admin, "Paul", "Durand")
    yield made
    admin.delete(f"/users/{made.id}")


type Devices = tuple[dict[str, Any], dict[str, Any]]


def signed_in_twice(database: Database, colleague: Account, permission: str) -> tuple[str, Devices]:
    """Give the colleague a role of ``permission``; give its identifier and two devices' tokens."""
    row = known(database, colleague)
    role(database, "Collègue", permissions=(permission,), holders=(row["id"],))
    office, home = (tokens_of(colleague.email, PASSWORD) for _ in range(2))
    assert office["refresh_token"] != home["refresh_token"]
    return str(row["id"]), (office, home)


@pytest.mark.requirement("WF-SEC-0020-A")
def test_the_deactivation_of_an_account_signed_in_on_two_devices_interrupts_both(
    api: ContractClient, database: Database, administrator: dict[str, str], colleague: Account
) -> None:
    # « La désactivation d'un compte connecté sur deux postes interrompt les deux à leur requête
    # suivante. » The API, which reads the account at each request, refuses it at once; the realm
    # closes the sessions of both devices: neither refreshes its tokens, which Keycloak notifies
    # the front of.
    user_id, devices = signed_in_twice(database, colleague, "planning.read")
    assert [api.get(ME, headers=bearer(device)).status_code for device in devices] == [200, 200]
    body = {"is_active": False, "lock_version": 0}
    response = api.request("PUT", f"{USERS}/{user_id}/activation", headers=administrator, json=body)
    assert response.status_code == 200, response.text
    for device in devices:
        answer = api.get(ME, headers=bearer(device))
        assert (answer.status_code, answer.json()["code"]) == (401, "ACCOUNT_DEACTIVATED")
        again = refreshed(device["refresh_token"])
        assert (again.status_code, again.json()["error"]) == (400, "invalid_grant")


@pytest.mark.requirement("WF-ARC-0030-A")
def test_an_account_withdrawn_all_its_roles_is_refused_its_next_request_and_its_sessions_closed(
    api: ContractClient, database: Database, administrator: dict[str, str], colleague: Account
) -> None:
    # « Le retrait d'un rôle prend effet à la requête suivante, sans attendre l'expiration du
    # jeton. » The withdrawal notes the closing of the sessions, as a deactivation does: the same
    # token that consulted the accounts is refused as revoked (#855); the realm closes the sessions
    # of both devices.
    user_id, devices = signed_in_twice(database, colleague, "users.read")
    assert [api.get(USERS, headers=bearer(device)).status_code for device in devices] == [200, 200]
    body: dict[str, object] = {"access_role_ids": [], "lock_version": 0}
    path = f"{USERS}/{user_id}/access-roles"
    response = api.request("PUT", path, headers=administrator, json=body)
    assert response.status_code == 200, response.text
    for device in devices:
        answer = api.get(USERS, headers=bearer(device))
        assert (answer.status_code, answer.json()["code"]) == (401, "SESSION_REVOKED")
        again = refreshed(device["refresh_token"])
        assert (again.status_code, again.json()["error"]) == (400, "invalid_grant")


def test_a_local_account_anonymized_is_removed_from_the_realm(
    api: ContractClient,
    database: Database,
    administrator: dict[str, str],
    colleague: Account,
    admin: httpx2.Client,
) -> None:
    # WF-ADM-0060: « un compte local anonymisé est en outre retiré du fournisseur d'identité »,
    # before the anonymisation is written (#856).
    row = known(database, colleague, state="deactivated")
    body = {"lock_version": 0}
    path = f"{USERS}/{row['id']}/anonymization"
    response = api.request("POST", path, headers=administrator, json=body)
    assert response.status_code == 200, response.text
    assert (response.json()["anonymized_at"] is not None, response.json()["email"]) == (True, None)
    assert admin.get(f"/users/{colleague.id}").status_code == 404
    # One the realm no longer holds — removed by an anonymisation the write refused after all —
    # is anonymised when asked again.
    gone = raw_account(email="gone@example.org", state="deactivated")
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**gone))
    path = f"{USERS}/{gone['id']}/anonymization"
    again = api.request("POST", path, headers=administrator, json=body)
    assert (again.status_code, again.json()["email"]) == (200, None)
