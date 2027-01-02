# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What Keycloak does of a client of the contract, a program other than the front (US-5270).

Run by ``make test-keycloak``. A client that has the scope ``waterfall-api`` is held by the rule
``waterfall-contract-client`` of the extension, which the realm delivered puts in its client
policies: whoever declared it, and however, it asks the person for her consent, proves that it
holds the code it exchanges, receives no access token by the browser, and its access tokens live no
longer than those of the realm. Each way by which such a client obtains a token in the name of a
person is tried here, but one: the grant by the assertion of another provider, which the rule
refuses as well, and which no provider of the realm offers. Each client is made by its test, as an
administrator makes one, and says nothing of the consent; what the API does of their tokens is in
``test_keycloak_contract_access.py``.
"""

import base64
import html
import json
import re
import time
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from uuid import uuid4

import httpx2
import pytest
from test_keycloak_authentication import (
    FrontBrowser,
    exchanged,
    realm_address,
    refreshed,
    service_admin,
    with_password,
)
from test_keycloak_door import in_realm_container
from test_keycloak_master_admin import applied_again
from test_keycloak_platform import (
    PASSWORD,
    administering,
    claims,
    lasts,
    mailed_link,
    served_settings,
)

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator

    from test_keycloak_platform import Account

pytestmark = pytest.mark.keycloak

# The scope that declares a client for the API (deploy/keycloak/realm/waterfall.yaml).
SCOPE = "waterfall-api"
# Where a program of the tests receives the code: the loopback, where nothing has to listen.
RETURN = "http://127.0.0.1/callback"
# What the page of the consent says of the scope, in the login theme, in French by default.
CONSENT = "Agir en votre nom dans Waterfall"
# What Keycloak names the service account of a client: this, then the identifier of the client in
# lower case.
SERVICE_ACCOUNT = "service-account-"
CONFIDENTIAL = "test-only-program"
LIFESPAN = "access.token.lifespan"
DEVICE = {"oauth2.device.authorization.grant.enabled": "true"}
EXCHANGE = {"standard.token.exchange.enabled": "true"}
# The setting of a client by which Keycloak itself asks for the proof of possession.
PROOF = "pkce.code.challenge.method"
# A challenge that is no secret of these tests: that of the example of RFC 7636, appendix B.
CHALLENGE = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
# A client declared by hand with the tools of Keycloak, in the container that applies the realm.
KCADM = """
exec /opt/keycloak/bin/kcadm.sh create clients -r waterfall -f - --no-config \
    --server "$KEYCLOAK_URL" --realm master --user "$KEYCLOAK_USER" --password "$KEYCLOAK_PASSWORD"
"""


def acting_client(**settings: object) -> dict[str, object]:
    """Give a public client that acts in the name of a person, as an administrator declares it."""
    return {
        "protocol": "openid-connect",
        "publicClient": True,
        "standardFlowEnabled": True,
        "directAccessGrantsEnabled": False,
        "fullScopeAllowed": False,
        "redirectUris": [RETURN],
        "defaultClientScopes": ["basic", SCOPE],
        "optionalClientScopes": [],
        **settings,
    }


def service_client(**settings: object) -> dict[str, object]:
    """Give a confidential client that acts by its service account alone."""
    own: dict[str, object] = {
        "publicClient": False,
        "secret": CONFIDENTIAL,
        "standardFlowEnabled": False,
        "serviceAccountsEnabled": True,
        "redirectUris": [],
    }
    return acting_client(**{**own, **settings})


@contextmanager
def declared(client: dict[str, object]) -> Generator[tuple[str, str]]:
    """Declare a client, then remove it; give the identifier of Keycloak, then its own."""
    client_id = f"test-{uuid4().hex[:12]}"
    with administering() as realm:
        made = realm.post("/clients", json={"clientId": client_id, **client})
        assert made.status_code == 201, made.text
        key = made.headers["Location"].rsplit("/", 1)[-1]
    try:
        yield key, client_id
    finally:
        with administering() as realm:
            realm.delete(f"/clients/{key}")


def read_client(client_id: str) -> dict[str, Any]:
    """Read a client as the administrator does."""
    with administering() as realm:
        (client,) = realm.get("/clients", params={"clientId": client_id}).json()
    return cast("dict[str, Any]", client)


def changed(key: str, **settings: object) -> None:
    """Change the settings of a client, as the administrator does."""
    with administering() as realm:
        held = realm.get(f"/clients/{key}").json()
        answer = realm.put(f"/clients/{key}", json={**held, **settings})
    assert answer.status_code == 204, answer.text


def given_the_scope(key: str) -> None:
    """Give a client already declared the scope of the API, and nothing else."""
    with administering() as realm:
        scopes = {scope["name"]: scope["id"] for scope in realm.get("/client-scopes").json()}
        answer = realm.put(f"/clients/{key}/default-client-scopes/{scopes[SCOPE]}")
    assert answer.status_code == 204, answer.text


@contextmanager
def realm_set(setting: str, value: int | None) -> Generator[int]:
    """Give a setting of the realm a value for a while, then its own back.

    ``None`` leaves the one the realm has. Give the value in force.
    """
    with administering() as realm:
        kept = realm.get("").json()[setting]
        if value is not None:
            answer = realm.put("", json={setting: value})
            assert answer.status_code == 204, answer.text
    try:
        yield kept if value is None else value
    finally:
        if value is not None:
            # A token of its own: that of the administrator lives one minute.
            with administering() as realm:
                answer = realm.put("", json={setting: kept})
            assert answer.status_code == 204, answer.text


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
    """Declare a public client that acts in the name of a person."""
    with declared(acting_client()) as (_, client_id):
        yield client_id


def token(client_id: str, **fields: str) -> httpx2.Response:
    """Ask the realm for the tokens of a client."""
    return httpx2.post(
        f"{realm_address()}/protocol/openid-connect/token",
        data={"client_id": client_id, **fields},
        timeout=30,
    )


def refusal(response: httpx2.Response) -> tuple[int, str]:
    """Give the status and the error by which the realm refuses a token."""
    assert "access_token" not in response.text
    return response.status_code, response.json()["error"]


def received(response: httpx2.Response) -> dict[str, list[str]]:
    """Give what a program receives on its return address, in the query or the fragment."""
    address = response.headers.get("Location", "")
    assert address.startswith(RETURN), (response.status_code, address, response.text)
    parts = urlsplit(address)
    return parse_qs(parts.query or parts.fragment)


def parameters_of(address: str) -> dict[str, str]:
    """Give the parameters of a request for authorization, each once."""
    return {name: values[0] for name, values in parse_qs(urlsplit(address).query).items()}


def unproved(address: str) -> dict[str, str]:
    """Give the parameters of a request for authorization without its proof of possession."""
    held = parameters_of(address)
    return {name: held[name] for name in held if not name.startswith("code_challenge")}


def authorization_address(parameters: dict[str, str]) -> str:
    """Give the address of a request for authorization that carries these parameters."""
    return f"{realm_address()}/protocol/openid-connect/auth?{urlencode(parameters)}"


def pushed(parameters: dict[str, str]) -> str:
    """Push a request for authorization to the realm beforehand; give its reference."""
    address = f"{realm_address()}/protocol/openid-connect/ext/par/request"
    answer = httpx2.post(address, data=parameters, timeout=30)
    assert answer.status_code == 201, answer.text
    return cast("str", answer.json()["request_uri"])


class ConsentingBrowser(FrontBrowser):
    """The browser of a person whom a program other than the front sends to the realm."""

    def followed(self, response: httpx2.Response) -> httpx2.Response:
        """Follow the realm up to a page, or to what it sends back to the program."""
        while response.status_code in {302, 303}:
            if response.headers["Location"].startswith(RETURN):
                return response
            response = self._send("GET", response.headers["Location"])
        return response

    def sent(self, client_id: str, **parameters: str) -> tuple[httpx2.Response, str]:
        """Go where the program sends her; give the answer of the realm and the PKCE verifier."""
        hints = {"client_id": client_id, "redirect_uri": RETURN, **parameters}
        address, verifier = self.authorization(**hints)
        return self.opened(address), verifier

    def opened(self, address: str) -> httpx2.Response:
        """Open an address of the realm; give its page, or what it sends back to the program."""
        return self.followed(self._send("GET", address))

    def sent_back(self, address: str) -> str:
        """Open an address of the realm that sends her back to the front; give the code."""
        return self.returned(self._send("GET", address))

    def asked(self, client_id: str, **parameters: str) -> tuple[httpx2.Response, str]:
        """Go where the program sends her, and be asked for her consent."""
        page, verifier = self.sent(client_id, **parameters)
        assert_consent_asked(page)
        return page, verifier

    def answer(self, page: httpx2.Response, choice: str) -> httpx2.Response:
        """Answer the page of the consent, ``accept`` or ``cancel``; give what comes next."""
        action = re.search(r'<form[^>]*\baction="([^"]*)"', page.text)
        session = re.search(r'name="session_code" value="([^"]*)"', page.text)
        assert action is not None, page.text
        assert session is not None, page.text
        address = urljoin(realm_address(), html.unescape(action.group(1)))
        fields = {"session_code": html.unescape(session.group(1)), choice: "yes"}
        return self.followed(self._send("POST", address, fields))

    def consented(self, client_id: str, **parameters: str) -> dict[str, Any]:
        """Consent to the program; give the tokens it obtains."""
        page, verifier = self.asked(client_id, **parameters)
        return lent(client_id, self.answer(page, "accept"), verifier)


def assert_consent_asked(page: httpx2.Response) -> None:
    """Check that a page asks a person for her consent to act in Waterfall in her name."""
    assert page.status_code == 200, (page.status_code, page.headers, page.text)
    assert 'name="accept"' in page.text, page.text
    assert CONSENT in page.text, page.text


def code_exchanged(
    client_id: str, response: httpx2.Response, verifier: str, **credentials: str
) -> httpx2.Response:
    """Exchange the code a program received for tokens; give the answer of the realm."""
    return token(
        client_id,
        grant_type="authorization_code",
        code=received(response)["code"][0],
        redirect_uri=RETURN,
        code_verifier=verifier,
        **credentials,
    )


def lent(
    client_id: str, response: httpx2.Response, verifier: str, **credentials: str
) -> dict[str, Any]:
    """Give the tokens a program obtains by the code it received."""
    given = code_exchanged(client_id, response, verifier, **credentials)
    assert given.status_code == 200, given.text
    return cast("dict[str, Any]", given.json())


@pytest.fixture
def browser(person: Account) -> ConsentingBrowser:
    """Give the browser of a person signed in to the front: the realm asks no password again."""
    made = ConsentingBrowser()
    exchanged(*made.sign_in(person.email, PASSWORD))
    return made


# --- The consent, whatever the administrator wrote ------------------------------------------------


@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.story("US-5270")
def test_a_client_declared_without_a_word_of_the_consent_asks_for_it_and_the_front_does_not(
    person: Account, program: str
) -> None:
    # « le consentement est demandé pour tout client déclaré qui agit au nom d'une personne, sans
    # que celui qui le déclare ait à y penser ; il n'est pas demandé pour le front »
    assert read_client(program)["consentRequired"] is False
    browser = ConsentingBrowser()
    # The front obtains its code from the sign-in alone: ``returned`` meets no page.
    exchanged(*browser.sign_in(person.email, PASSWORD))
    page, _ = browser.asked(program)
    # « si elle le refuse, le client n'obtient aucun jeton »
    refused = received(browser.answer(page, "cancel"))
    assert refused["error"] == ["access_denied"]
    assert "code" not in refused
    # Refused, it is asked again; accepted, the program has its token, and is not asked again.
    held = browser.consented(program)
    read = claims(held["access_token"])
    assert (read["azp"], read["aud"], read["sub"]) == (program, SCOPE, person.id)
    assert lasts(read, 300)
    lent(program, *browser.sent(program))
    # The rule wrote the setting itself, and the front still has none.
    assert read_client(program)["consentRequired"] is True
    exchanged(*browser.signed_in_again())
    assert read_client("waterfall-front")["consentRequired"] is False


@pytest.mark.story("US-5270")
def test_the_page_of_the_consent_says_what_is_asked_in_english_too(
    browser: ConsentingBrowser, program: str
) -> None:
    page, _ = browser.sent(program, ui_locales="en")
    assert "Act on your behalf in Waterfall, with your roles and permissions" in page.text


@pytest.mark.story("US-5270")
def test_a_client_given_the_scope_afterwards_asks_for_the_consent_and_renews_nothing_before_it(
    browser: ConsentingBrowser,
) -> None:
    with declared(acting_client(defaultClientScopes=["basic"])) as (key, client_id):
        # Without the scope: neither a page, nor a token for the API.
        before = lent(client_id, *browser.sent(client_id))
        assert "aud" not in claims(before["access_token"])
        given_the_scope(key)
        assert read_client(client_id)["consentRequired"] is False
        # The session it had gives it no token of the API without her consent.
        renewal = {"grant_type": "refresh_token", "refresh_token": before["refresh_token"]}
        assert refusal(token(client_id, **renewal)) == (400, "invalid_scope")
        held = browser.consented(client_id)
        assert claims(held["access_token"])["aud"] == SCOPE


@pytest.mark.story("US-5270")
def test_a_consent_turned_off_by_hand_is_asked_for_again(
    admin: httpx2.Client, person: Account, browser: ConsentingBrowser
) -> None:
    with declared(acting_client()) as (key, client_id):
        browser.consented(client_id)
        # Asked for and given, then withdrawn and turned off between the code and its token.
        response, verifier = browser.sent(client_id)
        withdrawn = admin.delete(f"/users/{person.id}/consents/{client_id}")
        assert withdrawn.status_code == 204, withdrawn.text
        changed(key, consentRequired=False)
        refused = code_exchanged(client_id, response, verifier)
        assert "access_token" not in refused.text
        assert refused.status_code == 400
        # And turned off before the request.
        changed(key, consentRequired=False)
        browser.asked(client_id)


@pytest.mark.story("US-5270")
def test_a_client_that_asks_for_the_scope_by_its_name_asks_for_the_consent(
    browser: ConsentingBrowser,
) -> None:
    optional = acting_client(defaultClientScopes=["basic"], optionalClientScopes=[SCOPE])
    with declared(optional) as (_, client_id):
        held = browser.consented(client_id, scope=f"openid {SCOPE}")
        assert claims(held["access_token"])["aud"] == SCOPE


@pytest.mark.story("US-5270")
def test_a_silent_request_obtains_nothing_before_the_consent(
    browser: ConsentingBrowser, program: str
) -> None:
    silent = received(browser.sent(program, prompt="none")[0])
    assert silent["error"] == ["interaction_required"]
    assert "code" not in silent
    browser.consented(program)
    lent(program, *browser.sent(program, prompt="none"))


@pytest.mark.story("US-5270")
def test_a_request_pushed_beforehand_asks_for_the_consent(
    browser: ConsentingBrowser, program: str
) -> None:
    address, verifier = browser.authorization(client_id=program, redirect_uri=RETURN)
    reference = pushed(parameters_of(address))
    page = browser.opened(authorization_address({"client_id": program, "request_uri": reference}))
    assert_consent_asked(page)
    lent(program, browser.answer(page, "accept"), verifier)


# --- The proof of possession, and what the browser carries ----------------------------------------


def assert_unproved(response: httpx2.Response) -> None:
    """Check that the rule refuses a request for its proof, and not Keycloak for another cause."""
    refused = received(response)
    assert refused["error"] == ["invalid_request"]
    assert "needs a proof of possession" in refused["error_description"][0]
    assert "code" not in refused


@pytest.mark.requirement("WF-ARC-0030-A")
@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.story("US-5270")
@pytest.mark.parametrize(
    ("settings", "credentials"),
    [
        ({}, {}),
        ({"publicClient": False, "secret": CONFIDENTIAL}, {"client_secret": CONFIDENTIAL}),
    ],
    ids=["public", "confidential"],
)
def test_a_client_obtains_a_code_with_a_proof_of_possession_alone_whatever_it_is_set_to(
    settings: dict[str, object], credentials: dict[str, str], browser: ConsentingBrowser
) -> None:
    # « un client porteur du périmètre waterfall-api n'obtient pas de code d'autorisation sans
    # preuve de possession S256, quel que soit son réglage, public ou confidentiel » (#7811)
    # WF-ARC-0030-A : « par le flux du code d’autorisation avec preuve de possession, au nom de la
    # personne qui s’y connecte ».
    with declared(acting_client(**settings)) as (key, client_id):
        address, _ = browser.authorization(client_id=client_id, redirect_uri=RETURN)
        bare = unproved(address)
        plain = {"code_challenge": CHALLENGE, "code_challenge_method": "plain"}
        assert_unproved(browser.opened(authorization_address(bare)))
        assert_unproved(browser.opened(authorization_address(bare | plain)))
        # A challenge without its method is ``plain``.
        unnamed = bare | {"code_challenge": CHALLENGE}
        assert_unproved(browser.opened(authorization_address(unnamed)))
        # « À sa première connexion par un client déclaré autre que le front, la personne se voit
        # demander son accord ; si elle le refuse, le client n'obtient aucun jeton. »
        page, _ = browser.asked(client_id)
        assert received(browser.answer(page, "cancel"))["error"] == ["access_denied"]
        page, verifier = browser.asked(client_id)
        held = lent(client_id, browser.answer(page, "accept"), verifier, **credentials)
        assert claims(held["access_token"])["aud"] == SCOPE
        # Once she consented, a request without the proof obtains nothing more; nor does the rule
        # write the setting on the client.
        assert_unproved(browser.opened(authorization_address(bare)))
        assert PROOF not in read_client(client_id)["attributes"]
        # Set to ``plain``, Keycloak would take it.
        changed(key, attributes={PROOF: "plain"})
        assert_unproved(browser.opened(authorization_address(bare | plain)))


def request_object(parameters: dict[str, str]) -> str:
    """Give the parameters of a request for authorization as a request object, not signed."""
    parts = [json.dumps(part).encode() for part in ({"alg": "none"}, parameters)]
    return ".".join([*(base64.urlsafe_b64encode(part).decode().rstrip("=") for part in parts), ""])


@pytest.mark.story("US-5270")
@pytest.mark.parametrize("way", ["request object", "pushed request"])
def test_the_proof_of_possession_is_read_where_keycloak_takes_it(
    way: str, browser: ConsentingBrowser, program: str
) -> None:
    def carried(inside: dict[str, str], beside: dict[str, str]) -> httpx2.Response:
        """Ask by a request whose parameters are inside, with others beside it in the address."""
        given = (
            {"request": request_object(inside)}
            if way == "request object"
            else {"request_uri": pushed(inside)}
        )
        return browser.opened(authorization_address(beside | given))

    address, verifier = browser.authorization(client_id=program, redirect_uri=RETURN)
    proved, bare = parameters_of(address), unproved(address)
    assert_unproved(carried(bare, bare))
    # The proof of the address is not the one Keycloak takes when the request holds another.
    plain = bare | {"code_challenge": CHALLENGE, "code_challenge_method": "plain"}
    assert_unproved(carried(plain, proved))
    # And that of the request serves without one in the address: the code is bound to it.
    page = carried(proved, bare)
    assert_consent_asked(page)
    lent(program, browser.answer(page, "accept"), verifier)


def assert_code_refused(response: httpx2.Response) -> None:
    """Check that the rule refuses a code for its proof, and not Keycloak for another cause."""
    assert refusal(response) == (400, "invalid_grant")
    assert "needs a proof of possession" in response.json()["error_description"], response.text


def password_forgotten(
    browser: ConsentingBrowser, page: httpx2.Response, email: str
) -> httpx2.Response:
    """Ask by the page of the forgotten password, open the mail and choose another password.

    All in the same browser. Give what comes next.
    """
    browser.followed(browser.submit(page, {"username": email}))
    form = browser.opened(mailed_link(email, whole=True))
    assert 'name="password-new"' in form.text, form.text
    chosen = {"password-new": f"{PASSWORD}-2", "password-confirm": f"{PASSWORD}-2"}
    return browser.followed(browser.submit(form, chosen))


@pytest.mark.story("US-5270")
def test_a_password_forgotten_from_the_login_page_keeps_the_proof_of_the_request(
    person: Account, program: str
) -> None:
    browser = ConsentingBrowser()
    with realm_set("resetPasswordAllowed", value=True):
        login, verifier = browser.sent(program)
        link = re.search(r'href="([^"]*login-actions/reset-credentials[^"]*)"', login.text)
        assert link is not None, login.text
        page = browser.opened(urljoin(realm_address(), html.unescape(link.group(1))))
        page = password_forgotten(browser, page, person.email)
        assert_consent_asked(page)
        answer = browser.answer(page, "accept")
    held = lent(program, answer, verifier)
    read = claims(held["access_token"])
    assert (read["aud"], read["sub"]) == (SCOPE, person.id)


@pytest.mark.story("US-5270")
def test_a_code_obtained_by_a_forgotten_password_gives_no_token(
    person: Account, program: str
) -> None:
    # The address of the forgotten password, opened by itself, opens a sign-in for the client
    # without a request for authorization, where the rule asks for the proof: Keycloak gives a code
    # bound to none (#7811).
    # An ordinary request first: the rule writes the consent on the client, which this way shows.
    ConsentingBrowser().sent(program)
    browser = ConsentingBrowser()
    asked = urlencode({"client_id": program, "redirect_uri": RETURN})
    with realm_set("resetPasswordAllowed", value=True):
        page = browser.opened(f"{realm_address()}/login-actions/reset-credentials?{asked}")
        page = password_forgotten(browser, page, person.email)
        assert_consent_asked(page)
        answer = browser.answer(page, "accept")
    # The code comes, and is worth nothing.
    code = received(answer)["code"][0]
    grant = {"grant_type": "authorization_code", "redirect_uri": RETURN}
    assert_code_refused(token(program, code=code, **grant))
    # Signed in and her consent given this way, a request with the proof serves.
    held = lent(program, *browser.sent(program))
    assert claims(held["access_token"])["aud"] == SCOPE


@pytest.mark.story("US-5270")
def test_a_code_bound_to_no_proof_by_s256_gives_no_token_once_its_client_has_the_scope(
    browser: ConsentingBrowser,
) -> None:
    with declared(acting_client(defaultClientScopes=["basic"])) as (key, client_id):
        address, _ = browser.authorization(client_id=client_id, redirect_uri=RETURN)
        plain = {"code_challenge": CHALLENGE, "code_challenge_method": "plain"}
        request = authorization_address(unproved(address) | plain)
        # Without the scope, Keycloak takes the proof by ``plain``, whose verifier is its challenge.
        lent(client_id, browser.opened(request), CHALLENGE)
        answer = browser.opened(request)
        given_the_scope(key)
        assert_code_refused(code_exchanged(client_id, answer, CHALLENGE))


@pytest.mark.story("US-5270")
def test_a_client_of_the_contract_receives_no_access_token_by_the_browser(
    browser: ConsentingBrowser,
) -> None:
    # « aucun jeton d'accès n'est rendu par le navigateur à un client porteur du périmètre
    # waterfall-api […] code id_token restant admis » (#7810)
    with declared(acting_client(implicitFlowEnabled=True)) as (_, client_id):
        browser.consented(client_id)
        for response_type in ("code token", "token code", "code id_token token"):
            hybrid = {"response_type": response_type, "nonce": uuid4().hex}
            refused = received(browser.sent(client_id, **hybrid)[0])
            assert refused["error"] == ["unauthorized_client"], response_type
            assert "no access token by the browser" in refused["error_description"][0]
            assert not {"access_token", "code"} & refused.keys()
        answer, verifier = browser.sent(client_id, response_type="code id_token", nonce=uuid4().hex)
        given = received(answer)
        assert {"code", "id_token"} <= given.keys()
        assert "access_token" not in given
        assert claims(lent(client_id, answer, verifier)["access_token"])["aud"] == SCOPE
        # « none » gives neither a code nor a token, and passes.
        nothing = received(browser.sent(client_id, response_type="none")[0])
        assert not {"error", "code", "access_token", "id_token"} & nothing.keys()


@pytest.mark.story("US-5270")
def test_the_rule_asks_the_front_for_no_proof_of_possession(browser: ConsentingBrowser) -> None:
    # The front proves it by its own setting, which Keycloak judges first: taken away for a while,
    # a request without the proof shows that the rule leaves the front alone.
    front = read_client("waterfall-front")
    assert front["attributes"][PROOF] == "S256"
    address, _ = browser.authorization()
    changed(front["id"], attributes={PROOF: ""})
    try:
        assert browser.sent_back(authorization_address(unproved(address)))
    finally:
        changed(front["id"], attributes={PROOF: "S256"})
    assert read_client("waterfall-front")["attributes"][PROOF] == "S256"
    exchanged(*browser.signed_in_again())


# --- The other grants -----------------------------------------------------------------------------


@pytest.mark.story("US-5270")
def test_a_password_gives_a_client_of_the_contract_no_token(person: Account) -> None:
    with declared(acting_client(directAccessGrantsEnabled=True)) as (_, client_id):
        refused = token(client_id, grant_type="password", username=person.email, password=PASSWORD)
        assert refusal(refused) == (400, "unauthorized_client")


@pytest.mark.story("US-5270")
def test_a_request_from_another_device_that_shows_no_page_gives_no_token(person: Account) -> None:
    # CIBA: Keycloak writes the consent itself, on the word of the device.
    settings = service_client(attributes={"oidc.ciba.grant.enabled": "true"})
    with declared(settings) as (_, client_id):
        refused = httpx2.post(
            f"{realm_address()}/protocol/openid-connect/ext/ciba/auth",
            data={
                "client_id": client_id,
                "client_secret": CONFIDENTIAL,
                "scope": "openid",
                "login_hint": person.email,
            },
            timeout=30,
        )
        assert refusal(refused) == (400, "unauthorized_client")


def device_request(client_id: str, scope: str) -> httpx2.Response:
    """Ask the realm for the code of a device, as a program without a browser does."""
    return httpx2.post(
        f"{realm_address()}/protocol/openid-connect/auth/device",
        data={"client_id": client_id, "scope": scope},
        timeout=30,
    )


@pytest.mark.story("US-5270")
def test_a_device_obtains_its_token_once_the_person_consented_and_never_an_offline_one(
    browser: ConsentingBrowser,
) -> None:
    settings = acting_client(
        attributes=DEVICE,
        optionalClientScopes=["offline_access"],
    )
    with declared(settings) as (_, client_id):
        offline = device_request(client_id, "openid offline_access")
        assert (offline.status_code, offline.json()["error"]) == (400, "invalid_request")
        asked = device_request(client_id, "openid")
        assert asked.status_code == 200, asked.text
        grant = {
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "device_code": asked.json()["device_code"],
        }
        assert refusal(token(client_id, **grant)) == (400, "authorization_pending")
        page = browser.get(asked.json()["verification_uri_complete"])
        assert_consent_asked(page)
        assert browser.answer(page, "accept").status_code == 200
        # A device asks again after the interval the realm gives.
        time.sleep(asked.json()["interval"] + 1)
        given = token(client_id, **grant)
        assert given.status_code == 200, given.text
        assert claims(given.json()["access_token"])["aud"] == SCOPE


@pytest.mark.story("US-5270")
def test_an_exchange_of_tokens_gives_none_for_the_api_without_the_consent(
    browser: ConsentingBrowser,
) -> None:
    settings = acting_client(
        publicClient=False,
        secret=CONFIDENTIAL,
        defaultClientScopes=["basic"],
        attributes=EXCHANGE,
    )
    with declared(settings) as (key, client_id):
        first = lent(client_id, *browser.sent(client_id), client_secret=CONFIDENTIAL)
        given_the_scope(key)
        exchange = {
            "client_secret": CONFIDENTIAL,
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "subject_token": first["access_token"],
            "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
        }
        assert refusal(token(client_id, **exchange)) == (400, "invalid_scope")
        browser.answer(browser.asked(client_id)[0], "accept")
        given = token(client_id, **exchange)
        assert given.status_code == 200, given.text
        assert claims(given.json()["access_token"])["aud"] == SCOPE
        changed(key, attributes={**EXCHANGE, LIFESPAN: "36000"})
        assert_refused_for_its_lifespan(token(client_id, **exchange))


# --- How long a token lives -----------------------------------------------------------------------


@pytest.mark.story("US-5270")
@pytest.mark.parametrize("lifespan", ["36000", "-1"], ids=["ten hours", "the whole session"])
def test_a_client_whose_token_would_outlive_that_of_the_realm_obtains_none(
    lifespan: str, browser: ConsentingBrowser
) -> None:
    with declared(acting_client(attributes={LIFESPAN: lifespan})) as (_, client_id):
        refused = received(browser.sent(client_id)[0])
        assert refused["error"] == ["invalid_request"]
        assert "code" not in refused


@pytest.mark.story("US-5270")
def test_a_lifespan_lengthened_after_the_consent_stops_the_code_and_the_renewal(
    browser: ConsentingBrowser,
) -> None:
    with declared(acting_client()) as (key, client_id):
        held = browser.consented(client_id)
        response, verifier = browser.sent(client_id)
        changed(key, attributes={LIFESPAN: "36000"})
        assert refusal(code_exchanged(client_id, response, verifier)) == (400, "invalid_grant")
        renewal = {"grant_type": "refresh_token", "refresh_token": held["refresh_token"]}
        assert refusal(token(client_id, **renewal)) == (400, "invalid_request")
        # Shorter than that of the realm, it is the client's own.
        changed(key, attributes={LIFESPAN: "60"})
        shorter = lent(client_id, *browser.sent(client_id))
        assert lasts(claims(shorter["access_token"]), 60)


def assert_refused_for_its_lifespan(
    response: httpx2.Response, error: str = "invalid_request"
) -> None:
    """Check that the rule refuses a token for its lifespan, and not the realm for another cause."""
    assert refusal(response) == (400, error)
    assert "outlives that of the realm" in response.json()["error_description"], response.text


@pytest.mark.story("US-5270")
def test_a_lifespan_lengthened_after_the_consent_stops_the_token_of_a_device(
    browser: ConsentingBrowser,
) -> None:
    with declared(acting_client(attributes=DEVICE)) as (key, client_id):
        asked = device_request(client_id, "openid")
        assert asked.status_code == 200, asked.text
        page = browser.get(asked.json()["verification_uri_complete"])
        assert_consent_asked(page)
        assert browser.answer(page, "accept").status_code == 200
        changed(key, attributes={**DEVICE, LIFESPAN: "36000"})
        refused = token(
            client_id,
            grant_type="urn:ietf:params:oauth:grant-type:device_code",
            device_code=asked.json()["device_code"],
        )
        # The device grant of Keycloak answers invalid_grant, with what the rule says.
        assert_refused_for_its_lifespan(refused, "invalid_grant")


@pytest.mark.story("US-5270")
@pytest.mark.parametrize(
    "lifespan", [None, 300], ids=["as delivered", "lowered to that of the other flows"]
)
def test_a_client_of_the_contract_uses_no_implicit_flow_however_long_its_token_lives(
    lifespan: int | None, browser: ConsentingBrowser
) -> None:
    # « un client porteur du périmètre waterfall-api ne peut pas employer le flux implicite, quelle
    # que soit la durée de jeton que le royaume donne à ce flux » (#7797)
    with (
        realm_set("accessTokenLifespanForImplicitFlow", lifespan) as in_force,
        declared(acting_client(implicitFlowEnabled=True)) as (_, client_id),
    ):
        # Delivered, the realm lends longer by this flow than by the others; lowered, it does not.
        assert (in_force > 300) is (lifespan is None)
        refused = received(browser.sent(client_id, response_type="token")[0])
        assert refused["error"] == ["unauthorized_client"]
        assert "does not use the implicit flow" in refused["error_description"][0]
        assert "access_token" not in refused
        # The flow of the authorization code of the same client serves still, the consent asked.
        assert claims(browser.consented(client_id)["access_token"])["aud"] == SCOPE


@pytest.mark.story("US-5270")
def test_a_service_account_obtains_its_token_without_a_consent_and_none_that_lives_longer() -> None:
    grant = {"grant_type": "client_credentials", "client_secret": CONFIDENTIAL}
    settings = service_client(optionalClientScopes=["offline_access"])
    with declared(settings) as (key, client_id):
        given = token(client_id, **grant)
        assert given.status_code == 200, given.text
        assert "refresh_token" not in given.json()
        read = claims(given.json()["access_token"])
        assert (read["azp"], read["aud"]) == (client_id, SCOPE)
        assert lasts(read, 300)
        offline = token(client_id, **grant, scope="offline_access")
        assert refusal(offline) == (400, "invalid_request")
        changed(key, attributes={LIFESPAN: "36000"})
        assert refusal(token(client_id, **grant)) == (400, "invalid_request")


@pytest.mark.story("US-5270")
@pytest.mark.parametrize(
    ("settings", "asked"),
    [
        ({"optionalClientScopes": ["offline_access"]}, {"scope": "openid offline_access"}),
        ({"defaultClientScopes": ["basic", SCOPE, "offline_access"]}, {}),
    ],
    ids=["asked for by its name", "given by default"],
)
def test_a_client_of_the_contract_obtains_no_offline_token(
    settings: dict[str, object], asked: dict[str, str], browser: ConsentingBrowser
) -> None:
    with declared(acting_client(**settings)) as (_, client_id):
        refused = received(browser.sent(client_id, **asked)[0])
        assert refused["error"] == ["invalid_request"]
        assert "code" not in refused


@pytest.mark.story("US-5270")
def test_an_offline_token_lent_before_the_scope_serves_no_more_even_after_the_consent(
    browser: ConsentingBrowser,
) -> None:
    settings = acting_client(
        defaultClientScopes=["basic"],
        optionalClientScopes=["offline_access"],
        fullScopeAllowed=True,
    )
    with declared(settings) as (key, client_id):
        sent = browser.sent(client_id, scope="openid offline_access")
        old = lent(client_id, *sent)["refresh_token"]
        assert claims(old)["typ"] == "Offline"
        given_the_scope(key)
        browser.consented(client_id)
        renewed = token(client_id, grant_type="refresh_token", refresh_token=old)
        assert refusal(renewed) == (400, "invalid_request")


# --- The withdrawal, the application of the realm -------------------------------------------------


@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.story("US-5270")
def test_a_withdrawn_consent_ends_the_tokens_of_its_client_and_leaves_the_front_signed_in(
    admin: httpx2.Client, person: Account, program: str
) -> None:
    # « L'accord retiré, le client n'agit plus en son nom tant qu'elle ne l'a pas redonné. »
    browser = ConsentingBrowser()
    front = exchanged(*browser.sign_in(person.email, PASSWORD))
    held = browser.consented(program)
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
    assert refusal(refused) == (400, "invalid_grant")
    # The front renews its own token, and the session of the realm still gives it a code without a
    # page; the program has to ask again.
    kept = refreshed(front["refresh_token"])
    assert kept.status_code == 200, kept.text
    exchanged(*browser.signed_in_again())
    browser.consented(program)


@pytest.mark.story("US-5270")
@pytest.mark.heavy
def test_a_client_declared_by_kcadm_survives_the_realm_applied_again_and_the_rule_comes_back(
    browser: ConsentingBrowser,
) -> None:
    # « un client déclaré survit à une nouvelle application de la configuration livrée du
    # fournisseur d'identité, à une montée de version comme à une restauration » : each applies the
    # realm by the service asked here, which gives back what was changed by hand of what it says.
    client_id = f"test-{uuid4().hex[:12]}"
    written = json.dumps({"clientId": client_id, **acting_client()})
    made = in_realm_container("sh", "-c", KCADM, given=written)
    assert made.returncode == 0, made.stderr
    key = read_client(client_id)["id"]
    try:
        changed(read_client("waterfall-front")["id"], consentRequired=True)
        with administering() as realm:
            emptied = realm.put("/client-policies/policies", json={"policies": []})
        assert emptied.status_code == 204, emptied.text
        # Without the policy of the realm, nothing asks for the consent: it is what holds.
        assert "code" in received(browser.sent(client_id)[0])
    finally:
        outcome = applied_again()
    try:
        assert outcome == "done"
        assert read_client("waterfall-front")["consentRequired"] is False
        held = read_client(client_id)
        assert (held["id"], held["redirectUris"]) == (key, [RETURN])
        assert sorted(held["defaultClientScopes"]) == ["basic", SCOPE]
        assert claims(browser.consented(client_id)["access_token"])["aud"] == SCOPE
    finally:
        with administering() as realm:
            realm.delete(f"/clients/{key}")


@pytest.mark.story("US-5270")
def test_the_service_accounts_of_the_realm_are_read_with_manage_users_alone() -> None:
    with (
        declared(service_client()) as (_, technical),
        declared(
            service_client(
                fullScopeAllowed=True, defaultClientScopes=["basic", "roles", "kc-admin-api"]
            )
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
        lent = token(reader, grant_type="client_credentials", client_secret=CONFIDENTIAL)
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
