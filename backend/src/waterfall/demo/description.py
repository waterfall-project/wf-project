# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the set says beside the reference of the witness: activities, roles, accounts.

``activities.json`` (the activities and their own rates, WF-REF-0200 and WF-REF-0210),
``access_roles.json`` and ``accounts.json`` take no form of the contract: they are read by
strict models, every key read and none missing, in the envelope of the other files (``value``).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Self
from uuid import UUID

from pydantic import Field, model_validator

from waterfall.api.contract.models import PermissionCode
from waterfall.witness.filling import Strict

if TYPE_CHECKING:
    from waterfall.witness.description import Witness

ROLES_FILE = "access_roles.json"
ACCOUNTS_FILE = "accounts.json"
ACTIVITIES_FILE = "activities.json"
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


class DemoOwnRate(Strict):
    """The own hourly rates of an activity for a category of labour, by year (WF-REF-0210)."""

    cost_category_id: UUID
    amounts: dict[int, Decimal] = Field(min_length=1)


class DemoActivity(Strict):
    """An activity of the set, with the rates that are its own: elsewhere, the default ones hold."""

    activity_id: UUID
    code: str = Field(min_length=1, max_length=20, pattern=r"\S")
    label: str = Field(min_length=1, max_length=200, pattern=r"\S")
    own_rates: tuple[DemoOwnRate, ...]


class DemoActivities(Strict):
    """The activities of ``activities.json``."""

    activities: tuple[DemoActivity, ...]

    @model_validator(mode="after")
    def _once(self) -> Self:
        said = {
            "activity identifier": [each.activity_id for each in self.activities],
            "activity code": [each.code for each in self.activities],
            "rated category of an activity": [
                (each.activity_id, rate.cost_category_id)
                for each in self.activities
                for rate in each.own_rates
            ],
        }
        for what, values in said.items():
            if len(set(values)) != len(values):
                message = f"the demonstration set says a {what} twice"
                raise ValueError(message)
        return self


class Description(Strict):
    """The roles and the accounts read together: every key named is a role, nothing said twice."""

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
