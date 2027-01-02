# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5280] The session of a client of the contract follows that of the person (WF-SEC-0020).

Run by ``make test-keycloak``. The delays of the realm, the sign-out, the deactivation and the
agreement withdrawn from «Mon compte», for a program other than the front; and what a technical
account is lent: an access token, and nothing that renews it. The API is served in the process of
the tests, on a database of its own; which tokens a withdrawal refuses, to the second, is in
``test_client_closures.py``.
"""

import time
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import keycloak_support
import pytest
from test_keycloak_authentication import (
    ME,
    USERS,
    bearer,
    exchanged,
    known,
    refreshed,
)
from test_keycloak_contract_access import refusal as refused
from test_keycloak_contract_clients import (
    CONFIDENTIAL,
    ConsentingBrowser,
    acting_client,
    declared,
    lent,
    realm_set,
    refusal,
    service_client,
    token,
)
from test_keycloak_platform import PASSWORD, Account, administering, claims, lasts
from test_keycloak_sign_in import SESSIONS
from test_keycloak_technical_accounts import answered, attached

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterator

    import httpx2
    from keycloak_support import Administrator
    from support import ContractClient, Watching

    from waterfall.platform.database import Database

pytestmark = [pytest.mark.keycloak, pytest.mark.story("US-5280")]

keycloak = keycloak_support.keycloak
watching = keycloak_support.watching
api = keycloak_support.api
admin = keycloak_support.admin
made = keycloak_support.made
administrator = keycloak_support.administrator

GRANTS = "/api/v1/me/client-grants"
REVOKED = (401, "SESSION_REVOKED")
DEACTIVATED = (401, "ACCOUNT_DEACTIVATED")
TWO_HOURS, TWELVE_HOURS, FIVE_MINUTES = 7200, 43200, 300


@pytest.fixture
def person(made: Callable[[str, str], Account], database: Database) -> Account:
    """Make Claire a local account of the realm with a password, which Waterfall knows."""
    account = made("Claire", "Martin")
    known(database, account)
    return account


@pytest.fixture
def program() -> Iterator[str]:
    """Declare a public client that acts in the name of a person."""
    with declared(acting_client()) as (_, client_id):
        yield client_id


def signed_in(person: Account) -> tuple[ConsentingBrowser, dict[str, Any]]:
    """Sign a person in through the front; give her browser and the tokens of the front."""
    browser = ConsentingBrowser()
    return browser, exchanged(*browser.sign_in(person.email, PASSWORD))


def renewed(client_id: str, tokens: dict[str, Any], **credentials: str) -> httpx2.Response:
    """Ask for the tokens of a client to be renewed."""
    renewal = {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]}
    return token(client_id, **renewal, **credentials)


def withdrawn(api: ContractClient, tokens: dict[str, Any], client_id: str) -> httpx2.Response:
    """Withdraw the agreement of the person the tokens are lent to from a client."""
    path = f"{GRANTS}/{quote(client_id, safe='')}"
    return api.request("DELETE", path, headers=bearer(tokens))


# --- The agreement withdrawn ----------------------------------------------------------------------


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_program_whose_agreement_is_withdrawn_is_refused_while_the_front_goes_on(
    api: ContractClient, person: Account, program: str
) -> None:
    # « Une personne connectée par le front et par un autre client retire son accord à ce client :
    # il est refusé à sa requête suivante, et sa session du front continue. »
    browser, front = signed_in(person)
    held = browser.consented(program)
    assert api.get(ME, headers=bearer(held)).status_code == 200
    listed = api.get(GRANTS, headers=bearer(front))
    # Keycloak names a client by its identifier alone; the front is not among them.
    assert (listed.status_code, listed.json()) == (200, [{"client_id": program, "name": None}])
    done = withdrawn(api, front, program)
    assert done.status_code == 204, done.text
    assert refused(api.get(ME, headers=bearer(held))) == REVOKED
    # « Le renouvellement d'un jeton après le retrait est empêché par le fournisseur, qui a perdu
    # l'accord » : the session of the program is closed with it.
    assert refusal(renewed(program, held)) == (400, "invalid_grant")
    # That of the front lives on, renewed or not.
    assert api.get(ME, headers=bearer(front)).status_code == 200
    again = refreshed(front["refresh_token"])
    assert again.status_code == 200, again.text
    assert api.get(GRANTS, headers=bearer(again.json())).json() == []
    assert refused(withdrawn(api, again.json(), program)) == (404, "NOT_FOUND")


@pytest.mark.requirement("WF-ARC-0120-A")
def test_a_program_asks_for_the_agreement_again_and_acts_once_it_is_given(
    api: ContractClient, person: Account, program: str
) -> None:
    # « le client doit redemander l'accord à la connexion suivante de la personne », in the same
    # session of the realm: the token obtained is of the same sign-in, and admitted by its issue.
    browser, front = signed_in(person)
    first = browser.consented(program)
    # A renewal before the withdrawal, and another device: none of its tokens survives it.
    other, _ = signed_in(person)
    elsewhere = lent(program, *other.sent(program))
    assert withdrawn(api, front, program).status_code == 204
    for held in (first, elsewhere):
        assert refusal(renewed(program, held)) == (400, "invalid_grant")
    # Lent from the next second on: the issue is dated to the second. Keycloak takes one second more
    # to tell a refresh token from before the session of the program opened again.
    time.sleep(2.1)
    again = browser.consented(program)
    before, after = (claims(each["access_token"]) for each in (first, again))
    assert (after["auth_time"], after["sid"]) == (before["auth_time"], before["sid"])
    assert api.get(ME, headers=bearer(again)).status_code == 200
    renewal = renewed(program, again)
    assert renewal.status_code == 200, renewal.text
    assert api.get(ME, headers=bearer(renewal.json())).status_code == 200
    # What it held before the withdrawal stays refused, the agreement given again.
    assert refused(api.get(ME, headers=bearer(first))) == REVOKED
    assert refusal(renewed(program, first)) == (400, "invalid_grant")


@contextmanager
def named(client_id: str) -> Generator[None]:
    """Declare a client that acts in the name of a person under this very identifier."""
    with administering() as realm:
        answer = realm.post("/clients", json={**acting_client(), "clientId": client_id})
        assert answer.status_code == 201, answer.text
    try:
        yield
    finally:
        with administering() as realm:
            realm.delete(f"/clients/{answer.headers['Location'].rsplit('/', 1)[-1]}")


def test_a_program_named_by_an_address_is_listed_and_withdrawn(
    api: ContractClient, person: Account
) -> None:
    address = f"https://{person.id}.example.org/plan & co"
    with named(address):
        browser, front = signed_in(person)
        held = browser.consented(address)
        listed = api.get(GRANTS, headers=bearer(front)).json()
        assert listed == [{"client_id": address, "name": None}]
        assert withdrawn(api, front, address).status_code == 204
        assert refused(api.get(ME, headers=bearer(held))) == REVOKED


def test_a_program_named_as_a_step_of_a_path_never_removes_the_account(
    watching: Watching, admin: httpx2.Client, person: Account
) -> None:
    # The consents of an account, then ``..``: the account itself, which the realm would remove.
    with named(".."):
        browser, _ = signed_in(person)
        browser.consented("..")
        assert watching.list_client_grants(person.id) == [".."]
        assert not watching.withdraw_client_grant(person.id, "..")
        assert admin.get(f"/users/{person.id}").status_code == 200


# --- The sign-out and the deactivation ------------------------------------------------------------


@pytest.mark.requirement("WF-SEC-0020-A")
@pytest.mark.parametrize("by", ["the front", "the program"])
def test_a_sign_out_closes_the_sessions_of_every_client(
    by: str, api: ContractClient, person: Account, program: str
) -> None:
    # « Un utilisateur qui se déconnecte ne peut plus agir avec ses jetons. » : ni par le front, ni
    # par aucun client par lequel il s'était connecté.
    browser, front = signed_in(person)
    held = browser.consented(program)
    ended = api.delete(SESSIONS, headers=bearer(front if by == "the front" else held))
    assert ended.status_code == 204, ended.text
    for tokens in (front, held):
        assert refused(api.get(ME, headers=bearer(tokens))) == REVOKED
    assert refusal(refreshed(front["refresh_token"])) == (400, "invalid_grant")
    assert refusal(renewed(program, held)) == (400, "invalid_grant")


def deactivated(api: ContractClient, administrator: Administrator, user_id: str) -> httpx2.Response:
    """Deactivate an account, as the administrator of the test."""
    read = api.get(f"{USERS}/{user_id}", headers=administrator.headers).json()
    return api.request(
        "PUT",
        f"{USERS}/{user_id}/activation",
        headers=administrator.headers,
        json={"is_active": False, "lock_version": read["lock_version"]},
    )


@pytest.mark.requirement("WF-SEC-0020-A")
def test_the_deactivation_of_a_person_interrupts_the_front_and_the_program_at_once(
    api: ContractClient, administrator: Administrator, person: Account, program: str
) -> None:
    # « La désactivation d'un compte connecté sur deux postes interrompt les deux à leur requête
    # suivante. » : un client du contrat autre que le front est l'un de ces postes.
    _, front = signed_in(person)
    desk = ConsentingBrowser()
    login, verifier = desk.sent(program)
    page = desk.followed(desk.submit(login, {"username": person.email, "password": PASSWORD}))
    held = lent(program, desk.answer(page, "accept"), verifier)
    me = [api.get(ME, headers=bearer(tokens)) for tokens in (front, held)]
    assert [each.status_code for each in me] == [200, 200]
    done = deactivated(api, administrator, me[0].json()["user_id"])
    assert done.status_code == 200, done.text
    for tokens in (front, held):
        assert refused(api.get(ME, headers=bearer(tokens))) == DEACTIVATED
    assert refusal(refreshed(front["refresh_token"])) == (400, "invalid_grant")
    assert refusal(renewed(program, held)) == (400, "invalid_grant")


# --- The delays of the realm ----------------------------------------------------------------------


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_program_left_idle_beyond_the_two_hours_renews_nothing(
    person: Account, program: str
) -> None:
    # « Un jeton de rafraîchissement inactif au-delà de deux heures est refusé » : pour tout client.
    # The two hours are the realm's, which a second plays once the tokens are obtained.
    browser, _ = signed_in(person)
    held = browser.consented(program)
    assert TWO_HOURS - 10 <= held["refresh_expires_in"] <= TWO_HOURS
    with realm_set("ssoSessionIdleTimeout", 1):
        time.sleep(2.1)
        assert refusal(renewed(program, held)) == (400, "invalid_grant")


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_program_twelve_hours_after_the_sign_in_asks_the_person_to_sign_in_again(
    person: Account, program: str
) -> None:
    # « Un client du contrat, douze heures après la connexion de la personne, doit lui redemander de
    # se connecter. Aucun client ne reçoit de jeton qui survive à ces délais. » Ten seconds play the
    # twelve hours: renewed all along, never idle, the program obtains nothing that outlives them.
    with realm_set("ssoSessionMaxLifespan", None) as longest:
        assert longest == TWELVE_HOURS
    with realm_set("ssoSessionMaxLifespan", 10) as longest:
        browser, _ = signed_in(person)
        held = browser.consented(program)
        end = claims(held["access_token"])["auth_time"] + longest
        for _ in range(2):
            lives = [claims(held[each])["exp"] for each in ("access_token", "refresh_token")]
            assert max(lives) <= end
            time.sleep(1)
            renewal = renewed(program, held)
            assert renewal.status_code == 200, renewal.text
            held = renewal.json()
        time.sleep(max(0.0, end + 1.1 - time.time()))
        assert refusal(renewed(program, held)) == (400, "invalid_grant")
        # The realm no longer knows her: it asks for her identifiers, not for her agreement.
        page, _ = browser.sent(program)
        assert 'name="password"' in page.text, page.text


@pytest.mark.requirement("WF-SEC-0020-A")
@pytest.mark.parametrize("delay", ["client.session.max.lifespan", "client.session.idle.timeout"])
def test_a_program_cannot_be_given_delays_longer_than_those_of_the_realm(delay: str) -> None:
    client = acting_client(clientId="test-longer", attributes={delay: str(TWELVE_HOURS + 1)})
    with administering() as realm:
        answer = realm.post("/clients", json=client)
    assert answer.status_code == 400, answer.text


# --- A technical account --------------------------------------------------------------------------


@pytest.mark.requirement("WF-SEC-0020-A")
@pytest.mark.requirement("WF-ADM-0210-A")
def test_a_technical_account_is_lent_an_access_token_alone_of_five_minutes_at_most() -> None:
    # « un compte technique ne reçoit aucun jeton de rafraîchissement ; il redemande un jeton
    # d'accès, de cinq minutes au plus, par ses identifiants »
    grant = {"grant_type": "client_credentials", "client_secret": CONFIDENTIAL}
    with declared(service_client(optionalClientScopes=["offline_access"])) as (_, client_id):
        for _ in range(2):
            given = token(client_id, **grant)
            assert given.status_code == 200, given.text
            assert "refresh_token" not in given.json()
            read = claims(given.json()["access_token"])
            assert lasts(read, FIVE_MINUTES)
            assert "sid" not in read
        # Nor an offline token, were its client offered the scope of one.
        offline = token(client_id, **grant, scope="openid offline_access")
        assert refusal(offline) == (400, "invalid_request")


def test_a_refresh_token_a_technical_account_is_set_to_receive_renews_nothing() -> None:
    # A setting of its client has Keycloak give one (client_credentials.use_refresh_token): the rule
    # of the contract clients asks for the agreement of a person, which a service account never
    # gives.
    settings = {"client_credentials.use_refresh_token": "true"}
    with declared(service_client(attributes=settings)) as (_, client_id):
        given = token(client_id, grant_type="client_credentials", client_secret=CONFIDENTIAL)
        assert given.status_code == 200, given.text
        renewal = renewed(client_id, given.json(), client_secret=CONFIDENTIAL)
        assert refusal(renewal) == (400, "invalid_scope")


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_technical_account_deactivated_is_refused_at_its_next_request(
    api: ContractClient, watching: Watching, database: Database, administrator: Administrator
) -> None:
    # « un compte technique désactivé est refusé de même » : with the token it holds, and with one
    # it asks for after.
    grant = {"grant_type": "client_credentials", "client_secret": CONFIDENTIAL}
    with declared(service_client()) as (_, client_id):
        attached(database, watching, client_id)
        held = token(client_id, **grant).json()
        assert answered(api, bearer(held)) == (200, "technical")
        assert api.get(GRANTS, headers=bearer(held)).json() == []
        user_id = api.get(ME, headers=bearer(held)).json()["user_id"]
        done = deactivated(api, administrator, user_id)
        assert done.status_code == 200, done.text
        assert answered(api, bearer(held)) == DEACTIVATED
        later = token(client_id, **grant)
        assert later.status_code == 200, later.text
        assert answered(api, bearer(later.json())) == DEACTIVATED
