# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The API knows its caller by the access token alone, and reads the rest in its base.

The tokens are signed by keys the test makes and serves as Keycloak serves its own
(``realm.py``): the validation tried is that of the service. Reading in Keycloak a person
unknown to Waterfall, and closing sessions, need Keycloak itself:
``test_keycloak_authentication.py``; what is done with the person read is tried here.
"""

import math
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime
from http import HTTPStatus
from typing import TYPE_CHECKING, Any

import pytest
from access_rows import cited
from fastapi.testclient import TestClient
from realm import KEY, TestRealm, new_key
from sqlalchemy import insert
from support import ContractClient, Logs, Watching, bearer, nowhere, raw_account

from waterfall.api.app import create_app
from waterfall.api.authentication import (
    Services,
    admit,
    calling,
    signed_in_before_sessions_closed,
)
from waterfall.core.users.interface import NotAdmitted, read_account_of_subject
from waterfall.core.users.tables import UserAccount
from waterfall.platform.errors import UnauthenticatedError, UnavailableError
from waterfall.platform.keycloak import (
    KEYS_MAX_AGE_SECONDS,
    KEYS_REREAD_SECONDS,
    Bearer,
    IdentityProviderError,
    Keycloak,
)
from waterfall.platform.keycloak_admin import ProviderAccount
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from collections.abc import Callable

    from openapi_core import OpenAPI
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.settings import ServiceSettings

ME = "/api/v1/me"
SESSIONS = "/api/v1/me/sessions"
SUBJECT = "4b1f0c1e-9a51-4c47-8d0e-2f6a1c3e5b70"


def account(database: Database, **overrides: object) -> dict[str, Any]:
    """Write an account whose subject is ``SUBJECT``, with the changes a test asks for."""
    row = raw_account(idp_subject=SUBJECT, **overrides)
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**row))
    return row


def refusal(response: Any) -> tuple[int, str]:
    """Give the status and the code of a refusal."""
    return response.status_code, response.json()["code"]


def test_the_account_of_the_subject_of_the_token_is_the_caller(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    row = account(database, display_preferences={"theme": "dark"})
    response = api.get(ME, headers=bearer(realm.token(SUBJECT, KEY)))
    assert response.status_code == 200
    me = response.json()
    assert (me["user_id"], me["email"], me["origin"]) == (str(row["id"]), row["email"], "local")
    assert (me["is_active"], me["lock_version"], me["has_avatar"]) == (True, 1, False)
    # A preference never chosen is absent, not null.
    assert me["display_preferences"] == {"theme": "dark"}
    assert me["audit"]["created_by"] == {"kind": "platform"}
    assert (me["org_node_id"], me["org_node_label"]) == (None, None)


@pytest.mark.parametrize("email", ["x@corp.local", "A@Example.ORG"])
def test_the_address_of_the_caller_is_given_as_it_is_held(
    email: str, api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # A special-use domain, capitals in the domain: neither refused nor rewritten.
    account(database, email=email)
    response = api.get(ME, headers=bearer(realm.token(SUBJECT, KEY)))
    assert (response.status_code, response.json()["email"]) == (200, email)


def test_an_account_without_any_role_has_no_permission(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    account(database, origin="identity_provider")
    me = api.get(ME, headers=bearer(realm.token(SUBJECT, KEY))).json()
    assert (me["access_role_ids"], me["access_role_labels"], me["permissions"]) == ([], [], [])


def test_the_author_of_an_account_is_named_as_it_is_shown(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    author = raw_account(first_name="Inès", last_name="Roux", email="ines.roux@example.org")
    with database.transaction() as session:
        session.execute(insert(UserAccount).values(**author))
    account(database, updated_by=author["id"], updated_at=datetime(2026, 10, 2, tzinfo=UTC))
    me = api.get(ME, headers=bearer(realm.token(SUBJECT, KEY))).json()
    assert me["audit"]["updated_by"] == cited(str(author["id"]), "Inès Roux")
    assert me["audit"]["updated_at"] == "2026-10-02T00:00:00Z"


def test_the_caller_is_the_author_of_the_records_of_its_request(
    api: ContractClient, database: Database, realm: TestRealm, logs: Logs
) -> None:
    row = account(database)
    api.get(ME, headers=bearer(realm.token(SUBJECT, KEY)))
    (record,) = logs.named("request.completed")
    assert (record["actor"], record["status"]) == (str(row["id"]), 200)


def test_a_deactivated_account_is_refused_whatever_its_token(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    account(database, state="deactivated")
    response = api.get(ME, headers=bearer(realm.token(SUBJECT, KEY)))
    assert refusal(response) == (401, "ACCOUNT_DEACTIVATED")


@pytest.mark.requirement("WF-ARC-0030-A")
def test_an_expired_access_token_is_refused(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    account(database)
    response = api.get(ME, headers=bearer(realm.token(SUBJECT, KEY, lifetime=-1)))
    assert refusal(response) == (401, "SESSION_EXPIRED")


@pytest.mark.requirement("WF-ARC-0030-A")
def test_an_access_token_signed_by_another_key_is_refused(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    account(database)
    # The identifier of a key of the realm, the signature of another key.
    forged = realm.token(SUBJECT, KEY, key=new_key())
    assert refusal(api.get(ME, headers=bearer(forged))) == (401, "SESSION_REQUIRED")
    # Expired as well, it is still refused for its signature, not for its expiry.
    expired = realm.token(SUBJECT, KEY, key=new_key(), lifetime=-1)
    assert refusal(api.get(ME, headers=bearer(expired))) == (401, "SESSION_REQUIRED")


@pytest.mark.requirement("WF-ARC-0030-A")
@pytest.mark.usefixtures("realm")
def test_an_access_token_signed_by_a_key_the_realm_does_not_have_is_refused(
    api: ContractClient, database: Database
) -> None:
    account(database)
    unknown = TestRealm()
    try:
        unknown.add_key("key-of-another-realm")
        token = unknown.token(SUBJECT, "key-of-another-realm")
    finally:
        unknown.stop()
    assert refusal(api.get(ME, headers=bearer(token))) == (401, "SESSION_REQUIRED")


def test_a_key_the_realm_adds_is_read_when_a_token_first_names_it(
    realm_settings: ServiceSettings, realm: TestRealm
) -> None:
    now = [1000.0]
    with closing(Keycloak(realm_settings, clock=lambda: now[0])) as keycloak:
        assert keycloak.validate(realm.token(SUBJECT, KEY)).subject == SUBJECT
        # The realm rotates its keys: the new one is read at the first token it signs.
        realm.add_key("key-2")
        now[0] += KEYS_REREAD_SECONDS
        assert keycloak.validate(realm.token(SUBJECT, "key-2")).subject == SUBJECT
        assert keycloak.validate(realm.token(SUBJECT, KEY)).subject == SUBJECT
        assert realm.reads == 2


@pytest.mark.parametrize(
    "claims",
    [
        # A token the realm lends to another client, its command line for one (#644).
        {"aud": "account"},
        {"iss": "http://127.0.0.1:9/auth/realms/waterfall"},
        {"sub": ""},
        # The API says by which client its caller acts (US-5270): a token that does not is none.
        {"azp": ""},
        {"azp": None},
        {"azp": ["waterfall-front"]},
    ],
    ids=[
        "another audience",
        "another issuer",
        "no subject",
        "an empty client",
        "no client",
        "a client that is no text",
    ],
)
def test_a_token_that_is_not_for_the_api_of_this_realm_is_refused(
    claims: dict[str, object], api: ContractClient, database: Database, realm: TestRealm
) -> None:
    account(database)
    token = realm.token(SUBJECT, KEY, claims=claims)
    assert refusal(api.get(ME, headers=bearer(token))) == (401, "SESSION_REQUIRED")


@pytest.mark.requirement("WF-ARC-0030-A")
def test_a_token_expired_or_signed_by_another_key_is_refused_whichever_client_presents_it(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Un jeton d’accès expiré, ou signé par une autre clé, est refusé. »
    account(database)
    lent_to = {"azp": "contract-program"}
    assert api.get(ME, headers=bearer(realm.token(SUBJECT, KEY, claims=lent_to))).status_code == 200
    expired = realm.token(SUBJECT, KEY, claims=lent_to, lifetime=-1)
    assert refusal(api.get(ME, headers=bearer(expired))) == (401, "SESSION_EXPIRED")
    forged = realm.token(SUBJECT, KEY, claims=lent_to, key=new_key())
    assert refusal(api.get(ME, headers=bearer(forged))) == (401, "SESSION_REQUIRED")


@pytest.mark.story("US-5270")
def test_the_client_and_the_moment_of_issue_of_a_token_are_read_from_it(
    realm_settings: ServiceSettings, realm: TestRealm, database: Database
) -> None:
    row = account(database)
    signed_in = datetime(2026, 10, 11, 12, 0, 0, tzinfo=UTC)
    issued = datetime(2026, 10, 11, 12, 4, 0, tzinfo=UTC)
    token = realm.token(
        SUBJECT,
        KEY,
        claims={
            "azp": "contract-program",
            "auth_time": int(signed_in.timestamp()),
            "iat": int(issued.timestamp()),
            "sid": "a-session",
        },
    )
    with closing(Keycloak(realm_settings)) as keycloak:
        read = keycloak.validate(token)
    assert read == Bearer(SUBJECT, "contract-program", signed_in, issued, "a-session")
    with database.transaction() as session:
        held = read_account_of_subject(session, SUBJECT)
    assert held is not None
    caller = calling(held, read)
    assert (caller.user_id, caller.client, caller.session_id) == (
        row["id"],
        "contract-program",
        "a-session",
    )


def test_a_token_issued_by_a_clock_a_little_ahead_is_taken(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    account(database)
    ahead = realm.token(SUBJECT, KEY, claims={"iat": int(time.time()) + 60})
    assert api.get(ME, headers=bearer(ahead)).status_code == 200


def test_a_token_without_a_moment_of_issue_or_of_sign_in_is_refused(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # Without them, a token of a sign-in before its holder signed out could not be told (#668).
    account(database)
    for claim in ("iat", "auth_time"):
        for moment in (None, "yesterday", True):
            token = realm.token(SUBJECT, KEY, claims={claim: moment})
            assert refusal(api.get(ME, headers=bearer(token))) == (401, "SESSION_REQUIRED")


@pytest.mark.parametrize("moment", [1e20, -1e20, math.inf, math.nan], ids=repr)
def test_a_moment_of_sign_in_beyond_any_date_is_refused_as_no_session(
    moment: float, api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # Signed by the realm, a number no date holds is no moment: refused in the envelope, not a 500.
    account(database)
    for claim in ("iat", "auth_time"):
        token = realm.token(SUBJECT, KEY, claims={claim: moment})
        assert refusal(api.get(ME, headers=bearer(token))) == (401, "SESSION_REQUIRED")


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_sign_out_refuses_every_token_of_a_sign_in_before_it_refreshed_or_not(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Un utilisateur qui se déconnecte ne peut plus agir avec ses jetons. » The moment is noted
    # before Keycloak is asked: the realm of test, which serves no administration API, fails then,
    # as a Keycloak that leaves the sessions open, and the tokens of a sign-in before it are
    # refused all the same — one lent to an application next to Waterfall's, without waiting for
    # its expiry (#668), and one refreshed since, issued after the sign-out (#835) —, as revoked:
    # the front asks for the identifiers again on that code alone, Keycloak's session living still
    # (#855).
    account(database)
    signed_in = int(time.time()) - 60
    mine = realm.token(SUBJECT, KEY, claims={"auth_time": signed_in})
    neighbour = realm.token(SUBJECT, KEY, claims={"auth_time": signed_in, "azp": "neighbour"})
    assert api.get(ME, headers=bearer(neighbour)).status_code == 200
    ended = api.delete(SESSIONS, headers=bearer(mine))
    assert refusal(ended) == (503, "COMPONENT_UNAVAILABLE")
    after = int(time.time()) + 1
    refreshed = realm.token(SUBJECT, KEY, claims={"auth_time": signed_in, "iat": after})
    for token in (mine, neighbour, refreshed):
        assert refusal(api.get(ME, headers=bearer(token))) == (401, "SESSION_REVOKED")
    # Signed in again, the next second.
    again = realm.token(SUBJECT, KEY, claims={"auth_time": after, "iat": after})
    assert api.get(ME, headers=bearer(again)).status_code == 200


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_token_expired_and_before_the_sign_out_is_refused_as_expired_then_its_refresh_as_revoked(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Un utilisateur qui se déconnecte ne peut plus agir avec ses jetons. » The expiry prevails:
    # a token both expired and of a sign-in before the closing is refused as expired, on which the
    # front refreshes; the token refreshed, of the same sign-in, is refused as revoked, on which
    # alone the front asks for the identifiers again (#855).
    account(database)
    now = int(time.time())
    signed_in = now - 600
    mine = realm.token(SUBJECT, KEY, claims={"auth_time": signed_in})
    assert refusal(api.delete(SESSIONS, headers=bearer(mine))) == (503, "COMPONENT_UNAVAILABLE")
    expired = realm.token(
        SUBJECT, KEY, claims={"auth_time": signed_in, "iat": now - 400, "exp": now - 100}
    )
    assert refusal(api.get(ME, headers=bearer(expired))) == (401, "SESSION_EXPIRED")
    refreshed = realm.token(SUBJECT, KEY, claims={"auth_time": signed_in, "iat": now + 1})
    assert refusal(api.get(ME, headers=bearer(refreshed))) == (401, "SESSION_REVOKED")


@pytest.mark.requirement("WF-SEC-0020-A")
def test_a_token_without_a_moment_of_sign_in_is_told_by_its_moment_of_issue(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Un utilisateur qui se déconnecte ne peut plus agir avec ses jetons. » A token without
    # ``auth_time`` — a client of the realm whose scopes do not give it — is dated by its issue:
    # issued before the sign-out, it is refused; after, it is taken (#835).
    account(database)
    before = realm.token(SUBJECT, KEY, claims={"iat": int(time.time()) - 1})
    assert refusal(api.delete(SESSIONS, headers=bearer(before))) == (503, "COMPONENT_UNAVAILABLE")
    after = realm.token(SUBJECT, KEY, claims={"iat": int(time.time()) + 1})
    assert refusal(api.get(ME, headers=bearer(before))) == (401, "SESSION_REVOKED")
    assert api.get(ME, headers=bearer(after)).status_code == 200


@pytest.mark.parametrize(
    ("signed_in", "refused"),
    [(-1.0, True), (0.0, True), (0.999, True), (1.0, False)],
    ids=["the second before", "its very second", "the same second", "the second after"],
)
def test_a_sign_in_of_the_second_of_the_closing_may_precede_it_and_is_refused(
    signed_in: float, refused: bool
) -> None:
    # The moment of the sign-in is written to the second: 12:00:00 covers 12:00:00.000 to .999.
    closed = datetime(2026, 10, 11, 12, 0, 0, 500_000, tzinfo=UTC)
    second = datetime(2026, 10, 11, 12, 0, 0, tzinfo=UTC).timestamp()
    moment = datetime.fromtimestamp(int(second + signed_in), UTC)
    bearer_of = Bearer(SUBJECT, "waterfall-front", moment, moment)
    assert signed_in_before_sessions_closed(bearer_of, closed) is refused
    assert signed_in_before_sessions_closed(bearer_of, None) is False


@pytest.mark.parametrize(
    "header",
    [None, "Basic dXNlcjpwYXNz", "Bearer", "Bearer not-a-token", "Bearer e30.e30.e30"],
)
def test_a_request_without_a_readable_access_token_is_refused(
    header: str | None, api: ContractClient
) -> None:
    headers = {} if header is None else {"Authorization": header}
    response = api.get(ME, headers=headers)
    assert refusal(response) == (401, "SESSION_REQUIRED")
    response = api.delete(SESSIONS, headers=headers)
    assert refusal(response) == (401, "SESSION_REQUIRED")


def test_closing_the_sessions_while_keycloak_does_not_answer_is_a_component_unavailable(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    account(database)
    token = realm.token(SUBJECT, KEY)
    assert api.get(ME, headers=bearer(token)).status_code == 200
    realm.stop()
    response = api.delete(SESSIONS, headers=bearer(token))
    assert refusal(response) == (503, "COMPONENT_UNAVAILABLE")
    assert response.json()["params"] == {"component": "identity_provider"}


def test_reading_the_caller_while_keycloak_does_not_answer_is_a_component_unavailable(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The keys of the realm not yet read, the first request cannot be told from one without a
    # session: Keycloak is the component that fails, as the contract declares it (#666).
    account(database)
    token = realm.token(SUBJECT, KEY)
    realm.stop()
    response = api.get(ME, headers=bearer(token))
    assert refusal(response) == (503, "COMPONENT_UNAVAILABLE")
    assert response.json()["params"] == {"component": "identity_provider"}


def test_a_key_unknown_to_the_realm_is_not_read_again_more_than_once_in_a_while(
    realm_settings: ServiceSettings, realm: TestRealm
) -> None:
    now = [1000.0]
    with closing(Keycloak(realm_settings, clock=lambda: now[0])) as keycloak:
        stranger = realm.token(SUBJECT, "no-such-key", key=new_key())
        for _ in range(3):
            with pytest.raises(UnauthenticatedError):
                keycloak.validate(stranger)
        assert realm.reads == 1
        now[0] += KEYS_REREAD_SECONDS
        with pytest.raises(UnauthenticatedError):
            keycloak.validate(stranger)
        assert realm.reads == 2
        assert keycloak.validate(realm.token(SUBJECT, KEY)).subject == SUBJECT
        assert realm.reads == 2


def test_keys_the_realm_cannot_sign_with_are_a_defect_of_the_platform(
    realm_settings: ServiceSettings,
) -> None:
    # A realm that serves its key for encryption alone.
    empty = TestRealm()
    keycloak = Keycloak(realm_settings.model_copy(update={"keycloak_address": empty.address}))
    try:
        with pytest.raises(IdentityProviderError, match="not usable"):
            keycloak.validate(empty.token(SUBJECT, KEY, key=new_key()))
    finally:
        keycloak.close()
        empty.stop()


def test_a_key_the_realm_removes_stops_serving_once_the_keys_are_old(
    realm_settings: ServiceSettings, realm: TestRealm
) -> None:
    now = [1000.0]
    with closing(Keycloak(realm_settings, clock=lambda: now[0])) as keycloak:
        signed = realm.token(SUBJECT, KEY)
        assert keycloak.validate(signed).subject == SUBJECT
        # The realm signs with a new key, and no longer trusts the old one: the keys are read again
        # within the life of an access token.
        realm.add_key("key-2")
        realm.remove_key(KEY)
        now[0] += KEYS_MAX_AGE_SECONDS
        with pytest.raises(UnauthenticatedError) as refused:
            keycloak.validate(signed)
        assert refused.value.code == "SESSION_REQUIRED"
        assert realm.reads == 2


def test_the_keys_already_read_serve_while_keycloak_does_not_answer(
    realm_settings: ServiceSettings, realm: TestRealm, logs: Logs
) -> None:
    now = [1000.0]
    with closing(Keycloak(realm_settings, clock=lambda: now[0])) as keycloak:
        signed = realm.token(SUBJECT, KEY)
        assert keycloak.validate(signed).subject == SUBJECT
        realm.stop()
        now[0] += KEYS_MAX_AGE_SECONDS
        # Not a 503 at every request: the keys of a moment ago, asked for again in a while.
        for _ in range(3):
            assert keycloak.validate(signed).subject == SUBJECT
        assert len(logs.named("identity_provider.unreachable")) == 1
        assert len(logs.named("identity_provider.keys_kept")) == 1


def test_keys_keycloak_fails_to_serve_are_a_component_unavailable(
    keycloak: Keycloak, realm: TestRealm
) -> None:
    realm.status = HTTPStatus.SERVICE_UNAVAILABLE
    with pytest.raises(UnavailableError) as refused:
        keycloak.validate(realm.token(SUBJECT, KEY))
    assert (refused.value.code, refused.value.params) == (
        "COMPONENT_UNAVAILABLE",
        {"component": "identity_provider"},
    )


@pytest.mark.parametrize(
    ("status", "failure", "message"),
    [
        (HTTPStatus.SERVICE_UNAVAILABLE, UnavailableError, "COMPONENT_UNAVAILABLE"),
        (HTTPStatus.NOT_FOUND, IdentityProviderError, "certs answered 404"),
    ],
    ids=["unavailable", "not served"],
)
def test_a_failure_to_read_the_keys_is_given_again_until_they_are_read_again(
    status: HTTPStatus,
    failure: type[Exception],
    message: str,
    realm_settings: ServiceSettings,
    realm: TestRealm,
) -> None:
    now = [1000.0]
    with closing(Keycloak(realm_settings, clock=lambda: now[0])) as keycloak:
        signed = realm.token(SUBJECT, KEY)
        realm.status = status
        with pytest.raises(failure, match=message):
            keycloak.validate(signed)
        # A second later, the failure of Keycloak again, not a session missing; it is not asked.
        now[0] += 1
        with pytest.raises(failure, match=message):
            keycloak.validate(signed)
        assert realm.reads == 1
        # Keycloak back, the token is taken once the keys may be read again.
        realm.status = HTTPStatus.OK
        now[0] += KEYS_REREAD_SECONDS
        assert keycloak.validate(signed).subject == SUBJECT
        assert realm.reads == 2


def test_a_token_whose_key_is_not_held_while_keycloak_fails_is_a_component_unavailable(
    realm_settings: ServiceSettings, realm: TestRealm
) -> None:
    now = [1000.0]
    with closing(Keycloak(realm_settings, clock=lambda: now[0])) as keycloak:
        signed = realm.token(SUBJECT, KEY)
        assert keycloak.validate(signed).subject == SUBJECT
        # The realm adds a key while Keycloak fails: a token it signs is not one without a session.
        rotated = realm.token(SUBJECT, "key-2", key=realm.add_key("key-2"))
        realm.status = HTTPStatus.SERVICE_UNAVAILABLE
        now[0] += KEYS_REREAD_SECONDS
        for _ in range(2):
            with pytest.raises(UnavailableError):
                keycloak.validate(rotated)
            now[0] += 1
        assert keycloak.validate(signed).subject == SUBJECT
        assert realm.reads == 2
        realm.status = HTTPStatus.OK
        now[0] += KEYS_REREAD_SECONDS
        assert keycloak.validate(rotated).subject == SUBJECT


def wait_until(condition: Callable[[], bool], what: str) -> None:
    """Wait until ``condition`` holds, ten seconds at most, or fail saying ``what`` (#674)."""
    deadline = time.monotonic() + 10
    while not condition():
        if time.monotonic() > deadline:
            pytest.fail(f"{what} did not happen within ten seconds")
        time.sleep(0.01)


def test_a_request_whose_key_is_held_does_not_wait_for_the_keys_being_read(
    realm_settings: ServiceSettings, realm: TestRealm
) -> None:
    # Keycloak answers later than the client waits; the delays are shortened, that between two
    # readings below the time a reading takes.
    later = [0.0]
    with closing(
        Keycloak(
            realm_settings, clock=lambda: time.monotonic() + later[0], timeout=0.5, keys_reread=0.4
        )
    ) as keycloak:
        signed = realm.token(SUBJECT, KEY)
        assert keycloak.validate(signed).subject == SUBJECT
        realm.delay = 5.0
        later[0] += KEYS_MAX_AGE_SECONDS
        with ThreadPoolExecutor(1) as reader:
            reading = reader.submit(keycloak.validate, signed)
            wait_until(lambda: realm.reads >= 2, "the second reading of the keys")
            assert keycloak.validate(signed).subject == SUBJECT
            assert not reading.done()
            assert reading.result().subject == SUBJECT
        # The delay between two readings counts from the end of the one that failed.
        assert keycloak.validate(signed).subject == SUBJECT
        assert realm.reads == 2
        realm.delay = 0.0
        later[0] += 0.4
        assert keycloak.validate(signed).subject == SUBJECT
        assert realm.reads == 3


def test_a_request_whose_key_is_not_held_waits_a_while_for_the_keys_being_read(
    realm_settings: ServiceSettings, realm: TestRealm
) -> None:
    # Keycloak accepts the connection and answers late: the request that reads the keys holds
    # the lock; another one, whose key is not held, is refused before it ends (#674).
    with closing(Keycloak(realm_settings, timeout=5.0, keys_wait=0.2)) as keycloak:
        signed = realm.token(SUBJECT, KEY)
        realm.delay = 2.0
        with ThreadPoolExecutor(1) as reader:
            reading = reader.submit(keycloak.validate, signed)
            wait_until(lambda: realm.reads >= 1, "the reading of the keys")
            started = time.monotonic()
            with pytest.raises(UnavailableError) as refused:
                keycloak.validate(signed)
            assert time.monotonic() - started < 1.0
            assert refused.value.code == "COMPONENT_UNAVAILABLE"
            assert not reading.done()
            assert reading.result().subject == SUBJECT
        assert realm.reads == 1


def test_the_keys_already_read_serve_while_keycloak_serves_other_than_them(
    realm_settings: ServiceSettings, realm: TestRealm, logs: Logs
) -> None:
    # A defect of the platform has the fate of a failure (#674): the keys held serve, a token
    # whose key is not held is refused as the defect, until the keys may be read again.
    now = [1000.0]
    with closing(Keycloak(realm_settings, clock=lambda: now[0])) as keycloak:
        signed = realm.token(SUBJECT, KEY)
        assert keycloak.validate(signed).subject == SUBJECT
        rotated = realm.token(SUBJECT, "key-2", key=realm.add_key("key-2"))
        realm.status = HTTPStatus.NOT_FOUND
        now[0] += KEYS_MAX_AGE_SECONDS
        for _ in range(3):
            assert keycloak.validate(signed).subject == SUBJECT
        (kept,) = logs.named("identity_provider.keys_kept")
        assert kept["fault"] == "IdentityProviderError"
        with pytest.raises(IdentityProviderError, match="certs answered 404"):
            keycloak.validate(rotated)
        assert realm.reads == 2


def test_keys_keycloak_does_not_serve_are_a_defect_of_the_platform(
    keycloak: Keycloak, realm: TestRealm
) -> None:
    # The address of the keys answers, but not with them: the realm is not the one configured.
    realm.status = HTTPStatus.NOT_FOUND
    with pytest.raises(IdentityProviderError, match="certs answered 404"):
        keycloak.validate(realm.token(SUBJECT, KEY))


def test_no_connection_is_held_while_keycloak_is_asked_for_a_caller_or_her_sessions(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    realm: TestRealm,
) -> None:
    # The realm of test serves no administration API: Keycloak fails, after it is asked (#669).
    watching = Watching(keycloak, realm_settings, database)
    app = create_app(Services(database, keycloak, watching, *nowhere()))
    client = ContractClient(TestClient(app, raise_server_exceptions=False), contract)
    unknown = client.get(ME, headers=bearer(realm.token("a-person-of-the-directory", KEY)))
    assert refusal(unknown) == (503, "COMPONENT_UNAVAILABLE")
    account(database)
    ended = client.delete(SESSIONS, headers=bearer(realm.token(SUBJECT, KEY)))
    assert refusal(ended) == (503, "COMPONENT_UNAVAILABLE")
    assert watching.held == [("read_account", 0), ("close_sessions", 0)]


def provider_account(**overrides: Any) -> ProviderAccount:
    """Describe the subject as an account the directory holds, with the changes asked for."""
    fields: dict[str, Any] = {
        "subject": SUBJECT,
        "last_name": "Annuaire",
        "first_name": "Dominique",
        "email": "dominique.annuaire@waterfall.test",
        "is_federated": True,
        "is_relayed": False,
        **overrides,
    }
    return ProviderAccount(**fields)


def test_a_person_the_provider_admits_is_given_an_account(session: Session, logs: Logs) -> None:
    with logging_context(correlation_id="admission"):
        admitted = admit(session, SUBJECT, provider_account())
    assert (admitted.subject, admitted.origin, admitted.email) == (
        SUBJECT,
        "directory",
        "dominique.annuaire@waterfall.test",
    )
    (record,) = logs.named("account.created")
    assert (record["user_id"], record["origin"]) == (str(admitted.user_id), "directory")
    assert logs.named("account.attached") == []


def test_a_person_of_the_directory_attached_by_her_address_is_said_attached_in_the_log(
    session: Session, logs: Logs
) -> None:
    # #707, #2243: a local account holds her address; it is hers from now on, and the log says
    # the attachment, not a creation.
    held = raw_account(email="Dominique.Annuaire@waterfall.test")
    session.execute(insert(UserAccount).values(**held))
    with logging_context(correlation_id="admission"):
        admitted = admit(session, SUBJECT, provider_account())
    assert (admitted.user_id, admitted.subject, admitted.origin) == (
        held["id"],
        SUBJECT,
        "directory",
    )
    (record,) = logs.named("account.attached")
    assert (record["user_id"], record["origin"]) == (str(held["id"]), "directory")
    assert logs.named("account.created") == []


def test_a_person_admitted_meanwhile_is_found_and_the_log_says_nothing_of_it(
    session: Session, logs: Logs
) -> None:
    # #2243: a concurrent first request admitted her first; this one finds her account as it is.
    with logging_context(correlation_id="admission"):
        first = admit(session, SUBJECT, provider_account())
        logs.clear()
        found = admit(session, SUBJECT, provider_account(last_name="Autre"))
    assert found == first
    said = [record["event"] for record in logs.records]
    assert [event for event in said if event.startswith("account.")] == []


@pytest.mark.parametrize(
    ("provider", "reason"),
    [
        (None, NotAdmitted.UNKNOWN_TO_PROVIDER),
        (provider_account(is_federated=False), NotAdmitted.LOCAL_ACCOUNT),
        (provider_account(email=""), NotAdmitted.NO_ADDRESS),
        (provider_account(is_enabled=False), NotAdmitted.DISABLED),
    ],
    ids=["unknown to the provider", "local account", "no address", "disabled by the provider"],
)
def test_a_person_refused_at_her_first_request_is_refused_with_its_cause_in_the_log(
    provider: ProviderAccount | None, reason: NotAdmitted, session: Session, logs: Logs
) -> None:
    with pytest.raises(UnauthenticatedError) as refused:
        admit(session, SUBJECT, provider)
    # Not a deactivated account, which it never was (#664).
    assert refused.value.code == "ACCOUNT_NOT_ADMITTED"
    (record,) = logs.named("account.not_admitted")
    assert (record["subject"], record["reason"]) == (SUBJECT, reason.value)
