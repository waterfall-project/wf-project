# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A risk deleted (``deleteRisk``; US-2590).

A risk no marked revision cites yet is deleted with its own estimate and its provision line, in
the current revision, at the counter read; one a marked revision cites is
dismissed by a review instead, and an occurred one is never deleted (WF-RIS-0020).

Declared by US-2550/L1, the socle of EP-08; filled by US-2590/L1.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.risks.deleting import delete_current

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import Writer


@dataclass(frozen=True, slots=True)
class RiskDeletion:
    """A risk to delete, and the counter its caller read (``deleteRisk``)."""

    risk_id: UUID
    lock_version: int


def delete_risk(session: Session, project_id: UUID, deletion: RiskDeletion, writer: Writer) -> None:
    """Delete a risk no marked revision cites, with its own estimate and its provision line.

    Refused by the conditions of ``delete_current`` (409), the risk unknown (404) or read at
    another counter (412); a project without a current revision is among the first (#7611).
    """
    delete_current(session, project_id, deletion, writer)
