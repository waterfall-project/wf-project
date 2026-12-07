# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The portfolio follows the risks as the projects read them: an opportunity, a signed cost.

Story US-3130. The project costed at 1 000 of ``test_risk_occurred_cost``, with a task ``Option``
of 100 and a task ``Petite option`` of 50: an opportunity abandons the second (severity -50,
provision nought before it occurs), a risk beside it adds 200 (at 30 %, provision 60). The view of
the risks of the portfolio (``getPortfolioRisks``) reads them on the current day and at the date of
a marking, and the health of the control (``getPortfolioPilotHealth``) the risks not re-examined.
Every answer is validated against the contract (``ContractClient``).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import costing
from merges_support import client
from nodes_support import mark
from portfolio_listing_support import served
from projects_support import PROJECTS
from projects_support import scene as make_scene
from risks_support import Costed, Risks, costed
from test_portfolio_pilot_risks import RISKS_NOT_REVIEWED, imported
from test_risk_coverage_merged import occurred
from test_risk_occurred_cost import (
    abandoning_50,
    adding_200,
    declared,
    marked_and_followed,
    ready_for,
    reestimate,
    with_a_small_option,
)
from test_risk_severity import with_an_option

from waterfall.core.projects.interface import current_day
from waterfall.platform.database import utc_now
from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-3130")

AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
RISKS = "/api/v1/portfolio/risks"
D = Decimal


@pytest.fixture
def api(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
) -> ContractClient:
    """Give a client of the application that deposits its tasks in the queue of the test."""
    return client(contract, database, keycloak, realm_settings, queue)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the occurrences."""
    queue.prepare()
    return Worker(database, queue, {"risk_occurrence": occur}, "worker", AT_ONCE)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def project(api: ContractClient, stage: Scene) -> Costed:
    """Give the project costed at 1 000 holding ``Option`` at 100 and ``Petite option`` at 50."""
    made = costed(api, stage, costing(stage.database))
    with_an_option(made, "100.00")
    with_a_small_option(made)
    return made


def portfolio(api: ContractClient, stage: Scene, query: str = "") -> dict[str, Any]:
    """Read the risks of the portfolio as its reader does."""
    answer = api.get(f"{RISKS}{query}", headers=stage.reader.headers)
    assert answer.status_code == 200, answer.text
    body: dict[str, Any] = answer.json()
    return body


def in_progress(api: ContractClient, project: Costed) -> None:
    """Move the project In progress, which a code does."""
    path = f"{PROJECTS}/{project.project_id}"
    headers = project.stage.manager.headers
    counter = api.get(path, headers=headers).json()["lock_version"]
    done = api.patch(path, headers=headers, json={"code": "PRJ-3130", "lock_version": counter})
    assert (done.status_code, done.json()["state"]) == (200, "in_progress"), done.text


@pytest.mark.requirement("WF-PTF-0090-A")
def test_an_opportunity_is_counted_once_at_the_lowest_severity_level_with_a_provision_of_nought(
    api: ContractClient, project: Costed
) -> None:
    # [US-3130] « la matrice du portefeuille compte une opportunité une fois, au plus bas niveau de
    # gravité » ; « une opportunité compte pour une provision nulle dans le total des provisions
    # identifiées, et ne figure pas devant un risque de provision positive parmi les plus lourds » :
    # the opportunity of -50 (a share of -4.35 % of the 1 150 of the base) is in the first severity
    # column, in the cell of its probability (30 %); the risk of 200 at 30 % is 60 and the whole
    # total, and leads the heaviest, the opportunity after it at 0.
    risks = Risks(api, project)
    declared(risks, "Occasion", abandoning_50)
    declared(risks, "Retard", adding_200)
    marked_and_followed(api, risks)
    in_progress(api, project)
    body = portfolio(api, project.stage)
    assert body["identified_total"] == "60.00"
    assert [(each["label"], each["provision_amount"]) for each in body["heaviest"]] == [
        ("Retard", "60.00"),
        ("Occasion", "0.00"),
    ]
    points = {each["label"]: each for each in body["matrix"]["points"]}
    assert len(points) == 2
    assert points["Occasion"]["severity_amount"] == "-50.00"
    assert points["Occasion"]["severity_ratio"] == {
        "is_computable": True,
        "value": "-0.0435",
        "reason": None,
    }
    assert points["Occasion"]["provision_amount"] == "0.00"
    counted = [each for each in body["matrix"]["cells"] if each["count"]]
    assert sum(each["count"] for each in counted) == 2
    # The risk of 200 is 17 % of the base, the fourth level; the opportunity alone the first.
    assert {(each["severity_level"], each["count"]) for each in counted} == {(1, 1), (4, 1)}
    assert body["matrix"]["totals"]["identified"] == "60.00"
    assert body["matrix"]["totals"]["dismissed"] == "0.00"


@pytest.mark.requirement("WF-PTF-0090-A")
@pytest.mark.requirement("WF-RIS-0050-A")
def test_an_opportunity_realized_at_minus_50_improves_the_aggregated_variance_by_50(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # [US-3130] « la couverture agrégée somme les coûts à la survenance signés : une opportunité
    # réalisée de -50 dans un projet du périmètre améliore l'écart de couverture agrégé de 50 » :
    # the provision left of the risk, 60, held; once the opportunity occurs its cost is -50, and
    # the variance 60 - (60 - 50) instead of 60 - 60.
    risks = Risks(api, project)
    opportunity = declared(risks, "Occasion", abandoning_50)
    declared(risks, "Retard", adding_200)
    revisions = marked_and_followed(api, risks)
    in_progress(api, project)
    before = portfolio(api, project.stage)["coverage"]
    assert before["occurred_cost"] == "0.00"
    ready = ready_for(api, risks, opportunity, revisions)
    occurred(ready, worker)
    assert ready.read()["occurrence_cost"] == "-50.00"
    after = portfolio(api, project.stage)["coverage"]
    assert after["occurred_cost"] == "-50.00"
    assert D(after["coverage_variance"]) - D(before["coverage_variance"]) == D("50.00")


@pytest.mark.requirement("WF-DAT-0040-A")
def test_the_marking_keeps_the_signed_severity_and_cost_and_the_date_asked_reads_them_as_they_were(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # [US-3130] « les lectures que le portefeuille conserve au marquage d'une révision portent la
    # gravité et le coût à la survenance signés, et se relisent tels quels » : the opportunity
    # occurred, the revision marked; the date asked reads what the marking kept, the answer of the
    # day, with the cost of -50.
    risks = Risks(api, project)
    opportunity = declared(risks, "Occasion", abandoning_50)
    declared(risks, "Retard", adding_200)
    revisions = marked_and_followed(api, risks)
    in_progress(api, project)
    ready = ready_for(api, risks, opportunity, revisions)
    occurred(ready, worker)
    mark(project.stage, ready.revision, "v2.0")
    day = portfolio(api, project.stage)
    asked = portfolio(api, project.stage, f"?as_of={current_day(utc_now())}")
    assert asked == day
    assert asked["coverage"]["occurred_cost"] == "-50.00"
    assert asked["identified_total"] == "60.00"


@pytest.mark.requirement("WF-DAT-0040-A")
def test_the_marking_keeps_the_signed_severity_of_an_opportunity_not_yet_occurred(
    api: ContractClient, project: Costed
) -> None:
    # [US-3130] « les lectures que le portefeuille conserve au marquage d'une révision portent la
    # gravité signée, et se relisent telles quelles » : an occurred risk leaves the matrix, so the
    # opportunity is marked before it occurs; the date asked reads it at -50, a ratio of -0.0435,
    # not at a severity cut to nought.
    risks = Risks(api, project)
    opportunity = declared(risks, "Occasion", abandoning_50)
    declared(risks, "Retard", adding_200)
    revisions = marked_and_followed(api, risks)
    in_progress(api, project)
    ready = ready_for(api, risks, opportunity, revisions)
    mark(project.stage, ready.revision, "v2.0")
    day = portfolio(api, project.stage)
    asked = portfolio(api, project.stage, f"?as_of={current_day(utc_now())}")
    assert asked == day
    points = {each["label"]: each for each in asked["matrix"]["points"]}
    assert points["Occasion"]["severity_amount"] == "-50.00"
    assert points["Occasion"]["severity_ratio"] == {
        "is_computable": True,
        "value": "-0.0435",
        "reason": None,
    }


@pytest.mark.requirement("WF-PTF-0110-A")
def test_a_late_own_estimate_does_not_signal_the_project_while_its_last_review_is_in_the_period(
    api: ContractClient, project: Costed
) -> None:
    # [US-3130] « les projets dont un risque n'a pas été réexaminé depuis la date de la santé du
    # pilotage sont les mêmes qu'avant : un devis propre en retard n'y entre pas tant que le dernier
    # réexamen est dans la période » : the risk re-examined, then the main structure moves on, its
    # own estimate is late (the update is asked), and the marking that follows signals nothing; the
    # risk not re-examined in the revision marked after it is the one that does.
    risks = Risks(api, project)
    risk = declared(risks, "Retard", adding_200)
    revisions = marked_and_followed(api, risks)
    in_progress(api, project)
    ready = ready_for(api, risks, risk, revisions)
    risks.reviewed(ready.read())
    reestimate(ready, "Câble", "10.00")
    late = api.get(
        f"{ready.risks.base}/revisions/{ready.revision['revision_id']}/structures/"
        f"{ready.read()['structure_id']}/rebase",
        headers=risks.headers,
    )
    assert late.status_code == 200, late.text
    structures = api.get(
        f"{PROJECTS}/{project.project_id}/revisions/{ready.revision['revision_id']}/structures",
        headers=project.stage.manager.headers,
    )
    assert structures.status_code == 200, structures.text
    held = next(
        each
        for each in structures.json()
        if each["structure_id"] == str(ready.read()["structure_id"])
    )
    assert held["is_up_to_date"] is False
    imported(ready)
    mark(project.stage, ready.revision, "v2.0")
    body = served(api, project.stage.reader, "pilot-health", "")
    assert [each["code"] for each in body["signals"]] == []
    mark(project.stage, risks.revision(whole=True), "v3.0")
    again = served(api, project.stage.reader, "pilot-health", "")
    codes = [each["code"] for each in again["signals"]]
    assert RISKS_NOT_REVIEWED in codes
