# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The earned value in front of an occurrence that completes or reopens tasks (US-3120).

``getEarnedValueCurves`` marks the occurrence of a risk by a step, dated, signed and attributed to
it (WF-IND-0140-A); the earned value counts the budgeted amount of a task it abandons
(WF-IND-0030-A), the indices read before and after differ by what the step brings, the markings keep
the step with the curves, and the cache serves no entry from before an occurrence. The fabric is
that of ``test_risk_occurrence_merge``: ``Réalisation`` (400) abandoned, ``Étude`` (600) reopened
when completed, ``Renfort`` added under ``Étude`` at a budgeted amount of nought. Every answer is
checked against the contract (``ContractClient``), the readings of the day served from the cache.
"""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from curves_support import EARNED_VALUE_CURVES, curve, series
from day_indicators_support import indicators, material, subproject
from fastapi.testclient import TestClient
from indicators_support import clock_setter, marked
from merges_support import AT_ONCE, costed_project
from nodes_support import set_progress
from own_estimates_support import MODIFIED, risk_differential
from projects_support import PROJECTS
from risk_own_estimate_support import rebased, reestimated
from risks_support import MAKING, STUDY, Risks
from sqlalchemy import select, update
from support import ContractClient, nowhere
from test_risk_occurrence_merge import evaluation, lineage, occurred

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.costs.interface import PROJECT, UNASSIGNED
from waterfall.core.estimate.lining import IndicatorLine
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.indicators.caching import day_key
from waterfall.core.indicators.curving import (
    CurveReading,
    CurveSources,
    OccurrenceMark,
    earned_value_curves_document,
    occurrence_marks,
)
from waterfall.core.indicators.interface import IndicatorsReading, day_reading
from waterfall.core.indicators.shaping import Context
from waterfall.core.planning.tables import Node
from waterfall.core.projects.interface import subproject_ids
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.interface import open_revision_by_task
from waterfall.core.risks.stepping import OccurrenceStep
from waterfall.core.risks.tables import RiskEvaluation, RiskReview
from waterfall.platform.audit import Act
from waterfall.platform.cache import PREFIX, IndicatorsCache
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.worker.occurrence import occur
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from openapi_core import OpenAPI
    from own_estimates_support import RiskDifferential
    from realm import TestRealm
    from risks_support import Costed
    from sqlalchemy import Engine
    from support import ContractClient as Client

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

pytestmark = pytest.mark.story("US-3120")

D = Decimal
DAY = date(2026, 3, 2)
COMPLETED = "completed"
# The validity of an entry of the cache in these tests, in seconds.
TTL = 300
ONE_DAY = timedelta(days=1)


@pytest.fixture
def cache(queue: TaskQueue) -> Iterator[IndicatorsCache]:
    """Give the cache of the indicators beside the queue of the test; its entries deleted after."""
    opened = IndicatorsCache.of(queue, TTL)
    yield opened
    held = cast("Any", queue.client)
    for key in held.scan_iter(match=f"{PREFIX}*"):
        held.delete(key)
    opened.close()


@pytest.fixture
def administration(keycloak: Keycloak, realm_settings: ServiceSettings) -> KeycloakAdmin:
    """Give the client of the administration of Keycloak of the test."""
    return KeycloakAdmin(keycloak, realm_settings)


@pytest.fixture
def services(
    database: Database,
    administration: KeycloakAdmin,
    keycloak: Keycloak,
    queue: TaskQueue,
    cache: IndicatorsCache,
) -> Services:
    """Give the services of the application: its queue for the tasks, its cache for the day."""
    return Services(database, keycloak, administration, queue, nowhere()[1], None, cache)


@pytest.fixture
def api(contract: OpenAPI, services: Services) -> ContractClient:
    """Give a client of the application: its tasks in the queue, its readings in the cache."""
    app = create_app(services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def project(api: Client, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give the project costed at 1 000, In progress, its current revision its reference."""
    found = costed_project(api, owner, database, realm)
    with found.stage.owner.begin() as connection:
        connection.execute(
            update(Project).values(reference_revision_id=found.revision_id, state="in_progress")
        )
    return found


@pytest.fixture
def risk(project: Costed) -> RiskDifferential:
    """Give the risk whose own estimate designates, up to date, in the current revision."""
    return risk_differential(project)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the occurrences."""
    queue.prepare()
    return Worker(database, queue, {"risk_occurrence": occur}, "worker", AT_ONCE)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Callable[[date], datetime]:
    """Give the means to set the day the routes of the indicators read as today."""
    return clock_setter(monkeypatch)


def steps_of(api: Client, risk: RiskDifferential, query: str = "") -> list[dict[str, Any]]:
    """Read the steps of the earned value curves of the project of a risk."""
    return curve(api, risk.project.stage, EARNED_VALUE_CURVES, query)["steps"]


def occurrence_day(risk: RiskDifferential) -> str:
    """Read the day of the review of occurrence of a risk, as the contract writes it."""
    with risk.project.stage.database.transaction() as session:
        return (
            session.scalars(
                select(RiskReview.reviewed_on).where(
                    RiskReview.risk_id == risk.risk_id, RiskReview.state == "occurred"
                )
            )
            .one()
            .isoformat()
        )


def completing(risk: RiskDifferential, *labels: str) -> None:
    """Complete tasks of the current revision, around the service, before the occurrence."""
    for label in labels:
        stage = risk.project.stage
        set_progress(stage, str(risk.project.tasks[label]), COMPLETED, DAY)


@pytest.mark.requirement("WF-IND-0030-A")
def test_a_task_a_risk_abandons_contributes_its_budgeted_amount_to_the_earned_value_on_the_day(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # « Une tâche budgétée à 100 qu'un risque survenu abandonne contribue pour 100 à la valeur
    # acquise à la date de la survenance. » « Réalisation », budgeted at 400, is abandoned by the
    # risk: the earned value, nought before, is 400 after, on the day of the occurrence, the line
    # the occurrence adds earning nothing.
    stage = risk.project.stage
    assert indicators(api, stage)["earned_value"] == "0.00"
    assert occurred(api, risk, worker)["status"] == "succeeded"
    assert indicators(api, stage)["earned_value"] == "400.00"
    earned = series(curve(api, stage, EARNED_VALUE_CURVES), "earned_value")
    assert earned[-1] == (occurrence_day(risk), "400.00")


@pytest.mark.requirement("WF-IND-0030-A")
def test_the_earned_value_equals_the_reference_budget_once_every_task_is_completed(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # « La valeur acquise d'un projet dont toutes les tâches sont terminées égale son budget de
    # référence ; les tâches issues d'un risque survenu n'y contribuent pas. » A risk that
    # abandons « Réalisation » (400) and adds « Renfort » (500 re-estimated, budgeted nought):
    # « Étude » (600) completed after it, every task is completed, the earned value is the 1 000
    # of the reference budget, the 400 abandoned acquired and the line added nothing.
    stage = risk.project.stage
    assert occurred(api, risk, worker)["status"] == "succeeded"
    completing(risk, STUDY)
    found = indicators(api, stage)
    assert (found["earned_value"], found["reference_budget"]) == ("1000.00", "1000.00")


@pytest.mark.requirement("WF-IND-0140-A")
def test_the_occurrence_that_abandons_a_task_makes_a_step_dated_signed_and_attributed_to_it(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # « Après la survenance, le 20 du mois, d'un risque qui abandonne une tâche budgétée à 100, la
    # courbe de valeur acquise porte au point de ce mois une marche de 100, datée du 20 et
    # attribuée à la survenance. » « Réalisation », 400, abandoned: the step is of 400, dated the
    # day of the occurrence, with its cause, the risk and its label; the series carries the 400 at
    # the point of the month, and gains no point for the step.
    stage = risk.project.stage
    before = series(curve(api, stage, EARNED_VALUE_CURVES), "earned_value")
    assert occurred(api, risk, worker)["status"] == "succeeded"
    body = curve(api, stage, EARNED_VALUE_CURVES)
    assert body["steps"] == [
        {
            "date": occurrence_day(risk),
            "amount": "400.00",
            "cause": "risk_occurrence",
            "risk_id": str(risk.risk_id),
            "risk_label": "Sol instable",
        }
    ]
    earned = series(body, "earned_value")
    assert earned[-1] == (body["steps"][0]["date"], "400.00")
    assert len(earned) == len(before), "the step adds no point to the series"


@pytest.mark.requirement("WF-IND-0140-A")
def test_the_occurrence_that_reopens_a_completed_task_makes_a_negative_step(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # « La survenance d'un risque qui rouvre une tâche terminée budgétée à 60 porte une marche de
    # -60. » « Étude », 600, completed, is reopened by the line the risk modifies; « Réalisation »
    # being completed too, nothing is completed by the occurrence: the step is of -600, and the
    # series falls back from 1 000 to 400.
    stage = risk.project.stage
    completing(risk, STUDY, MAKING)
    assert indicators(api, stage)["earned_value"] == "1000.00"
    assert occurred(api, risk, worker)["status"] == "succeeded"
    steps = steps_of(api, risk)
    assert [(each["amount"], each["cause"]) for each in steps] == [("-600.00", "risk_occurrence")]
    assert indicators(api, stage)["earned_value"] == "400.00"


@pytest.mark.requirement("WF-IND-0140-A")
def test_an_occurrence_that_completes_and_reopens_no_task_makes_no_step(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # « Une survenance qui ne termine ni ne rouvre aucune tâche ne porte aucune marche. »
    # « Réalisation » is completed before the occurrence and « Étude » is not: the risk completes
    # nothing and reopens nothing; it writes no earned value, and the curves no step.
    completing(risk, MAKING)
    assert occurred(api, risk, worker)["status"] == "succeeded"
    assert steps_of(api, risk) == []
    with risk.project.stage.database.transaction() as session:
        held = session.scalars(
            select(RiskEvaluation).where(RiskEvaluation.risk_id == risk.risk_id)
        ).one()
        assert (held.state, held.occurrence_earned_value) == ("occurred", None)


def reading_of(*marks: OccurrenceMark) -> CurveReading:
    """Give the reading of a scope drawn at a day, nothing but the occurrences given."""
    return CurveReading(date(2026, 6, 20), (), (), [], [], occurrences=marks)


@pytest.mark.requirement("WF-IND-0140-A")
def test_an_occurrence_that_completes_and_reopens_the_same_amount_makes_a_step_of_nought() -> None:
    # The decision of the author of #4630: an occurrence that completes and reopens tasks carries a
    # step even when it nets nought, where one that does neither carries none.
    day = date(2026, 6, 20)
    risk_id = UUID(int=7)
    context = Context(
        UUID(int=1), "draft", datetime(2026, 6, 20, 9, tzinfo=UTC), PROJECT, is_stored=False
    )
    written = earned_value_curves_document(
        reading_of(OccurrenceMark(risk_id, "Retard", day, D("0.00"))), context
    )
    assert written["steps"] == [
        {
            "date": "2026-06-20",
            "amount": "0.00",
            "cause": "risk_occurrence",
            "risk_id": str(risk_id),
            "risk_label": "Retard",
        }
    ]
    assert earned_value_curves_document(reading_of(), replace(context))["steps"] == []


@pytest.mark.requirement("WF-IND-0140-A")
def test_a_scope_counts_the_step_of_what_changes_in_it_none_if_nothing_does(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # The contract: restricted to a scope, a step counts what changes in the scope. The two tasks
    # bear their lines outside any subproject: the lines of the project alone have the 400 of
    # « Réalisation », a subproject of the project none, no step.
    stage = risk.project.stage
    lot = subproject(api, stage, "10001", "Lot 10001")
    assert occurred(api, risk, worker)["status"] == "succeeded"
    amounts = {
        each: [step["amount"] for step in steps_of(api, risk, f"?scope={each}")]
        for each in (PROJECT, UNASSIGNED, lot)
    }
    assert amounts == {PROJECT: ["400.00"], UNASSIGNED: ["400.00"], lot: []}


@pytest.mark.requirement("WF-IND-0140-A")
def test_an_occurrence_writes_the_earned_value_it_brought_by_task_and_the_sum_is_the_total(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # The decision of the author of 2026-12-05 (#4579): the evaluation keeps, by lineage, the signed
    # budgeted amount of each task completed (« Réalisation », +400) and reopened (« Étude », -600);
    # ``occurrence_earned_value`` is their sum, -200.
    completing(risk, STUDY)
    assert occurred(api, risk, worker)["status"] == "succeeded"
    held = evaluation(risk)
    project = risk.project
    assert held.occurrence_tasks is not None
    assert {lineage_id: D(amount) for lineage_id, amount in held.occurrence_tasks.items()} == {
        lineage(project, project.tasks[MAKING]): D("400.00"),
        lineage(project, project.tasks[STUDY]): D("-600.00"),
    }
    assert held.occurrence_earned_value == sum(map(D, held.occurrence_tasks.values())) == D(-200)


@pytest.mark.requirement("WF-IND-0140-A")
def test_a_scope_counts_the_signed_amount_of_the_tasks_it_holds_the_reopened_ones_included(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # The contract: restricted to a scope, a step counts what changes in the scope. The lines of
    # the two tasks are outside any subproject: the step of the project, -200 (400 completed, 600
    # reopened), is that of the lines without subproject; a subproject has none.
    stage = risk.project.stage
    lot = subproject(api, stage, "10001", "Lot 10001")
    completing(risk, STUDY)
    assert occurred(api, risk, worker)["status"] == "succeeded"
    amounts = {
        each: [step["amount"] for step in steps_of(api, risk, f"?scope={each}")]
        for each in (PROJECT, UNASSIGNED, lot)
    }
    assert amounts == {PROJECT: ["-200.00"], UNASSIGNED: ["-200.00"], lot: []}


def split_in_two(
    api: Client, found: Costed, task: str, second: str
) -> tuple[RiskDifferential, str, str]:
    """Give the risk of a project whose task bears its lines in two subprojects.

    The line of the task is borne by the subproject A at its amount, a second line of ``second`` by
    the subproject B, both in the revision that is the reference; give the risk, A and B.
    """
    stage = found.stage
    first, other = (
        subproject(api, stage, "10001", "Lot A"),
        subproject(api, stage, "10002", "Lot B"),
    )
    with found.stage.owner.begin() as connection:
        connection.execute(
            update(EstimateLine)
            .where(
                EstimateLine.node_id.in_(select(Node.id).where(Node.parent_id == found.tasks[task]))
            )
            .values(subproject_id=UUID(first))
        )
    found.lines.made(str(found.tasks[task]), **material(found.costs, "Appoint", second, other))
    with found.stage.owner.begin() as connection:
        connection.execute(
            update(Project).values(reference_revision_id=found.revision_id, state="in_progress")
        )
    return risk_differential(found), first, other


def earned_at_end(api: Client, risk: RiskDifferential, scope: str) -> D:
    """Read the last point of the earned value of a scope, nought for a scope without a point."""
    points = series(
        curve(api, risk.project.stage, EARNED_VALUE_CURVES, f"?scope={scope}"), "earned_value"
    )
    return D(points[-1][1]) if points else D(0)


@pytest.mark.requirement("WF-IND-0140-A")
def test_a_task_with_lines_in_two_subprojects_steps_in_each_by_its_own_lines(
    api: Client, owner: Engine, database: Database, realm: TestRealm, worker: Worker
) -> None:
    # The contract: a step counts what changes in the scope. « Réalisation » bears 400 in the
    # subproject A and 100 in B; the risk abandons it: +400 in A, +100 in B, +500 in the project,
    # where each series jumps by the same amount.
    risk, first, other = split_in_two(
        api, costed_project(api, owner, database, realm), MAKING, "100.00"
    )
    scopes = (PROJECT, first, other)
    before = {each: earned_at_end(api, risk, each) for each in scopes}
    assert occurred(api, risk, worker)["status"] == "succeeded"
    amounts = {
        each: [step["amount"] for step in steps_of(api, risk, f"?scope={each}")] for each in scopes
    }
    assert amounts == {PROJECT: ["500.00"], first: ["400.00"], other: ["100.00"]}
    for each in scopes:
        assert earned_at_end(api, risk, each) - before[each] == D(amounts[each][0])


@pytest.mark.requirement("WF-IND-0140-A")
def test_a_task_reopened_with_lines_in_two_subprojects_steps_down_in_each_by_its_own_lines(
    api: Client, owner: Engine, database: Database, realm: TestRealm, worker: Worker
) -> None:
    # « Étude » bears 600 in the subproject A and 200 in B, completed, and the risk modifies it:
    # it is reopened, -600 in A, -200 in B; « Réalisation », 400 without subproject, is completed:
    # the project steps by -400, the scope of the lines without subproject by +400.
    risk, first, other = split_in_two(
        api, costed_project(api, owner, database, realm), STUDY, "200.00"
    )
    completing(risk, STUDY)
    scopes = (PROJECT, first, other)
    before = {each: earned_at_end(api, risk, each) for each in scopes}
    assert before == {PROJECT: D(800), first: D(600), other: D(200)}
    assert occurred(api, risk, worker)["status"] == "succeeded"
    amounts = {
        each: [step["amount"] for step in steps_of(api, risk, f"?scope={each}")] for each in scopes
    }
    assert amounts == {PROJECT: ["-400.00"], first: ["-600.00"], other: ["-200.00"]}
    assert [step["amount"] for step in steps_of(api, risk, f"?scope={UNASSIGNED}")] == ["400.00"]
    for each in scopes:
        assert earned_at_end(api, risk, each) - before[each] == D(amounts[each][0])


def change_lines(risk: RiskDifferential, task: str, **values: Any) -> None:
    """Change the lines of a task in the reference revision, around the service, after the fact."""
    found = risk.project
    with found.stage.owner.begin() as connection:
        lines = select(Node.id).where(Node.parent_id == found.tasks[task])
        connection.execute(
            update(EstimateLine).where(EstimateLine.node_id.in_(lines)).values(**values)
        )


@pytest.mark.requirement("WF-IND-0140-A")
def test_an_occurrence_that_completes_and_reopens_tasks_for_a_net_of_nought_steps_nowhere(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # « Étude » and « Réalisation » bear 400 each, in a subproject: the risk abandons the second
    # (+400) and reopens the first, completed (-400); the net of the occurrence is nought. The
    # project keeps its step of nought (#4630), the subproject none, and no series jumps.
    lot = subproject(api, risk.project.stage, "10001", "Lot 10001")
    change_lines(
        risk, STUDY, reestimated_amount="400.00", budgeted_amount="400.00", subproject_id=UUID(lot)
    )
    change_lines(risk, MAKING, subproject_id=UUID(lot))
    # The line the risk modifies, in its own estimate, bears the subproject: the merge keeps it.
    with risk.project.stage.owner.begin() as connection:
        connection.execute(
            update(EstimateLine)
            .where(EstimateLine.node_id == risk.nodes[MODIFIED[0]])
            .values(subproject_id=UUID(lot))
        )
    completing(risk, STUDY)
    scopes = (PROJECT, lot)
    before = {each: earned_at_end(api, risk, each) for each in scopes}
    assert before == {PROJECT: D(400), lot: D(400)}
    assert occurred(api, risk, worker)["status"] == "succeeded"
    assert evaluation(risk).occurrence_earned_value == D(0)
    amounts = {
        each: [step["amount"] for step in steps_of(api, risk, f"?scope={each}")] for each in scopes
    }
    assert amounts == {PROJECT: ["0.00"], lot: []}
    for each in scopes:
        assert earned_at_end(api, risk, each) == before[each]


@pytest.mark.requirement("WF-IND-0140-A")
def test_a_reference_changed_after_the_occurrence_moves_the_step_of_the_project_as_of_each_scope(
    api: Client, owner: Engine, database: Database, realm: TestRealm, worker: Worker
) -> None:
    # #5751, option A: « Réalisation » bears 400 in the subproject A and 100 in B, the risk
    # abandons it. The reference then fixes the line of A at 450: the project, as each subproject,
    # reads its step at the budgeted amount of the lines of reference (550, 450, 100), each step is
    # the jump of its own series, and the steps of the subprojects add up to that of the project.
    risk, first, other = split_in_two(
        api, costed_project(api, owner, database, realm), MAKING, "100.00"
    )
    scopes = (PROJECT, first, other)
    before = {each: earned_at_end(api, risk, each) for each in scopes}
    assert occurred(api, risk, worker)["status"] == "succeeded"
    assert evaluation(risk).occurrence_earned_value == D(500)
    with risk.project.stage.owner.begin() as connection:
        connection.execute(
            update(EstimateLine)
            .where(
                EstimateLine.node_id.in_(
                    select(Node.id).where(Node.parent_id == risk.project.tasks[MAKING])
                ),
                EstimateLine.subproject_id == UUID(first),
            )
            .values(reestimated_amount="450.00", budgeted_amount="450.00")
        )
    amounts = {
        each: [step["amount"] for step in steps_of(api, risk, f"?scope={each}")] for each in scopes
    }
    assert amounts == {PROJECT: ["550.00"], first: ["450.00"], other: ["100.00"]}
    assert D(amounts[first][0]) + D(amounts[other][0]) == D(amounts[PROJECT][0])
    for each in scopes:
        assert earned_at_end(api, risk, each) - before[each] == D(amounts[each][0])


@pytest.mark.requirement("WF-IND-0140-A")
def test_an_occurrence_written_without_its_detail_gives_a_step_to_the_project_alone(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # An evaluation without ``occurrence_tasks`` (null) cannot say what changes in a scope: its step
    # is that of the project, none in the scope of the lines without subproject.
    assert occurred(api, risk, worker)["status"] == "succeeded"
    with risk.project.stage.owner.begin() as connection:
        connection.execute(update(RiskEvaluation).values(occurrence_tasks=None))
    assert [each["amount"] for each in steps_of(api, risk)] == ["400.00"]
    assert steps_of(api, risk, f"?scope={UNASSIGNED}") == []


def line_of(lineage_id: UUID, amount: str) -> IndicatorLine:
    """Give a line of a task, of the lineage and the budgeted amount, outside any subproject."""
    return IndicatorLine(
        UUID(int=lineage_id.int + 1),
        UUID(int=lineage_id.int + 2),
        lineage_id,
        None,
        None,
        D(amount),
        D(amount),
        0,
        cast("Any", None),
    )


@pytest.mark.requirement("WF-IND-0140-A")
def test_two_occurrences_of_one_day_keep_each_its_step_and_a_task_done_otherwise_none() -> None:
    # The mineur of the tour 1 (#4579): two risks occurred the same day each carry their step, each
    # for its own tasks; a task completed the same day by another means is counted in no step.
    day = date(2026, 6, 20)
    first, second, other = (UUID(int=each * 16) for each in (1, 2, 3))
    lines = (line_of(first, "100.00"), line_of(second, "70.00"), line_of(other, "30.00"))
    sources = CurveSources(
        lines,
        lines,
        {},
        {first: day, second: day, other: day},
        occurrences=(
            OccurrenceStep(UUID(int=11), "Un", day, D("100.00"), {first: D("100.00")}),
            OccurrenceStep(UUID(int=12), "Deux", day, D("-70.00"), {second: D("-70.00")}),
        ),
    )
    held = tuple(lines)
    assert [
        (each.label, each.amount) for each in occurrence_marks(sources, held, day, UNASSIGNED)
    ] == [("Un", D("100.00")), ("Deux", D("-70.00"))]
    assert [each.amount for each in occurrence_marks(sources, held, day, PROJECT)] == [
        D("100.00"),
        D("-70.00"),
    ]
    only_other = occurrence_marks(sources, (held[2],), day, UNASSIGNED)
    assert only_other == ()


@pytest.mark.requirement("WF-IND-0140-A")
def test_a_lineage_without_a_line_of_reference_leaves_the_project_a_step_of_nought() -> None:
    # A task withdrawn by a revision of the reference after the occurrence: its lineage is still in
    # the detail, no line of Ref bears it. The project keeps a step of nought, a scope none; the
    # step is the jump of the series, nought, so the series does not jump.
    day = date(2026, 6, 20)
    gone = UUID(int=16)
    sources = CurveSources(
        (),
        (),
        {},
        {},
        occurrences=(OccurrenceStep(UUID(int=11), "Un", day, D("100.00"), {gone: D("100.00")}),),
    )
    assert [each.amount for each in occurrence_marks(sources, (), day, PROJECT)] == [D("0.00")]
    assert occurrence_marks(sources, (), day, UNASSIGNED) == ()


@pytest.mark.requirement("WF-DAT-0010-A")
def test_the_copy_of_a_revision_takes_up_the_detail_by_task_of_an_occurrence(
    api: Client,
    risk: RiskDifferential,
    worker: Worker,
    clock: Callable[[date], datetime],
    database: Database,
) -> None:
    # ``copy_evaluations`` carries ``occurrence_tasks`` with the rest of the evaluation: the
    # revision opened after the marking reads the same detail.
    stage = risk.project.stage
    clock(datetime.now(UTC).date())
    completing(risk, STUDY)
    assert occurred(api, risk, worker)["status"] == "succeeded"
    before = evaluation(risk)
    with database.transaction() as session:
        current = session.scalars(select(Project.current_revision_id)).one()
    assert current is not None
    marked(stage, {"revision_id": str(current)}, "v2.0")
    with database.transaction() as session:
        opened = open_revision_by_task(
            session, UUID(stage.project["project_id"]), Act(None, datetime.now(UTC)), None
        )
        after = session.scalars(
            select(RiskEvaluation).where(
                RiskEvaluation.risk_id == risk.risk_id, RiskEvaluation.revision_id == opened
            )
        ).one()
        assert opened != current
        assert before.occurrence_tasks
        assert after.occurrence_tasks == before.occurrence_tasks
        assert after.occurrence_earned_value == before.occurrence_earned_value


@pytest.mark.requirement("WF-IND-0140-A")
def test_the_schedule_index_read_after_the_occurrence_differs_by_what_the_step_brings(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # Propre à l'US : « Étude » (600) is completed, the schedule index is 0.6 on a planned value of
    # 1 000; the occurrence reopens it and completes « Réalisation » (400): the step of -200, the
    # earned value 400, the index 0.4, the planned value the same. The history of the indices
    # carries the same index at its point of the day.
    stage = risk.project.stage
    completing(risk, STUDY)
    before = indicators(api, stage)
    assert occurred(api, risk, worker)["status"] == "succeeded"
    after = indicators(api, stage)
    step = D(steps_of(api, risk)[0]["amount"])
    assert before["planned_value"] == after["planned_value"] == "1000.00"
    assert D(after["earned_value"]) - D(before["earned_value"]) == step == D("-200.00")
    indices = (
        before["schedule_index"]["value"]["value"],
        after["schedule_index"]["value"]["value"],
    )
    assert indices == ("0.6", "0.4")
    history = api.get(
        f"{PROJECTS}/{stage.project['project_id']}/indicators/index-history",
        headers=stage.manager.headers,
    )
    assert history.status_code == 200, history.text
    project_scope = next(each for each in history.json()["scopes"] if each["scope"] == PROJECT)
    assert project_scope["points"][-1]["schedule_index"]["value"]["value"] == "0.4"


@pytest.mark.requirement("WF-IND-0140-A")
def test_the_marking_after_the_occurrence_keeps_the_step_and_a_reading_before_it_does_not_carry_it(
    api: Client,
    risk: RiskDifferential,
    worker: Worker,
    clock: Callable[[date], datetime],
    database: Database,
) -> None:
    # Propre à l'US : the revision marked before the occurrence kept its curves without the step;
    # the occurrence, in the revision it opens, then its marking, keep the earned value with what
    # it brought and the step; a reading `as_of` earlier than the occurrence reads the first.
    stage = risk.project.stage
    today = datetime.now(UTC).date()
    first = {"revision_id": str(risk.project.revision_id)}
    clock(today - 5 * ONE_DAY)
    marked(stage, first, "v1.0")
    assert occurred(api, risk, worker)["status"] == "succeeded"
    with database.transaction() as session:
        current = session.scalars(select(Project.current_revision_id)).one()
    assert current is not None
    clock(today)
    marked(stage, {"revision_id": str(current)}, "v2.0")
    kept = curve(api, stage, EARNED_VALUE_CURVES, f"?revision_id={current}")
    assert kept["context"]["is_stored"] is True
    assert [(each["amount"], each["risk_label"]) for each in kept["steps"]] == [
        ("400.00", "Sol instable")
    ]
    assert series(kept, "earned_value")[-1][1] == "400.00"
    assert indicators(api, stage, f"?revision_id={current}")["earned_value"] == "400.00"
    earlier = curve(api, stage, EARNED_VALUE_CURVES, f"?as_of={(today - 2 * ONE_DAY).isoformat()}")
    assert earlier["steps"] == []
    assert earlier["context"]["revision_id"] == first["revision_id"]
    assert (
        indicators(api, stage, f"?as_of={(today - 2 * ONE_DAY).isoformat()}")["earned_value"]
        == "0.00"
    )
    later = curve(api, stage, EARNED_VALUE_CURVES, f"?as_of={today.isoformat()}")
    assert [each["amount"] for each in later["steps"]] == ["400.00"]


def key_of(risk: RiskDifferential) -> str:
    """Give the key of the entry of the day of the project of a risk, as a reading reads it."""
    stage = risk.project.stage
    project_id = UUID(stage.project["project_id"])
    with stage.database.transaction() as session:
        reading = day_reading(session, project_id, IndicatorsReading(PROJECT, datetime.now(UTC)))
        assert reading is not None
        return day_key(session, reading.basis, reading.context, subproject_ids(session, project_id))


@pytest.mark.requirement("WF-DAT-0130-A")
def test_no_entry_of_the_cache_from_before_an_occurrence_is_served_after_it(
    api: Client, risk: RiskDifferential, worker: Worker
) -> None:
    # Propre à l'US : the entry of the day read before the occurrence holds no step; after it the
    # key is another, and the reading, served from the cache, carries the step and the 400.
    stage = risk.project.stage
    assert steps_of(api, risk) == []
    before = key_of(risk)
    assert occurred(api, risk, worker)["status"] == "succeeded"
    assert key_of(risk) != before
    assert [each["amount"] for each in steps_of(api, risk)] == ["400.00"]
    assert indicators(api, stage)["earned_value"] == "400.00"


@pytest.mark.requirement("WF-DAT-0130-A")
def test_an_entry_in_an_own_estimate_and_its_update_change_the_key_and_leave_the_earned_value(
    api: Client, project: Costed, risk: RiskDifferential
) -> None:
    # Propre à l'US : a write in the own estimate of an identified risk and the update of that own
    # estimate each change the key, so that no entry from before is served; the earned value, the
    # planned value and the indices are those of before (WF-RIS-0030, US-3070).
    stage = project.stage
    figures = ("reference_budget", "planned_value", "earned_value", "cost_index", "schedule_index")
    before = {name: indicators(api, stage)[name] for name in figures}
    keys = [key_of(risk)]
    risks = Risks(api, project)
    risks.costed_at({"risk_id": str(risk.risk_id)}, project.revision_id, "75.00")
    keys.append(key_of(risk))
    reestimated(project)
    keys.append(key_of(risk))
    answer = rebased(api, project, str(risk.structure_id))
    assert answer.status_code == 200, answer.text
    keys.append(key_of(risk))
    assert len(set(keys)) == len(keys)
    after = {name: indicators(api, stage)[name] for name in figures}
    assert after["earned_value"] == before["earned_value"]
    assert after["cost_index"] == before["cost_index"]
    assert after["schedule_index"]["value"] == before["schedule_index"]["value"]
