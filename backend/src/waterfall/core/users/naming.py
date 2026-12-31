# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How an account is named wherever it is shown: the one place that says it.

A person by her first name, then her name; a technical account, which designates nobody, by its
label, which stands for its name — and, in a sort, for its last name (WF-ADM-0210); an anonymised
account by nothing, ``None``, for which the front shows the neutral label of its catalogue
(WF-ADM-0060, WF-ARC-0110). Said twice, for a value read (``display_name``) and for a query
(``shown_name``), side by side so that neither goes without the other.
"""

from typing import TYPE_CHECKING

from sqlalchemy import func

from waterfall.core.users.tables import UserAccount

if TYPE_CHECKING:
    from sqlalchemy import ColumnElement


def display_name(first_name: str | None, last_name: str | None, label: str | None) -> str | None:
    """Name an account as it is shown; ``label`` is null for any account but a technical one."""
    if label is not None:
        return label
    if first_name is None or last_name is None:
        return None
    return f"{first_name} {last_name}"


def sorting_name(last_name: str | None, label: str | None) -> str | None:
    """Give what stands for the last name of an account in a sort: a technical one's label."""
    return last_name if label is None else label


def shown_name(account: type[UserAccount] = UserAccount) -> ColumnElement[str | None]:
    """Name an account in a query as ``display_name`` does; ``account`` may be an alias."""
    return func.coalesce(account.label, account.first_name + " " + account.last_name)


def sorted_name(account: type[UserAccount] = UserAccount) -> ColumnElement[str | None]:
    """Give, in a query, what ``sorting_name`` gives: the last name, or the label."""
    return func.coalesce(account.last_name, account.label)
