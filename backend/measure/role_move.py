# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``make measure-core ONLY=role-move``: a resource role moved to another category (US-5420, #6478).

``updateResourceRole`` with another category prices again, in the transaction of the request, the
structures of the current revisions (WF-REF-0090). The measure calls the function of the route,
``patch_resource_role``, on the role the lines of the project measured name most, moved to another
active labour category rated the year of the run; everything else of the role is sent as it is.
Each pass is rolled back, so each starts from the same role and the same structures; one pass first
warms the statements and the connections and is not counted. The guard of the permission, the
parsing of the body, the render, the transfer and the commit are left out.

What is read (``measure.watched``): the whole duration, the statements and the longest of them, how
long the locks are held, and the structures replayed, counted on ``replayed``, which every replay
goes through.
"""

from collections import Counter
from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from sqlalchemy.orm import Session

from measure.figures import summarise
from measure.report import Measure, Scalar
from measure.target import MeasureError
from measure.watched import Watched, counting, watching
from waterfall.api.contract.models import ResourceRoleUpdate
from waterfall.api.resource_roles import patch_resource_role
from waterfall.core.cost_settings.interface import (
    HourlyRateFilters,
    HourlyRateSort,
    Page,
    read_hourly_rate_grid,
)
from waterfall.core.estimate.interface import LineView
from waterfall.core.planning.interface import NodeFilters, list_nodes
from waterfall.core.planning.rescheduling import replayed
from waterfall.core.resource_settings.interface import read_role
from waterfall.core.revisions.interface import current_structures
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from uuid import UUID

    from measure.target import Target
    from waterfall.api.authentication import CallingAccount
    from waterfall.platform.database import Database

_PAGE = 500
_MILLISECOND = 1000
_NOTES = (
    (
        "the route of updateResourceRole called in process, without the permission guard, the "
        "parsing, the render, the transfer and the commit; one user, each pass rolled back"
    ),
    (
        "locked_ms: from the first statement that takes a lock to the end of the transaction; "
        "rows_ms: from the first write, or the first lock, of a row of a task or of a node"
    ),
)


@dataclass(frozen=True, slots=True)
class Move:
    """The role moved, how many lines of the project measured name it, and where it goes."""

    role_id: UUID
    lines: int
    category_id: UUID


def _most_named(session: Session, target: Target) -> tuple[UUID, int]:
    """Give the role the lines of the project measured name most, the first by identifier."""
    nodes = list_nodes(session, target.place, NodeFilters(kinds=("estimate_line",))).items
    views = (node.facet.view for node in nodes if node.facet is not None)
    named = Counter(
        view.resource_role_id
        for view in views
        if isinstance(view, LineView) and view.resource_role_id is not None
    )
    if not named:
        message = f"no line of {target.code} names a resource role: there is no role to move"
        raise MeasureError(message)
    role_id, count = min(named.items(), key=lambda each: (-each[1], str(each[0])))
    return role_id, count


def choose(database: Database, target: Target, year: int) -> Move:
    """Choose the role and the category: the same at each passage on the same set.

    The category is an active labour category other than the role's, rated for ``year`` — the
    amounts of the lines then change —, the one rated the most years, the first by code among
    equals.
    """
    with database.transaction() as session:
        role_id, lines = _most_named(session, target)
        role = read_role(session, role_id, may_change=True)
        grid = read_hourly_rate_grid(session, HourlyRateFilters(), HourlyRateSort(), Page(_PAGE, 0))
    rated: list[tuple[int, str, UUID]] = []
    for row in grid.rows:
        years = [cell.year for cell in row.cells if cell is not None]
        if row.cost_category_id != role.cost_category_id and year in years:
            rated.append((-len(years), row.code, row.cost_category_id))
    if not rated:
        message = f"no other active labour category is rated for {year}: the role cannot be moved"
        raise MeasureError(message)
    return Move(role_id, lines, min(rated)[2])


def move_once(database: Database, move: Move, manager_id: UUID) -> tuple[Watched, int]:
    """Move the role as its route does and roll back; give what it cost and the structures."""
    account = cast("CallingAccount", SimpleNamespace(user_id=manager_id, session_id=None))
    with Session(database.engine) as session:
        try:
            with watching(session) as watched, counting(replayed) as (replays,):
                role = read_role(session, move.role_id, may_change=True)
                body = ResourceRoleUpdate.model_validate(
                    {
                        "code": role.code,
                        "label": role.label,
                        "cost_category_id": str(move.category_id),
                        "calendar_id": str(role.calendar_id),
                        "capacity": {"headcount": str(role.capacity.headcount)},
                        "lock_version": role.lock_version,
                    }
                )
                patch_resource_role(move.role_id, body, account, session)
        finally:
            session.rollback()
    return watched, replays.count


def _row(passed: Watched) -> Mapping[str, Scalar]:
    return {
        "total_ms": round(passed.seconds * _MILLISECOND),
        "longest_statement_ms": round(passed.longest * _MILLISECOND),
        "locked_ms": round(passed.locked * _MILLISECOND),
        "rows_ms": round(passed.rows * _MILLISECOND),
        "statements": passed.statements,
    }


def longest_note(passes: Sequence[Watched]) -> str:
    """Say which statement was the longest of the passes."""
    longest = max(passes, key=lambda each: each.longest)
    return f"longest statement: {longest.longest_statement}"


def measure_role_move(database: Database, target: Target, runs: int) -> tuple[Measure, ...]:
    """Measure the move of a role to another category, after a pass that is not counted."""
    move = choose(database, target, utc_now().year)
    with database.transaction() as session:
        structures = current_structures(session, lock=False, own_estimates=False)
    move_once(database, move, target.manager_id)
    played = [move_once(database, move, target.manager_id) for _ in range(runs)]
    passes = [passed for passed, _ in played]
    facts: dict[str, Scalar] = {
        "lines_of_the_role_in_the_project": move.lines,
        "current_revisions": len({each.project_id for each in structures}),
        "current_structures": len(structures),
        "structures_replayed": played[-1][1],
    }
    return (
        Measure(
            "move a resource role to another category",
            summary=summarise([each.seconds for each in passes]),
            facts=facts,
            rows=tuple(_row(each) for each in passes),
            notes=(*_NOTES, longest_note(passes)),
        ),
    )
