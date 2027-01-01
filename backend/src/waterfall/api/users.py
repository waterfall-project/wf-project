# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The accounts: the operations of the family ``users`` that read, create and change them.

Each asks for the permission to consult the accounts (WF-ADM-0110): without it, an account does
not exist for the caller (404); a write asks besides for the permission to change them, the
creation for that one alone. An account is read with the roles it holds, named by the server in
the order it holds them, and with the commands its reader may exercise, each available or not
(WF-IHM-0090).

A local account is created in the identity provider, then in Waterfall, and its holder invited by
the extension of Keycloak (WF-ADM-0070, WF-ADM-0140), which also makes the link that sets its
password for an authorized user to hand over. It is born without a role: its roles are given by
the management of the roles alone, so that who changes the accounts alone never gives one the
administration (#1732). No call to the provider is made inside a transaction (#669): what
Waterfall would refuse is refused before the provider is asked, the account is written once the
provider has created it, and withdrawn from the provider if Waterfall refuses it after all, an
address taken meanwhile. An account deactivated, or withdrawn all its roles, has its sessions
closed by the provider once the write is committed (WF-SEC-0020). A local account to anonymise is
removed from it before the anonymisation is written, once checked: while the provider does not
answer, nothing is written (WF-ADM-0060). What gives an account away — its password link, its
invitation, a new address for a local one — is refused to a caller it outranks, holding a
permission he lacks, his own account excepted (403, US-3560, #3342): judged after his permissions
and before the state of the account, before the provider is asked, and again under the lock once
it has answered; such an account lists its link and its invitation to him unavailable, lacking
``holds_account_permissions`` (US-4390).

A technical account, declared in the provider by the operator, is attached here among those it
declares and none of Waterfall's is yet, under its label (WF-ADM-0210): the list and the attachment
ask it out of any transaction too, and for the permission to change the accounts alone. Its secret
is neither asked for nor given: no operation of the contract has a place for it.

Every transaction of a route of this module that changes an account (``updateUser``,
``anonymizeUser``, ``createPasswordSetupLink``, ``resendInvitation``, ``createUser``,
``attachTechnicalAccount``) takes first
the lock of the rule of the last administrator, as the guarded writes and the reading of the
accounts of the provider do (WF-ADM-0120, #2227): such a route, holding the row of an account then
waiting for the row of its author, never waits on a reading that holds that author and waits for
the account. The routes of the caller's own account (preferences, avatar, sessions) do not take it.
Every transaction of a route that takes it, by itself or under the guard (``setUserActivation``,
``setUserAccessRoles``), bounds its waits for a lock first: one a reading of a large directory
holds too long is refused (503), having written nothing (#924). Two administrators who change each
the account of the other thus queue on the lock of the rule, and never lock the rows of their two
accounts in opposite orders (#930).
"""

from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from functools import partial
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from waterfall.api.actors import actor_ref
from waterfall.api.authentication import (
    Caller,
    Services,
    ServicesOf,
    Transaction,
    bounded_transaction,
)
from waterfall.api.contract.base import Text
from waterfall.api.contract.models import (
    DeclaredTechnicalAccount,
    PaginationMeta,
    PasswordSetupLink,
    SortOrder,
    TechnicalAccountAttach,
    User,
    UserActivationWrite,
    UserAnonymizationWrite,
    UserCreate,
    UserCreated,
    UserOrigin,
    UserRolesWrite,
    UserUpdate,
)
from waterfall.api.evaluation import Acting, Requires
from waterfall.api.queries import (
    FiltersRead,
    Offset,
    Search,
    audit_column_filters,
    read_list,
    refuse_query,
)
from waterfall.core.access_roles.interface import (
    Actor,
    HeldRole,
    actor_of,
    guard_deactivation,
    holding_none,
    holding_one_of,
    labels_held,
    lock_administrators,
    outranked,
    require_not_outranked,
    roles_held_by,
    set_access_roles,
    sole_administrator,
)
from waterfall.core.resource_settings.interface import label_of, within_node
from waterfall.core.users.interface import (
    Account,
    AccountColumn,
    AccountFilters,
    AccountSort,
    AccountState,
    Identity,
    IdentityChange,
    Page,
    account_commands,
    address_holder,
    address_taken,
    anonymize_account,
    attach_technical_account,
    attachment_faults,
    change_account,
    changes_local_address,
    check_account_anonymization,
    check_account_change,
    create_local_account,
    identity_faults,
    inscribe_password_link,
    list_accounts,
    note_sessions_closed,
    password_link_holder,
    password_link_not_local,
    password_link_unknown_to_identity_provider,
    read_account,
    refuse,
    set_account_activation,
    unattached_technical_accounts,
)
from waterfall.platform.audit import Act
from waterfall.platform.audit_columns import AuditColumnFilters
from waterfall.platform.database import utc_now
from waterfall.platform.errors import (
    VALIDATION_FAILED,
    FieldError,
    UnavailableError,
    UnprocessableError,
)
from waterfall.platform.keycloak import IdentityProviderError, unavailable
from waterfall.platform.keycloak_admin import KeycloakAdmin, LocalIdentity, NoPasswordLink
from waterfall.platform.logs import get_logger

router = APIRouter(tags=["users"])

logger = get_logger(__name__)

CONSULTATION = "users.read"
CHANGE = "users.write"
# Giving or withdrawing a role is managing the roles (FBS-1.2, WF-ADM-0090): who changes the
# accounts alone does not give himself the administration.
ROLES_CHANGE = "access_roles.write"
LOCAL = "local"
TECHNICAL = "technical"
READ = [Depends(Requires(CONSULTATION))]
CREATE = [Depends(Requires(CHANGE))]
WRITE = [Depends(Requires(CONSULTATION, CHANGE))]
ATTRIBUTE = [Depends(Requires(CONSULTATION, CHANGE, ROLES_CHANGE))]
# The size of a page the contract gives when none is asked for, and the largest it allows.
DEFAULT_LIMIT = 50
GREATEST_LIMIT = 500

# What became of an invitation: the mail left, it did not, the provider holds the account as no
# local one, which has no link to mail (#2226), or does not hold it at all (US-4380).
type Invitation = Literal["sent", "not_sent", "not_local", "unknown_account"]

type UserColumn = Literal[
    "last_name",
    "first_name",
    "email",
    "origin",
    "access_roles",
    "org_node",
    "is_active",
    "created_at",
    "created_by",
    "updated_at",
    "updated_by",
]


@contextmanager
def account_transaction(services: Services) -> Generator[Session]:
    """Open a transaction of a route of the administration that changes an account, under the lock.

    The lock of the rule of the last administrator, taken before any row of an account, as the
    guarded writes and the reading of the accounts of the provider take it (WF-ADM-0120, #2227);
    waited for within the bound of the waits of the administration (#924).
    """
    with bounded_transaction(services) as session:
        lock_administrators(session)
        yield session


def account_fields(account: Account, roles: Sequence[HeldRole]) -> dict[str, object]:
    """Describe an account as the contract does, without what only one reading adds to it.

    The roles are named by the server, in the order the account holds them (WF-ARC-0020), the
    node it is attached to by its label as it is today, deactivated or not (WF-REF-0150).
    """
    return {
        "user_id": account.user_id,
        "last_name": account.last_name,
        "first_name": account.first_name,
        "email": account.email,
        "label": account.label,
        "anonymized_at": account.anonymized_at,
        "is_active": account.is_active,
        "origin": account.origin,
        "org_node_id": account.org_node_id,
        "org_node_label": account.org_node_label,
        "access_role_ids": [held.access_role_id for held in roles],
        "access_role_labels": [held.label for held in roles],
        "has_avatar": account.has_avatar,
        "avatar_version": account.avatar_version,
        "audit": {
            "created_at": account.created_at,
            "created_by": actor_ref(account.created_by),
            "updated_at": account.updated_at,
            "updated_by": actor_ref(account.updated_by),
        },
        "lock_version": account.lock_version,
    }


def users(session: Session, actor: Actor, accounts: Sequence[Account]) -> list[User]:
    """Describe accounts for the table, each with its roles and the commands its reader may use.

    The link and the invitation of an account that holds a permission its reader lacks are listed
    unavailable (US-3560, US-4390): the permissions of the accounts are read at once, not one
    account at a time.
    """
    user_ids = [account.user_id for account in accounts]
    held = roles_held_by(session, user_ids)
    may_change = CHANGE in actor.permissions
    may_attribute = may_change and ROLES_CHANGE in actor.permissions
    last = sole_administrator(session) if may_change else None
    outranking = outranked(session, actor, user_ids) if may_change else {}
    described: list[User] = []
    for account in accounts:
        state = AccountState(
            is_active=account.is_active,
            is_anonymized=account.anonymized_at is not None,
            is_last_administrator=account.user_id == last,
            is_local=account.origin == LOCAL,
            is_technical=account.origin == TECHNICAL,
        )
        commands = account_commands(
            state,
            may_change=may_change,
            may_attribute=may_attribute,
            may_take=account.user_id not in outranking,
        )
        fields = account_fields(account, held[account.user_id])
        fields["available_commands"] = [
            {
                "command": command.command,
                "is_available": command.is_available,
                "missing_conditions": list(command.missing_conditions),
            }
            for command in commands
        ]
        described.append(User.model_validate(fields))
    return described


def account_states(
    *, include_inactive: bool = False, is_active: bool | None = None
) -> frozenset[str]:
    """Read the states the table keeps.

    ``is_active`` keeps one state and prevails over ``include_inactive``, which only adds the
    deactivated accounts to the active ones (WF-IHM-0130, WF-ADM-0060).
    """
    if is_active is None:
        return frozenset({"active", "deactivated"} if include_inactive else {"active"})
    return frozenset({"active" if is_active else "deactivated"})


def role_filters(
    access_role_ids: Text | None = None, *, without_access_role: bool = False
) -> FiltersRead[AccountFilters]:
    """Read the filter of the roles: the roles asked, and the accounts without one (#2976).

    The accounts without a role are added to those that hold one of the roles asked, when both are
    given: the choices of one filter. A list refused is a fault, given rather than raised.
    """
    roles, faults = read_list("access_role_ids", access_role_ids, UUID)
    filters = AccountFilters(
        held=None if roles is None else holding_one_of(roles),
        roleless=holding_none if without_access_role else None,
    )
    return FiltersRead(filters, faults)


def account_filters(
    states: Annotated[frozenset[str], Depends(account_states)],
    roles: Annotated[FiltersRead[AccountFilters], Depends(role_filters)],
    search: Search = None,
    origins: Text | None = None,
    org_node_id: UUID | None = None,
) -> FiltersRead[AccountFilters]:
    """Read the filters of the table; a list holds its values separated by commas.

    A list refused is a fault, given rather than raised: the table names it with the others.
    """
    kept_origins, origins_faults = read_list("origins", origins, UserOrigin)
    filters = replace(
        roles.filters,
        search=search,
        origins=None if kept_origins is None else frozenset(kept_origins),
        states=states,
        attached=None if org_node_id is None else partial(within_node, org_node_id),
    )
    return FiltersRead(filters, (*origins_faults, *roles.faults))


def table_filters(
    accounts: Annotated[FiltersRead[AccountFilters], Depends(account_filters)],
    audit: Annotated[FiltersRead[AuditColumnFilters], Depends(audit_column_filters)],
) -> AccountFilters:
    """Add to the filters of the columns of the accounts those of their columns of audit (#936).

    The faults of both are named together, in one refusal (422).
    """
    refuse_query((*accounts.faults, *audit.faults))
    return replace(accounts.filters, audit=audit.filters)


def account_sort(
    sort_by: UserColumn | None = None, sort_order: SortOrder = SortOrder.asc
) -> AccountSort:
    """Read the sort the table asks for; the roles by their labels, which their module computes."""
    descending = sort_order is SortOrder.desc
    if sort_by == "access_roles":
        return AccountSort(labels_held, descending=descending)
    if sort_by == "org_node":
        return AccountSort("org_node", descending=descending, node_label=label_of)
    column: AccountColumn | None = sort_by
    return AccountSort(column, descending=descending)


def page_of(
    limit: Annotated[int, Query(ge=1, le=GREATEST_LIMIT)] = DEFAULT_LIMIT,
    offset: Offset = 0,
) -> Page:
    """Read the page asked for: fifty accounts from the first one, unless said otherwise."""
    return Page(limit, offset)


# The platform as an author has no account: its absent fields stay absent, not null.
@router.get("/users", operation_id="listUsers", dependencies=READ, response_model=None)
def get_users(
    actor: Acting,
    session: Transaction,
    filters: Annotated[AccountFilters, Depends(table_filters)],
    sort: Annotated[AccountSort, Depends(account_sort)],
    page: Annotated[Page, Depends(page_of)],
) -> dict[str, object]:
    """Give a page of the table of the accounts, filtered and sorted by the server (WF-ADM-0050)."""
    read = list_accounts(session, filters, sort, page)
    meta = PaginationMeta(limit=page.limit, offset=page.offset, total=read.total)
    return {
        "items": [
            user.model_dump(mode="json", exclude_unset=True)
            for user in users(session, actor, read.accounts)
        ],
        "meta": meta.model_dump(),
    }


@router.get(
    "/users/{user_id}",
    operation_id="getUser",
    dependencies=READ,
    response_model_exclude_unset=True,
)
def get_user(user_id: UUID, actor: Acting, session: Transaction) -> User:
    """Give an account, with its roles and its commands (WF-ADM-0050)."""
    return users(session, actor, [read_account(session, user_id)])[0]


def check_new_account(session: Session, identity: Identity) -> None:
    """Refuse an account Waterfall would refuse, before the provider creates it.

    Each field in fault is named (422); then an address another account holds is refused (409).
    The address is read again when the account is written.
    """
    refuse((*identity_faults(identity.email), *attachment_faults(session, identity.org_node_id)))
    holder = address_holder(session, identity.email)
    if holder is not None:
        raise address_taken(holder)


def write_new_account(
    session: Session, created: tuple[Identity, str], actor: Actor, act: Act
) -> User:
    """Write the local account the provider holds under its subject, without a role.

    ``created`` is its identity and that subject. The address is read again by the unique index:
    refused, nothing is written. Giving no role, the creation takes no administration from anyone
    and gives it to no one: it runs outside the guard of the last administrator (WF-ADM-0120), its
    transaction under the lock of the rule all the same (``account_transaction``).
    """
    identity, subject = created
    account = create_local_account(session, identity, subject, act)
    return users(session, actor, [account])[0]


def withdraw(admin: KeycloakAdmin, subject: str) -> None:
    """Remove from the provider the account it created and Waterfall refused after all.

    The refusal is what the caller is told; an account the provider could not remove is logged,
    and refused at its first request as a local account Waterfall did not create.
    """
    try:
        admin.remove_account(subject)
    except UnavailableError, IdentityProviderError:
        logger.exception("account.withdrawal_failed", subject=subject)


@router.post(
    "/users",
    operation_id="createUser",
    dependencies=CREATE,
    status_code=201,
    response_model_exclude_unset=True,
)
def post_user(
    body: UserCreate, account: Caller, actor: Acting, services: ServicesOf
) -> UserCreated:
    """Create a local account in the provider and in Waterfall, and invite its holder.

    A local account is born without a password: its holder sets one by the link the extension
    mails, or that an authorized user obtains (WF-ADM-0050, WF-ADM-0070, WF-ADM-0140). The answer
    says whether the mail left: when it did not, the link is given by hand (#816). It is born
    without a role too, which setUserAccessRoles alone gives, under the permission to change the
    roles (WF-ADM-0090, #1732): roles sent in the body, which the contract does not declare, are
    ignored as any property it does not declare.
    """
    org_node_id = None if body.org_node_id is None else body.org_node_id.root
    identity = Identity(body.last_name, body.first_name, body.email, org_node_id)
    with services.database.transaction() as session:
        check_new_account(session, identity)
    admin = services.keycloak_admin
    subject = admin.create_account(LocalIdentity(body.last_name, body.first_name, body.email))
    if subject is None:
        # An account of the provider holds the address: one Waterfall holds too, created since it
        # was checked, is named.
        with services.database.transaction() as session:
            raise address_taken(address_holder(session, body.email))
    act = Act(account.user_id, utc_now())
    try:
        with account_transaction(services) as session:
            created = write_new_account(session, (identity, subject), actor, act)
    except Exception:
        withdraw(admin, subject)
        raise
    user_id = created.user_id.root
    invited = invite(admin, subject, user_id)
    if invited in {"not_local", "unknown_account"}:
        # Linked to an identity of an external provider, or removed from the realm, as soon as
        # created: no mail left.
        logger.warning("account.invitation_not_sent", user_id=str(user_id), reason=invited)
    return UserCreated.model_validate(
        {**created.model_dump(exclude_unset=True), "invitation_sent": invited == "sent"}
    )


@router.get(
    "/technical-accounts/declared",
    operation_id="listDeclaredTechnicalAccounts",
    dependencies=CREATE,
)
def get_declared_technical_accounts(services: ServicesOf) -> list[DeclaredTechnicalAccount]:
    """List the technical accounts the provider declares and none of Waterfall's is (WF-ADM-0210).

    In the order of the identifiers of their clients. While the provider does not answer, 503:
    never an empty list, which would say it declares none.
    """
    declared = services.keycloak_admin.list_service_accounts()
    with services.database.transaction() as session:
        left = unattached_technical_accounts(session, declared)
    return [
        DeclaredTechnicalAccount.model_validate({"client_id": each.client_id, "name": each.name})
        for each in left
    ]


@router.post(
    "/technical-accounts",
    operation_id="attachTechnicalAccount",
    dependencies=CREATE,
    status_code=201,
    response_model_exclude_unset=True,
)
def post_technical_account(
    body: TechnicalAccountAttach, account: Caller, actor: Acting, services: ServicesOf
) -> User:
    """Attach a technical account the provider declares, active and without a role (WF-ADM-0210).

    What it declares is read again, out of any transaction (#669): what the caller chose from may
    be old. The provider is told nothing, so that a refusal has nothing to undo there.
    """
    declared = services.keycloak_admin.list_service_accounts()
    act = Act(account.user_id, utc_now())
    with account_transaction(services) as session:
        attached = attach_technical_account(
            session, body.client_id.root, body.label.root, declared, act
        )
        return users(session, actor, [attached])[0]


def invite(admin: KeycloakAdmin, subject: str, user_id: UUID) -> Invitation:
    """Have the extension mail the holder of a local account the link of its password.

    The account exists whether the mail leaves or not: one that does not is said in the log with
    its reason, and the link of the account may be obtained by hand (WF-ADM-0140, WF-CMP-0030).
    An account the provider holds as no local one has no link (#2226): ``not_local``, which the
    caller refuses or says, the log saying nothing of it here; nor one it does not hold at all:
    ``unknown_account`` (US-4380), likewise.
    """
    try:
        reason = admin.send_invitation(subject)
    except IdentityProviderError:
        logger.exception(
            "account.invitation_not_sent", user_id=str(user_id), reason="provider_error"
        )
        return "not_sent"
    match reason:
        case None:
            return "sent"
        case "not_local" | "unknown_account":
            return reason
        case _:
            logger.warning("account.invitation_not_sent", user_id=str(user_id), reason=reason)
            return "not_sent"


def identity_change(body: UserUpdate) -> IdentityChange:
    """Read the change of an account; a name, an address or a label sent null is refused."""
    sent = body.model_fields_set
    refuse(
        tuple(
            FieldError(f"/{name}", VALIDATION_FAILED)
            for name in ("last_name", "first_name", "email", "label")
            if name in sent and getattr(body, name) is None
        )
    )
    org_node_id = None if body.org_node_id is None else body.org_node_id.root
    detaches = "org_node_id" in sent and org_node_id is None
    label = None if body.label is None else body.label.root
    return IdentityChange(body.last_name, body.first_name, body.email, org_node_id, detaches, label)


@router.patch(
    "/users/{user_id}",
    operation_id="updateUser",
    dependencies=WRITE,
    response_model_exclude_unset=True,
)
def patch_user(
    user_id: UUID, body: UserUpdate, account: Caller, actor: Acting, services: ServicesOf
) -> User:
    """Change the names and the address of a local account, the attachment of a person's.

    A technical account changes its label alone, which the provider does not hold (WF-ADM-0210).

    For a local account Waterfall is the authority (WF-ADM-0050): its new identity is carried to
    the provider, which signs it in and mails it by its address (#810), out of any transaction
    (#669) — checked first, carried, then written. Its address is not changed by a caller it
    outranks (``guard_address``), judged at the check and again at the write; a write refused
    after all gives the provider back the identity Waterfall holds then, read again in a short
    transaction. It gives back the one read before the change if the account cannot be read again,
    which is logged (``account.identity_not_reread``), or if it is no longer the local account the
    provider knows by that subject (#707).
    """
    sent = identity_change(body)
    lock_version = body.lock_version.root
    with account_transaction(services) as session:
        guard_address(session, actor, user_id, sent)
        held, changed = check_account_change(session, user_id, sent, lock_version)
    carried = held.origin == "local" and bool(changed)
    if carried:
        carry_identity(services.keycloak_admin, held, changed)
    act = Act(account.user_id, utc_now())
    try:
        with account_transaction(services) as session:
            guard_address(session, actor_of(session, actor.user_id), user_id, sent)
            done = change_account(session, user_id, sent, lock_version, act)
            return users(session, actor, [done])[0]
    except Exception:
        if carried:
            restore_identity(services, held)
        raise


def guard_address(session: Session, actor: Actor, user_id: UUID, sent: IdentityChange) -> None:
    """Refuse the change of the address of a local account that holds a permission the actor lacks.

    The new address would receive the provider's link of a forgotten password, and the account
    with it (US-3560, #3342): 403 ``PERMISSION_MISSING``, the first of them named, before the
    state of the account is judged and before the provider is told. The names, which do not give
    the account, are not guarded; the actor's own account is not either. Run under the lock of the
    rule, which every write of the roles an account holds takes (``account_transaction``).
    """
    if changes_local_address(session, user_id, sent):
        require_not_outranked(session, actor, user_id)


def local_identity(held: Account, changed: Mapping[str, str]) -> LocalIdentity:
    """Give the identity of a local account, with what a change sends.

    Its names and its address are held: an anonymised account changes none (409).
    """
    identity = {"last_name": held.last_name, "first_name": held.first_name, "email": held.email}
    return LocalIdentity(**{name: value or "" for name, value in {**identity, **changed}.items()})


def carry_identity(admin: KeycloakAdmin, held: Account, changed: Mapping[str, str]) -> None:
    """Give the provider the new identity of a local account; refused if it holds the address."""
    if not admin.change_identity(held.subject, local_identity(held, changed)):
        raise address_taken(None)


def restore_identity(services: Services, held: Account) -> None:
    """Give the provider back the identity of a local account whose change Waterfall refused.

    The one Waterfall holds at the refusal, read again in a short transaction: the one read before
    the change (``held``) may be stale — another administrator, a request sent twice (#810). That
    one all the same if the account cannot be read again, which is logged, or if it is no longer
    the local account the provider knows by ``held.subject`` — attached meanwhile to a person of
    the directory (#707). The refusal is what the caller is told; a provider that cannot be given
    the identity back, or that holds its address for another account, is logged.
    """
    user_id = str(held.user_id)
    try:
        with services.database.transaction() as session:
            read = read_account(session, held.user_id)
    except SQLAlchemyError:
        logger.exception("account.identity_not_reread", user_id=user_id)
        read = held
    if read.origin != "local" or read.subject != held.subject:
        read = held
    try:
        restored = services.keycloak_admin.change_identity(held.subject, local_identity(read, {}))
    except UnavailableError, IdentityProviderError, UnprocessableError:
        logger.exception("account.identity_not_restored", user_id=user_id)
        return
    if not restored:
        logger.warning("account.identity_not_restored", user_id=user_id, reason="address_taken")


def close_sessions(admin: KeycloakAdmin, account: Account) -> None:
    """Have the provider close every session of an account a write leaves without access.

    On every device (WF-SEC-0020), once the write is committed: Keycloak notifies the front, which
    forgets them. A failure of Keycloak is said in the log and refuses nothing — the account is
    deactivated or holds no permission all the same, which the API reads at each request.
    """
    try:
        admin.close_sessions(account.subject)
    except UnavailableError, IdentityProviderError:
        logger.exception("account.sessions_not_closed", user_id=str(account.user_id))
        return
    logger.info("account.sessions_closed", user_id=str(account.user_id))


@router.put(
    "/users/{user_id}/activation",
    operation_id="setUserActivation",
    dependencies=WRITE,
    response_model_exclude_unset=True,
)
def put_user_activation(
    user_id: UUID, body: UserActivationWrite, account: Caller, actor: Acting, services: ServicesOf
) -> User:
    """Deactivate or reactivate an account, which keeps its roles (WF-ADM-0060).

    The deactivation of the last administrator is refused, as its command says in advance
    (WF-ADM-0120). A deactivation closes the sessions of the account, even of one deactivated
    already: asking again closes those a failure of the provider left open. It notes the moment
    first, with the deactivation: from then on the API refuses every token of a sign-in before
    it, refreshed or not, and a failure of the provider does not outlive a reactivation (#835).
    A local account anonymised is no longer in the provider: its deactivation asked again closes
    nothing. One of the directory or of an external provider anonymised is still the provider's,
    and has its sessions closed again, as any other.
    """
    act = Act(account.user_id, utc_now())
    with bounded_transaction(services) as session:
        with guard_deactivation(session):
            changed = set_account_activation(
                session,
                user_id,
                is_active=body.is_active,
                lock_version=body.lock_version.root,
                act=act,
            )
        is_closing = not body.is_active and not (
            changed.anonymized_at is not None and changed.origin == LOCAL
        )
        if is_closing:
            note_sessions_closed(session, user_id, utc_now())
        described = users(session, actor, [changed])[0]
    if is_closing:
        close_sessions(services.keycloak_admin, changed)
    return described


@router.post(
    "/users/{user_id}/anonymization",
    operation_id="anonymizeUser",
    dependencies=WRITE,
    response_model_exclude_unset=True,
)
def post_user_anonymization(
    user_id: UUID,
    body: UserAnonymizationWrite,
    account: Caller,
    actor: Acting,
    services: ServicesOf,
) -> User:
    """Anonymise a deactivated account at the request of its holder, for good (WF-ADM-0060).

    Its names, its address and its avatar are removed, and the journal of audit forgets its name
    (WF-SEC-0030); an active account, or one anonymised already, is refused. A local account is
    checked in a short transaction, then removed from the provider out of any (#669), then
    anonymised: while the provider does not answer, 503, nothing is written, and the
    anonymisation is asked again. An account the write refuses after all — changed meanwhile —
    is out of the provider all the same; if a reactivation slipped in between the check and the
    write, it is a local account active out of the provider, which no one can sign in to, until
    it is deactivated and anonymised again: the provider removes an account it no longer holds.
    Whether that gap is closed is #868's to decide. The account of the directory or of an
    external provider is the provider's, which Waterfall does not touch.
    """
    with account_transaction(services) as session:
        checked = check_account_anonymization(session, user_id, body.lock_version.root)
    if checked.origin == LOCAL:
        services.keycloak_admin.remove_account(checked.subject)
        logger.info("account.removed_from_provider", user_id=str(user_id))
    act = Act(account.user_id, utc_now())
    with account_transaction(services) as session:
        anonymized = anonymize_account(session, user_id, body.lock_version.root, act)
        return users(session, actor, [anonymized])[0]


@router.put(
    "/users/{user_id}/access-roles",
    operation_id="setUserAccessRoles",
    dependencies=ATTRIBUTE,
    response_model_exclude_unset=True,
)
def put_user_access_roles(
    user_id: UUID, body: UserRolesWrite, account: Caller, actor: Acting, services: ServicesOf
) -> User:
    """Set the roles of an account, which hold at its next request (WF-ADM-0050, WF-ADM-0090).

    Asks for the permission to change the roles besides that to change the accounts: giving a role
    is managing the roles (FBS-1.2, WF-ADM-0090), and who changes the accounts alone does not give
    himself the administration (#834).
    Roles that take the administration from the last administrator are refused (WF-ADM-0120). An
    account withdrawn all its roles has its sessions closed (WF-SEC-0020), the moment noted first,
    with the attribution, as a deactivation does: a failure of the provider does not outlive a
    role given back, and the token of a sign-in before it stays refused (#855).
    """
    act = Act(account.user_id, utc_now())
    role_ids = [role_id.root for role_id in body.access_role_ids]
    with bounded_transaction(services) as session:
        attribution = set_access_roles(session, user_id, role_ids, body.lock_version.root, act)
        if attribution.withdraws_all:
            note_sessions_closed(session, user_id, utc_now())
        changed = read_account(session, user_id)
        described = users(session, actor, [changed])[0]
    if attribution.withdraws_all:
        close_sessions(services.keycloak_admin, changed)
    return described


def outranking_judge(session: Session, actor: Actor, user_id: UUID) -> Callable[[], None]:
    """Give the judge that refuses the link of an account that outranks the actor (US-3560).

    Run by the accounts once the account is locked, before its state is judged.
    """
    return partial(require_not_outranked, session, actor, user_id)


def reread_judge(session: Session, actor: Actor, user_id: UUID) -> Callable[[], None]:
    """Give the judge of the inscription of a link, the actor's permissions read again (US-3560).

    Under the lock of the rule and of the account: a role given to the account, or withdrawn from
    the actor, while the provider made the link, refuses it all the same.
    """
    return lambda: require_not_outranked(session, actor_of(session, actor.user_id), user_id)


@router.post(
    "/users/{user_id}/password-link",
    operation_id="createPasswordSetupLink",
    dependencies=WRITE,
    status_code=201,
)
def post_password_link(
    user_id: UUID, account: Caller, actor: Acting, services: ServicesOf
) -> PasswordSetupLink:
    """Give the link that sets the password of a local account, to hand it over (WF-ADM-0140).

    Made by the extension of Keycloak, valid one hour and once, the link made before it ceasing to
    be valid; an account that is not local, or deactivated, has none (409). The request is
    inscribed in the journal of audit once the link is made, without its token (WF-SEC-0030): a
    link the journal does not keep is never given. The account is read, the link made outside of
    any transaction (#669), then the account read again under a lock: one deactivated meanwhile is
    refused, and its link not given. An account that holds a permission the caller lacks has none
    for him (403, US-3560), judged before its state, and again under the lock of the inscription
    (``reread_judge``): one given a role while the provider made the link is refused too. One the
    provider does not hold is refused last, by the condition it lacks (409, US-4380): nothing is
    inscribed, and the log notes a refusal, not a failure.
    """
    with account_transaction(services) as session:
        holder = password_link_holder(session, user_id, outranking_judge(session, actor, user_id))
    link = services.keycloak_admin.make_password_link(holder.subject)
    if link is NoPasswordLink.NOT_LOCAL:
        raise password_link_not_local()
    if link is NoPasswordLink.UNKNOWN_ACCOUNT:
        raise password_link_unknown_to_identity_provider()
    act = Act(account.user_id, utc_now())
    given = PasswordSetupLink.model_validate({"url": link.url, "expires_at": link.expires_at})
    with account_transaction(services) as session:
        inscribe_password_link(session, user_id, act, reread_judge(session, actor, user_id))
    logger.info("account.password_link_made", user_id=str(user_id))
    return given


@router.post(
    "/users/{user_id}/invitation",
    operation_id="resendInvitation",
    dependencies=WRITE,
    status_code=204,
)
def post_invitation(
    user_id: UUID, account: Caller, actor: Acting, services: ServicesOf
) -> Response:
    """Have the provider send again the mail that carries the link of a local account (WF-ADM-0140).

    Judged as the link is: an account that is not local, anonymised or deactivated has none (409),
    and no mail leaves — nor for one the provider holds as no local one since, linked to an
    identity of an external provider: refused as its link is (409, #2226), nothing inscribed. A
    mail the provider does not send is never presented as sent: 503
    (WF-EXP-0040), the link remaining to be handed over by another channel. The sending is
    inscribed as the request of a link is, once the mail has left, the account read again under a
    lock (#669). An account anonymised or deactivated between the sending and that inscription is
    answered 409 though the mail has left: the defect of the request of a link, which the design
    accepts. An account that holds a permission the caller lacks is refused as its link is (403,
    US-3560), before any mail leaves; one given a role between the sending and the inscription is
    answered 403 though the mail has left, by the same defect. One the provider does not hold is
    refused as its link is (409, US-4380), no mail leaving and nothing inscribed.
    """
    with account_transaction(services) as session:
        holder = password_link_holder(session, user_id, outranking_judge(session, actor, user_id))
    invited = invite(services.keycloak_admin, holder.subject, user_id)
    if invited == "not_local":
        raise password_link_not_local()
    if invited == "unknown_account":
        raise password_link_unknown_to_identity_provider()
    if invited == "not_sent":
        raise unavailable()
    act = Act(account.user_id, utc_now())
    with account_transaction(services) as session:
        inscribe_password_link(session, user_id, act, reread_judge(session, actor, user_id))
    logger.info("account.invitation_sent", user_id=str(user_id))
    return Response(status_code=204)
