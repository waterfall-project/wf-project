# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the demonstration set writes in Waterfall, in one transaction, and what refuses it first.

The reference first, by the slices of the witness (``witness.loader``), its chronology left out,
and the activities of the set after the default rates (``activities``), the rates of both written
up to the year of the loading and no further: those to come are not known, and a project is priced
for them by its rate of inflation (WF-DEV-0030); then the roles the set adds
and its accounts, under the identifiers the description imposes. The story of the projects of the
set comes after them. Each slice writes nothing the platform holds already, as those of the witness
do: a second loading writes nothing, and a platform that holds a
part of an object is refused (409 ``ALREADY_EXISTS``).

A platform that holds a tree of organisation or a project, and not the tree of the set, is not one
for it: the witness, the reference set, a real installation. It is refused before anything is
written, here and in the identity provider.
"""

from functools import partial
from typing import TYPE_CHECKING

from waterfall.core.access_roles.interface import (
    RoleFilters,
    RoleSort,
    RoleWrite,
    create_role,
    give_first_roles,
    list_roles,
    predefined_roles,
)
from waterfall.core.cost_settings.interface import reference_settings_installed
from waterfall.core.projects.interface import first_project
from waterfall.core.resource_settings.interface import NodeFilters, list_nodes
from waterfall.core.users.interface import (
    Identity,
    address_holder,
    address_taken,
    create_local_account,
    display_name,
    identity_faults,
    read_account,
)
from waterfall.demo import activities
from waterfall.demo.description import PREDEFINED_KEYS
from waterfall.platform.errors import VALIDATION_FAILED, NotFoundError, UnprocessableError
from waterfall.platform.installation import THE_ROW, Installation
from waterfall.witness import hourly_rates, org_nodes, reference_settings
from waterfall.witness import loader as witness_loader
from waterfall.witness.description import is_loaded

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.demo.description import DemoAccount, Description
    from waterfall.platform.audit import Act
    from waterfall.witness.description import Witness
    from waterfall.witness.loader import Slice

# Why the platform is not one to load the set on.
NOT_INSTALLED = "demo_platform_not_installed"
IN_USE = "demo_platform_holds_other_data"
NO_PREDEFINED_ROLE = "demo_predefined_role_missing"
# The story of the projects of the witness is its own.
WITNESS_ONLY = frozenset({"chronology"})
# The company is named by the set, where the witness keeps the name the bootstrap was given.
_NAMED = partial(reference_settings.load, fields=(*reference_settings.SET, "company_name"))


def reference_slices(until: int | None = None) -> tuple[tuple[str, Slice], ...]:
    """Give the slices of the reference of the set, in the order of the loader of the witness.

    ``until`` is the last year whose rates are written, every year of the files without it.
    """
    slices: list[tuple[str, Slice]] = []
    for name, load in witness_loader.SLICES:
        if name in WITNESS_ONLY:
            continue
        if name == "hourly_rates":
            slices.append((name, partial(hourly_rates.load, until=until)))
            # The rates the activities own stand over the default ones of the same categories.
            slices.append(("activities", partial(activities.load, until=until)))
        else:
            slices.append((name, _NAMED if name == "reference_settings" else load))
    return tuple(slices)


class PlatformRefusedError(Exception):
    """The platform is not one the set may be loaded on: said by a reason, in snake_case."""

    def __init__(self, reason: str) -> None:
        """Refuse for ``reason``."""
        super().__init__(reason)
        self.reason = reason


def check(session: Session, source: Witness, description: Description) -> list[DemoAccount]:
    """Refuse, before anything is written anywhere; give the accounts still to create.

    None when the platform holds them all.
    """
    if not reference_settings_installed(session):
        raise PlatformRefusedError(NOT_INSTALLED)
    tree = source.read(org_nodes.FILE, org_nodes.OrgNodes).root
    imposed = {node.org_node_id.root for node in tree}
    held = {
        node.node_id
        for node in list_nodes(
            session, NodeFilters(states=frozenset({True, False})), may_change=False
        )
    }
    if not imposed & held and (held or first_project(session) is not None):
        raise PlatformRefusedError(IN_USE)
    _predefined(session, description)
    _roles_loaded(session, description)
    accounts = {account.user_id for account in description.accounts}
    if is_loaded(accounts, {each for each in accounts if _holds(session, each)}):
        return []
    for account in description.accounts:
        faults = identity_faults(account.email)
        if faults:
            raise UnprocessableError(VALIDATION_FAILED, fields=tuple(faults))
        holder = address_holder(session, account.email)
        if holder is not None:
            raise address_taken(holder)
    return list(description.accounts)


def _holds(session: Session, user_id: UUID) -> bool:
    try:
        read_account(session, user_id)
    except NotFoundError:
        return False
    return True


def _predefined(session: Session, description: Description) -> dict[str, UUID]:
    """Find the delivered roles the accounts name, by their label in the installation's language."""
    wanted = {key for account in description.accounts for key in account.access_roles}
    language = session.get_one(Installation, THE_ROW).default_language
    labels = {role.key: role.label for role in predefined_roles(language)}
    held = {
        role.label: role.access_role_id
        for role in list_roles(session, RoleFilters(is_predefined=True), RoleSort())
    }
    found: dict[str, UUID] = {}
    for key in PREDEFINED_KEYS:
        if key not in wanted:
            continue
        label = labels[key]
        if label not in held:
            raise PlatformRefusedError(NO_PREDEFINED_ROLE)
        found[key] = held[label]
    return found


def _roles_loaded(session: Session, description: Description) -> bool:
    imposed = {role.access_role_id for role in description.roles}
    present = {role.access_role_id for role in list_roles(session, RoleFilters(), RoleSort())}
    return is_loaded(imposed, present)


def write(
    session: Session,
    source: Witness,
    description: Description,
    created: Sequence[DemoAccount],
    subjects: Mapping[UUID, str],
) -> list[str]:
    """Write what the platform lacks, in its order; name the slices that wrote.

    ``created`` are the accounts still to write, ``subjects`` the subject under which the identity
    provider holds each of them. The rates are written up to the year of the act of the source.
    """
    slices = reference_slices(until=source.act.at.year)
    written = [name for name, load in slices if load(session, source)]
    if _write_roles(session, description, source.act):
        written.append("access_roles")
    if created:
        _write_accounts(session, description, created, subjects, source.act)
        written.append("accounts")
    return written


def _write_roles(session: Session, description: Description, act: Act) -> bool:
    if _roles_loaded(session, description):
        return False
    for role in description.roles:
        permissions = tuple(code.value for code in role.permissions)
        create_role(
            session, RoleWrite(role.label, permissions), act, identifier=role.access_role_id
        )
    return bool(description.roles)


def _write_accounts(
    session: Session,
    description: Description,
    created: Sequence[DemoAccount],
    subjects: Mapping[UUID, str],
    act: Act,
) -> None:
    roles = _predefined(session, description)
    roles.update({role.key: role.access_role_id for role in description.roles})
    for account in created:
        identity = Identity(
            account.last_name, account.first_name, account.email, account.org_node_id
        )
        written = create_local_account(
            session, identity, subjects[account.user_id], act, account_id=account.user_id
        )
        named = (written.user_id, display_name(written.first_name, written.last_name))
        give_first_roles(session, named, [roles[key] for key in account.access_roles], act)
