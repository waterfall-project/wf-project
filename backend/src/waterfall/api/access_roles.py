# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The catalogue of permissions and the roles: the operations of the family ``access`` on them.

Each operation on the roles asks for its permission (WF-ADM-0110): to consult the roles, and to
change them besides for a write on a role the path names. The catalogue asks for none: the
contract refuses its reading to no caller it knows. A write is inscribed in the journal of audit
by its caller.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from waterfall.api.actors import actor_ref
from waterfall.api.authentication import (
    Caller,
    ServicesOf,
    Transaction,
    bounded_transaction,
    caller,
)
from waterfall.api.contract.models import (
    AccessRole,
    AccessRoleUpdate,
    AccessRoleWrite,
    Permission,
    PermissionCode,
    SortOrder,
)
from waterfall.api.evaluation import Requires
from waterfall.api.queries import FiltersRead, Search, audit_column_filters, refuse_query
from waterfall.core.access_roles.interface import (
    Act,
    RoleFilters,
    RoleSort,
    RoleView,
    RoleWrite,
    SortColumn,
    create_role,
    delete_role,
    known_to,
    list_permissions,
    list_roles,
    read_role,
    update_role,
)
from waterfall.platform.audit_columns import AuditColumnFilters
from waterfall.platform.database import utc_now
from waterfall.platform.errors import FieldError

router = APIRouter(tags=["access"])

NUMBER_INVALID = "NUMBER_INVALID"
VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
# The greatest integer PostgreSQL represents (``bigint``).
GREATEST_COUNT = 2**63 - 1

# The codes of the catalogue this contract knows; the catalogue may hold others (#5142).
KNOWN_PERMISSIONS = frozenset(PermissionCode)
# The catalogue needs the caller known and active, but nothing of it.
AUTHENTICATED = [Depends(caller)]
CONSULTATION = "access_roles.read"
CHANGE = "access_roles.write"
# A role the caller may not consult is unknown to it, before the change is asked of it.
READ = [Depends(Requires(CONSULTATION))]
CREATE = [Depends(Requires(CHANGE))]
WRITE = [Depends(Requires(CONSULTATION, CHANGE))]


def access_role(view: RoleView) -> AccessRole:
    """Describe a role as the contract does, without the codes it does not know (#6735)."""
    view = known_to(view, KNOWN_PERMISSIONS)
    return AccessRole.model_validate(
        {
            "access_role_id": view.access_role_id,
            "label": view.label,
            "permissions": list(view.permissions),
            "is_predefined": view.is_predefined,
            "holder_count": view.holder_count,
            "audit": {
                "created_at": view.created_at,
                "created_by": actor_ref(view.created_by),
                "updated_at": view.updated_at,
                "updated_by": actor_ref(view.updated_by),
            },
            "lock_version": view.lock_version,
        }
    )


@router.get("/permissions", operation_id="listPermissions", dependencies=AUTHENTICATED)
def get_permissions(session: Transaction) -> list[Permission]:
    """Give the catalogue, in its order: it is delivered, and nothing creates a permission.

    A code of the catalogue this contract does not know — one a migration of a later version
    added — is left out, and named in the journal (#5142).
    """
    return [
        Permission.model_validate(
            {"code": entry.code, "kind": entry.kind, "fbs_code": entry.fbs_code}
        )
        for entry in list_permissions(session, KNOWN_PERMISSIONS)
    ]


def role_filters(
    *,
    audit: Annotated[FiltersRead[AuditColumnFilters], Depends(audit_column_filters)],
    search: Search = None,
    is_predefined: bool | None = None,
    holder_count_min: int | None = None,
    holder_count_max: int | None = None,
) -> RoleFilters:
    """Read the filters of the table; a bound that is negative, or inverted, is refused (422).

    Its faults are named with those of the columns of audit, all in one refusal.

    The contract calls a negative bound a malformed number (``NUMBER_INVALID``), and an upper
    bound under the lower one out of its range, the lower one as its minimum. It sets no maximum:
    a bound beyond the integers of PostgreSQL, which no count reaches, is brought back to the
    greatest of them, and keeps what it would have kept.
    """
    faults = [
        FieldError(f"/query/{name}", NUMBER_INVALID)
        for name, bound in (
            ("holder_count_min", holder_count_min),
            ("holder_count_max", holder_count_max),
        )
        if bound is not None and bound < 0
    ]
    if (
        not faults
        and holder_count_min is not None
        and holder_count_max is not None
        and holder_count_max < holder_count_min
    ):
        faults.append(
            FieldError("/query/holder_count_max", VALUE_OUT_OF_RANGE, {"minimum": holder_count_min})
        )
    refuse_query((*faults, *audit.faults))
    return RoleFilters(
        search,
        is_predefined,
        None if holder_count_min is None else min(holder_count_min, GREATEST_COUNT),
        None if holder_count_max is None else min(holder_count_max, GREATEST_COUNT),
        audit.filters,
    )


# The platform as an author has no account: its absent fields stay absent, not null.
@router.get(
    "/access-roles",
    operation_id="listAccessRoles",
    dependencies=READ,
    response_model_exclude_unset=True,
)
def get_access_roles(
    session: Transaction,
    filters: Annotated[RoleFilters, Depends(role_filters)],
    sort_by: SortColumn = "label",
    sort_order: SortOrder = SortOrder.asc,
) -> list[AccessRole]:
    """Give the whole table of the roles not deleted, filtered and sorted by the server."""
    sort = RoleSort(sort_by, descending=sort_order is SortOrder.desc)
    return [access_role(view) for view in list_roles(session, filters, sort)]


@router.get(
    "/access-roles/{access_role_id}",
    operation_id="getAccessRole",
    dependencies=READ,
    response_model_exclude_unset=True,
)
def get_access_role(access_role_id: UUID, session: Transaction) -> AccessRole:
    """Give a role that is not deleted."""
    return access_role(read_role(session, access_role_id))


def _write(body: AccessRoleWrite) -> RoleWrite:
    return RoleWrite(body.label, [code.value for code in body.permissions], known=KNOWN_PERMISSIONS)


@router.post(
    "/access-roles",
    operation_id="createAccessRole",
    dependencies=CREATE,
    status_code=201,
    response_model_exclude_unset=True,
)
def post_access_role(body: AccessRoleWrite, account: Caller, session: Transaction) -> AccessRole:
    """Compose a role of any set of permissions (WF-ADM-0020)."""
    return access_role(create_role(session, _write(body), Act(account.user_id, utc_now())))


@router.patch(
    "/access-roles/{access_role_id}",
    operation_id="updateAccessRole",
    dependencies=WRITE,
    response_model_exclude_unset=True,
)
def patch_access_role(
    access_role_id: UUID, body: AccessRoleUpdate, account: Caller, services: ServicesOf
) -> AccessRole:
    """Rename a role and set its permissions, for all its holders at once (WF-ADM-0090).

    Under the guard of the last administrator, its waits for a lock bounded (#924).
    """
    act = Act(account.user_id, utc_now())
    with bounded_transaction(services) as session:
        changed = update_role(session, access_role_id, _write(body), body.lock_version.root, act)
        return access_role(changed)


@router.delete(
    "/access-roles/{access_role_id}",
    operation_id="deleteAccessRole",
    dependencies=WRITE,
    status_code=204,
)
def remove_access_role(
    access_role_id: UUID,
    lock_version: Annotated[int, Query(ge=0, le=2147483647)],
    account: Caller,
    services: ServicesOf,
) -> Response:
    """Mark a role deleted unless stale (412) or held (WF-ADM-0090).

    Under the guard of the last administrator, its waits for a lock bounded (#924).
    """
    with bounded_transaction(services) as session:
        delete_role(session, access_role_id, lock_version, Act(account.user_id, utc_now()))
    return Response(status_code=204)
