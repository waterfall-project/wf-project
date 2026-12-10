# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The course of the amendments of the witness, after a write of today, against the examples.

``revisions_amendment_merged`` and ``revisions_amendment_abandoned`` (``wftools.mockergonomics``)
read the history of PRJ-001 once the amendment 2 is merged, or deleted from the current revision
102: the service, the write done on the loaded witness, gives the course the examples give
(US-4250/L1, #5976). The history as loaded is compared whole in ``test_witness_projects`` and
``test_witness_lines_reads``.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from projects_support import PROJECTS
from sqlalchemy import select
from test_witness_projects import REVISION_102
from witness_support import PRJ_001, example, read

from waterfall.core.planning.interface import Place, abandon_differential, load_merge
from waterfall.core.planning.writing import Writer
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.audit import Act
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from realm import TestRealm
    from support import ContractClient

    from waterfall.platform.database import Database

# The amendment 2 in the current revision 102: the copy of its structure in the 101 (``213``).
AMENDMENT_2 = UUID("01926f3a-7c00-7000-8000-000000000203")
# The instant the merge of the amendment 2 succeeds in the example (``task_merge_succeeded``).
TODAY = datetime(2026, 6, 3, 14, 10, 30, tzinfo=UTC)


def courses(api: ContractClient, witness: Database, realm: TestRealm) -> dict[str, Any]:
    """List the revisions of PRJ-001: the differentials of each, by revision."""
    body = read(api, witness, realm, f"{PROJECTS}/{PRJ_001}/revisions")
    return {each["revision_id"]: each["differentials"] for each in body["items"]}


def expected(name: str) -> dict[str, Any]:
    """Give the differentials of each revision of an example of ``listRevisions``."""
    return {each["revision_id"]: each["differentials"] for each in example(name)["items"]}


@pytest.mark.requirement("WF-REV-0070-A")
def test_the_amendment_2_merged_is_at_the_history_of_the_101_and_of_the_102_as_the_example(
    api: ContractClient, witness: Database, realm: TestRealm
) -> None:
    # « Un différentiel créé dans une révision, repris par la suivante puis fusionné figure à
    # l'historique de chacune de ces révisions, avec la révision de sa création et celle de sa
    # fusion »: created in the 101, taken up by the 102, merged there by the merge that marks it.
    with logging_context(correlation_id="merge"), witness.transaction() as session:
        place = Place(PRJ_001, REVISION_102, AMENDMENT_2)
        load_merge(session, place, ("Avenant 2", None), Act(None, TODAY))
    assert courses(api, witness, realm) == expected("revisions_amendment_merged")


@pytest.mark.requirement("WF-REV-0070-A")
def test_the_amendment_2_abandoned_is_at_the_history_up_to_the_reference_as_the_example(
    api: ContractClient, witness: Database, realm: TestRealm
) -> None:
    # « un différentiel abandonné y figure jusqu'à la dernière révision marquée qui le portait »:
    # deleted from the 102, it is carried by the reference 101, its abandonment named, and the 102
    # names it abandoned, its last mention.
    with logging_context(correlation_id="abandonment"), witness.transaction() as session:
        counter = session.scalar(
            select(CostStructure.lock_version).where(CostStructure.id == AMENDMENT_2)
        )
        assert counter is not None
        place = Place(PRJ_001, REVISION_102, AMENDMENT_2)
        abandon_differential(session, place, counter, Writer(Act(None, TODAY), None))
    assert courses(api, witness, realm) == expected("revisions_amendment_abandoned")
