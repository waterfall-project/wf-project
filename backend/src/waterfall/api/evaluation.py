# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The evaluation of each operation against the permissions of its caller (WF-ADM-0110).

The caller is read once per request — its account, then its effective permissions — and every
operation the contract guards declares the permissions it asks for, by a dependency of its route
that runs before the validation of its parameters and body, after the reading of the body: a body
that cannot be read is refused first (400); past it, a refusal never depends on what the request
carries, and nothing the front presented or hid lets a caller past it. An operation on a project
declares besides the quality on it it asks for (``RequiresProject``), evaluated likewise.
"""

from collections.abc import Mapping
from typing import cast
from uuid import UUID

from fastapi import Request
from pydantic import TypeAdapter, ValidationError

from waterfall.api.authentication import (
    IDENTIFIER,
    Acting,
    Services,
    ServicesOf,
    standings_of,
)
from waterfall.core.access_roles.interface import (
    PERMISSION_MISSING,
    Actor,
    judge_project,
    require,
    require_project,
)
from waterfall.platform.errors import NOT_FOUND, ForbiddenError, NotFoundError

# How a parameter of the query is read as a boolean, as the validation of the route reads it.
BOOLEAN = TypeAdapter(bool)


class Requires:
    """The permissions an operation asks for, evaluated in their order before it runs.

    A permission to consult comes first: without it, the object of the operation does not exist
    for the caller (404), whatever else it may hold. ``one_of`` asks, after ``permissions``, for
    one at least of its own, as ``RequiresProject`` does: the deposit of a file, which any of the
    four permissions of an import opens (``uploadFile``, #4423), or the readiness of the reference,
    which the creation of a project or any of the four consultations of the reference opens
    (``getReferenceReadiness``, US-3500), or the list of the projects, which any of the nine
    consultations of a function of a project opens (``listProjects``, US-3520); the first of all is
    judged when the caller holds none, a consultation refused so by 404.
    """

    __slots__ = ("one_of", "permissions")

    def __init__(self, *permissions: str, one_of: tuple[str, ...] = ()) -> None:
        self.permissions = permissions
        self.one_of = one_of

    def __call__(self, actor: Acting) -> None:
        """Refuse the operation for the first permission the caller does not hold."""
        asked = self.permissions
        if self.one_of:
            held = (each for each in self.one_of if each in actor.permissions)
            asked = (*asked, next(held, self.one_of[0]))
        for permission in asked:
            require(actor, permission)


class RequiresProject:
    """The permissions an operation on a project asks for, and the quality on it, in their order.

    The project is the one the path names (``project_id``), read before the validation of the
    parameters, as ``Requires`` is: an identifier that cannot name a project is a project that does
    not exist (404), refused as one the caller may not consult. The project's existence and the
    caller's quality are read with the caller, in its transaction (``Standings``); a route that
    writes decides on the state of the project under its own lock. ``manager`` reserves the
    operation to the project managers of the project (WF-PRJ-0060). ``one_of`` asks, after
    ``permissions``, for one at least of its own, a write of the tree that the three grids make
    alike (``StructureCommand``, #2601), or a reading of the revisions that the three grids make
    besides the function of the revisions (US-2320), or the opening of a project, which any of the
    nine consultations of its functions makes (``getProject``, US-3520): the first the caller holds
    is judged, the first of all named when it holds none.
    """

    __slots__ = ("manager", "one_of", "permissions")

    def __init__(
        self, *permissions: str, one_of: tuple[str, ...] = (), manager: bool = False
    ) -> None:
        self.permissions = permissions
        self.one_of = one_of
        self.manager = manager

    def __call__(self, request: Request, actor: Acting, services: ServicesOf) -> None:
        """Refuse the operation as the caller stands on the project, or let it run."""
        try:
            project_id = IDENTIFIER.validate_python(request.path_params.get("project_id"))
        except ValidationError:
            raise NotFoundError(NOT_FOUND) from None
        asked = self.permissions
        if self.one_of:
            held = (each for each in self.one_of if each in actor.permissions)
            asked = (*asked, next(held, self.one_of[0]))
        self.judge(request, actor, services, project_id, asked)

    def judge(
        self,
        request: Request,
        actor: Actor,
        services: Services,
        project_id: UUID,
        asked: tuple[str, ...],
    ) -> None:
        """Refuse what the actor may not do on the project, by the quality read with its account.

        Read here, in a transaction of its own, for an account the request itself admitted.
        """
        read = standings_of(request)
        if read is not None and read.standing is not None and read.project_id == project_id:
            judge_project(actor, read.standing, asked, manager=self.manager)
            return
        with services.database.transaction() as session:
            require_project(session, actor, project_id, *asked, manager=self.manager)


def _flag(value: str | None) -> bool | None:
    """Read a boolean of the query; ``None`` when it is absent or is none."""
    if value is None:
        return None
    try:
        return BOOLEAN.validate_python(value)
    except ValidationError:
        return None


class RequiresForInactive:
    """The permission a list of the reference asks for besides when it asks for deactivated objects.

    ``include_inactive`` true, or ``is_active`` false, ask for them (WF-REF-0150), under the
    permission of the part of the reference the route names; without it, 403 ``PERMISSION_MISSING``
    names it, the refusal the contract declares, a permission to consult included. It is judged on
    the request, not on what it would give: ``include_inactive`` is refused without it even when
    ``is_active`` true makes it vain (contract, ``IsActive``). A value that is no boolean asks for
    nothing here: the validation of the parameters refuses it afterwards (400). Declared on the
    route after its ``Requires``: the dependencies of a route run in their order, and a caller who
    may not read the part of the reference at all must be refused by the ``Requires`` (404), not by
    this (403), which would tell him the list exists. ``test_access_evaluation.py`` checks the
    order of every route that declares it.
    """

    __slots__ = ("permission",)

    def __init__(self, permission: str) -> None:
        self.permission = permission

    def __call__(self, request: Request, actor: Acting) -> None:
        """Refuse a request for deactivated objects whose caller lacks the permission."""
        query = request.query_params
        asked = (
            _flag(query.get("include_inactive")) is True or _flag(query.get("is_active")) is False
        )
        if asked and self.permission not in actor.permissions:
            raise ForbiddenError(PERMISSION_MISSING, {"missing_permission": self.permission})


class RequiresByField:
    """The permission each field of a writing asks for, judged on the fields its body carries.

    The settings the installation shares are written field by field, each under the permission of
    its function (WF-ADM-0100): a field carried — present, whatever its value, a null too, which
    its validation refuses afterwards — whose permission the caller does not hold is refused by 403
    ``PERMISSION_MISSING``, naming the permission of the first such field in the order the route
    declares them, even if the body carries another one the caller may write; nothing is written.
    Like ``Requires``, it runs before the validation of the body, on the body as JSON reads it: a
    body that is no object carries no field, and its validation refuses it afterwards. A body that
    carries no field asks for no permission: its route writes nothing then. Declared on the route
    after its ``Requires``.
    """

    __slots__ = ("permissions",)

    def __init__(self, permissions: Mapping[str, str]) -> None:
        self.permissions = dict(permissions)

    async def __call__(self, request: Request, actor: Acting) -> None:
        """Refuse the writing for the first field carried whose permission the caller lacks."""
        try:
            body: object = await request.json()
        except ValueError:
            return
        if not isinstance(body, dict):
            return
        carried = cast("dict[str, object]", body)
        for name, permission in self.permissions.items():
            if name in carried and permission not in actor.permissions:
                raise ForbiddenError(PERMISSION_MISSING, {"missing_permission": permission})
