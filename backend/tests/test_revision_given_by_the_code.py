# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The code gives the revision of every task and every line it inserts (US-5760).

The base would fill a row inserted without it, for the code of the 0.4.0, and hide the omission: the
database of these tests refuses such a row instead (``refusing_rows_without_revision``). The loading
of the witness and the copy of a structure, the two the criterion names, are here; each other site
that inserts a task or a line has a test of its own gesture that asks for the same refusal.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from installed_reference import install
from pydantic import SecretStr
from revision_given import REFUSED, TABLES
from sqlalchemy import func, insert, select
from sqlalchemy.exc import DBAPIError
from support import WITNESS
from test_witness_projects import PRJ_001, REVISION_102

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import open_differential
from waterfall.core.planning.tables import Task
from waterfall.core.planning.writing import Writer
from waterfall.core.projects.interface import (
    ContributorFilters,
    ContributorSort,
    Viewer,
    list_contributors,
)
from waterfall.core.revisions.interface import (
    RevisionToAbandon,
    abandon_revision,
    create_revision,
    read_revision,
)
from waterfall.platform.audit import Act
from waterfall.platform.logs import logging_context
from waterfall.platform.settings import WitnessSettings
from waterfall.witness.main import load_witness

if TYPE_CHECKING:
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database

pytestmark = [
    pytest.mark.story("US-5760"),
    pytest.mark.usefixtures("refusing_rows_without_revision"),
]

AT = datetime(2026, 6, 3, 14, 5, tzinfo=UTC)


def _held(session: Session, entity: type[Task | EstimateLine]) -> int:
    """Count the rows of a table, every project."""
    return session.scalar(select(func.count()).select_from(entity)) or 0


@pytest.mark.parametrize("entity", [Task, EstimateLine])
def test_the_database_of_these_tests_refuses_a_row_without_its_revision(
    witness: Database, owner: Engine, entity: type[Task | EstimateLine]
) -> None:
    # The tests below rest on this refusal: before the trigger of the filling, and before any key.
    del witness  # A project that has its partitions, which a row is routed to before any trigger.
    assert entity.__tablename__ in TABLES
    with pytest.raises(DBAPIError) as raised, owner.begin() as connection:
        connection.execute(
            insert(entity).values(project_id=PRJ_001, node_id=UUID(int=1), revision_id=None)
        )
    assert REFUSED in str(raised.value.orig)


@pytest.mark.heavy
def test_the_loading_of_the_witness_leaves_no_row_for_the_base_to_fill(
    database: Database, owner: Engine, service_database_url: str
) -> None:
    # [US-5760] « le code fournit toujours la colonne : un test tient que le chargement du témoin
    # […] [ne fait] remplir aucune ligne par le déclencheur ».
    install(owner)
    settings = WitnessSettings(
        database_url=SecretStr(service_database_url), witness_path=str(WITNESS)
    )

    assert load_witness(settings) == 0

    with database.transaction() as session:
        assert _held(session, Task) > 900
        assert _held(session, EstimateLine) > 4900


@pytest.mark.heavy
def test_the_copy_of_a_structure_leaves_no_row_for_the_base_to_fill(witness: Database) -> None:
    # [US-5760] « … et la copie d'une structure ne [font] remplir aucune ligne par le
    # déclencheur » : into another structure of the revision (a differential opened), then into the
    # revision opened from the last marked one.
    with logging_context(correlation_id="revision-given"), witness.transaction() as session:
        manager = (
            list_contributors(
                session,
                PRJ_001,
                ContributorFilters(kinds=frozenset({"project_manager"})),
                ContributorSort(),
            )
            .items[0]
            .user_id
        )
        viewer, act = Viewer(manager, ()), Act(manager, AT)
        before = _held(session, Task), _held(session, EstimateLine)

        open_differential(session, (PRJ_001, REVISION_102), "Copie", Writer(act, None))
        session.flush()

        copied = _held(session, Task), _held(session, EstimateLine)
        assert copied[0] > before[0]
        assert copied[1] > before[1]
        current = read_revision(session, PRJ_001, REVISION_102, viewer)
        abandon_revision(
            session, PRJ_001, RevisionToAbandon(REVISION_102, current.lock_version), act, viewer
        )
        session.flush()
        abandoned = _held(session, Task), _held(session, EstimateLine)

        create_revision(session, PRJ_001, act, viewer)
        session.flush()

        assert _held(session, Task) > abandoned[0]
        assert _held(session, EstimateLine) > abandoned[1]
