# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The roles the lines of a project employ, which the proposal of its contributors reads (US-1540).

``roles_employed`` gives the projects the roles of resources the labour lines of a project employ,
whose accounts ``listContributorSuggestions`` proposes (``register_estimate_facts``, which
US-1490/L3 declares in ``core/projects``, WF-PRJ-0070).

The lines read are those of the current revision, or, the project having none, of its last marked
one: a project whose revision was just marked still proposes the team its estimate calls for. A
line of the base of a differential employs nothing, and is not one a marked revision bears
(US-3050).
"""

from typing import TYPE_CHECKING

from sqlalchemy import literal_column, select

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import line_nodes_of_revisions, revision_line_nodes
from waterfall.core.projects.interface import project_facts
from waterfall.core.revisions.interface import last_marked_revision, marked_revisions

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session


def roles_employed(session: Session, project_id: UUID) -> frozenset[UUID]:
    """Give the roles of resources the labour lines of a project employ.

    Of its current revision, or of its last marked one without a current; none for a project that
    has neither.
    """
    revision = project_facts(session, project_id).current_revision_id
    if revision is None:
        revision = last_marked_revision(session, project_id)
    if revision is None:
        return frozenset()
    held = revision_line_nodes(project_id, revision)
    employed = session.scalars(
        select(EstimateLine.resource_role_id)
        .join(held, held.c.node_id == EstimateLine.node_id)
        .where(EstimateLine.project_id == project_id, EstimateLine.resource_role_id.is_not(None))
        .distinct()
    )
    return frozenset(role for role in employed if role is not None)


def marked_revision_has_lines(session: Session, project_id: UUID) -> bool:
    """Tell whether a marked revision of a project bears a line of estimate (WF-CYC-0050).

    The condition ``revision_has_tasks_and_lines`` of the designation, which the next state names
    as long as no revision marked bears one: a line hangs from a task, so a line is enough. Asked
    of all the marked revisions in one statement, their bases left out: the first line in the
    order of the index of the revisions of the nodes, under no setting of the planner, though on a
    partition never analysed it may sort the lines rather than follow that index. An
    ``EXISTS`` was looked for by reading the partition whole, the plan a connection keeps of the
    statement expecting to meet a line at once. The limit is written in the statement: as a
    parameter, that plan would not know it.
    """
    marked = marked_revisions(session, project_id)
    if not marked:
        return False
    held = line_nodes_of_revisions(project_id, marked)
    first = (
        select(held.c.node_id)
        .join(
            EstimateLine,
            (EstimateLine.project_id == project_id) & (EstimateLine.node_id == held.c.node_id),
        )
        .order_by(held.c.revision_id, held.c.node_id)
        .limit(literal_column("1"))
    )
    return session.scalar(first) is not None
