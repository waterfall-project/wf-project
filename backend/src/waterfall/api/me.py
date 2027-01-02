# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The operations of the family ``me``: the caller, its preferences, its sessions, its agreements.

Each acts on the caller's own account, and asks for no permission: nobody reads or changes through
them the account of another (WF-ADM-0040). The avatar, the other personal setting, is in
``avatars``. The public account of an installation reads its own and writes none of it
(``OwnAccountWriter``).
"""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Response
from sqlalchemy.orm import Session

from waterfall.api.access_roles import KNOWN_PERMISSIONS
from waterfall.api.authentication import Caller, OwnAccountWriter, ServicesOf, Transaction
from waterfall.api.contract.models import (
    ClientGrant,
    ClientIdentifier,
    DisplayPreferences,
    GridPreferences,
    UserSelf,
)
from waterfall.api.contract.version import CONTRACT_VERSION
from waterfall.api.nodes import CONSULT
from waterfall.api.users import account_fields
from waterfall.core.access_roles.interface import (
    Actor,
    HeldRole,
    actor_of,
    holding,
    known_held,
    require_project,
)
from waterfall.core.planning.interface import PROJECT_KEY, lineages_held
from waterfall.core.users.interface import (
    TECHNICAL,
    Account,
    change_preferences,
    language_faults,
    note_client_closed,
    note_sessions_closed,
    refuse,
    shown_preferences,
)
from waterfall.platform.database import utc_now
from waterfall.platform.errors import (
    NOT_FOUND,
    VALIDATION_FAILED,
    FieldError,
    NotFoundError,
    json_pointer,
)
from waterfall.platform.installation import FOLLOWED
from waterfall.platform.keycloak_admin import FRONT_CLIENT, PATH_STEPS
from waterfall.platform.logs import get_logger

router = APIRouter(tags=["me"])

logger = get_logger(__name__)

LANGUAGE = "language"
# The origin of an account read from a directory the realm federates.
DIRECTORY = "directory"
# The longest identifier the contract gives a client (``ClientIdentifier``).
LONGEST_CLIENT = 255
# The fields of the preferences, and of the settings of a grid, that the contract never lets null.
GRIDS = "grids"
TASK_TREES = "task_trees"
NEVER_NULL = (
    LANGUAGE,
    "theme",
    "highlight_tasks_added_after_reference",
    "chart_series_patterns",
    GRIDS,
    "timelines",
    TASK_TREES,
    "charts",
)
NEVER_NULL_IN_A_GRID = (
    "hidden_columns",
    "known_columns",
    "column_widths",
    "filters",
    "page_size",
    "filters_open",
    "details_panel",
)


def user_self(
    account: Account, roles: Sequence[HeldRole], permissions: tuple[str, ...]
) -> UserSelf:
    """Describe the account to the person who holds it, with its roles and their permissions.

    The permissions are the effective ones, those a request is evaluated against, so that the
    front presents nothing the API would refuse (WF-ADM-0110). With the version of the contract the
    service serves, which no operation gives without authentication (#6815).
    """
    return UserSelf.model_validate(
        {
            **account_fields(account, roles),
            "contract_version": CONTRACT_VERSION,
            "display_preferences": shown_preferences(account.display_preferences),
            "permissions": list(permissions),
        }
    )


@router.get("/me", operation_id="getMe", response_model_exclude_unset=True)
def get_me(account: Caller, session: Transaction) -> UserSelf:
    """Give the account of the caller; a preference never chosen is absent, not null.

    Any account the API knows reads its own: the operation asks for no permission. The roles and
    the permissions they grant are read in one query, so that both say the same (#756).
    """
    held = known_held(holding(session, account.user_id), KNOWN_PERMISSIONS, account.user_id)
    return user_self(account, held.roles, held.permissions)


def null_fields(sent: DisplayPreferences | GridPreferences, names: Sequence[str]) -> list[str]:
    """Name the fields sent null among ``names``: a null, which is not an absence."""
    return [name for name in names if name in sent.model_fields_set and getattr(sent, name) is None]


def preference_change(body: DisplayPreferences, origin: str) -> dict[str, Any]:
    """Read a change of the preferences: what it carries, each field sent null refused (422).

    So is the language a technical account chooses, which has none (``language_faults``).

    A grid sent null is no fault: it finds its settings by default again; nor is a timeline sent
    null, which finds its layout by default, nor a chart, which finds the state its screen gives
    it first.
    """
    faults = [
        FieldError(json_pointer(name), VALIDATION_FAILED) for name in null_fields(body, NEVER_NULL)
    ]
    # The generated type of a key, a bounded text (``constr``), is unknown to the type checker,
    # which would hold the whole field unknown: it is read by its name, a text all the same.
    grids: dict[str, GridPreferences | None] = getattr(body, GRIDS) or {}
    for grid_name, grid in grids.items():
        if grid is not None:
            faults.extend(
                FieldError(json_pointer("grids", grid_name, name), VALIDATION_FAILED)
                for name in null_fields(grid, NEVER_NULL_IN_A_GRID)
            )
    sent = body.model_dump(mode="json", exclude_unset=True)
    faults.extend(language_faults(origin, sent.get(LANGUAGE)))
    refuse(tuple(faults))
    return sent


def identifier(key: str) -> UUID | None:
    """Read the key of a table as the identifier it is; ``None`` for any other text.

    Only the form the service gives an identifier in is one: another form of the same identifier is
    a key under which no colour is ever found again.
    """
    try:
        read = UUID(key)
    except ValueError:
        return None
    return read if str(read) == key else None


def present_colors(
    session: Session, actor: Actor, project: str, colors: dict[str, str]
) -> dict[str, str]:
    """Give the colours sent for the tree of a project but those of the tasks it no longer has.

    A colour stays while a revision of the project, marked or current, holds the lineage it is
    kept under, and that of the node of the project always does (US-5500, #6712). The colours sent
    for a project the caller may not consult the planning of, or that does not exist, are given as
    they are: what is withdrawn would tell which tasks a project hidden from him has, and the two
    cases are answered alike, as everywhere (WF-ADM-0110).
    """
    project_id = identifier(project)
    lineages = {key: read for key in colors if (read := identifier(key)) is not None}
    if project_id is None or not colors.keys() - {PROJECT_KEY}:
        return colors
    try:
        require_project(session, actor, project_id, CONSULT)
    except NotFoundError:
        return colors
    held = lineages_held(session, project_id, lineages.values())
    return {
        key: color
        for key, color in colors.items()
        if key == PROJECT_KEY or lineages.get(key) in held
    }


def without_colors_of_tasks_gone(
    session: Session, user_id: UUID, sent: dict[str, Any]
) -> dict[str, Any]:
    """Withdraw from a change of the preferences the colours of the tasks gone from their project.

    Only the trees the change carries are read for, each once; a change without any reads nothing.
    """
    trees: dict[str, dict[str, Any] | None] = sent.get(TASK_TREES, {})
    if not any(trees.values()):
        return sent
    actor = actor_of(session, user_id)
    kept = {
        project: tree
        and {**tree, "colors": present_colors(session, actor, project, tree["colors"])}
        for project, tree in trees.items()
    }
    return {**sent, TASK_TREES: kept}


@router.patch(
    "/me/preferences", operation_id="updateMyPreferences", response_model_exclude_unset=True
)
def patch_my_preferences(
    body: DisplayPreferences, account: OwnAccountWriter, services: ServicesOf
) -> DisplayPreferences:
    """Change the preferences of the caller, and give them as they now are (WF-ADM-0040).

    A language chosen is also the account's in the identity provider, which mails in it
    (WF-INTF-0160): the provider is told first, outside of any transaction (#669), and while it
    does not answer nothing is written — the change is never presented as done. The preferences
    are written next. A language sent is given to the provider even when Waterfall already holds
    it: the provider's may differ — another tab, or the language picker of the realm's sign-in
    page, which writes it too — and choosing the language shown again repairs the disagreement. A
    change without a language — a grid, a theme — does not call it; nor does that of an account
    of a directory, whose attributes are the directory's, which the realm federates read only, and
    which the provider mails nothing (WF-ADM-0140). Nor does that of a technical account, which has
    no language: one it chooses is refused before anything is written (WF-ADM-0210).

    A change refused for the size of the preferences once merged (#1235), or for the colours of a
    task tree past the most one keeps (#7348), is refused only once the account is locked, after the
    provider was told: nothing is written in Waterfall, but the language it carried may already be
    the provider's. It is the one the caller chose, and the language shown chosen again repairs any
    disagreement, as above.

    The colours of a task tree sent for tasks its project no longer has are withdrawn first, before
    that bound is judged and before the account is locked: the reading, long for a tree sent with
    very many colours, holds no lock, and the answer gives the colours kept (US-5500, #6712).
    """
    sent = preference_change(body, account.origin)
    language = sent.get(LANGUAGE)
    if language is not None and account.origin not in {DIRECTORY, TECHNICAL}:
        locale = None if language == FOLLOWED else language
        services.keycloak_admin.set_locale(account.subject, locale)
    with services.database.transaction() as session:
        sent = without_colors_of_tasks_gone(session, account.user_id, sent)
        # Described before the transaction is committed, as it leaves the block.
        changed = change_preferences(session, account.user_id, sent)
        return DisplayPreferences.model_validate(shown_preferences(changed))


@router.delete("/me/sessions", operation_id="closeMySessions", status_code=204)
def close_my_sessions(account: OwnAccountWriter, services: ServicesOf) -> Response:
    """Close every session of the caller, on every device: its tokens no longer serve.

    Any account the API knows closes its own: the operation asks for no permission. The moment is
    noted first, in a transaction of its own: from then on the API refuses every access token of a
    sign-in before it, whichever client holds it, without waiting for its expiry (#668), and
    refreshed or not (#835). Keycloak then closes the sessions, outside of any transaction (#669),
    so that no refresh token gets a new one; while it does not answer, the sign-out is refused as
    a component unavailable, the tokens of the sessions begun until then refused all the same.
    """
    with services.database.transaction() as session:
        note_sessions_closed(session, account.user_id, utc_now())
    services.keycloak_admin.close_sessions(account.subject)
    logger.info("sessions.closed")
    return Response(status_code=204)


@router.get("/me/client-grants", operation_id="listMyClientGrants")
def get_my_client_grants(account: Caller, services: ServicesOf) -> list[ClientGrant]:
    """List the clients of the contract the caller has let act in its name, by their identifiers.

    Read from the identity provider, which holds the agreements, outside of any transaction (#669):
    while it does not answer, a component is unavailable, never an empty list. The provider gives
    Waterfall no name of a client (``list_client_grants``): each is named by its identifier.
    """
    return [
        ClientGrant(client_id=ClientIdentifier(client_id), name=None)
        for client_id in services.keycloak_admin.list_client_grants(account.subject)
    ]


def closable(client_id: str) -> bool:
    """Tell whether a closure may be noted for a client the provider holds no agreement to.

    Not for the front, whose session goes on, nor for a text the contract gives no client, nor
    for a step of a path.
    """
    return (
        client_id not in {FRONT_CLIENT, *PATH_STEPS}
        and 0 < len(client_id) <= LONGEST_CLIENT
        and "\x00" not in client_id
    )


# The identifier of a client is a text of its administrator, an address at times: its slashes,
# encoded by the caller, are decoded before the route is looked for.
@router.delete(
    "/me/client-grants/{client_id:path}", operation_id="revokeMyClientGrant", status_code=204
)
def delete_my_client_grant(
    client_id: str, account: OwnAccountWriter, services: ServicesOf
) -> Response:
    """Withdraw the agreement of the caller from a client: it is refused at its next request.

    The provider first, outside of any transaction (#669): one that does not record the withdrawal
    is a component unavailable, and nothing is written. The moment is noted once it has answered,
    so that no token it lent before then comes after it; the sessions of the other clients go on.

    A note that fails then, or an answer of the provider lost, is a failure of the request, never
    said done, while the agreement may be gone: the next request finds none. So the moment is
    noted too when the provider holds no agreement to the client, before the request is answered
    not found, and that next request closes the tokens already lent. Admitted with it: the number
    of names asked for, hence of rows, is not bounded, and a signed-in person can create them
    without any permission, for their own account only. A row has no effect on a client without
    agreement: at most the tokens it already holds in the caller's own name are refused.
    """
    withdrawn = services.keycloak_admin.withdraw_client_grant(account.subject, client_id)
    if withdrawn or closable(client_id):
        with services.database.transaction() as session:
            note_client_closed(session, account.user_id, client_id, utc_now())
    # Raised once the note is committed: raised inside the block, it would undo it.
    if not withdrawn:
        raise NotFoundError(NOT_FOUND)
    logger.info("client_grant.withdrawn", withdrawn_client=client_id)
    return Response(status_code=204)
