# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the totals of a differential read does not grow with the revisions of its project (US-5860).

``listCostStructures``, which every page asks, totals by category the lines of each differential and
of its base (``amendment_amounts``). The generic plan a connection keeps of that statement read the
lines of every revision. The statement the service sends is played again under ``EXPLAIN
(ANALYZE)``, on its connection, planned with its values then as the generic plan, and the rows it
reads of the nodes and of the lines are counted. The partitions are never analysed, analysed with
one structure, analysed before the structures asked are written, or after them (sql.md, « Une
égalité paramétrée sur toutes les partitions »).

One state is not held, and no case here plays it: the generic plan a connection keeps of a partition
analysed tiny reads it in sequence even once it has grown, until it is analysed again.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import write_reference
from plans_support import PLANS, WRITE_NODES, each_plan, played, rows_read
from project_rows import (
    MARKED,
    amendment_rows,
    insert_revision,
    insert_structure,
    projects_with_partitions,
)
from sqlalchemy import insert, text, update
from sqlalchemy.orm import Session

from waterfall.core.estimate.interface import amendment_amounts
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from uuid import UUID

    from estimate_support import LineReference
    from sqlalchemy import Connection, Engine

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5860")

# The lines of each structure, and the marked revisions written, then twice as many. The planner
# leaves the index for other reasons for a small structure than for a large one.
SIZES = {"large": (200, 12), "small": (50, 24)}
# The statistics of the partitions: never analysed, analysed once a marked revision is written, of
# one structure, once the first of them are, or once the current one is.
STATES = ("never", "one", "marked", "current")

WRITE_LINES = text(
    "INSERT INTO estimate_line (project_id, node_id, revision_id, kind, label, cost_category_id,"
    " resource_role_id, quantity, hours, payment_delay_days, base_amount, reestimated_amount,"
    " consumption_year, created_at, updated_at)"
    " SELECT project_id, id, revision_id, kind, 'Conception', :category, :role, 1, 1, 0, :amount,"
    " :amount, 2026, now(), now() FROM node"
    " WHERE project_id = :project AND structure_id = :structure"
)


class Written:
    """A project written around the service, on a connection that never commits."""

    def __init__(self, connection: Connection, project_id: UUID, lines: int) -> None:
        """Hold the statistics of its partitions as each case writes them."""
        self.connection = connection
        self.project_id = project_id
        self.lines_each = lines
        self.reference: LineReference = write_reference(connection)
        self.partitions = [f"{each}_p_{project_id.hex}" for each in ("node", "estimate_line")]
        for each in self.partitions:
            connection.execute(text(f"ALTER TABLE {each} SET (autovacuum_enabled = false)"))

    def analyse(self) -> None:
        """Take the statistics of the partitions."""
        for each in self.partitions:
            self.connection.execute(text(f"ANALYZE {each}"))

    def lines(self, revision_id: UUID, structure_id: UUID, amount: int) -> None:
        """Write the lines of a structure, each of the amount given."""
        place = {"project": self.project_id, "structure": structure_id}
        self.connection.execute(
            WRITE_NODES, {**place, "revision": revision_id, "lines": self.lines_each}
        )
        reference = self.reference
        named = {"category": reference.category, "role": reference.role, "amount": amount}
        self.connection.execute(WRITE_LINES, {**place, **named})

    def revision(self) -> UUID:
        """Write a revision, its main structure and the lines of it."""
        revision_id, structure_id = new_id(), new_id()
        self.connection.execute(insert_revision(self.project_id, id=revision_id))
        self.connection.execute(insert_structure(self.project_id, revision_id, id=structure_id))
        self.lines(revision_id, structure_id, 1)
        return revision_id

    def marked(self, number: int) -> None:
        """Write a revision, then mark it."""
        named = {**MARKED, "version_name": f"v{number}"}
        revision_id = self.revision()
        self.connection.execute(update(Revision).where(Revision.id == revision_id).values(**named))

    def current(self) -> UUID:
        """Write the current revision of the project."""
        revision_id = self.revision()
        self.connection.execute(
            update(Project)
            .where(Project.id == self.project_id)
            .values(current_revision_id=revision_id)
        )
        return revision_id

    def amendment(self, revision_id: UUID, label: str) -> tuple[UUID, UUID]:
        """Write a differential and its base, without a line; give their identifiers."""
        rows = amendment_rows(self.project_id, revision_id, label)
        for each in rows:
            self.connection.execute(insert(CostStructure).values(**each))
        base, own = (each["id"] for each in rows)
        assert isinstance(base, type(revision_id))
        assert isinstance(own, type(revision_id))
        return base, own

    def totals(
        self, revision_id: UUID, asked: list[UUID], plan_mode: str
    ) -> tuple[dict[UUID, Decimal], list[dict[str, Any]]]:
        """Ask the amount of the differentials; give each, and the plans of the statements."""
        with played(self.connection, plan_mode) as plans, Session(self.connection) as session:
            found = amendment_amounts(session, self.project_id, revision_id, asked)
        return {each: amount.total for each, amount in found.items()}, plans


@each_plan
@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("size", SIZES.values(), ids=SIZES)
def test_the_totals_of_a_differential_read_its_lines_and_those_of_its_base_alone(
    database: Database, owner: Engine, size: tuple[int, int], state: str, plan_mode: str
) -> None:
    # « ce qu'elle lit de la partition ne croît pas avec le nombre de révisions du projet » : as
    # many rows for twice as many revisions, those of the two structures.
    del database
    lines, marked = size
    analysed = {"one": 1, "marked": marked}.get(state)
    for revisions in (marked, 2 * marked):
        with projects_with_partitions(owner) as projects, owner.connect() as connection:
            written = Written(connection, projects[0], lines)
            for number in range(1, revisions + 1):
                written.marked(number)
                if number == analysed:
                    written.analyse()
            revision_id = written.current()
            base, own = written.amendment(revision_id, "Avenant 1")
            written.lines(revision_id, base, 1)
            written.lines(revision_id, own, 3)
            if state == "current":
                written.analyse()
            totals, plans = written.totals(revision_id, [own], plan_mode)
            connection.rollback()
        assert totals == {own: Decimal(2 * lines)}
        # No statement besides: the totals of every structure asked are read by one.
        assert len(plans) == 1
        read = {each: rows_read(plans[0], each) for each in written.partitions}
        assert read == dict.fromkeys(written.partitions, 2 * lines), plans


def test_a_structure_without_a_line_counts_for_nought_and_a_base_two_share_counts_for_each(
    database: Database, owner: Engine
) -> None:
    # The answers unchanged: a structure no line is in, a base two differentials name, one asked
    # twice.
    del database
    with projects_with_partitions(owner) as projects, owner.connect() as connection:
        written = Written(connection, projects[0], 10)
        revision_id = written.current()
        base, emptied = written.amendment(revision_id, "Avenant 1")
        _, sharing = written.amendment(revision_id, "Avenant 2")
        _, bare = written.amendment(revision_id, "Avenant 3")
        connection.execute(
            update(CostStructure).where(CostStructure.id == sharing).values(base_id=base)
        )
        written.lines(revision_id, base, 1)
        written.lines(revision_id, sharing, 3)
        asked = [emptied, sharing, bare, sharing]
        totals, _ = written.totals(revision_id, asked, PLANS[0])
        nothing, unread = written.totals(revision_id, [], PLANS[0])
        connection.rollback()
    assert totals == {emptied: Decimal(-10), sharing: Decimal(20), bare: Decimal(0)}
    assert (nothing, unread) == ({}, [])
