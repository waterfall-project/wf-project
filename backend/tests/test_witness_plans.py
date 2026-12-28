# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5370] The loading of the witness plans the guard of the lines anew as its partitions grow.

PostgreSQL keeps the plan of the guard ``estimate_line_refuse_marked_change`` for the session:
taken on a partition of ``node`` of a few rows, it reads the partition whole, and still does once it
holds thousands (``waterfall.witness.plans``). What is counted here is the rows of the partition read
one after the other, which PostgreSQL gives: no duration.
"""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from estimate_support import Bearer, insert_line, write_reference
from planning_support import insert_task, node_row
from project_rows import insert_revision, insert_structure, projects_with_partitions
from pydantic import SecretStr
from sqlalchemy import bindparam, insert, text, update
from support import WITNESS

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node
from waterfall.platform.settings import WitnessSettings
from waterfall.witness import main

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy import Connection, Engine
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.witness.description import Witness

pytestmark = pytest.mark.story("US-5370")

LINES = 5
# The nodes the partition grows by: a page of an index gives one far sooner than all their pages.
GROWTH = 5000
# The rows of a partition its transaction has read one after the other.
READ_WHOLE = text(
    "SELECT seq_tup_read FROM pg_stat_xact_user_tables WHERE relname = 'node_p_' || :project"
)


def _write_lines(connection: Connection, project: UUID) -> tuple[Bearer, list[UUID]]:
    """Write a revision whose main structure holds a task and its lines; give both."""
    revision, structure = uuid4(), uuid4()
    reference = write_reference(connection)
    connection.execute(insert_revision(project, id=revision))
    connection.execute(insert_structure(project, revision, id=structure))
    bearer = Bearer(
        project, revision, structure, insert_task(connection, project, revision, structure)
    )
    return bearer, [
        insert_line(connection, bearer, reference, rank=rank) for rank in range(1, LINES + 1)
    ]


def _update_lines(connection: Connection, lines: list[UUID]) -> None:
    """Update the lines row by row in one batch, as the flushes of the core do."""
    connection.execute(
        update(EstimateLine).where(EstimateLine.node_id == bindparam("line")),
        [{"line": line, "label": f"Ligne {rank}"} for rank, line in enumerate(lines)],
    )


def test_the_guard_of_the_lines_does_not_read_whole_a_partition_that_grew(
    database: Database, owner: Engine, service_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    del database
    read: list[int] = []
    with projects_with_partitions(owner) as (project,):

        def growing(session: Session, witness: Witness) -> list[str]:
            del witness
            connection = session.connection()
            bearer, lines = _write_lines(connection, project)
            # The guard is planned here, on a partition of a few rows.
            _update_lines(connection, lines)
            grown = [
                node_row(project, bearer.revision_id, bearer.structure_id, rank=rank)
                for rank in range(2, GROWTH + 2)
            ]
            connection.execute(insert(Node), grown)
            before = connection.scalar(READ_WHOLE, {"project": project.hex}) or 0
            _update_lines(connection, lines)
            read.append((connection.scalar(READ_WHOLE, {"project": project.hex}) or 0) - before)
            return []

        monkeypatch.setattr(main, "load_slices", growing)
        settings = WitnessSettings(
            database_url=SecretStr(service_database_url), witness_path=str(WITNESS)
        )
        assert main.load_witness(settings) == 0
    # With the plan it kept, each of the updates reads the partition whole: LINES * GROWTH rows.
    [rows] = read
    assert rows < GROWTH, f"the guard read {rows} nodes for {LINES} lines"
