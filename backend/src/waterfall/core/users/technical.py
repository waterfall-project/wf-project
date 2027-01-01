# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The technical accounts: a program that acts by itself, attached to Waterfall (WF-ADM-0210).

The operator declares a client in the identity provider, which gives it a service account; a manager
of the accounts then attaches that account here, choosing it among those declared, and gives it its
label. Nothing else admits one: neither its first request nor the reading of the accounts
(``provider``). It is born active and without a role, designates nobody — it has neither names, nor
address, nor node, nor avatar —, and is deactivated and reactivated as any account, never
anonymised (``states``). Its secret stays the provider's: Waterfall is never given it.

The provider is asked by the caller, out of any transaction (#669), for the service accounts it
declares, the clients delivered with the platform left out: what is not in that list is not
declared.
"""

from typing import TYPE_CHECKING

from waterfall.core.users.accounts import (
    NewTechnicalAccount,
    Stamp,
    add_technical_account,
    subjects_held,
)
from waterfall.core.users.identity import inscribe, label_faults, refuse
from waterfall.core.users.tables import TECHNICAL
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sqlalchemy.orm import Session

    from waterfall.core.users.tables import UserAccount
    from waterfall.platform.audit import Act
    from waterfall.platform.keycloak_admin import ServiceAccount

UNKNOWN_TECHNICAL_ACCOUNT = "UNKNOWN_TECHNICAL_ACCOUNT"


def unattached(session: Session, declared: Sequence[ServiceAccount]) -> list[ServiceAccount]:
    """Keep, of the technical accounts declared, those no account of Waterfall is yet, in order.

    One attached then deactivated is attached all the same.
    """
    held = subjects_held(session, {each.subject for each in declared})
    return [each for each in declared if each.subject not in held]


def attach(
    session: Session, client_id: str, label: str, declared: Sequence[ServiceAccount], act: Act
) -> UserAccount:
    """Attach the technical account of a client under its label, and inscribe it.

    The client is found whatever the case of its identifier: the realm gives it in lower case,
    in the name of its service account, whatever case it was declared in.

    Refused at each field in fault, both named at once (422): a client the provider declares no
    account of, a label blank or too long. Then if the account is attached already, or if another
    technical account bears the label, whatever its case (409).
    """
    asked = client_id.lower()
    found = next((each for each in declared if each.client_id.lower() == asked), None)
    faults = label_faults(label)
    if found is None:
        unknown = FieldError("/client_id", UNKNOWN_TECHNICAL_ACCOUNT)
        raise UnprocessableError(VALIDATION_FAILED, fields=(unknown, *faults))
    refuse(faults)
    return add(session, NewTechnicalAccount(found.subject, label), act)


def add(session: Session, new: NewTechnicalAccount, act: Act) -> UserAccount:
    """Write a technical account, active and without a role, and inscribe it."""
    account = add_technical_account(session, new, Stamp(act.author, act.at))
    inscribe(session, "user_create", account, act, {"origin": TECHNICAL})
    return account
