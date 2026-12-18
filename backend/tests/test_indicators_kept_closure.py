# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a marking keeps, closed by the review of US-1670/L2 (EP-10, "Les tests du back").

Three criteria the tests of ``test_indicators_marked_read`` and ``test_indicators_stored`` leave
open: the document kept of a revision marked without any actual cost carries the cost index as not
computable, as the computation gave it; the project that has no current revision reads, after an
import of actual costs, the indicators of the day changed and the documents kept of its last marked
revision whole; a revision marked that holds no document is refused its project indicators by name
as an offer's is (the decision of #3612). The project is the one of ``day_indicators_support``.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID

import day_indicators_support
import indicators_support
import pytest
from costs_support import load_import
from day_indicators_support import (
    dated,
    indicators,
    indicators_answer,
)
from indicators_support import ONE_DAY, document, kept, marked_now
from nodes_support import refusal
from planning_support import DAY
from projects_support import PROJECTS, Scene
from sqlalchemy import delete, text
from sqlalchemy.orm import Session

from waterfall.core.costs.interface import PROJECT
from waterfall.core.indicators.tables import RevisionIndicator
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from day_indicators_support import Priced
    from indicators_support import Clock
    from support import ContractClient

    from waterfall.worker.runner import Worker

OFFER: tuple[int, str, dict[str, Any]] = (409, "STATE_FORBIDS_OPERATION", {})

# The fixtures of the project under way, read by name: ``lot`` and ``project`` are given by
# ``day_indicators_support``, the others by ``indicators_support``.
api = indicators_support.api
clock = indicators_support.clock
import_services = indicators_support.import_services
lot = day_indicators_support.lot
project = day_indicators_support.project
stage = indicators_support.stage
worker = indicators_support.worker


def project_path(stage: Scene) -> str:
    """Give the address of the project of the stage."""
    return f"{PROJECTS}/{stage.project['project_id']}"


def named(revision_id: str) -> str:
    """Give the query that names a revision."""
    return f"?revision_id={revision_id}"


@pytest.mark.requirement("WF-IND-0010-A")
def test_a_revision_marked_without_actual_cost_keeps_the_cost_index_not_computable(
    api: ContractClient, stage: Scene, clock: Clock, project: Priced
) -> None:
    # « Un indice de coût sans coût réel est affiché non calculable. » (constaté par US-1660) Ici,
    # le document conservé porte l'enveloppe non calculable telle quelle : no line of actual cost,
    # earned value 400, the index has no value and says why; the document is read as kept.
    review = project.tree.revision["revision_id"]
    marked_now(stage, clock, project.tree.revision)
    expected = {
        "value": {"is_computable": False, "value": None, "reason": "no_actual_cost"},
        "zone": None,
    }
    held = document(stage.database, review, "project", PROJECT)
    assert held["actual_cost"] == "0.00"
    assert held["cost_index"] == expected
    found = indicators(api, stage, named(review))
    assert found["context"]["is_stored"] is True
    assert found["cost_index"] == expected


@pytest.mark.requirement("WF-IND-0010-A")
def test_an_import_of_actual_costs_changes_the_day_and_leaves_kept_those_of_the_last_marking(
    api: ContractClient, stage: Scene, worker: Worker, clock: Clock, project: Priced
) -> None:
    # « Sur un projet sans révision en cours, un import de coûts réels change les indicateurs au
    # jour courant et laisse inchangés ceux conservés de la dernière révision marquée. » The exit
    # that marks leaves the project completed with no current revision; every row kept of the
    # revision, whole, and the answer by name, are the same after an import applied; the indicators
    # of the day, without ``revision_id``, change.
    review = project.tree.revision["revision_id"]
    load_import(stage, UUID(stage.project["project_id"]), [dated("FA-1", None, "500.00", DAY)])
    counter = api.get(project_path(stage), headers=stage.manager.headers).json()["lock_version"]
    body = {
        "to_state": "completed",
        "confirmed": True,
        "lock_version": counter,
        "current_revision": {"action": "mark", "version_name": "Clôture", "description": "Fin"},
    }
    asked = api.post(f"{project_path(stage)}/exit", headers=stage.manager.headers, json=body)
    assert asked.status_code == 202, asked.text
    while worker.step():
        pass
    state = api.get(project_path(stage), headers=stage.manager.headers).json()
    assert (state["state"], state["current_revision_id"]) == ("completed", None)
    clock(utc_now().date() + 5 * ONE_DAY)
    rows_before = kept(stage.database, review)
    assert rows_before
    named_before = indicators(api, stage, named(review))
    day_before = indicators(api, stage)
    assert day_before["actual_cost"] == "500.00"
    load_import(stage, UUID(stage.project["project_id"]), [dated("FA-2", None, "250.00", DAY)])
    assert kept(stage.database, review) == rows_before
    assert indicators(api, stage, named(review)) == named_before
    assert named_before["actual_cost"] == "500.00"
    day_after = indicators(api, stage)
    assert day_after["actual_cost"] == "750.00"
    assert day_after["cost_index"] != day_before["cost_index"]


@pytest.mark.requirement("WF-DAT-0040-A")
def test_a_marked_revision_that_holds_no_document_is_refused_its_project_indicators_by_name(
    api: ContractClient, stage: Scene, clock: Clock, project: Priced
) -> None:
    # La décision de #3612 : a revision marked before the indicators were kept holds no row; named
    # on ``getProjectIndicators``, which has nothing to read it from and does not recompute it, it
    # is refused as an offer is, 409 ``STATE_FORBIDS_OPERATION`` without ``params``.
    review = project.tree.revision["revision_id"]
    marked_now(stage, clock, project.tree.revision)
    assert kept(stage.database, review)
    assert indicators(api, stage, named(review))["context"]["is_stored"] is True
    # The table refuses the deletion of a marked row (trigger): the owner lifts it for the test.
    with Session(stage.owner) as session, session.begin():
        session.execute(text("ALTER TABLE revision_indicator DISABLE TRIGGER USER"))
        session.execute(
            delete(RevisionIndicator).where(RevisionIndicator.revision_id == UUID(review))
        )
        session.execute(text("ALTER TABLE revision_indicator ENABLE TRIGGER USER"))
    assert not kept(stage.database, review)
    assert refusal(indicators_answer(api, stage, named(review))) == OFFER
