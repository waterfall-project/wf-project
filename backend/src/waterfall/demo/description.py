# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the demonstration set says beside the reference: the roles it adds, and its accounts.

``access_roles.json`` and ``accounts.json`` have no equivalent in the contract: they are read by
strict models, every key read and none missing, in the envelope of the other files (``value``).
"""

from typing import TYPE_CHECKING, Self
from uuid import UUID

from pydantic import Field, model_validator

from waterfall.api.contract.models import PermissionCode
from waterfall.witness.filling import Strict

if TYPE_CHECKING:
    from waterfall.witness.description import Witness

ROLES_FILE = "access_roles.json"
ACCOUNTS_FILE = "accounts.json"
# The keys an account names the three delivered roles by; the others are declared in ROLES_FILE.
PREDEFINED_KEYS = ("administrator", "project_manager", "manager")


class DemoRole(Strict):
    """A role the set adds: the key its accounts name it by, its identifier, what it permits."""

    key: str = Field(min_length=1)
    access_role_id: UUID
    label: str = Field(min_length=1)
    permissions: tuple[PermissionCode, ...]


class DemoRoles(Strict):
    """The roles of ``access_roles.json``."""

    roles: tuple[DemoRole, ...]


class DemoAccount(Strict):
    """An account of the set: who holds it, where it is attached, the keys of its roles."""

    user_id: UUID
    last_name: str = Field(min_length=1)
    first_name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    org_node_id: UUID | None
    access_roles: tuple[str, ...]


class DemoAccounts(Strict):
    """The accounts of ``accounts.json``."""

    accounts: tuple[DemoAccount, ...]


class Description(Strict):
    """The two files read together: every key an account names is a role, nothing said twice."""

    roles: tuple[DemoRole, ...]
    accounts: tuple[DemoAccount, ...]

    @model_validator(mode="after")
    def _coherent(self) -> Self:
        keys = [*PREDEFINED_KEYS, *(role.key for role in self.roles)]
        said = {
            "role key": keys,
            "role identifier": [role.access_role_id for role in self.roles],
            "account identifier": [account.user_id for account in self.accounts],
            "address": [account.email.lower() for account in self.accounts],
        }
        for what, values in said.items():
            if len(set(values)) != len(values):
                message = f"the demonstration set says a {what} twice"
                raise ValueError(message)
        unknown = {key for account in self.accounts for key in account.access_roles} - set(keys)
        if unknown:
            message = f"the accounts name roles that are none: {', '.join(sorted(unknown))}"
            raise ValueError(message)
        return self


def read_description(source: Witness) -> Description:
    """Read the roles and the accounts of the set, before anything is written."""
    roles = source.read(ROLES_FILE, DemoRoles).roles
    accounts = source.read(ACCOUNTS_FILE, DemoAccounts).accounts
    return Description(roles=roles, accounts=accounts)
