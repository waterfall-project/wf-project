# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The link and the invitation of an account the identity provider does not hold (US-4380, #5646).

A local and active account of Waterfall whose subject the realm does not hold — removed in its
console, or never created there, as the accounts of the witness —: the extension answers its own
404, which the administration client gives as a named outcome. The API refuses by the condition it
lacks, ``known_to_identity_provider``, and not by 500; nothing is written, and the log notes a
refusal, not a failure. The administration client is told the outcome here; the 404 of the
extension itself is read against the platform (``test_keycloak_unknown_account.py``).
"""

from typing import TYPE_CHECKING, Any

import pytest
from access_rows import account
from fastapi.testclient import TestClient
from sqlalchemy import select
from support import ContractClient, Logs, Watching, nowhere
from test_users_password_link import caller, invitation_of, journal, link_of, refusal

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.users.tables import UserAccount
from waterfall.platform.keycloak_admin import NoPasswordLink

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from openapi_core import OpenAPI
    from realm import TestRealm

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.keycloak_admin import InvitationFailure, PasswordLink
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-4380")

USERS = "/api/v1/users"
UNKNOWN = {"missing_condition": "known_to_identity_provider"}


class Unknowing(Watching):
    """The administration client of a realm that holds none of the accounts it is asked about."""

    def make_password_link(self, subject: str) -> PasswordLink | NoPasswordLink:
        """Note, then say the realm does not hold the account, as the extension does by its 404."""
        del subject
        self._note("make_password_link")
        return NoPasswordLink.UNKNOWN_ACCOUNT

    def send_invitation(self, subject: str) -> InvitationFailure | None:
        """Note, then say the realm does not hold the account: no mail leaves."""
        del subject
        self._note("send_invitation")
        return "unknown_account"


@pytest.fixture
def unknowing(keycloak: Keycloak, realm_settings: ServiceSettings, database: Database) -> Unknowing:
    """Give the administration client of a realm that holds no account."""
    return Unknowing(keycloak, realm_settings, database)


@pytest.fixture
def client(
    contract: OpenAPI, database: Database, keycloak: Keycloak, unknowing: Unknowing
) -> ContractClient:
    """Give a client of the API whose realm holds none of the accounts of Waterfall."""
    app = create_app(Services(database, keycloak, unknowing, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def headers(database: Database, realm: TestRealm) -> dict[str, str]:
    """Let the caller consult and change the accounts."""
    return caller(database, realm, "users.read", "users.write")


def held(database: Database, user_id: UUID) -> tuple[object, ...]:
    """Give what a write would change of an account: its state, its version, its date of change."""
    with database.transaction() as session:
        row = session.scalars(select(UserAccount).where(UserAccount.id == user_id)).one()
        return (row.state, row.lock_version, row.updated_at)


type Ask = Callable[[ContractClient, dict[str, str], UUID], Any]


@pytest.mark.parametrize(
    "case",
    [(link_of, "make_password_link"), (invitation_of, "send_invitation")],
    ids=["link", "invitation"],
)
def test_a_link_or_an_invitation_of_an_account_the_provider_does_not_hold_is_refused_saying_so(
    client: ContractClient,
    database: Database,
    headers: dict[str, str],
    unknowing: Unknowing,
    case: tuple[Ask, str],
) -> None:
    # « demander le lien de fixation d'un compte que le fournisseur d'identité ne connaît pas est
    # refusé par un refus déclaré au contrat, qui dit la cause, et non par 500 ; rien n'est
    # écrit », « le renvoi de l'invitation d'un tel compte est refusé de même ».
    ask, call = case
    user_id = account(database, "Petit", "Lucas")
    before = held(database, user_id)
    response = ask(client, headers, user_id)
    assert refusal(response) == (409, "STATE_FORBIDS_OPERATION", UNKNOWN)
    # Asked of the provider once, with no connection held; nothing inscribed, nothing changed.
    assert unknowing.held == [(call, 0)]
    assert journal(database) == []
    assert held(database, user_id) == before


@pytest.mark.parametrize("ask", [link_of, invitation_of], ids=["link", "invitation"])
def test_the_refusal_is_logged_without_an_error_with_its_correlation(
    client: ContractClient, database: Database, headers: dict[str, str], logs: Logs, ask: Ask
) -> None:
    # « le journal inscrit ce refus sans erreur, avec l'identifiant de corrélation ».
    user_id = account(database, "Petit", "Lucas")
    logs.clear()
    response = ask(client, headers, user_id)
    correlation = response.json()["correlation_id"]
    (refused,) = logs.named("request.refused")
    assert (refused["code"], refused["status"], refused["level"]) == (
        "STATE_FORBIDS_OPERATION",
        409,
        "info",
    )
    assert refused["correlation_id"] == correlation
    assert [record for record in logs.records if record["level"] in {"error", "critical"}] == []
    assert logs.named("request.failed") == []
    assert logs.named("account.invitation_not_sent") == []
    (completed,) = logs.named("request.completed")
    assert (completed["status"], completed["correlation_id"]) == (409, correlation)


def test_the_condition_is_never_listed_in_advance(
    client: ContractClient, database: Database, headers: dict[str, str]
) -> None:
    # The service learns it only by asking the provider: before as after the refusal, the link and
    # the invitation stay listed available (C5).
    user_id = account(database, "Petit", "Lucas")

    def listed() -> list[dict[str, Any]]:
        read = client.get(f"{USERS}/{user_id}", headers=headers)
        assert read.status_code == 200, read.text
        commands = read.json()["available_commands"]
        return [each for each in commands if each["command"] != "deactivate"]

    available: list[dict[str, Any]] = [
        {"command": command, "is_available": True, "missing_conditions": []}
        for command in ("create_password_link", "resend_invitation")
    ]
    assert listed() == available
    assert link_of(client, headers, user_id).status_code == 409
    assert listed() == available
