# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The accounts of the demonstration set in the identity provider, and their password links.

Keycloak is never asked inside a transaction (#669): the accounts are created before it, under the
lock of the command, and removed if it writes nothing. One a run broken before its transaction left
is taken up, as the bootstrap takes up its administrator's.

A local account is born without a password. While it has none, each run makes it the link of the
installation, valid until it is used (``make_installation_link``, as the bootstrap for the
administrator): it replaces the one made before. No mail is sent: the addresses of the set are in a
domain reserved to examples.
"""

from typing import IO, TYPE_CHECKING

from waterfall.core.users.interface import inscribe_password_link, no_judge, password_link_holder
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ServiceError, UnavailableError
from waterfall.platform.keycloak import IdentityProviderError
from waterfall.platform.keycloak_admin import LocalIdentity, NoInstallationLink
from waterfall.platform.logs import get_logger

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from uuid import UUID

    from waterfall.demo.description import DemoAccount
    from waterfall.platform.database import Database
    from waterfall.platform.keycloak_admin import KeycloakAdmin

# Why an account the provider holds is not taken up.
ADDRESS_NOT_LOCAL = "demo_address_not_local_in_identity_provider"

logger = get_logger(__name__)


class AddressNotLocalError(Exception):
    """An address of the set is that of an account of a directory or of an external provider."""


class ProviderAccounts:
    """The accounts a run holds in the provider: their subjects, and those it created."""

    def __init__(self, admin: KeycloakAdmin) -> None:
        """Hold none yet."""
        self._admin = admin
        self.subjects: dict[UUID, str] = {}
        self._created: list[str] = []

    def hold(self, accounts: Iterable[DemoAccount]) -> None:
        """Create each account, or take up the local one that holds its address already."""
        for account in accounts:
            identity = LocalIdentity(account.last_name, account.first_name, account.email)
            subject = self._admin.create_account(identity)
            if subject is None:
                subject = self._taken_up(account.email)
            else:
                self._created.append(subject)
            self.subjects[account.user_id] = subject

    def _taken_up(self, email: str) -> str:
        subject = self._admin.find_account(email)
        held = None if subject is None else self._admin.read_account(subject)
        if held is None or held.is_federated or held.is_relayed:
            raise AddressNotLocalError
        return held.subject

    def withdraw(self) -> None:
        """Remove the accounts this run created, Waterfall having written none.

        One the provider could not remove is logged; the next run takes it up.
        """
        for subject in self._created:
            try:
                self._admin.remove_account(subject)
            except UnavailableError, IdentityProviderError:
                logger.exception("demo.withdrawal_failed", subject=subject)


def give_links(
    database: Database, installer: KeycloakAdmin, accounts: Sequence[DemoAccount], out: IO[str]
) -> bool:
    """Write on ``out`` the address and the link of each account without a password.

    ``installer`` is the client of the bootstrap, which alone makes such a link. An account that may
    have none in Waterfall — deactivated, anonymised — is said and passed; one the provider no
    longer holds, or no longer as a local account, is said, and the answer is ``False``.
    """
    complete = True
    for account in accounts:
        try:
            with database.transaction() as session:
                holder = password_link_holder(session, account.user_id, no_judge)
        except ServiceError as refused:
            logger.warning("demo.no_link", user_id=str(account.user_id), code=refused.code)
            continue
        made = installer.make_installation_link(holder.subject)
        if made is NoInstallationLink.CREDENTIAL_HELD:
            continue
        if isinstance(made, NoInstallationLink):
            logger.error("demo.no_link", user_id=str(account.user_id), code=made.value)
            complete = False
            continue
        with database.transaction() as session:
            inscribe_password_link(session, account.user_id, Act(None, utc_now()), no_judge)
        out.write(f"{holder.email} {made}\n")
        logger.info("demo.link_made", user_id=str(account.user_id))
    return complete
