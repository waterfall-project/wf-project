# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What an occurred risk costed, and what it costs today, through the service (US-3110, EP-30).

The cost at occurrence of a risk is its effect on the project the day it occurred: its severity
then, signed, frozen. What it costs today, presented beside it, is the share its occurrence froze —
its cost less the re-estimated amount of the lines it added —, augmented by the current re-estimated
amount of the lines that bear its trace (``occurred_reestimated_amount``, ``occurred_reestimated``
of the coverage); the lines it only modified have none. The coverage counts the cost signed, as it
is, and a marked revision keeps it as marked. The project is costed at 1 000, with a task
``Option`` of 100 in its main structure, which an own estimate modifies or abandons; each risk is
declared in the first revision, which is marked and designated, and occurs in the second. Every
answer is validated against the contract (``ContractClient``).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from amendments_support import on
from estimate_support import YEAR, Costing, Lines, costing
from history_support import delete
from merges_support import client
from nodes_support import mark
from occurrence_support import Occurring
from projects_support import PROJECTS, designate
from projects_support import scene as make_scene
from risks_support import Costed, Risks, costed, material
from test_amendments_base_counted import set_inflation
from test_risk_coverage_merged import in_current, line_named, occurred
from test_risk_severity import OPTION, added, labelled, with_an_option

from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from collections.abc import Callable

    from openapi_core import OpenAPI
    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-3110")

AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
SMALL = "Petite option"
# The figures of a coverage, in the order of the contract: the reserve, the provisions left, the
# cost of the occurred, their cost today, the variance.
Figures = tuple[str, str, str, str, str]
Revisions = tuple[dict[str, Any], dict[str, Any]]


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
    """Give the project costed at 1 000, its main structure holding ``Option`` at 100."""
    costs: Costing = costing(stage.database)
    costed_at = costed(api, stage, costs)
    with_an_option(costed_at, "100.00")
    return costed_at


def declared(risks: Risks, label: str, build: Callable[[Costed, Any], None]) -> dict[str, Any]:
    """Declare a risk at 30 % in the current revision, its own estimate written by ``build``."""
    risk = risks.declared("0.3", label)
    build(risks.project, on(risks.project.tree, risk["structure_id"]))
    return risk


def marked_and_followed(api: ContractClient, risks: Risks) -> Revisions:
    """Mark the revision, designate it the reference, open the next; give the two."""
    project = risks.project
    mark(project.stage, {"revision_id": str(project.revision_id)})
    path = f"{PROJECTS}/{project.project_id}/revisions/{project.revision_id}"
    first = api.get(path, headers=risks.headers).json()
    designate(api, project.stage, first)
    return first, risks.revision(whole=True)


def ready_for(
    api: ContractClient, risks: Risks, risk: dict[str, Any], revisions: Revisions
) -> Occurring:
    """Give a risk of the first revision as it stands in the second, ready to occur."""
    first, second = revisions
    read = risks.risk(risk, second["revision_id"])
    return Occurring(api, risks.project, risks, read, first, second)


def one_risk(
    api: ContractClient, project: Costed, build: Callable[[Costed, Any], None]
) -> Occurring:
    """Declare one risk by ``build``, mark and designate, and give it in the second revision."""
    risks = Risks(api, project)
    risk = declared(risks, "Aléa", build)
    return ready_for(api, risks, risk, marked_and_followed(api, risks))


def coverage_body(ready: Occurring, revision_id: object = None) -> dict[str, Any]:
    """Read the coverage of the project in a revision, the current one by default."""
    query = "" if revision_id is None else f"?revision_id={revision_id}"
    path = f"{PROJECTS}/{ready.project.project_id}/risks/coverage{query}"
    answer = ready.api.get(path, headers=ready.risks.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def figures(body: dict[str, Any]) -> Figures:
    """Give the five figures of a coverage."""
    return (
        body["reserve"],
        body["remaining_provisions"],
        body["occurred_cost"],
        body["occurred_reestimated"],
        body["coverage_variance"],
    )


def coverage(ready: Occurring, revision_id: object = None) -> Figures:
    """Give the five figures of the coverage of a revision."""
    return figures(coverage_body(ready, revision_id))


def remaining_coverage(ready: Occurring, revision_id: object = None) -> dict[str, Any]:
    """Read the ``coverage`` of the indicators of the remaining to commit."""
    query = "" if revision_id is None else f"?revision_id={revision_id}"
    path = f"{PROJECTS}/{ready.project.project_id}/remaining-indicators{query}"
    answer = ready.api.get(path, headers=ready.risks.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()["coverage"]


def register(ready: Occurring, revision_id: object = None) -> dict[str, Any]:
    """Read the register of the risks in a revision, the current one by default."""
    query = "" if revision_id is None else f"?revision_id={revision_id}"
    answer = ready.api.get(f"{ready.risks.base}/risks{query}", headers=ready.risks.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def today(ready: Occurring) -> str | None:
    """Read what the risk costs today, as the detail and the register give it, the same."""
    detail = ready.read()["occurred_reestimated_amount"]
    rows = register(ready)["items"]
    row = next(each for each in rows if each["risk_id"] == ready.risk["risk_id"])
    assert row["occurred_reestimated_amount"] == detail
    return detail


def reestimate(ready: Occurring, label: str, amount: str) -> None:
    """Re-estimate a line of the main structure of the current revision."""
    current = in_current(ready)
    current.lines.changed(line_named(current, label), unit_disbursement=amount)


def updated(ready: Occurring) -> None:
    """Bring the own estimate of the risk up to date with the main structure an occurrence moved."""
    held = ready.read()["structure_id"]
    path = f"{ready.risks.base}/revisions/{ready.revision['revision_id']}/structures/{held}/rebase"
    report = ready.api.get(path, headers=ready.risks.headers)
    assert report.status_code == 200, report.text
    found = report.json()
    sent = {
        "confirmed": True,
        "main_structure_lock_version": found["main_structure_lock_version"],
        "structure_lock_version": found["structure_lock_version"],
    }
    answer = ready.api.post(path, headers=ready.risks.headers, json=sent)
    assert answer.status_code == 200, answer.text


def own_line(ready: Occurring, label: str) -> dict[str, Any]:
    """Read a line of the own estimate of the risk in the current revision by its label."""
    return next(
        each
        for each in ready.own()
        if each["kind"] == "estimate_line" and each["estimate_line"]["label"] == label
    )


def adding_300_abandoning_100(project: Costed, own: Any) -> None:
    """Write an own estimate that adds a line of 300 and abandons ``Option`` of 100."""
    added(project, own, "Ajout", "300.00")
    answer = delete(own, labelled(own)[OPTION], project.stage.manager)
    assert answer.status_code == 200, answer.text


def adding_150_modifying_100(project: Costed, own: Any) -> None:
    """Write an own estimate that adds a line of 150 and carries ``Câble`` from 100 to 200."""
    added(project, own, "Ajout", "150.00")
    Lines(own).changed(labelled(own)["Câble"], unit_disbursement="200.00")


def adding_1000_in_the_next_year(project: Costed, own: Any) -> None:
    """Write an own estimate that adds a line of 1 000 under a task scheduled in the next year."""
    task = own.made(
        "Ajout",
        task={
            "scheduling_mode": "manual",
            "start": {"date": f"{YEAR + 1}-01-05"},
            "finish": {"date": f"{YEAR + 1}-01-15"},
        },
    )
    Lines(own).made(task, **material(project.costs, "Ajout 0", "1000.00"))


def adding_200(project: Costed, own: Any) -> None:
    """Write an own estimate that adds two lines of 120 and 80."""
    added(project, own, "Ajout", "120.00", "80.00")


def abandoning_50(project: Costed, own: Any) -> None:
    """Write an own estimate that only abandons ``Petite option`` of 50: an opportunity."""
    answer = delete(own, labelled(own)[SMALL], project.stage.manager)
    assert answer.status_code == 200, answer.text


def with_a_small_option(project: Costed) -> None:
    """Add to the main structure a task of one line of 50."""
    task = project.tree.made(SMALL)
    project.lines.made(task, **material(project.costs, "Fil", "50.00"))


@pytest.mark.requirement("WF-RIS-0050-A")
def test_a_risk_that_abandons_a_task_of_100_and_adds_a_line_of_300_costs_200_at_its_occurrence(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Un risque survenu qui abandonne une tâche de 100 et ajoute une ligne de 300 a un coût à la
    # survenance de 200. » The line it adds, 300, holds more than its cost: the share it freezes is
    # -100, which the line brings back to 200 beside the cost.
    ready = one_risk(api, project, adding_300_abandoning_100)
    occurred(ready, worker)
    risk = ready.read()
    assert (risk["state"], risk["occurrence_cost"], risk["severity"]) == (
        "occurred",
        "200.00",
        "200.00",
    )
    assert today(ready) == "200.00"
    assert coverage(ready) == ("60.00", "0.00", "200.00", "200.00", "-140.00")


@pytest.mark.requirement("WF-RIS-0050-A")
def test_a_risk_at_250_of_150_added_and_100_modified_presents_250_and_follows_only_the_added(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Un risque survenu à 250, dont 150 de lignes ajoutées et 100 de lignes modifiées, présente
    # 250 en regard de 250 ; la réestimation à 200 des lignes ajoutées présente 300, et celle des
    # lignes modifiées ne change pas ce montant. »
    ready = one_risk(api, project, adding_150_modifying_100)
    occurred(ready, worker)
    assert ready.read()["occurrence_cost"] == "250.00"
    assert today(ready) == "250.00"
    assert coverage(ready)[2:] == ("250.00", "250.00", "-175.00")
    reestimate(ready, "Ajout 0", "200.00")
    assert today(ready) == "300.00"
    assert coverage(ready)[2:] == ("250.00", "300.00", "-175.00")
    reestimate(ready, "Câble", "500.00")
    assert today(ready) == "300.00"
    assert coverage(ready)[2:] == ("250.00", "300.00", "-175.00")


@pytest.mark.requirement("WF-RIS-0050-A")
def test_an_opportunity_of_minus_50_that_occurs_lowers_the_cost_of_the_occurred_and_the_variance(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Sur un projet de réserve 60 dont un risque est survenu à 250, la survenance d'une
    # opportunité de -50 porte le coût des survenus à 200 et l'écart de couverture de -190 à -140. »
    # The risk of 250 adds 120 and 80, the line of 120 re-estimated to 170 before it occurs.
    with_a_small_option(project)
    risks = Risks(api, project)
    risk = declared(risks, "Retard", adding_200)
    opportunity = declared(risks, "Occasion", abandoning_50)
    revisions = marked_and_followed(api, risks)
    ready = ready_for(api, risks, risk, revisions)
    line = own_line(ready, "Ajout 0")
    risks.repriced(ready.risk, revisions[1]["revision_id"], line, "170.00")
    occurred(ready, worker)
    assert coverage(ready) == ("60.00", "0.00", "250.00", "250.00", "-190.00")
    other = ready_for(api, risks, opportunity, revisions)
    updated(other)
    assert other.read()["severity"] == "-50.00"
    occurred(other, worker)
    assert other.read()["occurrence_cost"] == "-50.00"
    assert coverage(ready) == ("60.00", "0.00", "200.00", "200.00", "-140.00")
    assert today(other) == "-50.00"


@pytest.mark.requirement("WF-RIS-0050-A")
def test_the_cost_at_occurrence_is_frozen_and_the_abandon_of_its_revision_erases_it(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # Propre à l'US : the cost at occurrence is the severity recorded when the risk occurred; no
    # re-estimation, no completion of its tasks, no change of the risk moves it, and abandoning the
    # revision where it occurred gives the risk back identified, with no cost (WF-RIS-0020).
    ready = one_risk(api, project, adding_150_modifying_100)
    occurred(ready, worker)
    assert ready.read()["occurrence_cost"] == "250.00"
    reestimate(ready, "Ajout 0", "400.00")
    reestimate(ready, "Câble", "10.00")
    assert ready.read()["occurrence_cost"] == "250.00"
    assert coverage(ready)[2] == "250.00"
    path = f"{ready.risks.base}/revisions/{ready.revision['revision_id']}"
    revision = ready.api.get(path, headers=ready.risks.headers).json()
    ready.risks.abandon(revision)
    back = ready.risks.risk(ready.risk)
    assert (back["state"], back["occurrence_cost"]) == ("identified", None)
    assert back["occurred_reestimated_amount"] is None


@pytest.mark.requirement("WF-RIS-0050-A")
def test_the_coverage_the_remaining_and_the_register_give_the_same_figures_beside_what_it_costs(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # Propre à l'US: the coverage of the project, that of the indicators of the remaining and the
    # reserve of the register are the same; the variance is the reserve less the provisions left and
    # the cost of the occurred, and beside it what the occurred cost today.
    risks = Risks(api, project)
    kept = declared(risks, "Aléa", adding_150_modifying_100)
    other = risks.declared("0.1", "Panne")
    risks.costed_at(other, project.revision_id, "400.00")
    revisions = marked_and_followed(api, risks)
    ready = ready_for(api, risks, kept, revisions)
    occurred(ready, worker)
    reestimate(ready, "Ajout 0", "200.00")
    body = coverage_body(ready)
    assert figures(body) == ("115.00", "40.00", "250.00", "300.00", "-175.00")
    assert Decimal(body["coverage_variance"]) == Decimal(body["reserve"]) - (
        Decimal(body["remaining_provisions"]) + Decimal(body["occurred_cost"])
    )
    assert figures(remaining_coverage(ready)) == figures(body)
    assert register(ready)["totals"]["reserve"] == body["reserve"]
    # ``occurred`` of the totals is the share of provision the risk held in the reference (30 % of
    # 250), not its cost at occurrence; with the 40 left it makes the reserve.
    totals = register(ready)["totals"]
    assert (totals["identified"], totals["occurred"]) == ("40.00", "75.00")
    assert totals["total"] == totals["reserve"]


@pytest.mark.requirement("WF-DAT-0040-A")
@pytest.mark.requirement("WF-RIS-0050-A")
def test_a_marked_revision_keeps_the_signed_cost_of_an_opportunity_and_its_figures_as_marked(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # Propre à l'US : the coverage of a revision marked is kept as it was at its marking, the cost
    # at occurrence signed with it, read again as it was whatever revision follows.
    with_a_small_option(project)
    risks = Risks(api, project)
    risk = declared(risks, "Occasion", abandoning_50)
    other = declared(risks, "Aléa", adding_150_modifying_100)
    revisions = marked_and_followed(api, risks)
    ready = ready_for(api, risks, risk, revisions)
    occurred(ready, worker)
    assert coverage(ready)[2] == "-50.00"
    follower = ready_for(api, risks, other, revisions)
    updated(follower)
    occurred(follower, worker)
    before = coverage(ready)
    assert before[2] == "200.00"
    mark(project.stage, {"revision_id": revisions[1]["revision_id"]}, label="v2.0")
    marked = coverage_body(ready, revisions[1]["revision_id"])
    assert marked["context"]["is_stored"] is True
    assert figures(marked)[2:4] == before[2:4]
    following = ready.risks.revision()
    kept = coverage_body(ready, revisions[1]["revision_id"])
    assert figures(kept) == figures(marked)
    assert figures(remaining_coverage(ready, revisions[1]["revision_id"])) == figures(marked)
    assert coverage(ready, following["revision_id"])[2:4] == before[2:4]


@pytest.mark.requirement("WF-RIS-0050-A")
def test_a_line_added_in_the_next_year_at_3_percent_is_followed_with_its_inflation_both_ways(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Inflation incluse » : the share the occurrence freezes (the cost less the re-estimated sum
    # of the lines it added) and what the lines give back when read (their re-estimated amount) are
    # of the same amount, the inflation of the year of the line in both; what the risk costs today
    # is then its cost at occurrence, and the variance counts that cost.
    set_inflation(api, project.stage, "0.03")
    ready = one_risk(api, project, adding_1000_in_the_next_year)
    occurred(ready, worker)
    cost = ready.read()["occurrence_cost"]
    added_line = line_named(in_current(ready), "Ajout 0")
    assert added_line["estimate_line"]["reestimated_amount"] == "1030.00"
    assert cost == "1030.00"
    assert today(ready) == cost
    body = coverage_body(ready)
    assert body["occurred_cost"] == cost
    assert body["occurred_reestimated"] == cost
    assert Decimal(body["coverage_variance"]) == Decimal(body["reserve"]) - (
        Decimal(body["remaining_provisions"]) + Decimal(cost)
    )
    reestimate(ready, "Ajout 0", "2000.00")
    assert today(ready) == "2060.00"
    assert coverage_body(ready)["occurred_reestimated"] == "2060.00"
    assert coverage_body(ready)["occurred_cost"] == cost
