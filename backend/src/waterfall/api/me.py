# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The operations of the family ``me``: the account of the caller, its preferences, its sessions.

Each acts on the caller's own account, and asks for no permission: nobody reads or changes through
them the account of another (WF-ADM-0040). The avatar, the other personal setting, is in
``avatars``. The public account of an installation reads its own and writes none of it
(``OwnAccountWriter``).
"""

from collections.abc import Sequence
from typing import Any

from fastapi import APIRouter, Response

from waterfall.api.access_roles import KNOWN_PERMISSIONS
from waterfall.api.authentication import Caller, OwnAccountWriter, ServicesOf, Transaction
from waterfall.api.contract.models import DisplayPreferences, GridPreferences, UserSelf
from waterfall.api.users import account_fields
from waterfall.core.access_roles.interface import HeldRole, holding, known_held
from waterfall.core.users.interface import (
    Account,
    change_preferences,
    note_sessions_closed,
    refuse,
    shown_preferences,
)
from waterfall.platform.database import utc_now
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, json_pointer
from waterfall.platform.installation import FOLLOWED
from waterfall.platform.logs import get_logger

router = APIRouter(tags=["me"])

logger = get_logger(__name__)

LANGUAGE = "language"
# The origin of an account read from a directory the realm federates.
DIRECTORY = "directory"
# The fields of the preferences, and of the settings of a grid, that the contract never lets null.
GRIDS = "grids"
NEVER_NULL = (
    LANGUAGE,
    "theme",
    "highlight_tasks_added_after_reference",
    "chart_series_patterns",
    GRIDS,
    "timelines",
    "task_trees",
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
    front presents nothing the API would refuse (WF-ADM-0110).
    """
    return UserSelf.model_validate(
        {
            **account_fields(account, roles),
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


def preference_change(body: DisplayPreferences) -> dict[str, Any]:
    """Read a change of the preferences: what it carries, each field sent null refused (422).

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
    refuse(tuple(faults))
    return body.model_dump(mode="json", exclude_unset=True)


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
    which the provider mails nothing (WF-ADM-0140).

    A change refused for the size of the preferences once merged (#1235) is refused only once the
    account is locked, after the provider was told: nothing is written in Waterfall, but the
    language it carried may already be the provider's. It is the one the caller chose, and the
    language shown chosen again repairs any disagreement, as above.
    """
    sent = preference_change(body)
    language = sent.get(LANGUAGE)
    if language is not None and account.origin != DIRECTORY:
        locale = None if language == FOLLOWED else language
        services.keycloak_admin.set_locale(account.subject, locale)
    with services.database.transaction() as session:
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
