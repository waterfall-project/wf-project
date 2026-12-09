# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How many projects the platform holds, which a backup counts and its test compares (US-2930).

The manifest of a backup says it, and the test of a restoration counts them again in the database
restored: a number that differs fails the test (WF-EXP-0060). The business metrics count them by
state (US-4420).
"""

from typing import TYPE_CHECKING

from sqlalchemy import func, select

from waterfall.core.projects.tables import STATES, Project

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def count_projects(session: Session) -> int:
    """Give the number of the projects of the platform, whatever their state."""
    return session.scalar(select(func.count()).select_from(Project)) or 0


def count_projects_by_state(session: Session) -> dict[str, int]:
    """Give the number of the projects in each state, every state named, nought for one without."""
    counted = select(Project.state, func.count()).group_by(Project.state)
    found = {row[0]: row[1] for row in session.execute(counted)}
    return {state: found.get(state, 0) for state in STATES}
