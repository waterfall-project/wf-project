# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Which structure an import aims at, at its opening and at its application, private to the module.

Read on the project as its caller gives it, and without a lock of its own: under the lock of the
project, or before it for the refusal of an import while a background task writes (US-5410).
"""

from typing import TYPE_CHECKING

from waterfall.core.exchanges.judgments import ImportTarget
from waterfall.core.exchanges.records import aimed_by
from waterfall.core.revisions.interface import aimed_structure, last_marked_revision
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.exchanges.judgments import Standing
    from waterfall.core.exchanges.tables import ImportReport


def aimed(session: Session, standing: Standing, named: UUID | None) -> ImportTarget:
    """Resolve what an import aims at: a structure of the current revision, or of the last marked.

    The main one by default; a structure named that the revision does not hold is refused (404).
    An import of the project aims at none.
    """
    project_id = standing.project_id
    if standing.scope != "structure":
        return ImportTarget(project_id, None, None)
    current = standing.facts.current_revision_id
    revision_id = current or last_marked_revision(session, project_id)
    structure_id = (
        None if revision_id is None else aimed_structure(session, project_id, revision_id, named)
    )
    if named is not None and structure_id is None:
        raise NotFoundError(NOT_FOUND)
    return ImportTarget(project_id, revision_id, structure_id)


def applied_target(session: Session, row: ImportReport, standing: Standing) -> ImportTarget:
    """Give what an application would write: the current revision and its structure.

    The structure is that of the current revision, the copy of the one aimed at when the opening
    aimed at the last marked revision, as the task resolves it; the one aimed at when there is no
    current revision yet, the task then creating it.
    """
    if standing.scope != "structure":
        return ImportTarget(row.project_id, None, None)
    current = standing.facts.current_revision_id
    if current is None:
        return ImportTarget(row.project_id, None, row.structure_id)
    return ImportTarget(row.project_id, current, aimed_by(session, row, current))
