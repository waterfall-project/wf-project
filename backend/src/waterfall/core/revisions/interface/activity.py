# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activity a revision keeps, and the current revision seized for a change of activity.

A marked revision keeps the activity of its project at its marking, with its code and its label of
that day (WF-REV-0030): ``keep_project_activity``, in the transaction of the marking, under the lock
of the revision and of its project. The current revision follows the activity of its project
(``Revision.activity`` of the contract), but keeps, in the same columns, the activity whose rates it
keeps from before a change of that activity (#6028): written by the estimate when it keeps them
(``keep_activity``), read by its proposal of the rates (``kept_activity``) — never by its pricing.

A change of the activity of a project seizes its current revision ``FOR UPDATE`` before the project
is locked (``seize_current_revision``), the order of the marking: every write of its lines, every
pricing again and every rate written shares it first, and waits for the change to commit
(EP-43, "Le changement d'activité d'un projet"; #6095).

Written by US-4180/L1.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.cost_settings.interface import activities_named
from waterfall.core.projects.interface import project_facts
from waterfall.core.revisions.interface.shared import found_revision
from waterfall.core.revisions.tables import (
    DRAFT,
    Revision,
)

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.revisions.interface.marking import RevisionMarking


@dataclass(frozen=True, slots=True)
class KeptActivity:
    """An activity a revision keeps: its identifier, its code and its label as they were kept."""

    activity_id: UUID
    code: str
    label: str


def named_activity(session: Session, activity_id: UUID | None) -> KeptActivity | None:
    """Give an activity with its code and label of today, deactivated included; none for none."""
    if activity_id is None:
        return None
    named = activities_named(session, {activity_id}).get(activity_id)
    return None if named is None else KeptActivity(activity_id, named.code, named.label)


def kept_in(revision: Revision) -> KeptActivity | None:
    """Give the activity a revision read keeps, as it was kept; none without one."""
    if revision.activity_id is None or revision.activity_code is None:
        return None
    if revision.activity_label is None:
        return None
    return KeptActivity(revision.activity_id, revision.activity_code, revision.activity_label)


def kept_activity(session: Session, project_id: UUID, revision_id: UUID) -> KeptActivity | None:
    """Read the activity a revision of a project keeps, as it was kept; none without one; or 404."""
    return kept_in(found_revision(session, revision_id, project_id, lock=False))


def keep_activity(
    session: Session, project_id: UUID, revision_id: UUID, kept: KeptActivity | None
) -> None:
    """Write the activity a revision keeps, none to clear it; its caller holds its lock."""
    revision = found_revision(session, revision_id, project_id, lock=False)
    revision.activity_id = None if kept is None else kept.activity_id
    revision.activity_code = None if kept is None else kept.code
    revision.activity_label = None if kept is None else kept.label
    session.flush()


def keep_project_activity(marking: RevisionMarking) -> None:
    """Keep on a revision being marked the activity of its project, its code and label of the day.

    Read as the project holds it in the transaction of the marking, under its lock (WF-REV-0030):
    the revision presents it from then on, whatever its project and the activity become; none
    without one, which clears the activity of the rates it kept from before a change.
    """
    facts = project_facts(marking.session, marking.project_id)
    kept = named_activity(marking.session, facts.activity_id)
    keep_activity(marking.session, marking.project_id, marking.revision_id, kept)


def seize_current_revision(session: Session, project_id: UUID) -> UUID | None:
    """Lock the current revision of a project ``FOR UPDATE``; give it, ``None`` without one; or 404.

    Before its project is locked, by a change of its activity: read again under the lock, a
    revision marked or abandoned meanwhile is current no more, and none is given.
    """
    current = project_facts(session, project_id).current_revision_id
    if current is None:
        return None
    return session.scalar(
        select(Revision.id)
        .where(
            Revision.project_id == project_id,
            Revision.id == current,
            Revision.status == DRAFT,
        )
        .with_for_update()
    )
