# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The size of the largest current revision, in nodes, which the business metrics give (US-4420).

The count is bounded to the current revisions, one at most a project, each read in the partition of
its project by the index whose prefix is the revision (``uq_node_revision_id``): the marked
revisions, which hold the most rows of the table and never change, are not read.
"""

from typing import TYPE_CHECKING

from sqlalchemy import text

from waterfall.core.revisions import interface as revisions_interface

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

# The nodes of each revision given, read in the partition of its project; the most of them.
LARGEST = text(
    "SELECT max(counted.nodes) "
    "FROM unnest(CAST(:projects AS uuid[]), CAST(:revisions AS uuid[])) "
    "AS current_revision (project_id, revision_id) "
    "CROSS JOIN LATERAL (SELECT count(*) AS nodes FROM node "
    "WHERE node.project_id = current_revision.project_id "
    "AND node.revision_id = current_revision.revision_id) AS counted"
)


def largest_current_revision_nodes(session: Session) -> int | None:
    """Give the nodes of the current revision that has the most, tasks and lines; ``None`` if none.

    Without a current revision there is no largest: the number is not nought, it is not there.
    """
    current = revisions_interface.current_revisions(session)
    if not current:
        return None
    projects = [project_id for project_id, _ in current]
    revisions = [revision_id for _, revision_id in current]
    largest = session.scalar(LARGEST, {"projects": projects, "revisions": revisions})
    return int(largest or 0)
