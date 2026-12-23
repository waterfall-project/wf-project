# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The effective permissions of an account, and the evaluation of an action against them.

The effective permissions of an account are the union of those of its roles that are not deleted
(WF-ADM-0090), read at each request: a role changed applies to its holders at their next request,
without their signing in again. An action is evaluated when it is asked for, whatever the front
presented (WF-ADM-0110). A permission to consult that is missing makes the object absent for the
caller: the refusal is that of an unknown object, which does not reveal that it exists (404). Any
other permission that is missing is named by the refusal (403). Whether a permission consults is
declared by the catalogue (``CONSULTATION``), not read from its code (#754). An account that holds
a permission the caller lacks outranks him: what would give him that account — its password link,
its invitation, its address — is refused, naming the first of them (``outranking``, US-3560).

An action on a project has a second term, the quality of the caller on it, which the module of the
projects reads (``contributor_kind``): the project exists for the caller who holds one of the
permissions to consult a function of a project and is its contributor, or holds
``all_projects_read`` besides (WF-ADM-0110, WF-PRJ-0060), the one rule of ``Viewer.opens``, which
the list of the projects and the portfolio read too (``can_open``, #4131, US-3520); the function
the action is of asks then for its own. A project that does not exist and one the caller may not
consult are refused alike.
A write asks for the quality of contributor, and an action reserved to the project managers for
theirs: each missing is named by a 403, to a caller who may consult the project.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, cast

from sqlalchemy import ColumnElement, select

from waterfall.core.access_roles.predefined import CONSULTATION
from waterfall.core.access_roles.roles import UNKNOWN_PERMISSIONS, HeldRole
from waterfall.core.access_roles.tables import (
    AccessRole,
    AccessRolePermission,
    Permission,
    UserAccessRole,
)
from waterfall.core.projects.interface import (
    IS_CONTRIBUTOR,
    IS_PROJECT_MANAGER,
    PROJECT_MANAGER,
    ContributorKind,
    Viewer,
    contributor_kind,
    project_exists,
)
from waterfall.platform.errors import NOT_FOUND, ForbiddenError, NotFoundError
from waterfall.platform.logs import get_logger

if TYPE_CHECKING:
    from collections.abc import Callable, Collection
    from uuid import UUID

    from sqlalchemy.orm import Session

logger = get_logger(__name__)

PERMISSION_MISSING = "PERMISSION_MISSING"
NOT_CONTRIBUTOR = "NOT_CONTRIBUTOR"
NOT_PROJECT_MANAGER = "NOT_PROJECT_MANAGER"


@dataclass(frozen=True, slots=True)
class Actor:
    """Who asks for an action: an account and its effective permissions, read once per request."""

    user_id: UUID
    # In the order of the catalogue, each once.
    permissions: tuple[str, ...]


def effective_permissions(session: Session, user_id: UUID) -> tuple[str, ...]:
    """Give the permissions the roles of an account grant, deleted roles apart, in catalogue order.

    An account without any role has none (WF-ADM-0180).
    """
    held = select(UserAccessRole.access_role_id).where(UserAccessRole.user_account_id == user_id)
    return _granted(session, AccessRole.id.in_(held))


@dataclass(frozen=True, slots=True)
class Holding:
    """The roles an account holds and the permissions they grant, read at once."""

    # Deleted ones apart, by label then by identifier, as ``roles_held`` gives them.
    roles: list[HeldRole]
    # In the order of the catalogue, each once.
    permissions: tuple[str, ...]


def holding(session: Session, user_id: UUID) -> Holding:
    """Read the roles an account holds and the permissions they grant, in one query.

    One reading: a role deleted, or a permission withdrawn, by a write committed meanwhile never
    leaves a role named without its permissions, nor permissions without their role (#756).
    """
    rows = session.execute(
        select(AccessRole.id, AccessRole.label, Permission.code, Permission.position)
        .select_from(UserAccessRole)
        .join(AccessRole, AccessRole.id == UserAccessRole.access_role_id)
        .outerjoin(AccessRolePermission, AccessRolePermission.access_role_id == AccessRole.id)
        .outerjoin(Permission, Permission.id == AccessRolePermission.permission_id)
        .where(UserAccessRole.user_account_id == user_id, AccessRole.deleted_at.is_(None))
        .order_by(AccessRole.label, AccessRole.id)
    )
    roles: dict[UUID, HeldRole] = {}
    positions: dict[str, int] = {}
    for role_id, label, code, position in rows:
        roles.setdefault(role_id, HeldRole(role_id, label))
        # Joined on its left: a role that grants nothing is held all the same, without permission.
        granted = cast("str | None", code)
        if granted is not None:
            positions[granted] = position
    return Holding(list(roles.values()), tuple(sorted(positions, key=positions.__getitem__)))


def known_held(held: Holding, known: Collection[str], user_id: UUID) -> Holding:
    """Give the holding without the permissions ``known`` does not hold, naming them in the journal.

    During an update, a role may grant a code the contract of the instance does not know yet
    (#6786): it is left out of what is served, as ``known_to`` does for a role, and grants nothing
    (the evaluation compares codes, it never reads them against the contract).
    """
    unknown = [code for code in held.permissions if code not in known]
    if not unknown:
        return held
    logger.warning(UNKNOWN_PERMISSIONS, codes=unknown, user_id=str(user_id))
    return replace(held, permissions=tuple(code for code in held.permissions if code in known))


def _granted(session: Session, roles: ColumnElement[bool]) -> tuple[str, ...]:
    return tuple(
        session.scalars(
            select(Permission.code)
            .join(AccessRolePermission, AccessRolePermission.permission_id == Permission.id)
            .join(AccessRole, AccessRole.id == AccessRolePermission.access_role_id)
            .where(roles, AccessRole.deleted_at.is_(None))
            .group_by(Permission.code, Permission.position)
            .order_by(Permission.position)
        )
    )


def actor_of(session: Session, user_id: UUID) -> Actor:
    """Read the actor an account is: the account and its effective permissions at this moment."""
    return Actor(user_id, effective_permissions(session, user_id))


def require(actor: Actor, permission: str) -> None:
    """Let the action pass if the actor holds ``permission``, or refuse it.

    A permission to consult that is missing is refused as an unknown object (404 ``NOT_FOUND``);
    any other, by 403 ``PERMISSION_MISSING``, ``params.missing_permission`` naming it.
    """
    if permission in actor.permissions:
        return
    if CONSULTATION[permission]:
        raise NotFoundError(NOT_FOUND)
    raise ForbiddenError(PERMISSION_MISSING, {"missing_permission": permission})


@dataclass(frozen=True, slots=True)
class Standing:
    """What an account is on a project: whether the project exists, and the account's kind there."""

    exists: bool
    # ``None`` for an account that is no contributor of the project.
    kind: ContributorKind | None


def outranked(session: Session, actor: Actor, user_ids: Collection[UUID]) -> dict[UUID, str]:
    """Give the accounts that hold a permission the actor lacks, each with the first of them.

    The first in the order of the catalogue, by the roles the account holds that are not deleted;
    an account that holds none the actor lacks is absent, as the actor's own account always is:
    who acts on himself takes nothing he does not hold (US-3560, #3342). One query, whatever the
    number of accounts: the table reads those of its page at once.
    """
    others = [user_id for user_id in user_ids if user_id != actor.user_id]
    if not others:
        return {}
    rows = session.execute(
        select(UserAccessRole.user_account_id, Permission.code)
        .join(AccessRole, AccessRole.id == UserAccessRole.access_role_id)
        .join(AccessRolePermission, AccessRolePermission.access_role_id == AccessRole.id)
        .join(Permission, Permission.id == AccessRolePermission.permission_id)
        .where(
            UserAccessRole.user_account_id.in_(others),
            AccessRole.deleted_at.is_(None),
            Permission.code.not_in(actor.permissions),
        )
        .order_by(Permission.position)
    )
    first: dict[UUID, str] = {}
    for user_id, code in rows:
        first.setdefault(user_id, code)
    return first


def outranking(session: Session, actor: Actor, user_id: UUID) -> str | None:
    """Give the first permission, in the order of the catalogue, an account holds and the actor not.

    ``None`` when it holds none the actor lacks, or is the actor's own account (``outranked``).
    """
    return outranked(session, actor, [user_id]).get(user_id)


def require_not_outranked(session: Session, actor: Actor, user_id: UUID) -> None:
    """Refuse what would give the actor an account that holds a permission he lacks.

    Its password link, its invitation, its address (US-3560, #3342): whoever obtains them takes
    the account, and its permissions with it (WF-ADM-0090). 403 ``PERMISSION_MISSING``,
    ``params.missing_permission`` naming the first of them (``outranking``).
    """
    missing = outranking(session, actor, user_id)
    if missing is not None:
        raise ForbiddenError(PERMISSION_MISSING, {"missing_permission": missing})


def standing_on(session: Session, project_id: UUID, user_id: UUID) -> Standing:
    """Read what an account is on a project, by the interface of the projects.

    A contributor's project exists (a foreign key): its existence is read only for the others.
    """
    kind = contributor_kind(session, project_id, user_id)
    return Standing(kind is not None or project_exists(session, project_id), kind)


def judge_project(
    actor: Actor, standing: Standing, permissions: tuple[str, ...], *, manager: bool = False
) -> None:
    """Let an action on a project pass, or refuse it, as the actor stands on the project.

    The project absent, or not open to the actor (``Viewer.opens``) — none of the permissions to
    consult a function of a project, or neither its contributor nor holding ``all_projects_read``
    —, is refused as an unknown object (404 ``NOT_FOUND``), whatever is asked for: the refusal does
    not tell one from the other (WF-ADM-0110). Then each permission in its
    order, as ``require`` judges it, a write asking besides for the quality of contributor (403
    ``NOT_CONTRIBUTOR``); and last, for an action reserved to the project managers (``manager``),
    that quality (403 ``NOT_PROJECT_MANAGER``), a caller who is no contributor being told he is
    not first. Each quality missing is named by ``params.missing_condition``.
    """
    opener = Viewer(actor.user_id, actor.permissions)
    if not standing.exists or not opener.opens(contributor=standing.kind is not None):
        raise NotFoundError(NOT_FOUND)
    for permission in permissions:
        require(actor, permission)
        if not CONSULTATION[permission] and standing.kind is None:
            raise ForbiddenError(NOT_CONTRIBUTOR, {"missing_condition": IS_CONTRIBUTOR})
    if manager and standing.kind != PROJECT_MANAGER:
        if standing.kind is None:
            raise ForbiddenError(NOT_CONTRIBUTOR, {"missing_condition": IS_CONTRIBUTOR})
        raise ForbiddenError(NOT_PROJECT_MANAGER, {"missing_condition": IS_PROJECT_MANAGER})


def require_project(
    session: Session, actor: Actor, project_id: UUID, *permissions: str, manager: bool = False
) -> None:
    """Let an action on a project pass, or refuse it: ``judge_project`` on what the actor is there.

    One reading of the quality of the actor, whatever the number of permissions asked for.
    """
    held = standing_on(session, project_id, actor.user_id)
    judge_project(actor, held, permissions, manager=manager)


def reader_judge(session: Session, actor: Actor) -> Callable[[str, UUID | None], None]:
    """Give what judges the actor on the permission of a reading and the project it is of.

    The one rule that judges an export again — when its file is served, and when its task runs: the
    permission is required of the actor, on the project when there is one, none for a reading of
    the portfolio (WF-ADM-0110).
    """

    def judge(permission: str, project_id: UUID | None) -> None:
        if project_id is None:
            require(actor, permission)
        else:
            require_project(session, actor, project_id, permission)

    return judge
