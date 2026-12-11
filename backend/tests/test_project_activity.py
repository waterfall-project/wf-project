# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activity of a project, chosen at its creation, and the rates it is priced at (US-4170).

The set apart of the examples, outside the witness, which declares no activity: written through the
interfaces of the core, never by the loader of the witness — two activities, ``NUC`` (A) and
``FER`` (B), a default rate of 100 for the category of labour of the scene and an own rate of 120
for A —, and its projects created through the service, one of A, one of B, one without activity.
A line of labour of quantity 1 and 10 hours, consumed in the year of reference, is worth 1 200 on
a project of A and 1 000 on one without (WF-PRJ-0100-A).
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from amendments_support import node_labelled, on, opened_amendment
from estimate_support import YEAR, Costing, Lines, add_role, costing
from nodes_support import Tree, faults, mark, opened, refusal
from paste_support import applied, planned
from project_activity_support import (
    SetApart,
    activity,
    deactivate,
    in_progress_of,
    own_rate,
    project_of,
    supervised,
    supervision,
)
from projects_support import PROJECTS, Scene, contribute, person
from projects_support import scene as make_scene
from remaining_support import line_named
from risk_own_estimate_support import declared
from risks_support import STUDY, costed
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from support import wait_for_a_lock

from waterfall.core.cost_settings.interface import (
    CostCategoryDraft,
    RateKey,
    activity_fault,
    create_cost_category,
    set_hourly_rate,
)
from waterfall.core.cost_settings.tables import Activity, CostCategory, HourlyRate
from waterfall.core.estimate.exporting import read_reference
from waterfall.core.estimate.tables import RevisionRate
from waterfall.core.exchanges.interface import ExportOrder
from waterfall.core.projects.tables import Project
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

UNKNOWN = "7d1e5b0a-3c94-4f2e-9a68-5b20c4e1f9d3"
# The year after the one of the scene, and an instant of it: the clock of a revision opened then.
NEXT = YEAR + 1
LATER = datetime(NEXT, 1, 12, 10, tzinfo=UTC)
BASIS = "reestimated_amount_basis"
# What the grid of the remaining to commit shows of a line: its label and its hours.
SHOWN: dict[str, Any] = {
    "grid": "remaining",
    "shown_columns": [
        {"column": "label", "header": "Libellé"},
        {"column": "hours", "header": "Heures"},
    ],
}


@pytest.fixture
def apart(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> SetApart:
    """Give the set apart: a default rate of 100, the activities A and B, A's own rate of 120."""
    stage = make_scene(api, owner, database, realm)
    costs = costing(database, "100.00")
    a = activity(database, "NUC", "Nucléaire")
    b = activity(database, "FER", "Ferroviaire")
    own_rate(database, costs.labour, a, "120.00")
    return SetApart(stage, costs, a, b)


def labour_line(api: ContractClient, stage: Scene, costs: Costing) -> dict[str, Any]:
    """Open the current revision of a project and write a line of 1 x 10 hours; give the line."""
    tree = Tree(api, stage, opened(api, stage))
    task = tree.made("Câblage")
    made = Lines(tree).made(task, quantity="1", hours="10", resource_role_id=str(costs.role))
    return made["nodes"][0]["estimate_line"]


def projects_count(database: Database) -> int:
    """Count the projects of the installation."""
    with database.transaction() as session:
        return session.scalars(select(func.count()).select_from(Project)).one()


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_a_project_is_created_with_the_activity_a_with_the_activity_b_or_without(
    api: ContractClient, apart: SetApart
) -> None:
    # Created with A, with B or without; read back as it was created, by ``getProject`` and by
    # ``listProjects``: the activity named by its code and its label, omitted without one.
    of_a = project_of(api, apart, apart.a).project
    of_b = project_of(api, apart, apart.b).project
    without = project_of(api, apart, None).project
    assert of_a["activity"] == {
        "activity_id": str(apart.a),
        "code": "NUC",
        "label": "Nucléaire",
        "is_active": True,
    }
    assert of_b["activity"]["code"] == "FER"
    assert "activity" not in without
    headers = apart.stage.manager.headers
    for project in (of_a, of_b, without):
        read = api.get(f"{PROJECTS}/{project['project_id']}", headers=headers).json()
        assert read.get("activity") == project.get("activity")
    listed = api.get(f"{PROJECTS}?states=created&limit=500", headers=headers).json()["items"]
    activities = {each["project_id"]: each.get("activity") for each in listed}
    assert activities[of_a["project_id"]] == of_a["activity"]
    assert activities[of_b["project_id"]] == of_b["activity"]
    assert activities[without["project_id"]] is None


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_an_unknown_or_a_deactivated_activity_is_refused_at_its_field_and_nothing_is_written(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    deactivate(database, apart.b)
    before = projects_count(database)
    headers = apart.stage.manager.headers
    unknown = api.post(PROJECTS, headers=headers, json={"label": "X", "activity_id": UNKNOWN})
    assert faults(unknown) == [("/activity_id", "UNKNOWN_ACTIVITY", {})]
    sent = {"label": "X", "activity_id": str(apart.b)}
    deactivated = api.post(PROJECTS, headers=headers, json=sent)
    assert faults(deactivated) == [("/activity_id", "INACTIVE_REFERENCE_OBJECT", {})]
    assert projects_count(database) == before


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_a_line_of_ten_hours_is_worth_1200_on_a_project_of_a_and_1000_on_one_without(
    api: ContractClient, apart: SetApart
) -> None:
    # The base and the re-estimated amounts, the budgeted one confounded with it without a
    # reference (WF-DEV-0020); B, which bears no own rate, takes the default rate over.
    for activity_id, worth in ((apart.a, "1200.00"), (None, "1000.00"), (apart.b, "1000.00")):
        line = labour_line(api, project_of(api, apart, activity_id), apart.costs)
        assert (line["base_amount"], line["reestimated_amount"]) == (worth, worth)
        assert line["budgeted_amount"] == worth


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_the_own_estimate_of_a_risk_and_an_amendment_of_a_project_of_a_are_priced_at_120(
    api: ContractClient, apart: SetApart
) -> None:
    # A differential carries no activity: it is priced at its project's.
    project = costed(api, project_of(api, apart, apart.a), apart.costs)
    role = str(apart.costs.role)
    amendment = on(project.tree, opened_amendment(api, project))
    risk = declared(api, project, "Grue indisponible").own
    for tree in (amendment, risk):
        task = node_labelled(tree, STUDY)
        made = Lines(tree).made(task, quantity="1", hours="10", resource_role_id=role)
        assert made["nodes"][0]["estimate_line"]["base_amount"] == "1200.00"


@pytest.mark.requirement("WF-DEV-0010-A")
def test_an_own_rate_of_the_activity_of_the_project_stands_for_a_missing_default_rate(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # The tests, ``ESS``, a category of labour without a default rate for the year: rated 90 for
    # A, it prices a line of a project of A; a project without activity is refused and the
    # category named, with its year.
    with database.transaction() as session:
        nature = session.scalars(
            select(CostCategory.cost_type_id).where(CostCategory.id == apart.costs.labour)
        ).one()
        draft = CostCategoryDraft("ESS", "Essais", "641002", nature)
        tests = create_cost_category(session, draft, Act(None, utc_now())).cost_category_id
    own_rate(database, tests, apart.a, "90.00")
    role = str(add_role(database, "ESS", (8, 8, 8, 8, 8, 0, 0), tests))
    for activity_id, worth in ((apart.a, "900.00"), (None, None)):
        stage = project_of(api, apart, activity_id)
        tree = Tree(api, stage, opened(api, stage))
        task = tree.made("Essais de recette")
        answer = Lines(tree).create(task, quantity="1", hours="10", resource_role_id=role)
        if worth is not None:
            assert answer.status_code == 201, answer.text
            assert answer.json()["nodes"][0]["estimate_line"]["base_amount"] == worth
            continue
        named = {"cost_category_id": str(tests), "label": "Essais", "year": YEAR}
        assert refusal(answer) == (422, "HOURLY_RATE_MISSING", {"missing_rates": [named]})


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4170")
def test_a_project_keeps_its_activity_deactivated_since_and_is_still_priced_at_its_rates(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # Deactivated after the creation: the settings still show it, its rates still price a line
    # written since, and the marking keeps them (WF-REF-0200, WF-REV-0030).
    stage = project_of(api, apart, apart.a)
    deactivate(database, apart.a)
    project = api.get(f"{PROJECTS}/{stage.project['project_id']}", headers=stage.manager.headers)
    assert project.json()["activity"]["is_active"] is False
    revision = opened(api, stage)
    tree = Tree(api, stage, revision)
    task = tree.made("Câblage")
    made = Lines(tree).made(task, quantity="1", hours="10", resource_role_id=str(apart.costs.role))
    assert made["nodes"][0]["estimate_line"]["base_amount"] == "1200.00"
    mark(stage, revision)
    with database.transaction() as session:
        kept = session.scalars(
            select(RevisionRate.amount).where(
                RevisionRate.revision_id == UUID(revision["revision_id"]),
                RevisionRate.cost_category_id == apart.costs.labour,
            )
        ).one()
    assert kept == Decimal("120.00")


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.requirement("WF-ADM-0110-A")
def test_the_activity_of_a_project_is_omitted_for_an_account_without_the_project_settings_read(
    api: ContractClient, apart: SetApart, realm: TestRealm
) -> None:
    # « sans ``project_settings.read``, ``getProject`` ne rend que l'identité du projet » : the
    # activity is an attribute of the settings; a planner, a contributor of a project of A, opens
    # and lists the project and reads none of it, the manager of the same project reads it.
    stage = project_of(api, apart, apart.a)
    project_id = stage.project["project_id"]
    planner = person(stage.database, realm, "planning.read", name="Paul")
    contribute(stage.database, project_id, planner, "contributor")
    opened_by_planner = api.get(f"{PROJECTS}/{project_id}", headers=planner.headers)
    assert opened_by_planner.status_code == 200, opened_by_planner.text
    assert "activity" not in opened_by_planner.json()
    listed = api.get(f"{PROJECTS}?states=created&limit=500", headers=planner.headers).json()
    assert [each["project_id"] for each in listed["items"]] == [project_id]
    assert all("activity" not in each for each in listed["items"])
    read = api.get(f"{PROJECTS}/{project_id}", headers=stage.manager.headers).json()
    assert read["activity"]["code"] == "NUC"


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.requirement("WF-DEV-0010-A")
@pytest.mark.parametrize(("of_a", "worth"), [(True, "1200.00"), (False, "1000.00")])
def test_the_remaining_of_a_line_of_ten_hours_is_worth_1200_on_a_project_of_a_and_1000_without(
    api: ContractClient, apart: SetApart, *, of_a: bool, worth: str
) -> None:
    # « le même calcul vaut pour le reste à engager » : on a project In progress, a line of five
    # hours of a category its reference does not employ, so that the revision keeps no rate of it,
    # brought to ten hours by the entry of the remaining (``setLineRemaining``) and by a block
    # pasted in the grid of the remaining: both read the rate of labour where the line is written
    # (``basis_of`` of ``writing.py``, then ``rates_of`` of ``costing.py``), the paste by that same
    # writing, not by the basis of the paste (#6101).
    role = supervision(apart.stage.database, apart)
    review = in_progress_of(api, apart, apart.a if of_a else None)
    tree = review.tree
    entered = supervised(review, role, "Entrée")
    sent = {"lock_version": entered["lock_version"], BASIS: {"hours": "10"}}
    path = f"{tree.path}/nodes/{entered['node_id']}/remaining"
    answer = api.put(path, headers=tree.stage.manager.headers, json=sent)
    assert answer.status_code == 200, answer.text
    assert answer.json()["nodes"][0]["estimate_line"]["reestimated_amount"] == worth
    pasted = supervised(review, role, "Collée")
    plan = planned(tree, pasted, "hours", [["10"]], **SHOWN)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    applied(tree, plan)
    assert line_named(tree, "Collée")["estimate_line"]["reestimated_amount"] == worth


def unrated_by_default(stage: Scene, category: UUID) -> None:
    """Withdraw the default rate of a category for the year from the reference, around it."""
    with stage.owner.begin() as connection:
        connection.execute(
            delete(HourlyRate).where(
                HourlyRate.cost_category_id == category,
                HourlyRate.year == YEAR,
                HourlyRate.activity_id.is_(None),
            )
        )


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.requirement("WF-DEV-0010-A")
def test_a_category_with_an_own_rate_alone_is_missing_for_a_project_without_it_and_not_for_a_of_a(
    api: ContractClient, apart: SetApart
) -> None:
    # The default rate of the labour withdrawn, the own rate of A alone stays: the rates the
    # estimate lacks (``getMissingRates``) and the indicators, which do not compute what they
    # lack (``missing_rates_of``), name the category for the projects of B and without activity,
    # and name none for the project of A.
    stages = {
        "a": project_of(api, apart, apart.a),
        "b": project_of(api, apart, apart.b),
        "none": project_of(api, apart, None),
    }
    for stage in stages.values():
        labour_line(api, stage, apart.costs)
    unrated_by_default(apart.stage, apart.costs.labour)
    named = {"cost_category_id": str(apart.costs.labour), "label": "Ingénierie", "year": YEAR}
    for key, expected in (("a", []), ("b", [named]), ("none", [named])):
        stage = stages[key]
        base = f"{PROJECTS}/{stage.project['project_id']}/estimate-indicators"
        lacking = api.get(f"{base}/missing-rates", headers=stage.manager.headers)
        assert lacking.status_code == 200, lacking.text
        assert lacking.json() == expected, key
        total = api.get(base, headers=stage.manager.headers).json()["total"]
        assert total["is_computable"] is (not expected), key
        if expected:
            assert total["params"] == {"missing_rates": expected}
        else:
            assert total["value"] == "1200.00"


def marked_of(api: ContractClient, apart: SetApart, activity_id: UUID | None) -> tuple[Scene, Any]:
    """Create a project of an activity, or of none, write a line, mark; give them."""
    stage = project_of(api, apart, activity_id)
    tree = Tree(api, stage, opened(api, stage))
    task = tree.made("Câblage")
    Lines(tree).made(task, quantity="1", hours="10", resource_role_id=str(apart.costs.role))
    mark(stage, tree.revision)
    return stage, tree.revision


def revisions_of(stage: Scene) -> str:
    """Give the address of the revisions of the project of the scene."""
    return f"{PROJECTS}/{stage.project['project_id']}/revisions"


def kept_by(stage: Scene, revision: dict[str, Any]) -> list[tuple[Decimal, str]]:
    """Read the rates a revision keeps: their amount and their origin."""
    with stage.database.transaction() as session:
        rows = session.execute(
            select(RevisionRate.amount, RevisionRate.origin).where(
                RevisionRate.revision_id == UUID(revision["revision_id"])
            )
        ).all()
    return [(row[0], row[1]) for row in rows]


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.requirement("WF-REV-0010-A")
def test_a_revision_copied_the_same_year_from_a_project_of_a_keeps_the_120_of_its_source(
    api: ContractClient, apart: SetApart
) -> None:
    # The copy keeps in the revision opened the rates its source was priced at (``keep_rates``):
    # 120 for a project of A, 100 for one without activity, as of the reference.
    for activity_id, amount in ((apart.a, "120.00"), (None, "100.00")):
        stage, _ = marked_of(api, apart, activity_id)
        answer = api.post(revisions_of(stage), headers=stage.manager.headers, json={})
        assert answer.status_code == 201, answer.text
        assert kept_by(stage, answer.json()) == [(Decimal(amount), "reference")]


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.requirement("WF-REV-0060-A")
def test_the_rates_of_the_next_year_proposed_and_accepted_are_those_of_the_activity_of_the_project(
    api: ContractClient, apart: SetApart, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The labour rated 110 for the next year, 130 for A: a revision opened that year offers the
    # rate of A to a project of A and the default one to a project without activity
    # (``proposal_of``), and keeps it when the update is accepted at the opening (``keep_rates``).
    own_rate(apart.stage.database, apart.costs.labour, apart.a, "130.00", NEXT)
    with apart.stage.database.transaction() as session:
        key = RateKey(apart.costs.labour, NEXT)
        set_hourly_rate(session, key, Decimal("110.00"), None, Act(None, utc_now()))
    # The references are marked in the year of the scene, the revisions opened in the next one.
    marked = [
        (marked_of(api, apart, activity_id)[0], amount, accepted)
        for activity_id, amount in ((apart.a, "130.00"), (None, "110.00"))
        for accepted in (False, True)
    ]
    monkeypatch.setattr("waterfall.api.revisions.utc_now", lambda: LATER)
    monkeypatch.setattr("waterfall.api.rate_update.utc_now", lambda: LATER)
    for stage, amount, accepted in marked:
        sent = {"apply_rate_update": accepted}
        answer = api.post(revisions_of(stage), headers=stage.manager.headers, json=sent)
        assert answer.status_code == 201, answer.text
        revision = answer.json()
        if accepted:
            assert kept_by(stage, revision) == [(Decimal(amount), "reference")]
            continue
        path = f"{revisions_of(stage)}/{revision['revision_id']}/rate-update"
        offered = api.get(path, headers=stage.manager.headers).json()["categories"]
        assert [(each["proposed_amount"], each["source"]) for each in offered] == [
            (amount, "reference_rate")
        ]


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_the_reference_an_export_is_read_on_holds_the_rate_of_the_activity_of_the_project(
    api: ContractClient, apart: SetApart
) -> None:
    # The rates of the export (``read_reference``) are those the revision is priced at: 120 for
    # the labour of a project of A, 100 for one without activity.
    for activity_id, amount in ((apart.a, "120.00"), (None, "100.00")):
        stage = project_of(api, apart, activity_id)
        revision = opened(api, stage)
        order = ExportOrder(
            UUID(stage.project["project_id"]),
            UUID(revision["revision_id"]),
            uuid4(),
            stage.manager.user_id,
            None,
            None,
        )
        with stage.database.transaction() as session:
            reference = read_reference(session, order, YEAR, marked=False)
        assert reference.rates[apart.costs.labour] == Decimal(amount)


@pytest.mark.requirement("WF-REF-0200-A")
def test_a_deactivation_waits_for_the_write_that_entered_the_activity(
    apart: SetApart, database: Database
) -> None:
    # The activity entered by a creation is read ``FOR SHARE`` and held to the commit: the
    # deactivation, which takes the row, waits for that write instead of passing between its
    # judgment and its commit, then deactivates it (#6101: what the project keeps of an activity
    # deactivated since is ``test_a_project_keeps_its_activity_deactivated_since…``'s).
    with ThreadPoolExecutor(1) as pool, Session(database.engine) as creating:
        assert activity_fault(creating, apart.a, "/activity_id") is None
        deactivating = pool.submit(deactivate, database, apart.a)
        wait_for_a_lock(database)
        assert not deactivating.done()
        creating.commit()
        deactivating.result(timeout=10)
    with database.transaction() as session:
        state = session.scalars(select(Activity.is_active).where(Activity.id == apart.a)).one()
    assert state is False
