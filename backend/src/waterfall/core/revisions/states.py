# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the commands of a revision and of its structures read of it, private to the module.

Its status, whether a background task writes in its project (``no_background_task_running``,
US-0970), whether it bears tasks and lines (``revision_has_tasks_and_lines``, EP-06, EP-07),
whether the reference of its project is still correctable (``reference_correctable``, US-0980/L2)
and, for a current revision, whether the proposal of its rates presents a category
(``rate_update_available``, US-1500); whether it holds a differential not merged, and whether it is
the last marked revision of a project without a current revision, which its merge would open
(``merge_structure``, US-2560/L2): the facts ``commands`` judges, read once for a revision and all
its structures, and once for all the revisions of a page of the history (``revision_states``,
US-5400). ``state_of`` then judges each revision on what is read, and reads nothing.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.cost_settings.interface import provision_category_active
from waterfall.core.projects.interface import no_background_task_running, project_facts
from waterfall.core.revisions.commands import RevisionState
from waterfall.core.revisions.interface.rates import rate_update_available
from waterfall.core.revisions.interface.reference import (
    reference_correctable,
    revisions_with_main_task,
    revisions_with_tasks_and_lines,
)
from waterfall.core.revisions.interface.shared import AMENDMENT
from waterfall.core.revisions.tables import DRAFT, CostStructure, Revision
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface import ProjectFacts


def revision_state(session: Session, project_id: UUID, revision_id: UUID) -> RevisionState:
    """Read the state of a revision of a project as its commands judge it; or refuse (404)."""
    status = session.scalar(
        select(Revision.status).where(Revision.project_id == project_id, Revision.id == revision_id)
    )
    if status is None:
        raise NotFoundError(NOT_FOUND)
    return revision_states(session, project_id, {revision_id: status})[revision_id]


def last_marked(session: Session, project_id: UUID) -> UUID | None:
    """Give the last marked revision of a project, the source of the next one, if any."""
    return session.scalar(
        select(Revision.id)
        .where(Revision.project_id == project_id, Revision.status == "marked")
        .order_by(Revision.marked_at.desc(), Revision.id.desc())
        .limit(1)
    )


def opening_of(
    session: Session, project_id: UUID, project: ProjectFacts | None = None
) -> UUID | None:
    """Give the revision whose merge would open the current one: its last marked, if it has none.

    Read by every path that judges the commands of a revision (``source``, #790): the list and
    the reading of the revisions as the list of the structures. Pass ``project`` when the caller
    has read the facts of the project already (the views do): the default reads them again, which
    is right for a caller that has not (``revision_state``, which reads the revision alone).
    """
    if project is None:
        project = project_facts(session, project_id)
    if project.current_revision_id is not None:
        return None
    return last_marked(session, project_id)


@dataclass(frozen=True, slots=True)
class ProjectStanding:
    """What the commands of the revisions of a project read of it, once for all of them.

    Whether no background task writes in it, whether its reference is still correctable, and the
    revision whose merge would open the current one — its last marked, when it has none (#790).
    """

    no_task_running: bool
    correctable: bool
    opening: UUID | None = None


@dataclass(frozen=True, slots=True)
class RevisionFacts:
    """What the commands of the revisions of a project read of them: those each fact holds for.

    ``provision_category_active`` is a fact of the reference, the same for all of them.
    """

    unmerged_differential: frozenset[UUID]
    tasks_and_lines: frozenset[UUID]
    main_task: frozenset[UUID]
    rate_update: frozenset[UUID]
    provision_category_active: bool


def _facts_of(session: Session, project_id: UUID, statuses: Mapping[UUID, str]) -> RevisionFacts:
    """Read the facts of revisions of a project, in a number of statements theirs does not change.

    The update of the rates and the active category of provision are asked of a current revision
    alone, and a project has at most one (WF-REV-0010): they are asked once, or not at all.
    """
    unmerged = session.scalars(
        select(CostStructure.revision_id)
        .where(
            CostStructure.project_id == project_id,
            CostStructure.revision_id.in_(statuses),
            CostStructure.kind == AMENDMENT,
            CostStructure.is_merged.is_(False),
        )
        .distinct()
    )
    drafts = [revision_id for revision_id, status in statuses.items() if status == DRAFT]
    return RevisionFacts(
        unmerged_differential=frozenset(unmerged),
        tasks_and_lines=revisions_with_tasks_and_lines(session, project_id, statuses),
        main_task=revisions_with_main_task(session, project_id, statuses),
        rate_update=frozenset(
            each for each in drafts if rate_update_available(session, project_id, each)
        ),
        provision_category_active=not drafts or provision_category_active(session),
    )


def revision_states(
    session: Session,
    project_id: UUID,
    statuses: Mapping[UUID, str],
    project: ProjectFacts | None = None,
) -> dict[UUID, RevisionState]:
    """Give the state of revisions of a project, whose status is read, by revision (US-5400).

    The one reading of what the commands of a revision judge, for a page of the history as for a
    revision alone: the statements it sends do not depend on how many revisions are named.
    ``project`` its facts, when the caller has read them (``opening_of``).
    """
    standing = ProjectStanding(
        no_background_task_running(session, project_id),
        reference_correctable(session, project_id),
        opening_of(session, project_id, project),
    )
    facts = _facts_of(session, project_id, statuses)
    return {
        revision_id: state_of(revision_id, status, standing, facts)
        for revision_id, status in statuses.items()
    }


def state_of(
    revision_id: UUID, status: str, standing: ProjectStanding, facts: RevisionFacts
) -> RevisionState:
    """Give the state of a revision from what is read of it and of its project. Pure."""
    current = status == DRAFT
    return RevisionState(
        marked=status == "marked",
        no_task_running=standing.no_task_running,
        has_tasks_and_lines=revision_id in facts.tasks_and_lines,
        reference_correctable=standing.correctable,
        has_main_task=revision_id in facts.main_task,
        rate_update_available=current and revision_id in facts.rate_update,
        provision_category_active=not current or facts.provision_category_active,
        source=revision_id == standing.opening,
        unmerged_differential=revision_id in facts.unmerged_differential,
    )
