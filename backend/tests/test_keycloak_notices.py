# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The gestures the pages of the operator make in Keycloak, played as they are written (US-5620).

The console opens on no deployment (#7478): ``docs/exploitation`` gives each gesture by ``kcadm``,
in the session ``deploy/compose/README.md`` prepares. The lines are read in the pages, what stands
between angle brackets alone is given, and they are typed in the container of ``keycloak-realm`` of
the service platform, whose realm federates an OpenLDAP. Run by ``make test-keycloak``.
"""

import json
import re
import shlex
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from sqlalchemy import text
from test_keycloak_authentication import FrontBrowser, service_admin, with_password
from test_keycloak_contract_clients import (
    LIFESPAN,
    RETURN,
    ConsentingBrowser,
    code_exchanged,
    lent,
    received,
    token,
)
from test_keycloak_door import in_realm_container
from test_keycloak_identity_sync import (
    BIND_CREDENTIAL,
    directory,
    directory_removed,
    directory_retaining,
)
from test_keycloak_mail_server import LEFT, notice
from test_keycloak_master_admin import applied_again
from test_keycloak_platform import (
    ADDRESS_VARIABLE,
    DIRECTORY_EMAIL,
    PASSWORD,
    administering,
    claims,
    directory_unsynced,
    lasts,
    required,
    served_settings,
)
from witness_template import TEST_DATABASE_VARIABLE

from waterfall.platform.database import create_database_engine, engine_url
from waterfall.platform.keycloak import Keycloak

pytestmark = [pytest.mark.keycloak, pytest.mark.story("US-5620")]

PAGES = Path(__file__).resolve().parents[2] / "docs" / "exploitation"
OTHERS = "(!(uid=dominique.annuaire))"
"""The filter of a federation that retains every person but the one of the directory of test."""


def gestures(page: str) -> list[str]:
    """Return the lines of ``kcadm`` a page gives, in its order."""
    written = (PAGES / page).read_text(encoding="utf-8")
    return re.findall(r"^ *(kcadm .+)$", written, re.MULTILINE)


def documents(page: str) -> list[str]:
    """Return what a page has typed after its commands that end by ``-f -``, in its order."""
    written = (PAGES / page).read_text(encoding="utf-8")
    return re.findall(r"^ *```json\n(.*?)^ *```$", written, re.MULTILINE | re.DOTALL)


def typed(line: str, status: int = 0, /, *, document: str = "", **given: str) -> str:
    """Type a line of a page in a session prepared as the notice says; return what it wrote.

    ``document`` is what the page has typed after the line, on the input of its command, whose
    message, the identifier of what it made, is then returned too: kcadm writes it on its error.
    """
    if document:
        line = f"{line} 2>&1 <<'DOCUMENT'\n{document}DOCUMENT"
    for name, value in given.items():
        line = line.replace(f"<{name}>", value)
    assert not re.search(r"<\w+>", line), line
    preparation = notice().split("kcadm get ", 1)[0]
    done = in_realm_container("bash", given=f"set -e\n{preparation}{line}\n")
    assert done.returncode == status, done.stderr
    assert in_realm_container("sh", "-c", LEFT).stdout == ""
    return done.stdout if status == 0 else done.stderr


def token_of(realm: str, client: str, secret: str) -> str | None:
    """Return the token a client obtains of a realm by a secret, ``None`` if it is refused."""
    answer = httpx2.post(
        f"{required(ADDRESS_VARIABLE).rstrip('/')}/realms/{realm}/protocol/openid-connect/token",
        data={"grant_type": "client_credentials", "client_id": client, "client_secret": secret},
        timeout=30,
    )
    assert answer.status_code in {200, 401}, answer.text
    return str(answer.json()["access_token"]) if answer.status_code == 200 else None


def signs_in(realm: str, client: str, secret: str) -> bool:
    """Tell whether a client obtains a token of a realm by a secret."""
    return token_of(realm, client, secret) is not None


def test_a_realm_besides_the_installation_s_is_removed_from_the_copy() -> None:
    realms, remove, *_ = gestures("anonymisation.md")
    before = set(typed(realms).split())
    typed("kcadm create realms -s realm=third -s enabled=true")
    try:
        assert set(typed(realms).split()) == before | {"third"}
    finally:
        typed(remove, royaume="third")
    assert set(typed(realms).split()) == before


@pytest.mark.parametrize("realm", ["waterfall", "master"])
def test_a_client_made_by_hand_is_given_a_new_secret_and_its_former_one_is_refused(
    realm: str,
) -> None:
    *_, clients, renew = (
        line.replace("-r waterfall", f"-r {realm}") for line in gestures("anonymisation.md")
    )
    with administering() as api:
        base = str(api.base_url).rstrip("/").removesuffix("/waterfall") + f"/{realm}/clients"
        former = "development-only-former-secret"
        made = {"clientId": "tool", "secret": former, "serviceAccountsEnabled": True}
        assert api.post(base, json=made).status_code == 201
        rows = [line.split(",") for line in typed(clients).splitlines()]
        ((identifier, *flags),) = [[row[0], *row[2:]] for row in rows if row[1:2] == ["tool"]]
        try:
            assert flags == ["false", "false"]
            assert signs_in(realm, "tool", former)
            written = re.search(r'"value" : "([^"]+)"', typed(renew, client=identifier))
            assert written is not None
            assert signs_in(realm, "tool", written.group(1))
            assert not signs_in(realm, "tool", former)
        finally:
            assert api.delete(f"{base}/{identifier}").status_code == 204


def test_a_person_is_left_out_by_the_filter_or_disabled_unless_the_directory_is_read_only() -> None:
    page = gestures("desactiver-une-personne-de-l-annuaire.md")
    read, mappers, leave_out, find, disable, read_again = page
    federation = directory()["id"]
    assert '"editMode" : [ "READ_ONLY" ]' in typed(read)
    assert "first name,user-attribute-ldap-mapper" in typed(mappers, fédération=federation)
    found = typed(find, adresse=DIRECTORY_EMAIL)
    person = found.split('"id" : "')[1].split('"')[0]
    assert "federationLink" in found
    refused = typed(disable, 1, personne=person)
    assert "Federated storage is not writable" in refused
    assert '"enabled" : true' in typed(read_again, personne=person)
    with directory_unsynced():
        typed(disable, personne=person)
        try:
            assert '"enabled" : false' in typed(read_again, personne=person)
        finally:
            typed(disable.replace("false", "true"), personne=person)
    # The filter written takes the place of the one there; the federation keeps its credential.
    with directory_retaining("(uid=*)"):
        typed(leave_out, fédération=federation, uid="dominique.annuaire")
        assert f'"customUserSearchFilter" : [ "{OTHERS}" ]' in typed(read)
        assert "[ ]" in typed(find, adresse=DIRECTORY_EMAIL)
        typed(
            leave_out.replace(OTHERS.replace("dominique.annuaire", "<uid>"), ""),
            fédération=federation,
        )
        assert "customUserSearchFilter" not in typed(read)
        assert "federationLink" in typed(find, adresse=DIRECTORY_EMAIL)


def test_the_local_account_removed_the_person_of_the_directory_takes_its_address() -> None:
    find, remove = gestures("rattacher-une-personne-de-l-annuaire.md")
    with directory_retaining(OTHERS), administering() as realm:
        # Her account imported is dropped once she is looked for and the directory has her no more.
        assert "[ ]" in typed(find, adresse=DIRECTORY_EMAIL)
        local = {"username": DIRECTORY_EMAIL, "email": DIRECTORY_EMAIL, "enabled": True}
        made = realm.post("/users", json=local)
        assert made.status_code == 201, made.text
    account = made.headers["Location"].rsplit("/", 1)[1]
    try:
        found = typed(find, adresse=DIRECTORY_EMAIL)
        assert f'"id" : "{account}"' in found
        assert "federationLink" not in found
    finally:
        typed(remove, compte=account)
    assert "federationLink" in typed(find, adresse=DIRECTORY_EMAIL)


CONNECTING = "raccorder-un-fournisseur.md"
ANOTHER = "development-only-other"


def made(output: str) -> str:
    """Return the identifier ``kcadm create`` says of what it made."""
    (identifier,) = re.findall(r"with id '([^']+)'", output)
    return str(identifier)


@pytest.mark.story("US-5680")
def test_a_directory_is_connected_read_and_removed_as_the_page_says() -> None:
    page = gestures(CONNECTING)[:11]
    declare, attempt, mappers, correct, drop, replace, read, people, renew, suspend, remove = page
    declared, first_name, credential, *_ = documents(CONNECTING)
    # The directory of the platform serves in the clear, inside its network.
    server = {"serveur": "openldap", "lecteur": "cn=admin,dc=waterfall,dc=test"}
    plain = declared.replace("ldaps:", "ldap:")
    attempt = attempt.replace("ldaps:", "ldap:")
    branch = "ou=people,dc=waterfall,dc=test"
    with directory_removed():
        connected = made(
            typed(declare, document=plain, branche=branch, secret=BIND_CREDENTIAL, **server)
        )
        try:
            assert typed(attempt, annuaire=connected, **server) == ""
            rows = [line.split(",") for line in typed(mappers, annuaire=connected).splitlines()]
            named = {name: identifier for identifier, name in rows}
            typed(correct, mapper=named["first name"])
            assert '"added" : 1,' in typed(read, annuaire=connected)
            person = f'"Dominique","Annuaire","{DIRECTORY_EMAIL}"'
            assert f"{person},true" in typed(people)
            # The mapper Active Directory is given in the place of its own does the same.
            typed(drop, mapper=named["first name"])
            typed(replace, document=first_name, annuaire=connected)
            typed(read, annuaire=connected)
            assert f"{person},true" in typed(people)
            typed(renew, document=credential, annuaire=connected, secret=ANOTHER)
            refused = typed(attempt, 1, annuaire=connected, **server)
            assert "AuthenticationFailure" in refused
            typed(renew, document=credential, annuaire=connected, secret=BIND_CREDENTIAL)
            assert typed(attempt, annuaire=connected, **server) == ""
            typed(suspend, annuaire=connected)
            assert f"{person},false" in typed(people)
        finally:
            typed(remove, annuaire=connected)
        assert DIRECTORY_EMAIL not in typed(people)


@pytest.mark.story("US-5680")
def test_an_external_provider_is_declared_suspended_and_removed_as_the_page_says() -> None:
    addresses, declare, renew, suspend, remove = gestures(CONNECTING)[11:16]
    declared, credential = documents(CONNECTING)[3:5]
    issuer = "http://localhost:8080/auth/realms/external"
    said = dict(re.findall(r'"(\w+)" : "([^"]+)"', typed(addresses, emetteur=issuer)))
    known = {name: value for name, value in said.items() if f"<{name}>" in declared}
    assert len(known) == 6
    given = {"bouton": "Second", "identifiant": "waterfall", "secret": "development-only"}
    typed(declare, document=declared, alias="second", **given, **known)
    try:
        with administering() as realm:
            held = realm.get("/identity-provider/instances/second").json()
            assert held["enabled"]
            assert known.items() <= held["config"].items()
            # Keycloak masks the secret it is read: that the line changes it is not held here. A
            # sign-in relayed would prove it, which the issuer of this test, inside the network of
            # the platform alone, does not let a browser of the host make.
            typed(renew, document=credential, alias="second", secret=ANOTHER)
            typed(suspend, alias="second")
            suspended = realm.get("/identity-provider/instances/second").json()
        assert suspended == {**held, "enabled": False}
    finally:
        typed(remove, alias="second")
    with administering() as realm:
        assert realm.get("/identity-provider/instances/second").status_code == 404


@pytest.mark.story("US-5680")
def test_a_technical_account_signs_in_for_the_api_by_the_secret_the_page_reads() -> None:
    declare, read, find, renew, suspend, remove = gestures(CONNECTING)[17:]
    account = "import-couts"
    technical = documents(CONNECTING)[6]
    client = made(typed(declare, document=technical, compte=account, nom="Import des coûts"))
    try:
        assert typed(find, compte=account) == f"{client},{account},true\n"
        (former,) = re.findall(r'"value" : "([^"]+)"', typed(read, client=client))
        token = token_of("waterfall", account, former)
        assert token is not None
        assert claims(token)["aud"] == "waterfall-api"
        (secret,) = re.findall(r'"value" : "([^"]+)"', typed(renew, client=client))
        assert not signs_in("waterfall", account, former)
        assert signs_in("waterfall", account, secret)
        typed(suspend, client=client)
        assert not signs_in("waterfall", account, secret)
    finally:
        typed(remove, client=client)
    assert typed(find, compte=account) == ""


@pytest.mark.story("US-5270")
@pytest.mark.parametrize("confidential", [False, True], ids=["public", "with a secret"])
def test_a_client_that_acts_for_a_person_declared_as_the_page_says_asks_for_her_consent(
    confidential: bool,
) -> None:
    lines = gestures(CONNECTING)
    declare, read, (find, _, suspend, remove) = lines[16], lines[18], lines[19:]
    account = "assistant-planning"
    written = json.loads(documents(CONNECTING)[5])
    if confidential:
        # What the page says of a program that can keep a secret.
        written |= {"publicClient": False, "clientAuthenticatorType": "client-secret"}
    said = json.dumps(written, indent=2) + "\n"
    with service_admin(served_settings()) as admin:
        person = with_password(admin, "Claude", "Locale")
    client = made(typed(declare, document=said, compte=account, nom="Assistant", retour=RETURN))
    try:
        credentials: dict[str, str] = {}
        if confidential:
            (secret,) = re.findall(r'"value" : "([^"]+)"', typed(read, client=client))
            credentials["client_secret"] = secret
        browser = ConsentingBrowser()
        browser.sign_in(person.email, PASSWORD)
        # The request of the page: what the browser of this test sends, parameter by parameter.
        request = parse_qs(urlsplit(browser.authorization()[0]).query)
        step = (PAGES / CONNECTING).read_text(encoding="utf-8")
        step = step.split("openid-connect/auth`, avec", 1)[1].split("Elle se connecte", 1)[0]
        assert set(re.findall(r"`(\w+)(?:=\w+)?`", step)) == set(request)
        assert f"`scope={request['scope'][0]}`" in step
        # The state the program sends, which the page says its return address receives unchanged.
        (state,) = request["state"]
        page, verifier = browser.asked(account, state=state)
        refused = received(browser.answer(page, "cancel"))
        assert [refused.get(name) for name in ("error", "state", "code")] == [
            ["access_denied"],
            [state],
            None,
        ]
        page, verifier = browser.asked(account, state=state)
        answer = browser.answer(page, "accept")
        assert received(answer)["state"] == [state]
        if confidential:
            # The proof of possession stays required of a client that has a secret.
            unproven = token(
                account,
                grant_type="authorization_code",
                code=received(answer)["code"][0],
                redirect_uri=RETURN,
                **credentials,
            )
            assert unproven.status_code == 400
            answer, verifier = browser.sent(account)
        held = lent(account, answer, verifier, **credentials)
        read_token = claims(held["access_token"])
        assert (read_token["azp"], read_token["aud"]) == (account, "waterfall-api")
        # The two hours the page says a token of refresh serves.
        assert 0 < held["refresh_expires_in"] <= 7200
        renewal = {"grant_type": "refresh_token", "refresh_token": held["refresh_token"]}
        assert token(account, **renewal, **credentials).status_code == 200
        assert token(account, **renewal, **credentials).status_code == 400
        # The consent is kept: no page at the next request.
        response, verifier = browser.sent(account)
        assert code_exchanged(account, response, verifier, **credentials).status_code == 200
        assert typed(find, compte=account) == f"{client},{account},true\n"
        typed(suspend, client=client)
        assert browser.sent(account)[0].status_code != 302
    finally:
        typed(remove, client=client)
        with service_admin(served_settings()) as admin:
            admin.delete(f"/users/{person.id}")


@pytest.mark.story("US-5270")
def test_a_client_given_the_audience_by_a_mapper_of_its_own_escapes_the_consent() -> None:
    # The limit the page states: the audience given otherwise than by the scope asks for nothing,
    # and no rule of the scope holds the client, here the lifespan of its token.
    declare, remove = gestures(CONNECTING)[16], gestures(CONNECTING)[-1]
    account = "assistant-mappeur"
    written = json.loads(documents(CONNECTING)[5])
    mapper = {
        "name": "waterfall-api-audience",
        "protocol": "openid-connect",
        "protocolMapper": "oidc-audience-mapper",
        "config": {"included.client.audience": "waterfall-api", "access.token.claim": "true"},
    }
    written |= {"defaultClientScopes": ["basic"], "protocolMappers": [mapper]}
    written["attributes"] |= {LIFESPAN: "3600"}
    said = json.dumps(written) + "\n"
    with service_admin(served_settings()) as admin:
        person = with_password(admin, "Claude", "Locale")
    client = made(typed(declare, document=said, compte=account, nom="Assistant", retour=RETURN))
    try:
        browser = ConsentingBrowser()
        browser.sign_in(person.email, PASSWORD)
        held = lent(account, *browser.sent(account))
        read_token = claims(held["access_token"])
        assert read_token["aud"] == "waterfall-api"
        assert lasts(read_token, 3600)
    finally:
        typed(remove, client=client)
        with service_admin(served_settings()) as admin:
            admin.delete(f"/users/{person.id}")


# A technical account declared with a mapper of the audience of its own and without the scope of
# the API: an installation keeps it as it is.
DECLARED_WITH_A_MAPPER_OF_ITS_OWN = """{
  "clientId": "<compte>",
  "name": "<nom>",
  "protocol": "openid-connect",
  "publicClient": false,
  "clientAuthenticatorType": "client-secret",
  "serviceAccountsEnabled": true,
  "standardFlowEnabled": false,
  "implicitFlowEnabled": false,
  "directAccessGrantsEnabled": false,
  "fullScopeAllowed": false,
  "redirectUris": [],
  "webOrigins": [],
  "defaultClientScopes": ["basic"],
  "optionalClientScopes": [],
  "protocolMappers": [
    {
      "name": "waterfall-api-audience",
      "protocol": "openid-connect",
      "protocolMapper": "oidc-audience-mapper",
      "config": {
        "included.client.audience": "waterfall-api",
        "access.token.claim": "true",
        "id.token.claim": "false",
        "introspection.token.claim": "true"
      }
    }
  ]
}
"""


@pytest.mark.story("US-5270")
def test_a_technical_account_with_a_mapper_of_its_own_keeps_a_token_the_api_reads() -> None:
    # That it is admitted once attached is held by ``test_keycloak_technical_accounts.py``.
    lines = gestures(CONNECTING)
    declare, read, remove = lines[17], lines[18], lines[-1]
    account = "import-ancien"
    said = DECLARED_WITH_A_MAPPER_OF_ITS_OWN
    client = made(typed(declare, document=said, compte=account, nom="Import ancien"))
    try:
        (secret,) = re.findall(r'"value" : "([^"]+)"', typed(read, client=client))
        given = token_of("waterfall", account, secret)
        assert given is not None
        assert claims(given)["aud"] == "waterfall-api"
        with closing(Keycloak(served_settings())) as keycloak:
            assert keycloak.validate(given).client == account
    finally:
        typed(remove, client=client)


POLICY = "waterfall-contract-client"
# The executor of the policy under a name no extension has: what an image older than the policy
# finds in the base of Keycloak. Each name as the attribute of the realm writes it.
KNOWN = '"executor":"waterfall-contract-client"'
UNKNOWN = '"executor":"unknown"'
RENAMED_EXECUTOR = text(
    "UPDATE realm_attribute SET value = replace(value, :found, :put)"
    " FROM realm WHERE realm.id = realm_attribute.realm_id AND realm.name = 'waterfall'"
    " AND realm_attribute.name = 'client-policies.profiles'"
    " AND position(:found in value) > 0"
)


def client_policies(realm: httpx2.Client) -> dict[str, list[dict[str, object]]]:
    """Return the client policies of the realm and their profiles."""
    return {
        kind: realm.get(f"/client-policies/{kind}").json()[kind]
        for kind in ("policies", "profiles")
    }


def rename_executor(found: str, put: str) -> int:
    """Rename the executor of the realm in the base of Keycloak; give how many profiles changed."""
    url = engine_url(required(TEST_DATABASE_VARIABLE)).set(database="keycloak")
    engine = create_database_engine(url.render_as_string(hide_password=False))
    try:
        with engine.begin() as connection:
            renamed = connection.execute(RENAMED_EXECUTOR, {"found": found, "put": put}).rowcount
    finally:
        engine.dispose()
    with administering() as realm:
        assert realm.post("/clear-realm-cache").status_code == 204
    return renamed


@pytest.mark.heavy
@pytest.mark.story("US-5270")
def test_a_realm_whose_policy_has_no_executor_signs_in_again_by_the_command_of_the_page() -> None:
    # #7815: gone back to the 0.4.0, whose image has not the executor of the policy, Keycloak
    # answers 500 to each sign-in. The image of this platform has it: the base names another in its
    # place. What the command does on the image of the 0.4.0 was tried by hand; the page says it.
    written = (PAGES / "mise-a-jour.md").read_text(encoding="utf-8")
    (command,) = re.findall(
        rf"^```sh\n(docker compose [^\n]* bash -c '\n(?:(?!^```).)*{POLICY}.*?)^```$",
        written,
        re.MULTILINE | re.DOTALL,
    )
    *typing, script = shlex.split(command)
    assert " ".join(typing) == "docker compose -f compose.prod.yaml exec keycloak-realm bash -c"
    address, _ = FrontBrowser.authorization()
    by_hand: dict[str, dict[str, object]] = {
        "profiles": {"name": "by-hand", "executors": []},
        "policies": {"name": "by-hand", "enabled": True, "conditions": [], "profiles": ["by-hand"]},
    }
    try:
        with administering() as realm:
            for kind, added in by_hand.items():
                held = client_policies(realm)[kind]
                put = realm.put(f"/client-policies/{kind}", json={kind: [*held, added]})
                assert put.status_code == 204, put.text
            before = client_policies(realm)
            assert httpx2.get(address, timeout=30).status_code == 200
            assert rename_executor(KNOWN, UNKNOWN) == 1
            assert httpx2.get(address, timeout=30).status_code == 500
            for _ in range(2):  # Typed again, it takes nothing more.
                done = in_realm_container("bash", "-c", script)
                assert done.returncode == 0, done.stderr
                assert POLICY not in done.stdout
                assert httpx2.get(address, timeout=30).status_code == 200
                assert client_policies(realm) == {
                    kind: [item for item in items if item["name"] != POLICY]
                    for kind, items in before.items()
                }
        assert in_realm_container("sh", "-c", LEFT).stdout == ""
    finally:
        # A command that failed leaves the realm blocked, which no application gets past: the name
        # first, or the tests that follow fail on their turn. After a success there is none to give
        # back.
        try:
            rename_executor(UNKNOWN, KNOWN)
        finally:
            outcome = applied_again()
    assert outcome == "done"
    # « la remontée la repose en réappliquant le royaume »
    with administering() as realm:
        applied = client_policies(realm)
    assert all(POLICY in {item["name"] for item in items} for items in applied.values())
