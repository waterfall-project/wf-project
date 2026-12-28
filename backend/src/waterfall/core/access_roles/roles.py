# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The data access of the roles and of the catalogue, private to the module.

A role is never removed: its deletion marks it, and a role so marked is read by nothing here —
neither listed, nor read, nor changed, nor deleted again —, while its row stays for the journal of
audit and the past attributions that cite it (WF-DAT-0080, WF-ADM-0090). Every creation, change
and deletion is inscribed in the journal, in its transaction (WF-SEC-0030). The author of a write
is an account, or ``None`` for the platform (WF-DAT-0070); the moment is an argument. The columns
of audit of the table of the roles are filtered and sorted as its other columns (#936), an author
by its name, which the module of the accounts gives (``author_order``).
"""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Literal, cast

from sqlalchemy import (
    ARRAY,
    BigInteger,
    ColumnElement,
    Select,
    SQLColumnExpression,
    Text,
    delete,
    exists,
    func,
    insert,
    literal,
    select,
    update,
)

from waterfall.core.access_roles.administrators import guard_last_administrator
from waterfall.core.access_roles.tables import (
    AccessRole,
    AccessRolePermission,
    Permission,
    UserAccessRole,
)
from waterfall.core.users.interface import (
    AccountExpression,
    Author,
    author_order,
    inscribed_actor,
    read_authors,
)
from waterfall.platform.audit import Act, AuditObject, AuditValue, Inscription, record
from waterfall.platform.audit_columns import AuditColumnFilters, AuditColumns, audit_criteria
from waterfall.platform.database import contains
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    VALIDATION_FAILED,
    ConflictError,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)
from waterfall.platform.identifiers import new_id
from waterfall.platform.logs import get_logger

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

ACCESS_ROLE_IN_USE = "ACCESS_ROLE_IN_USE"
# The event a reading writes when it leaves out codes its caller does not know.
UNKNOWN_PERMISSIONS = "access.permissions_unknown"

logger = get_logger(__name__)

type SortColumn = Literal[
    "label",
    "is_predefined",
    "holder_count",
    "created_at",
    "created_by",
    "updated_at",
    "updated_by",
]

AUDIT = AuditColumns(
    AccessRole.created_at, AccessRole.created_by, AccessRole.updated_at, AccessRole.updated_by
)


@dataclass(frozen=True, slots=True)
class CataloguePermission:
    """A permission of the catalogue: its code, its kind, the function of second level it covers."""

    code: str
    kind: str
    fbs_code: str | None


@dataclass(frozen=True, slots=True)
class RoleView:
    """A role as it is read: its permissions in the order of the catalogue, its holders counted."""

    access_role_id: UUID
    label: str
    permissions: tuple[str, ...]
    is_predefined: bool
    holder_count: int
    created_at: datetime
    created_by: Author | None
    updated_at: datetime
    updated_by: Author | None
    lock_version: int


@dataclass(frozen=True, slots=True)
class RoleFilters:
    """What the table of the roles keeps: each filter absent keeps everything (WF-IHM-0130)."""

    search: str | None = None
    is_predefined: bool | None = None
    holder_count_min: int | None = None
    holder_count_max: int | None = None
    audit: AuditColumnFilters = field(default_factory=AuditColumnFilters)


@dataclass(frozen=True, slots=True)
class RoleSort:
    """The column of the sort and its direction (WF-IHM-0060).

    Equals keep the order of the table unsorted, by label, then come by identifier, ascending
    whatever the direction: two readings give the same order (contract, README, #741).
    """

    column: SortColumn = "label"
    descending: bool = False


@dataclass(frozen=True, slots=True)
class RoleWrite:
    """What a role is written with: its label and the codes of its permissions."""

    label: str
    permissions: Sequence[str]
    is_predefined: bool = False
    # The codes the writer knows: a change keeps the others a role grants, which it cannot send.
    known: Collection[str] | None = None


def list_permissions(session: Session, known: Collection[str]) -> list[CataloguePermission]:
    """Read the catalogue, in its order, without the codes ``known`` does not hold (#5142).

    ``known`` is the codes of the contract the caller serves. During an update, the instances of
    the version in place serve on the schema the next one has migrated, whose catalogue may hold a
    code they do not know: it is left out, and named in one warning of the journal per reading,
    rather than refused by the contract (500). A code withdrawn from the catalogue is another
    matter: the catalogue no longer holds it (``RetiredPermissionCode``).
    """
    rows = session.execute(
        select(Permission.code, Permission.kind, Permission.fbs_code).order_by(Permission.position)
    )
    read = [CataloguePermission(code, kind, fbs_code) for code, kind, fbs_code in rows]
    unknown = [entry.code for entry in read if entry.code not in known]
    if unknown:
        logger.warning(UNKNOWN_PERMISSIONS, codes=unknown)
    return [entry for entry in read if entry.code in known]


def known_to(view: RoleView, known: Collection[str]) -> RoleView:
    """Give a role without the permissions ``known`` does not hold, naming them in the journal.

    During an update, a role may grant in the database a code the contract of the instance does
    not know yet (#6735): it is left out of the reading, as the catalogue does
    (``list_permissions``), rather than refused by the contract (500).
    """
    unknown = [code for code in view.permissions if code not in known]
    if not unknown:
        return view
    logger.warning(UNKNOWN_PERMISSIONS, codes=unknown, access_role_id=str(view.access_role_id))
    return replace(view, permissions=tuple(code for code in view.permissions if code in known))


def _holder_counts() -> Select[UUID, int]:
    return select(UserAccessRole.access_role_id, func.count().label("holder_count")).group_by(
        UserAccessRole.access_role_id
    )


def _roles() -> tuple[Select[AccessRole, int], ColumnElement[int]]:
    """Select the roles not deleted, each with the number of accounts that hold it."""
    counts = _holder_counts().subquery()
    # A count is a ``bigint``: a bound compared with it is one too, not an ``integer``.
    holder_count = func.coalesce(counts.c.holder_count, 0, type_=BigInteger)
    query = (
        select(AccessRole, holder_count)
        .outerjoin(counts, counts.c.access_role_id == AccessRole.id)
        .where(AccessRole.deleted_at.is_(None))
    )
    return query, holder_count


def list_roles(session: Session, filters: RoleFilters, sort: RoleSort) -> list[RoleView]:
    """Read the roles the filters keep in the order of the sort, equals by label then identifier."""
    query, holder_count = _roles()
    if filters.search is not None:
        query = query.where(contains(AccessRole.label, filters.search))
    if filters.is_predefined is not None:
        query = query.where(AccessRole.is_predefined.is_(filters.is_predefined))
    if filters.holder_count_min is not None:
        query = query.where(holder_count >= filters.holder_count_min)
    if filters.holder_count_max is not None:
        query = query.where(holder_count <= filters.holder_count_max)
    query = query.where(*audit_criteria(AUDIT, filters.audit))
    # The predefined before the composed in the ascending order: true sorts after false.
    keys: dict[SortColumn, tuple[SQLColumnExpression[Any], ...]] = {
        "label": (AccessRole.label,),
        "is_predefined": (~AccessRole.is_predefined,),
        "holder_count": (holder_count,),
        "created_at": (AccessRole.created_at,),
        "created_by": author_order(AccessRole.created_by),
        "updated_at": (AccessRole.updated_at,),
        "updated_by": author_order(AccessRole.updated_by),
    }
    asked = [key.desc() if sort.descending else key for key in keys[sort.column]]
    order = (*asked, AccessRole.label, AccessRole.id)
    return _views(session, session.execute(query.order_by(*order)).all())


def read_role(session: Session, role_id: UUID) -> RoleView:
    """Read a role that is not deleted, or refuse (404)."""
    query, _ = _roles()
    rows = session.execute(query.where(AccessRole.id == role_id)).all()
    if not rows:
        raise NotFoundError(NOT_FOUND)
    return _views(session, rows)[0]


@dataclass(frozen=True, slots=True)
class HeldRole:
    """A role an account holds, as the account names it: its identifier and its label."""

    access_role_id: UUID
    label: str


def roles_held(session: Session, user_id: UUID) -> list[HeldRole]:
    """Read the roles an account holds, deleted ones apart, by label then by identifier."""
    return roles_held_by(session, [user_id])[user_id]


def roles_held_by(session: Session, user_ids: Collection[UUID]) -> dict[UUID, list[HeldRole]]:
    """Read the roles each account holds, deleted ones apart, by label then by identifier."""
    held: dict[UUID, list[HeldRole]] = {user_id: [] for user_id in user_ids}
    rows = session.execute(
        select(UserAccessRole.user_account_id, AccessRole.id, AccessRole.label)
        .join(UserAccessRole, UserAccessRole.access_role_id == AccessRole.id)
        .where(UserAccessRole.user_account_id.in_(held), AccessRole.deleted_at.is_(None))
        .order_by(AccessRole.label, AccessRole.id)
    )
    for user_id, role_id, label in rows:
        held[user_id].append(HeldRole(role_id, label))
    return held


def holding_one_of(role_ids: Collection[UUID]) -> AccountExpression[bool]:
    """Give the criterion that keeps an account holding one at least of these roles, not deleted.

    A role that does not exist, or no longer, keeps no account (``listUsers``).
    """

    def holds(user_id: SQLColumnExpression[UUID]) -> ColumnElement[bool]:
        return exists().where(
            UserAccessRole.user_account_id == user_id,
            UserAccessRole.access_role_id.in_(role_ids),
            AccessRole.id == UserAccessRole.access_role_id,
            AccessRole.deleted_at.is_(None),
        )

    return holds


def holding_none(user_id: SQLColumnExpression[UUID]) -> ColumnElement[bool]:
    """Keep an account that holds no role, a deleted one not counting (``listUsers``, #2976).

    The account the identity provider created at its first sign-in, which has no permission until
    a role is given to it (WF-ADM-0180); as ``roles_held_by`` reads them, its roles are none.
    """
    return ~exists().where(
        UserAccessRole.user_account_id == user_id,
        AccessRole.id == UserAccessRole.access_role_id,
        AccessRole.deleted_at.is_(None),
    )


def labels_held(user_id: SQLColumnExpression[UUID]) -> ColumnElement[Sequence[str] | None]:
    """Give the labels of the roles an account holds, in the order it holds them (``roles_held``).

    Compared in the order of the code points of their collation, item by item: a sort of the
    table of the accounts on their roles (``listUsers``). An account that holds none has no value,
    which PostgreSQL puts after the others in the ascending order, before in the descending.
    """
    labels = (
        select(AccessRole.label)
        .join(UserAccessRole, UserAccessRole.access_role_id == AccessRole.id)
        .where(UserAccessRole.user_account_id == user_id, AccessRole.deleted_at.is_(None))
        .order_by(AccessRole.label, AccessRole.id)
    )
    held = func.array(labels.scalar_subquery(), type_=ARRAY(Text))
    # ``nullif`` gives the type of its first argument, null included: the type says it.
    nulled = func.nullif(held, literal([], ARRAY(Text)), type_=ARRAY(Text))
    return cast("ColumnElement[Sequence[str] | None]", nulled)


def _views(session: Session, rows: Sequence[tuple[AccessRole, int]]) -> list[RoleView]:
    granted: dict[UUID, list[str]] = {role.id: [] for role, _ in rows}
    for role_id, code in session.execute(
        select(AccessRolePermission.access_role_id, Permission.code)
        .join(Permission, Permission.id == AccessRolePermission.permission_id)
        .where(AccessRolePermission.access_role_id.in_(granted))
        .order_by(Permission.position)
    ):
        granted[role_id].append(code)
    # Read at once for every role, not one by one.
    authors = read_authors(
        session,
        {
            user
            for role, _ in rows
            for user in (role.created_by, role.updated_by)
            if user is not None
        },
    )
    return [
        RoleView(
            access_role_id=role.id,
            label=role.label,
            permissions=tuple(granted[role.id]),
            is_predefined=role.is_predefined,
            holder_count=holders,
            created_at=role.created_at,
            created_by=None if role.created_by is None else authors.get(role.created_by),
            updated_at=role.updated_at,
            updated_by=None if role.updated_by is None else authors.get(role.updated_by),
            lock_version=role.lock_version,
        )
        for role, holders in rows
    ]


def _grant(session: Session, role_id: UUID, codes: Sequence[str]) -> None:
    """Make the permissions of the role those of ``codes``, all of the catalogue (422 otherwise)."""
    known: dict[str, UUID] = dict(
        session.execute(
            select(Permission.code, Permission.id).where(Permission.code.in_(codes))
        ).all()
    )
    unknown = tuple(
        FieldError(f"/permissions/{index}", VALIDATION_FAILED)
        for index, code in enumerate(codes)
        if code not in known
    )
    if unknown:
        raise UnprocessableError(VALIDATION_FAILED, fields=unknown)
    session.execute(
        delete(AccessRolePermission).where(AccessRolePermission.access_role_id == role_id)
    )
    if known:
        session.execute(
            insert(AccessRolePermission),
            [{"access_role_id": role_id, "permission_id": known[code]} for code in known],
        )


def _inscribe(
    session: Session,
    action: Literal["access_role_create", "access_role_update", "access_role_delete"],
    role: tuple[UUID, str],
    act: Act,
    params: dict[str, AuditValue],
) -> None:
    """Inscribe an action on a role, named by its identifier and its label at that moment."""
    audited = AuditObject("access_role", *role)
    actor = inscribed_actor(session, act.author)
    record(session, Inscription(action, actor, audited, act.at, params=params))


def create_role(
    session: Session, new: RoleWrite, act: Act, identifier: UUID | None = None
) -> RoleView:
    """Create a role with its permissions, inscribe it, and read it back.

    ``identifier`` is the one the demonstration set imposes; the service draws its own otherwise.
    """
    role_id = new_id() if identifier is None else identifier
    session.execute(
        insert(AccessRole).values(
            id=role_id,
            label=new.label,
            is_predefined=new.is_predefined,
            created_at=act.at,
            created_by=act.author,
            updated_at=act.at,
            updated_by=act.author,
        )
    )
    _grant(session, role_id, new.permissions)
    created = read_role(session, role_id)
    params: dict[str, AuditValue] = {"permissions": list(created.permissions)}
    _inscribe(session, "access_role_create", (role_id, new.label), act, params)
    return created


def _lock_role(session: Session, role_id: UUID) -> AccessRole:
    """Lock a role that is not deleted, then read it under the lock; or refuse (404)."""
    role = session.scalars(
        select(AccessRole)
        .where(AccessRole.id == role_id, AccessRole.deleted_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if role is None:
        raise NotFoundError(NOT_FOUND)
    return role


def update_role(
    session: Session, role_id: UUID, change: RoleWrite, lock_version: int, act: Act
) -> RoleView:
    """Rename a role and set its permissions, if its version is the one read (412 otherwise).

    The change applies at once to every holder, whose permissions are read at each request
    (WF-ADM-0090); one that would leave no administrator is refused (WF-ADM-0120). The codes
    the role grants and ``known`` does not hold, which the caller cannot send, are kept (#6735);
    a change that does not say what its writer knows is refused, as it would erase them.
    """
    known = change.known
    if known is None:
        msg = "a change of a role names the codes its writer knows (RoleWrite.known)"
        raise ValueError(msg)
    with guard_last_administrator(session):
        role = _lock_role(session, role_id)
        before, previous_label = read_role(session, role_id).permissions, role.label
        changed = session.execute(
            update(AccessRole)
            .where(AccessRole.id == role_id, AccessRole.lock_version == lock_version)
            .values(
                label=change.label,
                lock_version=AccessRole.lock_version + 1,
                updated_at=act.at,
                updated_by=act.author,
            )
            .returning(AccessRole.id)
        ).first()
        if changed is None:
            raise PreconditionFailedError(
                STALE_LOCK_VERSION, {"expected_lock_version": role.lock_version}
            )
        kept = [code for code in before if code not in known]
        _grant(session, role_id, [*change.permissions, *kept])
    after = read_role(session, role_id)
    params: dict[str, AuditValue] = {
        "permissions_granted": [code for code in after.permissions if code not in before],
        "permissions_withdrawn": [code for code in before if code not in after.permissions],
    }
    if previous_label != change.label:
        params["previous_label"] = previous_label
    _inscribe(session, "access_role_update", (role_id, change.label), act, params)
    return after


def delete_role(session: Session, role_id: UUID, lock_version: int, act: Act) -> None:
    """Mark a role deleted, if its version is the one read (412), or refuse it while held (409).

    The version is judged before the holders, as for any versioned write: a role another
    contributor has just written is not deleted unseen, and read again it tells it is held.

    A role no account holds takes no permission from anyone: the guard of the last administrator
    has nothing to refuse, but its lock — which the attribution of roles takes too (US-0360) —
    keeps an attribution of the role from passing between the reading of its holders and its
    deletion.
    """
    with guard_last_administrator(session):
        role = _lock_role(session, role_id)
        if role.lock_version != lock_version:
            raise PreconditionFailedError(
                STALE_LOCK_VERSION, {"expected_lock_version": role.lock_version}
            )
        if _holder_count(session, role_id):
            raise ConflictError(ACCESS_ROLE_IN_USE)
        session.execute(
            update(AccessRole)
            .where(AccessRole.id == role_id)
            .values(
                deleted_at=act.at,
                lock_version=AccessRole.lock_version + 1,
                updated_at=act.at,
                updated_by=act.author,
            )
        )
    _inscribe(session, "access_role_delete", (role_id, role.label), act, {})


def _holder_count(session: Session, role_id: UUID) -> int:
    return session.scalars(
        select(func.count()).where(UserAccessRole.access_role_id == role_id)
    ).one()
