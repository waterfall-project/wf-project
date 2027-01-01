# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the API does of the tokens of a client of the contract (US-5270, WF-ARC-0030).

Run by ``make test-keycloak``. The two clients of the development realm, a program that acts in the
name of the person who signs in and one that acts in its own, against the API served in the process
of the tests on a database of its own. How the realm asks for the consent, and what it refuses, is
in ``test_keycloak_contract_clients.py``.
"""

from contextlib import closing
from typing import TYPE_CHECKING, Any

import pytest
from access_rows import role
from test_keycloak_authentication import (
    DIRECTORY_CREDENTIAL,
    EXTERNAL_CREDENTIAL,
    EXTERNAL_USERNAME,
    ME,
    USERS,
    bearer,
    changing_accounts,
    exchanged,
    known,
    served_api,
    service_admin,
    with_password,
)
from test_keycloak_contract_clients import (
    ConsentingBrowser,
    acting_client,
    assert_consent_asked,
    declared,
    lent,
    token,
)
from test_keycloak_platform import (
    DIRECTORY_EMAIL,
    EXTERNAL_PROVIDER,
    PASSWORD,
    Account,
    claims,
    served_settings,
)

from waterfall.platform.keycloak import Keycloak

if TYPE_CHECKING:
    from collections.abc import Iterator

    import httpx2
    from openapi_core import OpenAPI
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.keycloak

# The clients of the contract of the development realm (deploy/keycloak/development/waterfall.yaml).
PROGRAM = "contract-program"
EXTERNAL_EMAIL = "camille.externe@external.test"
SERVICE = "contract-service"
SERVICE_CREDENTIAL = "development-only-contract-service-secret"


@pytest.fixture
def api(contract: OpenAPI, database: Database) -> Iterator[ContractClient]:
    """Give a client of the API on the database of the test and the Keycloak of the platform."""
    with closing(Keycloak(served_settings())) as keycloak:
        yield served_api(contract, database, keycloak)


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
def manager(admin: httpx2.Client) -> Iterator[Account]:
    """Make the account of who changes the roles of the others, and remove it after."""
    made = with_password(admin, "Paul", "Durand")
    yield made
    admin.delete(f"/users/{made.id}")


@pytest.fixture
def never_consented(admin: httpx2.Client) -> None:
    """Withdraw the consent an earlier run left to the accounts the realm keeps between two."""
    for email in (DIRECTORY_EMAIL, EXTERNAL_EMAIL):
        for held in admin.get("/users", params={"email": email, "exact": "true"}).json():
            admin.delete(f"/users/{held['id']}/consents/{PROGRAM}")


def refusal(response: httpx2.Response) -> tuple[int, str]:
    """Give the status and the code of a refusal of the API."""
    return response.status_code, response.json()["code"]


def signed_in(
    browser: ConsentingBrowser, username: str, password: str, **hints: str
) -> dict[str, Any]:
    """Sign in through the program alone, and consent to it; give the tokens it obtains."""
    login, verifier = browser.sent(PROGRAM, **hints)
    page = browser.followed(browser.submit(login, {"username": username, "password": password}))
    assert_consent_asked(page)
    return lent(PROGRAM, browser.answer(page, "accept"), verifier)


@pytest.mark.requirement("WF-ARC-0030-A")
@pytest.mark.usefixtures("never_consented")
@pytest.mark.parametrize("origin", ["local", "directory", "identity_provider"])
def test_an_account_of_each_origin_acts_by_a_declared_client_according_to_its_roles(
    origin: str, api: ContractClient, database: Database, person: Account
) -> None:
    # « Un compte local, un compte de l’annuaire et un compte venu d’un fournisseur externe
    # obtiennent chacun un jeton, et agissent selon leurs rôles dans Waterfall. »
    browser = ConsentingBrowser()
    if origin == "local":
        known(database, person)
        held = signed_in(browser, person.email, PASSWORD)
    elif origin == "directory":
        held = signed_in(browser, DIRECTORY_EMAIL, DIRECTORY_CREDENTIAL)
    else:
        held = signed_in(
            browser, EXTERNAL_USERNAME, EXTERNAL_CREDENTIAL, kc_idp_hint=EXTERNAL_PROVIDER
        )
    assert claims(held["access_token"])["azp"] == PROGRAM
    program = bearer(held)
    me = api.get(ME, headers=program)
    assert me.status_code == 200, me.text
    assert me.json()["origin"] == origin
    assert refusal(api.get(USERS, headers=program)) == (404, "NOT_FOUND")
    role(database, "Lecture", permissions=("users.read",), holders=(me.json()["user_id"],))
    assert api.get(USERS, headers=program).status_code == 200


@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.story("US-5270")
def test_a_person_obtains_by_a_declared_client_what_she_obtains_by_the_front_and_no_more(
    api: ContractClient, database: Database, person: Account
) -> None:
    # « Un client déclaré, au nom d'une personne, obtient par le contrat ce que cette personne
    # obtient par le front, et se voit refuser ce qui lui est refusé. »
    row = known(database, person)
    role(database, "Lecture", permissions=("users.read",), holders=(row["id"],))
    browser = ConsentingBrowser()
    program = bearer(signed_in(browser, person.email, PASSWORD))
    front = bearer(exchanged(*browser.signed_in_again()))
    for path in (ME, USERS):
        answers = [api.get(path, headers=headers) for headers in (front, program)]
        assert [answer.status_code for answer in answers] == [200, 200]
        assert answers[0].json() == answers[1].json()
    body = {"last_name": "Montgolfier", "first_name": "Jeanne", "email": "jeanne@mairie.test"}
    for headers in (front, program):
        refused = api.post(USERS, headers=headers, json=body)
        assert refusal(refused) == (403, "PERMISSION_MISSING")


@pytest.mark.requirement("WF-ARC-0030-A")
def test_a_role_withdrawn_is_missed_at_the_next_request_of_a_declared_client(
    api: ContractClient, database: Database, person: Account, manager: Account
) -> None:
    # « Le retrait d’un rôle prend effet à la requête suivante, sans attendre l’expiration du
    # jeton. » Another role stays: the token is still that of the account, without the permission.
    row = known(database, person)
    role(database, "Lecture", permissions=("users.read",), holders=(row["id"],))
    kept = role(database, "Planning", permissions=("planning.read",), holders=(row["id"],))
    program = bearer(signed_in(ConsentingBrowser(), person.email, PASSWORD))
    assert api.get(USERS, headers=program).status_code == 200
    withdrawn = api.request(
        "PUT",
        f"{USERS}/{row['id']}/access-roles",
        headers=changing_accounts(database, manager),
        json={"access_role_ids": [str(kept)], "lock_version": 1},
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert refusal(api.get(USERS, headers=program)) == (404, "NOT_FOUND")
    assert api.get(ME, headers=program).status_code == 200


@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.story("US-5270")
def test_a_token_lent_to_a_client_not_declared_for_the_api_is_refused(
    api: ContractClient, database: Database, person: Account
) -> None:
    # « Un jeton délivré à un client non déclaré pour l'API est refusé. »
    known(database, person)
    browser = ConsentingBrowser()
    program = bearer(signed_in(browser, person.email, PASSWORD))
    assert api.get(ME, headers=program).status_code == 200
    with declared(acting_client(defaultClientScopes=["basic"])) as (_, client_id):
        undeclared = lent(client_id, *browser.sent(client_id))
    assert refusal(api.get(ME, headers=bearer(undeclared))) == (401, "SESSION_REQUIRED")


@pytest.mark.story("US-5270")
def test_a_service_account_waterfall_does_not_know_is_refused(api: ContractClient) -> None:
    given = token(SERVICE, grant_type="client_credentials", client_secret=SERVICE_CREDENTIAL)
    assert given.status_code == 200, given.text
    read = claims(given.json()["access_token"])
    assert (read["azp"], read["aud"]) == (SERVICE, "waterfall-api")
    answer = api.get(ME, headers=bearer(given.json()))
    assert refusal(answer) == (401, "ACCOUNT_NOT_ADMITTED")
