# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The settings the installation shares (FBS-1.6, FBS-3.1, FBS-3.3, FBS-3.4).

``getReferenceSettings`` and ``updateReferenceSettings``. The settings are read by any session,
each field with the permission to consult its function, absent without it, never null — the
currency, the default language and the counter given to all: the currency goes with every amount
(WF-REF-0140, WF-ADM-0020; author's decision of 2026-11-21, EP-29, US-3500). A writing answers the
same document, bounded the same way. They are written field by field, each under
the permission of its function (WF-ADM-0100), judged on the fields the body carries before anything
else (``RequiresByField``); then each value by the module that holds its rule, all at once (422);
then the counter they share (412) — the values before the counter, an order the contract does not
fix: a writing in default is said so even when it is stale besides. A field sent null is refused as
a value in default, as the contract types none of them nullable: only a field absent stays as it
is. A writing that carries no field writes nothing, the counter included. The currency is never
written (WF-REF-0140).
"""

from collections.abc import Collection

from fastapi import APIRouter, Depends

from waterfall.api.actors import actor_ref
from waterfall.api.authentication import Caller, Transaction
from waterfall.api.contract.models import ReferenceSettings
from waterfall.api.evaluation import Acting, Requires, RequiresByField
from waterfall.api.reference_settings_write import SettingsWrite, change_of
from waterfall.core.cost_settings.interface import (
    FIELD_PERMISSIONS,
    ReferenceSettingsView,
    fields_consulted,
    plain_decimal,
    read_reference_settings,
    thresholds_document,
    write_reference_settings,
)
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.installation import read_settings

router = APIRouter(tags=["reference"])

# Read by any session, each field under its permission to consult; written by whoever holds the
# permission of each field carried.
OPEN = [Depends(Requires())]
WRITE = [Depends(Requires()), Depends(RequiresByField(FIELD_PERMISSIONS))]


def reference_settings(
    view: ReferenceSettingsView, language: str, permissions: Collection[str]
) -> ReferenceSettings:
    """Describe the settings as the contract does, the language that of the installation.

    A field whose function the reader of ``permissions`` does not consult is not set: the route
    answers without it (``response_model_exclude_unset``), as the contract has it, never null.
    """
    matrix, thresholds = view.risk_matrix, view.index_thresholds
    consulted = fields_consulted(permissions)
    document: dict[str, object] = {
        "currency_code": view.currency_code,
        "default_language": language,
        "lock_version": view.lock_version,
    }
    given: dict[str, object] = {
        "company_name": view.company_name,
        "risk_matrix": {
            "probability_bounds": [plain_decimal(bound) for bound in matrix.probability_bounds],
            "severity_bounds": [plain_decimal(bound) for bound in matrix.severity_bounds],
            "zones": list(matrix.zones),
        },
        "index_thresholds": thresholds_document(thresholds),
        "max_weeks_between_reviews": view.max_weeks_between_reviews,
        "audit": {
            "created_at": view.created_at,
            "created_by": actor_ref(view.created_by),
            "updated_at": view.updated_at,
            "updated_by": actor_ref(view.updated_by),
        },
    }
    document.update((name, value) for name, value in given.items() if name in consulted)
    return ReferenceSettings.model_validate(document)


@router.get(
    "/reference/settings",
    operation_id="getReferenceSettings",
    dependencies=OPEN,
    response_model_exclude_unset=True,
)
def get_reference_settings(actor: Acting, session: Transaction) -> ReferenceSettings:
    """Give the settings, which the bootstrap writes with the installation (WF-EXP-0020).

    Each field the caller consults, and the currency, the language and the counter to all.
    """
    language = read_settings(session).default_language
    return reference_settings(read_reference_settings(session), language, actor.permissions)


@router.patch(
    "/reference/settings",
    operation_id="updateReferenceSettings",
    dependencies=WRITE,
    response_model_exclude_unset=True,
)
def update_reference_settings(
    body: SettingsWrite, account: Caller, actor: Acting, session: Transaction
) -> ReferenceSettings:
    """Write the fields carried, judged all at once (422), unless the counter is stale (412).

    The values are judged before the counter: a writing in default and stale is refused 422. The
    settings written are answered as a reading of the caller gives them.
    """
    language = read_settings(session).default_language
    change = change_of(body)
    act = Act(account.user_id, utc_now())
    view = write_reference_settings(session, change, body.lock_version.root, act)
    return reference_settings(view, language, actor.permissions)
