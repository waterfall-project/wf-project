# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A branch names its base, taking up no data: migrations 0077 and 0078 (EP-45, US-4880).

The migration turns the link of a base round and takes nothing up (the decision of the author of
2026-12-13): it refuses to apply, saying it, while a differential, an own estimate or a base exists,
and its descent likewise. Migration 0078 indexes the bases by counter, one by state (US-4880/L2),
refused over two bases of one counter. The schema they give is the tables' (``test_migrations``).
"""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from project_rows import AT, insert_project, insert_revision, insert_structure, risk_row
from sqlalchemy import func, insert, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from waterfall.core.risks.tables import Risk
from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy import Engine
    from sqlalchemy.engine import Connection

VERSION = text("SELECT version_num FROM alembic_version")
REFUSED = "a differential, an own estimate or a base exists: no base that holds one"
# A structure of the schema of 0076, which the tables of the code no longer describe.
STRUCTURE = text(
    "INSERT INTO cost_structure (project_id, id, revision_id, kind, label, is_merged, lineage_id,"
    " risk_id, differential_id, main_lock_version, lock_version, created_at, updated_at)"
    " VALUES (:project, :id, :revision, :kind, 'Branche', false, :id, :risk, :differential,"
    " :counter, 1, :at, :at)"
)


def project_of(connection: Connection) -> tuple[UUID, UUID]:
    """Write a project, its partitions, its current revision and its main structure; give them."""
    project_id, revision_id = uuid4(), uuid4()
    connection.execute(insert_project(id=project_id))
    connection.execute(select(func.create_project_partitions(project_id)))
    connection.execute(insert_revision(project_id, id=revision_id))
    connection.execute(insert_structure(project_id, revision_id))
    return project_id, revision_id


def structure(
    connection: Connection, held: tuple[UUID, UUID], kind: str, **named: UUID | None
) -> UUID:
    """Write a structure of the schema of 0076, of a kind, naming what is given; give it."""
    project_id, revision_id = held
    structure_id = uuid4()
    connection.execute(
        STRUCTURE,
        {
            "project": project_id,
            "id": structure_id,
            "revision": revision_id,
            "kind": kind,
            "risk": named.get("risk"),
            "differential": named.get("differential"),
            "counter": None if kind == "base" else 1,
            "at": AT,
        },
    )
    return structure_id


@pytest.mark.story("US-4880")
def test_the_link_of_the_base_is_refused_over_a_differential_and_its_base(
    empty_engine: Engine,
) -> None:
    # A differential and its base of 0076 are not taken up: the migration refuses, saying it,
    # nothing applied; without them, it applies.
    upgrade(empty_engine, "0076")
    with empty_engine.begin() as connection:
        held = project_of(connection)
        differential = structure(connection, held, "amendment")
        base = structure(connection, held, "base", differential=differential)
    with pytest.raises(DBAPIError, match=f"{REFUSED} is migrated"):
        upgrade(empty_engine, "0077")
    with empty_engine.begin() as connection:
        assert connection.scalar(VERSION) == "0076"
        for each in (base, differential):
            connection.execute(text("DELETE FROM cost_structure WHERE id = :id"), {"id": each})
    upgrade(empty_engine, "0077")
    with empty_engine.connect() as connection:
        assert connection.scalar(VERSION) == "0077"
        # The main structure that exists is not pruned, and names no base.
        found = connection.execute(text("SELECT kind, pruned, base_id FROM cost_structure"))
        assert found.all() == [("main", False, None)]


@pytest.mark.story("US-4880")
def test_the_link_of_the_base_is_refused_over_an_own_estimate(empty_engine: Engine) -> None:
    # The own estimate of a risk of 0076 is not taken up either.
    upgrade(empty_engine, "0076")
    with empty_engine.begin() as connection:
        held = project_of(connection)
        risk_id = uuid4()
        connection.execute(insert(Risk).values(**risk_row(held[0], id=risk_id)))
        structure(connection, held, "risk", risk=risk_id)
    with pytest.raises(DBAPIError, match=f"{REFUSED} is migrated"):
        upgrade(empty_engine, "0077")
    with empty_engine.connect() as connection:
        assert connection.scalar(VERSION) == "0076"


@pytest.mark.story("US-4880")
def test_the_descent_of_the_link_of_the_base_is_refused_over_a_base(empty_engine: Engine) -> None:
    # The descent refuses, saying it is the descent, while a base exists, which 0076 would have to
    # name a differential for; without it, the descent goes back to 0076.
    upgrade(empty_engine, "0077")
    base = uuid4()
    with empty_engine.begin() as connection:
        project_id, revision_id = project_of(connection)
        connection.execute(
            insert_structure(
                project_id, revision_id, id=base, kind="base", label="Base", lineage_id=base
            )
        )
    with pytest.raises(DBAPIError, match=f"{REFUSED} is taken back to 0076"):
        downgrade(empty_engine, "0076")
    with empty_engine.begin() as connection:
        assert connection.scalar(VERSION) == "0077"
        connection.execute(text("DELETE FROM cost_structure WHERE id = :id"), {"id": base})
    downgrade(empty_engine, "0076")
    with empty_engine.connect() as connection:
        assert connection.scalar(VERSION) == "0076"


def counted_base(connection: Connection, held: tuple[UUID, UUID], counter: int) -> UUID:
    """Write a base of the schema of 0077, of the counter given; give it."""
    project_id, revision_id = held
    base_id = uuid4()
    connection.execute(
        insert_structure(
            project_id,
            revision_id,
            id=base_id,
            kind="base",
            label="Base",
            lineage_id=base_id,
            main_lock_version=counter,
        )
    )
    return base_id


@pytest.mark.story("US-4880")
def test_one_base_by_state_is_refused_over_two_bases_of_one_counter(empty_engine: Engine) -> None:
    # Migration 0078 (US-4880/L2): a revision holds one base by counter of its main structure,
    # which ``0077`` let each branch have of its own; two of one counter are not merged, the ascent
    # refuses, saying it. Without them, the index holds: a second base of a counter is refused, and
    # a base of no counter the main structure bears (0) is never shared. The descent drops it.
    upgrade(empty_engine, "0077")
    with empty_engine.begin() as connection:
        held = project_of(connection)
        first = counted_base(connection, held, 3)
        counted_base(connection, held, 3)
    with pytest.raises(DBAPIError, match="two bases of a revision bear the same counter"):
        upgrade(empty_engine, "0078")
    with empty_engine.begin() as connection:
        assert connection.scalar(VERSION) == "0077"
        connection.execute(text("DELETE FROM cost_structure WHERE id = :id"), {"id": first})
    upgrade(empty_engine, "0078")
    with empty_engine.begin() as connection:
        for counter in (0, 0, 4):
            counted_base(connection, held, counter)
    with (
        pytest.raises(IntegrityError, match="duplicate key value violates unique constraint"),
        empty_engine.begin() as connection,
    ):
        counted_base(connection, held, 4)
    downgrade(empty_engine, "0077")
    with empty_engine.begin() as connection:
        counted_base(connection, held, 4)
        assert connection.scalar(VERSION) == "0077"


@pytest.mark.story("US-4880")
def test_the_ascent_to_one_base_by_state_is_refused_over_a_differential_without_a_base(
    empty_engine: Engine,
) -> None:
    # The second refusal of 0078: a differential not merged names no base, which ``0077`` left
    # open while the tests wrote differentials without one; the ascent refuses, saying it. Merged,
    # it needs none, and the check of the base it names holds from then on.
    upgrade(empty_engine, "0077")
    amendment = uuid4()
    with empty_engine.begin() as connection:
        project_id, revision_id = project_of(connection)
        connection.execute(
            insert_structure(
                project_id,
                revision_id,
                id=amendment,
                kind="amendment",
                label="Avenant",
                lineage_id=amendment,
            )
        )
    with pytest.raises(DBAPIError, match="a differential names no base"):
        upgrade(empty_engine, "0078")
    with empty_engine.begin() as connection:
        assert connection.scalar(VERSION) == "0077"
        connection.execute(
            text("UPDATE cost_structure SET is_merged = true WHERE id = :id"), {"id": amendment}
        )
    upgrade(empty_engine, "0078")
    with empty_engine.connect() as connection:
        assert connection.scalar(VERSION) == "0078"
