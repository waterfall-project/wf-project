# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The link and the invitation of an account the realm does not hold, on the platform (US-4380).

The extension refuses both by its own 404 (``unknown_user``): the administration client reads it as
an account unknown to the realm, not as a failure of the provider, and the API refuses by the
condition it lacks, ``known_to_identity_provider`` (#5646). Run by ``make test-keycloak``, with the
variables of ``test_keycloak_authentication.py``.
"""

from typing import TYPE_CHECKING
from uuid import uuid4

import keycloak_support
import pytest
from access_rows import account
from sqlalchemy import select
from test_keycloak_authentication import NOBODY, USERS
from test_keycloak_platform import served_settings

from waterfall.platform.audit import AuditEntry
from waterfall.platform.keycloak_admin import KeycloakAdmin, NoPasswordLink

if TYPE_CHECKING:
    from keycloak_support import Administrator
    from support import ContractClient, Logs, Watching

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak

pytestmark = [pytest.mark.keycloak, pytest.mark.story("US-4380")]

keycloak = keycloak_support.keycloak
watching = keycloak_support.watching
api = keycloak_support.api
admin = keycloak_support.admin
logs = keycloak_support.logs
made = keycloak_support.made
administrator = keycloak_support.administrator


def test_the_404_of_the_extension_is_an_account_unknown_to_the_realm(keycloak: Keycloak) -> None:
    # Neither ``IdentityProviderError`` nor a provider unavailable: an outcome named.
    administration = KeycloakAdmin(keycloak, served_settings())
    assert administration.make_password_link(NOBODY) is NoPasswordLink.UNKNOWN_ACCOUNT
    assert administration.send_invitation(NOBODY) == "unknown_account"


def test_a_link_or_an_invitation_of_an_account_the_realm_does_not_hold_is_refused_saying_so(
    api: ContractClient,
    database: Database,
    administrator: Administrator,
    watching: Watching,
    logs: Logs,
) -> None:
    # As an account of the witness: local and active in Waterfall, its subject unknown to the realm.
    user_id = account(database, "Petit", "Lucas", idp_subject=str(uuid4()))
    for path in ("password-link", "invitation"):
        logs.clear()
        refused = api.post(f"{USERS}/{user_id}/{path}", headers=administrator.headers)
        body = refused.json()
        assert (refused.status_code, body["code"], body["params"]) == (
            409,
            "STATE_FORBIDS_OPERATION",
            {"missing_condition": "known_to_identity_provider"},
        ), path
        (noted,) = logs.named("request.refused")
        assert (noted["level"], noted["correlation_id"]) == ("info", body["correlation_id"])
        assert [record for record in logs.records if record["level"] == "error"] == []
    assert watching.held == [("make_password_link", 0), ("send_invitation", 0)]
    with database.transaction() as session:
        inscribed = session.scalars(
            select(AuditEntry.action).where(AuditEntry.object_id == user_id)
        ).all()
    assert inscribed == []
