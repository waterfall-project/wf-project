# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The identity of an account — its name, first name and address, or its label —, as it is written.

A local account is Waterfall's: it is created in the identity provider, then here, and a change of
its identity is carried to the provider before it is written here (#810). That of an account of the
directory or of an external provider is the provider's: a value that differs from the one held is
refused, the field sent unchanged is not (WF-ADM-0050, WF-ADM-0070). A technical account has a
label in their place, which alone is changed (WF-ADM-0210). An address is received as
written, case included, and compared without regard to it: one ``@``, a local part and a domain
not empty, no space, 254 characters at most, the special-use domains and those without a dot
admitted (contract, README; #665). The node of the organisation an account is attached to is the
tree's to say: it must exist, and be active unless the account is attached to it already
(``attachment_faults``); it gives no right (WF-ADM-0030).

Every creation and change is inscribed in the journal of audit, which names the account by its
label and keeps neither its names nor its address in its data: the anonymisation of the account
rewrites the label alone (WF-SEC-0030, WF-ADM-0060). A change of the attachment — given, changed
or withdrawn — is inscribed as a field, ``org_node_id``, after the identity, its value not kept;
the node already held, sent again, writes and inscribes nothing (#1740).
"""

from contextlib import nullcontext
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from sqlalchemy import select

from waterfall.core.resource_settings.interface import node_is_active
from waterfall.core.users.accounts import (
    NewAccount,
    Stamp,
    add_account,
    change_columns,
    lock_account_at,
    unique_address,
    unique_label,
)
from waterfall.core.users.commands import anonymized
from waterfall.core.users.naming import display_name
from waterfall.core.users.tables import LABEL_MAX_LENGTH, TECHNICAL, UserAccount
from waterfall.platform.audit import (
    Act,
    AuditActor,
    AuditObject,
    AuditValue,
    Inscription,
    record,
)
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Collection
    from contextlib import AbstractContextManager
    from uuid import UUID

    from sqlalchemy.orm import Session

VALUE_REQUIRED = "VALUE_REQUIRED"
VALUE_TOO_LONG = "VALUE_TOO_LONG"
FIELD_READ_ONLY = "FIELD_READ_ONLY"
UNKNOWN_ORG_NODE = "UNKNOWN_ORG_NODE"
INACTIVE_REFERENCE_OBJECT = "INACTIVE_REFERENCE_OBJECT"
ADDRESS_MAX_LENGTH = 254
LOCAL = "local"
LABEL = "label"


def is_address(text: str) -> bool:
    """Tell whether a text is an address the service receives (contract, README; #665)."""
    local, _, domain = text.partition("@")
    return (
        bool(local)
        and bool(domain)
        and "@" not in domain
        and len(text) <= ADDRESS_MAX_LENGTH
        and not any(character.isspace() for character in text)
    )


@dataclass(frozen=True, slots=True)
class Identity:
    """What a local account is created with: its names, its address, and its attachment."""

    last_name: str
    first_name: str
    email: str
    org_node_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class IdentityChange:
    """What a change of an account sends: a field left ``None`` is not sent, and keeps its value.

    ``label`` is that of a technical account, which has no other field here (WF-ADM-0210).
    ``org_node_id`` is the attachment sent; ``None`` sent empty (``detaches``) withdraws it, and
    not sent keeps it: the two differ, though both are ``None`` here.
    """

    last_name: str | None = None
    first_name: str | None = None
    email: str | None = None
    org_node_id: UUID | None = None
    detaches: bool = False
    label: str | None = None


type IdentityField = Literal["last_name", "first_name", "email"]
IDENTITY_FIELDS: tuple[IdentityField, ...] = ("last_name", "first_name", "email")


def identity_faults(email: str | None) -> tuple[FieldError, ...]:
    """Point at an address the service does not receive."""
    if email == "":
        return (FieldError("/email", VALUE_REQUIRED),)
    if email is not None and not is_address(email):
        return (FieldError("/email", VALIDATION_FAILED),)
    return ()


def label_faults(label: str | None) -> tuple[FieldError, ...]:
    """Point at a label that names nothing, or longer than the column holds (WF-ADM-0210)."""
    if label is None:
        return ()
    if not label.strip():
        return (FieldError("/label", VALUE_REQUIRED),)
    if len(label) > LABEL_MAX_LENGTH:
        return (FieldError("/label", VALUE_TOO_LONG, {"max_length": LABEL_MAX_LENGTH}),)
    return ()


def attachment_faults(
    session: Session, org_node_id: UUID | None, held: UUID | None = None
) -> tuple[FieldError, ...]:
    """Point at a node an account may not be attached to: unknown, or deactivated.

    A deactivated node refuses a new attachment only: the account that holds it (``held``) keeps
    it when a change sends it again (WF-REF-0150). The node is read under a share lock, so that its
    deactivation waits for the write that attaches an account to it.
    """
    if org_node_id is None:
        return ()
    active = node_is_active(session, org_node_id)
    if active is None:
        return (FieldError("/org_node_id", UNKNOWN_ORG_NODE),)
    if not active and org_node_id != held:
        return (FieldError("/org_node_id", INACTIVE_REFERENCE_OBJECT),)
    return ()


def refuse(faults: tuple[FieldError, ...]) -> None:
    """Refuse an entity if one of its fields is in fault, naming each one (422)."""
    if faults:
        raise UnprocessableError(VALIDATION_FAILED, fields=faults)


def inscribed_actor(session: Session, author: UUID | None) -> AuditActor | None:
    """Name the author of an action as the journal inscribes it; ``None`` for the platform.

    Read in the transaction that inscribes the action, under a share lock on the row of the
    account (#867): an anonymisation, which locks it for update, either waits for the inscription
    to be committed, then forgets the name in it, or is waited for, and the name read is the null
    of an anonymised account. A request in flight never inscribes the name of an account the
    anonymisation has forgotten (WF-SEC-0030). Taken after every other lock the transaction may
    wait for, just before the inscription: a write on the account of its own author already holds
    its row. A transaction that inscribes twice takes the locks of its second write before its
    first inscription — the creation of an account with roles takes the lock of the last
    administrator before it is written; writing its roles, it then takes only that lock, held
    already, and the key share of their foreign keys on the roles, rows the guard protects. The
    lock of the forgetting alone comes after: an anonymisation takes it once it holds the account
    it anonymises, and names its author before.
    """
    if author is None:
        return None
    named = session.execute(
        select(UserAccount.first_name, UserAccount.last_name, UserAccount.label)
        .where(UserAccount.id == author)
        .with_for_update(read=True)
    ).one()
    return AuditActor(author, display_name(*named))


def inscribed_names(session: Session, user_ids: Collection[UUID]) -> dict[UUID, str | None]:
    """Name accounts as the journal inscribes them as its objects, under a share lock on each.

    The contributors of a project its project managers change (#3988): read as the author is
    (``inscribed_actor``), in the transaction that inscribes them and after every other lock it
    may wait for, the rows locked in the order of their identifiers. An anonymisation waits for
    the inscription, then forgets the name in it, or is waited for, and the name read is null.
    """
    if not user_ids:
        return {}
    rows = session.execute(
        select(UserAccount.id, UserAccount.first_name, UserAccount.last_name, UserAccount.label)
        .where(UserAccount.id.in_(set(user_ids)))
        .order_by(UserAccount.id)
        .with_for_update(read=True)
    )
    return {user_id: display_name(first, last, label) for user_id, first, last, label in rows}


def inscribe(
    session: Session,
    action: Literal[
        "user_create",
        "user_update",
        "user_deactivate",
        "user_reactivate",
        "password_link_create",
    ],
    account: UserAccount,
    act: Act,
    params: dict[str, AuditValue],
) -> None:
    """Inscribe an action on an account, named by its identifier and its label at that moment."""
    label = display_name(account.first_name, account.last_name, account.label)
    audited = AuditObject("user", account.id, label)
    actor = inscribed_actor(session, act.author)
    record(session, Inscription(action, actor, audited, act.at, params=params))


def create_local(
    session: Session,
    identity: Identity,
    subject: str,
    act: Act,
    account_id: UUID | None = None,
) -> UserAccount:
    """Create the local account the identity provider holds under ``subject``, and inscribe it.

    Refused if a field is in fault (422), or if another account holds the address (409).
    ``account_id`` is the identifier the witness imposes, for an account without a provider.
    """
    refuse((*identity_faults(identity.email), *attachment_faults(session, identity.org_node_id)))
    new = NewAccount(
        identity.last_name,
        identity.first_name,
        identity.email,
        subject,
        LOCAL,
        org_node_id=identity.org_node_id,
        account_id=account_id,
    )
    with unique_address(session, identity.email):
        account = add_account(session, new, Stamp(act.author, act.at))
    inscribe(session, "user_create", account, act, {"origin": LOCAL})
    return account


def changed_identity(account: UserAccount, sent: IdentityChange) -> dict[str, str]:
    """Give the names, the address and the label a change sends that differ from the account's.

    The one comparison of the change and of the guard of the address (``changes_local_address``):
    a value is compared as sent, so an address that differs by its case is another.
    """
    return {
        name: value
        for name in (*IDENTITY_FIELDS, LABEL)
        if (value := getattr(sent, name)) is not None and value != getattr(account, name)
    }


def planned_change(
    session: Session, user_id: UUID, sent: IdentityChange, lock_version: int
) -> tuple[UserAccount, dict[str, str]]:
    """Lock an account and give what a change would write of its identity, or refuse it.

    The account is locked, then read under the lock: refused if unknown (404), if its version is
    not the one read (412), if the account is anonymised and a name or the address is sent — the
    anonymisation is irreversible (409, WF-ADM-0060) —, or if a field is in fault — the identity of
    an account the provider holds changed included, the node unknown or deactivated (422). A
    technical account has a label and nothing else to change, no other account has one: what an
    account does not have is refused as read-only (WF-ADM-0210).
    """
    account = lock_account_at(session, user_id, lock_version)
    changed = changed_identity(account, sent)
    if changed and account.anonymized_at is not None:
        raise anonymized()
    # An address sent unchanged is the one held, whatever form the provider gave it.
    # The address of an account the provider holds is refused as read-only, not as malformed.
    email = changed.get("email") if account.origin == LOCAL else None
    is_technical = account.origin == TECHNICAL
    # Read only once the account may have a node: one that may not is told so, whatever the node.
    faults = [
        *identity_faults(email),
        *(
            technical_faults(sent)
            if is_technical
            else attachment_faults(session, sent.org_node_id, account.org_node_id)
        ),
    ]
    read_only = {LOCAL: {LABEL}, TECHNICAL: {*IDENTITY_FIELDS}}.get(
        account.origin, {*IDENTITY_FIELDS, LABEL}
    )
    faults.extend(FieldError(f"/{name}", FIELD_READ_ONLY) for name in changed if name in read_only)
    refuse(tuple(faults))
    return account, changed


def technical_faults(sent: IdentityChange) -> tuple[FieldError, ...]:
    """Point at what a change gives a technical account it may not have: a node, a label blank."""
    node = () if sent.org_node_id is None else (FieldError("/org_node_id", FIELD_READ_ONLY),)
    return (*node, *label_faults(sent.label))


def attachment_changes(account: UserAccount, sent: IdentityChange) -> bool:
    """Tell whether a change gives, changes or withdraws the attachment (the node held, no)."""
    if sent.org_node_id is not None:
        return sent.org_node_id != account.org_node_id
    return sent.detaches and account.org_node_id is not None


def change(
    session: Session, user_id: UUID, sent: IdentityChange, lock_version: int, act: Act
) -> UserAccount:
    """Change the identity and the attachment of an account at the version read, and inscribe it.

    Refused as ``planned_change`` refuses, or if another account holds the new address, or another
    technical one the new label (409). A change that changes nothing writes nothing. The fields
    inscribed are those that changed, in the order of the account: the names, the address or the
    label, the attachment (#1740).
    """
    account, changed = planned_change(session, user_id, sent, lock_version)
    attaches = attachment_changes(account, sent)
    if not changed and not attaches:
        return account
    values: dict[str, object] = dict(changed)
    if attaches:
        values["org_node_id"] = sent.org_node_id
    # Only a new address, or a new label, may be held by another account; never both are changed.
    guard: AbstractContextManager[None] = nullcontext()
    if "email" in changed:
        guard = unique_address(session, changed["email"])
    elif LABEL in changed:
        guard = unique_label(session, changed[LABEL])
    with guard:
        account = change_columns(session, user_id, values, lock_version, Stamp(act.author, act.at))
    inscribe(session, "user_update", account, act, {"fields": list(values)})
    return account
