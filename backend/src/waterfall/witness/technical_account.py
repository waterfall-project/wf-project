# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The technical account of the witness, and what it did in its project (US-5290, #7829).

The account of the example of its attachment (``technical_account_attached.json``), under its
identifier and its label, attached by the platform: no identity provider knows it, as none knows
the local accounts of the witness. It holds one role, which grants the import of the actual costs
and nothing else (WF-ADM-0210), and contributes to the project of the witness beside those
``contributors.json`` lists, the list one version further for it.

The journal keeps the application of an import it made, as ``audit_events_by_client.json`` reads
it: written by the account and not by the platform, and under its own client, not under the one of
the front, which the loader binds to the rest (``load_slices``). That import is of the journal
alone: the imports and the costs of the project stay those the examples list. It comes after the
events of the revisions, which enter the code of the project the journal names.
"""

from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import BaseModel

from waterfall.api.contract.models import AuditEvent, Project, User
from waterfall.core.access_roles.interface import RoleWrite, create_role, give_first_roles
from waterfall.core.projects.interface import (
    BORN_LOCK_VERSION,
    ContributorEntry,
    ContributorFilters,
    ContributorsLoad,
    ContributorSort,
    list_contributors,
    load_contributors,
    lock_project,
    project_code,
    project_label,
)
from waterfall.core.users.interface import (
    NewTechnicalAccount,
    inscribed_actor,
    load_technical_account,
    read_account_labels,
)
from waterfall.platform.audit import Act, AuditObject, AuditProject, Inscription, record
from waterfall.platform.logs import logging_context
from waterfall.witness.description import is_loaded

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from waterfall.witness.description import Witness

ACCOUNT_FILE = "technical_account_attached.json"
JOURNAL_FILE = "audit_events_by_client.json"
PROJECT_FILE = "project.json"
# The role of the account: none of the examples grants the import alone.
ROLE_ID = UUID("01926f3a-7c00-7000-8000-000000000290")
ROLE = RoleWrite("Import des coûts réels", ("actual_costs.read", "actual_costs.write"))


class Journal(BaseModel):
    """The inscriptions of the journal by client, as ``listAuditEvents`` answers them."""

    items: list[AuditEvent]


def load(session: Session, witness: Witness) -> bool:
    """Write this slice of the witness unless the platform holds it; tell whether it wrote."""
    described = witness.read(ACCOUNT_FILE, User)
    user_id = described.user_id.root
    if is_loaded({user_id}, frozenset(read_account_labels(session, {user_id}))):
        return False
    if described.label is None:
        message = f"{ACCOUNT_FILE} gives the technical account no label"
        raise ValueError(message)
    act = Act(witness.act.author, described.audit.created_at.root)
    new = NewTechnicalAccount(f"witness-{user_id}", described.label.root, user_id)
    account = load_technical_account(session, new, act)
    create_role(session, ROLE, act, identifier=ROLE_ID)
    give_first_roles(session, (user_id, account.display_name), [ROLE_ID], act)
    project_id = witness.read(PROJECT_FILE, Project).project_id.root
    _contribute(session, project_id, user_id, act)
    for event in witness.read(JOURNAL_FILE, Journal).items:
        if event.actor.user_id == described.user_id:
            _inscribe(session, project_id, user_id, event)
    return True


def _contribute(session: Session, project_id: UUID, user_id: UUID, act: Act) -> None:
    """Add the account to the contributors the project has, at the next version of their list.

    The project is locked before the list is read, so that a list written meanwhile is not lost.
    """
    lock_project(session, project_id)
    held = list_contributors(session, project_id, ContributorFilters(), ContributorSort())
    entries = tuple(ContributorEntry(each.user_id, each.kind) for each in held.items)
    counter = (held.lock_version or BORN_LOCK_VERSION) + 1
    added = (*entries, ContributorEntry(user_id, "contributor"))
    load_contributors(session, ContributorsLoad(project_id, added, counter), act)


def _inscribe(session: Session, project_id: UUID, user_id: UUID, event: AuditEvent) -> None:
    """Inscribe what the account did, under the client it did it through."""
    label = project_label(session, project_id)
    if label is None or event.client is None:
        message = f"{JOURNAL_FILE} gives an inscription of the account no project or no client"
        raise ValueError(message)
    with logging_context(client=event.client.root):
        record(
            session,
            Inscription(
                action=event.action.value,
                actor=inscribed_actor(session, user_id),
                audited=AuditObject(
                    event.object.kind.value, event.object.object_id.root, event.object.label
                ),
                occurred_at=event.occurred_at.root,
                project=AuditProject(project_id, project_code(session, project_id), label),
                params=event.params.model_dump(mode="json", exclude_unset=True),
            ),
        )
